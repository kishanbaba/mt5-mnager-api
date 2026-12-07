"""Domain and API response models for V1.0 Read-Only MT5 Manager Gateway."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    limit: int
    offset: int
    returned: int
    total: int
    has_more: bool


class ApiEnvelope(BaseModel, Generic[T]):
    status: Literal["ok"] = "ok"
    request_id: str
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    data: T
    pagination: PaginationMeta | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    mt5_retcode: int | None = None


class ApiErrorEnvelope(BaseModel):
    status: Literal["error"] = "error"
    request_id: str
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))
    error: ErrorDetail


class ServerPublicInfo(BaseModel):
    """Sanitized server summary exposed to API clients (never exposes host/credentials)."""

    server_id: str
    display_name: str
    state: Literal["disabled", "connecting", "connected", "reconnecting", "disconnected", "degraded"]
    read_only: Literal[True] = True
    last_connected_at_utc: datetime | None = None
    last_error_code: int | None = None
    last_error_message: str | None = None
    reconnect_attempts: int = 0
    bytes_read: int = 0
    bytes_sent: int = 0
    server_time: int | None = None


class UserProfile(BaseModel):
    """Read-only MTUser projection (excludes OTPSecret and PhonePassword)."""

    login: int
    name: str
    first_name: str = ""
    last_name: str = ""
    group: str
    leverage: int
    balance: float
    credit: float
    balance_prev_day: float = 0.0
    equity_prev_day: float = 0.0
    rights: int = 0
    country: str = ""
    email: str = ""
    phone: str = ""
    company: str = ""
    comment: str = ""
    registration: int = 0
    last_access: int = 0


class AccountMetrics(BaseModel):
    """Read-only MTAccount projection with distinct financial metrics."""

    login: int
    balance: float
    credit: float
    equity: float
    floating_pnl: float
    profit: float
    margin: float
    margin_free: float
    margin_level: float
    margin_leverage: int
    margin_initial: float = 0.0
    margin_maintenance: float = 0.0
    assets: float = 0.0
    liabilities: float = 0.0
    blocked_commission: float = 0.0
    blocked_profit: float = 0.0
    storage: float = 0.0
    so_activation: int = 0
    currency_digits: int = 2


class GroupInfo(BaseModel):
    """Read-only MTConGroup projection (excludes ReportsSMTPPass)."""

    group: str
    currency: str
    currency_digits: int
    margin_call: float
    margin_stop_out: float
    margin_mode: int
    demo_leverage: int
    permissions_flags: int
    trade_flags: int = 0


class PositionItem(BaseModel):
    position_ticket: int
    login: int
    symbol: str
    action: int
    volume: int
    volume_ext: int
    price_open: float
    price_current: float
    price_sl: float
    price_tp: float
    profit: float
    storage: float
    contract_size: float
    digits: int
    reason: int
    comment: str = ""
    time_create_msc: int
    time_update_msc: int


class OrderItem(BaseModel):
    order_ticket: int
    login: int
    symbol: str
    type: int
    state: int
    volume_initial: int
    volume_current: int
    price_order: float
    price_current: float
    price_sl: float
    price_tp: float
    price_trigger: float
    position_id: int
    reason: int
    comment: str = ""
    time_setup_msc: int
    time_done_msc: int
    time_expiration: int


class DealItem(BaseModel):
    deal_ticket: int
    order_ticket: int
    position_id: int
    login: int
    symbol: str
    action: int
    entry: int
    volume: int
    volume_ext: int
    price: float
    profit: float
    profit_raw: float
    commission: float
    fee: float
    storage: float
    reason: int
    comment: str = ""
    time_msc: int


class SymbolSpec(BaseModel):
    symbol: str
    path: str
    description: str
    digits: int
    point: float
    contract_size: float
    currency_base: str
    currency_profit: str
    currency_margin: str
    spread: int
    volume_min: int
    volume_max: int
    volume_step: int
    trade_mode: int
    calc_mode: int


class TickSnapshot(BaseModel):
    symbol: str
    bid: float
    ask: float
    last: float
    volume: int
    volume_ext: int = 0
    datetime_msc: int
    flags: int


class TickStatSnapshot(BaseModel):
    symbol: str
    bid_high: float
    bid_low: float
    ask_high: float
    ask_low: float
    last_high: float
    last_low: float
    price_open: float
    price_close: float
    trade_volume: int
    datetime_msc: int


class ChartBarItem(BaseModel):
    datetime: int
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    volume: int
    spread: int


class HistoricalTickItem(BaseModel):
    symbol: str
    bid: float
    ask: float
    last: float
    volume: int
    bank: str = ""
    flags: int
    datetime_msc: int


class EventScope(BaseModel):
    login: int | None = None
    group: str | None = None
    symbol: str | None = None


class GatewayEvent(BaseModel):
    """Normalized gateway event emitted by verified SDK sinks or worker lifecycle."""

    event_id: str
    server_id: str
    seq: int | None
    ts_utc: datetime
    channel: str
    event_type: str
    scope: EventScope = Field(default_factory=EventScope)
    data: dict[str, Any] = Field(default_factory=dict)
