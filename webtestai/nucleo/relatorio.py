"""
Relatório HTML do WebTestAI — igual para Robot Framework, Playwright e Cypress.

Gera relatorio.html na pasta do teste: placar, cenários (status, tempo, passos do plano,
mensagem de erro) e prints das falhas embutidos (o arquivo abre sozinho, dá para mandar
por e-mail). Os relatórios nativos do Robot (report.html / log.html) continuam existindo.
"""

import base64
import html
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # pasta webtestai/
from modalidades.web.geradores.comum import FRAMEWORKS, slug
from nucleo.resultados import read_results

ROBOT = """<svg width="44" height="44" viewBox="0 0 64 64" aria-hidden="true">
<line x1="32" y1="6" x2="32" y2="14" stroke="#16213A" stroke-width="3" stroke-linecap="round"/>
<circle cx="32" cy="6" r="4" fill="#F4A63A"/><rect x="6" y="26" width="6" height="14" rx="3" fill="#0F8B8D"/>
<rect x="52" y="26" width="6" height="14" rx="3" fill="#0F8B8D"/><rect x="11" y="14" width="42" height="38" rx="11" fill="#0F8B8D"/>
<rect x="17" y="21" width="30" height="17" rx="7" fill="#16213A"/><circle cx="25" cy="29.5" r="4" fill="#F4A63A"/>
<circle cx="39" cy="29.5" r="4" fill="#F4A63A"/><rect x="22" y="43" width="20" height="3.5" rx="1.75" fill="#fff" opacity=".85"/></svg>"""

CSS = """
*{box-sizing:border-box} body{margin:0;background:#F3F5F9;color:#16213A;font:15px/1.5 'IBM Plex Sans','Segoe UI',system-ui,sans-serif}
main{max-width:1000px;margin:0 auto;padding:32px 20px 60px}
header{display:flex;align-items:center;gap:14px}
h1{font:700 1.8rem/1.1 'Space Grotesk','Segoe UI',system-ui,sans-serif;margin:0}
.sub{color:#5B6683;font-size:.92rem}
.meta{margin:18px 0 6px;color:#5B6683;font-size:.9rem}
.meta b{color:#16213A;font-weight:600}
.score{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0 10px}
.score div{background:#fff;border:1px solid #DCE2EC;border-radius:12px;padding:14px 16px}
.score b{display:block;font:700 2rem/1.1 'Space Grotesk','Segoe UI',system-ui,sans-serif}
.score span{color:#5B6683;font-size:.85rem}
.ok b{color:#1F9D55}.ko b{color:#D64545}
.bar{height:8px;border-radius:6px;background:#D64545;overflow:hidden;margin-bottom:26px}
.bar i{display:block;height:100%;background:#1F9D55}
details{background:#fff;border:1px solid #DCE2EC;border-radius:12px;margin:10px 0;overflow:hidden}
summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:12px;padding:14px 16px}
summary::-webkit-details-marker{display:none}
summary .st{font-weight:600;font-size:.82rem;padding:2px 10px;border-radius:20px;flex:none}
.pass .st{background:#E3F5EA;color:#1F7A45}.fail .st{background:#FBE5E5;color:#B33434}
.fail{border-left:4px solid #D64545}.pass{border-left:4px solid #1F9D55}
summary .nome{font-weight:600;flex:1}
summary .t{color:#5B6683;font-size:.85rem}
.body{padding:0 16px 16px 16px;border-top:1px solid #EEF1F6}
.fluxo{color:#5B6683;font-size:.9rem;margin:12px 0 8px}
ol{margin:6px 0 10px;padding-left:22px} li{margin:2px 0}
code{font:13px 'IBM Plex Mono',Consolas,monospace;background:#F1F4F9;padding:1px 6px;border-radius:5px}
.erro{background:#FDF2F2;border:1px solid #F3C9C9;color:#7A1F1F;border-radius:8px;padding:10px 12px;
 font:13px/1.45 'IBM Plex Mono',Consolas,monospace;white-space:pre-wrap;word-break:break-word}
img{max-width:100%;border:1px solid #DCE2EC;border-radius:8px;margin-top:10px}
h2{font:600 1.15rem 'Space Grotesk','Segoe UI',system-ui,sans-serif;margin:30px 0 8px}
.nc{background:#FFF8E6;border:1px solid #F2DDA4;border-radius:10px;padding:10px 14px;margin:6px 0;font-size:.92rem}
footer{color:#8A94AD;font-size:.8rem;margin-top:30px}
@media(max-width:640px){.score{grid-template-columns:repeat(2,1fr)}}
@media print{body{background:#fff}details{break-inside:avoid}details:not([open]) .body{display:block}}
"""


def nome_framework(framework: str) -> str:
    from modalidades.api.geradores.comum import FRAMEWORKS as API
    from modalidades.mobile.geradores.comum import FRAMEWORKS as MOBILE
    return {**MOBILE, **API, **FRAMEWORKS}.get(framework, {"nome": framework})["nome"]


def _img(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="Print da falha: {html.escape(path.name)}">'


def _shots_for(nome: str, shots: list) -> list:
    """Prints que pertencem a um cenário (Playwright: test_<slug>.png; Cypress: '... -- Nome (failed).png')."""
    s = slug(nome)
    return [p for p in shots if s in slug(p.stem) or nome.lower() in p.stem.lower()]


ACAO_TXT = {"abrir": "abrir", "login": "fazer login", "clicar": "clicar em", "preencher": "preencher",
            "selecionar": "selecionar em", "marcar": "marcar", "desmarcar": "desmarcar", "pressionar": "pressionar",
            "passar_mouse": "passar o mouse em", "abrir_nova_aba": "abrir nova aba em",
            "aceitar_alerta": "aceitar o alerta", "cancelar_alerta": "cancelar o alerta",
            "verificar_visivel": "verificar que está visível", "verificar_texto": "verificar o texto",
            "verificar_valor": "verificar o valor de", "verificar_marcado": "verificar marcado",
            "verificar_desmarcado": "verificar desmarcado", "verificar_url": "verificar que a URL contém",
            "verificar_titulo": "verificar que o título contém",
            # API
            "requisitar": "requisitar", "autenticar": "autenticar com", "guardar_como": "guardar",
            "verificar_status": "verificar status", "verificar_campo": "verificar o campo",
            "verificar_header": "verificar o cabeçalho", "verificar_schema": "verificar o contrato (schema)",
            "verificar_tempo": "verificar tempo máximo (ms)",
            # Mobile
            "tocar": "tocar em", "voltar": "voltar", "rolar_ate": "rolar até",
            "verificar_sem_texto": "verificar que NÃO aparece", "verificar_tela": "verificar que abriu a tela"}


def _step_txt(p: dict, nomes: dict) -> str:
    acao = html.escape(ACAO_TXT.get(p.get("acao", ""), p.get("acao", "")))
    if p.get("acao") == "requisitar":                 # API: "requisitar POST /itens"
        return f"<code>{acao}</code> {html.escape(nomes.get(p.get('operacao', ''), p.get('operacao', '')))}"
    if p.get("acao") == "guardar_como":
        return f"<code>{acao}</code> {html.escape(p.get('campo', ''))} → ${{{html.escape(p.get('variavel', ''))}}}"
    if p.get("acao") in ("verificar_campo", "verificar_header"):
        return (f"<code>{acao}</code> {html.escape(p.get('campo', ''))}"
                + (f" = {html.escape(p['valor'])}" if p.get("valor") else ""))
    if p.get("acao") == "autenticar":
        return f"<code>{acao}</code> ${{{html.escape(p.get('variavel', ''))}}}"
    if p.get("acao") == "verificar_tela":
        return f"<code>{acao}</code> {html.escape(nomes.get(p.get('valor', ''), p.get('valor', '')))}"
    uid = p.get("elemento", "") or ""
    el = html.escape(f'"{nomes[uid]}"' if uid in nomes else uid)
    val = p.get("valor")
    return f"<code>{acao}</code> {el}" + (f" → {html.escape(str(val))}" if val not in (None, "") else "")


def build_report(run_dir: Path, framework: str) -> Path | None:
    """Gera run_dir/relatorio.html a partir dos resultados. Retorna o caminho (ou None sem resultados)."""
    run_dir = Path(run_dir)
    res = read_results(run_dir, framework)
    if not res:
        return None
    plan = {}
    if (run_dir / "plano.json").exists():
        plan = json.loads((run_dir / "plano.json").read_text(encoding="utf-8"))
    by_name = {c["nome"]: c for c in plan.get("cenarios", [])}
    nomes = {}                                    # E12 -> "Usuário" (nome legível do elemento)
    if (run_dir / "elements.json").exists():
        for e in json.loads((run_dir / "elements.json").read_text(encoding="utf-8")).get("elements", []):
            d = (e.get("label") or e.get("text") or e.get("placeholder") or e.get("aria_label")
                 or e.get("name") or e.get("tag") or "").strip().replace("\n", " ")
            nomes[e["uid"]] = d[:50]
    if (run_dir / "operacoes.json").exists():      # API: OP3 -> "POST /itens"
        for o in json.loads((run_dir / "operacoes.json").read_text(encoding="utf-8")).get("operacoes", []):
            nomes[o["uid"]] = f"{o['metodo']} {o['caminho']}"
    if (run_dir / "telas.json").exists():          # Mobile: M12 -> "Add to cart"; T3 -> "T3 (Login)"
        app = json.loads((run_dir / "telas.json").read_text(encoding="utf-8"))
        for e in app.get("elementos", []):
            nomes[e["uid"]] = (e.get("rotulo", "") + (f" de {e['item']}" if e.get("item") else ""))[:50]
        for t in app.get("telas", []):
            nomes[t["id"]] = f"{t['id']} ({t['titulo']})"
    scope_url, objetivo = "", ""
    if (run_dir / "escopo.yaml").exists():
        import yaml
        sc = yaml.safe_load((run_dir / "escopo.yaml").read_text(encoding="utf-8")) or {}
        scope_url, objetivo = sc.get("url", ""), sc.get("objetivo", "")

    shots = sorted(p for p in run_dir.rglob("*.png") if p.parent.name != "telas")   # telas/: prints do mapeamento
    used = set()
    ok = sum(r["passou"] for r in res)
    pct = round(100 * ok / len(res))
    total_t = round(sum(r["tempo"] for r in res), 1)

    cards = []
    for r in sorted(res, key=lambda r: r["passou"]):          # falhas primeiro
        c = by_name.get(r["nome"], {})
        cls = "pass" if r["passou"] else "fail"
        passos = "".join(f"<li>{_step_txt(p, nomes)}</li>" for p in c.get("passos", []))
        corpo = ""
        if c.get("fluxo"):
            corpo += f'<div class="fluxo">Fluxo do escopo: {html.escape(c["fluxo"])}</div>'
        if passos:
            corpo += f"<ol>{passos}</ol>"
        if not r["passou"]:
            corpo += f'<div class="erro">{html.escape(r["mensagem"] or "Falhou sem mensagem.")}</div>'
            for img in _shots_for(r["nome"], shots):
                used.add(img)
                corpo += _img(img)
        cards.append(
            f'<details class="{cls}"{" open" if not r["passou"] else ""}><summary>'
            f'<span class="st">{"Passou" if r["passou"] else "Falhou"}</span>'
            f'<span class="nome">{html.escape(r["nome"])}</span><span class="t">{r["tempo"]} s</span>'
            f'</summary><div class="body">{corpo or "<p>Sem detalhes.</p>"}</div></details>')

    sobras = [p for p in shots if p not in used and ok < len(res)]
    extra = ""
    if sobras:
        extra = "<h2>Outros prints</h2>" + "".join(_img(p) for p in sobras)
    contrato = ""
    if (run_dir / "schemathesis.log").exists():         # API: checagem extra de contrato (Schemathesis)
        linhas = (run_dir / "schemathesis.log").read_text(encoding="utf-8", errors="replace").splitlines()
        inicio = next((i for i, l in enumerate(linhas) if l.strip().startswith(("Failures:", "API Operations:"))), max(0, len(linhas) - 40))
        contrato = ("<h2>Checagem de contrato (Schemathesis)</h2>"
                    f'<pre class="erro" style="white-space:pre-wrap">{html.escape(chr(10).join(linhas[inicio:inicio + 60]))}</pre>')
    nc = "".join(f'<div class="nc"><b>Não coberto:</b> {html.escape(n["fluxo"])} — {html.escape(n["motivo"])}</div>'
                 for n in plan.get("nao_cobertos", []))
    if nc:
        nc = "<h2>Fluxos não cobertos pelo plano</h2>" + nc
    avisos = "".join(f'<div class="nc"><b>Aviso:</b> {html.escape(a)}</div>' for a in plan.get("avisos", []))
    if avisos:
        nc += "<h2>Avisos</h2>" + avisos

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relatório Web Testaí — {html.escape(run_dir.name)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;600&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>
<header>{ROBOT}<div><h1>Relatório de testes</h1><div class="sub">Web Testaí</div></div></header>
<div class="meta">
  <div>Sistema: <b>{html.escape(scope_url)}</b></div>
  {f'<div>Objetivo: {html.escape(objetivo)}</div>' if objetivo else ''}
  <div>Framework: <b>{nome_framework(framework)}</b></div>
  <div>Executado em {datetime.now().strftime("%d/%m/%Y às %H:%M")}, duração dos cenários: {total_t} s</div>
</div>
<section class="score">
  <div><b>{len(res)}</b><span>cenários</span></div>
  <div class="ok"><b>{ok}</b><span>passaram</span></div>
  <div class="ko"><b>{len(res) - ok}</b><span>falharam</span></div>
  <div><b>{pct}%</b><span>de sucesso</span></div>
</section>
<div class="bar"><i style="width:{pct}%"></i></div>
<h2>Cenários</h2>
{''.join(cards)}
{nc}
{contrato}
{extra}
<footer>Gerado pelo Web Testaí a partir de plano.json. Pasta: {html.escape(str(run_dir))}</footer>
</main></body></html>"""
    out = run_dir / "relatorio.html"
    out.write_text(doc, encoding="utf-8")
    return out
