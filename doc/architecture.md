# Architecture

## Stack tecnico

- **Runtime:** Python `>=3.11` (sviluppo/test su Python `3.12`), packaging con `uv` e `hatchling`.
- **Framework MCP:** `mcp[cli]>=1.9.0,<2` (`FastMCP`).
- **Client HTTP:** `httpx>=0.28.0` (`httpx.Client` sincrono con connection pooling).
- **Server ASGI:** `uvicorn>=0.34.0` (solo modalità `streamable-http`).
- **Serializzazione:** `pyyaml>=6.0` (`yaml.safe_dump`).
- **Test:** `pytest>=8.3.0` + `starlette.testclient.TestClient`.

## Layering e moduli

Architettura a 2 moduli senza stato né database:

1. **Transport & MCP Boundary (`src/api_catalog_mcp_server/server.py`)**
   - `create_mcp_server(client, *, host)` registra i 10 tool, le 2 resource e il prompt su `FastMCP("api-catalog-mcp-server", ...)` con `instructions` anti-indirect-prompt-injection.
   - `MCPBearerAuthMiddleware` (middleware ASGI puro) protegge `mcp.streamable_http_app()`.
   - `create_mcp_http_app(...)` applica la policy fail-closed su `MCP_AUTH_TOKEN` e compone app + middleware.
   - `main()` legge le env var, avvia `stdio` o `uvicorn`, gestisce `KeyboardInterrupt` e chiude `CatalogServiceClient` in `finally`.
2. **Outbound HTTP Adapter (`src/api_catalog_mcp_server/client.py`)**
   - `CatalogServiceClient` mantiene un singolo `httpx.Client(timeout=15.0, follow_redirects=False)` riutilizzabile (context manager + `close()`).
   - Valida `CATALOG_SERVICE_URL`, `CATALOG_ALLOWED_HOSTS` e segmenti di path, applica i token S2S least-privilege e mappa gli errori HTTP.

## Trasporti supportati

| Trasporto (`MCP_TRANSPORT`) | Uso | Note |
|---|---|---|
| `stdio` (default) | Client locali (Cursor, Claude Desktop, Antigravity) | Log operativi esclusivamente su `stderr` per non corrompere il framing JSON-RPC su `stdout`. |
| `streamable-http` | Deployment condiviso di team / agenti remoti | Espone `/mcp` via `uvicorn` (`application/json` e `text/event-stream`). Trasporto legacy `sse` non supportato. |

## Controlli di sicurezza

- **Auth inbound (`streamable-http`):** `MCPBearerAuthMiddleware` confronta il token Bearer con `hmac.compare_digest`. Risponde in formato RFC 7807 `application/problem+json` (`401` se header assente/malformato/vuoto, `403` se token invalido). Consente solo scope `http` e `lifespan` (chiude `websocket` con codice `1008`).
- **Response headers:** tutte le risposte HTTP ricevono `x-content-type-options: nosniff` e `cache-control: no-store`.
- **Hardening outbound:** `follow_redirects=False` (ogni `3xx` genera `RuntimeError` evitando leak del Bearer token su redirect), allowlist host HTTPS, troncamento errori upstream a `500` caratteri (`MAX_ERROR_DETAIL_LEN`).

## Persistence e caching

Nessuna persistence e nessuna cache locale. Lo stato del catalogo vive esclusivamente in `api-catalog-service`.
