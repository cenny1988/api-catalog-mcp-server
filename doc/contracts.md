# Contracts

## MCP Tools (10)

Tutti i tool delegano 1:1 ad `api-catalog-service`:

| Tool | Parametri | Endpoint upstream | Scopo |
|---|---|---|---|
| `list_domains` | - | `GET /v1/domains` | Lista domini API (titolo, versione, server, conteggio operazioni) |
| `list_apis` | `domain: str` | `GET /v1/domains/{domain}/apis` | Lista operazioni di un dominio con summary, ruoli e visibilità |
| `search_apis` | `query: str`, `domain: str \| None = None`, `limit: int = 25` | `GET /v1/search` | Ricerca keyword su path, `operationId`, summary, tag e descrizione |
| `get_api_details` | `domain: str`, `method: str`, `path: str` | `GET /v1/operations/details` | Dettaglio completo operazione (parametri, body, response, auth, integrazione) |
| `get_api_by_operation_id` | `operation_id: str` | `GET /v1/operations/by-id/{operation_id}` | Dettaglio completo operazione tramite `operationId` |
| `get_api_authorization` | `domain: str`, `method: str`, `path: str` | `GET /v1/operations/authorization` | Regole di accesso (visibilità, scope OAuth/Cognito, ruoli, authorizer AWS) |
| `find_apis_by_role` | `role: str`, `domain: str \| None = None` | `GET /v1/roles/apis` | Operazioni accessibili a un ruolo o scope |
| `list_roles` | `domain: str \| None = None` | `GET /v1/roles` | Tutti i ruoli/scope nel catalogo con conteggio operazioni |
| `governance_report` | `domain: str \| None = None` | `GET /v1/governance` | Check governance (auth mancante, metadata incompleti, shadow API) |
| `reload_catalog` | - | `POST /v1/reload` | Richiede reload dell'indice catalogo (usa solo `CATALOG_RELOAD_TOKEN`) |

## MCP Resources (2)

| URI | Endpoint upstream | Output |
|---|---|---|
| `catalog://domains` | `GET /v1/domains` | Lista domini serializzata in YAML (`yaml.safe_dump`) |
| `openapi://{domain}` | `GET /v1/domains/{domain}/openapi` (`Accept: application/yaml, text/plain`) | Specifica OpenAPI pubblica raw del dominio |

## MCP Prompts (1)

- `how_to_call(domain: str, method: str, path: str) -> str`: valida l'input (non vuoto, nessun carattere di controllo), normalizza `method` in maiuscolo e genera le istruzioni per combinare `get_api_details` e `get_api_authorization` producendo scopo, auth, ruoli, parametri, esempio `curl` e gestione errori.

## Superficie HTTP (`MCP_TRANSPORT=streamable-http`)

- **Endpoint:** `/mcp` (Streamable HTTP JSON-RPC 2.0, `Accept: application/json, text/event-stream`). Nessun endpoint `/health` o REST custom esposto.
- **Autenticazione:** `Authorization: Bearer <MCP_AUTH_TOKEN>` (obbligatoria con token `>= 32` caratteri se `APP_MODE=prod` o `MCP_HOST` non loopback).
- **Errori auth:** RFC 7807 `application/problem+json` (`type`, `title`, `status`, `detail`, `instance`) con `401` (header mancante/vuoto) o `403` (token non valido).

## Variabili d'ambiente

| Variabile | Default | Vincoli |
|---|---|---|
| `APP_MODE` | `dev` | `dev` \| `prod`. In `prod`, `MCP_AUTH_TOKEN` (`>= 32` char) obbligatorio per `streamable-http`. |
| `CATALOG_SERVICE_URL` | `http://127.0.0.1:8003` | `https://` obbligatorio fuori da `127.0.0.1`/`localhost`; no credenziali/query/fragment. |
| `CATALOG_ALLOWED_HOSTS` | `""` | Allowlist CSV opzionale di host HTTPS consentiti (case-insensitive). |
| `CATALOG_READ_TOKEN` | `""` | Token Bearer S2S per tutti i `GET /v1/*`. |
| `CATALOG_RELOAD_TOKEN` | `""` | Token Bearer S2S dedicato esclusivamente a `POST /v1/reload`. |
| `MCP_TRANSPORT` | `stdio` | `stdio` \| `streamable-http`. |
| `MCP_HOST` | `127.0.0.1` | Host di bind in `streamable-http` (non-loopback impone `MCP_AUTH_TOKEN >= 32` char). |
| `MCP_PORT` | `8001` | Porta di bind in `streamable-http`. |
| `MCP_AUTH_TOKEN` | `""` | Token Bearer inbound per `/mcp`. |
