from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["approval links"])


@router.get("/approval-links/{token}")
def get_approval_links_token(token: str):
    """Preview what the link approves (never approves)."""
    not_built_yet()


@router.post("/approval-links/{token}/confirm")
def post_approval_links_token_confirm(token: str):
    """Confirm approval: one use, 24 h expiry."""
    not_built_yet()
