"""Verified V1.0 read-only adapter around MetaQuotes' official MT5Manager.ManagerAPI."""

from __future__ import annotations

import queue
from datetime import UTC, datetime
from typing import Any

import MT5Manager

from mt5_gateway.core.errors import MT5SDKError, NotFoundError, ReadOnlyViolationError, ServerUnavailableError
from mt5_gateway.engine.worker_protocol import ALLOWED_READ_ONLY_OPERATIONS, WorkerBootstrapPayload


def _to_utc_dt(ts_or_iso: int | float | str | datetime) -> datetime:
    if isinstance(ts_or_iso, datetime):
        return ts_or_iso.astimezone(UTC) if ts_or_iso.tzinfo else ts_or_iso.replace(tzinfo=UTC)
    if isinstance(ts_or_iso, (int, float)):
        return datetime.fromtimestamp(ts_or_iso, tz=UTC)
    s = str(ts_or_iso).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def _user_dict(u: Any) -> dict[str, Any]:
    # Excludes OTPSecret and PhonePassword strictly
    return {
        "login": int(u.Login),
        "name": str(u.Name),
        "first_name": str(u.FirstName),
        "last_name": str(u.LastName),
        "group": str(u.Group),
        "leverage": int(u.Leverage),
        "balance": float(u.Balance),
        "credit": float(u.Credit),
        "balance_prev_day": float(u.BalancePrevDay),
        "equity_prev_day": float(u.EquityPrevDay),
        "rights": int(u.Rights),
        "country": str(u.Country),
        "email": str(u.EMail),
        "phone": str(u.Phone),
        "company": str(u.Company),
        "comment": str(u.Comment),
        "registration": int(u.Registration),
        "last_access": int(u.LastAccess),
    }


def _account_dict(a: Any) -> dict[str, Any]:
    return {
        "login": int(a.Login),
        "balance": float(a.Balance),
        "credit": float(a.Credit),
        "equity": float(a.Equity),
        "floating_pnl": float(a.Floating),
        "profit": float(a.Profit),
        "margin": float(a.Margin),
        "margin_free": float(a.MarginFree),
        "margin_level": float(a.MarginLevel),
        "margin_leverage": int(a.MarginLeverage),
        "margin_initial": float(a.MarginInitial),
        "margin_maintenance": float(a.MarginMaintenance),
        "assets": float(a.Assets),
        "liabilities": float(a.Liabilities),
        "blocked_commission": float(a.BlockedCommission),
        "blocked_profit": float(a.BlockedProfit),
        "storage": float(a.Storage),
        "so_activation": int(a.SOActivation),
        "currency_digits": int(a.CurrencyDigits),
    }


def _group_dict(g: Any) -> dict[str, Any]:
    # Excludes ReportsSMTPPass strictly
    return {
        "group": str(g.Group),
        "currency": str(g.Currency),
        "currency_digits": int(g.CurrencyDigits),
        "margin_call": float(g.MarginCall),
        "margin_stop_out": float(g.MarginStopOut),
        "margin_mode": int(g.MarginMode),
        "demo_leverage": int(g.DemoLeverage),
        "permissions_flags": int(g.PermissionsFlags),
        "trade_flags": int(g.TradeFlags),
    }


def _position_dict(p: Any) -> dict[str, Any]:
    return {
        "position_ticket": int(p.Position),
        "login": int(p.Login),
        "symbol": str(p.Symbol),
        "action": int(p.Action),
        "volume": int(p.Volume),
        "volume_ext": int(p.VolumeExt),
        "price_open": float(p.PriceOpen),
        "price_current": float(p.PriceCurrent),
        "price_sl": float(p.PriceSL),
        "price_tp": float(p.PriceTP),
        "profit": float(p.Profit),
        "storage": float(p.Storage),
        "contract_size": float(p.ContractSize),
        "digits": int(p.Digits),
        "reason": int(p.Reason),
        "comment": str(p.Comment),
        "time_create_msc": int(p.TimeCreateMsc),
        "time_update_msc": int(p.TimeUpdateMsc),
    }


def _order_dict(o: Any) -> dict[str, Any]:
    return {
        "order_ticket": int(o.Order),
        "login": int(o.Login),
        "symbol": str(o.Symbol),
        "type": int(o.Type),
        "state": int(o.State),
        "volume_initial": int(o.VolumeInitial),
        "volume_current": int(o.VolumeCurrent),
        "price_order": float(o.PriceOrder),
        "price_current": float(o.PriceCurrent),
        "price_sl": float(o.PriceSL),
        "price_tp": float(o.PriceTP),
        "price_trigger": float(o.PriceTrigger),
        "position_id": int(o.PositionID),
        "reason": int(o.Reason),
        "comment": str(o.Comment),
        "time_setup_msc": int(o.TimeSetupMsc),
        "time_done_msc": int(o.TimeDoneMsc),
        "time_expiration": int(o.TimeExpiration),
    }


def _deal_dict(d: Any) -> dict[str, Any]:
    return {
        "deal_ticket": int(d.Deal),
        "order_ticket": int(d.Order),
        "position_id": int(d.PositionID),
        "login": int(d.Login),
        "symbol": str(d.Symbol),
        "action": int(d.Action),
        "entry": int(d.Entry),
        "volume": int(d.Volume),
        "volume_ext": int(d.VolumeExt),
        "price": float(d.Price),
        "profit": float(d.Profit),
        "profit_raw": float(d.ProfitRaw),
        "commission": float(d.Commission),
        "fee": float(d.Fee),
        "storage": float(d.Storage),
        "reason": int(d.Reason),
        "comment": str(d.Comment),
        "time_msc": int(d.TimeMsc),
    }


def _symbol_dict(s: Any) -> dict[str, Any]:
    return {
        "symbol": str(s.Symbol),
        "path": str(s.Path),
        "description": str(s.Description),
        "digits": int(s.Digits),
        "point": float(s.Point),
        "contract_size": float(s.ContractSize),
        "currency_base": str(s.CurrencyBase),
        "currency_profit": str(s.CurrencyProfit),
        "currency_margin": str(s.CurrencyMargin),
        "spread": int(s.Spread),
        "volume_min": int(s.VolumeMin),
        "volume_max": int(s.VolumeMax),
        "volume_step": int(s.VolumeStep),
        "trade_mode": int(s.TradeMode),
        "calc_mode": int(s.CalcMode),
    }


class _VerifiedConnectionSink:
    """Verified OD-15 connection callbacks (0 args)."""

    def __init__(self, server_id: str, out_q: queue.Queue[dict[str, Any]]) -> None:
        self._server_id = server_id
        self._q = out_q

    def OnConnect(self) -> None:
        try:
            self._q.put_nowait(
                {"server_id": self._server_id, "channel": "server", "event_type": "server.connected", "data": {}}
            )
        except queue.Full:
            pass

    def OnDisconnect(self) -> None:
        try:
            self._q.put_nowait(
                {"server_id": self._server_id, "channel": "server", "event_type": "server.disconnected", "data": {}}
            )
        except queue.Full:
            pass


class _VerifiedTickSink:
    """Verified OD-15 tick callbacks: OnTick(symbol, tick) and OnTickStat(stat)."""

    def __init__(self, server_id: str, out_q: queue.Queue[dict[str, Any]]) -> None:
        self._server_id = server_id
        self._q = out_q

    def OnTick(self, symbol: str, tick: MT5Manager.MTTickShort) -> None:
        try:
            self._q.put_nowait(
                {
                    "server_id": self._server_id,
                    "channel": "ticks",
                    "event_type": "price.tick",
                    "symbol": str(symbol),
                    "data": {
                        "symbol": str(symbol),
                        "bid": float(tick.bid),
                        "ask": float(tick.ask),
                        "last": float(tick.last),
                        "volume": int(tick.volume),
                        "volume_ext": int(tick.volume_ext),
                        "datetime_msc": int(tick.datetime_msc),
                        "flags": int(tick.flags),
                    },
                }
            )
        except queue.Full:
            pass

    def OnTickStat(self, stat: MT5Manager.MTTickStat) -> None:
        try:
            sym = str(stat.symbol)
            self._q.put_nowait(
                {
                    "server_id": self._server_id,
                    "channel": "ticks",
                    "event_type": "price.tick_stat",
                    "symbol": sym,
                    "data": {
                        "symbol": sym,
                        "bid_high": float(stat.bid_high),
                        "bid_low": float(stat.bid_low),
                        "ask_high": float(stat.ask_high),
                        "ask_low": float(stat.ask_low),
                        "last_high": float(stat.last_high),
                        "last_low": float(stat.last_low),
                        "price_open": float(stat.price_open),
                        "price_close": float(stat.price_close),
                        "trade_volume": int(stat.trade_volume),
                        "datetime_msc": int(stat.datetime_msc),
                    },
                }
            )
        except queue.Full:
            pass


class _VerifiedBookSink:
    """Verified OD-15 BookSubscribe callback: OnBook(book: MTBook)."""

    def __init__(self, server_id: str, out_q: queue.Queue[dict[str, Any]]) -> None:
        self._server_id = server_id
        self._q = out_q

    def OnBook(self, book: MT5Manager.MTBook) -> None:
        try:
            sym = str(book.symbol)
            items = [
                {"price": float(it.price), "type": int(it.type), "volume": int(it.volume)}
                for it in (book.items_get() or [])
            ]
            self._q.put_nowait(
                {
                    "server_id": self._server_id,
                    "channel": "book",
                    "event_type": "market.book",
                    "symbol": sym,
                    "data": {
                        "symbol": sym,
                        "datetime_msc": int(book.datetime_msc),
                        "flags": int(book.flags),
                        "items": items,
                    },
                }
            )
        except queue.Full:
            pass


class MT5ReadOnlyAdapter:
    """Single-threaded ManagerAPI wrapper enforcing OD-15 verified rules & read-only ops."""

    def __init__(self, cfg: WorkerBootstrapPayload, event_queue: queue.Queue[dict[str, Any]]) -> None:
        self._cfg = cfg
        self._q = event_queue
        self._mgr = MT5Manager.ManagerAPI(cfg.data_path)
        self._connected = False
        self._conn_sink = _VerifiedConnectionSink(cfg.server_id, event_queue)
        self._tick_sink = _VerifiedTickSink(cfg.server_id, event_queue)
        self._book_sink = _VerifiedBookSink(cfg.server_id, event_queue)
        self._subscribed_book_symbols: list[str] = []

    @staticmethod
    def _last_error_tuple() -> tuple[int, int, str]:
        code, ret, desc = MT5Manager.LastError()
        return int(code), int(ret), str(desc)

    def _raise_last_error(self, op_name: str, *, not_found_message: str | None = None) -> None:
        _, ret, desc = self._last_error_tuple()
        if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND) and not_found_message:
            raise NotFoundError(not_found_message, mt5_retcode=ret)
        if ret in (
            int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NETWORK),
            int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_CONNECTION),
        ):
            self._connected = False
            raise ServerUnavailableError(f"{op_name} failed: {desc}", mt5_retcode=ret)
        raise MT5SDKError(f"{op_name} failed: {desc}", mt5_retcode=ret)

    def connect(self) -> bool:
        self._mgr.Subscribe(self._conn_sink)
        if self._cfg.pump_mode & int(MT5Manager.ManagerAPI.EnPumpModes.PUMP_MODE_SYMBOLS):
            self._mgr.TickSubscribe(self._tick_sink)

        ok = self._mgr.Connect(
            self._cfg.address,
            self._cfg.manager_login,
            self._cfg.password,
            self._cfg.pump_mode,
            self._cfg.connect_timeout_ms,
        )
        if ok is False:
            self._connected = False
            _, ret, desc = self._last_error_tuple()
            self._mgr.Unsubscribe(self._conn_sink)
            raise ServerUnavailableError(f"Connect failed: {desc}", mt5_retcode=ret)

        self._connected = True
        if self._cfg.pump_mode & int(MT5Manager.ManagerAPI.EnPumpModes.PUMP_MODE_SYMBOLS):
            if self._cfg.tick_symbols_mode == "all":
                self._mgr.SelectedAddAll()
            elif self._cfg.tick_symbols:
                self._mgr.SelectedAddBatch(self._cfg.tick_symbols)

            if self._cfg.enable_book_stream and self._cfg.tick_symbols:
                for sym in self._cfg.tick_symbols:
                    if self._mgr.BookSubscribe(sym, self._book_sink):
                        self._subscribed_book_symbols.append(sym)
        return True

    def disconnect(self) -> None:
        for sym in self._subscribed_book_symbols:
            self._mgr.BookUnsubscribe(sym, self._book_sink)
        self._subscribed_book_symbols.clear()
        self._mgr.TickUnsubscribe(self._tick_sink)
        self._mgr.Unsubscribe(self._conn_sink)
        if self._connected:
            self._mgr.Disconnect()
            self._connected = False

    def dispatch(self, op: str, params: dict[str, Any]) -> Any:
        """Dispatch strictly read-only operations."""
        if op not in ALLOWED_READ_ONLY_OPERATIONS:
            raise ReadOnlyViolationError(f"Operation '{op}' is prohibited in V1.0 read-only gateway.")

        if op == "ping":
            return {"alive": True, "connected": self._connected}

        if not self._connected and op != "get_status":
            raise ServerUnavailableError(f"Server {self._cfg.server_id} is not connected.")

        if op == "get_status":
            if not self._connected:
                return {"connected": False, "bytes_read": 0, "bytes_sent": 0, "server_time": None}
            return {
                "connected": True,
                "bytes_read": int(self._mgr.NetworkBytesRead()),
                "bytes_sent": int(self._mgr.NetworkBytesSent()),
                "server_time": int(self._mgr.TimeServer()),
            }

        if op == "list_groups":
            mask = str(params.get("mask", "*"))
            res = self._mgr.GroupRequestArray(mask)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("GroupRequestArray")
            return [_group_dict(g) for g in res]

        if op == "get_group":
            res = self._mgr.GroupRequest(str(params["group"]))
            if res is False:
                self._raise_last_error("GroupRequest", not_found_message="Group not found.")
            return _group_dict(res)

        if op == "list_users":
            if "logins" in params and params["logins"] is not None:
                res = self._mgr.UserRequestByLogins([int(x) for x in params["logins"]])
            else:
                res = self._mgr.UserRequestByGroup(str(params.get("group", "*")))
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("UserRequestByGroup")
            return [_user_dict(u) for u in res]

        if op == "get_user":
            res = self._mgr.UserRequest(int(params["login"]))
            if res is False:
                self._raise_last_error("UserRequest", not_found_message="User login not found.")
            return _user_dict(res)

        if op == "list_user_logins":
            # OD-15 verified: UserLogins fails in pump_mode=0; use UserRequestByGroupNumPy
            arr = self._mgr.UserRequestByGroupNumPy(str(params.get("group", "*")), "Login")
            if arr is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("UserRequestByGroupNumPy")
            return [int(x) for x in arr["Login"].tolist()]

        if op == "get_account":
            res = self._mgr.UserAccountRequest(int(params["login"]))
            if res is False:
                self._raise_last_error("UserAccountRequest", not_found_message="Account login not found.")
            return _account_dict(res)

        if op == "list_accounts":
            if "logins" in params and params["logins"] is not None:
                res = self._mgr.UserAccountRequestByLogins([int(x) for x in params["logins"]])
            else:
                res = self._mgr.UserAccountRequestArray(str(params.get("group", "*")))
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("UserAccountRequestArray")
            return [_account_dict(a) for a in res]

        if op == "list_positions":
            login = params.get("login")
            group = params.get("group")
            symbol = params.get("symbol")
            logins = params.get("logins")
            if login is not None:
                res = self._mgr.PositionRequest(int(login))
            elif logins is not None and symbol:
                res = self._mgr.PositionRequestByLoginsSymbol([int(x) for x in logins], str(symbol))
            elif logins is not None:
                res = self._mgr.PositionRequestByLogins([int(x) for x in logins])
            elif group and symbol:
                res = self._mgr.PositionRequestByGroupSymbol(str(group), str(symbol))
            else:
                res = self._mgr.PositionRequestByGroup(str(group or "*"))
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("PositionRequest")
            items = [_position_dict(p) for p in res]
            if login is not None and symbol:
                items = [p for p in items if p["symbol"] == symbol]
            return items

        if op == "get_position_by_ticket":
            res = self._mgr.PositionRequestByTickets([int(params["ticket"])])
            if res is False or not res:
                raise NotFoundError("Position ticket not found.")
            return _position_dict(res[0])

        if op == "list_orders":
            login = params.get("login")
            group = params.get("group")
            symbol = params.get("symbol")
            logins = params.get("logins")
            if login is not None:
                res = self._mgr.OrderRequestOpen(int(login))
            elif logins is not None and symbol:
                res = self._mgr.OrderRequestByLoginsSymbol([int(x) for x in logins], str(symbol))
            elif logins is not None:
                res = self._mgr.OrderRequestByLogins([int(x) for x in logins])
            elif group and symbol:
                res = self._mgr.OrderRequestByGroupSymbol(str(group), str(symbol))
            else:
                res = self._mgr.OrderRequestByGroup(str(group or "*"))
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("OrderRequest")
            items = [_order_dict(o) for o in res]
            if login is not None and symbol:
                items = [o for o in items if o["symbol"] == symbol]
            return items

        if op == "get_order":
            ticket = int(params["ticket"])
            res = self._mgr.OrderRequest(ticket)
            if res is False:
                hist = self._mgr.HistoryRequestByTickets([ticket])
                if hist is False or not hist:
                    raise NotFoundError("Order ticket not found.")
                return _order_dict(hist[0])
            return _order_dict(res)

        if op == "list_order_history":
            f_dt = _to_utc_dt(params["from_utc"])
            t_dt = _to_utc_dt(params["to_utc"])
            login = params.get("login")
            group = params.get("group")
            symbol = params.get("symbol")
            if login is not None:
                res = self._mgr.HistoryRequest(int(login), f_dt, t_dt)
            elif group and symbol:
                res = self._mgr.HistoryRequestByGroupSymbol(str(group), str(symbol), f_dt, t_dt)
            else:
                res = self._mgr.HistoryRequestByGroup(str(group or "*"), f_dt, t_dt)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("HistoryRequest")
            items = [_order_dict(o) for o in res]
            if login is not None and symbol:
                items = [o for o in items if o["symbol"] == symbol]
            return items

        if op == "list_deals":
            f_dt = _to_utc_dt(params["from_utc"])
            t_dt = _to_utc_dt(params["to_utc"])
            login = params.get("login")
            group = params.get("group")
            symbol = params.get("symbol")
            logins = params.get("logins")
            if login is not None:
                res = self._mgr.DealRequest(int(login), f_dt, t_dt)
            elif logins is not None and symbol:
                res = self._mgr.DealRequestByLoginsSymbol([int(x) for x in logins], str(symbol), f_dt, t_dt)
            elif logins is not None:
                res = self._mgr.DealRequestByLogins([int(x) for x in logins], f_dt, t_dt)
            elif group and symbol:
                res = self._mgr.DealRequestByGroupSymbol(str(group), str(symbol), f_dt, t_dt)
            else:
                res = self._mgr.DealRequestByGroup(str(group or "*"), f_dt, t_dt)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("DealRequest")
            return [_deal_dict(d) for d in res]

        if op == "get_deal":
            res = self._mgr.DealRequest(int(params["ticket"]))
            if res is False:
                self._raise_last_error("DealRequest", not_found_message="Deal ticket not found.")
            return _deal_dict(res)

        if op == "list_symbols":
            mask = str(params.get("mask", "*"))
            group = str(params.get("group") or "")
            res = self._mgr.SymbolRequestArray(mask, group)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("SymbolRequestArray")
            return [_symbol_dict(s) for s in res]

        if op == "get_symbol":
            sym = str(params["symbol"])
            grp = params.get("group")
            res = self._mgr.SymbolRequest(sym, str(grp)) if grp else self._mgr.SymbolRequest(sym)
            if res is False:
                self._raise_last_error("SymbolRequest", not_found_message="Symbol not found.")
            return _symbol_dict(res)

        if op == "get_tick":
            sym = str(params["symbol"])
            grp = params.get("group")
            res = self._mgr.TickLast(sym, str(grp)) if grp else self._mgr.TickLast(sym)
            if res is False:
                self._raise_last_error("TickLast", not_found_message="Latest tick unavailable (requires PUMP_MODE_SYMBOLS + SelectedAdd).")
            return {
                "symbol": sym,
                "bid": float(res.bid),
                "ask": float(res.ask),
                "last": float(res.last),
                "volume": int(res.volume),
                "volume_ext": int(res.volume_ext),
                "datetime_msc": int(res.datetime_msc),
                "flags": int(res.flags),
            }

        if op == "get_tick_stat":
            sym = str(params["symbol"])
            res = self._mgr.TickStat(sym)
            if res is False:
                self._raise_last_error("TickStat", not_found_message="Tick stat unavailable.")
            return {
                "symbol": str(res.symbol),
                "bid_high": float(res.bid_high),
                "bid_low": float(res.bid_low),
                "ask_high": float(res.ask_high),
                "ask_low": float(res.ask_low),
                "last_high": float(res.last_high),
                "last_low": float(res.last_low),
                "price_open": float(res.price_open),
                "price_close": float(res.price_close),
                "trade_volume": int(res.trade_volume),
                "datetime_msc": int(res.datetime_msc),
            }

        if op == "get_chart_bars":
            sym = str(params["symbol"])
            f_dt = _to_utc_dt(params["from_utc"])
            t_dt = _to_utc_dt(params["to_utc"])
            res = self._mgr.ChartRequest(sym, f_dt, t_dt)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("ChartRequest")
            return [
                {
                    "datetime": int(b.datetime),
                    "open": float(b.open),
                    "high": float(b.high),
                    "low": float(b.low),
                    "close": float(b.close),
                    "tick_volume": int(b.tick_volume),
                    "volume": int(b.volume),
                    "spread": int(b.spread),
                }
                for b in res
            ]

        if op == "get_tick_history":
            sym = str(params["symbol"])
            f_dt = _to_utc_dt(params["from_utc"])
            t_dt = _to_utc_dt(params["to_utc"])
            res = self._mgr.TickHistoryRequest(sym, f_dt, t_dt)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("TickHistoryRequest")
            return [
                {
                    "symbol": str(t.symbol),
                    "bid": float(t.bid),
                    "ask": float(t.ask),
                    "last": float(t.last),
                    "volume": int(t.volume),
                    "bank": str(t.bank),
                    "flags": int(t.flags),
                    "datetime_msc": int(t.datetime_msc),
                }
                for t in res
            ]

        if op == "list_daily":
            f_dt = _to_utc_dt(params["from_utc"])
            t_dt = _to_utc_dt(params["to_utc"])
            login = params.get("login")
            group = params.get("group")
            light = bool(params.get("light", False))
            if login is not None:
                fn = self._mgr.DailyRequestLight if light else self._mgr.DailyRequest
                res = fn(int(login), f_dt, t_dt)
            else:
                fn = self._mgr.DailyRequestLightByGroup if light else self._mgr.DailyRequestByGroup
                res = fn(str(group or "*"), f_dt, t_dt)
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("DailyRequest")
            return [
                {
                    "datetime": int(d.Datetime),
                    "login": int(d.Login),
                    "group": str(d.Group),
                    "currency": str(d.Currency),
                    "balance": float(d.Balance),
                    "balance_prev_day": float(d.BalancePrevDay),
                    "credit": float(d.Credit),
                    "equity_prev_day": float(d.EquityPrevDay),
                    "profit": float(d.Profit),
                    "profit_equity": float(d.ProfitEquity),
                    "margin": float(d.Margin),
                    "margin_free": float(d.MarginFree),
                    "margin_level": float(d.MarginLevel),
                    "daily_balance": float(d.DailyBalance),
                    "daily_profit": float(d.DailyProfit),
                    "daily_storage": float(d.DailyStorage),
                    "daily_comm_instant": float(d.DailyCommInstant),
                }
                for d in res
            ]

        if op == "get_exposure":
            res = self._mgr.ExposureGetAll()
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("ExposureGetAll")
            return [
                {
                    "symbol": str(e.Symbol),
                    "digits": int(e.Digits),
                    "price_rate": float(e.PriceRate),
                    "volume_clients": float(e.VolumeClients),
                    "volume_coverage": float(e.VolumeCoverage),
                    "volume_net": float(e.VolumeNet),
                }
                for e in res
            ]

        if op == "get_summary":
            res = self._mgr.SummaryGetAll()
            if res is False:
                _, ret, _ = self._last_error_tuple()
                if ret == int(MT5Manager.EnMTAPIRetcode.MT_RET_ERR_NOTFOUND):
                    return []
                self._raise_last_error("SummaryGetAll")
            return [
                {
                    "symbol": str(s.Symbol),
                    "digits": int(s.Digits),
                    "position_clients": int(s.PositionClients),
                    "position_coverage": int(s.PositionCoverage),
                    "volume_buy_clients": int(s.VolumeBuyClients),
                    "volume_sell_clients": int(s.VolumeSellClients),
                    "volume_net": int(s.VolumeNet),
                    "profit_clients": float(s.ProfitClients),
                    "profit_coverage": float(s.ProfitCoverage),
                    "profit_uncovered": float(s.ProfitUncovered),
                }
                for s in res
            ]

        if op == "get_market_book":
            sym = str(params["symbol"])
            res = self._mgr.BookGet(sym)
            if res is False:
                self._raise_last_error("BookGet", not_found_message="Market book unavailable (requires PUMP_MODE_SYMBOLS + DOM-enabled symbol).")
            return {
                "symbol": str(res.symbol),
                "datetime_msc": int(res.datetime_msc),
                "flags": int(res.flags),
                "items_total": int(res.items_total),
                "items": [
                    {"price": float(it.price), "type": int(it.type), "volume": int(it.volume)}
                    for it in (res.items_get() or [])
                ],
            }

        raise ReadOnlyViolationError(f"Unsupported operation: {op}")
