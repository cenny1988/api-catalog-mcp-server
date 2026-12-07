"""MCP server: catalogo API Gateway (domini, API, autorizzazioni, integration)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import yaml
from mcp.server.fastmcp import FastMCP

from .catalog import Catalog

REPO_PATH = os.environ.get("API_REPO_PATH", str(Path(__file__).resolve().parents[2] / "sample-repo"))
DOMAINS_SUBDIR = os.environ.get("API_DOMAINS_SUBDIR", "")
RAW_MARKER = os.environ.get("API_RAW_MARKER", "raw")
# Le integration (URI backend, VPC link, ARN lambda) sono info interne: disattivabili.
EXPOSE_INTEGRATIONS = os.environ.get("API_EXPOSE_INTEGRATIONS", "true").lower() == "true"

catalog = Catalog(REPO_PATH, DOMAINS_SUBDIR, RAW_MARKER).load()

mcp = FastMCP(
    "apigw-catalog",
    instructions=(
        "Catalogo ufficiale delle API aziendali esposte su AWS API Gateway, organizzate per dominio. "
        "Flusso consigliato: search_apis (o list_domains -> list_apis) per trovare l'API, poi "
        "get_api_details per uso/parametri/risposte e get_api_authorization per ruoli, scope e authorizer. "
        "Usa find_apis_by_role per sapere a cosa ha accesso un ruolo. Non inventare API: se la ricerca "
        "non restituisce nulla, l'API non esiste nel catalogo."
    ),
)


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)  # mai su stdout con trasporto stdio


def _strip(d: dict) -> dict:
    if not EXPOSE_INTEGRATIONS:
        d.pop("integration", None)
    return d


# ------------------------------------------------------------------- tools
@mcp.tool()
def list_domains() -> list[dict]:
    """Elenca tutti i domini API (es. spaces, availability, auth, users, client, report)
    con titolo, versione, server e numero di operazioni."""
    return [d.info() for d in catalog.domains.values()]


@mcp.tool()
def list_apis(domain: str) -> dict:
    """Elenca tutte le operazioni (METHOD path) di un dominio con summary, ruoli e visibilita'."""
    d = catalog.get_domain(domain)
    return {**d.info(), "operations": [o.brief() for o in d.operations.values()]}


@mcp.tool()
def search_apis(query: str, domain: str | None = None, limit: int = 25) -> list[dict]:
    """Cerca API per parole chiave su path, operationId, summary, tag, descrizione.
    Tutti i termini devono comparire. Usalo per verificare se un'API esiste.
    Esempi: 'booking create', 'user roles', 'report export'."""
    return catalog.search(query, domain, limit)


@mcp.tool()
def get_api_details(domain: str, method: str, path: str) -> dict:
    """Dettaglio completo di un'operazione: descrizione, server, parametri, request body,
    risposte (schemi risolti), autorizzazione, integration backend ed estensioni custom.
    Il path accetta nomi diversi per i parametri ({id} ~ {spaceId})."""
    return _strip(catalog.find_operation(domain, method, path).details())


@mcp.tool()
def get_api_by_operation_id(operation_id: str) -> dict:
    """Dettaglio completo di un'operazione a partire dal suo operationId."""
    op = catalog.find_by_operation_id(operation_id)
    if not op:
        raise KeyError(f"operationId '{operation_id}' non trovato")
    return _strip(op.details())


@mcp.tool()
def get_api_authorization(domain: str, method: str, path: str) -> dict:
    """Regole di accesso di un'operazione: se e' pubblica, schemi di sicurezza alternativi (OR),
    scope OAuth/Cognito, ruoli ammessi, authorizer AWS (Cognito/Lambda/JWT/IAM),
    API key richiesta, resource policy."""
    op = catalog.find_operation(domain, method, path)
    return {"operation": op.key, "domain": op.domain, **op.authorization()}


@mcp.tool()
def find_apis_by_role(role: str, domain: str | None = None) -> list[dict]:
    """Elenca le operazioni accessibili a un ruolo/scope (match case-insensitive, anche parziale
    es. 'admin' trova 'spaces/admin')."""
    r = role.lower()
    return [o.brief() for o in catalog.all_operations(domain) if any(r in x.lower() for x in o.roles)]


@mcp.tool()
def list_roles(domain: str | None = None) -> dict[str, int]:
    """Elenca tutti i ruoli/scope presenti nel catalogo con il numero di operazioni associate."""
    counts: dict[str, int] = {}
    for o in catalog.all_operations(domain):
        for x in o.roles:
            counts[x] = counts.get(x, 0) + 1
    return dict(sorted(counts.items()))


@mcp.tool()
def governance_report(domain: str | None = None) -> dict:
    """Controlli di governance: operazioni senza autenticazione, senza descrizione/operationId,
    deprecate, presenti nel raw ma non documentate (shadow API) o documentate ma senza integration."""
    rep = {k: [] for k in ("public_no_auth", "missing_summary", "missing_operation_id",
                           "deprecated", "undocumented_in_public_spec", "missing_integration")}
    for o in catalog.all_operations(domain):
        k = f"{o.domain}: {o.key}"
        if o.authorization()["public"]:
            rep["public_no_auth"].append(k)
        if not o.summary:
            rep["missing_summary"].append(k)
        if not o.operation_id:
            rep["missing_operation_id"].append(k)
        if o.deprecated:
            rep["deprecated"].append(k)
        if o.raw and not o.public:
            rep["undocumented_in_public_spec"].append(k)
        if o.public and not o.integration():
            rep["missing_integration"].append(k)
    return {"summary": {k: len(v) for k, v in rep.items()}, "details": rep, "load_errors": catalog.errors}


@mcp.tool()
def reload_catalog() -> dict:
    """Ricarica il repo dal disco (dopo un git pull)."""
    catalog.load()
    return {"domains": list(catalog.domains), "errors": catalog.errors}


# --------------------------------------------------------------- resources
@mcp.resource("catalog://domains")
def domains_resource() -> str:
    """Indice dei domini in YAML."""
    return yaml.safe_dump([d.info() for d in catalog.domains.values()], sort_keys=False, allow_unicode=True)


@mcp.resource("openapi://{domain}")
def openapi_resource(domain: str) -> str:
    """Spec OpenAPI pubblica originale del dominio."""
    d = catalog.get_domain(domain)
    f = next((f for f in d.files if not f.is_raw), d.files[0])
    return f.path.read_text(encoding="utf-8")


# ----------------------------------------------------------------- prompts
@mcp.prompt()
def how_to_call(domain: str, method: str, path: str) -> str:
    """Prompt per generare istruzioni d'uso di un'API."""
    return (
        f"Usa get_api_details e get_api_authorization per {method.upper()} {path} nel dominio {domain}. "
        "Spiega: a cosa serve, come autenticarsi (token/scope/API key), ruoli ammessi, parametri, "
        "un esempio di richiesta curl e le possibili risposte d'errore."
    )


def main() -> None:
    _log(f"[apigw-catalog] repo={catalog.repo_path} domini={list(catalog.domains)} errori={len(catalog.errors)}")
    transport = os.environ.get("MCP_TRANSPORT", "stdio")
    if transport != "stdio":
        mcp.settings.host = os.environ.get("MCP_HOST", "0.0.0.0")
        mcp.settings.port = int(os.environ.get("MCP_PORT", "8000"))
    try:
        mcp.run(transport=transport)  # "stdio" | "streamable-http"
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
