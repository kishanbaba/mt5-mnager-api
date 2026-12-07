```markdown
---
name: mt5-manager-python-api
description: Official MetaTrader 5 Manager API Python package (MT5Manager) reference, architecture rules, data extraction patterns, event sinks, and complete implementation examples.
---

# MetaTrader 5 Manager API — Python Implementation (`MT5Manager`)

## Overview & Installation
The `MT5Manager` Python package wraps the native C++ MetaTrader 5 Manager API, enabling direct server administration, real-time event streaming, and NumPy/CSV data extraction for analytics and ML pipelines.

```bash
pip install MT5Manager

```

*Dependency:* Automatically installs `numpy>=1.7`.

---

## Core Architecture & Native API Differences

1. **Main Interfaces:**
* `MT5Manager.ManagerAPI` $\rightarrow$ maps to native `IMTManagerAPI`
* `MT5Manager.AdminAPI` $\rightarrow$ maps to native `IMTAdminAPI`
* Data/Config classes map directly without the `I` prefix: `MTUser`, `MTPosition`, `MTOrder`, `MTDeal`, `MTTickShort`, `MTTickStat`.


2. **Instance Isolation (Parallel Scripts):**
* By default, `ManagerAPI()` writes local cache/database files to the current working directory.
* When running multiple instances or workers in parallel, pass a dedicated directory path to avoid file lock conflicts:
```python
manager = MT5Manager.ManagerAPI("C:\\API\\DataFolder1")

```




3. **Object Instantiation:**
* Data objects **must** be initialized with an active `ManagerAPI` or `AdminAPI` instance. Instantiating without a parent interface will fail:
```python
user = MT5Manager.MTUser(manager)  # Valid
user = MT5Manager.MTUser()         # ERROR: Unusable object

```




4. **Return Values vs. Pointers:**
* Native pass-by-reference/pointer outputs are replaced by direct return values (or tuples for multiple outputs).
* Methods return the object/list on success, or `False` (or `None` when `False` is a valid return value) on failure.


5. **Properties & Enumerations:**
* Native Getter/Setter methods are exposed as standard Python properties (`user.Name = "Alisa"`).
* Enums inherit from `IntFlag`, supporting bitwise operations (`|`, `&`) and integer comparisons (e.g., `MT5Manager.ManagerAPI.EnPumpModes`).


6. **Error Handling (No Exceptions):**
* `MT5Manager` **never raises Python exceptions** for API errors. Always check return values (`is False` or `not result`) and inspect `MT5Manager.LastError()`.
* `LastError()` returns a 3-tuple: `(internal_code, EnMTAPIRetcode, description_str)`.
* Example: `(-1, <EnMTAPIRetcode.MT_RET_ERR_NETWORK: 7>, 'Network error')`



---

## Pumping Modes & Data Retrieval

### Connection & Pumping Modes

```python
connected = manager.Connect(
    "192.168.1.100:443",
    1001,
    "Password123!",
    MT5Manager.ManagerAPI.EnPumpModes.PUMP_MODE_USERS, # Use 0 for no sync
    120000 # Timeout in ms
)

```

* **Pumping Mode `0`:** Fast connection without local state synchronization. Use `*Request` methods (e.g., `UserRequest`, `DealRequest`) to query the server directly.
* **Specific Pumping Modes (`PUMP_MODE_USERS`, `PUMP_MODE_POSITIONS`, `PUMP_MODE_SYMBOLS`, etc.):** Required for local cache reads (`*Get`, `*Next`, `*Total`) and real-time event subscriptions.

### High-Speed Bulk Extraction (NumPy & CSV)

Most database query methods have `NumPy` and `CSV` postfixes for zero-overhead data extraction:

* **Object List:** `manager.UserGetByGroup("managers\\*")` $\rightarrow$ `list[MTUser]`
* **NumPy Array:** `manager.UserGetByGroupNumPy("managers\\*", "Login,Name,Group")` $\rightarrow$ `numpy.ndarray`
* **Tab-Separated CSV:** `manager.UserGetByGroupCSV("managers\\*", "Login,Name,Group")` $\rightarrow$ `str`

**Field Filtering Rules (`fields` parameter):**

* Comma-separated string of exact, case-sensitive property names (`"Login,Name,Group"`).
* **Strict formatting:** No spaces, no trailing commas, and no duplicate field names.

---

## Real-Time Event Subscriptions (Sinks)

Python duck typing eliminates the need to inherit from native C++ sink interfaces. Define a class matching the exact native callback method names and signatures, then register it via `*Subscribe()`.

### Critical Threading Constraint

> **WARNING:** All sink callbacks (`OnPositionAdd`, `OnTick`, `OnUserDelete`, etc.) execute on the **internal network thread**.
> * **PROHIBITED inside callbacks:** Any network/server-command methods (`*Request`, `*Update`, `*Delete`, `*Send`, `DealerBalance`, etc.). Calling them inside an event handler will deadlock or fail.
> * **ALLOWED inside callbacks:** Local cache read methods (`*Get`, `*Next`, `*Total`) and thread-safe queueing to worker threads.
> 
> 

### Subscription Rules

* A sink object must implement at least one valid callback method before calling `*Subscribe()`, otherwise subscription fails.
* Subscribing the same sink instance multiple times triggers duplicate callbacks per event.
* Always call `*Unsubscribe(sink)` before disconnecting/exiting.

---

## Complete Code Templates

### 1. User Creation, Balance Deposit & Rights Update (Pumping Mode = 0)

```python
import MT5Manager

manager = MT5Manager.ManagerAPI()

if manager.Connect("192.168.1.100:443", 1002, "1Ar#pqkj", 0):
    # 1. Initialize and create user
    user = MT5Manager.MTUser(manager)
    user.Group = "demo\\example"
    user.Leverage = 100
    user.FirstName = "John"
    user.LastName = "Smith"

    if not manager.UserAdd(user, "1Ar#pqkj", "1Ar#pqkj"):
        err = MT5Manager.LastError()
        if err[1] == MT5Manager.EnMTAPIRetcode.MT_RET_USR_LOGIN_EXHAUSTED:
            print("No free logins on server")
        elif err[1] == MT5Manager.EnMTAPIRetcode.MT_RET_USR_LOGIN_PROHIBITED:
            print("Can't add user for non-current server")
        elif err[1] == MT5Manager.EnMTAPIRetcode.MT_RET_USR_LOGIN_EXIST:
            print("User with same login already exists")
        else:
            print(f"UserAdd failed: {err}")
    else:
        print(f"Created user login: {user.Login}")

        # 2. Deposit balance
        deal_id = manager.DealerBalance(
            user.Login,
            100.0,
            MT5Manager.MTDeal.EnDealAction.DEAL_BALANCE,
            "Start deposit"
        )
        if deal_id is False:
            err = MT5Manager.LastError()
            if err[1] == MT5Manager.EnMTAPIRetcode.MT_RET_TRADE_MAX_MONEY:
                print("Exceeded max money limit")
            elif err[1] == MT5Manager.EnMTAPIRetcode.MT_RET_REQUEST_NO_MONEY:
                print("Insufficient funds")
            else:
                print(f"DealerBalance failed: {err}")
        else:
            # 3. Fetch updated user state (use UserRequest when pump mode is 0)
            user = manager.UserRequest(user.Login)
            if user is not False:
                print(f"Verified balance: {user.Balance}")

                # 4. Update user rights
                user.Rights = (
                    MT5Manager.MTUser.EnUsersRights.USER_RIGHT_ENABLED
                    | MT5Manager.MTUser.EnUsersRights.USER_RIGHT_PASSWORD
                    | MT5Manager.MTUser.EnUsersRights.USER_RIGHT_EXPERT
                )
                if not manager.UserUpdate(user):
                    print(f"UserUpdate failed: {MT5Manager.LastError()}")

                # 5. Change main password
                if not manager.UserPasswordChange(
                    MT5Manager.MTUser.EnUsersPasswords.USER_PASS_MAIN,
                    user.Login,
                    "2Ar#pqkj"
                ):
                    print(f"Password change failed: {MT5Manager.LastError()}")

    manager.Disconnect()
else:
    print(f"Connection failed: {MT5Manager.LastError()}")

```

### 2. Querying Historical Deals

```python
import datetime
import MT5Manager

manager = MT5Manager.ManagerAPI()

if manager.Connect("192.168.1.100:443", 1002, "1Ar#pqkj", 0):
    date_to = datetime.datetime.now()
    date_from = date_to - datetime.timedelta(days=100)

    deals = manager.DealRequest(1065, date_from, date_to)
    if deals is False:
        print(f"DealRequest failed: {MT5Manager.LastError()}")
    else:
        print(f"Total deals: {len(deals)}")
        for deal in deals:
            if deal.Action == MT5Manager.MTDeal.EnDealAction.DEAL_BALANCE:
                print(deal.Print())

    manager.Disconnect()
else:
    print(f"Connection failed: {MT5Manager.LastError()}")

```

### 3. Streaming Position Events (`PositionSink`)

```python
import time
import MT5Manager

class PositionSink:
    def OnPositionAdd(self, position):
        print(f"Position added: {position.Print()}")

    def OnPositionUpdate(self, position):
        print(f"Position updated: {position.Print()}")

manager = MT5Manager.ManagerAPI()
sink = PositionSink()

if not manager.PositionSubscribe(sink):
    print(f"Subscribe failed: {MT5Manager.LastError()}")
else:
    if manager.Connect(
        "192.168.1.100:443",
        1002,
        "1Ar#pqkj",
        MT5Manager.ManagerAPI.EnPumpModes.PUMP_MODE_POSITIONS,
        300000
    ):
        for _ in range(6):
            time.sleep(10)
        manager.Disconnect()
    else:
        print(f"Connection failed: {MT5Manager.LastError()}")

    if not manager.PositionUnsubscribe(sink):
        print(f"Unsubscribe failed: {MT5Manager.LastError()}")

```

### 4. Streaming Live Quotes (`TickSink`)

```python
import datetime
import time
import MT5Manager

class TickSink:
    def OnTick(self, symbol, tick: MT5Manager.MTTickShort):
        print(f"tick: {symbol} \t {tick.bid:.5f} \t {tick.ask:.5f}")

    def OnTickStat(self, stat: MT5Manager.MTTickStat):
        dt = datetime.datetime.fromtimestamp(stat.datetime)
        print(f"stat: {dt} \t {stat.bid_high} \t {stat.bid_low} \t {stat.ask_high} \t {stat.ask_low}")

manager = MT5Manager.ManagerAPI()
sink = TickSink()

if not manager.TickSubscribe(sink):
    print(f"Subscribe failed: {MT5Manager.LastError()}")
else:
    if manager.Connect(
        "192.168.1.100:443",
        1002,
        "1Ar#pqkj",
        MT5Manager.ManagerAPI.EnPumpModes.PUMP_MODE_SYMBOLS
    ):
        if not manager.SelectedAdd("EURUSD"):
            print(f"SelectedAdd failed: {MT5Manager.LastError()}")
        time.sleep(60)
        manager.Disconnect()
    else:
        print(f"Connection failed: {MT5Manager.LastError()}")

    if not manager.TickUnsubscribe(sink):
        print(f"Unsubscribe failed: {MT5Manager.LastError()}")

```

### 5. Monitoring User Deletions (`UserSink`)

```python
import MT5Manager

class UserSink:
    def OnUserDelete(self, user) -> None:
        print(f"User deleted: {user.Login}")

manager = MT5Manager.ManagerAPI()
user_sink = UserSink()

if not manager.UserSubscribe(user_sink):
    print(f"UserSubscribe failed: {MT5Manager.LastError()}")

```

```

<ElicitationsGroup message="To expand or integrate this MCP reference file:">
  <Elicitation label="Build an MCP server wrapper around MT5Manager" query="Create a Python MCP server implementation exposing MT5Manager tools for user lookup, position monitoring, and balance operations."/>
  <Elicitation label="Add MT5 position and equity risk formulas to this doc" query="Add Python code patterns using MT5Manager PositionGetByGroup and UserGetByGroupNumPy to calculate real-time group equity and net exposure."/>
  <Elicitation label="Export this markdown as a downloadable .md file" query="Generate a downloadable mt5-manager-python-api.md file from the markdown documentation above."/>
</ElicitationsGroup>

```