# Final Test Report — MT5 Manager Gateway V1.0 RC1

**Environment:** Windows Server 2019 x64 (`Windows-2019Server-10.0.17763-SP0`, `64bit AMD64`), Python `3.14.4`, `mt5manager 5.0.5735`, `pytest 9.1.1`, `ruff 0.17.6`.

---

## 1. Automated Test Suite Summary (`29 Passed, 0 Failed`)

| Test Suite File | Test Cases | Coverage Scope | Outcome |
|---|---|---|---|
| `tests/test_storage.py` | 6 | Atomic JSON + `.bak1` recovery, DPAPI encrypt/decrypt, log secret scrubbing, WAL crash tail truncation, 24h TTL / event cap, AES-256-GCM backup/restore | **6/6 PASS** |
| `tests/test_security.py` | 5 | Trusted proxy IP spoof resistance, deny precedence + PII policy, event permission revalidation, admin TOTP/lockout/CSRF, Ed25519 perpetual `MachineGuid` + OD-06 degraded mode | **5/5 PASS** |
| `tests/test_api_and_isolation.py` | 6 | V1.0 `GET`-only audit, REST isolation & P&L separation, WS gate & replay, MCP 21 read-only tools, Admin loopback TLS/CSRF/masking, tick throttling & self-signed cert | **6/6 PASS** |
| `tests/test_live_worker_smoke.py` | 1 | Live subprocess worker IPC + DPAPI secret + `ManagerAPI.Connect` + `list_groups` + `list_symbols` against owner test MT5 server | **1/1 PASS** |
| `tests/test_rest_comprehensive.py` | 2 | All 39 REST `GET` endpoints verified, OD-11 unmasked default PII, invalid parameters (`400`/`422`), empty results, pagination limits (`1..1000`), parameter tampering (`403`), rate limit (`429`) | **2/2 PASS** |
| `tests/test_security_and_readonly_audit.py` | 6 | Strict read-only boundary across REST/Service/Adapter/Worker, MCP zero write tools, OD-06 zero-connection degraded mode & revocation, right-to-left XFF spoof, WS `4429` connection cap + replay scope filter, Zip Slip traversal block + admin security headers | **6/6 PASS** |
| `tests/test_worker_and_storage_resilience.py` | 2 | 2 concurrent isolated worker subprocesses + unique `data_path`, IPC token replay rejection, timeout handling, worker crash & automatic restart without disrupting sibling worker, `.bak2` recovery & WAL segment eviction count accuracy | **2/2 PASS** |
| `tests/test_performance_benchmarks.py` | 1 | Reproducible latency, throughput, 5k historical P&L rollup, WAL/WS replay speed, backpressure eviction, Win32 RSS memory | **1/1 PASS** |

---

## 2. Static Analysis, Compilation & Dependency Checks

| Check Command | Result | Details |
|---|---|---|
| `ruff check application tests scripts` | **PASS** | `All checks passed!` (0 errors, 0 suppressed regressions) |
| `pip check` | **PASS** | `No broken requirements found.` |
| `python -m compileall -q application tests scripts` | **PASS** | Exit code `0` across all modules and scripts |
| AST Banned Symbol Audit (`application/`) | **PASS** | `AST_BANNED_HITS = []` (zero write SDK methods, `eval`, `exec`, or `pickle`) |

---

## 3. Actual Measured Performance Benchmarks (Not Targets)

Measured directly on `Windows Server 2019 x64` (`Python 3.14.4`) via `test_performance_benchmarks.py` & `test_worker_and_storage_resilience.py`:

| Metric | Actual Measured Value | Proposed Release Threshold (Reference Only) |
|---|---|---|
| Cold REST auth latency (first Argon2id verify) | `309.22 ms` | `< 500 ms` |
| Warm REST GET latency (`p50` / `p95`, 100 calls) | `8.54 ms` / `10.35 ms` | `p95 < 50 ms` |
| CPU time for 100 warm REST GET calls | `0.875 s` | `< 2.0 s` |
| Subprocess loopback IPC ping (`p50` / `p95`, 50 calls) | `0.308 ms` / `0.474 ms` | `p95 < 5 ms` |
| 5,000-deal historical P&L aggregation latency | `31.04 ms` | `< 250 ms` |
| Non-tick WAL append throughput (200 events) | `1,211.6 events/sec` | `> 500 events/sec` |
| WebSocket `after_seq` replay throughput (212 events) | `1,598.9 events/sec` | `> 500 events/sec` |
| Slow-consumer backpressure protection (`maxsize=5`) | Triggered cleanly (`closed_slow=True`) | Non-blocking eviction (`4429`) |
| Process Working Set Memory (RSS via Win32 `K32GetProcessMemoryInfo`) | `80.93 MB` | `< 512 MB` idle/burst baseline |

---

## 4. Clean Portable ZIP Verification (`MT5ManagerGateway_Portable_RC1.zip`)

- **Artifact:** `dist\MT5ManagerGateway_Portable_RC1.zip` (`40,956,232` bytes, `2,768` files)
- **SHA-256:** `5a0e915de831c918794e6939e303f768649fd63e7de8d3746c818dccee9de96e`
- **Bundling Checks:** `HAS_MT5_BINARY=False` (OD-09 compliant), `HAS_DEV_WHEEL_DISTINFO=False`, VC++ CRT DLLs (`vcruntime140.dll`, `vcruntime140_1.dll`) present in `application\python\`.
- **Clean Isolated Extraction Test (`PATH` stripped of system Python, `PYTHONNOUSERSITE=1`):**
  - `diagnose_gateway.bat` (pre-SDK): exit code `2`, `degraded_mode: true`, `max_mt5_servers: 0`, `allow_new_connections: false`.
  - `install_mt5_sdk.bat`: exit code `0`, installed customer-provided SDK from `vendor\mt5_sdk\MT5Manager`.
  - `diagnose_gateway.bat` (post-SDK): exit code `0`, `mt5manager_installed: true`, `mt5manager_loaded: true`.
  - Embedded `mcp_server`: returned `21` tools cleanly.
  - Persistent lifecycle test: degraded startup, offline license activation, DPAPI secret write, and fresh-runtime config/vault reload (`PORTABLE_LIFECYCLE_OK=True`).

---

## 5. Blocked / Not Tested Items (Explicitly Preserved)

1. **Windows 10 x64, Windows 11 x64, Server 2022, Server 2025:** **NOT TESTED** (physical/virtual VMs unavailable in current environment).
2. **Dual Distinct Physical/Virtual MT5 Hosts (`OD-14`):** **NOT TESTED** (`MT5_TEST_SERVER_2` not configured; single-host two-worker + mock dual-worker crash tests pass).
3. **`OD-15` Live Trade/Order/Deal/Margin Call Event Streams:** **BLOCKED** pending live trade/margin traffic; experimental sinks remain safely disabled (`enable_unverified_experimental_sinks=false`).

