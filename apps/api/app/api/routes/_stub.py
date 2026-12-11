from app.core.errors import AppError


def not_built_yet() -> None:
    """Placeholder until the build day. Keeps the route contract visible in /docs."""
    raise AppError(501, "not_implemented", "This endpoint is planned but not built yet.")
