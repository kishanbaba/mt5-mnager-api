"""Strictly read-only IPC protocol between Gateway Supervisor and MT5 Server Workers."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ALLOWED_READ_ONLY_OPERATIONS: frozenset[str] = frozenset(
    {
        "ping",
        "get_status",
        "list_groups",
        "get_group",
        "list_users",
        "get_user",
        "list_user_logins",
        "get_account",
        "list_accounts",
        "list_positions",
        "get_position_by_ticket",
        "list_orders",
        "get_order",
        "list_order_history",
        "list_deals",
        "get_deal",
        "list_symbols",
        "get_symbol",
        "get_tick",
        "get_tick_stat",
        "get_chart_bars",
        "get_tick_history",
        "list_daily",
        "get_exposure",
        "get_summary",
        "get_market_book",
    }
)


class WorkerBootstrapPayload(BaseModel):
    """Sent once via stdin pipe to worker process (never via argv or env)."""

    server_id: str
    data_path: str
    supervisor_host: str = "127.0.0.1"
    supervisor_port: int
    ipc_auth_token: str
    address: str
    manager_login: int
    password: str
    pump_mode: int = 0
    connect_timeout_ms: int = 30000
    tick_symbols_mode: Literal["configured_list", "all"] = "configured_list"
    tick_symbols: list[str] = Field(default_factory=list)
    enable_book_stream: bool = False
    # OD-15 safety gate: unverified callbacks remain disabled unless explicitly enabled for test
    enable_unverified_experimental_sinks: bool = False


class WorkerHello(BaseModel):
    kind: Literal["hello"] = "hello"
    server_id: str
    ipc_auth_token: str
    pid: int


class WorkerRpcRequest(BaseModel):
    kind: Literal["req"] = "req"
    req_id: str
    op: str
    params: dict[str, Any] = Field(default_factory=dict)


class WorkerRpcResponse(BaseModel):
    kind: Literal["resp"] = "resp"
    req_id: str
    ok: bool
    result: Any = None
    error_code: str | None = None
    error_message: str | None = None
    mt5_retcode: int | None = None


class WorkerEventFrame(BaseModel):
    kind: Literal["event"] = "event"
    server_id: str
    channel: str
    event_type: str
    login: int | None = None
    group: str | None = None
    symbol: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
