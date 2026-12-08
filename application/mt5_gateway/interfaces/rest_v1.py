"""Strictly Read-Only V1.0 REST API Router (/api/v1/*) — 36 GET-only endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, Path, Query, Request

from mt5_gateway import GATEWAY_MODE, __version__
from mt5_gateway.core.errors import ValidationError
from mt5_gateway.core.models import ApiEnvelope, PaginationMeta
from mt5_gateway.security.auth import Authenticator, ClientPrincipal
from mt5_gateway.services.central import CentralGatewayService

_SRV_PATTERN = r"^[a-z0-9][a-z0-9_-]{1,31}$"


def _parse_int_csv(raw: str | None, max_items: int = 200) -> list[int] | None:
    if not raw or not raw.strip():
        return None
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) > max_items:
        raise ValidationError(f"Maximum {max_items} logins allowed per query.")
    try:
        vals = [int(p) for p in parts]
    except ValueError as exc:
        raise ValidationError("logins must be a comma-separated list of integers.") from exc
    if any(v < 1 for v in vals):
        raise ValidationError("All login IDs must be >= 1.")
    return vals


def _parse_str_csv(raw: str | None) -> list[str] | None:
    if not raw or not raw.strip():
        return None
    return [p.strip() for p in raw.split(",") if p.strip()]


def _parse_cursors(raw: str | None) -> dict[str, int]:
    if not raw or not raw.strip():
        return {}
    out: dict[str, int] = {}
    for pair in raw.split(","):
        if ":" not in pair:
            raise ValidationError("cursors must use server_id:seq comma-separated format.")
        srv, seq_s = pair.split(":", 1)
        try:
            seq = int(seq_s.strip())
        except ValueError as exc:
            raise ValidationError("Cursor sequence must be an integer.") from exc
        if seq < 0:
            raise ValidationError("Cursor sequence must be >= 0.")
        out[srv.strip()] = seq
    return out


def _ok(request: Request, data: Any, pagination: PaginationMeta | None = None) -> ApiEnvelope[Any]:
    req_id = getattr(request.state, "request_id", f"req_{uuid.uuid4().hex[:16]}")
    return ApiEnvelope(request_id=req_id, data=data, pagination=pagination)


def create_rest_v1_router(auth: Authenticator, service: CentralGatewayService) -> APIRouter:
    """Create FastAPI router exposing strictly GET-only /api/v1/* endpoints."""
    router = APIRouter(prefix="/api/v1", tags=["MT5 Manager Gateway V1 (Read-Only)"])

    def _current_client(
        request: Request,
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> ClientPrincipal:
        token: str | None = None
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        elif x_api_key:
            token = x_api_key.strip()
        peer_ip = request.client.host if request.client else "0.0.0.0"
        xff = request.headers.get("x-forwarded-for")
        return auth.authenticate(token, peer_ip=peer_ip, x_forwarded_for=xff, interface="rest")

    # 1. Health & Client
    @router.get("/health")
    def health(request: Request) -> ApiEnvelope[dict[str, str]]:
        return _ok(request, {"gateway_status": "up", "version": __version__, "mode": GATEWAY_MODE})

    @router.get("/health/ready")
    def health_ready(request: Request, p: ClientPrincipal = Depends(_current_client)) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, service.get_readiness(p, interface="rest"))

    @router.get("/client/me")
    def client_me(request: Request, p: ClientPrincipal = Depends(_current_client)) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, service.get_client_me(p, interface="rest"))

    # 2. Servers
    @router.get("/servers")
    def list_servers(
        request: Request,
        status: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[Any]]:
        items, meta = service.list_servers(p, status=status, limit=limit, offset=offset, interface="rest")
        return _ok(request, [i.model_dump(mode="json") for i in items], meta)

    @router.get("/servers/{server_id}")
    async def get_server(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        info = await service.get_server_detail(p, server_id, interface="rest")
        return _ok(request, info.model_dump(mode="json"))

    @router.get("/servers/{server_id}/status")
    async def get_server_status(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        info = await service.get_server_detail(p, server_id, interface="rest")
        return _ok(request, info.model_dump(mode="json"))

    # 3. Users
    @router.get("/servers/{server_id}/users")
    async def list_users(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str | None = Query(default=None, max_length=128),
        logins: str | None = Query(default=None),
        sort_by: str | None = Query(default=None),
        sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_users(
            p,
            server_id,
            group=group,
            logins=_parse_int_csv(logins),
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, [u.model_dump(mode="json") for u in items], meta)

    @router.get("/servers/{server_id}/users/logins")
    async def list_user_logins(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str | None = Query(default=None, max_length=128),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, list[int]]]:
        items, meta = await service.list_user_logins(
            p, server_id, group=group, limit=limit, offset=offset, interface="rest"
        )
        return _ok(request, {"logins": items}, meta)

    @router.get("/servers/{server_id}/users/{login}")
    async def get_user(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Path(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        user = await service.get_user(p, server_id, login, interface="rest")
        return _ok(request, user.model_dump(mode="json"))

    # 4. Accounts
    @router.get("/servers/{server_id}/accounts")
    async def list_accounts(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str | None = Query(default=None, max_length=128),
        logins: str | None = Query(default=None),
        sort_by: str | None = Query(default=None),
        sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_accounts(
            p,
            server_id,
            group=group,
            logins=_parse_int_csv(logins),
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, [a.model_dump(mode="json") for a in items], meta)

    @router.get("/servers/{server_id}/accounts/{login}")
    async def get_account(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Path(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        acc = await service.get_account(p, server_id, login, interface="rest")
        return _ok(request, acc.model_dump(mode="json"))

    # 5. Groups
    @router.get("/servers/{server_id}/groups")
    async def list_groups(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        mask: str = Query(default="*", max_length=128),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_groups(p, server_id, mask=mask, limit=limit, offset=offset, interface="rest")
        return _ok(request, [g.model_dump(mode="json") for g in items], meta)

    @router.get("/servers/{server_id}/groups/{group_name:path}")
    async def get_group(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group_name: str = Path(..., min_length=1, max_length=128),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        grp = await service.get_group(p, server_id, group_name, interface="rest")
        return _ok(request, grp.model_dump(mode="json"))

    # 6. Positions
    @router.get("/servers/{server_id}/positions")
    async def list_positions(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str | None = Query(default=None, max_length=128),
        logins: str | None = Query(default=None),
        symbol: str | None = Query(default=None, max_length=64),
        sort_by: str | None = Query(default=None),
        sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_positions(
            p,
            server_id,
            group=group,
            logins=_parse_int_csv(logins),
            symbol=symbol,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/positions/{ticket}")
    async def get_position(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        ticket: int = Path(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_position_by_ticket(p, server_id, ticket, interface="rest"))

    @router.get("/servers/{server_id}/accounts/{login}/positions")
    async def list_account_positions(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Path(..., ge=1),
        symbol: str | None = Query(default=None, max_length=64),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_positions(
            p, server_id, login=login, symbol=symbol, limit=limit, offset=offset, interface="rest"
        )
        return _ok(request, items, meta)

    # 7. Orders (note static /orders/history before /orders/{ticket})
    @router.get("/servers/{server_id}/orders/history")
    async def list_order_history(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        login: int | None = Query(default=None, ge=1),
        group: str | None = Query(default=None, max_length=128),
        symbol: str | None = Query(default=None, max_length=64),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_order_history(
            p,
            server_id,
            from_utc=from_utc,
            to_utc=to_utc,
            login=login,
            group=group,
            symbol=symbol,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/orders")
    async def list_orders(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str | None = Query(default=None, max_length=128),
        logins: str | None = Query(default=None),
        symbol: str | None = Query(default=None, max_length=64),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_orders(
            p,
            server_id,
            group=group,
            logins=_parse_int_csv(logins),
            symbol=symbol,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/orders/{ticket}")
    async def get_order(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        ticket: int = Path(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_order_by_ticket(p, server_id, ticket, interface="rest"))

    @router.get("/servers/{server_id}/accounts/{login}/orders")
    async def list_account_orders(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Path(..., ge=1),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_orders(p, server_id, login=login, limit=limit, offset=offset, interface="rest")
        return _ok(request, items, meta)

    # 8. Deals
    @router.get("/servers/{server_id}/deals")
    async def list_deals(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        group: str | None = Query(default=None, max_length=128),
        logins: str | None = Query(default=None),
        symbol: str | None = Query(default=None, max_length=64),
        action: int | None = Query(default=None),
        sort_by: str | None = Query(default=None),
        sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_deals(
            p,
            server_id,
            from_utc=from_utc,
            to_utc=to_utc,
            group=group,
            logins=_parse_int_csv(logins),
            symbol=symbol,
            action=action,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/deals/{ticket}")
    async def get_deal(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        ticket: int = Path(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_deal_by_ticket(p, server_id, ticket, interface="rest"))

    @router.get("/servers/{server_id}/accounts/{login}/deals")
    async def list_account_deals(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Path(..., ge=1),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        action: int | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_deals(
            p,
            server_id,
            from_utc=from_utc,
            to_utc=to_utc,
            login=login,
            action=action,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    # 9. Symbols
    @router.get("/servers/{server_id}/symbols")
    async def list_symbols(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        mask: str = Query(default="*", max_length=128),
        group: str | None = Query(default=None, max_length=128),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.list_symbols(
            p, server_id, mask=mask, group=group, limit=limit, offset=offset, interface="rest"
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/symbols/{symbol}")
    async def get_symbol(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Path(..., min_length=1, max_length=64),
        group: str | None = Query(default=None, max_length=128),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_symbol(p, server_id, symbol, group=group, interface="rest"))

    # 10. Prices (static /prices/bars and /prices/ticks/history before /prices/{symbol})
    @router.get("/servers/{server_id}/prices/bars")
    async def get_bars(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Query(..., max_length=64),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.get_chart_bars(
            p, server_id, symbol=symbol, from_utc=from_utc, to_utc=to_utc, limit=limit, offset=offset, interface="rest"
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/prices/ticks/history")
    async def get_tick_history(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Query(..., max_length=64),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.get_tick_history(
            p, server_id, symbol=symbol, from_utc=from_utc, to_utc=to_utc, limit=limit, offset=offset, interface="rest"
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/prices/{symbol}/stat")
    async def get_tick_stat(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Path(..., min_length=1, max_length=64),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_tick_stat(p, server_id, symbol, interface="rest"))

    @router.get("/servers/{server_id}/prices/{symbol}/book")
    async def get_market_book(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Path(..., min_length=1, max_length=64),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_market_book(p, server_id, symbol, interface="rest"))

    @router.get("/servers/{server_id}/prices/{symbol}")
    async def get_tick(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        symbol: str = Path(..., min_length=1, max_length=64),
        group: str | None = Query(default=None, max_length=128),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_tick(p, server_id, symbol, group=group, interface="rest"))

    # 11. Reports
    @router.get("/servers/{server_id}/reports/account-summary")
    async def report_account_summary(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        login: int = Query(..., ge=1),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_account_summary(p, server_id, login, interface="rest"))

    @router.get("/servers/{server_id}/reports/group-summary")
    async def report_group_summary(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        group: str = Query(..., max_length=128),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(request, await service.get_group_summary(p, server_id, group, interface="rest"))

    @router.get("/servers/{server_id}/reports/pnl")
    async def report_pnl(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        login: int | None = Query(default=None, ge=1),
        group: str | None = Query(default=None, max_length=128),
        symbol: str | None = Query(default=None, max_length=64),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(
            request,
            await service.get_pnl_report(
                p,
                server_id,
                from_utc=from_utc,
                to_utc=to_utc,
                login=login,
                group=group,
                symbol=symbol,
                interface="rest",
            ),
        )

    @router.get("/servers/{server_id}/reports/volume")
    async def report_volume(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        login: int | None = Query(default=None, ge=1),
        group: str | None = Query(default=None, max_length=128),
        symbol: str | None = Query(default=None, max_length=64),
        group_by: str = Query(default="symbol", pattern="^(symbol|login)$"),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        return _ok(
            request,
            await service.get_volume_report(
                p,
                server_id,
                from_utc=from_utc,
                to_utc=to_utc,
                login=login,
                group=group,
                symbol=symbol,
                group_by=group_by,
                limit=limit,
                offset=offset,
                interface="rest",
            ),
        )

    @router.get("/servers/{server_id}/reports/daily")
    async def report_daily(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        from_utc: datetime = Query(...),
        to_utc: datetime = Query(...),
        login: int | None = Query(default=None, ge=1),
        group: str | None = Query(default=None, max_length=128),
        light: bool = Query(default=False),
        limit: int = Query(default=100, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        items, meta = await service.get_daily_report(
            p,
            server_id,
            from_utc=from_utc,
            to_utc=to_utc,
            login=login,
            group=group,
            light=light,
            limit=limit,
            offset=offset,
            interface="rest",
        )
        return _ok(request, items, meta)

    @router.get("/servers/{server_id}/reports/exposure")
    async def report_exposure(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        return _ok(request, await service.get_exposure_report(p, server_id, interface="rest"))

    @router.get("/servers/{server_id}/reports/summary")
    async def report_summary(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[list[dict[str, Any]]]:
        return _ok(request, await service.get_dealing_summary(p, server_id, interface="rest"))

    # 12. Events Polling
    @router.get("/events/poll")
    def poll_all_events(
        request: Request,
        cursors: str | None = Query(default=None),
        event_types: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        res = service.poll_all_servers_events(
            p, cursors=_parse_cursors(cursors), event_types=_parse_str_csv(event_types), limit=limit, interface="rest"
        )
        return _ok(request, res)

    @router.get("/servers/{server_id}/events/poll")
    def poll_server_events(
        request: Request,
        server_id: str = Path(..., pattern=_SRV_PATTERN),
        after_seq: int = Query(default=0, ge=0),
        event_types: str | None = Query(default=None),
        login: int | None = Query(default=None, ge=1),
        group: str | None = Query(default=None, max_length=128),
        limit: int = Query(default=100, ge=1, le=500),
        p: ClientPrincipal = Depends(_current_client),
    ) -> ApiEnvelope[dict[str, Any]]:
        res = service.poll_server_events(
            p,
            server_id,
            after_seq=after_seq,
            event_types=_parse_str_csv(event_types),
            login=login,
            group=group,
            limit=limit,
            interface="rest",
        )
        return _ok(request, res)

    return router
