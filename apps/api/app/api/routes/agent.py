from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["agent"])


@router.post("/chat")
def post_chat():
    """Message the agent."""
    not_built_yet()


@router.get("/runs")
def get_runs():
    """Agent runs."""
    not_built_yet()


@router.get("/runs/{run_id}")
def get_runs_run_id(run_id: str):
    """Full trace of a run."""
    not_built_yet()


@router.get("/activity")
def get_activity():
    """Activity feed."""
    not_built_yet()
