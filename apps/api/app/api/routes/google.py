from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["google"])


@router.get("/google/connect")
def get_google_connect():
    """Start Google sign-in."""
    not_built_yet()


@router.get("/google/callback")
def get_google_callback():
    """Google sign-in callback."""
    not_built_yet()


@router.get("/google/status")
def get_google_status():
    """Connection status."""
    not_built_yet()
