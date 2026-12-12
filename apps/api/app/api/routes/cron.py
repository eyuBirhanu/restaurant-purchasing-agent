import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import require_cron_secret
from app.models import Restaurant
from app.services import runs

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cron", tags=["scheduler"], dependencies=[Depends(require_cron_secret)])


@router.post("/morning-check")
def morning_check(db: Session = Depends(get_db)):
    """07:00: forecast, draft orders, policy check, send or hold, email the summary.
    Safe to call twice: each restaurant runs once per day (run_key)."""
    out = []
    for r in list(db.scalars(select(Restaurant))):
        try:  # one restaurant's failure doesn't stop the others
            run = runs.morning_run(db, r)
            out.append({"restaurant": r.name, "run_id": run.id, "result": run.reply_text})
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.exception("morning run failed for %s", r.id)
            out.append({"restaurant": r.name, "error": type(exc).__name__})
    return {"runs": out}


@router.post("/delivery-followup")
def delivery_followup(db: Session = Depends(get_db)):
    """15:00: find late deliveries and draft reminders for approval. Once per day."""
    out = []
    for r in list(db.scalars(select(Restaurant))):
        try:
            run = runs.followup_run(db, r)
            out.append({"restaurant": r.name, "run_id": run.id, "result": run.reply_text})
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            logger.exception("follow-up run failed for %s", r.id)
            out.append({"restaurant": r.name, "error": type(exc).__name__})
    return {"runs": out}
