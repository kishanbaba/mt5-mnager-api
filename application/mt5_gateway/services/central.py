"""Central V1.0 Read-Only Service Layer shared identically by REST, WebSocket, and MCP."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from mt5_gateway.core.config_schemas import SERVER_ID_RE, ApplicationConfig, ServerScopePolicy
from mt5_gateway.core.errors import AuthorizationError, LicenseError, NotFoundError, ValidationError
from mt5_gateway.core.models import (
    AccountMetrics,
    GatewayEvent,
    GroupInfo,
    PaginationMeta,
    ServerPublicInfo,
    UserProfile,
)
from mt5_gateway.engine.event_pipeline import EventPipeline
from mt5_gateway.engine.supervisor import WorkerSupervisor
from mt5_gateway.security.auth import ClientPrincipal
from mt5_gateway.security.authorization import AuthorizationService, mt5_wildcard_match
from mt5_gateway.security.licensing import OfflineLicenseVerifier


def sort_items(
    items: list[Any],
    sort_by: str | None,
    sort_order: str = "asc",
    allowed_fields: set[str] | None = None,
) -> list[Any]:
    """Deterministic sorting for dict or Pydantic BaseModel collections."""
    if not sort_by:
        return items
    if allowed_fields is not None and sort_by not in allowed_fields:
        raise ValidationError(f"Unsupported sort_by field '{sort_by}'. Allowed: {sorted(allowed_fields)}")
    reverse = sort_order.lower() == "desc"

    def _key(obj: Any) -> Any:
        val = obj.get(sort_by) if isinstance(obj, dict) else getattr(obj, sort_by, None)
        return (val is None, val if val is not None else "")

    return sorted(items, key=_key, reverse=reverse)


def paginate(items: list[Any], limit: int, offset: int) -> tuple[list[Any], PaginationMeta]:
    total = len(items)
    sliced = items[offset : offset + limit]
    return sliced, PaginationMeta(
        limit=limit,
        offset=offset,
        returned=len(sliced),
        total=total,
        has_more=(offset + len(sliced)) < total,
    )


class CentralGatewayService:
    """Single read-only business service and authorization facade."""

    def __init__(
        self,
        app_config: ApplicationConfig,
        supervisor: WorkerSupervisor,
        authorization: AuthorizationService,
        license_verifier: OfflineLicenseVerifier,
        event_pipeline: EventPipeline,
    ) -> None:
        self._cfg = app_config
        self._sup = supervisor
        self._authz = authorization
        self._license = license_verifier
        self._events = event_pipeline

    def _validate_date_range(self, from_utc: datetime, to_utc: datetime, max_days: int | None = None) -> tuple[datetime, datetime]:
        f = from_utc.astimezone(UTC) if from_utc.tzinfo else from_utc.replace(tzinfo=UTC)
        t = to_utc.astimezone(UTC) if to_utc.tzinfo else to_utc.replace(tzinfo=UTC)
        if t < f:
            raise ValidationError("to_utc must be greater than or equal to from_utc.")
        cap = max_days if max_days is not None else self._cfg.max_history_window_days
        if cap is not None and (t - f) > timedelta(days=cap):
            raise ValidationError(f"Requested date range exceeds maximum allowed window of {cap} days.")
        return f, t

    def _validate_server_id(self, server_id: str) -> None:
        if not SERVER_ID_RE.match(server_id):
            raise ValidationError("Invalid server_id format; must match ^[a-z0-9][a-z0-9_-]{1,31}$.")

    def _validate_explicit_group(self, scope: ServerScopePolicy, group: str | None) -> None:
        if not group:
            return
        if any(mt5_wildcard_match(dg, group) for dg in scope.denied_groups):
            raise AuthorizationError("Requested group is explicitly denied.")
        if scope.allowed_groups and any(
            mt5_wildcard_match(ag, group) or mt5_wildcard_match(group, ag) for ag in scope.allowed_groups
        ):
            return
        if not scope.allowed_logins:
            raise AuthorizationError("Requested group is outside client scope.")

    def _validate_explicit_logins(
        self, scope: ServerScopePolicy, logins: list[int] | None, login_groups: dict[int, str]
    ) -> None:
        if not logins:
            return
        for lid in logins:
            if not self._authz.is_login_and_group_allowed(scope, login=lid, group=login_groups.get(lid)):
                raise AuthorizationError(f"Requested login {lid} is outside client scope.")

    def _validate_explicit_symbol(self, scope: ServerScopePolicy, symbol: str | None) -> None:
        if symbol and not self._authz.is_symbol_allowed(scope, symbol):
            raise AuthorizationError(f"Requested symbol '{symbol}' is outside client scope.")

    def _is_row_symbol_allowed(self, scope: ServerScopePolicy, symbol: str | None) -> bool:
        if not symbol:
            return True
        return self._authz.is_symbol_allowed(scope, symbol)

    def _check_operational_license(self) -> None:
        """Per OD-06: valid license required to establish/query live MT5 connections; invalid enters degraded mode."""
        lic = self._license.get_status()
        if not lic["valid"]:
            raise LicenseError(
                f"Gateway is in read-only degraded mode ({lic.get('reason', 'invalid_license')}): "
                "new MT5 server connections are disabled; monitoring and cached event recovery remain available."
            )
        enabled_count = sum(1 for s in self._sup.list_server_statuses() if s.state != "disabled")
        self._license.assert_valid_for_servers(enabled_count)

    async def _resolve_user_map(self, server_id: str, group: str | None = None) -> dict[int, str]:
        users = await self._sup.call(server_id, "list_users", {"group": group or "*"})
        self._sup.update_login_group_cache(server_id, users)
        return {int(u["login"]): str(u["group"]) for u in users}

    async def _authorize_single_login(
        self,
        principal: ClientPrincipal,
        server_id: str,
        login: int,
        action: str,
    ) -> tuple[UserProfile, Any]:
        raw_user = await self._sup.call(server_id, "get_user", {"login": login})
        user = UserProfile.model_validate(raw_user)
        self._sup.update_login_group_cache(server_id, [raw_user])
        scope = self._authz.assert_login_and_group_allowed(
            principal, server_id, login=user.login, group=user.group, action=action
        )
        return user, scope

    # ---------------- Health & Client ----------------

    def get_readiness(self, principal: ClientPrincipal, *, interface: str = "rest") -> dict[str, Any]:
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "servers:read")
        lic = self._license.get_status()
        allowed_ids = set(principal.policy.server_scopes.keys())
        servers = self._sup.list_server_statuses(allowed_ids)
        connected = sum(1 for s in servers if s.state == "connected")
        return {
            "ready": bool(lic["valid"]) and connected > 0,
            "license_valid": bool(lic["valid"]),
            "degraded_mode": bool(lic.get("degraded_mode", False)),
            "authorized_servers_connected": connected,
            "authorized_servers_total": len(servers),
        }

    def get_client_me(self, principal: ClientPrincipal, *, interface: str = "rest") -> dict[str, Any]:
        self._authz.assert_interface(principal, interface)
        return {
            "client_id": principal.client_id,
            "name": principal.name,
            "capabilities": list(principal.policy.capabilities),
            "interfaces": principal.policy.interfaces.model_dump(),
            "authorized_servers": sorted(principal.policy.server_scopes.keys()),
            "expires_at_utc": (
                principal.record.expires_at_utc.isoformat() if principal.record.expires_at_utc else None
            ),
        }

    # ---------------- Servers ----------------

    def list_servers(
        self,
        principal: ClientPrincipal,
        *,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[ServerPublicInfo], PaginationMeta]:
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "servers:read")
        allowed_ids = set(principal.policy.server_scopes.keys())
        items = self._sup.list_server_statuses(allowed_ids)
        if status:
            items = [s for s in items if s.state == status]
        return paginate(items, limit, offset)

    async def get_server_detail(
        self, principal: ClientPrincipal, server_id: str, *, interface: str = "rest"
    ) -> ServerPublicInfo:
        self._validate_server_id(server_id)
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "servers:read")
        self._authz.get_server_scope(principal, server_id, "servers:read")
        items = self._sup.list_server_statuses({server_id})
        if not items:
            raise NotFoundError(f"Unknown server_id: {server_id}")
        info = items[0]
        if info.state == "connected" and self._license.get_status()["valid"]:
            st = await self._sup.call(server_id, "get_status")
            info = info.model_copy(
                update={
                    "bytes_read": st.get("bytes_read", 0),
                    "bytes_sent": st.get("bytes_sent", 0),
                    "server_time": st.get("server_time"),
                }
            )
        return info

    # ---------------- Users & Accounts ----------------

    async def get_user(
        self, principal: ClientPrincipal, server_id: str, login: int, *, interface: str = "rest"
    ) -> UserProfile:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "users:read")
        user, scope = await self._authorize_single_login(principal, server_id, login, "users:read")
        return self._authz.apply_pii_policy(user, scope)

    async def list_users(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        group: str | None = None,
        logins: list[int] | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[UserProfile], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "users:read")
        scope = self._authz.get_server_scope(principal, server_id, "users:read")
        self._validate_explicit_group(scope, group)
        raw_users = await self._sup.call(server_id, "list_users", {"group": group or "*", "logins": logins})
        self._sup.update_login_group_cache(server_id, raw_users)
        login_groups = {int(u["login"]): str(u["group"]) for u in raw_users}
        if logins:
            self._validate_explicit_logins(scope, logins, login_groups)

        authorized: list[UserProfile] = []
        for raw in raw_users:
            u = UserProfile.model_validate(raw)
            if self._authz.is_login_and_group_allowed(scope, login=u.login, group=u.group):
                authorized.append(self._authz.apply_pii_policy(u, scope))
        authorized = sort_items(authorized, sort_by, sort_order, {"login", "name", "group", "balance", "leverage"})
        return paginate(authorized, limit, offset)

    async def list_user_logins(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        group: str | None = None,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[int], PaginationMeta]:
        users, _ = await self.list_users(
            principal, server_id, group=group, limit=100_000, offset=0, interface=interface
        )
        return paginate([u.login for u in users], limit, offset)

    async def get_account(
        self, principal: ClientPrincipal, server_id: str, login: int, *, interface: str = "rest"
    ) -> AccountMetrics:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "accounts:read")
        await self._authorize_single_login(principal, server_id, login, "accounts:read")
        raw_acc = await self._sup.call(server_id, "get_account", {"login": login})
        return AccountMetrics.model_validate(raw_acc)

    async def list_accounts(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        group: str | None = None,
        logins: list[int] | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[AccountMetrics], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "accounts:read")
        scope = self._authz.get_server_scope(principal, server_id, "accounts:read")
        self._validate_explicit_group(scope, group)
        login_groups = await self._resolve_user_map(server_id, group)
        if logins:
            self._validate_explicit_logins(scope, logins, login_groups)
        raw_accounts = await self._sup.call(server_id, "list_accounts", {"group": group or "*", "logins": logins})

        authorized: list[AccountMetrics] = []
        for raw in raw_accounts:
            acc = AccountMetrics.model_validate(raw)
            grp = login_groups.get(acc.login)
            if self._authz.is_login_and_group_allowed(scope, login=acc.login, group=grp):
                authorized.append(acc)
        authorized = sort_items(authorized, sort_by, sort_order, {"login", "balance", "equity", "margin", "margin_level", "floating_pnl"})
        return paginate(authorized, limit, offset)

    # ---------------- Groups ----------------

    async def list_groups(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        mask: str = "*",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[GroupInfo], PaginationMeta]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "groups:read")
        scope = self._authz.get_server_scope(principal, server_id, "groups:read")
        raw_groups = await self._sup.call(server_id, "list_groups", {"mask": mask})
        filtered: list[GroupInfo] = []
        for raw in raw_groups:
            g = GroupInfo.model_validate(raw)
            if not any(mt5_wildcard_match(dg, g.group) for dg in scope.denied_groups) and any(
                mt5_wildcard_match(ag, g.group) for ag in scope.allowed_groups
            ):
                filtered.append(g)
        return paginate(filtered, limit, offset)

    async def get_group(
        self, principal: ClientPrincipal, server_id: str, group_name: str, *, interface: str = "rest"
    ) -> GroupInfo:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "groups:read")
        self._authz.assert_group_allowed(principal, server_id, group_name, "groups:read")
        raw = await self._sup.call(server_id, "get_group", {"group": group_name})
        return GroupInfo.model_validate(raw)

    # ---------------- Positions, Orders, Deals ----------------

    async def list_positions(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        login: int | None = None,
        group: str | None = None,
        logins: list[int] | None = None,
        symbol: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "positions:read")
        scope = self._authz.get_server_scope(principal, server_id, "positions:read")
        self._validate_explicit_group(scope, group)
        self._validate_explicit_symbol(scope, symbol)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "positions:read")
        login_groups = await self._resolve_user_map(server_id, group)
        if logins:
            self._validate_explicit_logins(scope, logins, login_groups)
        raw = await self._sup.call(
            server_id, "list_positions", {"login": login, "group": group, "logins": logins, "symbol": symbol}
        )
        filtered = [
            p
            for p in raw
            if self._authz.is_login_and_group_allowed(
                scope, login=int(p["login"]), group=login_groups.get(int(p["login"]))
            )
            and self._is_row_symbol_allowed(scope, str(p.get("symbol") or ""))
        ]
        filtered = sort_items(filtered, sort_by, sort_order, {"position_ticket", "login", "symbol", "volume", "profit", "time_create_msc"})
        return paginate(filtered, limit, offset)

    async def get_position_by_ticket(
        self, principal: ClientPrincipal, server_id: str, ticket: int, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "positions:read")
        scope = self._authz.get_server_scope(principal, server_id, "positions:read")
        pos = await self._sup.call(server_id, "get_position_by_ticket", {"ticket": ticket})
        await self._authorize_single_login(principal, server_id, int(pos["login"]), "positions:read")
        self._validate_explicit_symbol(scope, str(pos.get("symbol") or ""))
        return pos

    async def list_orders(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        login: int | None = None,
        group: str | None = None,
        logins: list[int] | None = None,
        symbol: str | None = None,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "orders:read")
        scope = self._authz.get_server_scope(principal, server_id, "orders:read")
        self._validate_explicit_group(scope, group)
        self._validate_explicit_symbol(scope, symbol)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "orders:read")
        login_groups = await self._resolve_user_map(server_id, group)
        if logins:
            self._validate_explicit_logins(scope, logins, login_groups)
        raw = await self._sup.call(
            server_id, "list_orders", {"login": login, "group": group, "logins": logins, "symbol": symbol}
        )
        filtered = [
            o
            for o in raw
            if self._authz.is_login_and_group_allowed(
                scope, login=int(o["login"]), group=login_groups.get(int(o["login"]))
            )
            and self._is_row_symbol_allowed(scope, str(o.get("symbol") or ""))
        ]
        return paginate(filtered, limit, offset)

    async def get_order_by_ticket(
        self, principal: ClientPrincipal, server_id: str, ticket: int, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "orders:read")
        scope = self._authz.get_server_scope(principal, server_id, "orders:read")
        order = await self._sup.call(server_id, "get_order", {"ticket": ticket})
        await self._authorize_single_login(principal, server_id, int(order["login"]), "orders:read")
        self._validate_explicit_symbol(scope, str(order.get("symbol") or ""))
        return order

    async def list_order_history(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        from_utc: datetime,
        to_utc: datetime,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "orders:read")
        scope = self._authz.get_server_scope(principal, server_id, "orders:read")
        self._validate_explicit_group(scope, group)
        self._validate_explicit_symbol(scope, symbol)
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "orders:read")
        login_groups = await self._resolve_user_map(server_id, group)
        raw = await self._sup.call(
            server_id,
            "list_order_history",
            {"from_utc": f_dt.isoformat(), "to_utc": t_dt.isoformat(), "login": login, "group": group, "symbol": symbol},
        )
        filtered = [
            o
            for o in raw
            if self._authz.is_login_and_group_allowed(
                scope, login=int(o["login"]), group=login_groups.get(int(o["login"]))
            )
            and self._is_row_symbol_allowed(scope, str(o.get("symbol") or ""))
        ]
        return paginate(filtered, limit, offset)

    async def list_deals(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        from_utc: datetime,
        to_utc: datetime,
        login: int | None = None,
        group: str | None = None,
        logins: list[int] | None = None,
        symbol: str | None = None,
        action: int | None = None,
        sort_by: str | None = None,
        sort_order: str = "asc",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "deals:read")
        scope = self._authz.get_server_scope(principal, server_id, "deals:read")
        self._validate_explicit_group(scope, group)
        self._validate_explicit_symbol(scope, symbol)
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "deals:read")
        login_groups = await self._resolve_user_map(server_id, group)
        if logins:
            self._validate_explicit_logins(scope, logins, login_groups)
        raw = await self._sup.call(
            server_id,
            "list_deals",
            {
                "from_utc": f_dt.isoformat(),
                "to_utc": t_dt.isoformat(),
                "login": login,
                "group": group,
                "logins": logins,
                "symbol": symbol,
            },
        )
        filtered = [
            d
            for d in raw
            if (action is None or int(d["action"]) == action)
            and self._authz.is_login_and_group_allowed(
                scope, login=int(d["login"]), group=login_groups.get(int(d["login"]))
            )
            and self._is_row_symbol_allowed(scope, str(d.get("symbol") or ""))
        ]
        filtered = sort_items(filtered, sort_by, sort_order, {"deal_ticket", "login", "symbol", "volume", "profit", "time_msc"})
        return paginate(filtered, limit, offset)

    async def get_deal_by_ticket(
        self, principal: ClientPrincipal, server_id: str, ticket: int, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._validate_server_id(server_id)
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "deals:read")
        scope = self._authz.get_server_scope(principal, server_id, "deals:read")
        deal = await self._sup.call(server_id, "get_deal", {"ticket": ticket})
        await self._authorize_single_login(principal, server_id, int(deal["login"]), "deals:read")
        self._validate_explicit_symbol(scope, str(deal.get("symbol") or ""))
        return deal

    # ---------------- Symbols & Prices ----------------

    async def list_symbols(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        mask: str = "*",
        group: str | None = None,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "symbols:read")
        scope = self._authz.get_server_scope(principal, server_id, "symbols:read")
        if group:
            self._authz.assert_group_allowed(principal, server_id, group, "symbols:read")
        raw = await self._sup.call(server_id, "list_symbols", {"mask": mask, "group": group})
        filtered = [s for s in raw if self._authz.is_symbol_allowed(scope, str(s["symbol"]))]
        return paginate(filtered, limit, offset)

    async def get_symbol(
        self,
        principal: ClientPrincipal,
        server_id: str,
        symbol: str,
        *,
        group: str | None = None,
        interface: str = "rest",
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "symbols:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "symbols:read")
        if group:
            self._authz.assert_group_allowed(principal, server_id, group, "symbols:read")
        return await self._sup.call(server_id, "get_symbol", {"symbol": symbol, "group": group})

    async def get_tick(
        self,
        principal: ClientPrincipal,
        server_id: str,
        symbol: str,
        *,
        group: str | None = None,
        interface: str = "rest",
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "prices:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "prices:read")
        return await self._sup.call(server_id, "get_tick", {"symbol": symbol, "group": group})

    async def get_tick_stat(
        self, principal: ClientPrincipal, server_id: str, symbol: str, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "prices:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "prices:read")
        return await self._sup.call(server_id, "get_tick_stat", {"symbol": symbol})

    async def get_chart_bars(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        symbol: str,
        from_utc: datetime,
        to_utc: datetime,
        limit: int = 500,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "prices:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "prices:read")
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        raw = await self._sup.call(
            server_id,
            "get_chart_bars",
            {"symbol": symbol, "from_utc": f_dt.isoformat(), "to_utc": t_dt.isoformat()},
        )
        return paginate(raw, limit, offset)

    async def get_tick_history(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        symbol: str,
        from_utc: datetime,
        to_utc: datetime,
        limit: int = 500,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "prices:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "prices:read")
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        raw = await self._sup.call(
            server_id,
            "get_tick_history",
            {"symbol": symbol, "from_utc": f_dt.isoformat(), "to_utc": t_dt.isoformat()},
        )
        return paginate(raw, limit, offset)

    async def get_market_book(
        self, principal: ClientPrincipal, server_id: str, symbol: str, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "prices:read")
        self._authz.assert_symbol_allowed(principal, server_id, symbol, "prices:read")
        return await self._sup.call(server_id, "get_market_book", {"symbol": symbol})

    # ---------------- Authoritative Reports ----------------

    async def get_account_summary(
        self, principal: ClientPrincipal, server_id: str, login: int, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        user, _ = await self._authorize_single_login(principal, server_id, login, "reports:read")
        acc = await self._sup.call(server_id, "get_account", {"login": login})
        positions = await self._sup.call(server_id, "list_positions", {"login": login})
        grp_info = await self._sup.call(server_id, "get_group", {"group": user.group})
        return {
            "login": login,
            "group": user.group,
            "currency": grp_info["currency"],
            "balance": float(acc["balance"]),
            "credit": float(acc["credit"]),
            "equity": float(acc["equity"]),
            "floating_pnl": float(acc["floating_pnl"]),
            "margin": float(acc["margin"]),
            "free_margin": float(acc["margin_free"]),
            "margin_level": float(acc["margin_level"]),
            "open_positions_count": len(positions),
            "total_open_volume": sum(int(p["volume"]) for p in positions),
        }

    async def get_group_summary(
        self, principal: ClientPrincipal, server_id: str, group: str, *, interface: str = "rest"
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        self._authz.assert_group_allowed(principal, server_id, group, "reports:read")
        scope = self._authz.get_server_scope(principal, server_id, "reports:read")
        login_groups = await self._resolve_user_map(server_id, group)
        raw_accounts = await self._sup.call(server_id, "list_accounts", {"group": group})
        raw_positions = await self._sup.call(server_id, "list_positions", {"group": group})

        accs = [
            a
            for a in raw_accounts
            if self._authz.is_login_and_group_allowed(scope, login=int(a["login"]), group=login_groups.get(int(a["login"])))
        ]
        poss = [
            p
            for p in raw_positions
            if self._authz.is_login_and_group_allowed(scope, login=int(p["login"]), group=login_groups.get(int(p["login"])))
        ]
        by_sym: dict[str, dict[str, Any]] = {}
        for p in poss:
            s = str(p["symbol"])
            b = by_sym.setdefault(s, {"symbol": s, "open_positions": 0, "total_volume": 0, "floating_pnl": 0.0})
            b["open_positions"] += 1
            b["total_volume"] += int(p["volume"])
            b["floating_pnl"] += float(p["profit"])

        return {
            "group": group,
            "account_count": len(accs),
            "total_balance": round(sum(float(a["balance"]) for a in accs), 6),
            "total_credit": round(sum(float(a["credit"]) for a in accs), 6),
            "total_equity": round(sum(float(a["equity"]) for a in accs), 6),
            "total_floating_pnl": round(sum(float(a["floating_pnl"]) for a in accs), 6),
            "total_margin": round(sum(float(a["margin"]) for a in accs), 6),
            "total_free_margin": round(sum(float(a["margin_free"]) for a in accs), 6),
            "open_positions_count": len(poss),
            "by_symbol_exposure": list(by_sym.values()),
        }

    async def get_pnl_report(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        from_utc: datetime,
        to_utc: datetime,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        interface: str = "rest",
    ) -> dict[str, Any]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        scope = self._authz.get_server_scope(principal, server_id, "reports:read")
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "reports:read")
        login_groups = await self._resolve_user_map(server_id, group)

        deals = await self._sup.call(
            server_id,
            "list_deals",
            {"from_utc": f_dt.isoformat(), "to_utc": t_dt.isoformat(), "login": login, "group": group, "symbol": symbol},
        )
        poss = await self._sup.call(server_id, "list_positions", {"login": login, "group": group, "symbol": symbol})

        auth_deals = [
            d
            for d in deals
            if self._authz.is_login_and_group_allowed(scope, login=int(d["login"]), group=login_groups.get(int(d["login"])))
        ]
        auth_poss = [
            p
            for p in poss
            if self._authz.is_login_and_group_allowed(scope, login=int(p["login"]), group=login_groups.get(int(p["login"])))
        ]

        # Separate trade deals (Action 0=BUY, 1=SELL) from balance/credit actions (Action 2=BALANCE, 3=CREDIT)
        trade_deals = [d for d in auth_deals if int(d["action"]) in (0, 1)]
        bal_deals = [d for d in auth_deals if int(d["action"]) == 2]
        cred_deals = [d for d in auth_deals if int(d["action"]) == 3]

        realized = sum(float(d["profit"]) for d in trade_deals)
        comm = sum(float(d["commission"]) for d in trade_deals)
        fee = sum(float(d["fee"]) for d in trade_deals)
        storage = sum(float(d["storage"]) for d in trade_deals)
        deposits = sum(float(d["profit"]) for d in bal_deals if float(d["profit"]) > 0)
        withdrawals = sum(float(d["profit"]) for d in bal_deals if float(d["profit"]) < 0)
        credit_delta = sum(float(d["profit"]) for d in cred_deals)
        floating = sum(float(p["profit"]) + float(p["storage"]) for p in auth_poss)

        return {
            "period_from_utc": f_dt.isoformat(),
            "period_to_utc": t_dt.isoformat(),
            "realized_pnl": round(realized, 6),
            "commission": round(comm, 6),
            "fee": round(fee, 6),
            "swap_storage": round(storage, 6),
            "net_realized_pnl": round(realized + comm + fee + storage, 6),
            "balance_deposits": round(deposits, 6),
            "balance_withdrawals": round(withdrawals, 6),
            "credit_delta": round(credit_delta, 6),
            "current_floating_pnl": round(floating, 6),
            "deal_count": len(trade_deals),
        }

    async def get_volume_report(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        from_utc: datetime,
        to_utc: datetime,
        login: int | None = None,
        group: str | None = None,
        symbol: str | None = None,
        group_by: str = "symbol",
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> dict[str, Any]:
        self._authz.assert_capability(principal, "reports:read")
        deals, _ = await self.list_deals(
            principal,
            server_id,
            from_utc=from_utc,
            to_utc=to_utc,
            login=login,
            group=group,
            symbol=symbol,
            limit=500_000,
            offset=0,
            interface=interface,
        )
        trade_deals = [d for d in deals if int(d["action"]) in (0, 1)]
        buckets: dict[str, dict[str, Any]] = {}
        for d in trade_deals:
            key = str(d["login"]) if group_by == "login" else str(d["symbol"])
            b = buckets.setdefault(
                key, {"key": key, "buy_volume": 0, "sell_volume": 0, "total_volume": 0, "total_volume_ext": 0, "deal_count": 0}
            )
            vol = int(d["volume"])
            b["total_volume"] += vol
            b["total_volume_ext"] += int(d["volume_ext"])
            b["deal_count"] += 1
            if int(d["action"]) == 0:
                b["buy_volume"] += vol
            else:
                b["sell_volume"] += vol
        rows, meta = paginate(list(buckets.values()), limit, offset)
        return {
            "total_volume": sum(int(d["volume"]) for d in trade_deals),
            "total_volume_ext": sum(int(d["volume_ext"]) for d in trade_deals),
            "total_deals": len(trade_deals),
            "breakdown": rows,
            "pagination": meta.model_dump(),
        }

    async def get_daily_report(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        from_utc: datetime,
        to_utc: datetime,
        login: int | None = None,
        group: str | None = None,
        light: bool = False,
        limit: int = 100,
        offset: int = 0,
        interface: str = "rest",
    ) -> tuple[list[dict[str, Any]], PaginationMeta]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        scope = self._authz.get_server_scope(principal, server_id, "reports:read")
        f_dt, t_dt = self._validate_date_range(from_utc, to_utc)
        if login is not None:
            await self._authorize_single_login(principal, server_id, login, "reports:read")
        login_groups = await self._resolve_user_map(server_id, group)
        raw = await self._sup.call(
            server_id,
            "list_daily",
            {"from_utc": f_dt.isoformat(), "to_utc": t_dt.isoformat(), "login": login, "group": group, "light": light},
        )
        filtered = [
            d
            for d in raw
            if self._authz.is_login_and_group_allowed(scope, login=int(d["login"]), group=str(d.get("group") or login_groups.get(int(d["login"]))))
        ]
        return paginate(filtered, limit, offset)

    async def get_exposure_report(
        self, principal: ClientPrincipal, server_id: str, *, interface: str = "rest"
    ) -> list[dict[str, Any]]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        scope = self._authz.get_server_scope(principal, server_id, "reports:read")
        raw = await self._sup.call(server_id, "get_exposure")
        return [e for e in raw if self._authz.is_symbol_allowed(scope, str(e["symbol"]))]

    async def get_dealing_summary(
        self, principal: ClientPrincipal, server_id: str, *, interface: str = "rest"
    ) -> list[dict[str, Any]]:
        self._check_operational_license()
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "reports:read")
        scope = self._authz.get_server_scope(principal, server_id, "reports:read")
        raw = await self._sup.call(server_id, "get_summary")
        return [s for s in raw if self._authz.is_symbol_allowed(scope, str(s["symbol"]))]

    # ---------------- Events Polling ----------------

    def poll_server_events(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        after_seq: int = 0,
        event_types: list[str] | None = None,
        login: int | None = None,
        group: str | None = None,
        limit: int = 100,
        interface: str = "rest",
    ) -> dict[str, Any]:
        # OD-06: cached event WAL recovery & monitoring remain available read-only even in degraded mode
        self._validate_server_id(server_id)
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "events:read")
        scope = self._authz.get_server_scope(principal, server_id, "events:read")
        self._validate_explicit_group(scope, group)

        raw_events, earliest, gap, next_seq = self._events.poll_events(
            server_id=server_id, after_seq=after_seq, limit=min(limit * 4, 2000)
        )
        filtered: list[GatewayEvent] = []
        for ev in raw_events:
            if not self._authz.is_event_allowed(principal, ev, self._sup.resolve_cached_login_group):
                continue
            if event_types and ev.event_type not in event_types:
                continue
            if login is not None and ev.scope.login != login:
                continue
            if group is not None and not (ev.scope.group and mt5_wildcard_match(group, ev.scope.group)):
                continue
            filtered.append(ev)
            if len(filtered) >= limit:
                break
        return {
            "server_id": server_id,
            "events": [e.model_dump(mode="json") for e in filtered],
            "next_seq": next_seq,
            "earliest_available_seq": earliest,
            "gap_detected": gap,
        }

    def poll_all_servers_events(
        self,
        principal: ClientPrincipal,
        *,
        cursors: dict[str, int] | None = None,
        event_types: list[str] | None = None,
        limit: int = 100,
        interface: str = "rest",
    ) -> dict[str, Any]:
        self._authz.assert_interface(principal, interface)
        self._authz.assert_capability(principal, "events:read")
        cursors = cursors or {}
        combined: list[dict[str, Any]] = []
        next_cursors: dict[str, int] = {}
        any_gap = False
        for srv_id in sorted(principal.policy.server_scopes.keys()):
            res = self.poll_server_events(
                principal,
                srv_id,
                after_seq=int(cursors.get(srv_id, 0)),
                event_types=event_types,
                limit=limit,
                interface=interface,
            )
            combined.extend(res["events"])
            next_cursors[srv_id] = res["next_seq"]
            any_gap = any_gap or bool(res["gap_detected"])
        combined.sort(key=lambda e: str(e["ts_utc"]))
        return {
            "events": combined[:limit],
            "next_cursors": next_cursors,
            "gap_detected": any_gap,
        }
