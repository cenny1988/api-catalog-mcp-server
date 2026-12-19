# Dependencies

## Servizi esterni

| Servizio | Protocollo | Default URL | Scopo |
|---|---|---|---|
| `api-catalog-service` | HTTP/HTTPS REST (`/v1/*`) | `http://127.0.0.1:8003` | Unica dipendenza upstream: domini, operazioni, ricerca, ruoli, governance, OpenAPI pubblico e reload |

## Librerie principali (`pyproject.toml` / `uv.lock`)

- **Runtime:**
  - `mcp[cli]>=1.9.0,<2` (`FastMCP`, trasporti `stdio` e `streamable-http`)
  - `httpx>=0.28.0` (client HTTP sincrono)
  - `uvicorn>=0.34.0` (server ASGI)
  - `pyyaml>=6.0` (serializzazione YAML per `catalog://domains`)
- **Dev / Test:**
  - `pytest>=8.3.0`
  - `starlette` (transitiva via `mcp`, usata con `TestClient` nei test)

## Entrypoint e comandi locali

- **CLI scripts:** `api-catalog-mcp-server` e alias legacy `apigw-catalog-mcp` -> `api_catalog_mcp_server.server:main`.
- **Installazione:** `uv sync --python 3.12`
- **Avvio HTTP:** `MCP_TRANSPORT=streamable-http MCP_HOST=127.0.0.1 MCP_PORT=8001 uv run api-catalog-mcp-server`
- **Test:** `uv run pytest -v`

## CI/CD

- `.github/workflows/doc-gate.yml`: job bloccante `doc-gate` su `pull_request` (`main`, `master`, `develop`, `release/*`), `push` (`main`, `master`, `release/*`, tag `v*`), `workflow_call` e `workflow_dispatch`. Verifica aggiornamento dei file canonici `/doc` e blocco file non canonici (bypass tracciato via label `skip-doc-check` o trailer `Docs-Impact: none - <motivo>`).
- `.github/workflows/sync-notion.yml`: inoltra eventi PR e push verso `cenny1988/infra-dev-hub` (`sync-notion-tasks.yml`) tramite `secrets.DEV_HUB_DISPATCH_TOKEN`.
- Attualmente non è presente un workflow CI dedicato per `pytest`/lint.
