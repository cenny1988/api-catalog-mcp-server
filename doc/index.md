# api-catalog-mcp-server

Adapter MCP stateless (`FastMCP`) che espone il catalogo API aziendale e i report di governance di `api-catalog-service` ai client AI (Claude, Cursor, Antigravity, Copilot, LangGraph, Bedrock AgentCore, `agent-chat-workbench`). Non possiede storage, non esegue parsing OpenAPI e non ha permessi di pubblicazione sul catalogo (ADR-0001).

## Ruolo in piattaforma

- **Bounded Context:** MCP Channel Adapter (disaccoppiato dal dominio Catalog & Governance di `api-catalog-service`).
- **Responsabilità owned:** esposizione dei 10 tool, 2 resource e 1 prompt MCP su `stdio` o `streamable-http`; autenticazione HTTP inbound (`MCPBearerAuthMiddleware`); validazione outbound anti-SSRF/path-traversal e separazione dei token S2S (`CATALOG_READ_TOKEN` vs `CATALOG_RELOAD_TOKEN`).
- **Struttura del repo:**
  - `src/api_catalog_mcp_server/server.py` - factory `FastMCP`, ASGI wrapper (`MCPBearerAuthMiddleware`, `create_mcp_http_app`) ed entrypoint CLI `main`.
  - `src/api_catalog_mcp_server/client.py` - `CatalogServiceClient` (`httpx.Client` sync, validazione URL/segmenti, header least-privilege, mapping errori).
  - `tests/test_mcp_adapter.py` - test unitari/contratto su client, tool/resource/prompt MCP e auth HTTP.
  - `docs/adr/` e `docs/guida-utilizzo-team.md` - ADR-0001 e guida d'uso per il team.
  - `.github/workflows/doc-gate.yml` - gate CI bloccante sui file canonici `/doc`.

| File | Contenuto |
|---|---|
| [domain.md](domain.md) | Bounded context, ubiquitous language, invarianti di sicurezza dell'adapter |
| [architecture.md](architecture.md) | Stack Python/FastMCP, layering a 2 moduli, trasporti, auth e hardening |
| [contracts.md](contracts.md) | 10 tool MCP, 2 resource, 1 prompt, superficie HTTP `/mcp` e variabili d'ambiente |
| [flows.md](flows.md) | Flussi di avvio, discovery/read, reload catalogo e gestione errori |
| [dependencies.md](dependencies.md) | Dipendenze upstream (`api-catalog-service`), librerie, script e workflow CI |
| [decisions.md](decisions.md) | ADR-0001 e regole MUST architetturali |
| [known-pitfalls.md](known-pitfalls.md) | Trappole operative note specifiche del repo |
