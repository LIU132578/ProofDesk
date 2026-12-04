from __future__ import annotations

from collections import deque
import logging
import re
from threading import Lock
import time
from typing import Any

DEMO_ROLE_PROFILES: dict[str, dict[str, Any]] = {
    "support_engineer": {
        "role": "support_engineer",
        "label": "技术支持工程师 (Support Engineer)",
        "default_actor": "zhang.wei (Support)",
        "description": "负责日常问题排查、发起受限调查、确认证据与审批一线行动建议（不可执行评测门禁）。",
        "permissions": [
            "read_insights",
            "run_investigation",
            "decide_actions",
            "generate_draft",
            "view_governance",
        ],
    },
    "product_manager": {
        "role": "product_manager",
        "label": "硬件产品经理 (Product Manager)",
        "default_actor": "li.na (PM)",
        "description": "负责跨客户优先级评估、版本回归追踪、高风险行动协同确认及产品维度评测复核。",
        "permissions": [
            "read_insights",
            "run_investigation",
            "decide_actions",
            "generate_draft",
            "run_evaluations",
            "submit_reviews",
            "view_governance",
        ],
    },
    "reviewer": {
        "role": "reviewer",
        "label": "质量与评测复核员 (Reviewer)",
        "default_actor": "wang.fang (QA Reviewer)",
        "description": "负责运行 20 条黄金集评测门禁、领域/产品双人复核与分歧裁决（不可直接变更一线行动状态）。",
        "permissions": [
            "read_insights",
            "run_investigation",
            "run_evaluations",
            "submit_reviews",
            "view_governance",
        ],
    },
}

_API_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}\b")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{10,}", re.IGNORECASE)
_DB_CRED_RE = re.compile(r"(postgres(?:ql)?(?:\+\w+)?://)([^:\s/]+):([^@\s]+)@")
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_CN_PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SENSITIVE_FIELD_NAMES = {
    "api_key",
    "llm_api_key",
    "authorization",
    "password",
    "secret",
    "token",
    "access_token",
    "database_url",
}


def clean_input_text(text: str, max_length: int = 1000) -> str:
    """Strip control/null characters and bound input length safely."""
    cleaned = _CONTROL_CHARS_RE.sub("", text).strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


def sanitize_text(text: str) -> str:
    """Redact API keys, bearer tokens, DB passwords, emails, and phone numbers."""
    masked = _CONTROL_CHARS_RE.sub("", text)
    masked = _API_KEY_RE.sub("sk-***REDACTED***", masked)
    masked = _BEARER_RE.sub(r"\1***REDACTED***", masked)
    masked = _DB_CRED_RE.sub(r"\1***:***@", masked)
    masked = _EMAIL_RE.sub(r"\1***@\2", masked)
    masked = _CN_PHONE_RE.sub(r"\1****\2", masked)
    return masked


def sanitize_payload(value: Any) -> Any:
    """Recursively sanitize dictionaries/lists before logging or persisting in AuditLog."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if key_str.lower() in _SENSITIVE_FIELD_NAMES:
                sanitized[key_str] = "***REDACTED***"
            else:
                sanitized[key_str] = sanitize_payload(v)
        return sanitized
    if isinstance(value, list):
        return [sanitize_payload(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_payload(item) for item in value]
    return value


class RedactingLogFilter(logging.Filter):
    """Ensure secrets and PII never leak into application stdout/stderr logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = sanitize_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: sanitize_payload(v) for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(sanitize_payload(a) for a in record.args)
        return True


def configure_security_logger(level_name: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("proofdesk.security")
    level = getattr(logging, level_name.upper(), logging.INFO)
    logger.setLevel(level)
    if not any(isinstance(f, RedactingLogFilter) for f in logger.filters):
        logger.addFilter(RedactingLogFilter())
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        handler.addFilter(RedactingLogFilter())
        logger.addHandler(handler)
        logger.propagate = False
    return logger


def classify_rate_limit_tier(method: str, path: str) -> str:
    normalized_path = path.rstrip("/") or "/"
    if normalized_path in ("/", "/health", "/api/v1/health") or method.upper() == "OPTIONS":
        return "exempt"
    if method.upper() == "POST" and (
        normalized_path == "/api/v1/investigations"
        or normalized_path == "/api/v1/evaluations/runs"
    ):
        return "agent"
    if method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
        return "write"
    return "read"


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter (60s window) for M7a protection."""

    def __init__(self, window_seconds: float = 60.0) -> None:
        self.window_seconds = window_seconds
        self._buckets: dict[tuple[str, str], deque[float]] = {}
        self._lock = Lock()

    def check_and_record(
        self,
        client_key: str,
        tier: str,
        limit_per_window: int,
        now: float | None = None,
    ) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        if tier == "exempt" or limit_per_window <= 0:
            return True, max(limit_per_window, 0), 0

        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_seconds
        bucket_key = (client_key, tier)

        with self._lock:
            q = self._buckets.setdefault(bucket_key, deque())
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= limit_per_window:
                oldest = q[0]
                retry_after = max(1, int(self.window_seconds - (ts - oldest)) + 1)
                return False, 0, retry_after

            q.append(ts)
            remaining = max(0, limit_per_window - len(q))
            return True, remaining, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
