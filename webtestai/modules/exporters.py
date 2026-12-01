"""
Exportadores — convertem o MESMO plano (plano.json) em outros frameworks.

  Robot Framework  → ai_generator.build_robot()            (scenarios.robot)
  Playwright       → build_playwright()  pytest + Python   (test_cenarios.py + conftest.py)
  Cypress          → build_cypress()     JavaScript        (cenarios.cy.js)

Todos usam final_steps(): navegação automática, abertura de aba/lista/submenu e
correções de "selecionar" já resolvidas. Os locators vêm do scraper (best_locator).
"""

import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.models import PageScrapeResult
from core import logger
from config.settings import BLOQUEAR_ANUNCIOS, AD_HOSTS
from modules.ai_generator import final_steps, used_uids

FRAMEWORKS = {
    "robot":      {"nome": "Robot Framework", "arquivo": "scenarios.robot"},
    "playwright": {"nome": "Playwright",      "arquivo": "test_cenarios.py"},
    "cypress":    {"nome": "Cypress",         "arquivo": "cenarios.cy.js"},
}

VAR_RE = re.compile(r"^\$\{([A-Za-z0-9_]+)\}$")


def slug(nome: str) -> str:
    """'Login Válido' -> 'login_valido' (nome de função de teste)."""
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s or "cenario"


def _massa_key(value: str):
    """'${EMAIL}' -> 'email' (ou None se for valor literal)."""
    m = VAR_RE.match(str(value or ""))
    return m.group(1).lower() if m else None


def _plan_steps(plan: dict, result: PageScrapeResult) -> dict:
    return {**plan, "cenarios": [{**c, "passos": final_steps(c["passos"], result)} for c in plan["cenarios"]]}


def _unique_names(plan: dict) -> list:
    seen, out = set(), []
    for c in plan["cenarios"]:
        n = slug(c["nome"])
        base, i = n, 2
        while n in seen:
            n, i = f"{base}_{i}", i + 1
        seen.add(n)
        out.append(n)
    return out


# ══════════════════════════════════════════════════════════════════════════════
# PLAYWRIGHT (Python + pytest)
# ══════════════════════════════════════════════════════════════════════════════

_CONFTEST = '''"""Gerado pelo WebTestAI — configuração dos testes Playwright (pytest)."""
import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright, expect

BROWSER = os.getenv("BROWSER", "chromium")
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
SLOWMO = int(os.getenv("SLOWMO", "0") or 0)   # pausa em ms entre ações (para acompanhar no navegador)
BLOQUEAR_ANUNCIOS = {bloquear}
AD_HOSTS = {ad_hosts}
SHOTS = Path(__file__).parent / "screenshots"

expect.set_options(timeout=10_000)


def _block_ads(route):
    host = urlparse(route.request.url).hostname or ""
    if any(host == h or host.endswith("." + h) for h in AD_HOSTS):
        return route.abort()
    return route.continue_()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)


@pytest.fixture
def page(request):
    with sync_playwright() as p:
        browser = getattr(p, BROWSER).launch(headless=HEADLESS, slow_mo=SLOWMO)
        context = browser.new_context(viewport={{"width": 1366, "height": 768}})
        if BLOQUEAR_ANUNCIOS:
            context.route("**/*", _block_ads)
        pg = context.new_page()
        pg.set_default_timeout(10_000)
        pg.goto(request.module.URL, wait_until="load")
        yield pg
        rep = getattr(request.node, "rep_call", None)
        if rep is not None and rep.failed:          # print da tela quando o teste falha
            SHOTS.mkdir(exist_ok=True)
            pg.screenshot(path=str(SHOTS / f"{{request.node.name}}.png"))
        browser.close()
'''


EMBED_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


def _py_ref(k: str, massa: dict):
    if k == "login_usuario":
        return 'LOGIN["usuario"]'
    if k == "login_senha":
        return 'LOGIN["senha"]'
    return f'DADOS["{k}"]' if k in massa else None


def _py_val(value, massa: dict) -> str:
    v = str(value or "")
    if not _massa_key(v) and EMBED_RE.search(v):        # "Hello ${NOME}" -> "Hello " + DADOS["nome"]
        parts, pos = [], 0
        for m in EMBED_RE.finditer(v):
            ref = _py_ref(m.group(1).lower(), massa)
            if ref is None:
                continue
            if m.start() > pos:
                parts.append(repr(v[pos:m.start()]))
            parts.append(ref)
            pos = m.end()
        if parts:
            if pos < len(v):
                parts.append(repr(v[pos:]))
            return "(" + " + ".join(parts) + ")"
    k = _massa_key(value)
    if k == "login_usuario":
        return 'LOGIN["usuario"]'
    if k == "login_senha":
        return 'LOGIN["senha"]'
    if k and k in massa:
        return f'DADOS["{k}"]'
    return repr(str(value or ""))


def _py_step(p: dict, result: PageScrapeResult, massa: dict) -> list:
    a = p["acao"]
    loc = f'L(page, "{p["elemento"]}")' if p.get("elemento") else None
    v = _py_val(p.get("valor", ""), massa)
    el = result.by_uid(p["elemento"]) if p.get("elemento") else None

    if a == "abrir":
        url = p["valor"] if p["valor"].startswith("http") else urljoin(result.url, p["valor"])
        return [f'page.goto({url!r}, wait_until="load")']
    if a == "login":                return ["fazer_login(page)"]
    if a in ("clicar", "_abrir_gatilho"): return [f"{loc}.click()"]
    if a in ("_hover", "passar_mouse"):  return [f"{loc}.hover()"]
    if a == "_clicar_texto":
        return [f"{loc}.click()", "page.locator('text=\"' + " + v + " + '\" >> visible=true').first.click()"]
    if a == "preencher":            return [f"{loc}.fill({v})"]
    if a == "selecionar":           return [f"{loc}.select_option(label={v})"]
    if a == "marcar":               return [f"{loc}.check()"]
    if a == "desmarcar":            return [f"{loc}.uncheck()"]
    if a == "pressionar":           return [f"page.keyboard.press({v})"]
    if a == "aceitar_alerta":
        if p.get("valor"):
            return [f'page.once("dialog", lambda d: d.accept({v}) if d.type == "prompt" else d.accept())']
        return ['page.once("dialog", lambda d: d.accept())']
    if a == "cancelar_alerta":      return ['page.once("dialog", lambda d: d.dismiss())']
    if a == "abrir_nova_aba":
        return ["with page.context.expect_page() as nova:",
                f"    {loc}.click()",
                "aba = nova.value",
                'aba.wait_for_load_state("load")',
                'assert aba.url != "about:blank"',
                "aba.close()"]
    if a == "verificar_visivel":    return [f"expect({loc}).to_be_visible()"]
    if a == "verificar_texto":      return [f'expect(page.locator("body")).to_contain_text({v})']
    if a == "verificar_valor":
        if el and el.tag == "select":
            return [f'expect({loc}.locator("option:checked")).to_have_text({v})']
        if el and el.tag in ("input", "textarea"):
            return [f"expect({loc}).to_have_value({v})"]
        return [f"expect({loc}).to_have_text({v})"]
    if a == "verificar_marcado":    return [f"expect({loc}).to_be_checked()"]
    if a == "verificar_desmarcado": return [f"expect({loc}).not_to_be_checked()"]
    if a == "verificar_url":        return [f"expect(page).to_have_url(re.compile(re.escape({v})))"]
    if a == "verificar_titulo":     return [f"expect(page).to_have_title(re.compile(re.escape({v})))"]
    raise ValueError(f"Ação desconhecida: {a}")


def build_playwright(plan: dict, result: PageScrapeResult, scope: dict, output_path: Path) -> str:
    """Gera test_cenarios.py (+ conftest.py na mesma pasta)."""
    logger.step(4, "Gerando testes Playwright (pytest) a partir do plano")
    plan = _plan_steps(plan, result)
    massa = scope["massa_de_dados"]
    names = _unique_names(plan)

    L = ['"""',
         "Gerado pelo WebTestAI a partir de plano.json — Playwright (Python + pytest)",
         f"Objetivo: {scope['objetivo'][:200]}",
         "Rodar: pytest test_cenarios.py -v",
         '"""',
         "import re",
         "from playwright.sync_api import expect",
         "",
         f"URL = {result.url!r}",
         f"DADOS = {json.dumps(massa, ensure_ascii=False, indent=4)}",
         ""]
    if result.login:
        from pprint import pformat
        login = {"url": result.login["url"], "usuario": str(scope["login"].get("usuario", "")),
                 "senha": str(scope["login"].get("senha", "")), "campo_usuario": result.login["usuario"],
                 "campo_senha": result.login["senha"], "botao": result.login.get("botao")}
        L += ["LOGIN = " + pformat(login, sort_dicts=False), ""]
    L.append("# Locators capturados pelo scraper (a IA não escreve locator)")
    L.append("LOC = {")
    for uid in used_uids(plan):
        e = result.by_uid(uid)
        desc = (e.label or e.text or e.placeholder or e.name or e.element_type or "").strip().replace("\n", " ")[:50]
        L.append(f"    {uid!r}: {e.best_locator()!r},  # {desc}")
    L += ["}", "",
          "",
          "def L(page, uid):",
          '    """Locator pelo uid. \'A >>> B\' = elemento B dentro do iframe A."""',
          '    *frames, alvo = LOC[uid].split(" >>> ")',
          "    ctx = page",
          "    for f in frames:",
          "        ctx = ctx.frame_locator(f)",
          "    return ctx.locator(alvo)",
          ""]
    if result.login:
        L += ["",
              "def fazer_login(page):",
              '    page.goto(LOGIN["url"], wait_until="load")',
              '    page.locator(LOGIN["campo_usuario"]).fill(LOGIN["usuario"])',
              '    page.locator(LOGIN["campo_senha"]).fill(LOGIN["senha"])',
              '    if LOGIN["botao"]:',
              '        page.locator("css=" + LOGIN["botao"]).click()',
              "    else:",
              '        page.locator(LOGIN["campo_senha"]).press("Enter")',
              '    page.locator(LOGIN["campo_senha"]).first.wait_for(state="hidden", timeout=20_000)  # login terminou',
              '    page.wait_for_load_state("load")',
              ""]
    for c, name in zip(plan["cenarios"], names):
        doc = f'{c["nome"]} — {c.get("fluxo", "")}'.replace('"', "'").replace("\\", "/")
        L += ["", f"def test_{name}(page):", f'    """{doc}"""']
        for p in c["passos"]:
            for line in _py_step(p, result, massa):
                L.append("    " + line)
    content = "\n".join(L) + "\n"
    output_path.write_text(content, encoding="utf-8")
    (output_path.parent / "conftest.py").write_text(
        _CONFTEST.format(bloquear=BLOQUEAR_ANUNCIOS, ad_hosts=repr(AD_HOSTS)), encoding="utf-8")
    logger.success(f"Arquivo gerado: {output_path.name} + conftest.py ({len(names)} testes)")
    return content


# ══════════════════════════════════════════════════════════════════════════════
# CYPRESS (JavaScript)
# ══════════════════════════════════════════════════════════════════════════════

_XPATH_TEXT = re.compile(r'^xpath=\(?//([a-zA-Z0-9*]+)\[normalize-space\(\)="(.*)"\]\)?(?:\[1\])?(?: >> visible=true)?(?: >> nth=0)?$')
_ROLE = re.compile(r'^role=(link|button)\[name="(.*)"\](?: >> visible=true)?(?: >> nth=0)?$')
_TEXT = re.compile(r'^text="(.*)"(?: >> visible=true)?(?: >> nth=0)?$')
_TEXT_IS = re.compile(r'^css=([a-zA-Z0-9*]+):text-is\("(.*)"\)(?: >> visible=true)?(?: >> nth=0)?$')


def _js(s) -> str:
    return json.dumps(str(s), ensure_ascii=False)


def _cy_target(sel: str, inside: bool) -> str:
    """Converte um locator do scraper num comando Cypress (cy.get / .find / .contains)."""
    get = ".find" if inside else "cy.get"
    con = ".contains" if inside else "cy.contains"
    if sel.startswith("id="):
        return f'{get}({_js("[id=" + json.dumps(sel[3:]) + "]")})'
    m = _TEXT_IS.match(sel)
    if m:   # texto visível exato
        tag = m.group(1) + ":visible"
        txt = m.group(2).replace('\\"', '"')
        padrao = _js("^\\s*" + re.escape(txt) + "\\s*$")
        return f"{con}({_js(tag)}, new RegExp({padrao}))"
    m = _ROLE.match(sel)
    if m:
        tags = "a:visible" if m.group(1) == "link" else \
            'button:visible, input[type="submit"]:visible, input[type="button"]:visible, [role="button"]:visible'
        nome = m.group(2).replace('\\"', '"')
        return f"{con}({_js(tags)}, {_js(nome)})"
    m = _XPATH_TEXT.match(sel)
    if m:
        tag = ("*" if m.group(1) == "*" else m.group(1)) + ":visible"
        txt = m.group(2).replace('\\"', '"')
        padrao = _js("^\\s*" + re.escape(txt) + "\\s*$")
        return f"{con}({_js(tag)}, new RegExp({padrao}))"
    m = _TEXT.match(sel)
    if m:
        return f"{con}({_js(m.group(1))})"
    if sel.startswith("css="):
        css = sel[4:]
        first = css.endswith(" >> nth=0")
        css = css.replace(" >> nth=0", "")
        return f"{get}({_js(css)})" + (".first()" if first else "")
    if sel.startswith("xpath="):   # raro: precisa do plugin @cypress/xpath
        return f"cy.xpath({_js(sel[6:])})"
    return f"{get}({_js(sel)})"


def _cy_loc(e) -> str:
    *frames, alvo = e.best_locator().split(" >>> ")
    if not frames:
        return _cy_target(alvo, inside=False)
    chain = ""
    for i, f in enumerate(frames):
        css = f[4:] if f.startswith("css=") else f
        chain += (f"cy.get({_js(css)})" if i == 0 else f".find({_js(css)})") + \
                 ".its('0.contentDocument.body').should('not.be.empty').then(cy.wrap)"
    return chain + _cy_target(alvo, inside=True)


def _cy_val(value, massa: dict) -> str:
    v = str(value or "")
    if not _massa_key(v) and EMBED_RE.search(v):        # "Hello ${NOME}" -> "Hello " + DADOS.nome
        parts, pos = [], 0
        for m in EMBED_RE.finditer(v):
            k = m.group(1).lower()
            ref = "LOGIN.usuario" if k == "login_usuario" else "LOGIN.senha" if k == "login_senha" \
                else (f"DADOS.{k}" if k in massa else None)
            if ref is None:
                continue
            if m.start() > pos:
                parts.append(_js(v[pos:m.start()]))
            parts.append(ref)
            pos = m.end()
        if parts:
            if pos < len(v):
                parts.append(_js(v[pos:]))
            return "(" + " + ".join(parts) + ")"
    k = _massa_key(value)
    if k == "login_usuario":
        return "LOGIN.usuario"
    if k == "login_senha":
        return "LOGIN.senha"
    if k and k in massa:
        return f"DADOS.{k}"
    return _js(value or "")


_KEYS = {"enter": "{enter}", "escape": "{esc}", "esc": "{esc}", "backspace": "{backspace}",
         "arrowdown": "{downArrow}", "arrowup": "{upArrow}"}


def _cy_step(p: dict, result: PageScrapeResult, massa: dict) -> list:
    a = p["acao"]
    el = result.by_uid(p["elemento"]) if p.get("elemento") else None
    loc = _cy_loc(el) if el else None
    v = _cy_val(p.get("valor", ""), massa)
    force = "{ force: true }" if el is not None and el.abre_com and el.abre_modo != "clique" else ""

    if a == "abrir":
        url = p["valor"] if p["valor"].startswith("http") else urljoin(result.url, p["valor"])
        return [f"cy.visit({_js(url)})"]
    if a == "login":                return ["login()"]
    if a in ("clicar", "_abrir_gatilho"): return [f"{loc}.click({force})"]
    if a in ("_hover", "passar_mouse"):  return [f"{loc}.trigger('mouseover')"]
    if a == "_clicar_texto":        return [f"{loc}.click()", f"cy.contains({v}).click()"]
    if a == "preencher":
        if not p.get("valor"):
            return [f"{loc}.clear()"]
        return [f"{loc}.clear().type({v}, {{ parseSpecialCharSequences: false }})"]
    if a == "selecionar":           return [f"{loc}.select({v})"]
    if a == "marcar":               return [f"{loc}.check({force})"]
    if a == "desmarcar":            return [f"{loc}.uncheck({force})"]
    if a == "pressionar":
        key = _KEYS.get(str(p.get("valor", "")).lower())
        return [f"cy.focused().type({_js(key)})"] if key else [f"// tecla {p.get('valor')} não suportada pelo Cypress"]
    if a == "aceitar_alerta":
        out = ["cy.on('window:alert', () => true)", "cy.on('window:confirm', () => true)"]
        if p.get("valor"):
            out.append(f"cy.window().then((w) => cy.stub(w, 'prompt').returns({v}))")
        return out
    if a == "cancelar_alerta":
        return ["cy.on('window:confirm', () => false)", "cy.window().then((w) => cy.stub(w, 'prompt').returns(null))"]
    if a == "abrir_nova_aba":       # Cypress não controla abas: abre o link na mesma aba e volta
        return [f"{loc}.invoke('removeAttr', 'target').click()",
                "cy.url().should('not.eq', 'about:blank')",
                "cy.go('back')"]
    if a == "verificar_visivel":    return [f"{loc}.should('be.visible')"]
    if a == "verificar_texto":      return [f"cy.get('body').should('contain.text', {v})"]
    if a == "verificar_valor":
        if el and el.tag == "select":
            return [f"{loc}.find('option:selected').invoke('text').invoke('trim').should('eq', {v})"]
        if el and el.tag in ("input", "textarea"):
            return [f"{loc}.should('have.value', {v})"]
        return [f"{loc}.invoke('text').invoke('trim').should('eq', {v})"]
    if a == "verificar_marcado":    return [f"{loc}.should('be.checked')"]
    if a == "verificar_desmarcado": return [f"{loc}.should('not.be.checked')"]
    if a == "verificar_url":        return [f"cy.url().should('include', {v})"]
    if a == "verificar_titulo":     return [f"cy.title().should('include', {v})"]
    raise ValueError(f"Ação desconhecida: {a}")


def build_cypress(plan: dict, result: PageScrapeResult, scope: dict, output_path: Path) -> str:
    """Gera cenarios.cy.js (sem plugins: iframes e alertas resolvidos com recursos nativos)."""
    logger.step(4, "Gerando testes Cypress a partir do plano")
    plan = _plan_steps(plan, result)
    massa = scope["massa_de_dados"]
    hosts = "|".join(re.escape(h) for h in AD_HOSTS)

    L = ["// Gerado pelo WebTestAI a partir de plano.json — Cypress",
         f"// Objetivo: {scope['objetivo'][:200]}",
         "// Rodar: npx cypress run --spec cypress/e2e/cenarios.cy.js",
         "",
         f"const URL = {_js(result.url)}",
         f"const DADOS = {json.dumps(massa, ensure_ascii=False, indent=2)}"]
    if result.login:
        L.append(f"const LOGIN = {json.dumps({'url': result.login['url'], 'usuario': str(scope['login'].get('usuario', '')), 'senha': str(scope['login'].get('senha', ''))}, ensure_ascii=False, indent=2)}")
        user_loc = _cy_target(result.login["usuario"], inside=False)
        pass_loc = _cy_target(result.login["senha"], inside=False)
        L += ["",
              "function login() {",
              "  cy.visit(LOGIN.url)",
              f"  {user_loc}.clear().type(LOGIN.usuario, {{ log: false }})",
              f"  {pass_loc}.clear().type(LOGIN.senha + '{{enter}}', {{ log: false }})",
              f"  cy.get({_js(result.login['senha'][4:] if result.login['senha'].startswith('css=') else result.login['senha'])}, {{ timeout: 20000 }}).should('not.exist')  // login terminou",
              "}"]
    L += ["",
          "// Pausa entre ações para acompanhar no navegador (cypress run --env SLOWMO=800)",
          "const SLOWMO = Number(Cypress.env('SLOWMO') || 0)",
          "if (SLOWMO) {",
          "  for (const cmd of ['visit', 'click', 'type', 'clear', 'check', 'uncheck', 'select', 'trigger']) {",
          "    Cypress.Commands.overwrite(cmd, (original, ...args) => {",
          "      const res = original(...args)",
          "      return new Promise((resolve) => setTimeout(() => resolve(res), SLOWMO))",
          "    })",
          "  }",
          "}",
          "",
          "// Erros de JavaScript do próprio site não devem derrubar o teste",
          "Cypress.on('uncaught:exception', () => false)",
          "",
          f"describe({_js('WebTestAI — ' + (scope['objetivo'][:60] or 'cenários'))}, () => {{",
          "  beforeEach(() => {"]
    if BLOQUEAR_ANUNCIOS:
        L.append(f"    cy.intercept({{ hostname: /(^|\\.)({hosts})$/ }}, {{ statusCode: 204, body: '' }})  // bloqueia anúncios")
    L += ["    cy.viewport(1366, 768)", "    cy.visit(URL)", "  })"]
    for c in plan["cenarios"]:
        L += ["", f"  it({_js(c['nome'])}, () => {{", f"    // {c.get('fluxo', '')}"]
        for p in c["passos"]:
            for line in _cy_step(p, result, massa):
                L.append("    " + line)
        L.append("  })")
    L.append("})")
    content = "\n".join(L) + "\n"
    output_path.write_text(content, encoding="utf-8")
    logger.success(f"Arquivo gerado: {output_path.name} ({len(plan['cenarios'])} testes)")
    return content


def build_tests(framework: str, plan: dict, result: PageScrapeResult, scope: dict, out_dir: Path) -> Path:
    """Gera os testes no framework escolhido e devolve o caminho do arquivo principal."""
    from modules.ai_generator import build_robot
    path = out_dir / FRAMEWORKS[framework]["arquivo"]
    {"robot": build_robot, "playwright": build_playwright, "cypress": build_cypress}[framework](plan, result, scope, path)
    return path


def regenerate(run_dir: Path, framework: str) -> Path:
    """
    Gera os testes de outro framework para um teste já mapeado/planejado,
    a partir de elements.json + plano.json + escopo.yaml (sem chamar a IA nem o navegador).
    """
    from core.models import WebElement
    from core.scope import load_scope
    path = run_dir / FRAMEWORKS[framework]["arquivo"]
    if path.exists():
        return path
    data = json.loads((run_dir / "elements.json").read_text(encoding="utf-8"))
    fields = WebElement.__dataclass_fields__
    result = PageScrapeResult(
        url=data["url"], title=data["title"], pages=data.get("pages", []), login=data.get("login") or {},
        elements=[WebElement(**{k: v for k, v in e.items() if k in fields}) for e in data["elements"]])
    scope = load_scope(str(run_dir / "escopo.yaml"))
    plan = json.loads((run_dir / "plano.json").read_text(encoding="utf-8"))
    if not result.login and any(p.get("acao") == "login" for c in plan["cenarios"] for p in c["passos"]):
        raise RuntimeError("Este teste foi mapeado numa versão antiga, sem os dados de login. "
                           "Gere o plano de novo para trocar de framework.")
    return build_tests(framework, plan, result, scope, run_dir)
