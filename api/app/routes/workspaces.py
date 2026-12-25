from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.limits import forget_people
from app.routes.bills import today
from app.workspaces import create_workspace, delete_expired

router = APIRouter(prefix="/api/workspaces")


@router.post("", status_code=201)
def start(db: Session = Depends(get_db)) -> dict[str, str]:
    delete_expired(db, datetime.now(timezone.utc))
    forget_people(db, today())
    return {"token": create_workspace(db).token}
