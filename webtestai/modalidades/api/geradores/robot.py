"""Plano de API -> Robot Framework com RequestsLibrary (api.robot)."""
from pathlib import Path

from nucleo.segredos import ENV_SEGREDO_API
from modalidades.api.geradores.comum import SEGREDO_API, cabecalhos_fixos, descricao, requisicao

SEP = "    "
KEYWORD_HTTP = {"GET": "GET On Session", "POST": "POST On Session", "PUT": "PUT On Session",
                "PATCH": "PATCH On Session", "DELETE": "DELETE On Session", "HEAD": "HEAD On Session",
                "OPTIONS": "OPTIONS On Session"}


def rf(texto) -> str:
    """Texto literal para uma célula do Robot: ${...} passa a ser trocado pelo apoio_api, não pelo Robot."""
    s = str(texto)
    if s == "":
        return "${EMPTY}"
    s = s.replace("\\", "\\\\")
    for marca in ("${", "@{", "&{", "%{"):
        s = s.replace(marca, "\\" + marca)
    s = s.replace("  ", " \\ ")
    if s.startswith("#") or s.startswith(" "):
        s = "\\" + s
    if s.endswith(" "):
        s = s[:-1] + "${SPACE}"
    return s


FONTES = "${DADOS}    ${V}    ${AUTH}"


def _passo(p: dict, ops: dict, escopo: dict) -> list:
    a = p["acao"]
    out = [f"# {descricao(p, ops)}"] if a == "requisitar" else []
    if a == "requisitar":
        r = requisicao(p, ops, escopo)
        out.append(f"${{url}}={SEP}Caminho{SEP}{rf(r['url'])}{SEP}{FONTES}")
        extras = []
        if r["corpo"] is not None:
            out.append(f"${{corpo}}={SEP}Json Preenchido{SEP}{rf(r['corpo'])}{SEP}{FONTES}")
            extras.append("json=${corpo}")
        if r["consulta"]:
            out.append(f"${{consulta}}={SEP}Json Preenchido{SEP}{rf(r['consulta'])}{SEP}{FONTES}")
            extras.append("params=${consulta}")
        if r["cabecalhos"]:
            out.append(f"${{extra}}={SEP}Json Preenchido{SEP}{rf(r['cabecalhos'])}{SEP}{FONTES}")
            out.append(f"${{cab}}={SEP}Evaluate{SEP}{{**$H, **$extra}}")
            extras.append("headers=${cab}")
        else:
            extras.append("headers=${H}")
        out.append(f"${{resp}}={SEP}{KEYWORD_HTTP[r['metodo']]}{SEP}api{SEP}${{url}}{SEP}"
                   + SEP.join(extras) + f"{SEP}expected_status=any")
    elif a == "autenticar":
        out.append(f"Set To Dictionary{SEP}${{H}}{SEP}Authorization=Bearer ${{V}}[{p['variavel']}]")
    elif a == "guardar_como":
        out.append(f"${{valor}}={SEP}Campo{SEP}${{resp}}{SEP}{rf(p['campo'])}")
        out.append(f"Set To Dictionary{SEP}${{V}}{SEP}{p['variavel']}=${{valor}}")
    elif a == "verificar_status":
        out.append(f"Verificar Status{SEP}${{resp}}{SEP}{p['valor']}")
    elif a == "verificar_campo":
        out.append(f"${{esperado}}={SEP}Preencher{SEP}{rf(p.get('valor', ''))}{SEP}{FONTES}")
        out.append(f"Verificar Campo{SEP}${{resp}}{SEP}{rf(p['campo'])}{SEP}${{esperado}}")
    elif a == "verificar_header":
        out.append(f"${{esperado}}={SEP}Preencher{SEP}{rf(p.get('valor', ''))}{SEP}{FONTES}")
        out.append(f"Verificar Header{SEP}${{resp}}{SEP}{rf(p['campo'])}{SEP}${{esperado}}")
    elif a == "verificar_schema":
        out.append(f"Verificar Schema{SEP}${{resp}}{SEP}{p['operacao']}")
    elif a == "verificar_tempo":
        out.append(f"Verificar Tempo{SEP}${{resp}}{SEP}{p['valor']}")
    return out


def build_robot(plano: dict, api: dict, escopo: dict, path: Path):
    ops = {o["uid"]: o for o in api["operacoes"]}
    auth = escopo.get("autenticacao") or {}
    base = (escopo.get("url") or api.get("base_url") or "").rstrip("/")
    L = ["*** Settings ***",
         "Documentation     Testes de API gerados pelo Web Testaí a partir de plano.json.",
         f"...               API: {api.get('titulo') or '-'} ({api.get('formato', '')}). "
         f"Rodar por fora: robot {path.name}",
         "Library           RequestsLibrary",
         "Library           Collections",
         "Library           apoio_api.py",
         "Suite Setup       Criar Sessao",
         "",
         "*** Variables ***",
         f"${{BASE_URL}}       %{{WEBTESTAI_API_URL={rf(base)}}}",
         f"${{SEGREDO}}        %{{{ENV_SEGREDO_API}=}}"]
    massa = escopo.get("massa_de_dados") or {}
    if massa:
        L.append("&{DADOS}          " + SEP.join(f"{k.upper()}={rf(v)}" for k, v in massa.items()))
    else:
        L.append("&{DADOS}")
    L += ["", "*** Keywords ***", "Criar Sessao",
          f"{SEP}[Documentation]    Sessão HTTP com a autenticação do escopo (o segredo vem de {ENV_SEGREDO_API})"]
    fixos = cabecalhos_fixos(escopo)
    L.append(f"{SEP}&{{cab}}={SEP}Create Dictionary"
             + "".join(f"{SEP}{rf(k)}={v.replace('{SEGREDO}', '${SEGREDO}')}" for k, v in fixos.items()))
    sessao = f"{SEP}Create Session{SEP}api{SEP}${{BASE_URL}}{SEP}headers=${{cab}}{SEP}disable_warnings=1"
    if auth.get("tipo") == "basic":
        L.append(f"{SEP}@{{basico}}={SEP}Create List{SEP}{rf(auth.get('usuario', ''))}{SEP}${{SEGREDO}}")
        sessao += f"{SEP}auth=${{basico}}"
    L.append(sessao)
    L.append(f"{SEP}&{{auth}}={SEP}Create Dictionary{SEP}{SEGREDO_API}=${{SEGREDO}}")
    L.append(f"{SEP}Set Suite Variable{SEP}${{AUTH}}{SEP}${{auth}}")
    L += ["", "*** Test Cases ***"]
    for c in plano["cenarios"]:
        L.append(c["nome"])
        if c.get("fluxo"):
            L.append(f"{SEP}[Documentation]    {rf(c['fluxo'])}")
        if c.get("tags"):
            L.append(f"{SEP}[Tags]    " + SEP.join(rf(t) for t in c["tags"]))
        L.append(f"{SEP}&{{V}}={SEP}Create Dictionary")
        L.append(f"{SEP}&{{H}}={SEP}Create Dictionary")
        for p in c["passos"]:
            L += [SEP + linha for linha in _passo(p, ops, escopo)]
        L.append("")
    path.write_text("\n".join(L).rstrip() + "\n", encoding="utf-8")
