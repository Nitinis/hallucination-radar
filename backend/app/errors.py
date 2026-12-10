"""One JSON error shape for every failure:

    {"error": {"code": "...", "message": "...", "details": [...optional...]}}

Responses never hold stack traces, SQL or submitted values.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("halradar")

_CODES = {
    400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    405: "method_not_allowed", 409: "conflict", 413: "payload_too_large",
    422: "validation_error", 429: "rate_limited",
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, headers: dict | None = None):
        self.status_code, self.code, self.message, self.headers = status_code, code, message, headers
        super().__init__(code)


def error_response(status: int, code: str, message: str, details=None, headers=None) -> JSONResponse:
    body: dict = {"code": code, "message": message}
    if details:
        body["details"] = details
    return JSONResponse({"error": body}, status_code=status, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message, headers=exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = _CODES.get(exc.status_code, "error")
        msg = "Not found." if exc.status_code == 404 else "Request failed."
        return error_response(exc.status_code, code, msg, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # Only location, type and message. Never the submitted value (it may hold a secret).
        details = [
            {"loc": [str(p) for p in e.get("loc", ())], "type": e.get("type", ""), "msg": e.get("msg", "")}
            for e in exc.errors()
        ]
        return error_response(422, "validation_error", "The request is not valid.", details)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # Log the class and route only: no body, no headers, no message text.
        from .services.retry import is_retryable  # late import: retry imports this module
        if is_retryable(exc):  # backstop for a serialization failure outside run_write
            log.warning("db conflict on %s %s", request.method, request.url.path)
            return error_response(503, "busy", "The database is busy. Try again.", headers={"Retry-After": "1"})
        log.error("unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
        return error_response(500, "internal_error", "Something went wrong.")
