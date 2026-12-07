# OD-15 Event Callback Signatures — Live Verification

**Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`), Python `3.14.4`, `mt5manager 5.0.5735`  
**Callback Safety Rule Enforced:** All test sinks only copied primitive metadata (argument count and Python class names) into an in-memory `queue.Queue(maxsize=5000)` and executed zero `*Request*` or blocking calls.

---

## Summary Table (Verified vs. Unverified)

| Test ID | Date / Time (UTC) | Subscribe Method | Callback Name | Registration (`*Subscribe`) | Live Invocation Observed? | Verified Signature | Status |
|---|---|---|---|---|---|---|---|
| `OD15-B1` | `2026-12-07T20:11:35Z` | `Subscribe` | `OnConnect` | `True` | Yes (1x) | `(self) -> None` (0 args) | **PASS** |
| `OD15-B2` | `2026-12-07T20:11:50Z` | `Subscribe` | `OnDisconnect` | `True` | Yes (1x) | `(self) -> None` (0 args) | **PASS** |
| `OD15-B3` | `2026-12-07T20:11:35Z` | `OrderSubscribe` | `OnOrderSync` | `True` | Yes (1x) | `(self) -> None` (0 args) | **PASS** |
| `OD15-B4` | `2026-12-07T20:11:35Z` | `OrderSubscribe` | `OnOrderAdd`, `OnOrderUpdate`, `OnOrderDelete`, `OnOrderClean` | `True` | **No** (0 orders placed/modified during 15s window) | **Unverified** (name accepted; live args not observed) | **BLOCKED** |
| `OD15-B5` | `2026-12-07T20:11:35Z` | `DealSubscribe` | `OnDealAdd`, `OnDealUpdate`, `OnDealDelete`, `OnDealClean`, `OnDealSync` | `True` | **No** (0 deals executed during 15s window; `OnDealSync` did not fire on FULL pump) | **Unverified** (names accepted; live args not observed) | **BLOCKED** |
| `OD15-B6` | `2026-12-07T20:11:35Z` | `UserAccountSubscribe` | `OnAccountMarginCallEnter`, `OnAccountMarginCallLeave`, `OnAccountStopOutEnter`, `OnAccountStopOutLeave` | `True` | **No** (no margin call / stop out occurred during 15s window) | **Unverified** (names accepted; live args not observed) | **BLOCKED** |
| `OD15-B7` | `2026-12-07T20:12:40Z` | `BookSubscribe` | `OnBook` | `True` (post-connect, 158/233 symbols) | Yes (10+ events in 5s on `XAUUSD`, `XAGUSD`, `AUDCAD`) | `(self, book: MTBook) -> None` (1 arg) | **PASS** |
| `OD15-B8` | `2026-12-07T20:11:45Z` | `TickSubscribe` | `OnTick` | `True` | Yes (97x in 15s) | `(self, symbol: str, tick: MTTickShort) -> None` (2 args) | **PASS** |
| `OD15-B9` | `2026-12-07T20:11:45Z` | `TickSubscribe` | `OnTickStat` | `True` | Yes (3x in 15s) | `(self, stat: MTTickStat) -> None` (1 arg) | **PASS** |
| `OD15-B10` | `2026-12-07T20:13:00Z` | `PositionSubscribe` / `UserSubscribe` / `GroupSubscribe` / `SymbolSubscribe` / `TimeSubscribe` | `OnPositionSync`, `OnUserSync`, `OnGroupSync`, `OnSymbolSync`, `OnTimeSync` | `True` | Yes (1x each on `PUMP_MODE_FULL`) | `(self) -> None` (0 args) | **PASS** |

---

## Detailed Observations & Caveats

1. **`BookSubscribe(symbol, sink)` Precondition (`OD15-B7`):**
   - **Pre-connect or non-DOM symbol (`EURUSD`):** Returns `False` with `(-1, EnMTAPIRetcode.MT_RET_ERR_NOTFOUND: 13, 'Not found')`.
   - **Post-connect (`PUMP_MODE_SYMBOLS`) on DOM-enabled symbols (158 of 233 symbols):** Returns `True` and invokes **`OnBook(self, book: MTBook)`** with **1 argument** (`MTBook` containing `.symbol`, `.items_total`, `.items_get()`, `.datetime_msc`, `.flags`).
   - *Design Note:* Earlier architectural drafts assumed `OnBook(symbol, book)` (2 args) by analogy with `OnTick`. Live verification proved `OnBook` takes **only 1 argument (`book: MTBook`)**.

2. **`OrderSubscribe`, `DealSubscribe`, `UserAccountSubscribe` (`OD15-B4`, `OD15-B5`, `OD15-B6`):**
   - Registration returns `True` for all listed callback names (proving `_core.cp314-win_amd64.pyd` recognizes those exact method names).
   - Because this validation milestone strictly prohibits executing trades, modifying orders, or inducing margin calls, and no organic order/deal/margin-call activity occurred during the 15-second read-only observation window, exact parameter counts/types for `OnOrderAdd/Update/Delete`, `OnDealAdd/Update/Delete`, and `OnAccountMarginCall*/StopOut*` remain **unverified** and require a controlled test-client trade/margin trigger in a follow-up session.

