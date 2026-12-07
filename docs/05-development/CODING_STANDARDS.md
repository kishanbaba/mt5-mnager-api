# Coding Standards — MT5 Manager Gateway

**Status:** Specification (Planning Phase)

---

## 1. Python & Tooling Standards
- **Python Version:** 3.14 x64 (`win_amd64`), matching installed `mt5manager 5.0.5735` wheel.
- **Formatting & Linting:** `ruff format` and `ruff check` (zero lint errors allowed in CI).
- **Type Checking:** Full type annotations on all public modules, services, Pydantic models, and worker protocols; checked with `mypy` or `pyright`.
- **Validation:** Pydantic v2 (`pydantic>=2.13`) strict models at all external boundaries (REST, WebSocket, MCP, Config files).

## 2. Architectural & SDK Discipline
- **No Duplicate Business Logic:** External adapters (REST, WebSocket, MCP, Admin) must be thin wrappers delegating to `CentralServiceLayer`.
- **Explicit Error Handling for `MT5Manager`:**
  - Always check `result is False` (or `not result` only where `0`/`[]` is not a valid falsy empty response — prefer explicit `if result is False:`).
  - Always call `MT5Manager.LastError()` immediately on the same thread after failure and map to typed gateway exceptions (`MT5ServerError`, `MT5DisconnectedError`, `MT5NotFoundError`).
- **Sink Callback Purity:** Native sink callbacks may only extract primitive/dict fields and push to a thread-safe bounded queue; zero I/O, zero `*Request*` calls, zero blocking locks inside callbacks.
- **No Hardcoded Secrets or Paths:** Use relative portable root resolution (`GATEWAY_HOME` / executable base directory) and Windows DPAPI secret vault.

## 3. Documentation & Comments
- Maintain concise docstrings on modules, classes, and service methods.
- Comment non-obvious invariants (e.g., thread-safety constraints, DPAPI scope decisions, SDK quirks), not obvious line-by-line syntax.
- Update `docs/04-api/*` and OpenAPI schemas whenever endpoint or tool contracts change.

