# Domain

## Bounded Context

**MCP Channel Adapter** - boundary di traduzione protocollare e sicurezza tra client AI (MCP) e il Bounded Context upstream **API Catalog & Governance** (owned da `api-catalog-service`). Questo repo non possiede entità persistenti né modelli di dominio propri: inoltra payload JSON/YAML dal catalogo applicando controlli di sicurezza e validazione dell'input.

## Ubiquitous Language

| Termine | Significato nel contesto |
|---|---|
| **Domain** (`domain`) | Identificativo logico di un dominio/microservizio API nel catalogo (es. `spaces`, `users`). |
| **Operation** | Singolo endpoint REST identificato da `(domain, method, path)` o `operationId`, completo di parametri, body, response, auth e (se abilitati upstream) dettagli di integrazione backend. |
| **Authorization / Roles / Scopes** | Regole di accesso di un'operazione: visibilità (`public`/protetta), scope OAuth/Cognito, ruoli applicativi, authorizer AWS API Gateway. |
| **Governance Report** | Audit automatico del catalogo (operazioni senza auth, senza summary/description/`operationId`, shadow API). |
| **Catalog Reload** | Operazione amministrativa (`POST /v1/reload`) che richiede ad `api-catalog-service` di ricaricare l'indice dallo storage. |

## Entità e modelli

Nessuna entità persistita. I payload restituiti da `api-catalog-service` transitano come strutture Python (`dict[str, Any]`, `list[dict[str, Any]]`, `dict[str, int]`) o testo OpenAPI (`str`); fa eccezione la resource `catalog://domains`, che serializza in YAML la lista JSON dei domini.

## Invarianti applicati dall'adapter

- **Zero capacità di publish:** non detiene né invia mai `CATALOG_PUBLISH_TOKEN`.
- **Separazione privilegi S2S:** `POST /v1/reload` usa esclusivamente `CATALOG_RELOAD_TOKEN` e non fa mai fallback su `CATALOG_READ_TOKEN`.
- **URL outbound sicura:** `CATALOG_SERVICE_URL` deve usare `https://` fuori da `127.0.0.1` e `localhost`; credenziali inline (`user:pass@`), query string e fragment sono vietati; `CATALOG_ALLOWED_HOSTS` (se impostata) limita gli host HTTPS consentiti.
- **Anti path-traversal:** i segmenti dinamici (`domain`, `operation_id`) rifiutano stringhe vuote/whitespace, caratteri di controllo (`ord < 32`), `/`, `\`, `\0`, `.` e `..`.
- **Anti prompt-injection:** i metadati OpenAPI restituiti sono marcati come dati non fidati nelle `instructions` di `FastMCP`; gli argomenti di `how_to_call` rifiutano caratteri di controllo (`ord < 32` o `127`).
- **Fail-closed su HTTP esposto:** in modalità `streamable-http`, `MCP_AUTH_TOKEN` deve avere lunghezza `>= 32` caratteri se `APP_MODE=prod` oppure se `MCP_HOST` non è loopback (`127.0.0.1`, `localhost`, `::1`).
