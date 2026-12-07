# OD-15 Pump Modes, `DealSubscribe` Flags & `MTAccount`/`MTUser` Fields

**Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`), Python `3.14.4`, `mt5manager 5.0.5735`

---

## 1. Task C — `DealSubscribe` Pump Flag Investigation

### `OD15-C1` — SDK `EnPumpModes` Inspection
- **Date / Time (UTC):** `2026-12-07T20:11:19Z`
- **Procedure:** Inspect `MT5Manager.ManagerAPI.EnPumpModes.__members__` and test `DealSubscribe(sink)` + `Connect(..., pump_mode, 30000)` + 2-second wait across 5 pump configurations: `0`, `PUMP_MODE_ORDERS (8)`, `PUMP_MODE_POSITIONS (128)`, `PUMP_MODE_ORDERS | PUMP_MODE_POSITIONS (136)`, and `PUMP_MODE_FULL (18446744073709551615)`.
- **Expected Result:** Identify whether a dedicated `PUMP_MODE_DEALS` flag exists and observe `DealSink` event delivery.
- **Actual Result:**
  - **SDK Fact:** `ManagerAPI.EnPumpModes` has **16 flags** (`PUMP_MODE_USERS`, `PUMP_MODE_ACTIVITY`, `PUMP_MODE_MAIL`, `PUMP_MODE_ORDERS`, `PUMP_MODE_NEWS`, `PUMP_MODE_POSITIONS`, `PUMP_MODE_GROUPS`, `PUMP_MODE_SYMBOLS`, `PUMP_MODE_HOLIDAYS`, `PUMP_MODE_TIME`, `PUMP_MODE_GATEWAYS`, `PUMP_MODE_REQUESTS`, `PUMP_MODE_PLUGINS`, `PUMP_MODE_CLIENTS`, `PUMP_MODE_SUBSCRIPTIONS`, `PUMP_MODE_FULL`) — **there is NO `PUMP_MODE_DEALS` flag**.
  - All 5 `DealSubscribe(sink)` + `Connect(...)` tests returned `True` with zero errors.
  - `events_observed_count == 0` in all 5 runs (`OnDealSync` did not fire during initial sync even on `PUMP_MODE_FULL`, and no live deals executed during the test).
- **Status:** **BLOCKED** (for determining which minimal pump flag delivers live `OnDealAdd` events — requires a test client to execute a deal while subscribed under `pump_0` vs `PUMP_MODE_ORDERS` vs `PUMP_MODE_POSITIONS`).

---

## 2. Task D — `MTAccount` and `MTUser` Fields & Direct Request Reliability (`pump_mode=0`)

### `OD15-D1` — Direct `*Request` vs Local Cache `*Get` in `pump_mode=0`
- **Date / Time (UTC):** `2026-12-07T20:10:37Z`
- **Procedure:** Connect with `pump_mode=0`. Retrieve an existing test login via `UserRequestByGroup("*")` (94 users returned), then compare `*Request*` vs `*Get*` / `UserLogins`.
- **Expected Result:** Direct `*Request*` methods succeed in `pump_mode=0`, while local cache `*Get*` methods fail/remain empty.
- **Actual Result:** **PASS**

| Method (`pump_mode=0`) | Result | Return Type / Count | Error (if False) |
|---|---|---|---|
| `UserRequest(login)` | **Success** | `MTUser` | — |
| `UserRequestByGroup(group)` | **Success** | `list[MTUser]` (93) | — |
| `UserRequestByGroupNumPy(group, fields)` | **Success** | `numpy.ndarray` (93) | — |
| `UserRequestByGroupCSV(group, fields)` | **Success** | `str` | — |
| `UserRequestByLogins([login])` | **Success** | `list[MTUser]` (1) | — |
| `UserAccountRequest(login)` | **Success** | `MTAccount` | — |
| `UserAccountRequestArray(group)` | **Success** | `list[MTAccount]` (93) | — |
| `UserAccountRequestByLogins([login])` | **Success** | `list[MTAccount]` (1) | — |
| `UserGet(login)` | **False** | — | `(-1, MT_RET_ERR_NOTFOUND: 13, 'Not found')` |
| `UserAccountGet(login)` | **False** | — | `(-1, MT_RET_ERR_NOTFOUND: 13, 'Not found')` |
| `UserLogins(group)` / `UserLogins("*")` | **False** | — | `(-1, MT_RET_ERR_NOTFOUND: 13, 'Not found')` |

### `OD15-D2` — Verified `MTUser` Properties (`UserRequest(login)` in `pump_mode=0`) — 48 Properties
- **Date / Time (UTC):** `2026-12-07T20:10:37Z`
- **Status:** **PASS**
- **Observed Types & Population:** All 48 properties are readable in `pump_mode=0`.
  - **Populated (`non_zero_or_non_empty == True` on tested account):** `Balance` (`float`), `BalancePrevDay` (`float`), `BalancePrevMonth` (`float`), `Country` (`str`), `EMail` (`str`), `EquityPrevDay` (`float`), `EquityPrevMonth` (`float`), `FirstName` (`str`), `Group` (`str`), `LastAccess` (`int`), `LastIP` (`str`), `LastPassChange` (`int`), `Leverage` (`int`), `Login` (`int`), `MQID` (`str`), `Name` (`str`), `Phone` (`str`), `Registration` (`int`), `Rights` (`int`), `VisitorID` (`int`).
  - **Zero/Empty on tested account (valid typed fields):** `Account` (`str`), `Address` (`str`), `Agent` (`int`), `CertSerialNumber` (`int`), `City` (`str`), `ClientID` (`int`), `Color` (`int`), `Comment` (`str`), `CommissionAgentDaily` (`float`), `CommissionAgentMonthly` (`float`), `CommissionDaily` (`float`), `CommissionMonthly` (`float`), `Company` (`str`), `Credit` (`float`), `ID` (`str`), `InterestRate` (`float`), `Language` (`int`), `LastName` (`str`), `LeadCampaign` (`str`), `LeadSource` (`str`), `LimitOrders` (`int`), `LimitPositionsValue` (`float`), `MiddleName` (`str`), `OTPSecret` (`str`), `PhonePassword` (`str`), `State` (`str`), `Status` (`str`), `ZIPCode` (`str`).
  - *(Security rule: `OTPSecret` and `PhonePassword` must NEVER be exposed by the gateway.)*

### `OD15-D3` — Verified `MTAccount` Properties (`UserAccountRequest(login)` in `pump_mode=0`) — 24 Properties
- **Date / Time (UTC):** `2026-12-07T20:10:37Z` and `2026-12-07T20:11:10Z` (verified on both idle login and login with active open position)
- **Status:** **PASS**
- **Observed Types & Population (Active Login with Open Position):**
  - **Populated (`non_zero == True`):** `Balance` (`float`), `BlockedProfit` (`float`), `Credit` (`float`), `CurrencyDigits` (`int`), `Equity` (`float`), `Floating` (`float`), `Login` (`int`), `Margin` (`float`), `MarginFree` (`float`), `MarginLevel` (`float`), `MarginLeverage` (`int`), `Profit` (`float`).
  - **Zero on tested account (valid typed fields):** `Assets` (`float`), `BlockedCommission` (`float`), `Liabilities` (`float`), `MarginInitial` (`float`), `MarginMaintenance` (`float`), `ObsoleteValue` (`float`), `SOActivation` (`int`), `SOEquity` (`float`), `SOLevel` (`float`), `SOMargin` (`float`), `SOTime` (`int`), `Storage` (`float`).
- **Key Conclusion:** `UserAccountRequest(login)` in `pump_mode=0` retrieves live server-computed `Equity`, `Floating`, `Margin`, `MarginFree`, `MarginLevel`, `Balance`, `Credit`, and `Profit` accurately without requiring `PUMP_MODE_USERS` or `PUMP_MODE_POSITIONS`!

