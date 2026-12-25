import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.checks.bill import duplicate_key, run_checks
from app.db import get_db
from app.export import build_workbook
from app.limits import LimitReached, left, take_retry, take_upload
from app.models import Bill, BillLine, Correction, Workspace
from app.person import current_person
from app.reader.base import NotABill, Reader, ReaderUnavailable
from app.reader.choose import get_reader
from app.report import ADDED, build_report, describe
from app.schemas import BillData, Problem
from app.uploads import MAX_BYTES, BadFile, prepare
from app.values import BILL_FIELDS, LINE_FIELDS, BadValue, clean_value, one_line
from app.workspaces import SAMPLES, current_workspace, fill

router = APIRouter(prefix="/api/bills")
extras = APIRouter(prefix="/api")

INDIA = timezone(timedelta(hours=5, minutes=30))
SAMPLE_DAY = date(2026, 12, 23)  # samples are always checked as of this day, so the demo never grows old
MAX_LINES = 100
BillId = Annotated[int, Path(ge=1, le=2**31 - 1)]  # what the database can hold


class BillRow(BaseModel):
    id: int
    status: str
    sample: str | None
    supplier_name: str | None
    bill_number: str | None
    bill_date: date | None
    total: Decimal | None
    errors: int
    warnings: int


class BillOut(BaseModel):
    id: int
    version: str
    status: str
    sample: str | None
    image_type: str
    approve_reason: str | None
    data: BillData
    problems: list[Problem]


class Changes(BaseModel):
    changes: dict[str, str | None]


class Approval(BaseModel):
    reason: str | None = None


def today() -> date:
    return datetime.now(INDIA).date()


def problems_of(bill: Bill, everyone: list[Bill]) -> list[Problem]:
    """A copy is flagged when an earlier bill, or any approved one, is the same bill."""
    if bill.status == "unreadable":
        return []
    seen = {
        duplicate_key(as_data(other))
        for other in everyone
        if other.id != bill.id and (other.status == "approved" or (other.status == "needs_review" and other.id < bill.id))
    }
    return run_checks(as_data(bill), SAMPLE_DAY if bill.sample else today(), seen - {None})


def as_data(bill: Bill) -> BillData:
    return BillData.model_validate(bill, from_attributes=True)


def bills_of(db: Session, workspace: Workspace) -> list[Bill]:
    return list(db.scalars(select(Bill).where(Bill.workspace_id == workspace.id).order_by(Bill.id)))


def find(db: Session, workspace: Workspace, bill_id: int) -> Bill:
    bill = db.scalar(select(Bill).where(Bill.id == bill_id, Bill.workspace_id == workspace.id))
    if bill is None:
        raise HTTPException(404, "Bill not found")
    return bill


def find_to_change(db: Session, workspace: Workspace, bill_id: int) -> Bill:
    """Locks the workspace, so two clicks or two tabs are handled one after the other."""
    db.scalar(select(Workspace.id).where(Workspace.id == workspace.id).with_for_update())
    return find(db, workspace, bill_id)


def must_be_open(bill: Bill) -> None:
    if bill.status in ("approved", "rejected"):
        raise HTTPException(409, f"This bill is already {bill.status}")


def version_of(bill: Bill) -> str:
    """Changes whenever anything in the bill does. The ids of the items are part of it, because items are addressed by position."""

    def text(value) -> str:
        return f"{value.normalize():f}" if isinstance(value, Decimal) else str(value)  # 7 and 7.000 are the same

    content = [bill.status, bill.approve_reason, [line.id for line in bill.lines], as_data(bill).model_dump()]
    return hashlib.sha256(json.dumps(content, default=text, sort_keys=True).encode()).hexdigest()[:16]


Version = Query(default=None, description="The version the person was looking at. When the bill has changed since, nothing is saved.")


def must_be_current(bill: Bill, version: str | None) -> None:
    if version is not None and version != version_of(bill):
        raise HTTPException(409, "This bill was changed in another tab, so this was not saved. The latest version is shown now. Check it and try again.")


def show(db: Session, workspace: Workspace, bill: Bill) -> BillOut:
    return BillOut(
        id=bill.id,
        version=version_of(bill),
        status=bill.status,
        sample=bill.sample,
        image_type=bill.image_type,
        approve_reason=bill.approve_reason,
        data=as_data(bill),
        problems=problems_of(bill, bills_of(db, workspace)),
    )


@router.get("")
def list_bills(workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> list[BillRow]:
    bills = bills_of(db, workspace)
    rows = []
    for bill in bills:
        levels = [p.level for p in problems_of(bill, bills)]
        rows.append(
            BillRow(
                id=bill.id, status=bill.status, sample=bill.sample, supplier_name=bill.supplier_name,
                bill_number=bill.bill_number, bill_date=bill.bill_date, total=bill.total,
                errors=levels.count("error"), warnings=levels.count("warning"),
            )
        )
    return rows


@router.post("", status_code=201)
def upload(
    file: UploadFile,
    workspace: Workspace = Depends(current_workspace),
    db: Session = Depends(get_db),
    reader: Reader = Depends(get_reader),
    person: str = Depends(current_person),
) -> BillOut:
    try:
        content, mime = prepare(file.file.read(MAX_BYTES + 1))
        take_upload(db, person, today())
    except BadFile as e:
        raise HTTPException(400, e.message) from None
    except LimitReached as e:
        raise HTTPException(429, e.message) from None
    bill = Bill(workspace_id=workspace.id, status="unreadable", image=content, image_type=mime)
    db.add(bill)
    db.commit()  # saved before the slow part, so nothing is lost and no lock is held while the AI reads
    return read_into(db, workspace, bill.id, reader, content, mime)


@router.post("/{bill_id}/retry")
def retry(
    bill_id: BillId,
    workspace: Workspace = Depends(current_workspace),
    db: Session = Depends(get_db),
    reader: Reader = Depends(get_reader),
    person: str = Depends(current_person),
) -> BillOut:
    bill = find(db, workspace, bill_id)
    if bill.status != "unreadable":
        raise HTTPException(409, "This bill has already been read")
    try:
        take_retry(db, person, today())
    except LimitReached as e:
        raise HTTPException(429, e.message) from None
    content, mime = bill.image, bill.image_type
    db.commit()
    return read_into(db, workspace, bill_id, reader, content, mime)


def read_into(db: Session, workspace: Workspace, bill_id: int, reader: Reader, content: bytes, mime: str) -> BillOut:
    data, not_a_bill = None, False
    try:
        data = reader.read(content, mime)
    except NotABill:
        not_a_bill = True
    except ReaderUnavailable:
        pass
    bill = find_to_change(db, workspace, bill_id)
    db.refresh(bill)
    if bill.status == "unreadable":  # otherwise the person started typing it in while the AI was reading
        if not_a_bill:
            db.delete(bill)
            db.commit()
            raise HTTPException(422, "This does not look like a bill, so it was not saved.")
        if data is not None:
            fill(bill, data)
            bill.status = "needs_review"
    db.commit()
    db.refresh(bill)  # amounts come back with two decimals, exactly as stored
    return show(db, workspace, bill)


@router.get("/{bill_id}")
def get_bill(bill_id: BillId, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    return show(db, workspace, find(db, workspace, bill_id))


def original_of(bill: Bill) -> bytes | None:
    return (SAMPLES / f"{bill.sample}.png").read_bytes() if bill.sample else bill.image


@router.get("/{bill_id}/image")
def get_image(bill_id: BillId, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> Response:
    bill = find(db, workspace, bill_id)
    return Response(original_of(bill), media_type=bill.image_type, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"})


@router.get("/{bill_id}/report.pdf")
def get_report(bill_id: BillId, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> Response:
    bill = find(db, workspace, bill_id)
    if bill.status == "unreadable":
        raise HTTPException(409, "This bill has not been read yet")
    corrections = list(db.scalars(select(Correction).where(Correction.bill_id == bill.id).order_by(Correction.id)))
    return Response(
        build_report(bill, problems_of(bill, bills_of(db, workspace)), corrections, datetime.now(INDIA), original_of(bill)),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="bill-report.pdf"', "Cache-Control": "no-store"},
    )


def bad_field(field: str, message: str) -> HTTPException:
    return HTTPException(422, {"field": field, "message": message})


def locate(bill: Bill, path: str):
    """"total" -> (bill, "total", cleaner); "lines.0.taxable" -> (first line, "taxable", cleaner)."""
    if path in BILL_FIELDS:
        return bill, path, BILL_FIELDS[path]
    parts = path.split(".")
    if len(parts) == 3 and parts[0] == "lines" and parts[2] in LINE_FIELDS:
        index = {str(i): i for i in range(len(bill.lines))}.get(parts[1])
        if index is not None:
            return bill.lines[index], parts[2], LINE_FIELDS[parts[2]]
    raise bad_field(path, "This field cannot be changed")


@router.patch("/{bill_id}")
def change_bill(bill_id: BillId, body: Changes, version: str | None = Version, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    bill = find_to_change(db, workspace, bill_id)
    must_be_open(bill)
    must_be_current(bill, version)
    for path, typed in body.changes.items():
        row, name, cleaner = locate(bill, path)
        try:
            new = clean_value(cleaner, typed)
        except BadValue as e:
            raise bad_field(path, e.message) from None  # nothing is committed
        old = getattr(row, name)
        row.unread = {k: v for k, v in row.unread.items() if k != name}  # a person has looked at it now
        if new != old:
            setattr(row, name, new)
            db.add(Correction(bill_id=bill.id, field=path, old_value=None if old is None else str(old), new_value=None if new is None else str(new)))
    if bill.status == "unreadable":
        bill.status = "needs_review"  # the person is typing it in
    db.commit()
    return show(db, workspace, bill)


@router.post("/{bill_id}/lines")
def add_line(bill_id: BillId, version: str | None = Version, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    bill = find_to_change(db, workspace, bill_id)
    must_be_open(bill)
    must_be_current(bill, version)
    if len(bill.lines) >= MAX_LINES:
        raise HTTPException(409, f"A bill can have at most {MAX_LINES} items here")
    db.add(Correction(bill_id=bill.id, field=f"lines.{len(bill.lines)}", old_value=None, new_value=ADDED))
    bill.lines.append(BillLine(unread={}))
    if bill.status == "unreadable":
        bill.status = "needs_review"
    db.commit()
    return show(db, workspace, bill)


@router.delete("/{bill_id}/lines/{index}")
def remove_line(bill_id: BillId, index: int, version: str | None = Version, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    bill = find_to_change(db, workspace, bill_id)
    must_be_open(bill)
    must_be_current(bill, version)
    if not 0 <= index < len(bill.lines):
        raise HTTPException(404, "Item not found")
    removed = bill.lines.pop(index)
    db.add(Correction(bill_id=bill.id, field=f"lines.{index}", old_value=describe(removed), new_value=None))
    db.commit()
    return show(db, workspace, bill)


@router.post("/{bill_id}/approve")
def approve(bill_id: BillId, body: Approval, version: str | None = Version, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    bill = find_to_change(db, workspace, bill_id)
    if bill.status == "approved":
        return show(db, workspace, bill)
    must_be_open(bill)
    must_be_current(bill, version)
    if bill.status == "unreadable":
        raise HTTPException(409, "This bill has not been read yet")
    has_error = any(p.level == "error" for p in problems_of(bill, bills_of(db, workspace)))
    reason = one_line(body.reason or "")[:500]
    if has_error and not reason:
        raise HTTPException(409, "This bill still has an error. Fix it, or write why you approve it anyway.")
    bill.status, bill.approve_reason = "approved", reason or None
    db.commit()
    return show(db, workspace, bill)


@router.post("/{bill_id}/reject")
def reject(bill_id: BillId, version: str | None = Version, workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> BillOut:
    bill = find_to_change(db, workspace, bill_id)
    if bill.status != "rejected":
        must_be_open(bill)
        must_be_current(bill, version)
        bill.status = "rejected"
        db.commit()
    return show(db, workspace, bill)


@extras.get("/limits")
def limits(person: str = Depends(current_person), db: Session = Depends(get_db)) -> dict[str, int]:
    return left(db, person, today())


@extras.get("/export.xlsx")
def export(workspace: Workspace = Depends(current_workspace), db: Session = Depends(get_db)) -> Response:
    approved = [b for b in bills_of(db, workspace) if b.status == "approved"]
    if not approved:
        raise HTTPException(409, "Approve a bill first")
    return Response(
        build_workbook(approved),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="approved-bills.xlsx"'},
    )
