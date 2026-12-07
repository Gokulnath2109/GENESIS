from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class GenesisError(Exception):
    """Base domain exception mapped to Module 01 error envelope."""

    def __init__(self, status_code: int, code: str, detail: str) -> None:
        self.status_code = status_code
        self.code = code
        self.detail = detail
        super().__init__(detail)


class NotFoundError(GenesisError):
    def __init__(self, detail: str = "Resource not found.") -> None:
        super().__init__(404, "NOT_FOUND", detail)


class ConflictError(GenesisError):
    def __init__(self, detail: str = "Resource conflict.") -> None:
        super().__init__(409, "CONFLICT", detail)


class UnauthorizedError(GenesisError):
    def __init__(self, detail: str = "Authentication required.") -> None:
        super().__init__(401, "UNAUTHORIZED", detail)


class ForbiddenError(GenesisError):
    def __init__(self, detail: str = "Insufficient permissions.") -> None:
        super().__init__(403, "FORBIDDEN", detail)


class ValidationDomainError(GenesisError):
    def __init__(self, detail: str = "Invalid domain input.") -> None:
        super().__init__(422, "VALIDATION_ERROR", detail)


class AgentUnavailableError(GenesisError):
    def __init__(self, detail: str = "No eligible agent available.") -> None:
        super().__init__(503, "AGENT_UNAVAILABLE", detail)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GenesisError)
    async def handle_genesis_error(_: Request, exc: GenesisError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "detail": exc.detail},
        )
