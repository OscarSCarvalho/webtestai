"""
Gerador Playwright (Python + pytest) da modalidade Web: plano validado -> test_cenarios.py + conftest.py.
Movido de modules/exporters.py sem mudar o comportamento.
"""
import json
import re
from pathlib import Path
from urllib.parse import urljoin

from core.models import PageScrapeResult
from core import logger
from config.settings import BLOQUEAR_ANUNCIOS, AD_HOSTS
from modalidades.web.geradores.comum import VAR_RE, EMBED_RE, slug, _massa_key, _plan_steps, _unique_names
from modalidades.web.validador import final_steps, used_uids
from nucleo.segredos import ENV_SENHA_LOGIN, MARCA, tem_senha_login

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
    # Senha do login nunca vai escrita no teste: vem da variável de ambiente que o motor preenche
    sec = tem_senha_login(scope)      # mesmo sem tela de login achada: a senha não vai escrita no teste
    ler_senha = f'os.getenv("{ENV_SENHA_LOGIN}", "")'
    if sec:
        L.insert(5, "import os")
        if "senha" in massa:
            L[-2] = "DADOS = " + json.dumps({**massa, "senha": MARCA}, ensure_ascii=False, indent=4).replace(
                f'"senha": "{MARCA}"', f'"senha": {ler_senha}')
    if result.login:
        from pprint import pformat
        login = {"url": result.login["url"], "usuario": str(scope["login"].get("usuario", "")),
                 "senha": MARCA if sec else str(scope["login"].get("senha", "")), "campo_usuario": result.login["usuario"],
                 "campo_senha": result.login["senha"], "botao": result.login.get("botao")}
        L += ["LOGIN = " + pformat(login, sort_dicts=False).replace(f"'{MARCA}'", ler_senha), ""]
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
