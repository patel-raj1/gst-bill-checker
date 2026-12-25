from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, Numeric, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.db import Base

Money = Numeric(14, 2)


def unread_column() -> Mapped[dict[str, str]]:
    """Text the AI saw but our code could not understand, by field."""
    return mapped_column(JSONB, default=dict, server_default="{}")


STATUSES = ("needs_review", "approved", "rejected", "unreadable")


class Workspace(Base):
    """One visitor's private copy of the demo. Deleted after 24 hours."""

    __tablename__ = "workspace"

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Bill(Base):
    __tablename__ = "bill"
    __table_args__ = (CheckConstraint(f"status IN {STATUSES}", name="bill_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspace.id", ondelete="CASCADE"), index=True)
    status: Mapped[str]
    sample: Mapped[str | None]  # name of the sample picture; None for an upload
    image: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    image_type: Mapped[str]
    approve_reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    supplier_name: Mapped[str | None]
    supplier_gstin: Mapped[str | None]
    buyer_gstin: Mapped[str | None]
    place_of_supply: Mapped[str | None]
    bill_number: Mapped[str | None]
    bill_date: Mapped[date | None]
    taxable: Mapped[Decimal | None] = mapped_column(Money)
    cgst: Mapped[Decimal | None] = mapped_column(Money)
    sgst: Mapped[Decimal | None] = mapped_column(Money)
    igst: Mapped[Decimal | None] = mapped_column(Money)
    round_off: Mapped[Decimal | None] = mapped_column(Money)
    total: Mapped[Decimal | None] = mapped_column(Money)
    unread: Mapped[dict[str, str]] = unread_column()

    lines: Mapped[list["BillLine"]] = relationship(
        order_by="BillLine.id", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )


class BillLine(Base):
    __tablename__ = "bill_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    bill_id: Mapped[int] = mapped_column(ForeignKey("bill.id", ondelete="CASCADE"), index=True)
    description: Mapped[str | None]
    hsn: Mapped[str | None]
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    discount: Mapped[Decimal | None] = mapped_column(Money)
    taxable: Mapped[Decimal | None] = mapped_column(Money)
    tax_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    unread: Mapped[dict[str, str]] = unread_column()


class Correction(Base):
    """What a person changed after the AI read the bill."""

    __tablename__ = "correction"

    id: Mapped[int] = mapped_column(primary_key=True)
    bill_id: Mapped[int] = mapped_column(ForeignKey("bill.id", ondelete="CASCADE"), index=True)
    field: Mapped[str]
    old_value: Mapped[str | None]
    new_value: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PersonUsage(Base):
    """What one person used on one day. The name is scrambled, see person.py, and is deleted after the day."""

    __tablename__ = "person_usage"
    __table_args__ = (UniqueConstraint("day", "person"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date]
    person: Mapped[str]
    uploads: Mapped[int] = mapped_column(default=0, server_default="0")
    retries: Mapped[int] = mapped_column(default=0, server_default="0")


class DailyUsage(Base):
    """How many bills were sent to the AI on each day, for the whole site."""

    __tablename__ = "daily_usage"
    __table_args__ = (UniqueConstraint("day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date]
    used: Mapped[int]
