# MT5 Manager Python SDK — Verified Method & Symbol Inventory

**Status:** Planning & Specification Phase (Verified against local Windows x64 runtime)  
**Source of Truth:** Direct introspection of installed `mt5manager` wheel (`_core.cp314-win_amd64.pyd`, `_core.pyi`, `MT5APIManager64.dll`) and `docs/02-technical-reference/mt5manager_python_sdk_mcp_server_blueprint.md`.

---

## 1. Verified Runtime Environment

| Property | Observed Value |
|---|---|
| **OS / Architecture** | Windows x64 (`('64bit', 'WindowsPE') AMD64`) |
| **Python Interpreter** | `3.14.4` (`[MSC v.1944 64 bit (AMD64)]`) |
| **Package Name** | `mt5manager` |
| **Installed Version** | `5.0.5735` |
| **Wheel Tag** | `cp314-cp314-win_amd64` (Requires Python `>=3.7, <4`, `numpy>=1.7`; `numpy 2.4.4` installed) |
| **Wheel Metadata License** | `MIT` (MetaQuotes Ltd. — see `mt5manager-5.0.5735.dist-info/licenses/LICENSE.txt`; commercial redistribution of `MT5APIManager64.dll` still requires legal verification per Section 18 of `AI_AGENT_UNDERSTANDING.md`) |
| **Native Extension Load** | Verified (`import MT5Manager` succeeds; `MT5Manager.ManagerAPI(temp_dir)` and `MT5Manager.AdminAPI(temp_dir)` instantiate cleanly) |
| **Packaged Files** | `MT5APIManager64.dll` (6,901,408 B), `_core.cp314-win_amd64.pyd` (3,169,280 B), `_core.pyi` (1,091,658 B / 21,825 lines), `_core.cp314-win_amd64.pdb` (8,327,168 B), `__init__.py` (235 B) |
| **Native PE DLL Dependencies** | `_core.cp314-win_amd64.pyd` -> `ADVAPI32.dll`, `KERNEL32.dll`, `python314.dll`; `MT5APIManager64.dll` -> `ADVAPI32.dll`, `CRYPT32.dll`, `IPHLPAPI.DLL`, `KERNEL32.dll`, `OLEAUT32.dll`, `SHELL32.dll`, `USER32.dll`, `WS2_32.dll`, `ole32.dll` |
| **Live MT5 Server Connectivity** | **Not tested in this environment** — no live MT5 server credentials/host tested; all live-server behaviors marked `SDK verification required` |

---

## 2. Verification Legend & Behavioral Rules

* **Verification Status Categories:**
  * **Verified (Local Runtime + `_core.pyi`):** Symbol, signature/overload count, enum values, and instantiation verified against the installed `mt5manager 5.0.5735` wheel.
  * **SDK Verification Required (Live Server):** Signature verified locally, but live behavior, returned field population, latency, pagination limits, or server permission requirements must be tested against a live MT5 Trade/Manager Server.
* **Verified Error Model:** `MT5Manager` methods do **not** raise Python exceptions on MT5 API errors; they return `False` (or `None` when `False` is valid). Calling `MT5Manager.LastError()` returns `(internal_code: int, retcode: EnMTAPIRetcode, description: str)` (e.g., `(0, EnMTAPIRetcode.MT_RET_OK, '')` or `(-2, EnMTAPIRetcode.MT_RET_ERROR, 'No valid method for subscribtion')`).
* **Verified Entity Construction Rule:** Data classes (e.g. `MTUser(manager)`) accept an active `ManagerAPI` or `AdminAPI` parent instance.
* **Verified Data Directory Isolation:** Calling `MT5Manager.ManagerAPI(data_path)` immediately initializes a `logs/` subdirectory inside `data_path` (verified locally).
* **Verified `__init__.py` Path Hook:** `MT5Manager/__init__.py` automatically calls `InitializeManagerAPIPath(module_path=module_dir, work_path=script_dir)` at import time.

---

## 3. Module-Level Functions (4 Verified)

| Function | Signature (`_core.pyi`) | Purpose | Classification | V1.0 Status | Verification |
|---|---|---|---|---|---|
| `InitializeManagerAPIPath` | `(module_path: str, work_path: str) -> bool` | Initializes DLL/working path before creating API instances (auto-called by `__init__.py`) | Session/Diagnostics | V1.0 approved | Verified (`_core.pyi` + runtime) |
| `LastError` | `() -> tuple[int, EnMTAPIRetcode, str]` | Retrieves last SDK error tuple `(internal_code, EnMTAPIRetcode, description)` | Session/Diagnostics | V1.0 approved | Verified (`_core.pyi` + runtime) |
| `LicenseCheckAdmin` | `(admin: AdminAPI, name: str) -> bool` | Checks MT5 Admin API license signature | Session/Diagnostics | V1.0 approved | Verified (`_core.pyi` + runtime) |
| `LicenseCheckManager` | `(manager: ManagerAPI, name: str) -> bool` | Checks MT5 Manager API license signature | Session/Diagnostics | V1.0 approved | Verified (`_core.pyi` + runtime) |

---

## 4. Top-Level Enumerations & `EnPumpModes`

### 4.1 Top-Level Enums (7 Verified)

| Enum Name | Member Count (`__members__`) | Notes |
|---|---|---|
| `EnMTAPIRetcode` | 197 | Sample members: `MT_RET_OK, MT_RET_OK_NONE, MT_RET_ERROR, MT_RET_ERR_PARAMS, MT_RET_ERR_DATA, MT_RET_ERR_DISK, MT_RET_ERR_MEM, MT_RET_ERR_NETWORK`... |
| `EnMTFeederConstants` | 2 | Sample members: `MT_FEEDER_DEALER, MT_FEEDER_OFFSET`... |
| `EnMTLogCode` | 8 | Sample members: `MTLogFolder, MTLogOK, MTLogWarn, MTLogErr, MTLogAtt, MTLogLogin, MTLogFirst, MTLogLast`... |
| `EnMTLogFlags` | 4 | Sample members: `LOG_FLAGS_NONE, LOG_FLAGS_CORRUPTED, LOG_FLAGS_FIRST, LOG_FLAGS_ALL`... |
| `EnMTLogRequestMode` | 5 | Sample members: `MTLogModeStd, MTLogModeErr, MTLogModeFull, MTLogModeFirst, MTLogModeLast`... |
| `EnMTLogType` | 15 | Sample members: `MTLogTypeAll, MTLogTypeCfg, MTLogTypeSys, MTLogTypeNet, MTLogTypeHst, MTLogTypeUser, MTLogTypeTrade, MTLogTypeAPI`... |
| `EnSplitRounding` | 5 | Sample members: `SPLIT_ROUNDING_STANDARD, SPLIT_ROUNDING_DOWN, SPLIT_ROUNDING_UP, SPLIT_ROUNDING_FIRST, SPLIT_ROUNDING_LAST`... |

### 4.2 `ManagerAPI.EnPumpModes` Flags (16 Flags Verified)

`ManagerAPI.EnPumpModes` (`enum.IntFlag`) members verified at runtime:
`PUMP_MODE_USERS`, `PUMP_MODE_ACTIVITY`, `PUMP_MODE_MAIL`, `PUMP_MODE_ORDERS`, `PUMP_MODE_NEWS`, `PUMP_MODE_POSITIONS`, `PUMP_MODE_GROUPS`, `PUMP_MODE_SYMBOLS`, `PUMP_MODE_HOLIDAYS`, `PUMP_MODE_TIME`, `PUMP_MODE_GATEWAYS`, `PUMP_MODE_REQUESTS`, `PUMP_MODE_PLUGINS`, `PUMP_MODE_CLIENTS`, `PUMP_MODE_SUBSCRIPTIONS`, `PUMP_MODE_FULL`

### 4.3 `AdminAPI.EnPumpModes` Flags (3 Flags Verified)

`AdminAPI.EnPumpModes` (`enum.IntFlag`) members verified at runtime:
`PUMP_MODE_MAIL`, `PUMP_MODE_NEWS`, `PUMP_MODE_FULL`

---

## 5. Verified Event Sink Callback Names (Binary + Runtime `Subscribe` Probing)

`MT5Manager` uses Python duck typing for event sinks. Registering an empty sink returns `False` with `LastError() == (-2, MT_RET_ERROR, 'No valid method for subscribtion')`. The table below lists callback method names verified both in `_core.cp314-win_amd64.pyd` and accepted by `*Subscribe()` calls locally:

| Subscribe Method | Unsubscribe Method | Verified Callback Method Names | Required Pump Mode | V1.0 Status | Notes |
|---|---|---|---|---|---|
| `Subscribe` | `Unsubscribe` | `OnConnect`, `OnDisconnect` | Any (`0` or pump flags) | V1.0 approved | Connection lifecycle callbacks; parameter arity requires live server check |
| `PositionSubscribe` | `PositionUnsubscribe` | `OnPositionAdd`, `OnPositionUpdate`, `OnPositionDelete`, `OnPositionClean`, `OnPositionSync` | `PUMP_MODE_POSITIONS` | V1.0 approved | `OnPositionAdd(position)`, `OnPositionUpdate(position)` confirmed in blueprint |
| `OrderSubscribe` | `OrderUnsubscribe` | `OnOrderAdd`, `OnOrderUpdate`, `OnOrderDelete`, `OnOrderClean`, `OnOrderSync` | `PUMP_MODE_ORDERS` | V1.0 approved | Exact callback parameters require live server test |
| `DealSubscribe` | `DealUnsubscribe` | `OnDealAdd`, `OnDealUpdate`, `OnDealDelete`, `OnDealClean`, `OnDealSync` | Deal stream (verify pump flag) | V1.0 approved | Exact callback parameters & pump flag require live server test |
| `TickSubscribe` | `TickUnsubscribe` | `OnTick`, `OnTickStat`, `OnTickFeeder`, `OnTickStatFeeder` | `PUMP_MODE_SYMBOLS` + `SelectedAdd` | V1.0 approved | `OnTick(symbol, tick)` & `OnTickStat(stat)` confirmed in blueprint |
| `BookSubscribe` / `BookSubscribeBatch` | `BookUnsubscribe` / `BookUnsubscribeBatch` | `OnBook` | `PUMP_MODE_SYMBOLS` | SDK verification required | Returned `MT_RET_ERR_NOTFOUND` offline (symbol cache empty); valid name |
| `UserSubscribe` | `UserUnsubscribe` | `OnUserAdd`, `OnUserAddExt`, `OnUserUpdate`, `OnUserDelete`, `OnUserClean`, `OnUserSync`, `OnUserLogin`, `OnUserLoginExt`, `OnUserLogout`, `OnUserLogoutExt`, `OnUserChangePassword`, `OnUserArchive`, `OnUserRestore` | `PUMP_MODE_USERS` | V1.0 approved | `OnUserDelete(user)` confirmed in blueprint; others require live param verification |
| `UserAccountSubscribe` | `UserAccountUnsubscribe` | `OnAccountMarginCallEnter`, `OnAccountMarginCallLeave`, `OnAccountStopOutEnter`, `OnAccountStopOutLeave` | `PUMP_MODE_USERS` / `PUMP_MODE_POSITIONS` (verify) | V1.0 approved | Margin-call and stop-out risk events; callback params require live test |
| `GroupSubscribe` | `GroupUnsubscribe` | `OnGroupAdd`, `OnGroupUpdate`, `OnGroupDelete`, `OnGroupSync` | `PUMP_MODE_GROUPS` | V1.0 approved | Used to keep internal group list & permissions synchronized |
| `SymbolSubscribe` | `SymbolUnsubscribe` | `OnSymbolAdd`, `OnSymbolUpdate`, `OnSymbolDelete`, `OnSymbolSync` | `PUMP_MODE_SYMBOLS` | V1.0 approved | Symbol config updates |
| `SummarySubscribe` | `SummaryUnsubscribe` | `OnSummaryUpdate` | `PUMP_MODE_POSITIONS` (verify) | SDK verification required | Aggregated dealing summary updates |
| `ExposureSubscribe` | `ExposureUnsubscribe` | `OnExposureUpdate` | `PUMP_MODE_POSITIONS` (verify) | SDK verification required | Currency/symbol exposure updates |
| `TimeSubscribe` | `TimeUnsubscribe` | `OnTimeUpdate`, `OnTimeSync` | `PUMP_MODE_TIME` | V1.0 approved | Server time config/sync |
| `RequestSubscribe` | `RequestUnsubscribe` | `OnRequestAdd`, `OnRequestUpdate`, `OnRequestDelete`, `OnRequestSync` | `PUMP_MODE_REQUESTS` | V2.0 future | Dealer request queue (excluded from V1.0) |

> **Critical Threading Rule (Verified in Blueprint):** Native callbacks run on the SDK internal network thread. Never call `*Request`, `*Update`, `*Delete`, `*Send`, or `Dealer*` methods inside a sink callback; copy fields immediately and push to a thread-safe queue.

---

## 6. Key Exposed Entity Classes & Properties (82 Classes Verified)

All 82 top-level classes in `MT5Manager` were verified. Key V1.0 read-only entity schemas:

* **`MTUser`** (48 properties): `Account`, `Address`, `Agent`, `Balance`, `BalancePrevDay`, `BalancePrevMonth`, `CertSerialNumber`, `City`, `ClientID`, `Color`, `Comment`, `CommissionAgentDaily`, `CommissionAgentMonthly`, `CommissionDaily`, `CommissionMonthly`, `Company`, `Country`, `Credit`, `EMail`, `EquityPrevDay`, `EquityPrevMonth`, `FirstName`, `Group`, `ID`, `InterestRate`, `Language`, `LastAccess`, `LastIP`, `LastName`, `LastPassChange`, `LeadCampaign`, `LeadSource`, `Leverage`, `LimitOrders`, `LimitPositionsValue`, `Login`, `MQID`, `MiddleName`, `Name`, `OTPSecret`, `Phone`, `PhonePassword`, `Registration`, `Rights`, `State`, `Status`, `VisitorID`, `ZIPCode`
* **`MTAccount`** (24 properties): `Assets`, `Balance`, `BlockedCommission`, `BlockedProfit`, `Credit`, `CurrencyDigits`, `Equity`, `Floating`, `Liabilities`, `Login`, `Margin`, `MarginFree`, `MarginInitial`, `MarginLevel`, `MarginLeverage`, `MarginMaintenance`, `ObsoleteValue`, `Profit`, `SOActivation`, `SOEquity`, `SOLevel`, `SOMargin`, `SOTime`, `Storage`
* **`MTPosition`** (36 properties): `Action`, `ActionGateway`, `ActivationFlags`, `ActivationMode`, `ActivationPrice`, `ActivationTime`, `Comment`, `ContractSize`, `Dealer`, `Digits`, `DigitsCurrency`, `ExpertID`, `ExpertPositionID`, `ExternalID`, `Login`, `ModificationFlags`, `ObsoleteValue`, `Position`, `PriceCurrent`, `PriceGateway`, `PriceOpen`, `PriceSL`, `PriceTP`, `Profit`, `RateMargin`, `RateProfit`, `Reason`, `Storage`, `Symbol`, `TimeCreate`, `TimeCreateMsc`, `TimeUpdate`, `TimeUpdateMsc`, `Volume`, `VolumeExt`, `VolumeGatewayExt`
* **`MTOrder`** (38 properties): `ActivationFlags`, `ActivationMode`, `ActivationPrice`, `ActivationTime`, `Comment`, `ContractSize`, `Dealer`, `Digits`, `DigitsCurrency`, `ExpertID`, `ExternalID`, `Login`, `ModificationFlags`, `Order`, `PartyID`, `PositionByID`, `PositionID`, `PriceCurrent`, `PriceOrder`, `PriceSL`, `PriceTP`, `PriceTrigger`, `RateMargin`, `Reason`, `State`, `Symbol`, `TimeDone`, `TimeDoneMsc`, `TimeExpiration`, `TimeSetup`, `TimeSetupMsc`, `Type`, `TypeFill`, `TypeTime`, `VolumeCurrent`, `VolumeCurrentExt`, `VolumeInitial`, `VolumeInitialExt`
* **`MTDeal`** (46 properties): `Action`, `ActionGateway`, `Comment`, `Commission`, `ContractSize`, `Deal`, `Dealer`, `Digits`, `DigitsCurrency`, `Entry`, `ExpertID`, `ExternalID`, `Fee`, `Flags`, `Gateway`, `Login`, `MarketAsk`, `MarketBid`, `MarketLast`, `ModificationFlags`, `ObsoleteValue`, `Order`, `PartyID`, `PositionID`, `Price`, `PriceGateway`, `PricePosition`, `PriceSL`, `PriceTP`, `Profit`, `ProfitRaw`, `RateMargin`, `RateProfit`, `Reason`, `Storage`, `Symbol`, `TickSize`, `TickValue`, `Time`, `TimeMsc`, `Value`, `Volume`, `VolumeClosed`, `VolumeClosedExt`, `VolumeExt`, `VolumeGatewayExt`
* **`MTConGroup`** (44 properties): `AuthMode`, `AuthOTPMode`, `AuthPasswordMin`, `Company`, `CompanyCatalog`, `CompanyDepositPage`, `CompanyEmail`, `CompanyPage`, `CompanySupportEmail`, `CompanySupportPage`, `CompanyWithdrawalPage`, `Currency`, `CurrencyDigits`, `DemoDeposit`, `DemoInactivityPeriod`, `DemoLeverage`, `Group`, `LimitHistory`, `LimitOrders`, `LimitPositions`, `LimitSymbols`, `MailMode`, `MarginCall`, `MarginFlags`, `MarginFloatingLeverage`, `MarginFreeMode`, `MarginFreeProfitMode`, `MarginMode`, `MarginSOMode`, `MarginStopOut`, `NewsCategory`, `NewsMode`, `PermissionsFlags`, `ReportsEmail`, `ReportsFlags`, `ReportsMode`, `ReportsSMTP`, `ReportsSMTPLogin`, `ReportsSMTPPass`, `Server`, `TradeFlags`, `TradeInterestrate`, `TradeTransferMode`, `TradeVirtualCredit`
* **`MTConSymbol`** (109 properties): `AccruedInterest`, `Basis`, `BookVolumeMode`, `CFI`, `CalcMode`, `Category`, `ChartMode`, `Color`, `ColorBackground`, `ContractSize`, `Country`, `CurrencyBase`, `CurrencyBaseDigits`, `CurrencyMargin`, `CurrencyMarginDigits`, `CurrencyProfit`, `CurrencyProfitDigits`, `Description`, `Digits`, `Exchange`, `ExecMode`, `ExpirFlags`, `FaceValue`, `FillFlags`, `FilterDiscard`, `FilterGap`, `FilterGapTicks`, `FilterHard`, `FilterHardTicks`, `FilterSoft`, `FilterSoftTicks`, `FilterSpreadMax`, `FilterSpreadMin`, `FreezeLevel`, `GTCMode`, `IECheckMode`, `IEFlags`, `IESlipLosing`, `IESlipProfit`, `IETimeout`, `IEVolumeMax`, `IEVolumeMaxExt`, `ISIN`, `Industry`, `International`, `MarginFlags`, `MarginHedged`, `MarginInitial`, `MarginLimit`, `MarginLong`, `MarginMaintenance`, `MarginRateCurrency`, `MarginRateLiquidity`, `MarginShort`, `MarginStop`, `MarginStopLimit`, `Multiply`, `OptionsMode`, `OrderFlags`, `Page`, `Path`, `Point`, `PriceLimitMax`, `PriceLimitMin`, `PriceSettle`, `PriceStrike`, `QuotesTimeout`, `REFlags`, `RETimeout`, `Sector`, `Source`, `SpliceTimeDays`, `SpliceTimeType`, `SpliceType`, `Spread`, `SpreadBalance`, `SpreadDiff`, `SpreadDiffBalance`, `StopsLevel`, `SubscriptionsDelay`, `SwapFlags`, `SwapLong`, `SwapMode`, `SwapRateFriday`, `SwapRateMonday`, `SwapRateSaturday`, `SwapRateSunday`, `SwapRateThursday`, `SwapRateTuesday`, `SwapRateWednesday`, `SwapShort`, `SwapYearDays`, `Symbol`, `TickBookDepth`, `TickFlags`, `TickSize`, `TickValue`, `TimeExpiration`, `TimeStart`, `TradeFlags`, `TradeMode`, `VolumeLimit`, `VolumeLimitExt`, `VolumeMax`, `VolumeMaxExt`, `VolumeMin`, `VolumeMinExt`, `VolumeStep`, `VolumeStepExt`
* **`MTTickShort`** (8 properties): `ask`, `bid`, `datetime`, `datetime_msc`, `flags`, `last`, `volume`, `volume_ext`
* **`MTTickStat`** (37 properties): `ask_high`, `ask_low`, `bid_high`, `bid_low`, `datetime`, `datetime_msc`, `last_high`, `last_low`, `price_aw`, `price_close`, `price_greeks_delta`, `price_greeks_gamma`, `price_greeks_omega`, `price_greeks_rho`, `price_greeks_theta`, `price_greeks_vega`, `price_obsolete`, `price_open`, `price_sensitivity`, `price_theoretical`, `price_volatility`, `symbol`, `trade_buy_orders`, `trade_buy_volume`, `trade_buy_volume_ext`, `trade_deals`, `trade_interest`, `trade_sell_orders`, `trade_sell_volume`, `trade_sell_volume_ext`, `trade_turnover`, `trade_volume`, `trade_volume_ext`, `vol_high`, `vol_high_ext`, `vol_low`, `vol_low_ext`
* **`MTTick`** (10 properties): `ask`, `bank`, `bid`, `datetime`, `datetime_msc`, `flags`, `last`, `symbol`, `volume`, `volume_ext`
* **`MTSummary`** (23 properties): `Digits`, `PositionClients`, `PositionCoverage`, `PriceBuyClients`, `PriceBuyCoverage`, `PriceSellClients`, `PriceSellCoverage`, `ProfitClients`, `ProfitCoverage`, `ProfitFullClients`, `ProfitFullCoverage`, `ProfitUncovered`, `ProfitUncoveredFull`, `Symbol`, `VolumeBuyClients`, `VolumeBuyClientsExt`, `VolumeBuyCoverage`, `VolumeBuyCoverageExt`, `VolumeNet`, `VolumeSellClients`, `VolumeSellClientsExt`, `VolumeSellCoverage`, `VolumeSellCoverageExt`
* **`MTExposure`** (6 properties): `Digits`, `PriceRate`, `Symbol`, `VolumeClients`, `VolumeCoverage`, `VolumeNet`
* **`MTDaily`** (46 properties): `AgentDaily`, `AgentMonthly`, `Balance`, `BalancePrevDay`, `BalancePrevMonth`, `CommissionDaily`, `CommissionMonthly`, `Company`, `Credit`, `Currency`, `CurrencyDigits`, `DailyAgent`, `DailyBalance`, `DailyBonus`, `DailyCharge`, `DailyCommFee`, `DailyCommInstant`, `DailyCommRound`, `DailyCorrection`, `DailyCredit`, `DailyDividend`, `DailyInterest`, `DailyProfit`, `DailySOCompensation`, `DailySOCompensationCredit`, `DailyStorage`, `DailyTaxes`, `Datetime`, `DatetimePrev`, `EMail`, `EquityPrevDay`, `EquityPrevMonth`, `Group`, `InterestRate`, `Login`, `Margin`, `MarginFree`, `MarginLevel`, `MarginLeverage`, `Name`, `ObsoleteValue`, `Profit`, `ProfitAssets`, `ProfitEquity`, `ProfitLiabilities`, `ProfitStorage`
* **`MTOnline`** (8 properties): `Address`, `Build`, `ComputerID`, `Group`, `Login`, `SessionID`, `Time`, `Type`
* **`MTClient`** (65 properties): `AddressCity`, `AddressCountry`, `AddressPostcode`, `AddressState`, `AddressStreet`, `AssignedManager`, `ClientExternalID`, `ClientOrigin`, `ClientOriginLogin`, `ClientStatus`, `ClientType`, `CompanyAddress`, `CompanyCountry`, `CompanyLei`, `CompanyLicenseAuthority`, `CompanyLicenseNumber`, `CompanyName`, `CompanyRegAuthority`, `CompanyRegDate`, `CompanyRegNumber`, `CompanyVat`, `CompanyWebsite`, `ComplianceApprovedBy`, `ComplianceClientCategory`, `ComplianceDateApproval`, `ComplianceDateTermination`, `ContactEmail`, `ContactLanguage`, `ContactLastDate`, `ContactMessengers`, `ContactPhone`, `ContactPreferred`, `ContactSocialNetworks`, `DateCreated`, `DateModified`, `ExperienceCFD`, `ExperienceFX`, `ExperienceFutures`, `ExperienceStocks`, `Introducer`, `KYCStatus`, `LeadCampaign`, `LeadSource`, `PersonAnnualDeposit`, `PersonAnnualIncome`, `PersonBirthDate`, `PersonCitizenship`, `PersonDocumentDate`, `PersonDocumentExpiration`, `PersonDocumentExtra`, `PersonDocumentNumber`, `PersonDocumentType`, `PersonEducation`, `PersonEmployment`, `PersonGender`, `PersonIndustry`, `PersonLastName`, `PersonMiddleName`, `PersonName`, `PersonNetWorth`, `PersonTaxID`, `PersonTitle`, `PersonWealthSource`, `RecordID`, `TradingGroup`
* **`MTChartBar`** (8 properties): `close`, `datetime`, `high`, `low`, `open`, `spread`, `tick_volume`, `volume`
* **`MTBook`** (5 properties): `datetime`, `datetime_msc`, `flags`, `items_total`, `symbol`
* **`MTBookItem`** (4 properties): `price`, `type`, `volume`, `volume_ext`
* **`MTConTime`** (5 properties): `Daylight`, `DaylightState`, `TimeServer`, `TimeTable`, `TimeZone`
* **`MTConCommon`** (25 properties): `AccountDepositURL`, `AccountURL`, `AccountWithdrawalURL`, `ExpirationLicense`, `ExpirationSupport`, `LimitAccounts`, `LimitDeals`, `LimitGroups`, `LimitSymbols`, `LimitTradeServers`, `LimitWebServers`, `LiveUpdateMode`, `Name`, `NameFull`, `Owner`, `OwnerEmail`, `OwnerHost`, `OwnerID`, `Product`, `TotalDeals`, `TotalOrders`, `TotalOrdersHistory`, `TotalPositions`, `TotalUsers`, `TotalUsersReal`
* **`MTLogRecordPy`** (10 properties): `code`, `datetime`, `datetime_msc`, `flags`, `message`, `n_fields`, `n_sequence_fields`, `n_unnamed_fields`, `source`, `type`

Other exposed classes in `MT5Manager`: `MTCertificate`, `MTConAddressRange`, `MTConAutoAction`, `MTConAutoCondition`, `MTConAutoParam`, `MTConAutomation`, `MTConBackupFolder`, `MTConClusterState`, `MTConCommTier`, `MTConCommission`, `MTConCondition`, `MTConEmail`, `MTConFeeder`, `MTConFeederModule`, `MTConFeederTranslate`, `MTConFirewall`, `MTConGateway`, `MTConGatewayModule`, `MTConGatewayTranslate`, `MTConGroupSymbol`, `MTConHistorySync`, `MTConHoliday`, `MTConLeverage`, `MTConLeverageRule`, `MTConLeverageTier`, `MTConManager`, `MTConManagerAccess`, `MTConManagerReport`, `MTConMessenger`, `MTConMessengerCountry`, `MTConMessengerGroup`, `MTConParam`, `MTConPlugin`, `MTConPluginModule`, `MTConReport`, `MTConReportModule`, `MTConRoute`, `MTConRouteDealer`, `MTConServer`, `MTConServerAccess`, `MTConServerAntiDDoS`, `MTConServerBackup`, `MTConServerHistory`, `MTConServerRange`, `MTConServerTrade`, `MTConSpread`, `MTConSpreadLeg`, `MTConSymbolSession`, `MTConVPS`, `MTConVPSCondition`, `MTConVPSGroup`, `MTConVPSRule`, `MTConfirm`, `MTGeo`, `MTLicenseCheck`, `MTMail`, `MTMailRange`, `MTNews`, `MTRequest`

---

## 7. `ManagerAPI` Complete Method Inventory (356 Methods)

Every method below was extracted from `_core.pyi` of `mt5manager 5.0.5735`. For methods with multiple overloads, signatures are separated by `\|`.

| Method | Signature(s) (`_core.pyi`) | Domain | Read/Write | Pump / Precondition | V1.0 Status | Notes |
|---|---|---|---|---|---|---|
| `BookGet` | `(self, symbol) -> Any` | Market Data/Book | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `BookSubscribe` | `(self, symbol, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `BookSubscribeBatch` | `(self, symbol_list, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `BookUnsubscribe` | `(self, symbol, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `BookUnsubscribeBatch` | `(self, symbol_list, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `ChartDelete` | `(self, symbol, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartReplace` | `(self, symbol, from_date, to_date, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartRequest` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Charts | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `ChartSplit` | `(self, symbol, new_shares, old_shares, rounding_rule, from_date, to_date) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartUpdate` | `(self, symbol, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientAdd` | `(self, client: MTClient) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientAddBatch` | `(self, clients: list[MTClient]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientDelete` | `(self, client_id: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientDeleteBatch` | `(self, clients: list[int]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientRequest` | `(self, client_d: int) -> Any` | CRM Clients | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `ClientRequestByGroup` | `(self, group: str) -> Any` | CRM Clients | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `ClientRequestHistory` | `(self, client_id: int, author: int, from_date, to_date) -> Any` | CRM Clients | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `ClientUpdate` | `(self, client: MTClient) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUpdateBatch` | `(self, clients: list[MTClient]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserAdd` | `(self, client_id: int, login: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserAddBatch` | `(self, client_id: int, logins: list[int]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserDelete` | `(self, client_id: int, login: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserDeleteBatch` | `(self, client_id: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserRequest` | `(self, client_id: int) -> Any` | CRM Clients | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `Connect` | `(self, server, login, password, pump_mode, timeout) -> Any` | Session | Lifecycle | Configures pump_mode | V1.0 approved | Core connection lifecycle; returns bool |
| `DailyRequest` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DailyRequestByGroup` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DailyRequestByLogins` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DailyRequestLight` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DailyRequestLightByGroup` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DailyRequestLightByLogins` | `(self, login, from_date, to_date) -> Any` | Daily Reports | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealAdd` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealAddBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealDelete` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealDeleteBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealPerform` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealPerformBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealRequest` | `(self, ticket) -> Any` `\|` `(self, login, from_date, to_date) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroup` | `(self, group, from_date, to_date) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroupCSV` | `(self, group, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroupNumPy` | `(self, group, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroupSymbol` | `(self, group, symbol, from_date, to_date) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroupSymbolCSV` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByGroupSymbolNumPy` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLogins` | `(self, login_list, from_date, to_date) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLoginsCSV` | `(self, login_list, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLoginsNumPy` | `(self, login_list, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLoginsSymbol` | `(self, login_list, group, from_date, to_date) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLoginsSymbolCSV` | `(self, login_list, group, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByLoginsSymbolNumPy` | `(self, login_list, group, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByTickets` | `(self, ticket_list) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestCSV` | `(self, login, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestNumPy` | `(self, login, from_date, to_date, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestPage` | `(self, login, from_date, to_date, offset, total) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestPageCSV` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealRequestPageNumPy` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Deals | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `DealSubscribe` | `(self, deal_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `DealUnsubscribe` | `(self, deal_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `DealUpdate` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealUpdateBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealerAnswer` | `(self, answer) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerBalance` | `(self, login, value, type, comment) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerBalanceRaw` | `(self, login, value, type, comment) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerGet` | `(self) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerLock` | `(self, request_id) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerSend` | `(self, request, sink) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerStart` | `(self) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerStop` | `(self) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `DealerUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `Disconnect` | `(self) -> Any` | Session | Lifecycle | Configures pump_mode | V1.0 approved | Core connection lifecycle; returns bool |
| `EmailSend` | `(self, account, to, to_name, subject, body) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ExposureCurrency` | `(self) -> str` `\|` `(self, currency: str) -> Any` | Risk/Summary | Read (0-arg) / Session Config (1-arg) | PUMP_MODE_POSITIONS | V1.0 approved (0-arg Read only) | 0-arg getter is read-only; 1-arg setter is internal config only |
| `ExposureGet` | `(self, symbol: str) -> MTExposure` | Risk/Exposure | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `ExposureGetAll` | `(self) -> list[MTExposure]` | Risk/Exposure | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `ExposureNext` | `(self, pos: int) -> MTExposure` | Risk/Exposure | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `ExposureSubscribe` | `(self, callback) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `ExposureTotal` | `(self) -> int` | Risk/Exposure | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `ExposureUnsubscribe` | `(self, callback) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `GeoResolve` | `(self, address: str, flags: int) -> MTGeo` | GeoIP | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `GeoResolveBatch` | `(self, addresses: list[str], flags: int) -> tuple[list[MTGeo], list[int]]` | GeoIP | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `GroupGet` | `(self, name) -> Any` | Groups | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `GroupNext` | `(self, pos) -> Any` | Groups | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `GroupRequest` | `(self, name) -> Any` | Groups | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `GroupRequestArray` | `(self, mask) -> Any` | Groups | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `GroupSubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `GroupTotal` | `(self) -> Any` | Groups | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `GroupUnsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `GroupUpdate` | `(self, group) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GroupUpdateBatch` | `(self, group_list) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistoryRequest` | `(self, login, from_date, to_date) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroup` | `(self, group, from_date, to_date) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroupCSV` | `(self, group, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroupNumPy` | `(self, group, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroupSymbol` | `(self, group, symbol, from_date, to_date) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroupSymbolCSV` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByGroupSymbolNumPy` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLogins` | `(self, login_list, from_date, to_date) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLoginsCSV` | `(self, login_list, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLoginsNumPy` | `(self, login_list, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLoginsSymbol` | `(self, login_list, symbol, from_date, to_date) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLoginsSymbolCSV` | `(self, login_list, symbol, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByTickets` | `(self, ticket_list) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestCSV` | `(self, login, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestNumPy` | `(self, login, from_date, to_date, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestPage` | `(self, login, from_date, to_date, offset, total) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestPageCSV` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HistoryRequestPageNumPy` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Orders History | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `HolidayGetArray` | `(self) -> Any` | Holidays | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `HolidayNext` | `(self, pos) -> Any` | Holidays | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `HolidaySubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `HolidayTotal` | `(self) -> Any` | Holidays | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `HolidayUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `LeverageGet` | `(self, name: str) -> MTConLeverage` | Leverage | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `LeverageNext` | `(self, pos: int) -> MTConLeverage` | Leverage | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `LeverageRequest` | `(self, name) -> MTConLeverage` | Leverage | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `LeverageRequestArray` | `(self, mask) -> list[MTConLeverage]` | Leverage | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `LeverageSubscribe` | `(self, callback) -> bool` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `LeverageTotal` | `(self) -> int` | Leverage | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `LeverageUnsubscribe` | `(self, callback) -> bool` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `LicenseCheck` | `(self, check: MTLicenseCheck) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `LoggerFlush` | `(self) -> Any` | Server Logs | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LoggerOut` | `(self, code, msg) -> Any` | Server Logs | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LoggerServerRequest` | `(self, mode, type, from_date, to_date, filter) -> Any` | Server Logs | Read | Pump mode 0 or any active session (direct server query) | SDK verification required | Verified in _core.pyi; live server test required |
| `MailSend` | `(self, mail: MTMail) -> bool` | Mail | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerCurrent` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `MessengerSend` | `(self, destination, group, sender, text) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerVerifyPhone` | `(self, phone_number) -> Any` | Messenger | Control / External Action | Active session | V2.0 future / Excluded in V1.0 | External messenger verification not in V1.0 scope |
| `NetworkAddress` | `(self) -> str` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `NetworkBytesRead` | `(self) -> int` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `NetworkBytesSent` | `(self) -> int` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `NetworkRescan` | `(self, flags: int, timeout: int) -> bool` | Session/Diagnostics | Control (Non-trading) | Active session | SDK verification required | Rescans access points; internal connection manager only |
| `NetworkServer` | `(self) -> str` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `NewsBodyRequest` | `(self, id) -> MTNews` | News | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `NewsGet` | `(self) -> Any` | News | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `NewsNext` | `(self, pos) -> Any` | News | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `NewsSend` | `(self, news) -> Any` | News | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NewsSubscribe` | `(self, news_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NewsTotal` | `(self) -> Any` | News | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `NewsUnsubscribe` | `(self, news_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NotificationsSend` | `(self, metaquotes_id, message) -> Any` `\|` `(self, login_list, message) -> Any` | Notifications | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OnlineDisconnect` | `(self, online) -> Any` | Online Sessions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OnlineDisconnectBatch` | `(self, online_list) -> Any` | Online Sessions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OnlineGet` | `(self, login) -> Any` | Online Sessions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OnlineGetArray` | `(self) -> Any` | Online Sessions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OnlineNext` | `(self, pos) -> Any` | Online Sessions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OnlineTotal` | `(self) -> Any` | Online Sessions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderAdd` | `(self, order) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderAddBatch` | `(self, orders_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderCancel` | `(self, ticket) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderCancelBatch` | `(self, ticket_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderDelete` | `(self, ticket) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderDeleteBatch` | `(self, ticket_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderGet` | `(self, ticket: int) -> MTOrder` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByGroup` | `(self, group) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByGroupCSV` | `(self, group, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByGroupNumPy` | `(self, group, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByLogins` | `(self, login_list) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByLoginsCSV` | `(self, login_list, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByLoginsNumPy` | `(self, login_list, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetBySymbol` | `(self, group: str, symbol: str) -> list[MTOrder]` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetBySymbolCSV` | `(self, group: str, symbol: str, fields: str) -> str` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetBySymbolNumPy` | `(self, group: str, symbol: str, fields: str) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByTickets` | `(self, ticket_list) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetOpen` | `(self, login) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetOpenCSV` | `(self, login, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderGetOpenNumPy` | `(self, login, fields) -> Any` | Orders | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequest` | `(self, ticket: int) -> MTOrder` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroup` | `(self, group) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroupCSV` | `(self, group, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroupNumPy` | `(self, group, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroupSymbol` | `(self, group, symbol) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroupSymbolCSV` | `(self, group, symbol, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByGroupSymbolNumPy` | `(self, group, symbol, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLogins` | `(self, login_list) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLoginsCSV` | `(self, login_list, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLoginsNumPy` | `(self, login_list, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLoginsSymbol` | `(self, login_list, symbol) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLoginsSymbolCSV` | `(self, login_list, symbol, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByTickets` | `(self, ticket_list) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestOpen` | `(self, login) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestOpenCSV` | `(self, login, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderRequestOpenNumPy` | `(self, login, fields) -> Any` | Orders | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `OrderSubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `OrderUnsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `OrderUpdate` | `(self, order) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderUpdateBatch` | `(self, orders_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PasswordChange` | `(self, type: int, password: str) -> Any` | Session/Admin | Write (Admin) | Active session | V2.0 future / Excluded in V1.0 | Admin/credential mutation excluded from V1.0 |
| `PluginGet` | `(self, name) -> Any` | Server Plugins | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `PluginNext` | `(self, pos) -> Any` | Server Plugins | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `PluginTotal` | `(self) -> Any` | Server Plugins | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `PluginUpdate` | `(self, plugin) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionDelete` | `(self, position) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionDeleteBatch` | `(self, positions_list) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionDeleteByTicket` | `(self, ticket) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionGet` | `(self, login: int, symbol: str) -> MTPosition` `\|` `(self, login: int) -> list[MTPosition]` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByGroup` | `(self, group) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByGroupCSV` | `(self, group, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByGroupNumPy` | `(self, group, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByLogins` | `(self, login_list) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByLoginsCSV` | `(self, login_list, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByLoginsNumPy` | `(self, login_list, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetBySymbol` | `(self, group, symbol) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetBySymbolCSV` | `(self, group, symbol, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetBySymbolNumPy` | `(self, group, symbol, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByTicket` | `(self, ticket: int) -> MTPosition` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByTickets` | `(self, ticket_list) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetCSV` | `(self, login, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionGetNumPy` | `(self, login, fields) -> Any` | Positions | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequest` | `(self, login: int) -> list[MTPosition]` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroup` | `(self, group) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroupCSV` | `(self, group, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroupNumPy` | `(self, group, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroupSymbol` | `(self, group, symbol) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroupSymbolCSV` | `(self, group, symbol, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByGroupSymbolNumPy` | `(self, group, symbol, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLogins` | `(self, login_list) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLoginsCSV` | `(self, login_list, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLoginsNumPy` | `(self, login_list, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLoginsSymbol` | `(self, login_list, symbol) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLoginsSymbolCSV` | `(self, login_list, symbol, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByTickets` | `(self, ticket_list) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestCSV` | `(self, login, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionRequestNumPy` | `(self, login, fields) -> Any` | Positions | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `PositionSplit` | `(self, tickets, adjustments, new_shares, old_shares, round_rule_price, round_rule_volume, flags) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionSubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `PositionUnsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `PositionUpdate` | `(self, position) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionUpdateBatch` | `(self, positions_list) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RequestGet` | `(self, id) -> Any` | Trade Requests | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `RequestGetAll` | `(self) -> Any` | Trade Requests | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `RequestNext` | `(self, pos) -> Any` | Trade Requests | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `RequestSubscribe` | `(self, sink) -> Any` | Events/Dealer | Subscribe (Read stream) | PUMP_MODE_REQUESTS | V2.0 future | Dealer request queue monitoring; deferred to V2.0 |
| `RequestTotal` | `(self) -> Any` | Trade Requests | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `RequestUnsubscribe` | `(self, sink) -> Any` | Events/Dealer | Subscribe (Read stream) | PUMP_MODE_REQUESTS | V2.0 future | Dealer request queue monitoring; deferred to V2.0 |
| `SelectedAdd` | `(self, symbol) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedAddAll` | `(self) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedAddBatch` | `(self, symbols) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedDelete` | `(self, pos: int) -> Any` `\|` `(self, symbol: str) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedDeleteAll` | `(self) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedDeleteBatch` | `(self, symbols) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedGet` | `(self) -> Any` | MarketData/Selected | Read (Local cache) | PUMP_MODE_SYMBOLS | V1.0 approved | Reads local Market Watch selection |
| `SelectedNext` | `(self, pos) -> Any` | MarketData/Selected | Read (Local cache) | PUMP_MODE_SYMBOLS | V1.0 approved | Reads local Market Watch selection |
| `SelectedSet` | `(self, symbols) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedShift` | `(self, pos, shift) -> Any` | MarketData/Selected | Session State Control | PUMP_MODE_SYMBOLS | V1.0 approved (Internal only) | Controls local Market Watch for TickSubscribe; not a trading write |
| `SelectedTotal` | `(self) -> Any` | MarketData/Selected | Read (Local cache) | PUMP_MODE_SYMBOLS | V1.0 approved | Reads local Market Watch selection |
| `SettingDelete` | `(self, section, key) -> Any` | Manager Settings | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SettingGet` | `(self, section, key) -> Any` | Manager Settings | Read | Pump mode 0 / Admin | SDK verification required | Auxiliary read operation |
| `SettingSet` | `(self, section, key, indata) -> Any` | Manager Settings | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadGetArray` | `(self) -> list[MTConSpread]` | Spreads | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `SpreadNext` | `(self, pos) -> Any` | Spreads | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `SpreadSubscribe` | `(self, spread_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `SpreadTotal` | `(self) -> Any` | Spreads | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | SDK verification required | Verified in _core.pyi; live server test required |
| `SpreadUnsubscribe` | `(self, spread_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `Subscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `SummaryCurrency` | `(self) -> str` `\|` `(self, currency: str) -> Any` | Risk/Summary | Read (0-arg) / Session Config (1-arg) | PUMP_MODE_POSITIONS | V1.0 approved (0-arg Read only) | 0-arg getter is read-only; 1-arg setter is internal config only |
| `SummaryGet` | `(self, symbol: str) -> MTSummary` | Risk/Summary | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SummaryGetAll` | `(self) -> list[MTSummary]` | Risk/Summary | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SummaryNext` | `(self, pos: int) -> MTSummary` | Risk/Summary | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SummarySubscribe` | `(self, callback) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `SummaryTotal` | `(self) -> int` | Risk/Summary | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SummaryUnsubscribe` | `(self, callback) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `SymbolExist` | `(self, symbol, group) -> bool` | Symbols | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolGet` | `(self, name: str) -> MTConSymbol` `\|` `(self, name: str, group: str) -> MTConSymbol` | Symbols | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolGetArray` | `(self) -> list[MTConSymbol]` | Symbols | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolNext` | `(self, pos: int) -> MTConSymbol` | Symbols | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolRequest` | `(self, name) -> MTConSymbol` `\|` `(self, name, group) -> MTConSymbol` | Symbols | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolRequestArray` | `(self, mask, group) -> list[MTConSymbol]` | Symbols | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolSubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `SymbolTotal` | `(self) -> int` | Symbols | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `SymbolUnsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `SymbolUpdate` | `(self, symbol) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolUpdateBatch` | `(self, symbol) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickAdd` | `(self, tick) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickAddBatch` | `(self, tick_list) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickAddStat` | `(self, tick, tick_stat) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickHistoryAdd` | `(self, symbol, tick_list) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickHistoryReplace` | `(self, symbol, from_date, to_date, tick_list) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickHistoryRequest` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Ticks | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `TickHistoryRequestRaw` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Ticks | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `TickLast` | `(self, symbol) -> Any` `\|` `(self, symbol, group) -> Any` | Market Data/Ticks | Read | PUMP_MODE_SYMBOLS + SelectedAdd | V1.0 approved | Verified in _core.pyi; live server test required |
| `TickLastRaw` | `(self, symbol: str) -> Any` | Market Data/Ticks | Read | PUMP_MODE_SYMBOLS + SelectedAdd | V1.0 approved | Verified in _core.pyi; live server test required |
| `TickStat` | `(self, symbol) -> Any` | Market Data/Ticks | Read | PUMP_MODE_SYMBOLS + SelectedAdd | V1.0 approved | Verified in _core.pyi; live server test required |
| `TickSubscribe` | `(self, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `TickUnsubscribe` | `(self, tick_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `TimeGet` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `TimeServer` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `TimeServerRequest` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | V1.0 approved | Read-only session/network/time status |
| `TimeSubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `TimeUnsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `TradeAccountSet` | `(self, request_id, user, account, orders, positions) -> Any` | Trading/Dealer | Write (Trading/Financial) | Active session | V2.0 future (STRICTLY EXCLUDED V1.0) | Trading/balance/dealer execution strictly excluded in V1.0 |
| `TradeMarginCheck` | `(self, login, symbol, type, volume, price) -> Any` `\|` `(self, order) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `TradeMarginCheckExt` | `(self, login, symbol, type, volume, price) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `TradeProfit` | `(self, group, symbol, type, volume, price_open, price_close) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `TradeProfitExt` | `(self, group, symbol, type, volume, price_open, price_close) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `TradeRateBuy` | `(self, base, currency, group, symbol, price) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `TradeRateSell` | `(self, base, currency, group, symbol, price) -> Any` | Trading/Calculations | Read (Calculation) | PUMP_MODE_SYMBOLS/GROUPS | V1.0 approved (SDK verification required) | Server/local margin and profit calculation helper; read-only |
| `Unsubscribe` | `(self, sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `UserAccountGet` | `(self, login) -> Any` | Accounts | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountGetByGroup` | `(self, group) -> Any` | Accounts | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountGetByLogins` | `(self, logins_list) -> Any` | Accounts | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountRequest` | `(self, login) -> Any` | Accounts | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountRequestArray` | `(self, group) -> Any` | Accounts | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountRequestByLogins` | `(self, logins_list) -> Any` | Accounts | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserAccountSubscribe` | `(self, user_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `UserAccountUnsubscribe` | `(self, user_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `UserAdd` | `(self, user, master, investor) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserBalanceCheck` | `(self, login, fix_flag) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserBalanceCheckBatch` | `(self, logins_list, fix_flag) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertConfirm` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertDelete` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertGet` | `(self, login) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserCertUpdate` | `(self, login, certificate) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserDelete` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserDeleteBatch` | `(self, login_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserExternalGet` | `(self, gateway_id, account) -> MTUser` `\|` `(self, account) -> MTUser` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserExternalRequest` | `(self, gateway_id, account) -> Any` `\|` `(self, account) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserExternalSync` | `(self, login, gateway_id, account, sync_mode) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserGet` | `(self, login: int) -> MTUser` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByGroup` | `(self) -> list[MTUser]` `\|` `(self, group: str) -> list[MTUser]` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByGroupCSV` | `(self, group, fields) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByGroupNumPy` | `(self, group, fields) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByLogins` | `(self, login_list) -> list[MTUser]` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByLoginsCSV` | `(self, login_list, fields) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGetByLoginsNumPy` | `(self, login_list, fields) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserGroup` | `(self, login) -> Any` | Users | Read | PUMP_MODE_USERS or Request | V1.0 approved | Returns user group name for login |
| `UserLogins` | `(self, group) -> Any` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserPasswordChange` | `(self, type, login, password) -> Any` | Users | Write (Credential) | Active session | V2.0 future / Excluded in V1.0 | Password mutation strictly excluded from V1.0 |
| `UserPasswordCheck` | `(self, type, login, password) -> Any` | Users | Verify (Sensitive) | Active session | V2.0 future (Excluded V1.0) | Password verification not exposed in V1.0 |
| `UserRequest` | `(self, login) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByGroup` | `(self, group) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByGroupCSV` | `(self, group, fields) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByGroupNumPy` | `(self, group, fields) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByLogins` | `(self, login_list) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByLoginsCSV` | `(self, login_list, fields) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserRequestByLoginsNumPy` | `(self, login_list, fields) -> Any` | Users | Read | Pump mode 0 or any active session (direct server query) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserSubscribe` | `(self, user_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `UserTotal` | `(self) -> int` | Users | Read | Requires matching EnPumpModes cache (or pump_mode != 0) | V1.0 approved | Verified in _core.pyi; live server test required |
| `UserUnsubscribe` | `(self, user_sink) -> Any` | Events/Sink | Subscribe (Read stream) | Requires matching EnPumpModes flag | V1.0 approved (SDK verification required for live payload) | Network-thread callback; queue-only inside sink |
| `UserUpdate` | `(self, user) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserUpdateBatch` | `(self, user_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `__init__` | `(cls, *args, **kwargs) -> None` | Session | Lifecycle | None (pre-connect) | V1.0 approved | Constructor accepts optional data_path: str |

---

## 8. `AdminAPI` Complete Method Inventory (410 Methods)

`AdminAPI` exposes server-wide administration and backup/configuration methods. V1.0 primarily uses `ManagerAPI`; `AdminAPI` methods are classified below for completeness and future/optional diagnostic evaluation.

| Method | Signature(s) (`_core.pyi`) | Domain | Read/Write | Pump / Precondition | V1.0 Status | Notes |
|---|---|---|---|---|---|---|
| `AutomationDelete` | `(self, pos) -> Any` `\|` `(self, name) -> Any` | Automation | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `AutomationDeleteBatch` | `(self, configs) -> Any` | Automation | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `AutomationGet` | `(self, name) -> Any` | Automation | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `AutomationNext` | `(self, pos) -> Any` | Automation | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `AutomationShift` | `(self, pos, shift) -> Any` | Automation | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `AutomationSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `AutomationTotal` | `(self) -> Any` | Automation | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `AutomationUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `AutomationUpdate` | `(self, report) -> Any` | Automation | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `AutomationUpdateBatch` | `(self, configs) -> Any` | Automation | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartDelete` | `(self, symbol, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartReplace` | `(self, symbol, from_date, to_date, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartRequest` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Charts | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ChartSplit` | `(self, symbol, new_shares, old_shares, rounding_rule, from_date, to_date) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ChartUpdate` | `(self, symbol, bar_list) -> Any` | Market Data/Charts | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientAdd` | `(self, client: MTClient) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientAddBatch` | `(self, clients: list[MTClient]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientDelete` | `(self, client_id: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientDeleteBatch` | `(self, clients: list[int]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientRequest` | `(self, client_d: int) -> Any` | CRM Clients | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ClientRequestByGroup` | `(self, group: str) -> Any` | CRM Clients | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ClientRequestHistory` | `(self, client_id: int, author: int, from_date, to_date) -> Any` | CRM Clients | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ClientUpdate` | `(self, client: MTClient) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUpdateBatch` | `(self, clients: list[MTClient]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserAdd` | `(self, client_id: int, login: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserAddBatch` | `(self, client_id: int, logins: list[int]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserDelete` | `(self, client_id: int, login: int) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserDeleteBatch` | `(self, client_id: int, logins: list[int]) -> Any` | CRM Clients | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ClientUserRequest` | `(self, client_id: int) -> Any` | CRM Clients | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `CommonGet` | `(self) -> Any` | Server Common | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `CommonSet` | `(self, common) -> Any` | Server Common | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `CommonSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `CommonUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `Connect` | `(self, server: str, login: int, password: str, pump_mode, timeout: int) -> Any` | Session | Lifecycle | Configures pump_mode | V1.0 approved | Core connection lifecycle; returns bool |
| `DealAdd` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealAddBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealBackupList` | `(self, from_date, to_date) -> Any` `\|` `(self, server, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealBackupRequest` | `(self, backup, ticket) -> Any` `\|` `(self, server, backup, ticket) -> Any` `\|` `(self, backup, login, from_date, to_date) -> Any` `\|` `(self, server, backup, login, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealBackupRestore` | `(self, deal: MTDeal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealDelete` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealDeleteBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealPerform` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealPerformBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealRequest` | `(self, ticket) -> Any` `\|` `(self, login, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroup` | `(self, group, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroupCSV` | `(self, group, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroupNumPy` | `(self, group, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroupSymbol` | `(self, group, symbol, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroupSymbolCSV` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByGroupSymbolNumPy` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLogins` | `(self, login_list, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLoginsCSV` | `(self, login_list, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLoginsNumPy` | `(self, login_list, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLoginsSymbol` | `(self, login_list, group, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLoginsSymbolCSV` | `(self, login_list, group, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByLoginsSymbolNumPy` | `(self, login_list, group, from_date, to_date, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByTickets` | `(self, ticket_list) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestCSV` | `(self, login, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestNumPy` | `(self, login, from_date, to_date) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestPage` | `(self, login, from_date, to_date, offset, total) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestPageCSV` | `(self, login, from_date, to_date, offset, total) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealRequestPageNumPy` | `(self, login, from_date, to_date, offset, total) -> Any` | Deals | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `DealUpdate` | `(self, deal) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `DealUpdateBatch` | `(self, deals_list) -> Any` | Deals | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `Disconnect` | `(self) -> Any` | Session | Lifecycle | Configures pump_mode | V1.0 approved | Core connection lifecycle; returns bool |
| `EmailDelete` | `(self, pos) -> Any` `\|` `(self, name) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `EmailDeleteBatch` | `(self, configs) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `EmailGet` | `(self, name) -> Any` | Email | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `EmailNext` | `(self, pos) -> Any` | Email | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `EmailSend` | `(self, account, to, to_name, subject, body) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `EmailShift` | `(self, pos, shift) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `EmailSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `EmailTotal` | `(self) -> Any` | Email | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `EmailUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `EmailUpdate` | `(self, report) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `EmailUpdateBatch` | `(self, configs) -> Any` | Email | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederDelete` | `(self, pos: int) -> Any` `\|` `(self, name: str) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederDeleteBatch` | `(self, feeders) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederGet` | `(self, name) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederModuleGet` | `(self, name) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederModuleNext` | `(self, pos) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederModuleTotal` | `(self) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederNext` | `(self, pos) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederRestart` | `(self) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederShift` | `(self, pos, shift) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `FeederTotal` | `(self) -> Any` | Feeders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FeederUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `FeederUpdate` | `(self, feeder) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FeederUpdateBatch` | `(self, feeders) -> Any` | Feeders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FirewallDelete` | `(self, pos) -> Any` | Firewall | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FirewallDeleteBatch` | `(self, firewalls) -> Any` | Firewall | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FirewallNext` | `(self, pos) -> Any` | Firewall | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FirewallShift` | `(self, pos, shift) -> Any` | Firewall | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FirewallSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `FirewallTotal` | `(self) -> Any` | Firewall | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `FirewallUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `FirewallUpdate` | `(self, firewall) -> Any` | Firewall | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `FirewallUpdateBatch` | `(self, firewalls) -> Any` | Firewall | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewayDelete` | `(self, pos) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewayDeleteBatch` | `(self, gateways) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewayGet` | `(self, name) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayModuleGet` | `(self, name) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayModuleNext` | `(self, pos) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayModuleTotal` | `(self) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayNext` | `(self, pos) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayPositionRequest` | `(self, id) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayRestart` | `(self) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewayShift` | `(self, pos, shift) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewaySubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `GatewayTotal` | `(self) -> Any` | Gateways | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GatewayUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `GatewayUpdate` | `(self, gateway) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GatewayUpdateBatch` | `(self, gateways) -> Any` | Gateways | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GeoResolve` | `(self, address: str, flags: int) -> MTGeo` | GeoIP | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GeoResolveBatch` | `(self, addresses: list[str], flags: int) -> tuple[list[MTGeo], list[int]]` | GeoIP | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GroupDelete` | `(self, pos) -> Any` `\|` `(self, name) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GroupDeleteBatch` | `(self, groups) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GroupGet` | `(self, name) -> Any` | Groups | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GroupNext` | `(self, pos) -> Any` | Groups | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GroupShift` | `(self, pos, shift) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GroupSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `GroupTotal` | `(self) -> Any` | Groups | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `GroupUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `GroupUpdate` | `(self, group) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `GroupUpdateBatch` | `(self, groups) -> Any` | Groups | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistoryRequest` | `(self, login, from_date, to_date) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroup` | `(self, group, from_date, to_date) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroupCSV` | `(self, group, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroupNumPy` | `(self, group, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroupSymbol` | `(self, group, symbol, from_date, to_date) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroupSymbolCSV` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByGroupSymbolNumPy` | `(self, group, symbol, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLogins` | `(self, login_list, from_date, to_date) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLoginsCSV` | `(self, login_list, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLoginsNumPy` | `(self, login_list, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLoginsSymbol` | `(self, login_list, symbol, from_date, to_date) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLoginsSymbolCSV` | `(self, login_list, symbol, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByTickets` | `(self, ticket_list) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestCSV` | `(self, login, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestNumPy` | `(self, login, from_date, to_date, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestPage` | `(self, login, from_date, to_date, offset, total) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestPageCSV` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistoryRequestPageNumPy` | `(self, login, from_date, to_date, offset, total, fields) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistorySyncDelete` | `(self, pos) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistorySyncDeleteBatch` | `(self, configs) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistorySyncNext` | `(self, pos) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistorySyncShift` | `(self, pos, shift) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistorySyncStart` | `(self) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistorySyncSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `HistorySyncTotal` | `(self) -> Any` | Orders History | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HistorySyncUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `HistorySyncUpdate` | `(self, report) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HistorySyncUpdateBatch` | `(self, configs) -> Any` | Orders History | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HolidayDelete` | `(self, pos) -> Any` | Holidays | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HolidayDeleteBatch` | `(self, holidays) -> Any` | Holidays | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HolidayGetArray` | `(self) -> Any` | Holidays | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HolidayNext` | `(self, pos) -> Any` | Holidays | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HolidayShift` | `(self, pos, shift) -> Any` | Holidays | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HolidaySubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `HolidayTotal` | `(self) -> Any` | Holidays | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `HolidayUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `HolidayUpdate` | `(self, holiday) -> Any` | Holidays | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `HolidayUpdateBatch` | `(self, holidays) -> Any` | Holidays | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LeverageDelete` | `(self, pos: int) -> Any` `\|` `(self, name: str) -> Any` | Leverage | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LeverageDeleteBatch` | `(self, configs: list[MTConLeverage]) -> Any` | Leverage | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LeverageGet` | `(self, name: str) -> MTConLeverage` | Leverage | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `LeverageNext` | `(self, pos: int) -> MTConLeverage` | Leverage | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `LeverageShift` | `(self, pos: int, shift: int) -> Any` | Leverage | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LeverageSubscribe` | `(self, callback) -> bool` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `LeverageTotal` | `(self) -> int` | Leverage | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `LeverageUnsubscribe` | `(self, callback) -> bool` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `LeverageUpdate` | `(self, leverage: MTConLeverage) -> Any` | Leverage | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LeverageUpdateBatch` | `(self, configs: list[MTConLeverage]) -> Any` | Leverage | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LicenseCheck` | `(self, check: MTLicenseCheck) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `LoggerFeederRequest` | `(self, feeder_pos, from_date, to_date, filter) -> Any` | Server Logs | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `LoggerFlush` | `(self) -> Any` | Server Logs | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LoggerGatewayRequest` | `(self, gateway_pos, from_date, to_date, filter) -> Any` | Server Logs | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `LoggerOut` | `(self, code, msg) -> Any` | Server Logs | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `LoggerServerRequest` | `(self, server_id, mode, type, from_date, to_date, filter) -> Any` | Server Logs | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `MailSend` | `(self, mail: MTMail) -> bool` | Mail | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerCurrent` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `ManagerDelete` | `(self, pos) -> Any` | Managers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerDeleteBatch` | `(self, managers) -> Any` | Managers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerGet` | `(self, login) -> Any` | Managers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ManagerNext` | `(self, pos) -> Any` | Managers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ManagerShift` | `(self, pos, shift) -> Any` | Managers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `ManagerTotal` | `(self) -> Any` | Managers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ManagerUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `ManagerUpdate` | `(self, manager) -> Any` | Managers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ManagerUpdateBatch` | `(self, managers) -> Any` | Managers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerDelete` | `(self, pos) -> Any` `\|` `(self, name) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerDeleteBatch` | `(self, configs) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerGet` | `(self, name) -> Any` | Messenger | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `MessengerNext` | `(self, pos) -> Any` | Messenger | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `MessengerSend` | `(self, destination, group, sender, text) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerShift` | `(self, pos, shift) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `MessengerTotal` | `(self) -> Any` | Messenger | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `MessengerUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `MessengerUpdate` | `(self, report) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerUpdateBatch` | `(self, configs) -> Any` | Messenger | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `MessengerVerifyPhone` | `(self, phone_number) -> Any` | Messenger | Control / External Action | Active session | V2.0 future / Excluded in V1.0 | External messenger verification not in V1.0 scope |
| `NetServerDelete` | `(self, pos) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetServerDeleteBatch` | `(self, configs: list[MTConServer]) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetServerGet` | `(self, id) -> Any` | Servers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `NetServerNext` | `(self, pos) -> Any` | Servers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `NetServerRestart` | `(self, id) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetServerShift` | `(self, pos, shift) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetServerSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NetServerTotal` | `(self) -> Any` | Servers | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `NetServerUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NetServerUpdate` | `(self, server) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetServerUpdateBatch` | `(self, configs: list[MTConServer]) -> Any` | Servers | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NetworkAddress` | `(self) -> str` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `NetworkBytesRead` | `(self) -> int` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `NetworkBytesSent` | `(self) -> int` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `NetworkRescan` | `(self, flags: int, timeout: int) -> bool` | Session/Diagnostics | Control (Non-trading) | Active session | SDK verification required | Rescans access points; internal connection manager only |
| `NetworkServer` | `(self) -> str` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `NewsSend` | `(self, news) -> Any` | News | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `NewsSubscribe` | `(self, news_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NewsUnsubscribe` | `(self, news_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `NotificationsSend` | `(self, metaquotes_id, message) -> Any` `\|` `(self, login_list, message) -> Any` | Notifications | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderAdd` | `(self, order) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderAddBatch` | `(self, orders_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderBackupList` | `(self, from_date, to_date) -> Any` `\|` `(self, server, from_date, to_date) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderBackupRequest` | `(self, backup, ticket) -> Any` `\|` `(self, server, backup, ticket) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderBackupRequestHistory` | `(self, backup, login, from_date, to_date) -> Any` `\|` `(self, server, backup, login, from_date, to_date) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderBackupRequestOpen` | `(self, backup, login) -> Any` `\|` `(self, server, backup, login) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderBackupRestore` | `(self, order: MTOrder) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderCancel` | `(self, ticket) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderCancelBatch` | `(self, ticket_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderDelete` | `(self, ticket) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderDeleteBatch` | `(self, ticket_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderReopen` | `(self, ticket: int) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderRequest` | `(self, ticket: int) -> MTOrder` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroup` | `(self, group) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroupCSV` | `(self, group, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroupNumPy` | `(self, group, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroupSymbol` | `(self, group, symbol) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroupSymbolCSV` | `(self, group, symbol, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByGroupSymbolNumPy` | `(self, group, symbol, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLogins` | `(self, login_list) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLoginsCSV` | `(self, login_list, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLoginsNumPy` | `(self, login_list, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLoginsSymbol` | `(self, login_list, symbol) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLoginsSymbolCSV` | `(self, login_list, symbol, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByTickets` | `(self, ticket_list) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestOpen` | `(self, login) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestOpenCSV` | `(self, login, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderRequestOpenNumPy` | `(self, login, fields) -> Any` | Orders | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `OrderUpdate` | `(self, order) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `OrderUpdateBatch` | `(self, orders_list) -> Any` | Orders | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PasswordChange` | `(self, type: int, password: str) -> Any` | Session/Admin | Write (Admin) | Active session | V2.0 future / Excluded in V1.0 | Admin/credential mutation excluded from V1.0 |
| `PluginDelete` | `(self, pos) -> Any` `\|` `(self, server_id, name) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PluginDeleteBatch` | `(self, plugins) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PluginGet` | `(self, server_id, name) -> Any` `\|` `(self) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginModuleGet` | `(self, server_id, name) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginModuleNext` | `(self, pos) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginModuleTotal` | `(self) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginNext` | `(self, pos) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginShift` | `(self, pos, shift) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PluginSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `PluginTotal` | `(self) -> Any` | Server Plugins | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PluginUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `PluginUpdate` | `(self, plugin) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PluginUpdateBatch` | `(self, plugins) -> Any` | Server Plugins | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionBackupList` | `(self, from_date, to_date) -> Any` `\|` `(self, server, from_date, to_date) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionBackupRequest` | `(self, backup, login) -> Any` `\|` `(self, server, backup, login) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionBackupRestore` | `(self, position: MTPosition) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionCheck` | `(self, login: int) -> tuple[list[MTPosition], list[MTPosition], list[MTPosition], list[MTPosition]]` | Positions | Read/Diagnostic | PUMP_MODE_POSITIONS | SDK verification required (V2.0 if mutating) | Checks user positions consistency; verify read-only behavior |
| `PositionDelete` | `(self, position) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionDeleteBatch` | `(self, positions_list) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionDeleteByTicket` | `(self, ticket) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionFix` | `(self, login: int) -> list[MTPosition]` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionRequest` | `(self, login: int) -> list[MTPosition]` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroup` | `(self, group) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroupCSV` | `(self, group, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroupNumPy` | `(self, group, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroupSymbol` | `(self, group, symbol) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroupSymbolCSV` | `(self, group, symbol, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByGroupSymbolNumPy` | `(self, group, symbol, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLogins` | `(self, login_list) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLoginsCSV` | `(self, login_list, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLoginsNumPy` | `(self, login_list, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLoginsSymbol` | `(self, login_list, symbol) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLoginsSymbolCSV` | `(self, login_list, symbol, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByLoginsSymbolNumPy` | `(self, login_list, symbol, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByTickets` | `(self, ticket_list) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByTicketsCSV` | `(self, ticket_list, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestByTicketsNumPy` | `(self, ticket_list, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestCSV` | `(self, login, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionRequestNumPy` | `(self, login, fields) -> Any` | Positions | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `PositionSplit` | `(self, tickets, adjustments, new_shares, old_shares, round_rule_price, round_rule_volume, flags) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionUpdate` | `(self, position) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `PositionUpdateBatch` | `(self, positions_list) -> Any` | Positions | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ReportDelete` | `(self, pos) -> Any` `\|` `(self, server_id: int, name: str) -> Any` | Server Reports | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ReportDeleteBatch` | `(self, configs) -> Any` | Server Reports | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ReportGet` | `(self, server_id, name) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportModuleGet` | `(self, server_id, name) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportModuleNext` | `(self, pos) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportModuleTotal` | `(self) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportNext` | `(self, pos) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportShift` | `(self, pos, shift) -> Any` | Server Reports | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ReportSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `ReportTotal` | `(self) -> Any` | Server Reports | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `ReportUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `ReportUpdate` | `(self, report) -> Any` | Server Reports | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ReportUpdateBatch` | `(self, configs) -> Any` | Server Reports | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RouteDelete` | `(self, pos: int) -> Any` `\|` `(self, name: str) -> Any` | Routing | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RouteDeleteBatch` | `(self, managers) -> Any` | Routing | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RouteGet` | `(self, name) -> Any` | Routing | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `RouteNext` | `(self, pos) -> Any` | Routing | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `RouteShift` | `(self, pos, shift) -> Any` | Routing | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RouteSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `RouteTotal` | `(self) -> Any` | Routing | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `RouteUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `RouteUpdate` | `(self, route) -> Any` | Routing | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `RouteUpdateBatch` | `(self, managers) -> Any` | Routing | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `ServerActivate` | `(self) -> Any` | Session/Admin | Write (Admin) | Active session | V2.0 future / Excluded in V1.0 | Admin/credential mutation excluded from V1.0 |
| `ServerLiveUpdate` | `(self) -> Any` | Session/Admin | Write (Admin) | Active session | V2.0 future / Excluded in V1.0 | Admin/credential mutation excluded from V1.0 |
| `SettingDelete` | `(self, section, key) -> Any` | Manager Settings | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SettingGet` | `(self, section, key) -> Any` | Manager Settings | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SettingSet` | `(self, section, key, indata) -> Any` | Manager Settings | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadDelete` | `(self, pos) -> Any` | Spreads | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadDeleteBatch` | `(self, spreads) -> Any` | Spreads | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadGetArray` | `(self) -> list[MTConSpread]` | Spreads | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SpreadNext` | `(self, pos) -> Any` | Spreads | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SpreadShift` | `(self, pos, shift) -> Any` | Spreads | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadSubscribe` | `(self, spread_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `SpreadTotal` | `(self) -> Any` | Spreads | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SpreadUnsubscribe` | `(self, spread_sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `SpreadUpdate` | `(self, spread) -> Any` | Spreads | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SpreadUpdateBatch` | `(self, spreads) -> Any` | Spreads | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `Subscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `SymbolDelete` | `(self, pos: int) -> Any` `\|` `(self, name: str) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolDeleteBatch` | `(self, symbols) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolExist` | `(self, symbol, group) -> Any` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolGet` | `(self, name: str) -> MTConSymbol` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolGetArray` | `(self) -> Any` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolGroupAdd` | `(self, name: str) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolGroupDelete` | `(self, name: str) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolGroupExist` | `(self, name: str) -> Any` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolGroupNext` | `(self, pos: int) -> str` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolGroupShift` | `(self, pos: int, shift: int) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolGroupTotal` | `(self) -> Any` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolNext` | `(self, pos: int) -> MTConSymbol` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolShift` | `(self, pos, shift) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolTotal` | `(self) -> Any` | Symbols | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `SymbolUpdate` | `(self, symbol) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `SymbolUpdateBatch` | `(self, symbol) -> Any` | Symbols | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickAdd` | `(self, symbol, tick_list) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickReplace` | `(self, symbol, from_date, to_date, tick_list) -> Any` | Market Data/Ticks | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TickRequest` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Ticks | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `TickRequestRaw` | `(self, symbol, from_date, to_date) -> Any` | Market Data/Ticks | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `TimeGet` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `TimeServer` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `TimeServerRequest` | `(self) -> Any` | Session/Diagnostics | Read | None / Pump mode 0+ | SDK verification required | Read-only session/network/time status |
| `TimeSet` | `(self, config) -> Any` | Server Time | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `TimeSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `TimeUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `Unsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `UserAdd` | `(self, user, master, investor) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserArchive` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserArchiveBatch` | `(self, login_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserArchiveRequest` | `(self, login) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserArchiveRequestArray` | `(self, groups) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserArchiveRequestByLogins` | `(self, login_list) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserBackupList` | `(self, from_date, to_date) -> Any` `\|` `(self, server, from_date, to_date) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserBackupRequest` | `(self, backup, login) -> Any` `\|` `(self, server, backup, login) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserBackupRequestArray` | `(self, server, backup, groups) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserBackupRequestByLogins` | `(self, server, backup, login_list) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserBalanceCheck` | `(self, login, fix_flag) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserBalanceCheckBatch` | `(self, logins_list, fix_flag) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertConfirm` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertDelete` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserCertGet` | `(self, login) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserCertUpdate` | `(self, login, certificate) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserDelete` | `(self, login) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserDeleteBatch` | `(self, login_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserExternalRequest` | `(self, gateway_id, account) -> Any` `\|` `(self, account) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserExternalSync` | `(self, login, gateway_id, account, sync_mode) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserLogins` | `(self, group) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserPasswordChange` | `(self, type, login, password) -> Any` | Users | Write (Credential) | Active session | V2.0 future / Excluded in V1.0 | Password mutation strictly excluded from V1.0 |
| `UserPasswordCheck` | `(self, type, login, password) -> Any` | Users | Verify (Sensitive) | Active session | V2.0 future (Excluded V1.0) | Password verification not exposed in V1.0 |
| `UserRequest` | `(self, login) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByGroup` | `(self, group: str) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByGroupCSV` | `(self, group: str, fields: str) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByGroupNumPy` | `(self, group: str, fields: str) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByLogins` | `(self, login_list) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByLoginsCSV` | `(self, login_list, fields: str) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRequestByLoginsNumPy` | `(self, login_list, fields: str) -> Any` | Users | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `UserRestore` | `(self, user) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserRestoreBatch` | `(self, user_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserUpdate` | `(self, user) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `UserUpdateBatch` | `(self, user_list) -> Any` | Users | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `VPSGet` | `(self) -> Any` | VPS | Read (AdminAPI) | Pump mode 0 / Admin | SDK verification required (AdminAPI optional/deferred in V1.0) | Available on AdminAPI; V1.0 focuses on ManagerAPI |
| `VPSSet` | `(self, vps) -> Any` | VPS | Write | Active session | V2.0 future / Excluded in V1.0 | Write/mutation operation excluded from V1.0 |
| `VPSSubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `VPSUnsubscribe` | `(self, sink) -> Any` | Events/Config | Subscribe | Matching pump mode | SDK verification required / V2.0 future | Config/auxiliary sink subscription |
| `__init__` | `(cls, *args, **kwargs) -> None` | Session | Lifecycle | None (pre-connect) | V1.0 approved | Constructor accepts optional data_path: str |

---

## 9. Items Requiring Live MT5 Server Verification Before Implementation Sign-Off

1. **Exact callback parameter counts/types** for `OrderSubscribe`, `DealSubscribe`, `UserAccountSubscribe`, `GroupSubscribe`, `SymbolSubscribe`, `SummarySubscribe`, `ExposureSubscribe`, `BookSubscribe`, `TimeSubscribe`, and `Subscribe` (`OnConnect`/`OnDisconnect`).
2. **Exact pump flags required for `DealSubscribe`** (`PUMP_MODE_ORDERS` vs `PUMP_MODE_POSITIONS` vs `PUMP_MODE_FULL`) and whether `DealRequest*` works reliably under `pump_mode = 0` for all groups.
3. **Concurrent multi-instance stability** of multiple `ManagerAPI(unique_data_path)` objects inside one Python process vs. isolated worker subprocesses (native C++ DLL thread/global-state behavior under reconnects and heavy tick load).
4. **Pagination and large-dataset behavior** of `DealRequestPage*`, `HistoryRequestPage*`, `UserRequestByGroupNumPy`, and `PositionRequestByGroupNumPy` on servers with 100k+ accounts/deals.
5. **Manager role permissions (`MTConManager.EnManagerRights`)** required on the MT5 server for read-only gateway operation (confirming that an MT5 manager login without trade/balance rights can execute all V1.0 read queries and pump subscriptions).
6. **`UserAccountRequest*` vs `UserRequest*`** field differences (specifically `MTAccount` margin/floating P&L fields vs `MTUser` static/balance fields) under pump mode `0` vs `PUMP_MODE_USERS | PUMP_MODE_POSITIONS`.
7. **`TradeMarginCheck*` and `TradeProfit*`** behavior: verify zero side effects on server state.

