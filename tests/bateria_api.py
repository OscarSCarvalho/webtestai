"""
Estresse da modalidade API, camada 3: bateria com o Gemini DE VERDADE.

Para cada API (as locais do zoológico e algumas públicas), N rodadas de:
  Gemini planeja -> validador -> gera Robot e pytest -> roda os dois -> mede tudo.

Rode na raiz do repositório (precisa da GEMINI_API_KEY no webtestai/config/.env):

  python tests/bateria_api.py                    # tudo, 3 rodadas (uns 10 a 15 minutos)
  python tests/bateria_api.py --rodadas 1        # rápido
  python tests/bateria_api.py --so-locais        # sem as APIs públicas (sem internet)
  python tests/bateria_api.py --alvos pedidos,petstore
  python tests/bateria_api.py --simulado         # sem Gemini (planos fixos): testa a própria bateria

Saída: webtestai/reports/bateria_AAAAMMDD_HHMMSS/relatorio.html (+ resultados.json e uma pasta por rodada).
Cada falha vem classificada (IA, ferramenta, API ou rede) por regras simples: é um ponto de partida
para investigar, não um veredito. O plano_ia.json de cada rodada mostra o que a IA mandou.
"""
import argparse
import contextlib
import html
import io
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "tests"), str(RAIZ / "webtestai")]

import yaml  # noqa: E402

from regressao_api import zoo  # noqa: E402
from regressao_api import servidor_api  # noqa: E402
from regressao_api.cenarios import escopo_loja_api, plano_loja_api  # noqa: E402
from regressao_api.cenarios_zoo import CENARIOS_ZOO  # noqa: E402


# ══════════════════════════════════════════════════════════════════════════════
# Alvos
# ══════════════════════════════════════════════════════════════════════════════

def _loja_escopo(base):
    e = escopo_loja_api(base)
    e["openapi"] = f"{base}/openapi.json"
    e["fluxos"] = ["GET /saude responde 200 com status ok em até 2 segundos",
                   "Login com usuario oscar e senha secret devolve um token; com senha errada devolve 401",
                   "Com o token do login, criar item com o nome da massa e preço 10.5 (201), consultar pelo id "
                   "(200, mesmo nome), apagar (204) e consultar de novo (404)",
                   "Criar item sem token devolve 401", "Criar item sem o preço devolve 422",
                   "Buscar itens pelo nome devolve uma lista no formato do contrato"]
    return e


LOCAIS = {
    #  nome      (subir() -> (srv, base), sufixo da base, escopo(base), plano simulado(api, base))
    "loja":     (lambda: servidor_api.subir(), "", _loja_escopo, plano_loja_api),
    **{n: ((lambda a=a: zoo.subir(a)), "/v1" if a == "clientes" else "", e, p)
       for n, (a, e, p, _) in CENARIOS_ZOO.items()},
}

PUBLICAS = {
    "petstore": {
        "modalidade": "api", "url": "https://petstore3.swagger.io/api/v3",
        "openapi": "https://petstore3.swagger.io/api/v3/openapi.json",
        "objetivo": "Petstore (API pública de demonstração): cadastro e busca de pets.",
        "fluxos": ["Cadastrar um pet com nome Rex, status available e uma foto, e consultar pelo id devolvido",
                   "Buscar pets pelo status available devolve uma lista",
                   "Consultar um pet com id 999999999 que não existe devolve 404",
                   "Apagar o pet cadastrado"],
        "autenticacao": {"tipo": "api_key", "nome": "api_key", "onde": "header", "valor": "special-key"},
        "ambiente_de_teste": True, "max_cenarios": 6},
    "httpbin": {
        "modalidade": "api", "url": "https://httpbin.org", "openapi": "https://httpbin.org/spec.json",
        "objetivo": "httpbin (API pública que devolve o que recebe): conferir eco de parâmetros e status.",
        "fluxos": ["GET /get com o parâmetro nome=Oscar devolve 200 e o mesmo nome em args",
                   "POST /post com o JSON {cidade: Cotia} devolve 200 e o mesmo JSON em json",
                   "GET /status/418 devolve 418",
                   "GET /headers devolve os cabeçalhos enviados"],
        "ambiente_de_teste": True, "max_cenarios": 6},
    "fakerest": {
        "modalidade": "api", "url": "https://fakerestapi.azurewebsites.net",
        "openapi": "https://fakerestapi.azurewebsites.net/swagger/v1/swagger.json",
        "objetivo": "FakeRESTApi (pública): livros e autores.",
        "fluxos": ["Listar livros devolve 200 e uma lista", "Consultar o livro de id 1 devolve o id 1",
                   "Cadastrar um livro com título Teste e 100 páginas devolve 200",
                   "Consultar o autor de id 0 que não existe devolve 404"],
        "ambiente_de_teste": True, "max_cenarios": 6},
}


# ══════════════════════════════════════════════════════════════════════════════
# Uma rodada
# ══════════════════════════════════════════════════════════════════════════════

def parecido(a: str, b: str) -> bool:
    """O fluxo do cenário é o fluxo do escopo? A IA às vezes resume ou reescreve um pouco o texto."""
    import difflib
    na, nb = (re.sub(r"\W+", " ", x.lower()).strip() for x in (a, b))
    if not na or not nb:
        return False
    if na in nb or nb in na:
        return True
    pa, pb = set(na.split()), set(nb.split())
    return difflib.SequenceMatcher(None, na, nb).ratio() >= 0.6 or len(pa & pb) / max(1, min(len(pa), len(pb))) >= 0.7


def classificar(msg: str, divergiu: bool) -> str:
    m = msg or ""
    if divergiu:
        return "ferramenta: Robot e pytest deram resultados diferentes"
    if re.search(r"ConnectError|ConnectionError|Max retries|timed out|Timeout|Name or service|getaddrinfo|SSL", m):
        return "rede: API fora do ar ou bloqueada"
    if re.search(r"Status 5\d\d", m):
        return "API: erro do servidor (5xx)"
    if "fora do contrato" in m or "não está documentado" in m:
        return "API: resposta fora do contrato (ou contrato incompleto)"
    if re.search(r"Status \d+, esperado \d+", m):
        return "IA: esperou um status diferente"
    if "Campo '" in m or "Cabeçalho '" in m:
        return "IA: campo ou valor diferente do esperado"
    if "sem valor" in m:
        return "ferramenta: variável sem valor"
    if "levou" in m and "máximo" in m:
        return "API: lenta (tempo acima do pedido)"
    return "a conferir"


def rodada(nome: str, escopo: dict, pasta: Path, subir=None, sufixo="", plano_simulado=None) -> dict:
    """Gera o plano (Gemini ou simulado) e roda Robot e pytest. Devolve as medidas."""
    import main as m
    from ia import adaptador
    from nucleo.contratos import RespostaIA
    from modalidades.api.geradores import FRAMEWORKS, regenerate
    from modalidades.api.motor import execute_any
    from nucleo.resultados import read_results

    pasta.mkdir(parents=True, exist_ok=True)
    srv = None
    if subir:
        srv, base = subir()
        escopo = escopo(base)
        base_exec = base + sufixo
    else:
        base, base_exec = escopo["url"], escopo["url"]
    arq_escopo = pasta / "escopo_entrada.yaml"
    arq_escopo.write_text(yaml.safe_dump(escopo, allow_unicode=True), encoding="utf-8")
    medida = {"alvo": nome, "pasta": str(pasta), "erro": "", "pedidos": 0, "validos": 0, "descartados": [],
              "ia_nao_cobriu": [], "fluxos_sem_cenario": [], "frameworks": {}, "falhas": [], "tokens": 0}
    t0 = time.time()
    try:
        if plano_simulado:
            class Simulado:
                NOME = "simulado"
                disponivel = staticmethod(lambda: True)
                descricao = staticmethod(lambda: "simulado")
                planejar = staticmethod(lambda p: RespostaIA(plano=plano_simulado(p.inventario.fonte, base), provedor="sim"))
            adaptador.usar(Simulado)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            m.main(escopo=str(arq_escopo), no_report=True, so_plano=True, saida=str(pasta / "execucao"), framework="robot")
        (pasta / "planejamento.log").write_text(log.getvalue(), encoding="utf-8")
    except BaseException as exc:                     # SystemExit do main também
        medida["erro"] = f"planejamento: {type(exc).__name__}: {exc}"[:400]
    finally:
        adaptador.usar(None)
        if srv:
            srv.shutdown()
    d = pasta / "execucao"
    if not (d / "plano.json").exists():
        medida["erro"] = medida["erro"] or "o plano não foi gerado (veja planejamento.log)"
        return medida

    bruto = json.loads((d / "plano_ia.json").read_text(encoding="utf-8")) if (d / "plano_ia.json").exists() else {}
    plano = json.loads((d / "plano.json").read_text(encoding="utf-8"))
    medida["pedidos"] = len(bruto.get("cenarios") or []) if isinstance(bruto, dict) else 0
    medida["validos"] = len(plano["cenarios"])
    medida["avisos"] = plano.get("avisos", [])
    for n in plano["nao_cobertos"]:
        (medida["descartados"] if " descartado: " in n["motivo"] else medida["ia_nao_cobriu"]).append(n)
    cobertos = [c.get("fluxo", "") for c in plano["cenarios"]]
    medida["fluxos_sem_cenario"] = [f for f in escopo["fluxos"] if not any(parecido(f, c) for c in cobertos if c)]
    if (d / "uso_ia.json").exists():
        u = json.loads((d / "uso_ia.json").read_text(encoding="utf-8"))
        medida["tokens"] = int(u.get("tokens_entrada") or 0) + int(u.get("tokens_saida") or 0)
    if not plano["cenarios"]:
        return medida

    regenerate(d, "pytest")
    resultados = {}
    for fw in ("robot", "pytest"):
        srv = None
        if subir:                                     # estado limpo em cada framework
            srv, b = subir()
            os.environ["WEBTESTAI_API_URL"] = b + sufixo
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                execute_any(fw, d / FRAMEWORKS[fw]["arquivo"], d)
            res = read_results(d, fw)
            (d / f"execucao_{fw}.log").write_text((d / "execucao.log").read_text(encoding="utf-8"), encoding="utf-8")
        except Exception as exc:
            res = []
            medida["falhas"].append({"framework": fw, "cenario": "(execução)", "classe": "ferramenta: não rodou",
                                     "mensagem": f"{type(exc).__name__}: {exc}"[:300]})
        finally:
            os.environ.pop("WEBTESTAI_API_URL", None)
            if srv:
                srv.shutdown()
        resultados[fw] = {r["nome"]: r for r in res}
        medida["frameworks"][fw] = {"total": len(res), "passou": sum(r["passou"] for r in res)}
        if not res and medida["validos"]:
            medida["falhas"].append({"framework": fw, "cenario": "(todos)", "classe": "ferramenta: não rodou",
                                     "mensagem": "nenhum resultado (veja execucao_%s.log)" % fw})
    for fw, res in resultados.items():
        outro = resultados.get("pytest" if fw == "robot" else "robot", {})
        for nome_c, r in res.items():
            divergiu = nome_c in outro and outro[nome_c]["passou"] != r["passou"]
            if not r["passou"] or divergiu:
                medida["falhas"].append({"framework": fw, "cenario": nome_c, "mensagem": r["mensagem"][:300],
                                         "classe": classificar(r["mensagem"], divergiu)})
    medida["segundos"] = round(time.time() - t0, 1)
    medida["base"] = base_exec
    return medida


# ══════════════════════════════════════════════════════════════════════════════
# Relatório
# ══════════════════════════════════════════════════════════════════════════════

CSS = """body{font-family:'Segoe UI',system-ui,sans-serif;margin:24px auto;max-width:1150px;color:#16213A;padding:0 16px}
h1{margin:0 0 4px}h2{margin-top:30px;border-bottom:2px solid #E6EBF3;padding-bottom:4px}
table{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0}th,td{border:1px solid #DCE2EC;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#F3F5F9}.ok{color:#1F9D55;font-weight:600}.ko{color:#D64545;font-weight:600}.sub{color:#5B6683}
code{font-size:12px;background:#F3F5F9;padding:1px 4px;border-radius:4px}.cards{display:flex;gap:12px;flex-wrap:wrap}
.cards div{flex:1;min-width:150px;border:1px solid #DCE2EC;border-radius:10px;padding:10px 14px}.cards b{font-size:1.7rem;display:block}"""


def _pct(fw):
    return f"{fw['passou']}/{fw['total']}" if fw and fw["total"] else "-"


def relatorio(medidas: list, saida: Path, inicio: datetime, simulado: bool):
    alvos = sorted({m["alvo"] for m in medidas}, key=lambda a: [x["alvo"] for x in medidas].index(a))
    tot = {"pedidos": sum(m["pedidos"] for m in medidas), "validos": sum(m["validos"] for m in medidas),
           "desc": sum(len(m["descartados"]) for m in medidas), "tokens": sum(m["tokens"] for m in medidas)}
    execs = [(m, fw) for m in medidas for fw in m["frameworks"].values()]
    passou = sum(fw["passou"] for _, fw in execs)
    total = sum(fw["total"] for _, fw in execs)
    classes = Counter(f["classe"] for m in medidas for f in m["falhas"])
    motivos = Counter(re.sub(r"Cenário '.*?' descartado: ", "", d["motivo"]).split(" (passo")[0]
                      for m in medidas for d in m["descartados"])
    h = [f"<!DOCTYPE html><html lang='pt-BR'><meta charset='utf-8'><title>Bateria de API</title><style>{CSS}</style><body>",
         f"<h1>Bateria de testes de API</h1><div class='sub'>{inicio:%d/%m/%Y %H:%M} · "
         f"{'IA SIMULADA (planos fixos)' if simulado else 'Gemini de verdade'} · {len(medidas)} rodada(s) em {len(alvos)} API(s)</div>",
         "<div class='cards'>",
         f"<div><b>{passou}/{total}</b>cenários passaram (Robot + pytest)</div>",
         f"<div><b>{tot['validos']}/{tot['pedidos']}</b>cenários da IA aproveitados</div>",
         f"<div><b>{tot['desc']}</b>descartados pelo validador</div>",
         f"<div><b>{sum(classes.values())}</b>falhas na execução</div>",
         f"<div><b>{tot['tokens']:,}</b>tokens da IA</div></div>".replace(",", "."),
         "<h2>Por API e rodada</h2><table><tr><th>API</th><th>Rodada</th><th>IA mandou</th><th>Válidos</th>"
         "<th>Descartados</th><th>Avisos</th><th>IA não cobriu</th><th>Fluxos sem cenário</th><th>Robot</th><th>pytest</th>"
         "<th>Tokens</th><th>Erro</th></tr>"]
    for a in alvos:
        ms = [m for m in medidas if m["alvo"] == a]
        for i, m in enumerate(ms, 1):
            r, p = m["frameworks"].get("robot"), m["frameworks"].get("pytest")
            ok = lambda fw: "ok" if fw and fw["total"] and fw["passou"] == fw["total"] else "ko"
            h.append(f"<tr><td>{a}</td><td>{i}</td><td>{m['pedidos']}</td><td>{m['validos']}</td>"
                     f"<td>{len(m['descartados'])}</td><td>{len(m.get('avisos', []))}</td><td>{len(m['ia_nao_cobriu'])}</td><td>{len(m['fluxos_sem_cenario'])}</td>"
                     f"<td class='{ok(r)}'>{_pct(r)}</td><td class='{ok(p)}'>{_pct(p)}</td><td>{m['tokens']}</td>"
                     f"<td>{html.escape(m['erro'])}</td></tr>")
        if len(ms) > 1:
            vals = [m["validos"] for m in ms]
            h.append(f"<tr><td colspan='12' class='sub'>Variação entre rodadas em {a}: válidos de {min(vals)} a {max(vals)}</td></tr>")
    h.append("</table>")
    h.append("<h2>Falhas na execução, por tipo</h2><table><tr><th>Tipo (estimado)</th><th>Quantas</th></tr>")
    h += [f"<tr><td>{html.escape(c)}</td><td>{n}</td></tr>" for c, n in classes.most_common()] or ["<tr><td colspan=2>Nenhuma</td></tr>"]
    h.append("</table><h2>Motivos de descarte do validador</h2><table><tr><th>Motivo</th><th>Quantas</th></tr>")
    h += [f"<tr><td>{html.escape(c)}</td><td>{n}</td></tr>" for c, n in motivos.most_common()] or ["<tr><td colspan=2>Nenhum</td></tr>"]
    h.append("</table><h2>Avisos (o teste rodou, mas vale conferir)</h2><table><tr><th>API</th><th>Aviso</th></tr>")
    h += [f"<tr><td>{m['alvo']}</td><td>{html.escape(a)}</td></tr>" for m in medidas for a in m.get("avisos", [])] \
        or ["<tr><td colspan=2>Nenhum</td></tr>"]
    h.append("</table><h2>Detalhe das falhas</h2><table><tr><th>API</th><th>Framework</th><th>Cenário</th><th>Tipo</th><th>Mensagem</th><th>Pasta</th></tr>")
    for m in medidas:
        for f in m["falhas"]:
            h.append(f"<tr><td>{m['alvo']}</td><td>{f['framework']}</td><td>{html.escape(f['cenario'])}</td>"
                     f"<td>{html.escape(f['classe'])}</td><td><code>{html.escape(f['mensagem'])}</code></td>"
                     f"<td class='sub'>{html.escape(Path(m['pasta']).name)}</td></tr>")
    h.append("</table><h2>Fluxos do escopo que ficaram sem cenário</h2><table><tr><th>API</th><th>Rodada</th><th>Fluxo</th></tr>")
    for a in alvos:
        for i, m in enumerate([x for x in medidas if x["alvo"] == a], 1):
            for f in m["fluxos_sem_cenario"]:
                h.append(f"<tr><td>{a}</td><td>{i}</td><td>{html.escape(f)}</td></tr>")
    h.append("</table><p class='sub'>A classificação é por regras simples sobre a mensagem de erro. "
             "Para conferir, abra a pasta da rodada: plano_ia.json (o que a IA mandou), plano.json (o que sobrou), "
             "execucao_robot.log e execucao_pytest.log.</p></body></html>")
    (saida / "relatorio.html").write_text("\n".join(h), encoding="utf-8")
    (saida / "resultados.json").write_text(json.dumps(medidas, ensure_ascii=False, indent=1), encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser(description="Bateria de estresse dos testes de API com o Gemini real")
    ap.add_argument("--rodadas", type=int, default=3)
    ap.add_argument("--alvos", default="", help="nomes separados por vírgula: " + ", ".join([*LOCAIS, *PUBLICAS]))
    ap.add_argument("--so-locais", action="store_true", help="sem as APIs públicas")
    ap.add_argument("--simulado", action="store_true", help="sem Gemini: usa os planos fixos (só APIs locais)")
    ap.add_argument("--pausa", type=float, default=4.0, help="segundos entre chamadas à IA (limite do plano gratuito)")
    ap.add_argument("--saida", default="", help="pasta de saída (padrão: webtestai/reports/bateria_<data>)")
    a = ap.parse_args()

    from ia import adaptador
    if not a.simulado and not adaptador.disponivel():
        sys.exit("Sem GEMINI_API_KEY em webtestai/config/.env. Use --simulado para testar a bateria sem IA.")
    alvos = [x.strip() for x in a.alvos.split(",") if x.strip()] or \
        list(LOCAIS) + ([] if a.so_locais or a.simulado else list(PUBLICAS))
    inicio = datetime.now()
    saida = Path(a.saida) if a.saida else RAIZ / "webtestai" / "reports" / f"bateria_{inicio:%Y%m%d_%H%M%S}"
    saida.mkdir(parents=True, exist_ok=True)
    medidas, chamadas = [], 0
    for alvo in alvos:
        if alvo not in LOCAIS and alvo not in PUBLICAS:
            print(f"  ? alvo desconhecido: {alvo}")
            continue
        if a.simulado and alvo not in LOCAIS:
            continue
        for r in range(1, a.rodadas + 1):
            if chamadas and not a.simulado:
                time.sleep(a.pausa)
            chamadas += 1
            print(f"  {alvo:9s} rodada {r}/{a.rodadas} ...", end=" ", flush=True)
            pasta = saida / f"{alvo}_r{r}"
            if alvo in LOCAIS:
                subir, sufixo, escopo_fn, plano_fn = LOCAIS[alvo]
                m = rodada(alvo, escopo_fn, pasta, subir=subir, sufixo=sufixo,
                           plano_simulado=plano_fn if a.simulado else None)
            else:
                m = rodada(alvo, dict(PUBLICAS[alvo]), pasta)
            medidas.append(m)
            fws = " ".join(f"{fw} {_pct(v)}" for fw, v in m["frameworks"].items())
            print(m["erro"] or f"IA {m['pedidos']} -> válidos {m['validos']} | {fws}")
            relatorio(medidas, saida, inicio, a.simulado)       # atualiza a cada rodada
    print(f"\nRelatório: {saida / 'relatorio.html'}")


if __name__ == "__main__":
    main()
