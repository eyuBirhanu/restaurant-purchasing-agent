from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def get_dashboard():
    """Today screen: KPIs, low stock, orders awaiting approval."""
    not_built_yet()


@router.get("/settings")
def get_settings():
    """Restaurant settings."""
    not_built_yet()


@router.patch("/settings")
def patch_settings():
    """Update restaurant settings."""
    not_built_yet()


@router.get("/permissions")
def get_permissions():
    """Standing permissions."""
    not_built_yet()


@router.post("/permissions")
def post_permissions():
    """Create a standing permission."""
    not_built_yet()


@router.delete("/permissions/{grant_id}")
def delete_permissions_grant_id(grant_id: str):
    """Revoke a permission."""
    not_built_yet()
