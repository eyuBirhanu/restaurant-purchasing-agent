"""One error format for the whole API: {"error": {"code", "message", "request_id"}}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def _body(request: Request, code: str, message: str, details=None) -> dict:
    err = {
        "code": code,
        "message": message,
        "request_id": getattr(request.state, "request_id", None),
    }
    if details is not None:
        err["details"] = details
    return {"error": err}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return JSONResponse(_body(request, exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            _body(request, "http_error", str(exc.detail)), status_code=exc.status_code
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [
            {
                "field": ".".join(str(x) for x in e.get("loc", ())[1:]) or "body",
                "message": str(e.get("msg", "invalid")),
            }
            for e in exc.errors()
        ]
        first = details[0] if details else None
        message = (
            f"{first['field'].replace('_', ' ').capitalize()}: {first['message'].lower()}."
            if first
            else "The request data is invalid."
        )
        return JSONResponse(_body(request, "validation_error", message, details), status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        return JSONResponse(
            _body(request, "internal_error", "Something went wrong."), status_code=500
        )
