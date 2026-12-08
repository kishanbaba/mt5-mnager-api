"""Normalized event pipeline: sequence assignment, tick throttling, WAL persistence, and WS fan-out."""

from __future__ import annotations

import asyncio
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from mt5_gateway.core.models import EventScope, GatewayEvent
from mt5_gateway.core.paths import GatewayPaths
from mt5_gateway.security.auth import Authenticator
from mt5_gateway.security.authorization import AuthorizationService, mt5_wildcard_match
from mt5_gateway.storage.event_wal import EventRecoveryWal

EPHEMERAL_CHANNELS = frozenset({"ticks", "book"})


class SubscriberQueue:
    """Bounded per-WebSocket subscriber queue with slow-consumer & tick-coalescing guards."""

    def __init__(
        self,
        subscription_id: str,
        client_id: str,
        server_id: str,
        channels: set[str],
        scope_groups: list[str],
        scope_logins: list[int],
        scope_symbols: list[str],
        max_size: int = 2000,
    ) -> None:
        self.subscription_id = subscription_id
        self.client_id = client_id
        self.server_id = server_id
        self.channels = channels
        self.scope_groups = scope_groups
        self.scope_logins = scope_logins
        self.scope_symbols = scope_symbols
        self.queue: asyncio.Queue[tuple[str, GatewayEvent] | None] = asyncio.Queue(maxsize=max_size)
        self.closed_slow = False


class EventPipeline:
    """Assigns per-server sequences, throttles ticks in memory, writes non-tick WAL, and routes events."""

    def __init__(
        self,
        paths: GatewayPaths,
        authenticator: Authenticator,
        authorization: AuthorizationService,
        *,
        max_events_per_server: int = 100_000,
        retention_hours: int = 24,
        max_segment_bytes: int = 10_485_760,
        max_segments: int = 20,
        tick_throttle_ms: int = 100,
    ) -> None:
        self._paths = paths
        self._auth = authenticator
        self._authz = authorization
        self._max_events = max_events_per_server
        self._retention_hours = retention_hours
        self._max_seg_bytes = max_segment_bytes
        self._max_segs = max_segments
        self._tick_throttle_s = max(0, tick_throttle_ms) / 1000.0
        self._lock = threading.Lock()
        self._wals: dict[str, EventRecoveryWal] = {}
        self._seqs: dict[str, int] = {}
        self._last_tick_emit: dict[tuple[str, str, str], float] = {}
        self._subscribers: dict[str, SubscriberQueue] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self._login_group_resolver: Callable[[str, int], str | None] | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def set_login_group_resolver(self, fn: Callable[[str, int], str | None]) -> None:
        self._login_group_resolver = fn

    def _get_wal(self, server_id: str) -> EventRecoveryWal:
        wal = self._wals.get(server_id)
        if wal is None:
            wal = EventRecoveryWal(
                self._paths.event_recovery_dir,
                server_id,
                max_events=self._max_events,
                retention_hours=self._retention_hours,
                max_segment_bytes=self._max_seg_bytes,
                max_segments=self._max_segs,
            )
            self._wals[server_id] = wal
            self._seqs[server_id] = wal.last_seq
        return wal

    def publish(
        self,
        *,
        server_id: str,
        channel: str,
        event_type: str,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> GatewayEvent | None:
        """Normalize, throttle ticks, persist non-tick events, and dispatch to authorized subscribers."""
        now_mono = time.monotonic()
        with self._lock:
            if channel in EPHEMERAL_CHANNELS and self._tick_throttle_s > 0:
                if len(self._last_tick_emit) > 50_000:
                    self._last_tick_emit.clear()
                tkey = (server_id, event_type, symbol or "")
                last_t = self._last_tick_emit.get(tkey, 0.0)
                if (now_mono - last_t) < self._tick_throttle_s:
                    return None
                self._last_tick_emit[tkey] = now_mono

            wal = self._get_wal(server_id)
            if channel in EPHEMERAL_CHANNELS:
                seq = None
            else:
                seq = self._seqs.get(server_id, 0) + 1
                self._seqs[server_id] = seq

            event = GatewayEvent(
                event_id=f"evt_{uuid.uuid4().hex}",
                server_id=server_id,
                seq=seq,
                ts_utc=datetime.now(UTC),
                channel=channel,
                event_type=event_type,
                scope=EventScope(login=login, group=group, symbol=symbol),
                data=data or {},
            )
            if seq is not None:
                wal.append(event)
            subs = [s for s in self._subscribers.values() if s.server_id == server_id and channel in s.channels]

        for sub in subs:
            principal = self._auth.get_principal_if_active(sub.client_id)
            if principal is None or not principal.policy.interfaces.websocket:
                self._signal_close(sub)
                continue
            if not self._authz.is_event_allowed(principal, event, self._login_group_resolver):
                continue
            if not self._matches_subscription_filter(sub, event, self._login_group_resolver):
                continue
            self._enqueue_for_sub(sub, event)

        return event

    @staticmethod
    def matches_subscription_filter(
        sub: SubscriberQueue,
        event: GatewayEvent,
        resolve_login_group: Callable[[str, int], str | None] | None = None,
    ) -> bool:
        if sub.scope_logins and event.scope.login not in sub.scope_logins:
            return False
        if sub.scope_symbols and event.scope.symbol not in sub.scope_symbols:
            return False
        if sub.scope_groups:
            grp = event.scope.group
            if grp is None and event.scope.login is not None and resolve_login_group is not None:
                grp = resolve_login_group(event.server_id, event.scope.login)
            if not grp or not any(mt5_wildcard_match(pat, grp) for pat in sub.scope_groups):
                return False
        return True

    @staticmethod
    def _matches_subscription_filter(
        sub: SubscriberQueue,
        event: GatewayEvent,
        resolve_login_group: Callable[[str, int], str | None] | None = None,
    ) -> bool:
        return EventPipeline.matches_subscription_filter(sub, event, resolve_login_group)

    def _signal_close(self, sub: SubscriberQueue) -> None:
        if self._loop is None:
            return
        try:
            self._loop.call_soon_threadsafe(sub.queue.put_nowait, None)
        except Exception:
            pass

    def _enqueue_for_sub(self, sub: SubscriberQueue, event: GatewayEvent) -> None:
        if self._loop is None:
            return

        def _put() -> None:
            if sub.queue.full():
                if event.channel in EPHEMERAL_CHANNELS:
                    return
                sub.closed_slow = True
                while not sub.queue.empty():
                    try:
                        sub.queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                sub.queue.put_nowait(None)
                return
            sub.queue.put_nowait((sub.subscription_id, event))

        try:
            self._loop.call_soon_threadsafe(_put)
        except RuntimeError:
            pass

    def register_subscription(self, sub: SubscriberQueue) -> None:
        with self._lock:
            self._subscribers[sub.subscription_id] = sub

    def unregister_subscription(self, subscription_id: str) -> None:
        with self._lock:
            self._subscribers.pop(subscription_id, None)

    def poll_events(
        self,
        *,
        server_id: str,
        after_seq: int,
        limit: int,
    ) -> tuple[list[GatewayEvent], int | None, bool, int]:
        """Read non-tick events from WAL for REST polling or WS recovery."""
        with self._lock:
            wal = self._get_wal(server_id)
        events, earliest, gap = wal.read_after(after_seq, limit=limit)
        next_seq = events[-1].seq if events and events[-1].seq is not None else wal.last_seq
        return events, earliest, gap, next_seq
