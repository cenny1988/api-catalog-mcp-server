# API Catalog MCP Server

Thin stateless **MCP Server** (`FastMCP`) che espone agli agenti AI (Claude, Cursor, Antigravity, LangGraph, Bedrock AgentCore, `agent-chat-workbench`) il catalogo e la governance API gestiti dal microservizio disaccoppiato [`api-catalog-service`](https://github.com/cenny1988/api-catalog-service).

Non possiede storage né logica di parsing OpenAPI: delega tutte le query via HTTP a `CATALOG_SERVICE_URL` (vedi [`doc/decisions.md`](doc/decisions.md) e [ADR-0001 su Notion](https://app.notion.com/p/4341247bcc57819bb88ff55365a5455e)).

## Variabili d'ambiente

| Variabile | Default | Descrizione |
|---|---|---|
| `APP_MODE` | `dev` | `dev` oppure `prod` (in `prod` richiede `MCP_AUTH_TOKEN >= 32` caratteri) |
| `CATALOG_SERVICE_URL` | `http://127.0.0.1:8003` | URL base di `api-catalog-service` (`https://` obbligatorio fuori da localhost; vietati credenziali inline, query e fragment) |
| `CATALOG_ALLOWED_HOSTS` | `""` | CSV opzionale di host HTTPS consentiti per `CATALOG_SERVICE_URL` |
| `CATALOG_READ_TOKEN` | `""` | Bearer token S2S per letture (`GET /v1/*`) |
| `CATALOG_RELOAD_TOKEN` | `""` | Bearer token S2S least-privilege opzionale per `reload_catalog` (`POST /v1/reload`) |
| `MCP_TRANSPORT` | `stdio` | `stdio` oppure `streamable-http` |
| `MCP_HOST` | `127.0.0.1` | Host bind in modalità `streamable-http` (su host non-loopback `MCP_AUTH_TOKEN >= 32` caratteri è obbligatorio) |
| `MCP_PORT` | `8001` | Porta bind in modalità `streamable-http` |
| `MCP_AUTH_TOKEN` | `""` | Bearer token richiesto ai client HTTP su `/mcp` (obbligatorio in `prod` o su host non-loopback) |

## Avvio rapido

1. Avvia prima `api-catalog-service` (porta `8003`):
   ```bash
   cd ../api-catalog-service
   uv run api-catalog serve --port 8003
   ```
2. Avvia `api-catalog-mcp-server` in Streamable-HTTP (porta `8001`, bind loopback sicuro):
   ```bash
   uv sync --python 3.12
   MCP_TRANSPORT=streamable-http MCP_HOST=127.0.0.1 MCP_PORT=8001 uv run api-catalog-mcp-server
   ```

## Test

```bash
uv run pytest -v
```
