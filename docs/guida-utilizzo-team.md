# Guida all'utilizzo per il team developer

Questa guida spiega come un developer (frontend o backend) usa `api-gateway-catalog-mcp` nel lavoro quotidiano.

> In pratica **nessuno chiama i tool a mano**: il server MCP si collega all'assistente AI che il developer usa già nell'IDE (Antigravity, Cursor, Claude Code, VS Code Copilot). È l'assistente a interrogare il catalogo quando la domanda riguarda le API aziendali.

---

## 1. Come collegarlo

### Opzione A: in locale (per iniziare)
Ogni developer lo esegue sul proprio PC.

1. Clona il repo di governance di API Gateway e questo repo.
2. Installa le dipendenze: `uv sync`
3. Aggiunge il server alla configurazione MCP del proprio IDE:

```json
{
  "mcpServers": {
    "apigw-catalog": {
      "command": "uv",
      "args": ["--directory", "/path/to/api-gateway-catalog-mcp", "run", "apigw-catalog-mcp"],
      "env": {
        "API_REPO_PATH": "/path/to/repo-api-gateway",
        "API_EXPOSE_INTEGRATIONS": "false"
      }
    }
  }
}
```

**Contro:** ognuno deve tenere aggiornato il repo di governance (`git pull`).

### Opzione B: server condiviso (consigliata per il team)
- Deploy unico (es. ECS, App Runner, Lambda) con `MCP_TRANSPORT=streamable-http`.
- Esposto dietro autenticazione aziendale (SSO / API key).
- Una pipeline CI lo aggiorna a ogni merge sul repo di governance.

Il developer aggiunge solo l'URL:

```json
{
  "mcpServers": {
    "apigw-catalog": { "url": "https://api-catalog.internal.example.com/mcp" }
  }
}
```

**Pro:** tutti vedono sempre la stessa versione del catalogo, senza clonare nulla.

---

## 2. Uso quotidiano: frontend

| Il developer chiede… | Tool usato dall'assistente | Risultato |
|---|---|---|
| "C'è un'API per vedere la disponibilità di una sala?" | `search_apis` | Endpoint e dominio, oppure "non esiste" |
| "Generami il client TypeScript per `GET /spaces/{spaceId}`" | `get_api_details` | Interfacce TS dagli schemi reali e fetch con i parametri giusti |
| "Che token devo mandare? Quale scope?" | `get_api_authorization` | Bearer Cognito, scope `spaces/read`, header `Authorization` |
| "Il pulsante 'Crea spazio' quando va mostrato?" | `get_api_authorization` / `find_apis_by_role` | Solo per il ruolo `space-admin`, va nascosto agli altri |
| "Che errori devo gestire?" | `get_api_details` | Codici 403 / 404 con significato, per i messaggi in UI |

**Esempio di prompt nell'IDE:**

> Crea un hook React `useSpace(id)` usando l'API ufficiale del catalogo e gestisci il 404.

L'assistente cerca l'API, legge lo schema `Space` e genera il codice: niente endpoint inventati, niente Swagger da cercare.

---

## 3. Uso quotidiano: backend

| Il developer chiede… | Risultato |
|---|---|
| "Esiste già un endpoint che restituisce i ruoli di un utente?" | Evita duplicati: `GET /users/{userId}/roles` esiste già |
| "Il mio microservizio deve chiamare il dominio users: che authorizer c'è?" | Lambda authorizer, header `Authorization`, cache 300 s |
| "Dietro `POST /spaces` quale servizio c'è?" | `http_proxy` via VPC Link verso `spaces-svc` (solo con integration esposte) |
| "Sto aggiungendo `DELETE /spaces/{id}`: che regole seguo?" | Pattern esistenti: scope admin, `x-roles`, naming, formato risposte |
| "Il mio dominio ha API non documentate o senza autenticazione?" | `governance_report`, es. `/internal/reindex` presente solo nella raw |

---

## 4. Agent automatici

Lo stesso server può alimentare anche agent senza interazione umana:

- **Revisione delle PR:** su ogni PR del repo di governance, un agent esegue `governance_report` e commenta (es. "nuova operazione senza security").
- **Chatbot interno** (Slack / Teams): "chi può chiamare l'export dei report?".
- **Onboarding:** un nuovo developer chiede "spiegami il dominio availability" e riceve un riepilogo con endpoint e regole d'accesso.

---

## 5. Riferimento rapido dei tool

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
| `reload_catalog()` | Ricarica dopo un `git pull` |

---

## 6. Consigli per l'adozione

- **Sicurezza:** per i developer applicativi impostate `API_EXPOSE_INTEGRATIONS=false`. Attivate le integration (URI backend, ARN, VPC link) solo per i team platform/backend.
- **Regola nell'IDE:** aggiungete al progetto (es. `AGENTS.md` o le rule dell'assistente):
  > Per qualunque API aziendale consulta sempre il server MCP `apigw-catalog`. Non inventare endpoint: se non è nel catalogo, non esiste.
- **Qualità delle spec:** il catalogo è utile quanto le OpenAPI. `summary`, `description`, esempi e ruoli (`x-roles`) ben scritti migliorano subito le risposte degli agent.
