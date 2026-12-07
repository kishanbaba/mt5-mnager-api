"""Server-side deny-first authorization and cross-customer data isolation."""

from __future__ import annotations

import fnmatch
from collections.abc import Callable

from mt5_gateway.core.config_schemas import ServerScopePolicy
from mt5_gateway.core.errors import AuthorizationError
from mt5_gateway.core.models import GatewayEvent, UserProfile
from mt5_gateway.security.auth import ClientPrincipal
from mt5_gateway.storage.audit_log import JsonlLogger


def mt5_wildcard_match(pattern: str, value: str) -> bool:
    """Case-insensitive wildcard match supporting MT5 backslash group hierarchies."""
    pat_norm = pattern.strip().replace("/", "\\").lower()
    val_norm = value.strip().replace("/", "\\").lower()
    if pat_norm == "*":
        return True
    return fnmatch.fnmatchcase(val_norm, pat_norm)


def _matches_any(patterns: list[str], value: str) -> bool:
    return any(mt5_wildcard_match(p, value) for p in patterns)


class AuthorizationService:
    """Central authorization guard shared identically by REST, WebSocket, and MCP."""

    def __init__(self, audit_logger: JsonlLogger) -> None:
        self._audit = audit_logger

    def _deny(
        self, principal: ClientPrincipal, action: str, server_id: str | None, reason: str, **extra: object
    ) -> AuthorizationError:
        self._audit.log(
            "authz.denied",
            level="WARN",
            client_id=principal.client_id,
            action=action,
            server_id=server_id,
            reason=reason,
            **extra,
        )
        return AuthorizationError(f"Access denied: {reason}")

    def assert_interface(self, principal: ClientPrincipal, interface: str) -> None:
        allowed = getattr(principal.policy.interfaces, interface, False)
        if not allowed:
            raise self._deny(principal, f"interface:{interface}", None, "interface_disabled")

    def assert_capability(self, principal: ClientPrincipal, capability: str) -> None:
        if capability not in principal.policy.capabilities:
            raise self._deny(principal, capability, None, "missing_capability")

    def get_server_scope(self, principal: ClientPrincipal, server_id: str, action: str = "server") -> ServerScopePolicy:
        scope = principal.policy.server_scopes.get(server_id)
        if scope is None:
            raise self._deny(principal, action, server_id, "server_not_assigned")
        return scope

    def is_login_and_group_allowed(
        self,
        scope: ServerScopePolicy,
        *,
        login: int | None,
        group: str | None,
    ) -> bool:
        """Deny-first, fail-closed scope evaluation."""
        if login is not None and login in scope.denied_logins:
            return False
        if group is not None and _matches_any(scope.denied_groups, group):
            return False

        login_ok = login is not None and login in scope.allowed_logins
        group_ok = group is not None and _matches_any(scope.allowed_groups, group)
        return login_ok or group_ok

    def assert_login_and_group_allowed(
        self,
        principal: ClientPrincipal,
        server_id: str,
        *,
        login: int | None,
        group: str | None,
        action: str,
    ) -> ServerScopePolicy:
        scope = self.get_server_scope(principal, server_id, action)
        if not self.is_login_and_group_allowed(scope, login=login, group=group):
            raise self._deny(principal, action, server_id, "login_or_group_outside_scope", login=login, group=group)
        return scope

    def assert_group_allowed(
        self,
        principal: ClientPrincipal,
        server_id: str,
        group: str,
        action: str,
    ) -> ServerScopePolicy:
        scope = self.get_server_scope(principal, server_id, action)
        if _matches_any(scope.denied_groups, group) or not _matches_any(scope.allowed_groups, group):
            raise self._deny(principal, action, server_id, "group_outside_scope", group=group)
        return scope

    def is_symbol_allowed(self, scope: ServerScopePolicy, symbol: str) -> bool:
        if not scope.allowed_symbols:
            return False
        return _matches_any(scope.allowed_symbols, symbol)

    def assert_symbol_allowed(
        self,
        principal: ClientPrincipal,
        server_id: str,
        symbol: str,
        action: str,
    ) -> ServerScopePolicy:
        scope = self.get_server_scope(principal, server_id, action)
        if not self.is_symbol_allowed(scope, symbol):
            raise self._deny(principal, action, server_id, "symbol_outside_scope", symbol=symbol)
        return scope

    def apply_pii_policy(self, user: UserProfile, scope: ServerScopePolicy) -> UserProfile:
        """Apply client's pii_access level ('full' | 'masked' | 'none') to a user profile."""
        if scope.pii_access == "full":
            return user
        if scope.pii_access == "none":
            return user.model_copy(
                update={"name": "", "first_name": "", "last_name": "", "email": "", "phone": "", "country": ""}
            )
        # masked
        masked_email = ("***@" + user.email.split("@", 1)[1]) if "@" in user.email else ("***" if user.email else "")
        masked_phone = ("***" + user.phone[-4:]) if len(user.phone) >= 4 else ("***" if user.phone else "")
        return user.model_copy(
            update={
                "email": masked_email,
                "phone": masked_phone,
                "first_name": user.first_name[:1] + "***" if user.first_name else "",
                "last_name": user.last_name[:1] + "***" if user.last_name else "",
            }
        )

    def is_event_allowed(
        self,
        principal: ClientPrincipal,
        event: GatewayEvent,
        resolve_login_group: Callable[[str, int], str | None] | None = None,
    ) -> bool:
        """Re-validate authorization per outbound event (zero leakage guarantee)."""
        scope = principal.policy.server_scopes.get(event.server_id)
        if scope is None:
            return False

        # Channel -> capability mapping
        cap_map = {
            "server": "servers:read",
            "positions": "positions:read",
            "orders": "orders:read",
            "deals": "deals:read",
            "users": "users:read",
            "account_risk": "accounts:read",
            "groups": "groups:read",
            "symbols": "symbols:read",
            "ticks": "prices:read",
            "book": "prices:read",
        }
        req_cap = cap_map.get(event.channel, "events:read")
        if req_cap not in principal.policy.capabilities or "events:read" not in principal.policy.capabilities:
            return False

        if event.channel == "server":
            return True
        if event.channel in ("ticks", "book", "symbols"):
            sym = event.scope.symbol
            return sym is not None and self.is_symbol_allowed(scope, sym)
        if event.channel == "groups":
            grp = event.scope.group
            return (
                grp is not None
                and (not _matches_any(scope.denied_groups, grp))
                and _matches_any(scope.allowed_groups, grp)
            )

        # Account/Login-scoped events: fail-closed if login/group cannot be authorized
        login = event.scope.login
        grp = event.scope.group
        if grp is None and login is not None and resolve_login_group is not None:
            grp = resolve_login_group(event.server_id, login)
        return self.is_login_and_group_allowed(scope, login=login, group=grp)
