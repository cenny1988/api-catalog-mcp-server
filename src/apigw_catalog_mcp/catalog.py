"""Caricamento e indicizzazione del repo API Gateway.

Struttura attesa (configurabile):

    <API_REPO_PATH>/
      spaces/
        openapi.yaml        # spec pubblica (documentazione)
        raw/openapi.yaml    # spec "raw" con estensioni x-amazon-apigateway-*
      availability/
        ...

Regole di discovery:
- ogni sottocartella diretta di API_REPO_PATH (o di API_REPO_PATH/API_DOMAINS_SUBDIR)
  e' un dominio;
- tutti i file .yaml/.yml (ricorsivi) con chiave `paths` sono spec OpenAPI;
- un file e' "raw" se il path contiene un marker (default: "raw") oppure se contiene
  estensioni `x-amazon-apigateway-*`. Le operazioni raw vengono fuse con quelle
  pubbliche per (path, method).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

HTTP_METHODS = {"get", "put", "post", "delete", "patch", "head", "options", "trace", "x-amazon-apigateway-any-method"}
ROLE_EXTENSION_KEYS = ("x-roles", "x-allowed-roles", "x-required-roles", "x-access-roles")
AWS_PREFIX = "x-amazon-apigateway"


def _contains_aws_ext(node: Any) -> bool:
    if isinstance(node, dict):
        return any(
            (isinstance(k, str) and k.startswith(AWS_PREFIX)) or _contains_aws_ext(v) for k, v in node.items()
        )
    if isinstance(node, list):
        return any(_contains_aws_ext(v) for v in node)
    return False


def resolve_refs(node: Any, root: dict, depth: int = 0, max_depth: int = 8) -> Any:
    """Risolve i $ref locali (#/components/...) con profondita' limitata."""
    if depth > max_depth:
        return node
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/"):
            target: Any = root
            for part in ref[2:].split("/"):
                part = part.replace("~1", "/").replace("~0", "~")
                target = target.get(part) if isinstance(target, dict) else None
                if target is None:
                    return node
            return resolve_refs(target, root, depth + 1, max_depth)
        return {k: resolve_refs(v, root, depth + 1, max_depth) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve_refs(v, root, depth + 1, max_depth) for v in node]
    return node


@dataclass
class SpecFile:
    path: Path
    is_raw: bool
    doc: dict


@dataclass
class Operation:
    domain: str
    path: str
    method: str
    public: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)
    public_root: dict = field(default_factory=dict)
    raw_root: dict = field(default_factory=dict)
    path_level_params: list = field(default_factory=list)

    # ---- campi derivati -------------------------------------------------
    @property
    def merged(self) -> dict:
        return {**self.raw, **self.public}

    @property
    def key(self) -> str:
        return f"{self.method.upper()} {self.path}"

    @property
    def summary(self) -> str:
        return self.merged.get("summary", "")

    @property
    def description(self) -> str:
        return self.merged.get("description", "")

    @property
    def operation_id(self) -> str | None:
        return self.merged.get("operationId")

    @property
    def tags(self) -> list[str]:
        return self.merged.get("tags", []) or []

    @property
    def deprecated(self) -> bool:
        return bool(self.merged.get("deprecated", False))

    def _security_requirements(self) -> list[dict]:
        for src, root in ((self.raw, self.raw_root), (self.public, self.public_root)):
            if "security" in src:
                return src["security"] or []
        for root in (self.raw_root, self.public_root):
            if "security" in root:
                return root["security"] or []
        return []

    def _scheme_def(self, name: str) -> dict:
        for root in (self.raw_root, self.public_root):
            sd = root.get("components", {}).get("securitySchemes", {}).get(name)
            if sd is None:
                sd = root.get("securityDefinitions", {}).get(name)  # swagger 2
            if sd:
                return sd
        return {}

    def authorization(self) -> dict:
        reqs = self._security_requirements()
        alternatives = []
        scopes_all: set[str] = set()
        api_key_required = False
        for req in reqs:  # OR tra requirement, AND dentro ciascuno
            schemes = []
            for name, scopes in (req or {}).items():
                sd = self._scheme_def(name)
                authz = sd.get(f"{AWS_PREFIX}-authorizer", {})
                if sd.get("type") == "apiKey" and not authz:
                    api_key_required = True
                scopes_all.update(scopes or [])
                schemes.append(
                    {
                        "scheme": name,
                        "type": sd.get("type"),
                        "in": sd.get("in"),
                        "header_name": sd.get("name"),
                        "description": sd.get("description"),
                        "scopes": scopes or [],
                        "aws_authorizer": (
                            {
                                "type": authz.get("type") or sd.get(f"{AWS_PREFIX}-authtype"),
                                "authorizer_uri": authz.get("authorizerUri"),
                                "provider_arns": authz.get("providerARNs"),
                                "identity_source": authz.get("identitySource"),
                                "ttl_seconds": authz.get("authorizerResultTtlInSeconds"),
                                "jwt_configuration": authz.get("jwtConfiguration"),
                            }
                            if authz or sd.get(f"{AWS_PREFIX}-authtype")
                            else None
                        ),
                        "flows": sd.get("flows"),
                    }
                )
            alternatives.append(schemes)

        roles = set(scopes_all)
        role_ext = {}
        for src in (self.public, self.raw, self.public_root, self.raw_root):
            for k in ROLE_EXTENSION_KEYS:
                if k in src:
                    vals = src[k] if isinstance(src[k], list) else [src[k]]
                    roles.update(map(str, vals))
                    role_ext[k] = src[k]

        return {
            "public": len(reqs) == 0 or any(not r for r in reqs),
            "alternatives": alternatives,
            "scopes": sorted(scopes_all),
            "roles": sorted(roles),
            "role_extensions": role_ext,
            "api_key_required": api_key_required
            or bool(self.raw.get(f"{AWS_PREFIX}-api-key-required")),
            "resource_policy": self.raw_root.get(f"{AWS_PREFIX}-policy"),
            "api_key_source": self.raw_root.get(f"{AWS_PREFIX}-api-key-source"),
        }

    @property
    def roles(self) -> list[str]:
        return self.authorization()["roles"]

    def integration(self) -> dict | None:
        integ = self.raw.get(f"{AWS_PREFIX}-integration") or self.public.get(f"{AWS_PREFIX}-integration")
        if not integ:
            return None
        return {
            "type": integ.get("type"),
            "uri": integ.get("uri"),
            "http_method": integ.get("httpMethod"),
            "connection_type": integ.get("connectionType"),
            "connection_id": integ.get("connectionId"),
            "integration_subtype": integ.get("integrationSubtype"),
            "payload_format_version": integ.get("payloadFormatVersion"),
            "timeout_ms": integ.get("timeoutInMillis"),
            "passthrough_behavior": integ.get("passthroughBehavior"),
            "request_parameters": integ.get("requestParameters"),
            "request_templates": integ.get("requestTemplates"),
            "responses": integ.get("responses"),
        }

    def extensions(self) -> dict:
        out = {}
        for src in (self.raw, self.public):
            for k, v in src.items():
                if k.startswith("x-") and not k.startswith(AWS_PREFIX) and k not in ROLE_EXTENSION_KEYS:
                    out[k] = v
        return out

    def usage(self) -> dict:
        root = self.public_root or self.raw_root
        params = resolve_refs(self.path_level_params + (self.merged.get("parameters") or []), root)
        body = resolve_refs(self.merged.get("requestBody"), root)
        responses = resolve_refs(self.merged.get("responses") or {}, root)
        servers = self.merged.get("servers") or root.get("servers") or []
        return {
            "servers": [s.get("url") for s in servers if isinstance(s, dict)],
            "parameters": params,
            "request_body": body,
            "responses": responses,
        }

    def brief(self) -> dict:
        auth = self.authorization()
        return {
            "domain": self.domain,
            "method": self.method.upper(),
            "path": self.path,
            "operationId": self.operation_id,
            "summary": self.summary,
            "tags": self.tags,
            "deprecated": self.deprecated,
            "public": auth["public"],
            "roles": auth["roles"],
        }

    def details(self) -> dict:
        return {
            **self.brief(),
            "description": self.description,
            "usage": self.usage(),
            "authorization": self.authorization(),
            "integration": self.integration(),
            "extensions": self.extensions(),
            "documented_in_public_spec": bool(self.public),
            "present_in_raw_spec": bool(self.raw),
        }


@dataclass
class Domain:
    name: str
    path: Path
    files: list[SpecFile] = field(default_factory=list)
    operations: dict[tuple[str, str], Operation] = field(default_factory=dict)

    def info(self) -> dict:
        pub = next((f for f in self.files if not f.is_raw), None)
        doc = (pub or (self.files[0] if self.files else None))
        info = doc.doc.get("info", {}) if doc else {}
        return {
            "domain": self.name,
            "title": info.get("title"),
            "version": info.get("version"),
            "description": info.get("description"),
            "servers": [s.get("url") for s in (doc.doc.get("servers") or [])] if doc else [],
            "operations_count": len(self.operations),
            "spec_files": [
                {"file": str(f.path.relative_to(self.path)), "kind": "raw" if f.is_raw else "public"}
                for f in self.files
            ],
        }


class Catalog:
    def __init__(self, repo_path: str | os.PathLike, domains_subdir: str = "", raw_marker: str = "raw"):
        self.repo_path = Path(repo_path).expanduser().resolve()
        self.domains_subdir = domains_subdir
        self.raw_marker = raw_marker.lower()
        self.domains: dict[str, Domain] = {}
        self.errors: list[str] = []

    # ------------------------------------------------------------------ load
    def load(self) -> "Catalog":
        self.domains.clear()
        self.errors.clear()
        base = self.repo_path / self.domains_subdir if self.domains_subdir else self.repo_path
        if not base.is_dir():
            raise FileNotFoundError(f"Cartella domini non trovata: {base}")
        for d in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")):
            dom = Domain(name=d.name, path=d)
            for f in sorted(list(d.rglob("*.yaml")) + list(d.rglob("*.yml"))):
                try:
                    doc = yaml.safe_load(f.read_text(encoding="utf-8"))
                except Exception as e:  # noqa: BLE001
                    self.errors.append(f"{f}: {e}")
                    continue
                if not isinstance(doc, dict) or "paths" not in doc:
                    continue
                rel = str(f.relative_to(d)).lower()
                is_raw = self.raw_marker in rel or _contains_aws_ext(doc)
                dom.files.append(SpecFile(f, is_raw, doc))
                self._index(dom, doc, is_raw)
            if dom.files:
                self.domains[dom.name] = dom
        return self

    def _index(self, dom: Domain, doc: dict, is_raw: bool) -> None:
        for p, item in (doc.get("paths") or {}).items():
            if not isinstance(item, dict):
                continue
            path_params = item.get("parameters") or []
            for m, op in item.items():
                if m.lower() not in HTTP_METHODS or not isinstance(op, dict):
                    continue
                method = "ANY" if m.lower() == "x-amazon-apigateway-any-method" else m.lower()
                key = (p, method)
                o = dom.operations.get(key) or Operation(domain=dom.name, path=p, method=method)
                if is_raw:
                    o.raw, o.raw_root = op, doc
                else:
                    o.public, o.public_root = op, doc
                    o.path_level_params = path_params
                if not o.path_level_params:
                    o.path_level_params = path_params
                dom.operations[key] = o

    # ----------------------------------------------------------------- query
    def all_operations(self, domain: str | None = None):
        doms = [self.get_domain(domain)] if domain else self.domains.values()
        for d in doms:
            yield from d.operations.values()

    def get_domain(self, name: str) -> Domain:
        d = self.domains.get(name) or next((v for k, v in self.domains.items() if k.lower() == name.lower()), None)
        if not d:
            raise KeyError(f"Dominio '{name}' non trovato. Disponibili: {', '.join(self.domains)}")
        return d

    def find_operation(self, domain: str, method: str, path: str) -> Operation:
        d = self.get_domain(domain)
        m = method.lower()
        op = d.operations.get((path, m))
        if op:
            return op
        # match tollerante su parametri di path ({id} vs {spaceId}) e trailing slash
        norm = lambda s: re.sub(r"\{[^}]+\}", "{}", s.rstrip("/"))  # noqa: E731
        for (p, mm), o in d.operations.items():
            if mm == m and norm(p) == norm(path):
                return o
        raise KeyError(f"Operazione {method.upper()} {path} non trovata nel dominio '{d.name}'")

    def find_by_operation_id(self, operation_id: str) -> Operation | None:
        return next((o for o in self.all_operations() if o.operation_id == operation_id), None)

    def search(self, query: str, domain: str | None = None, limit: int = 25) -> list[dict]:
        terms = [t for t in re.split(r"\s+", query.lower().strip()) if t]
        scored = []
        for o in self.all_operations(domain):
            fields = {
                "path": (o.path.lower(), 3),
                "opid": ((o.operation_id or "").lower(), 3),
                "summary": (o.summary.lower(), 2),
                "tags": (" ".join(o.tags).lower(), 2),
                "domain": (o.domain.lower(), 2),
                "desc": (o.description.lower(), 1),
                "method": (o.method.lower(), 1),
            }
            score = 0
            for t in terms:
                hit = [w for txt, w in fields.values() if t in txt]
                if not hit:
                    score = 0
                    break
                score += max(hit)
            if score:
                scored.append((score, o))
        scored.sort(key=lambda x: (-x[0], x[1].domain, x[1].path))
        return [o.brief() for _, o in scored[:limit]]
