# Decisions

## ADR-0001: Split `api-catalog-service` / `api-catalog-mcp-server` e OpenAPI federato

Riferimento: `docs/adr/0001-catalog-service-mcp-split-and-federated-openapi.md` (Stato: `Implemented`, 2026-12-07).

- **Contesto:** il vecchio monolite `api-gateway-catalog-mcp` accoppiava parsing/governance OpenAPI e trasporto MCP, usando copie manuali delle specifiche soggette a drift e impedendo consumatori multi-canale (Developer Portal, CI gate).
- **Decisione:** separare in due servizi/repo indipendenti con OpenAPI owned in modo federato da ciascun microservizio (pubblicazione via CI su `POST /v1/publish` di `api-catalog-service`). Questo repo resta un adapter `FastMCP` stateless, privo di storage locale e privo di permessi di publish.
- **Deployment consigliato (`docs/guida-utilizzo-team.md`):** istanza condivisa `streamable-http` dietro Bearer auth verso `api-catalog-service` interno HTTPS, invece di setup locale per sviluppatore.

## Regole MUST

- **MUST** rimanere stateless: niente storage locale, niente parsing OpenAPI e nessun accesso a `CATALOG_PUBLISH_TOKEN`.
- **MUST** mantenere separati `CATALOG_READ_TOKEN` e `CATALOG_RELOAD_TOKEN` (mai fallback dal reload al read token).
- **MUST** fallire closed all'avvio (`MCP_AUTH_TOKEN >= 32` caratteri) quando `APP_MODE=prod` o `MCP_HOST` non è loopback in `streamable-http`.
- **MUST** imporre `https://` fuori da `127.0.0.1`/`localhost`, disabilitare i redirect (`follow_redirects=False`) e validare ogni segmento dinamico contro path traversal.
- **MUST** scrivere i log solo su `stderr` (mai `stdout`) per preservare il framing `stdio`.
- **MUST** trattare i metadati OpenAPI restituiti agli agenti come dati non fidati (difesa da indirect prompt injection).
- **MUST** mantenere aggiornati i file canonici `/doc` a ogni modifica funzionale (verificato da `.github/workflows/doc-gate.yml`).
