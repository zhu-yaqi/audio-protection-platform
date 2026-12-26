"""Uniform API error type and response helpers."""
from __future__ import annotations

from typing import Any


class ApiError(Exception):
    def __init__(self, status_code: int, error_type: str, message: str,
                 headers: dict[str, str] | None = None, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.status_code = int(status_code)
        self.error_type = str(error_type)
        self.message = str(message)
        self.headers = headers or {}
        self.extra = extra or {}

    def payload(self, request_id: str | None = None) -> dict:
        body = {
            "status": "error",
            "error_type": self.error_type,
            "error_message": self.message,
        }
        if request_id:
            body["request_id"] = request_id
        body.update(self.extra)
        return body
