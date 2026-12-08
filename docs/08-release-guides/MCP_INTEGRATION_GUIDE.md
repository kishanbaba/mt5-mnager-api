# MCP Server Integration Guide (`stdio` Only) — MT5 Manager Gateway V1.0

## 1. Transport & Security Policy (`OD-12`)
- V1.0 supports **local `stdio` transport only**. No unauthenticated or network MCP HTTP listener is exposed.
- Every tool runs through the shared Central Service Layer (`AuthorizationService` + `Authenticator` + `OfflineLicenseVerifier`), enforcing exact server/group/login/symbol scopes for the configured client key.
- All `21` registered tools are annotated `readOnlyHint=True, destructiveHint=False, idempotentHint=True`.

---

## 2. Client Setup (Claude Desktop / Cursor / Antigravity)
1. Create a dedicated API client in the Admin Panel (`/admin`) or `setup_gateway.bat`, enable `"mcp": true` in its `interfaces` permissions, and grant required read capabilities.
2. Point your MCP host configuration to `mcp_stdio.bat` inside the extracted portable folder:
   ```json
   {
     "mcpServers": {
       "mt5-manager-gateway": {
         "command": "C:\\MT5ManagerGateway\\mcp_stdio.bat",
         "env": {
           "MT5_GATEWAY_MCP_API_KEY": "mt5gw_live_<id>_<secret>"
         }
       }
     }
   }
   ```

---

## 3. Available Read-Only Tools (`21`), Resources (`3`) & Prompts (`2`)
- **Tools:** `mt5_health_check`, `mt5_list_servers`, `mt5_get_server_status`, `mt5_get_user`, `mt5_list_users_by_group`, `mt5_get_account`, `mt5_list_groups`, `mt5_get_positions`, `mt5_get_orders`, `mt5_get_order_history`, `mt5_get_user_deals`, `mt5_get_deals_by_group`, `mt5_get_symbols`, `mt5_get_tick`, `mt5_get_market_book`, `mt5_get_exposure`, `mt5_get_dealing_summary`, `mt5_get_profit_loss`, `mt5_get_account_summary`, `mt5_get_group_summary`, `mt5_poll_events`.
- **Resources:** `mt5://servers`, `mt5://servers/{server_id}/groups`, `mt5://servers/{server_id}/symbols`.
- **Prompts:** `risk_account_review(server_id, login)`, `group_exposure_brief(server_id, group)`.

