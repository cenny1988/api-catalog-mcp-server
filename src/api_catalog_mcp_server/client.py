from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote, urlparse

import httpx

MAX_ERROR_DETAIL_LEN = 500


def _parse_allowed_hosts(raw: str | None) -> set[str] | None:
    if not raw:
        return None
    hosts = {h.strip().lower() for h in raw.split(",") if h.strip()}
    return hosts or None


def _validate_base_url(url: str, *, allowed_hosts: set[str] | None = None) -> str:
    clean = url.strip().rstrip("/")
    parsed = urlparse(clean)
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("CATALOG_SERVICE_URL non può contenere credenziali inline.")
    if not parsed.hostname:
        raise ValueError("CATALOG_SERVICE_URL deve includere un hostname valido.")
    if parsed.query or parsed.fragment:
        raise ValueError("CATALOG_SERVICE_URL non può contenere query string o fragment.")
    hostname = parsed.hostname.lower()
    if parsed.scheme == "https" and parsed.netloc:
        if allowed_hosts is not None and hostname not in {h.lower() for h in allowed_hosts}:
            raise ValueError(f"Host '{hostname}' non incluso in CATALOG_ALLOWED_HOSTS.")
        return clean
    if parsed.scheme == "http" and hostname in {"127.0.0.1", "localhost"}:
        return clean
    raise ValueError(
        "CATALOG_SERVICE_URL deve usare https:// (http:// ammesso solo per 127.0.0.1 o localhost)."
    )


def _safe_path_segment(value: str) -> str:
    if any(ord(ch) < 32 for ch in value):
        raise ValueError("Segmento di percorso non valido: caratteri di controllo non ammessi.")
    clean = value.strip()
    if not clean or clean in {".", ".."} or "/" in clean or "\\" in clean or "\0" in clean:
        raise ValueError(f"Segmento di percorso non valido: '{value}'.")
    return quote(clean, safe="")


class CatalogServiceClient:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        read_token: str | None = None,
        reload_token: str | None = None,
        allowed_hosts: set[str] | None = None,
        timeout_seconds: float = 15.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        raw_url = base_url if base_url is not None else os.environ.get("CATALOG_SERVICE_URL", "http://127.0.0.1:8003")
        resolved_hosts = (
            allowed_hosts
            if allowed_hosts is not None
            else _parse_allowed_hosts(os.environ.get("CATALOG_ALLOWED_HOSTS"))
        )
        self.base_url = _validate_base_url(raw_url, allowed_hosts=resolved_hosts)
        self.read_token = (
            read_token if read_token is not None else os.environ.get("CATALOG_READ_TOKEN", "")
        ).strip()
        self.reload_token = (
            reload_token if reload_token is not None else os.environ.get("CATALOG_RELOAD_TOKEN", "")
        ).strip()
        self.timeout_seconds = timeout_seconds
        self._owns_http_client = http_client is None
        self._http_client = http_client or httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=False,
        )

    def close(self) -> None:
        if self._owns_http_client:
            self._http_client.close()

    def __enter__(self) -> "CatalogServiceClient":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _headers(self, *, reload_op: bool = False, expect_text: bool = False) -> dict[str, str]:
        headers = {
            "Accept": "application/yaml, text/plain" if expect_text else "application/json",
        }
        token = self.reload_token if reload_op else self.read_token
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        reload_op: bool = False,
        expect_text: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        resp = self._http_client.request(
            method,
            url,
            params=clean_params,
            headers=self._headers(reload_op=reload_op, expect_text=expect_text),
            timeout=self.timeout_seconds,
            follow_redirects=False,
        )

        if resp.status_code >= 300:
            detail = self._extract_problem_detail(resp)[:MAX_ERROR_DETAIL_LEN]
            if resp.status_code == 404:
                raise KeyError(detail)
            raise RuntimeError(f"api-catalog-service HTTP {resp.status_code}: {detail}")

        if expect_text:
            return resp.text
        return resp.json()

    @staticmethod
    def _extract_problem_detail(resp: httpx.Response) -> str:
        try:
            body = resp.json()
            if isinstance(body, dict):
                return str(body.get("detail") or body.get("title") or resp.text)
        except Exception:
            pass
        return resp.text.strip() or f"HTTP {resp.status_code}"

    def list_domains(self) -> list[dict[str, Any]]:
        return self._request("GET", "/v1/domains")

    def list_apis(self, domain: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/domains/{_safe_path_segment(domain)}/apis")

    def search_apis(self, query: str, domain: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        return self._request("GET", "/v1/search", params={"query": query, "domain": domain, "limit": limit})

    def get_api_details(self, domain: str, method: str, path: str) -> dict[str, Any]:
        return self._request(
            "GET",
            "/v1/operations/details",
            params={"domain": domain, "method": method, "path": path},
        )

    def get_api_by_operation_id(self, operation_id: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/operations/by-id/{_safe_path_segment(operation_id)}")

    def get_api_authorization(self, domain: str, method: str, path: str) -> dict[str, Any]:
        return self._request(
            "GET",
            "/v1/operations/authorization",
            params={"domain": domain, "method": method, "path": path},
        )

    def find_apis_by_role(self, role: str, domain: str | None = None) -> list[dict[str, Any]]:
        return self._request("GET", "/v1/roles/apis", params={"role": role, "domain": domain})

    def list_roles(self, domain: str | None = None) -> dict[str, int]:
        return self._request("GET", "/v1/roles", params={"domain": domain})

    def governance_report(self, domain: str | None = None) -> dict[str, Any]:
        return self._request("GET", "/v1/governance", params={"domain": domain})

    def reload_catalog(self) -> dict[str, Any]:
        return self._request("POST", "/v1/reload", reload_op=True)

    def read_public_openapi_text(self, domain: str) -> str:
        return self._request(
            "GET",
            f"/v1/domains/{_safe_path_segment(domain)}/openapi",
            expect_text=True,
        )
