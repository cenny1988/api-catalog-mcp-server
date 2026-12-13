# Known pitfalls

| Data | Trappola | Come evitarla |
|---|---|---|
| 2026-12-13 | Asimmetria loopback IPv6 (`::1`): `server.py` accetta `::1` come host locale per `MCP_HOST`, ma `client.py` consente `http://` solo per `127.0.0.1` e `localhost` (`http://[::1]:8003` solleva `ValueError`) | Usare `http://127.0.0.1:...` o `http://localhost:...` in locale, e sempre `https://` in ambienti condivisi |
| 2026-12-13 | `CATALOG_ALLOWED_HOSTS` viene controllata solo nello branch `https://`, non per `http://127.0.0.1` / `localhost` | Usare `https://` con `CATALOG_ALLOWED_HOSTS` valorizzata in ogni ambiente non locale |
| 2026-12-13 | Client HTTP sincrono (`httpx.Client`) con timeout fisso `15.0s` e senza retry all'interno del server ASGI `streamable-http` | Monitorare latenza di `api-catalog-service` sotto carico concorrente; eventuali timeout propagano direttamente al client MCP |
| 2026-12-13 | `reload_catalog()` non fa fallback su `CATALOG_READ_TOKEN` se `CATALOG_RELOAD_TOKEN` è vuoto (comportamento intenzionale least-privilege) | Configurare esplicitamente `CATALOG_RELOAD_TOKEN` quando `api-catalog-service` protegge `POST /v1/reload` |
| 2026-12-13 | I redirect `3xx` da `api-catalog-service` falliscono intenzionalmente (`follow_redirects=False`) per prevenire leak di token | Configurare `CATALOG_SERVICE_URL` sull'URL canonica finale (senza redirect HTTP->HTTPS o trailing-slash) |
| 2026-12-13 | Il trasporto legacy `sse` non è supportato e causa `ValueError` all'avvio | Impostare `MCP_TRANSPORT=streamable-http` (endpoint `/mcp`, `Accept: application/json, text/event-stream`) o `stdio` |
| 2026-12-13 | In `APP_MODE=dev` su host loopback, `MCP_AUTH_TOKEN` vuoto disabilita completamente l'autenticazione HTTP su `/mcp` | Impostare sempre `APP_MODE=prod` e `MCP_AUTH_TOKEN` (`>= 32` char) in ambienti condivisi |
| 2026-12-13 | I dettagli di integrazione backend (`http_proxy`, VPC Link) non compaiono in `get_api_details` di default | Abilitare `CATALOG_EXPOSE_INTEGRATIONS=true` su `api-catalog-service` solo se necessario e consentito |
| 2026-12-13 | Qualsiasi `print` su `stdout` corrompe il trasporto MCP `stdio` | Usare esclusivamente `_log(...)` su `sys.stderr` |
| 2026-12-13 | Coesistenza di `docs/` (ADR storici e guida team) e `/doc` canonico | Aggiornare sempre i file canonici sotto `/doc` (controllati da `doc-gate.yml`); non aggiungere file non canonici sotto `/doc` |
