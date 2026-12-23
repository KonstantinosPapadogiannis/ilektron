"""problem+json (RFC 9457) with a stable ``code`` the frontend translates."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict

PROBLEM_MEDIA_TYPE = "application/problem+json"


class Problem(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "about:blank"
    title: str
    status: int
    code: str
    detail: str | None = None
    instance: str | None = None


class ProblemError(Exception):
    """Raise from any layer; the API turns it into a problem+json response."""

    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        detail: str | None = None,
        *,
        headers: Mapping[str, str] | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(f"{code}: {title}")
        self.problem = Problem(status=status, code=code, title=title, detail=detail, **extra)
        # Response headers the status needs, e.g. Retry-After on a 429 (RFC 9110 §10.2.3).
        self.headers = dict(headers or {})
