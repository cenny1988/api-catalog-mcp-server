# ADR-0001: Separazione API Catalog Service da MCP Server e Ownership Federata OpenAPI

- Stato: Implemented
- Data: 2026-12-07
- Decisori: Gennaro (Solution Architect / Platform Owner)
- Tag: api, mcp, architecture, governance, microservices

## Contesto

Il precedente monolite `api-gateway-catalog-mcp` combinava due responsabilità distinte nello stesso processo:
1. **Motore Catalogo & Governance**: caricamento di file OpenAPI pubblici e `raw` AWS API Gateway da filesystem locale, merge delle integrazioni, ricerca per ruolo/keyword e report di governance (`shadow API`, auth mancante, operazioni non documentate).
2. **Adapter MCP**: server `FastMCP` che esponeva il catalogo esclusivamente sul protocollo MCP (`stdio` / `streamable-http`).

Inoltre, i domini dimostrativi erano copiati manualmente nel repository, esponendo la piattaforma a:
- accoppiamento tra ciclo di vita del protocollo MCP e logica di governance del catalogo;
- `contract drift` causato dalla copia manuale delle specifiche OpenAPI;
- impossibilità di servire consumatori multi-canale (Developer Portal Web, CI/CD governance gate, multi-tenant) senza dipendere da MCP.

## Driver della decisione

- **Disaccoppiamento di prodotto**: mantenere i prodotti indipendenti e riusabili da clienti/team diversi (Console UI, Agenti verticali, Catalogo API, Adapter MCP).
- **Multi-canale**: servire agenti AI via MCP, pipeline CI/CD governance gate, Developer Portal Web e integrazioni esterne dallo stesso Bounded Context.
- **Zero contract drift**: mantenere la specifica OpenAPI nel repository del microservizio owner con pubblicazione automatica in CI/CD.
- **Sicurezza e least privilege**: isolare il token di pubblicazione OpenAPI (`CATALOG_PUBLISH_TOKEN`, solo CI/CD) dai token di lettura (`CATALOG_READ_TOKEN`) e reload (`CATALOG_RELOAD_TOKEN`) usati dal server MCP.

## Alternative considerate

| Alternativa | Pro | Contro | Costo operativo | Reversibilità |
|---|---|---|---|---|
| **A - Monolite MCP + copie manuali** | Semplicità iniziale; 1 processo e 0 hop di rete | Drift manuale delle spec; legato a filesystem locale e al solo canale MCP | Molto basso | Alta |
| **B - Repo centrale unico per tutte le OpenAPI + MCP monolitico** | Un solo punto in cui leggere le spec | Anti-pattern *Centralized Spec Monolith*: ogni modifica API richiede 2 PR cross-repo | Medio | Media |
| **C - Split in 2 servizi (`api-catalog-service` + `api-catalog-mcp-server`) con Ownership Federata OpenAPI** | Ownership chiara per microservizio; zero drift via CI publish; catalogo riusabile multi-canale; least privilege sui token | Introduce 1 hop HTTP S2S e contratto REST versionato tra MCP e Catalog Service | Medio | Alta |

## Decisione

È stata scelta e implementata l'**Alternativa C**: **ownership federata delle OpenAPI nei repository dei microservizi** e separazione netta in due repository/servizi distinti:

```mermaid
flowchart LR
    MS1["Microservizio Owner\n(es. real-estate-crm-agent-poc)\nSource of Truth OpenAPI"] -->|"CI/CD POST /v1/publish"| CatSvc["Repo 1: api-catalog-service\n(Domain & Governance REST API)"]
    CatSvc --> Store[("CatalogStoragePort\nFilesystem / S3 / DB")]
    CatSvc -->|"GET /v1/* + POST /v1/reload"| MCP["Repo 2: api-catalog-mcp-server\n(Thin Stateless FastMCP Adapter)"]
    CatSvc --> Portal["Developer Portal / Workbench UI"]
    CatSvc --> CIGate["CI/CD Governance Gate CLI"]
```

### Architettura risultante (post-split)

- **Repo 1 (`api-catalog-service`)**: microservizio REST/CLI proprietario del dominio Catalogo & Governance (`CatalogStoragePort`, `/v1/domains`, `/v1/search`, `/v1/operations/*`, `/v1/roles/apis`, `/v1/governance`, `POST /v1/publish`, `POST /v1/reload`), con `CATALOG_EXPOSE_INTEGRATIONS=false` di default e separazione tra `CATALOG_READ_TOKEN`, `CATALOG_RELOAD_TOKEN` e `CATALOG_PUBLISH_TOKEN`.
- **Repo 2 (`api-catalog-mcp-server`)**: thin stateless adapter `FastMCP` senza storage locale né parsing OpenAPI, che delega tutte le query via HTTP a `CATALOG_SERVICE_URL` (`client.py` + `server.py`), protetto su `streamable-http` da `MCPBearerAuthMiddleware` (`MCP_AUTH_TOKEN`, fail-closed in `prod` e su host non-loopback) e privo di `CATALOG_PUBLISH_TOKEN`.
- **Microservizi owner (es. `real-estate-crm-agent-poc`)**: mantengono la OpenAPI come Source of Truth e la pubblicano via CLI (`spazicrm publish-catalog`) e GitHub Action in CI/CD al merge su `main`.

## Conseguenze

- **Positive:**
  - I 2 Bounded Context (`Catalog Domain` vs `MCP Channel`) evolvono, scalano e si rilasciano in modo indipendente.
  - Il server MCP non ha privilegi di pubblicazione (`CATALOG_PUBLISH_TOKEN`) e non accede al filesystem del catalogo.
  - Il catalogo è consumabile da UI, CLI di governance CI/CD e molteplici agenti AI.
- **Negative / compromessi:**
  - Introduzione di 1 hop HTTP tra `api-catalog-mcp-server` e `api-catalog-service`, mitigato da connection pooling (`httpx.Client` riutilizzabile), validazione SSRF/allowlist (`CATALOG_ALLOWED_HOSTS`) e blocco redirect `3xx`.
- **Rischi e mitigazioni:**
  - *Rischio*: leak di OpenAPI reali dei clienti nei repo pubblici. *Mitigazione*: i repo pubblici contengono solo esempi sintetici; i cataloghi reali risiedono in storage/bucket privati configurati via `CATALOG_STORAGE_DIR` o adapter cloud.
  - *Rischio*: indirect prompt injection dalle descrizioni OpenAPI verso gli agenti AI. *Mitigazione*: `FastMCP.instructions` esplicita il trattamento dei metadati OpenAPI come dati non fidati e `how_to_call` valida i parametri contro caratteri di controllo.

## Controlli automatici

- **In `api-catalog-service`**: test architetturale AST (zero import `mcp`/`fastapi` nel dominio), test di sicurezza (YAML alias bomb, path/symlink safety, body limit 413, governance gate 422, token separation).
- **In `api-catalog-mcp-server`**: test su tutti i 10 tool, le 2 resource e il prompt tramite API pubbliche async di `FastMCP`, test anti-path-traversal, anti-SSRF, anti-redirect `3xx`, least privilege (`CATALOG_RELOAD_TOKEN`) e `MCPBearerAuthMiddleware` fail-closed.
- **Nel microservizio owner (`real-estate-crm-agent-poc`)**: test di parità rotte FastAPI vs OpenAPI e workflow CI separato (`validate` + `publish` su `main`).

## Riferimenti

- [client.py](../../src/api_catalog_mcp_server/client.py)
- [server.py](../../src/api_catalog_mcp_server/server.py)
- [test_mcp_adapter.py](../../tests/test_mcp_adapter.py)
- `api-catalog-service` (Bounded Context Catalog & Governance REST/CLI)
- `real-estate-crm-agent-poc/docs/adr/0001-federated-openapi-ownership-and-aws-gateway-readiness.md`
