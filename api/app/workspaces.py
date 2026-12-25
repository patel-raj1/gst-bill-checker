import json
import secrets
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path

from fastapi import Depends, Header, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Bill, BillLine, Correction, Workspace
from app.schemas import BillData
from app.values import BILL_FIELDS, LINE_FIELDS, clean_value

SAMPLES = Path(__file__).parent.parent / "samples"
LIFETIME = timedelta(hours=24)


@cache
def saved_samples() -> list[dict]:
    return json.loads((SAMPLES / "samples.json").read_text(encoding="utf-8"))


@cache
def sample_bills() -> tuple[tuple[str, BillData], ...]:
    return tuple((s["name"], BillData.model_validate(s["data"])) for s in saved_samples())


def fill(bill: Bill, data: BillData) -> None:
    for name in data.model_fields_set - {"lines"}:
        setattr(bill, name, getattr(data, name))
    bill.lines = [BillLine(**line.model_dump()) for line in data.lines]


def decide(db: Session, bill: Bill, decision: dict) -> None:
    """Some samples come already decided, so a visitor sees a finished bill, a correction and a reason at once."""
    for path, typed in decision.get("corrections", {}).items():
        if path in BILL_FIELDS:
            row, name, cleaner = bill, path, BILL_FIELDS[path]
        else:
            _, index, name = path.split(".")
            row, cleaner = bill.lines[int(index)], LINE_FIELDS[name]
        old, new = getattr(row, name), clean_value(cleaner, typed)
        setattr(row, name, new)
        db.add(Correction(bill_id=bill.id, field=path, old_value=str(old), new_value=str(new)))
    bill.status, bill.approve_reason = decision["status"], decision.get("reason")


def create_workspace(db: Session) -> Workspace:
    workspace = Workspace(token=secrets.token_urlsafe(32))
    db.add(workspace)
    db.flush()
    for (name, data), saved in zip(sample_bills(), saved_samples()):
        bill = Bill(workspace_id=workspace.id, status="needs_review", sample=name, image_type="image/png")
        fill(bill, data)
        db.add(bill)
        db.flush()  # one at a time, so ids follow the order of the samples
        if "decision" in saved:
            decide(db, bill, saved["decision"])
    db.commit()
    return workspace


def delete_expired(db: Session, now: datetime) -> int:
    deleted = db.execute(delete(Workspace).where(Workspace.created_at < now - LIFETIME)).rowcount
    db.commit()
    return deleted


def current_workspace(x_workspace: str = Header(default=""), db: Session = Depends(get_db)) -> Workspace:
    oldest = datetime.now(timezone.utc) - LIFETIME
    workspace = db.scalar(select(Workspace).where(Workspace.token == x_workspace, Workspace.created_at >= oldest))
    if workspace is None:
        raise HTTPException(401, "This demo copy has expired. Start a new one.")
    return workspace
