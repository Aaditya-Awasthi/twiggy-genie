from typing import Any


class DomainError(Exception):
    """A business-rule failure with a stable machine-readable code.

    The REST API turns it into {"error": {...}}; the MCP tools (Phase 3) turn the same
    error into a structured tool error, so an agent can read `code` and react to it.
    """

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 409,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}

    def as_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


def not_found(code: str, message: str) -> DomainError:
    return DomainError(code, message, status_code=404)
