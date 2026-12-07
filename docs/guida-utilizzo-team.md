# Guida all'utilizzo per il team developer

Questa guida spiega come un developer (frontend o backend) usa `api-catalog-mcp-server` (con backend `api-catalog-service`) nel lavoro quotidiano.

> In pratica **nessuno chiama i tool a mano**: il server MCP si collega all'assistente AI che il developer usa già nell'IDE (Antigravity, Cursor, Claude Code, VS Code Copilot). È l'assistente a interrogare il catalogo quando la domanda riguarda le API aziendali.

---

## 1. Come collegarlo

`api-catalog-mcp-server` è un adapter MCP sottile e stateless: legge il catalogo via HTTP da `api-catalog-service` (nessun clone locale del repo di governance richiesto per i developer).

### Opzione A: in locale (per sviluppo / PoC)

1. Avvia `api-catalog-service` (porta `8003`):
   ```bash
   cd ../api-catalog-service
   uv run api-catalog serve --port 8003
   ```
2. Installa le dipendenze del server MCP: `uv sync`
3. Aggiungi il server alla configurazione MCP del proprio IDE:

```json
{
  "mcpServers": {
    "api-catalog": {
      "command": "uv",
      "args": ["--directory", "/path/to/api-catalog-mcp-server", "run", "api-catalog-mcp-server"],
      "env": {
        "CATALOG_SERVICE_URL": "http://127.0.0.1:8003"
      }
    }
  }
}
```

### Opzione B: server condiviso (consigliata per il team)

- `api-catalog-service` esposto su rete interna (es. ECS/App Runner) e alimentato via `POST /v1/publish` dalle pipeline CI dei microservizi.
- `api-catalog-mcp-server` esposto in modalità `MCP_TRANSPORT=streamable-http` dietro autenticazione aziendale (SSO / API key), configurato con `CATALOG_SERVICE_URL=https://catalog.internal.example.com` e `CATALOG_READ_TOKEN`.

Il developer aggiunge solo l'URL:

```json
{
  "mcpServers": {
    "api-catalog": { "url": "https://api-catalog-mcp.internal.example.com/mcp" }
  }
}
```

**Pro:** tutti vedono sempre la stessa versione aggiornata del catalogo, senza clonare nulla e senza copia manuale di OpenAPI.

---

## 2. Uso quotidiano: frontend

| Il developer chiede… | Tool usato dall'assistente | Risultato |
|---|---|---|
| "C'è un'API per vedere la disponibilità di una sala?" | `search_apis` | Endpoint e dominio, oppure "non esiste" |
| "Generami il client TypeScript per `GET /spaces/{spaceId}`" | `get_api_details` | Interfacce TS dagli schemi reali e fetch con i parametri giusti |
| "Che token devo mandare? Quale scope?" | `get_api_authorization` | Bearer Cognito, scope `spaces/read`, header `Authorization` |
| "Il pulsante 'Crea spazio' quando va mostrato?" | `get_api_authorization` / `find_apis_by_role` | Solo per il ruolo `space-admin`, va nascosto agli altri |
| "Che errori devo gestire?" | `get_api_details` | Codici 403 / 404 con significato, per i messaggi in UI |

---

## 3. Uso quotidiano: backend

| Il developer chiede… | Risultato |
|---|---|
| "Esiste già un endpoint che restituisce i ruoli di un utente?" | Evita duplicati: `GET /users/{userId}/roles` esiste già |
| "Il mio microservizio deve chiamare il dominio users: che authorizer c'è?" | Lambda authorizer, header `Authorization`, cache 300 s |
| "Dietro `POST /spaces` quale servizio c'è?" | `http_proxy` via VPC Link verso `spaces-svc` (solo se `CATALOG_EXPOSE_INTEGRATIONS=true` sul Catalog Service) |
| "Il mio dominio ha API non documentate o senza autenticazione?" | `governance_report` |

---

## 4. Riferimento rapido dei tool

| Tool | Domanda a cui risponde |
|---|---|
| `list_domains` | Quali domini esistono? |
| `list_apis(domain)` | Quali API ha un dominio? |
| `search_apis(query, domain?)` | Esiste un'API per…? |
| `get_api_details(domain, method, path)` | Come si usa? Parametri, body, risposte |
| `get_api_by_operation_id(id)` | Come sopra, a partire dall'operationId |
| `get_api_authorization(domain, method, path)` | Chi può chiamarla e come autenticarsi? |
| `find_apis_by_role(role)` | Cosa può chiamare un ruolo? |
| `list_roles(domain?)` | Quali ruoli/scope esistono? |
| `governance_report(domain?)` | Ci sono problemi di governance? |
| `reload_catalog()` | Richiede ad `api-catalog-service` il ricaricamento dallo storage |
