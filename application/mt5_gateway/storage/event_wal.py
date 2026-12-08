"""Segmented JSONL non-tick event recovery WAL (100k events & 24h retention caps)."""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mt5_gateway.core.models import GatewayEvent


class EventRecoveryWal:
    """Bounded segmented append-only WAL for non-tick GatewayEvents per server."""

    def __init__(
        self,
        base_dir: Path,
        server_id: str,
        *,
        max_events: int = 100_000,
        retention_hours: int = 24,
        max_segment_bytes: int = 10_485_760,
        max_segments: int = 20,
    ) -> None:
        self._dir = base_dir / server_id
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max_events = max_events
        self._retention = timedelta(hours=retention_hours)
        self._max_segment_bytes = max_segment_bytes
        self._max_segments = max_segments
        self._lock = threading.Lock()
        self._last_seq = 0
        self._total_events = 0
        self._current_segment: Path | None = None
        self._recover_on_startup()

    @property
    def last_seq(self) -> int:
        with self._lock:
            return self._last_seq

    def _segment_files(self) -> list[Path]:
        return sorted(self._dir.glob("seg_*.jsonl"))

    def _recover_on_startup(self) -> None:
        """Scan segments, truncate any partial crash-tail line, and restore last_seq & count."""
        segs = self._segment_files()
        if not segs:
            self._current_segment = self._dir / "seg_000000000001.jsonl"
            return

        last_seg = segs[-1]
        raw_bytes = last_seg.read_bytes()
        if raw_bytes and not raw_bytes.endswith(b"\n"):
            last_nl = raw_bytes.rfind(b"\n")
            trimmed = raw_bytes[: last_nl + 1] if last_nl >= 0 else b""
            with open(last_seg, "wb") as f:
                f.write(trimmed)
                f.flush()
                os.fsync(f.fileno())

        max_seq = 0
        total = 0
        for fp in segs:
            for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line)
                    total += 1
                    seq = ev.get("seq")
                    if isinstance(seq, int) and seq > max_seq:
                        max_seq = seq
                except json.JSONDecodeError:
                    continue
        self._last_seq = max_seq
        self._total_events = total
        self._current_segment = last_seg
        self._enforce_retention_locked()

    def append(self, event: GatewayEvent) -> None:
        """Persist a single sequenced non-tick event and enforce 100k / 24h retention caps."""
        if event.seq is None:
            return
        line = (event.model_dump_json() + "\n").encode("utf-8")
        with self._lock:
            if (
                self._current_segment is None
                or (
                    self._current_segment.exists()
                    and self._current_segment.stat().st_size >= self._max_segment_bytes
                )
            ):
                self._current_segment = self._dir / f"seg_{event.seq:012d}.jsonl"
            with open(self._current_segment, "ab") as f:
                f.write(line)
                f.flush()
            self._total_events += 1
            if event.seq > self._last_seq:
                self._last_seq = event.seq
            self._enforce_retention_locked()

    def _enforce_retention_locked(self) -> None:
        """Prune old segments by max_segments, 24h TTL, and 100k event cap."""
        segs = self._segment_files()
        while len(segs) > self._max_segments:
            oldest = segs.pop(0)
            try:
                dropped_lines = len(oldest.read_text(encoding="utf-8", errors="replace").splitlines())
            except OSError:
                dropped_lines = 0
            oldest.unlink(missing_ok=True)
            self._total_events = max(0, self._total_events - dropped_lines)

        # If total events exceed max_events across multiple segments, drop oldest segments first;
        # if inside a single segment, compact it to the newest max_events within retention.
        cutoff = datetime.now(UTC) - self._retention
        if len(segs) > 1:
            for fp in list(segs[:-1]):
                if self._total_events <= self._max_events:
                    break
                lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
                fp.unlink(missing_ok=True)
                self._total_events = max(0, self._total_events - len(lines))
                segs.remove(fp)

        if self._total_events > self._max_events and segs:
            # Compact active segment down to newest max_events
            target = segs[-1]
            kept: list[str] = []
            for raw in target.read_text(encoding="utf-8", errors="replace").splitlines():
                if not raw.strip():
                    continue
                try:
                    ev = GatewayEvent.model_validate_json(raw)
                    if ev.ts_utc >= cutoff:
                        kept.append(raw)
                except Exception:
                    continue
            if len(kept) > self._max_events:
                kept = kept[-self._max_events :]
            content = ("\n".join(kept) + "\n") if kept else ""
            target.write_text(content, encoding="utf-8")
            self._total_events = len(kept)

    def read_after(self, after_seq: int, limit: int = 100) -> tuple[list[GatewayEvent], int | None, bool]:
        """Return (events_within_24h_and_100k_cap, earliest_available_seq, gap_detected)."""
        cutoff = datetime.now(UTC) - self._retention
        with self._lock:
            segs = self._segment_files()
            if not segs:
                return [], None, after_seq > 0

            valid_events: list[GatewayEvent] = []
            for fp in segs:
                for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
                    if not line.strip():
                        continue
                    try:
                        ev = GatewayEvent.model_validate_json(line)
                    except Exception:
                        continue
                    if ev.seq is None or ev.ts_utc < cutoff:
                        continue
                    valid_events.append(ev)

            if len(valid_events) > self._max_events:
                valid_events = valid_events[-self._max_events :]

            earliest_seq = valid_events[0].seq if valid_events else None
            results = [ev for ev in valid_events if ev.seq is not None and ev.seq > after_seq][:limit]
            gap = earliest_seq is not None and after_seq > 0 and after_seq < (earliest_seq - 1)
            return results, earliest_seq, gap
