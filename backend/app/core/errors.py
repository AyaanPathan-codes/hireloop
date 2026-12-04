from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Business-rule error. Routers raise this; the handler turns it into the standard shape."""

    def __init__(self, code: str, message: str, status: int = 400, details: dict | None = None):
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


async def validation_error_handler(_: Request, exc) -> JSONResponse:
    """Pydantic 422s in the standard error shape. Input values are not echoed back (may be personal data)."""
    errors = [
        {"loc": ".".join(str(p) for p in e["loc"] if p != "body"), "msg": e["msg"]}
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "VALIDATION_ERROR", "message": "Some fields need fixing.",
                           "details": {"errors": errors}}},
    )
