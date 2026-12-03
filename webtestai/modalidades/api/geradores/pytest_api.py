"""Plano de API -> pytest com httpx (test_api.py)."""
import json
from pathlib import Path

from nucleo.segredos import ENV_SEGREDO_API
from modalidades.api.geradores.comum import SEGREDO_API, cabecalhos_fixos, descricao, nomes_de_teste, requisicao

I = "    "
FONTES = "DADOS, v, AUTH"


def _py(s) -> str:
    return json.dumps(str(s), ensure_ascii=False)          # literal Python seguro


def _passo(p: dict, ops: dict, escopo: dict) -> list:
    a = p["acao"]
    if a == "requisitar":
        r = requisicao(p, ops, escopo)
        args = [_py(r["metodo"]), f"caminho({_py(r['url'])}, {FONTES})"]
        if r["corpo"] is not None:
            args.append(f"json=json_preenchido({_py(r['corpo'])}, {FONTES})")
        if r["consulta"]:
            args.append(f"params=json_preenchido({_py(r['consulta'])}, {FONTES})")
        if r["cabecalhos"]:
            args.append(f"headers={{**h, **json_preenchido({_py(r['cabecalhos'])}, {FONTES})}}")
        else:
            args.append("headers=h")
        return [f"# {descricao(p, ops)}", f"r = api.request({', '.join(args)})"]
    if a == "autenticar":
        return [f'h["Authorization"] = "Bearer " + str(v[{_py(p["variavel"])}])']
    if a == "guardar_como":
        return [f"v[{_py(p['variavel'])}] = campo(r, {_py(p['campo'])})"]
    if a == "verificar_status":
        return [f"verificar_status(r, {int(p['valor'])})"]
    if a == "verificar_campo":
        return [f"verificar_campo(r, {_py(p['campo'])}, preencher({_py(p.get('valor', ''))}, {FONTES}))"]
    if a == "verificar_header":
        return [f"verificar_header(r, {_py(p['campo'])}, preencher({_py(p.get('valor', ''))}, {FONTES}))"]
    if a == "verificar_schema":
        return [f"verificar_schema(r, {_py(p['operacao'])})"]
    if a == "verificar_tempo":
        return [f"verificar_tempo(r, {int(p['valor'])})"]
    return []


def build_pytest(plano: dict, api: dict, escopo: dict, path: Path):
    ops = {o["uid"]: o for o in api["operacoes"]}
    auth = escopo.get("autenticacao") or {}
    base = (escopo.get("url") or api.get("base_url") or "").rstrip("/")
    massa = {k.upper(): v for k, v in (escopo.get("massa_de_dados") or {}).items()}
    fixos = cabecalhos_fixos(escopo)
    L = ['"""',
         "Testes de API gerados pelo Web Testaí a partir de plano.json.",
         f"API: {api.get('titulo') or '-'} ({api.get('formato', '')}).",
         f"Rodar por fora: pytest {path.name} -v   (o segredo da autenticação vem de {ENV_SEGREDO_API})",
         '"""',
         "import os",
         "",
         "import httpx",
         "import pytest",
         "",
         "from apoio_api import (caminho, campo, json_preenchido, preencher, verificar_campo, verificar_header,",
         "                       verificar_schema, verificar_status, verificar_tempo)",
         "",
         f"BASE_URL = os.getenv(\"WEBTESTAI_API_URL\") or {_py(base)}",
         f"AUTH = {{{_py(SEGREDO_API)}: os.getenv({_py(ENV_SEGREDO_API)}, \"\")}}",
         "DADOS = " + (json.dumps(massa, ensure_ascii=False, indent=4) if massa else "{}"),
         "", "",
         "@pytest.fixture",
         "def api():"]
    cab = "{" + ", ".join(f"{_py(k)}: " + (f'"Bearer " + AUTH[{_py(SEGREDO_API)}]' if v.startswith("Bearer")
                                           else f"AUTH[{_py(SEGREDO_API)}]") for k, v in fixos.items()) + "}"
    extra = f", auth=({_py(auth.get('usuario', ''))}, AUTH[{_py(SEGREDO_API)}])" if auth.get("tipo") == "basic" else ""
    L += [f"{I}with httpx.Client(base_url=BASE_URL, headers={cab}{extra}, timeout=30, follow_redirects=True) as cliente:",
          f"{I}{I}yield cliente"]
    nomes = nomes_de_teste(plano)
    for c in plano["cenarios"]:
        L += ["", "", f"def {nomes[c['nome']]}(api):",
              f"{I}{_py(c['nome'] + (' — ' + c['fluxo'] if c.get('fluxo') else ''))}",
              f"{I}v, h = {{}}, {{}}          # variáveis guardadas e cabeçalhos do cenário"]
        for p in c["passos"]:
            L += [I + linha for linha in _passo(p, ops, escopo)]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
