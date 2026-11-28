class AppError(Exception):
    """Expected application error that is safe to return to an API client."""

    def __init__(self, code, message, status_code=400, fields=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.fields = fields or {}


class RepositoryError(Exception):
    """Database operation failed; details stay in server-side logs only."""


class RepositoryConflictError(RepositoryError):
    """A database uniqueness or reference constraint was violated."""
