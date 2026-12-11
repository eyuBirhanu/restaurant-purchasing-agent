from fastapi import APIRouter, Depends

from app.api.routes._stub import not_built_yet
from app.core.security import require_cron_secret

router = APIRouter(prefix="/cron", tags=["scheduler"], dependencies=[Depends(require_cron_secret)])


@router.post("/morning-check")
def morning_check():
    """07:00: forecast, draft orders, email the summary. Safe to call twice (run_key)."""
    not_built_yet()


@router.post("/delivery-followup")
def delivery_followup():
    """15:00: read supplier replies, find late deliveries, draft reminders."""
    not_built_yet()
