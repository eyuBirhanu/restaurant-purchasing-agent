"""FastAPI application: middleware, error handling and routers."""

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, control, cron, health, inventory, orders
from app.core.config import get_settings
from app.core.errors import register_error_handlers

settings = get_settings()
if settings.is_production and settings.approval_link_secret == "dev-only-change-me":
    # Approval links would be signed with a public key. Set APPROVAL_LINK_SECRET.
    logging.getLogger(__name__).critical("APPROVAL_LINK_SECRET is not set in production.")

app = FastAPI(
    title="Restaurant Purchasing Agent API",
    version="1.0.0",
    docs_url=None if settings.is_production else "/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = request.state.request_id
    response.headers["server-timing"] = f"app;dur={(time.perf_counter() - started) * 1000:.0f}"
    return response


register_error_handlers(app)

app.include_router(health.router)
app.include_router(cron.router)
for module in (auth, inventory, orders, control):
    app.include_router(module.router, prefix="/v1")
