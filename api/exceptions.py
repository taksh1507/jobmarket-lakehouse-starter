"""
api/exceptions.py

Custom API exceptions and error response formatting helpers.
"""
from typing import Optional
from fastapi import HTTPException, status


class JobMarketAPIException(HTTPException):
    def __init__(self, status_code: int, code: str, message: str, headers: Optional[dict] = None):
        super().__init__(status_code=status_code, detail={"code": code, "message": message}, headers=headers)
        self.code = code
        self.message = message


class DatasetNotReadyException(JobMarketAPIException):
    def __init__(self, message: str = "No validated Lakehouse Gold generation is currently available."):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATASET_NOT_READY",
            message=message,
        )


class InvalidFilterException(JobMarketAPIException):
    def __init__(self, message: str, code: str = "INVALID_FILTER"):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            code=code,
            message=message,
        )


class AuthenticationException(JobMarketAPIException):
    def __init__(self, message: str = "Invalid or missing API key."):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="AUTHENTICATION_FAILED",
            message=message,
            headers={"WWW-Authenticate": "ApiKey"},
        )
