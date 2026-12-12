"""Database tables. Import everything here so Alembic sees all models."""

from app.models.agent import ActivityLog, AgentAction, AgentConversation, AgentRun
from app.models.approval import ApprovalGrant, ApprovalLink
from app.models.count import StockCount
from app.models.email import OutboundEmail
from app.models.google import GoogleCredential
from app.models.inventory import Item, ItemSupplier, StockMovement, Supplier
from app.models.invoice import CreditRequest, Invoice, InvoiceLine
from app.models.order import GoodsReceipt, OrderLine, PurchaseOrder
from app.models.restaurant import Restaurant
from app.models.sales import MenuItem, RecipeLine, Sale, SalesImport
from app.models.user import User

__all__ = [
    "ActivityLog",
    "AgentAction",
    "AgentConversation",
    "AgentRun",
    "ApprovalGrant",
    "ApprovalLink",
    "CreditRequest",
    "OutboundEmail",
    "GoodsReceipt",
    "GoogleCredential",
    "Invoice",
    "InvoiceLine",
    "Item",
    "ItemSupplier",
    "MenuItem",
    "OrderLine",
    "PurchaseOrder",
    "RecipeLine",
    "Restaurant",
    "Sale",
    "SalesImport",
    "StockCount",
    "StockMovement",
    "Supplier",
    "User",
]
