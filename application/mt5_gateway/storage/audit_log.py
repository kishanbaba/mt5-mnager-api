"""Structured JSONL security audit and application logging with secret scrubbing."""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SENSITIVE_KEY_RE = re.compile(
    r"(password|passphrase|private_key|secret|api_key|token|authorization|otp)", re.IGNORECASE
)
BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)
API_KEY_RE = re.compile(r"mt5gw_[A-Za-z0-9_]+")


def scrub_value(val: Any) -> Any:
    """Recursively redact sensitive fields and token patterns from log payloads."""
    if isinstance(val, dict):
        return {k: ("***REDACTED***" if SENSITIVE_KEY_RE.search(str(k)) else scrub_value(v)) for k, v in val.items()}
    if isinstance(val, list):
        return [scrub_value(item) for item in val]
    if isinstance(val, str):
        s = BEARER_RE.sub(r"\1***REDACTED***", val)
        s = API_KEY_RE.sub("mt5gw_***REDACTED***", s)
        return s
    return val


class JsonlLogger:
    """Thread-safe, size-rotating JSONL logger with automatic secret redaction."""

    def __init__(self, log_dir: Path, prefix: str, *, max_bytes: int = 10_485_760) -> None:
        self._dir = log_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._prefix = prefix
        self._max_bytes = max_bytes
        self._lock = threading.Lock()
        self._seq_suffix = 0

    def _active_file(self) -> Path:
        day = datetime.now(UTC).strftime("%Y%m%d")
        base = self._dir / f"{self._prefix}_{day}.jsonl"
        if base.exists() and base.stat().st_size >= self._max_bytes:
            self._seq_suffix += 1
            rotated = self._dir / f"{self._prefix}_{day}.{self._seq_suffix}.jsonl"
            while rotated.exists() and rotated.stat().st_size >= self._max_bytes:
                self._seq_suffix += 1
                rotated = self._dir / f"{self._prefix}_{day}.{self._seq_suffix}.jsonl"
            return rotated
        return base

    def log(self, event: str, *, level: str = "INFO", **fields: Any) -> None:
        record = {
            "ts_utc": datetime.now(UTC).isoformat(),
            "level": level,
            "event": event,
            "data": scrub_value(fields),
        }
        line = json.dumps(record, separators=(",", ":"), ensure_ascii=False, default=str) + "\n"
        with self._lock:
            target = self._active_file()
            with open(target, "a", encoding="utf-8") as f:
                f.write(line)

    def tail(self, limit: int = 200) -> list[dict[str, Any]]:
        """Read up to the newest N entries across recent log files."""
        with self._lock:
            files = sorted(self._dir.glob(f"{self._prefix}_*.jsonl"))
            entries: list[dict[str, Any]] = []
            for fp in reversed(files):
                try:
                    lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    continue
                for raw in reversed(lines):
                    if not raw.strip():
                        continue
                    try:
                        entries.append(json.loads(raw))
                    except json.JSONDecodeError:
                        continue
                    if len(entries) >= limit:
                        return list(reversed(entries))
            return list(reversed(entries))
