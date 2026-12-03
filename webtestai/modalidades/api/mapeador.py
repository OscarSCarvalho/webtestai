"""
Mapeador de API: lê o OpenAPI 3.x ou Swagger 2.0 (arquivo ou URL) e devolve as operações
num formato único. É o equivalente, para API, ao mapeamento de elementos da Web.

Cada operação recebe um uid (OP1, OP2...), que é a única forma de a IA citá-la no plano.
Referências ($ref) são resolvidas aqui, para os geradores e o validador não precisarem do arquivo.
"""
import copy
import json
from pathlib import Path
from urllib.parse import urlparse

import yaml

METODOS = ("get", "post", "put", "patch", "delete", "head", "options")
SEGUROS = {"GET", "HEAD", "OPTIONS"}           # não alteram dados


def carregar_spec(fonte: str) -> dict:
    """Arquivo (.json/.yaml) ou URL http(s)."""
    fonte = str(fonte or "").strip()
    if not fonte:
        raise ValueError("Informe o OpenAPI da API (arquivo ou URL), no campo 'openapi' do escopo.")
    if urlparse(fonte).scheme in ("http", "https"):
        import requests
        resp = requests.get(fonte, timeout=30)
        resp.raise_for_status()
        texto = resp.text
    else:
        p = Path(fonte)
        if not p.exists():
            raise FileNotFoundError(f"OpenAPI não encontrado: {p}")
        texto = p.read_text(encoding="utf-8")
    try:
        spec = json.loads(texto)
    except ValueError:
        spec = yaml.safe_load(texto)
    if not isinstance(spec, dict) or not (spec.get("openapi") or spec.get("swagger")):
        raise ValueError("O arquivo não parece um OpenAPI 3.x nem um Swagger 2.0 (falta o campo 'openapi' ou 'swagger').")
    return spec


def _resolver(no, raiz: dict, pilha=()):
    """Troca {"$ref": "#/..."} pelo conteúdo. Referência circular vira {"type": "object"}."""
    if isinstance(no, list):
        return [_resolver(x, raiz, pilha) for x in no]
    if not isinstance(no, dict):
        return no
    ref = no.get("$ref")
    if isinstance(ref, str):
        if not ref.startswith("#/") or ref in pilha or len(pilha) > 25:
            return {"type": "object"}
        alvo = raiz
        for parte in ref[2:].split("/"):
            alvo = alvo.get(parte.replace("~1", "/").replace("~0", "~"), {}) if isinstance(alvo, dict) else {}
        extra = {k: v for k, v in no.items() if k != "$ref"}
        return _resolver({**copy.deepcopy(alvo), **extra}, raiz, pilha + (ref,))
    return {k: _resolver(v, raiz, pilha) for k, v in no.items()}


def _schema_json(conteudo: dict):
    """OpenAPI 3: pega o schema de application/json (ou o primeiro que for JSON)."""
    if not isinstance(conteudo, dict):
        return None
    for tipo, corpo in conteudo.items():
        if "json" in tipo and isinstance(corpo, dict):
            return corpo.get("schema")
    return None


def _para_jsonschema(schema):
    """OpenAPI 3.0 usa 'nullable' e o Swagger 2 'x-nullable'; o JSON Schema usa type: [x, "null"].
    O resto já é compatível para validar as respostas."""
    if isinstance(schema, dict):
        out = {k: _para_jsonschema(v) for k, v in schema.items() if k not in ("x-nullable", "nullable")}
        if (schema.get("x-nullable") or schema.get("nullable") is True) and "type" in out:
            out["type"] = [out["type"], "null"] if isinstance(out["type"], str) else out["type"]
        return out
    if isinstance(schema, list):
        return [_para_jsonschema(x) for x in schema]
    return schema


def operacoes(spec: dict) -> list:
    """Lista de operações no formato único, na ordem do arquivo."""
    spec = _resolver(spec, spec)
    swagger2 = bool(spec.get("swagger"))
    out = []
    for caminho, item in (spec.get("paths") or {}).items():
        if not isinstance(item, dict):
            continue
        comuns = item.get("parameters") or []
        for metodo in METODOS:
            op = item.get(metodo)
            if not isinstance(op, dict):
                continue
            params, corpo = {}, None
            for p in comuns + (op.get("parameters") or []):
                if not isinstance(p, dict) or not p.get("name"):
                    continue
                if p.get("in") == "body":                                   # Swagger 2
                    corpo = {"obrigatorio": bool(p.get("required")),
                             "schema": _para_jsonschema(p.get("schema") or {})}
                    continue
                if p.get("in") not in ("path", "query", "header"):
                    continue
                tipo = (p.get("schema") or {}).get("type") or p.get("type") or "string"
                params[(p["in"], p["name"])] = {"nome": p["name"], "em": p["in"], "tipo": tipo,
                                                "obrigatorio": bool(p.get("required")) or p.get("in") == "path"}
            if not swagger2 and isinstance(op.get("requestBody"), dict):
                rb = op["requestBody"]
                corpo = {"obrigatorio": bool(rb.get("required")), "schema": _para_jsonschema(_schema_json(rb.get("content")) or {})}
            respostas = {}
            for status, r in (op.get("responses") or {}).items():
                if not isinstance(r, dict):
                    continue
                schema = _para_jsonschema(r.get("schema") if swagger2 else _schema_json(r.get("content")))
                respostas[str(status)] = {"descricao": (r.get("description") or "")[:120], "schema": schema}
            out.append({
                "uid": f"OP{len(out) + 1}", "metodo": metodo.upper(), "caminho": caminho,
                "operation_id": op.get("operationId") or "", "resumo": (op.get("summary") or op.get("description") or "")[:160],
                "tags": op.get("tags") or [], "parametros": list(params.values()), "corpo": corpo,
                "respostas": respostas, "seguro": metodo.upper() in SEGUROS,
            })
    return out


def base_da_spec(spec: dict) -> str:
    """URL base declarada no arquivo (usada só se o escopo não informar a URL)."""
    if spec.get("swagger"):
        host = spec.get("host") or ""
        esquema = (spec.get("schemes") or ["https"])[0]
        return f"{esquema}://{host}{spec.get('basePath') or ''}" if host else ""
    servidores = spec.get("servers") or []
    return (servidores[0] or {}).get("url", "") if servidores else ""


def mapear(fonte: str, base_url: str = "") -> dict:
    """Inventário nativo da API (é o que vai para operacoes.json)."""
    spec = carregar_spec(fonte)
    info = spec.get("info") or {}
    return {"titulo": info.get("title") or "", "versao": info.get("version") or "",
            "formato": "Swagger 2.0" if spec.get("swagger") else f"OpenAPI {spec.get('openapi')}",
            "base_url": (base_url or base_da_spec(spec)).rstrip("/"), "fonte": str(fonte),
            "operacoes": operacoes(spec), "_spec": spec}     # _spec vai para openapi.json na pasta do teste


def resumo_schema(schema, nivel: int = 0) -> str:
    """{"type":"object","properties":{...}} -> '{id: integer, nome*: string}' (texto curto para a IA)."""
    if not isinstance(schema, dict) or nivel > 2:
        return "..."
    tipo = schema.get("type")
    if tipo == "array" or "items" in schema:
        return f"[{resumo_schema(schema.get('items') or {}, nivel + 1)}]"
    props = schema.get("properties")
    if isinstance(props, dict):
        req = set(schema.get("required") or [])
        partes = []
        for nome, sub in list(props.items())[:15]:
            sub = sub if isinstance(sub, dict) else {}
            desc = resumo_schema(sub, nivel + 1) if (sub.get("properties") or sub.get("items")) else sub.get("type", "any")
            if sub.get("enum"):
                desc += " (" + "|".join(map(str, sub["enum"][:6])) + ")"
            partes.append(f"{nome}{'*' if nome in req else ''}: {desc}")
        return "{" + ", ".join(partes) + "}"
    for chave in ("oneOf", "anyOf", "allOf"):
        if schema.get(chave):
            return resumo_schema(schema[chave][0], nivel + 1)
    return str(tipo or "any")
