"""Keeps the demo inside the free AI plan. Each step is one database statement, so two people cannot take the last place."""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.models import DailyUsage, PersonUsage


class LimitReached(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def take_ai_call(db: Session, today: date) -> None:
    """Does not commit: the caller commits it together with the bill."""
    new = insert(DailyUsage).values(day=today, used=1)
    taken = db.scalar(
        new.on_conflict_do_update(
            index_elements=[DailyUsage.day],
            set_={"used": DailyUsage.used + 1},
            where=DailyUsage.used < settings.daily_upload_limit,
        ).returning(DailyUsage.used)
    )
    if taken is None or settings.daily_upload_limit < 1:
        raise LimitReached("The free AI limit for today is used up. The sample bills still work, or come back tomorrow.")


def _take_own(db: Session, person: str, today: date, kind: str, limit: int, message: str) -> None:
    column = getattr(PersonUsage, kind)
    taken = db.scalar(
        insert(PersonUsage)
        .values(day=today, person=person, **{kind: 1})
        .on_conflict_do_update(index_elements=[PersonUsage.day, PersonUsage.person], set_={kind: column + 1}, where=column < limit)
        .returning(column)
    )
    if taken is None or limit < 1:
        raise LimitReached(message)


def take_upload(db: Session, person: str, today: date) -> None:
    limit = settings.person_upload_limit
    _take_own(db, person, today, "uploads", limit, f"You have used your {limit} uploads for today. The sample bills still work.")
    take_ai_call(db, today)


def take_retry(db: Session, person: str, today: date) -> None:
    limit = settings.person_retry_limit
    _take_own(db, person, today, "retries", limit, f"You have used your {limit} extra tries for today. You can still type the bill in.")
    take_ai_call(db, today)


def forget_people(db: Session, today: date) -> None:
    db.execute(delete(PersonUsage).where(PersonUsage.day < today))
    db.commit()


def left(db: Session, person: str, today: date) -> dict[str, int]:
    used = db.scalar(select(DailyUsage.used).where(DailyUsage.day == today)) or 0
    mine = db.scalar(select(PersonUsage.uploads).where(PersonUsage.day == today, PersonUsage.person == person)) or 0
    return {
        "left_for_you": max(0, settings.person_upload_limit - mine),
        "left_today": max(0, settings.daily_upload_limit - used),
    }
