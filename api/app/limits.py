"""Keeps the demo inside the free AI plan. Each step is one database statement, so two people cannot take the last place."""

from datetime import date

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.models import DailyUsage, Workspace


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


def take_upload(db: Session, workspace: Workspace, today: date) -> None:
    taken = db.scalar(
        update(Workspace)
        .where(Workspace.id == workspace.id, Workspace.uploads < settings.workspace_upload_limit)
        .values(uploads=Workspace.uploads + 1)
        .returning(Workspace.uploads)
        .execution_options(synchronize_session=False)
    )
    if taken is None:
        raise LimitReached(f"You have used your {settings.workspace_upload_limit} uploads. The sample bills still work.")
    take_ai_call(db, today)


def left(db: Session, workspace: Workspace, today: date) -> dict[str, int]:
    used = db.scalar(select(DailyUsage.used).where(DailyUsage.day == today)) or 0
    return {
        "left_for_you": max(0, settings.workspace_upload_limit - workspace.uploads),
        "left_today": max(0, settings.daily_upload_limit - used),
    }
