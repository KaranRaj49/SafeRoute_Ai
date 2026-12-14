"""Centralized domain exceptions and FastAPI error handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_ctx

logger = logging.getLogger(__name__)


class SafeRouteError(Exception):
    """Base domain exception for SafeRoute AI."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "SAFEROUTE_ERROR",
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ResourceNotFoundError(SafeRouteError):
    """Raised when a requested entity does not exist."""

    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(
            f"{resource} '{resource_id}' was not found.",
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource": resource, "id": resource_id},
        )


class ValidationDomainError(SafeRouteError):
    """Raised when domain-level validation fails."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )


class DuplicateDocumentError(SafeRouteError):
    """Raised when an identical knowledge document SHA-256 already exists."""

    def __init__(self, sha256_hash: str) -> None:
        super().__init__(
            "A knowledge document with identical content already exists.",
            code="DUPLICATE_DOCUMENT",
            status_code=status.HTTP_409_CONFLICT,
            details={"sha256_hash": sha256_hash},
        )


class ExternalServiceUnavailableError(SafeRouteError):
    """Raised when OSRM, Nominatim, ChromaDB, or OpenAI is unreachable."""

    def __init__(self, service_name: str, message: str, retryable: bool = True) -> None:
        super().__init__(
            message,
            code="EXTERNAL_SERVICE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={"service": service_name, "retryable": retryable},
        )


def _error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id_ctx.get(),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers that never leak stack traces or secrets."""

    @app.exception_handler(SafeRouteError)
    async def saferoute_error_handler(_: Request, exc: SafeRouteError) -> JSONResponse:
        logger.warning("Domain error [%s]: %s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's validation errors may contain the rejected request value. Keep
        # only structural diagnostics so credentials or report text are not echoed.
        errors = [
            {key: error[key] for key in ("loc", "msg", "type") if key in error}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_body(
                "REQUEST_VALIDATION_ERROR",
                "Input validation failed.",
                {"errors": errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body("HTTP_ERROR", str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled internal error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal error occurred.",
            ),
        )

