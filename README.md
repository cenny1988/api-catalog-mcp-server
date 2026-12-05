# apigw-catalog-mcp

Server MCP che trasforma il repo di governance di AWS API Gateway (un dominio per cartella, OpenAPI pubblica + raw con `x-amazon-apigateway-*`) in una fonte interrogabile dagli agent.

📘 **Come lo usa il team (frontend / backend):** [docs/guida-utilizzo-team.md](docs/guida-utilizzo-team.md)

## Struttura repo attesa
```
<API_REPO_PATH>/
  spaces/        openapi.yaml   +  raw/openapi.yaml   (raw = estensioni AWS / integration)
  availability/  ...
  auth/ users/ client/ report/ ...
```
- Ogni sottocartella = dominio; tutti i `.yaml/.yml` con `paths` vengono letti (ricorsivo).
- Un file è **raw** se il suo path contiene `raw` (`API_RAW_MARKER`) o contiene estensioni `x-amazon-apigateway-*`.
- Le operazioni public e raw sono fuse per `(path, method)`.
- Ruoli = scope dei security requirement + estensioni `x-roles`, `x-allowed-roles`, `x-required-roles`, `x-access-roles` (da adattare in `catalog.py` → `ROLE_EXTENSION_KEYS`).

## Tool
| Tool | Uso |
|---|---|
| `list_domains` | domini, versione, server, n. operazioni |
| `list_apis(domain)` | operazioni di un dominio |
| `search_apis(query, domain?)` | "esiste un'API per…?" |
| `get_api_details(domain, method, path)` | parametri, body, risposte (schemi risolti), auth, integration |
| `get_api_by_operation_id(id)` | come sopra via operationId |
| `get_api_authorization(...)` | pubblica?, scope, ruoli, authorizer AWS, API key, resource policy |
| `find_apis_by_role(role)` / `list_roles()` | accessi per ruolo |
| `governance_report(domain?)` | API senza auth, shadow API (solo raw), mancanza summary/operationId/integration |
| `reload_catalog()` | ricarica dopo `git pull` |

Resource: `catalog://domains`, `openapi://{domain}`. Prompt: `how_to_call`.

## Variabili d'ambiente
| Var | Default |
|---|---|
| `API_REPO_PATH` | `./sample-repo` |
| `API_DOMAINS_SUBDIR` | "" (es. `domains` se i domini sono in una sottocartella) |
| `API_RAW_MARKER` | `raw` |
| `API_EXPOSE_INTEGRATIONS` | `true` (metti `false` per nascondere URI backend/ARN agli agent) |
| `MCP_TRANSPORT` | `stdio` oppure `streamable-http` (`MCP_HOST`, `MCP_PORT`) |

## Avvio
```bash
uv sync
uv run python tests/smoke_test.py          # test end-to-end
uv run mcp dev src/apigw_catalog_mcp/server.py   # MCP Inspector
```

Config client (Antigravity / Claude / Cursor):
```json
{
  "mcpServers": {
    "apigw-catalog": {
      "command": "uv",
      "args": ["--directory", "/path/to/api-gateway-catalog-mcp", "run", "apigw-catalog-mcp"],
      "env": { "API_REPO_PATH": "/path/al/repo-api-gateway" }
    }
  }
}
```

Per condividerlo con più agent: `MCP_TRANSPORT=streamable-http` dietro autenticazione, con il repo aggiornato via git pull + `reload_catalog`.
