# Flows

## Avvio del server (`main`)

1. Istanzia `CatalogServiceClient()` validando `CATALOG_SERVICE_URL` e `CATALOG_ALLOWED_HOSTS` e apre il pool `httpx.Client(timeout=15.0, follow_redirects=False)`.
2. Scrive su `stderr` l'URL upstream configurato.
3. Verifica `MCP_TRANSPORT` (`stdio` o `streamable-http`); su valore non valido chiude il client e solleva `ValueError`.
4. In `streamable-http`: `create_mcp_http_app` verifica la policy fail-closed di `MCP_AUTH_TOKEN`, crea `FastMCP`, wrappa `streamable_http_app()` con `MCPBearerAuthMiddleware` e avvia `uvicorn`.
5. In `stdio`: avvia `mcp.run(transport="stdio")`.
6. Su shutdown o `KeyboardInterrupt`, chiude il client HTTP in `finally`.

## Flusso di lettura / discovery MCP

```
MCP Client
  -> (stdio JSON-RPC | POST /mcp -> MCPBearerAuthMiddleware)
  -> FastMCP tool/resource handler
  -> CatalogServiceClient._request("GET", ...) [Bearer CATALOG_READ_TOKEN]
  -> api-catalog-service (/v1/*)
  -> JSON / YAML OpenAPI -> MCP Client
```

Sequenza raccomandata agli agenti (`FastMCP.instructions`): `search_apis` (oppure `list_domains` -> `list_apis`) -> `get_api_details` + `get_api_authorization` (o `find_apis_by_role` per discovery RBAC).

## Flusso di reload catalogo

`MCP Client` -> `reload_catalog()` -> `CatalogServiceClient._request("POST", "/v1/reload", reload_op=True)` -> invia esclusivamente `CATALOG_RELOAD_TOKEN` (nessun header `Authorization` se non impostato) -> `api-catalog-service` ricarica l'indice dallo storage.

## Gestione errori, retry e idempotenza

- **Validazione locale:** URL non valida, path segment pericoloso o caratteri di controllo nel prompt falliscono subito con `ValueError` prima della chiamata HTTP.
- **Errori HTTP upstream (`status_code >= 300`, inclusi `3xx`):** estrae `detail`/`title` dal body (fallback su testo raw o `HTTP <code>`), tronca a `500` caratteri. Mappa `404` -> `KeyError`, ogni altro `>= 300` -> `RuntimeError`.
- **Retry:** non implementati nel client (singola chiamata con timeout `15.0s`; errori di rete/timeout `httpx` propagano al chiamante MCP).
- **Idempotenza:** tutte le operazioni `GET` sono idempotenti; `reload_catalog` (`POST /v1/reload`) è un refresh operativo delegato al servizio upstream.
