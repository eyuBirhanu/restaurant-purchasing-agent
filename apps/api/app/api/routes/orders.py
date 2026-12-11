from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["orders"])


@router.get("/orders")
def get_orders():
    """List orders."""
    not_built_yet()


@router.get("/orders/{order_id}")
def get_orders_order_id(order_id: str):
    """Order detail."""
    not_built_yet()


@router.patch("/orders/{order_id}")
def patch_orders_order_id(order_id: str):
    """Edit a draft."""
    not_built_yet()


@router.post("/orders/{order_id}/approve")
def post_orders_order_id_approve(order_id: str):
    """Approve through the gate."""
    not_built_yet()


@router.post("/orders/{order_id}/reject")
def post_orders_order_id_reject(order_id: str):
    """Reject with a reason."""
    not_built_yet()


@router.post("/orders/{order_id}/mark-delivered")
def post_orders_order_id_mark_delivered(order_id: str):
    """Record delivery."""
    not_built_yet()
