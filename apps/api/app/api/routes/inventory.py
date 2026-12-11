from fastapi import APIRouter

from app.api.routes._stub import not_built_yet

router = APIRouter(tags=["inventory"])


@router.get("/items")
def get_items():
    """Items with stock status."""
    not_built_yet()


@router.post("/items")
def post_items():
    """Create an item."""
    not_built_yet()


@router.patch("/items/{item_id}")
def patch_items_item_id(item_id: str):
    """Update an item."""
    not_built_yet()


@router.get("/suppliers")
def get_suppliers():
    """Suppliers."""
    not_built_yet()


@router.post("/suppliers")
def post_suppliers():
    """Create a supplier."""
    not_built_yet()


@router.patch("/suppliers/{supplier_id}")
def patch_suppliers_supplier_id(supplier_id: str):
    """Update a supplier."""
    not_built_yet()


@router.post("/stock-movements")
def post_stock_movements():
    """Record usage, delivery or correction."""
    not_built_yet()


@router.post("/stock-movements/{movement_id}/undo")
def post_stock_movements_movement_id_undo(movement_id: str):
    """Undo a stock movement."""
    not_built_yet()
