"""Partes comuns aos geradores de API."""
import json
import re

from modalidades.web.geradores.comum import slug

FRAMEWORKS = {
    "robot":  {"nome": "Robot Framework", "arquivo": "api.robot"},
    "pytest": {"nome": "pytest",          "arquivo": "test_api.py"},
}
SEGREDO_API = "SEGREDO_API"          # placeholder da chave de API na consulta (vem da variável de ambiente)


def contratos(plano: dict, api: dict) -> dict:
    """{OP3: {"201": schema}} só das operações usadas no plano (vai para contratos.json)."""
    usadas = {p.get("operacao") for c in plano.get("cenarios", []) for p in c["passos"]}
    return {o["uid"]: {st: r["schema"] for st, r in o["respostas"].items()}
            for o in api["operacoes"] if o["uid"] in usadas}


def nomes_de_teste(plano: dict) -> dict:
    """Nome do cenário -> test_<slug> único (igual ao que nucleo/resultados.py espera)."""
    out, usados = {}, set()
    for c in plano.get("cenarios", []):
        base = f"test_{slug(c['nome'])}"
        nome, n = base, 2
        while nome in usados:
            nome, n = f"{base}_{n}", n + 1
        usados.add(nome)
        out[c["nome"]] = nome
    return out


def requisicao(p: dict, ops: dict, escopo: dict) -> dict:
    """Passo 'requisitar' -> pedaços prontos (texto JSON de corpo, consulta e cabeçalhos)."""
    op = ops[p["operacao"]]
    em = {x["nome"]: x["em"] for x in op["parametros"]}
    url = op["caminho"]
    consulta, cabecalhos = {}, {}
    for x in p.get("parametros", []):
        lugar = em.get(x["nome"], "query")         # não declarado no OpenAPI (incompleto): vai na URL
        if lugar == "path":
            url = url.replace("{" + x["nome"] + "}", x["valor"])
        elif lugar == "query":
            consulta[x["nome"]] = x["valor"]
        elif lugar == "header":
            cabecalhos[x["nome"]] = x["valor"]
    auth = escopo.get("autenticacao") or {}
    if auth.get("tipo") == "api_key" and (auth.get("onde") or "header") == "query" and auth.get("nome"):
        consulta[auth["nome"]] = "${" + SEGREDO_API + "}"
    corpo = None
    if p.get("corpo"):
        corpo = json.dumps(json.loads(p["corpo"]), ensure_ascii=False, separators=(",", ":"))
    compacto = lambda d: json.dumps(d, ensure_ascii=False, separators=(",", ":")) if d else None
    return {"metodo": op["metodo"], "url": url, "corpo": corpo, "consulta": compacto(consulta),
            "cabecalhos": compacto(cabecalhos), "op": op}


def cabecalhos_fixos(escopo: dict) -> dict:
    """Autenticação configurada no escopo que vai em todo pedido (o valor vem da variável de ambiente)."""
    auth = escopo.get("autenticacao") or {}
    tipo = auth.get("tipo")
    if tipo == "bearer":
        return {"Authorization": "Bearer {SEGREDO}"}
    if tipo == "api_key" and (auth.get("onde") or "header") == "header":
        return {auth.get("nome") or "X-API-Key": "{SEGREDO}"}
    return {}


def descricao(p: dict, ops: dict) -> str:
    """Comentário legível de cada passo (vai no código gerado)."""
    a = p["acao"]
    if a == "requisitar":
        op = ops[p["operacao"]]
        return f"{op['metodo']} {op['caminho']}" + (f" ({op['resumo'][:60]})" if op["resumo"] else "")
    return a


VALID_PY = re.compile(r"[^0-9a-zA-Z_]")
