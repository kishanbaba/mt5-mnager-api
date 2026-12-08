"""Read-Only WebSocket Event Gateway (/ws/v1/events)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from mt5_gateway.core.config_schemas import SERVER_ID_RE, ApplicationConfig
from mt5_gateway.core.errors import GatewayError
from mt5_gateway.engine.event_pipeline import EventPipeline, SubscriberQueue
from mt5_gateway.engine.supervisor import WorkerSupervisor
from mt5_gateway.security.auth import Authenticator, ClientPrincipal
from mt5_gateway.security.authorization import AuthorizationService, mt5_wildcard_match

# Only verified channels enabled in V1.0 by default; unverified channels gated by config
VERIFIED_WS_CHANNELS = frozenset({"server", "ticks", "book"})
EXPERIMENTAL_WS_CHANNELS = frozenset({"positions", "orders", "deals", "users", "account_risk", "groups", "symbols"})
_CHANNEL_CAPABILITIES = {
    "server": "servers:read",
    "ticks": "prices:read",
    "book": "prices:read",
    "positions": "positions:read",
    "orders": "orders:read",
    "deals": "deals:read",
    "users": "users:read",
    "account_risk": "accounts:read",
    "groups": "groups:read",
    "symbols": "symbols:read",
}


def create_websocket_router(
    app_config: ApplicationConfig,
    auth: Authenticator,
    authz: AuthorizationService,
    supervisor: WorkerSupervisor,
    pipeline: EventPipeline,
) -> APIRouter:
    router = APIRouter()
    active_ws_counts: dict[str, int] = {}

    @router.websocket("/ws/v1/events")
    async def ws_events(websocket: WebSocket) -> None:
        # Reject query-string secrets strictly
        if "api_key" in websocket.query_params or "token" in websocket.query_params:
            await websocket.close(code=4401, reason="Query-string API keys are prohibited")
            return

        peer_ip = websocket.client.host if websocket.client else "0.0.0.0"
        xff = websocket.headers.get("x-forwarded-for")
        auth_header = websocket.headers.get("authorization")
        x_api_key = websocket.headers.get("x-api-key")

        header_token: str | None = None
        if auth_header and auth_header.lower().startswith("bearer "):
            header_token = auth_header[7:].strip()
        elif x_api_key:
            header_token = x_api_key.strip()

        await websocket.accept()
        principal: ClientPrincipal | None = None

        try:
            if header_token:
                principal = auth.authenticate(header_token, peer_ip=peer_ip, x_forwarded_for=xff, interface="websocket")
            else:
                # 5-second auth frame grace window
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=5.0)
                msg = json.loads(raw)
                if not isinstance(msg, dict) or msg.get("op") != "auth":
                    await websocket.close(code=4401, reason="Authentication required")
                    return
                principal = auth.authenticate(
                    msg.get("api_key"), peer_ip=peer_ip, x_forwarded_for=xff, interface="websocket"
                )

            authz.assert_interface(principal, "websocket")
            authz.assert_capability(principal, "events:read")
        except TimeoutError, GatewayError, json.JSONDecodeError:
            with contextlib.suppress(Exception):
                await websocket.close(code=4401, reason="Unauthorized")
            return

        max_ws = principal.record.rate_limit.max_ws_connections
        cur_ws = active_ws_counts.get(principal.client_id, 0)
        if max_ws <= 0 or cur_ws >= max_ws:
            await websocket.close(code=4429, reason="Maximum concurrent WebSocket connections exceeded")
            return
        active_ws_counts[principal.client_id] = cur_ws + 1

        await websocket.send_json({"op": "auth_ok", "client_id": principal.client_id})

        subs: dict[str, SubscriberQueue] = {}
        outbound_q: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=app_config.ws_max_outbound_queue)
        stop_ev = asyncio.Event()

        async def _pump_sub_to_outbound(sub: SubscriberQueue) -> None:
            while not stop_ev.is_set():
                item = await sub.queue.get()
                if item is None:
                    if sub.closed_slow:
                        await websocket.close(code=4429, reason="slow_consumer")
                    else:
                        await websocket.close(code=4401, reason="client_revoked")
                    stop_ev.set()
                    return
                sub_id, ev = item
                frame = {
                    "op": "event",
                    "event_id": ev.event_id,
                    "server_id": ev.server_id,
                    "seq": ev.seq,
                    "ts_utc": ev.ts_utc.isoformat(),
                    "channel": ev.channel,
                    "event_type": ev.event_type,
                    "subscription_id": sub_id,
                    "scope": ev.scope.model_dump(),
                    "data": ev.data,
                }
                if outbound_q.full():
                    await websocket.close(code=4429, reason="slow_consumer")
                    stop_ev.set()
                    return
                await outbound_q.put(frame)

        sub_tasks: dict[str, asyncio.Task[None]] = {}

        async def _sender_loop() -> None:
            while not stop_ev.is_set():
                try:
                    msg = await asyncio.wait_for(outbound_q.get(), timeout=float(app_config.ws_heartbeat_interval_s))
                except TimeoutError:
                    await websocket.send_json({"op": "ping", "ts_utc": datetime.now(UTC).isoformat()})
                    continue
                if msg is None:
                    return
                await websocket.send_json(msg)

        sender_task = asyncio.create_task(_sender_loop())

        try:
            while not stop_ev.is_set():
                try:
                    raw = await asyncio.wait_for(
                        websocket.receive_text(), timeout=float(app_config.ws_heartbeat_timeout_s)
                    )
                except TimeoutError:
                    await websocket.close(code=4408, reason="Heartbeat timeout")
                    break
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    await outbound_q.put(
                        {"op": "error", "request_id": None, "code": "VALIDATION_ERROR", "message": "Invalid JSON frame."}
                    )
                    continue
                if not isinstance(msg, dict):
                    continue
                op = msg.get("op")
                req_id = msg.get("request_id")

                # Re-validate client active status, WS interface, and events:read capability on every frame
                fresh = auth.get_principal_if_active(principal.client_id)
                if fresh is None:
                    await websocket.close(code=4401, reason="Client revoked or expired")
                    break
                if not fresh.policy.interfaces.websocket or "events:read" not in fresh.policy.capabilities:
                    await websocket.close(code=4403, reason="WebSocket access revoked")
                    break
                principal = fresh

                if op == "ping":
                    await outbound_q.put({"op": "pong", "id": msg.get("id"), "ts_utc": datetime.now(UTC).isoformat()})
                    continue

                if op == "pong":
                    continue

                if op == "subscribe":
                    server_id = str(msg.get("server_id", ""))
                    if not SERVER_ID_RE.match(server_id):
                        await outbound_q.put(
                            {
                                "op": "error",
                                "request_id": req_id,
                                "code": "VALIDATION_ERROR",
                                "message": "Invalid server_id format.",
                            }
                        )
                        continue
                    channels_raw = msg.get("channels")
                    if not isinstance(channels_raw, list):
                        await outbound_q.put(
                            {
                                "op": "error",
                                "request_id": req_id,
                                "code": "VALIDATION_ERROR",
                                "message": "channels must be a list of strings.",
                            }
                        )
                        continue
                    channels = {str(c) for c in channels_raw}
                    scope_obj = msg.get("scope") if isinstance(msg.get("scope"), dict) else {}
                    after_seq = msg.get("after_seq")
                    try:
                        srv_scope = authz.get_server_scope(principal, server_id, "ws:subscribe")
                        for ch in channels:
                            req_cap = _CHANNEL_CAPABILITIES.get(ch)
                            if req_cap is not None:
                                authz.assert_capability(principal, req_cap)
                    except GatewayError as exc:
                        await outbound_q.put(
                            {"op": "error", "request_id": req_id, "code": exc.error_code, "message": exc.message}
                        )
                        continue

                    if not app_config.enable_unverified_experimental_sinks:
                        disallowed_exp = channels & EXPERIMENTAL_WS_CHANNELS
                        if disallowed_exp:
                            await outbound_q.put(
                                {
                                    "op": "error",
                                    "request_id": req_id,
                                    "code": "UNVERIFIED_CHANNEL_DISABLED",
                                    "message": f"Experimental OD-15 unverified channels disabled: {sorted(disallowed_exp)}",
                                }
                            )
                            continue

                    allowed_chans = channels & (
                        VERIFIED_WS_CHANNELS
                        | (EXPERIMENTAL_WS_CHANNELS if app_config.enable_unverified_experimental_sinks else set())
                    )
                    if not allowed_chans:
                        await outbound_q.put(
                            {
                                "op": "error",
                                "request_id": req_id,
                                "code": "VALIDATION_ERROR",
                                "message": "No valid channels requested.",
                            }
                        )
                        continue

                    try:
                        req_groups = [str(g) for g in (scope_obj.get("groups") or [])]
                        req_logins = [int(x) for x in (scope_obj.get("logins") or [])]
                        req_symbols = [str(s) for s in (scope_obj.get("symbols") or [])]
                    except (TypeError, ValueError):
                        await outbound_q.put(
                            {
                                "op": "error",
                                "request_id": req_id,
                                "code": "VALIDATION_ERROR",
                                "message": "Malformed scope filter values.",
                            }
                        )
                        continue

                    scope_err: str | None = None
                    for sym in req_symbols:
                        if not authz.is_symbol_allowed(srv_scope, sym):
                            scope_err = f"Unauthorized symbol: {sym}"
                            break
                    if not scope_err:
                        for grp in req_groups:
                            if any(mt5_wildcard_match(dg, grp) for dg in srv_scope.denied_groups) or not any(
                                mt5_wildcard_match(ag, grp) or mt5_wildcard_match(grp, ag)
                                for ag in srv_scope.allowed_groups
                            ):
                                scope_err = f"Unauthorized group: {grp}"
                                break
                    if not scope_err:
                        for lid in req_logins:
                            resolved_grp = supervisor.resolve_cached_login_group(server_id, lid)
                            if lid in srv_scope.denied_logins or (
                                lid not in srv_scope.allowed_logins
                                and (
                                    not resolved_grp
                                    and not srv_scope.allowed_groups
                                    or (
                                        resolved_grp
                                        and not authz.is_login_and_group_allowed(
                                            srv_scope, login=lid, group=resolved_grp
                                        )
                                    )
                                )
                            ):
                                scope_err = f"Unauthorized login: {lid}"
                                break
                    if scope_err:
                        await outbound_q.put(
                            {"op": "error", "request_id": req_id, "code": "FORBIDDEN_SCOPE", "message": scope_err}
                        )
                        continue

                    sub_id = f"sub_{uuid.uuid4().hex[:12]}"
                    sub = SubscriberQueue(
                        subscription_id=sub_id,
                        client_id=principal.client_id,
                        server_id=server_id,
                        channels=allowed_chans,
                        scope_groups=req_groups,
                        scope_logins=req_logins,
                        scope_symbols=req_symbols,
                        max_size=app_config.ws_max_outbound_queue,
                    )
                    gap = False
                    if isinstance(after_seq, int) and after_seq >= 0:
                        replayed, _, gap, _ = pipeline.poll_events(server_id=server_id, after_seq=after_seq, limit=500)
                        for rev in replayed:
                            if (
                                rev.channel in allowed_chans
                                and authz.is_event_allowed(principal, rev, supervisor.resolve_cached_login_group)
                                and pipeline.matches_subscription_filter(
                                    sub, rev, supervisor.resolve_cached_login_group
                                )
                            ):
                                await outbound_q.put(
                                    {
                                        "op": "event",
                                        "event_id": rev.event_id,
                                        "server_id": rev.server_id,
                                        "seq": rev.seq,
                                        "ts_utc": rev.ts_utc.isoformat(),
                                        "channel": rev.channel,
                                        "event_type": rev.event_type,
                                        "subscription_id": sub_id,
                                        "scope": rev.scope.model_dump(),
                                        "data": rev.data,
                                    }
                                )

                    pipeline.register_subscription(sub)
                    subs[sub_id] = sub
                    sub_tasks[sub_id] = asyncio.create_task(_pump_sub_to_outbound(sub))
                    await outbound_q.put(
                        {
                            "op": "subscribed",
                            "request_id": req_id,
                            "subscription_id": sub_id,
                            "server_id": server_id,
                            "channels": sorted(allowed_chans),
                            "gap_detected": gap,
                        }
                    )
                    continue

                if op == "unsubscribe":
                    sub_id = str(msg.get("subscription_id", ""))
                    pipeline.unregister_subscription(sub_id)
                    subs.pop(sub_id, None)
                    t = sub_tasks.pop(sub_id, None)
                    if t is not None:
                        t.cancel()
                    await outbound_q.put({"op": "unsubscribed", "request_id": req_id, "subscription_id": sub_id})
                    continue

                # Any trading/write or unknown op rejected cleanly
                await outbound_q.put(
                    {
                        "op": "error",
                        "request_id": req_id,
                        "code": "READ_ONLY_MODE",
                        "message": "Operation not permitted in V1.0 read-only gateway.",
                    }
                )
        except WebSocketDisconnect:
            pass
        finally:
            stop_ev.set()
            cur = active_ws_counts.get(principal.client_id, 0)
            if cur <= 1:
                active_ws_counts.pop(principal.client_id, None)
            else:
                active_ws_counts[principal.client_id] = cur - 1
            for sub_id in list(subs.keys()):
                pipeline.unregister_subscription(sub_id)
            for t in sub_tasks.values():
                t.cancel()
            sender_task.cancel()

    return router
