from typing import Any


class ResourceNotFoundError(Exception):
    """Raised when a requested domain record does not exist (HTTP 404)."""


class BusinessInvariantError(Exception):
    """Raised when an M4 evidence or high-risk confirmation invariant fails (HTTP 422)."""

    def __init__(self, code: str, message: str, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail
