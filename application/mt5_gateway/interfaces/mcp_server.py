"""Official Python MCP SDK (stdio) Read-Only Server sharing the Central Service Layer."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import datetime
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from mt5_gateway.core.errors import GatewayError
from mt5_gateway.security.auth import Authenticator, ClientPrincipal
from mt5_gateway.services.central import CentralGatewayService

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


def _iso_dt(raw: str) -> datetime:
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def build_mcp_server(
    auth: Authenticator,
    service: CentralGatewayService,
    api_key_provider: Callable[[], str | None],
) -> MCPServer:
    """Create a strictly read-only MCPServer wired to CentralGatewayService."""
    mcp = MCPServer(
        name="mt5-manager-gateway",
        instructions=(
            "Read-only MetaTrader 5 Manager monitoring and reporting gateway. "
            "Retrieving trading or account data grants zero trading, balance, or configuration write authority."
        ),
    )

    def _principal() -> ClientPrincipal:
        return auth.authenticate(api_key_provider(), peer_ip="127.0.0.1", interface="mcp")

    def _safe_json(obj: Any) -> str:
        return json.dumps(obj, indent=2, default=str, ensure_ascii=False)

    @mcp.tool(
        name="mt5_health_check",
        description="Read-only gateway liveness, license validity, and authorized server count.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def mt5_health_check() -> str:
        try:
            return _safe_json(service.get_readiness(_principal(), interface="mcp"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_list_servers",
        description="List MT5 servers and connection states authorized for this client (read-only).",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def mt5_list_servers(status: str | None = None) -> str:
        try:
            items, _ = service.list_servers(_principal(), status=status, interface="mcp")
            return _safe_json({"servers": [i.model_dump(mode="json") for i in items]})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_server_status",
        description="Retrieve live diagnostics, clock, and traffic counters for one authorized MT5 server.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_server_status(server_id: str) -> str:
        try:
            info = await service.get_server_detail(_principal(), server_id, interface="mcp")
            return _safe_json(info.model_dump(mode="json"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_user",
        description="Read live user profile (MTUser) for an authorized login. Read-only; excludes secrets.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_user(server_id: str, login: int) -> str:
        try:
            u = await service.get_user(_principal(), server_id, login, interface="mcp")
            return _safe_json(u.model_dump(mode="json"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_list_users_by_group",
        description="List authorized user profiles matching an MT5 group mask (paginated).",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_list_users_by_group(server_id: str, group: str, limit: int = 50, offset: int = 0) -> str:
        try:
            items, meta = await service.list_users(
                _principal(), server_id, group=group, limit=min(limit, 200), offset=offset, interface="mcp"
            )
            return _safe_json({"users": [u.model_dump(mode="json") for u in items], "pagination": meta.model_dump()})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_account",
        description="Read live balance, credit, equity, floating P&L, margin, and margin level (MTAccount).",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_account(server_id: str, login: int) -> str:
        try:
            acc = await service.get_account(_principal(), server_id, login, interface="mcp")
            return _safe_json(acc.model_dump(mode="json"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_list_groups",
        description="List MT5 group configurations authorized for this client.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_list_groups(server_id: str, mask: str = "*", limit: int = 100, offset: int = 0) -> str:
        try:
            items, meta = await service.list_groups(
                _principal(), server_id, mask=mask, limit=limit, offset=offset, interface="mcp"
            )
            return _safe_json({"groups": [g.model_dump(mode="json") for g in items], "pagination": meta.model_dump()})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_positions",
        description="Read currently open positions (MTPosition) for an authorized login or group. Read-only.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_positions(
        server_id: str,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> str:
        try:
            items, meta = await service.list_positions(
                _principal(),
                server_id,
                login=login,
                group=group,
                symbol=symbol,
                limit=limit,
                offset=offset,
                interface="mcp",
            )
            return _safe_json({"positions": items, "pagination": meta.model_dump()})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_orders",
        description="Read open/pending orders (MTOrder) for an authorized login or group. Read-only.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_orders(
        server_id: str,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> str:
        try:
            items, meta = await service.list_orders(
                _principal(),
                server_id,
                login=login,
                group=group,
                symbol=symbol,
                limit=limit,
                offset=offset,
                interface="mcp",
            )
            return _safe_json({"orders": items, "pagination": meta.model_dump()})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_order_history",
        description="Query authoritative historical orders over an ISO-8601 UTC date range.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_order_history(
        server_id: str,
        from_utc: str,
        to_utc: str,
        login: int | None = None,
        group: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> str:
        try:
            items, meta = await service.list_order_history(
                _principal(),
                server_id,
                from_utc=_iso_dt(from_utc),
                to_utc=_iso_dt(to_utc),
                login=login,
                group=group,
                limit=limit,
                offset=offset,
                interface="mcp",
            )
            return _safe_json({"orders": items, "pagination": meta.model_dump()})
        except (GatewayError, ValueError) as exc:
            return _safe_json({"error": {"message": str(exc)}})

    @mcp.tool(
        name="mt5_get_user_deals",
        description="Query authoritative historical deals (MTDeal) for one authorized login.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_user_deals(
        server_id: str, login: int, from_utc: str, to_utc: str, limit: int = 100, offset: int = 0
    ) -> str:
        try:
            items, meta = await service.list_deals(
                _principal(),
                server_id,
                from_utc=_iso_dt(from_utc),
                to_utc=_iso_dt(to_utc),
                login=login,
                limit=limit,
                offset=offset,
                interface="mcp",
            )
            return _safe_json({"deals": items, "pagination": meta.model_dump()})
        except (GatewayError, ValueError) as exc:
            return _safe_json({"error": {"message": str(exc)}})

    @mcp.tool(
        name="mt5_get_deals_by_group",
        description="Query authoritative historical deals across an authorized group over a UTC window.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_deals_by_group(
        server_id: str,
        group: str,
        from_utc: str,
        to_utc: str,
        symbol: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> str:
        try:
            items, meta = await service.list_deals(
                _principal(),
                server_id,
                from_utc=_iso_dt(from_utc),
                to_utc=_iso_dt(to_utc),
                group=group,
                symbol=symbol,
                limit=limit,
                offset=offset,
                interface="mcp",
            )
            return _safe_json({"deals": items, "pagination": meta.model_dump()})
        except (GatewayError, ValueError) as exc:
            return _safe_json({"error": {"message": str(exc)}})

    @mcp.tool(
        name="mt5_get_symbols",
        description="List authorized trading symbol specifications (MTConSymbol).",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_symbols(
        server_id: str, mask: str = "*", group: str | None = None, limit: int = 100, offset: int = 0
    ) -> str:
        try:
            items, meta = await service.list_symbols(
                _principal(), server_id, mask=mask, group=group, limit=limit, offset=offset, interface="mcp"
            )
            return _safe_json({"symbols": items, "pagination": meta.model_dump()})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_tick",
        description="Read latest market tick (and optional daily tick stat) for an authorized symbol.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_tick(server_id: str, symbol: str, include_stat: bool = False) -> str:
        try:
            p = _principal()
            tick = await service.get_tick(p, server_id, symbol, interface="mcp")
            stat = await service.get_tick_stat(p, server_id, symbol, interface="mcp") if include_stat else None
            return _safe_json({**tick, "stat": stat})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_market_book",
        description="Read Depth-of-Market order book snapshot (MTBook) for an authorized DOM-enabled symbol.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_market_book(server_id: str, symbol: str) -> str:
        try:
            return _safe_json(await service.get_market_book(_principal(), server_id, symbol, interface="mcp"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_exposure",
        description="Read MT5 server currency/symbol exposure snapshot (MTExposure) filtered by authorized symbols.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_exposure(server_id: str) -> str:
        try:
            return _safe_json({"exposure": await service.get_exposure_report(_principal(), server_id, interface="mcp")})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_dealing_summary",
        description="Read MT5 server dealing summary snapshot (MTSummary) filtered by authorized symbols.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_dealing_summary(server_id: str) -> str:
        try:
            return _safe_json({"summary": await service.get_dealing_summary(_principal(), server_id, interface="mcp")})
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_profit_loss",
        description="Compute authoritative realized P&L (from deals) and floating P&L (from positions) over a UTC window.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_profit_loss(
        server_id: str,
        from_utc: str,
        to_utc: str,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
    ) -> str:
        try:
            res = await service.get_pnl_report(
                _principal(),
                server_id,
                from_utc=_iso_dt(from_utc),
                to_utc=_iso_dt(to_utc),
                login=login,
                group=group,
                symbol=symbol,
                interface="mcp",
            )
            return _safe_json(res)
        except (GatewayError, ValueError) as exc:
            return _safe_json({"error": {"message": str(exc)}})

    @mcp.tool(
        name="mt5_get_account_summary",
        description="Consolidated live balance, credit, equity, floating P&L, margin, and open position count for a login.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_account_summary(server_id: str, login: int) -> str:
        try:
            return _safe_json(await service.get_account_summary(_principal(), server_id, login, interface="mcp"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_get_group_summary",
        description="Aggregated equity, balance, margin, floating P&L, and symbol exposure across an authorized group.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    async def mt5_get_group_summary(server_id: str, group: str) -> str:
        try:
            return _safe_json(await service.get_group_summary(_principal(), server_id, group, interface="mcp"))
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.tool(
        name="mt5_poll_events",
        description="Poll retained non-tick gateway events after after_seq for one authorized MT5 server.",
        annotations=READ_ONLY_ANNOTATIONS,
    )
    def mt5_poll_events(
        server_id: str, after_seq: int = 0, event_types: list[str] | None = None, limit: int = 100
    ) -> str:
        try:
            return _safe_json(
                service.poll_server_events(
                    _principal(), server_id, after_seq=after_seq, event_types=event_types, limit=limit, interface="mcp"
                )
            )
        except GatewayError as exc:
            return _safe_json({"error": {"code": exc.error_code, "message": exc.message}})

    @mcp.resource("mt5://servers", name="Authorized MT5 Servers", description="Read-only authorized server list")
    def res_servers() -> str:
        items, _ = service.list_servers(_principal(), interface="mcp")
        return _safe_json([i.model_dump(mode="json") for i in items])

    @mcp.resource(
        "mt5://servers/{server_id}/groups", name="Authorized MT5 Groups", description="Read-only group directory"
    )
    async def res_groups(server_id: str) -> str:
        items, _ = await service.list_groups(_principal(), server_id, interface="mcp")
        return _safe_json([g.model_dump(mode="json") for g in items])

    @mcp.resource(
        "mt5://servers/{server_id}/symbols", name="Authorized MT5 Symbols", description="Read-only symbol catalog"
    )
    async def res_symbols(server_id: str) -> str:
        items, _ = await service.list_symbols(_principal(), server_id, interface="mcp")
        return _safe_json(items)

    @mcp.prompt("risk_account_review", description="Guided read-only risk assessment for a single MT5 account")
    def prompt_risk_account_review(server_id: str, login: int) -> str:
        return (
            f"Perform a read-only risk review for login {login} on server '{server_id}'. "
            "Use mt5_get_account_summary, mt5_get_positions, and mt5_get_user_deals. "
            "Report balance, credit, equity, margin level, floating P&L, and concentration without recommending trade execution."
        )

    @mcp.prompt("group_exposure_brief", description="Guided read-only exposure briefing for an MT5 group")
    def prompt_group_exposure_brief(server_id: str, group: str) -> str:
        return (
            f"Summarize net symbol exposure and aggregate equity/margin health for group '{group}' on server '{server_id}' "
            "using mt5_get_group_summary and mt5_get_positions."
        )

    return mcp


def default_env_api_key_provider() -> str | None:
    return os.environ.get("MT5_GATEWAY_MCP_API_KEY")
