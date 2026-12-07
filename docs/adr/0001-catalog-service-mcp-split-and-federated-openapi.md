# ADR-0001: Separazione API Catalog Service da MCP Server e Ownership Federata OpenAPI

- Stato: Proposed
- Data: 2026-12-07
- Decisori: Gennaro (Solution Architect / Platform Owner)
- Tag: api, mcp, architecture, governance, microservices

## Contesto

Oggi il repository `api-gateway-catalog-mcp` contiene insieme due responsabilità distinte:
1. **Motore Catalogo & Governance (`src/apigw_catalog_mcp/catalog.py`)**: caricamento di file OpenAPI pubblici e `raw` AWS API Gateway da filesystem locale (`API_REPO_PATH`), merge delle integrazioni, ricerca per ruolo/keyword e report di governance (`shadow API`, auth mancante, operazioni non documentate).
2. **Adapter MCP (`src/apigw_catalog_mcp/server.py`)**: server `FastMCP("apigw-catalog")` che istanzia `Catalog` a livello globale all'import e lo espone esclusivamente sul protocollo MCP (`stdio` / `streamable-http`).

Inoltre, i domini dimostrativi (`sample-repo/spaces`, `sample-repo/users`, `sample-repo/ai-agent`) sono oggi copiati manualmente nel repo.

Se non fissiamo una traiettoria evolutiva ora, al crescere dei microservizi e dei consumatori (UI Developer Portal, CLI di quality gate in CI/CD, multi-tenant per clienti diversi, agenti AI multipli) rischiamo:
- accoppiamento tra ciclo di vita del protocollo MCP e logica di governance del catalogo;
- `contract drift` causato dalla copia manuale delle specifiche OpenAPI;
- impossibilità di scalare il catalogo in multi-tenancy (filesystem locale + stato globale a import-time).

## Driver della decisione

- **Disaccoppiamento di prodotto**: mantenere i prodotti indipendenti e riusabili da clienti/team diversi (Console UI, Agenti verticali, Catalogo API, Adapter MCP).
- **Multi-canale**: il catalogo deve poter servire non solo agenti AI via MCP, ma anche CI/CD governance gate, Developer Portal Web e integrazioni esterne.
- **Zero contract drift**: la specifica OpenAPI di ogni microservizio deve restare allineata al codice senza PR duplicate a mano.
- **Pragmatismo evolutivo**: evitare split prematuro in microservizi prima di avere consumatori multipli o storage centralizzato (S3/DB), ma tracciare un percorso lineare verso la Fase 2.
- **Sicurezza dati**: separare nettamente il codice pubblico/open-core dai cataloghi OpenAPI reali dei clienti (sempre in repo/bucket privati).

## Alternative considerate

| Alternativa | Pro | Contro | Costo operativo | Reversibilità |
|---|---|---|---|---|
| **A - Status quo (monolite MCP + copie manuali in `sample-repo/`)** | Semplicità massima in PoC; 1 solo processo e 0 hop di rete | Drift manuale delle spec; legato a filesystem locale e al solo canale MCP; non multi-tenant | Molto basso | Alta |
| **B - Repo centrale unico per tutte le OpenAPI + MCP monolitico** | Un solo punto in cui leggere le spec | Anti-pattern *Centralized Spec Monolith*: ogni modifica API richiede 2 PR cross-repo; impossibile validare contratto nella CI del servizio owner | Medio | Media |
| **C - Evoluzione in 2 fasi verso Split Microservizi (`api-catalog-service` + `api-catalog-mcp`) con Ownership Federata OpenAPI** | Ownership chiara per microservizio; zero drift via CI publish; catalogo riusabile multi-canale (MCP, UI, CLI); split pulito solo quando serve davvero | Richiede pipeline CI di pubblicazione (Fase 1) e contratto HTTP + auth S2S tra MCP e Catalog Service (Fase 2) | Medio-basso in Fase 1, Medio in Fase 2 | Alta |

## Decisione

Scegliamo **Alternativa C**: mantenere **l'ownership delle OpenAPI nei repository dei singoli microservizi** (Federated Ownership) ed evolvere `api-gateway-catalog-mcp` verso la **Fase 2 (2 repository / servizi distinti)** secondo questa traiettoria:

```mermaid
flowchart LR
    MS1["Microservizio Owner\n(es. real-estate-crm-agent-poc)\nSource of Truth OpenAPI"] -->|"CI/CD Publish (Fase 1)"| Store[("Catalog Store\nS3 / Git Privato / DB")]
    APIGW["AWS API Gateway\nExport raw"] -->|"Sync automatico"| Store
    Store --> CatSvc["Repo 1: api-catalog-service\n(Domain & Governance REST API)"]
    CatSvc --> MCP["Repo 2: api-catalog-mcp\n(Thin Stateless FastMCP Adapter)"]
    CatSvc --> Portal["Developer Portal / Workbench UI"]
    CatSvc --> CIGate["CI/CD Governance Gate CLI"]
```

### Fasi evolutive tracciate

1. **Fase 0 (Stato attuale verificato)**:
   - `catalog.py` è già puro (zero dipendenze da `mcp`); `server.py` è l'adapter `FastMCP`.
   - `sample-repo/` ospita solo esempi sintetici (`spaces`, `users`, `ai-agent`) e il repo può restare `public`.
2. **Fase 1 (Prerequisito - CI Automation + Confine Esagonale)**:
   - Rimuovere lo stato globale `catalog = Catalog(...).load()` a import-time in `server.py` usando dependency injection / factory.
   - Introdurre un provider astratto `CatalogSource` (filesystem locale, S3, Git privato) per separare il motore dal disco locale.
   - Aggiungere un comando CLI `governance --fail-on-issues` invocabile nelle pipeline PR dei microservizi.
   - Introdurre una GitHub Action nei microservizi per pubblicare automaticamente `openapi.yaml` + export `raw` nel Catalog Store al merge su `main` (eliminando le copie manuali).
3. **Fase 2 (Target Microservizi - 2 Repo Distinti)**:
   - **Repo 1 (`api-catalog-service`)**: servizio proprietario del dominio Catalogo (storage S3/Postgres, multi-tenant per cliente/organizzazione, endpoint REST/OpenAPI `/v1/domains`, `/v1/apis`, `/v1/governance`, `POST /v1/publish`, autenticazione JWT/SigV4).
   - **Repo 2 (`api-catalog-mcp`)**: thin adapter stateless `FastMCP` che traduce le chiamate MCP in chiamate HTTP autenticate verso `api-catalog-service` (propagando identità/tenant del chiamante, senza copia locale dei file YAML).

## Conseguenze

- **Positive:**
  - I 2 Bounded Context (`Catalog Domain` vs `MCP Channel`) possono scalare, versionarsi e cambiare stack indipendentemente.
  - Il catalogo diventa un asset aziendale riusabile anche fuori dal mondo MCP (UI, CLI, audit di sicurezza).
  - I dati reali dei clienti restano sempre isolati in storage/repo privati, mentre codice e `sample-repo/` sintetici possono restare open-core/pubblici.
- **Negative / debito accettato oggi:**
  - Fino al completamento della Fase 1, `sample-repo/ai-agent/` resta una copia manuale dimostrativa sincronizzata a mano.
  - Fino alla Fase 2, `server.py` mantiene il caricamento in-process su filesystem locale (`API_REPO_PATH`).
  - La Fase 2 introdurrà un hop HTTP e la gestione di autenticazione S2S (JWT/SigV4) e versioning contrattuale tra `api-catalog-mcp` e `api-catalog-service`.
- **Rischi e mitigazioni:**
  - *Rischio*: leak di OpenAPI reali di clienti nel repo pubblico. *Mitigazione*: divieto assoluto di committare spec reali in `sample-repo/`; usare sempre `API_REPO_PATH` verso repo/bucket privati dedicati.
  - *Rischio*: split prematuro prima della presenza di un secondo consumatore. *Mitigazione*: vincolare lo split della Fase 2 ai criteri di revisione sotto.

## Controlli automatici

- **Nel repo microservizio owner**: test automatico di parità rotte FastAPI vs OpenAPI (già implementato in `real-estate-crm-agent-poc/tests/test_gateway_contracts.py`) per bloccare shadow API in PR.
- **In CI di pubblicazione (Fase 1)**: eseguire `governance_report` con exit code `!= 0` se `missing_operation_id > 0`, `missing_integration > 0` o `undocumented_in_public_spec > 0`.
- **Test architetturale in `apigw-catalog-mcp`**: verificare che `catalog.py` non importi mai `mcp` (mantenendo il core 100% indipendente dal trasporto per rendere indolore lo split in Fase 2).

## Criteri di revisione

Attivare il passaggio alla **Fase 1** quando:
- almeno **2 microservizi reali** pubblicano specifiche OpenAPI nel catalogo.

Attivare il passaggio alla **Fase 2 (split in 2 repo)** quando si verifica almeno una di queste condizioni:
- nasce un **secondo consumatore non-MCP** del catalogo (es. Developer Portal Web, dashboard governance nella console React, o servizio CI centralizzato);
- serve **multi-tenancy reale** con storage centralizzato (S3/DB) anziché filesystem locale;
- team diversi devono rilasciare o scalare separatamente il motore di catalogo e il server MCP.

## Riferimenti

- [catalog.py](../../src/apigw_catalog_mcp/catalog.py)
- [server.py](../../src/apigw_catalog_mcp/server.py)
- [sample-repo/ai-agent/openapi.yaml](../../sample-repo/ai-agent/openapi.yaml)
- `real-estate-crm-agent-poc/docs/adr/0001-federated-openapi-ownership-and-aws-gateway-readiness.md`
