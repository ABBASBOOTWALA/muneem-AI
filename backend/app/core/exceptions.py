class AppException(Exception):
    """Base exception for the application."""

    def __init__(self, message: str, error_code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(self.message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found", error_code: str = "NOT_FOUND"):
        super().__init__(message=message, error_code=error_code, status_code=404)


class ValidationError(AppException):
    def __init__(self, message: str = "Validation error", error_code: str = "VALIDATION_ERROR"):
        super().__init__(message=message, error_code=error_code, status_code=422)


class AuthenticationError(AppException):
    def __init__(
        self, message: str = "Authentication failed", error_code: str = "AUTHENTICATION_FAILED"
    ):
        super().__init__(message=message, error_code=error_code, status_code=401)


class AuthorizationError(AppException):
    def __init__(
        self, message: str = "Permission denied", error_code: str = "PERMISSION_DENIED"
    ):
        super().__init__(message=message, error_code=error_code, status_code=403)


class ExternalServiceError(AppException):
    def __init__(
        self,
        message: str = "External service error",
        error_code: str = "EXTERNAL_SERVICE_ERROR",
    ):
        super().__init__(message=message, error_code=error_code, status_code=502)


class QuotaExceededError(AppException):
    def __init__(
        self, message: str = "Rate limit exceeded", error_code: str = "QUOTA_EXCEEDED"
    ):
        super().__init__(message=message, error_code=error_code, status_code=429)
