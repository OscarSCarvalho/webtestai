"""
Gerador Cypress (JavaScript) da modalidade Web: plano validado -> cenarios.cy.js.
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
# CYPRESS (JavaScript)
# ══════════════════════════════════════════════════════════════════════════════

_XPATH_TEXT = re.compile(r'^xpath=\(?//([a-zA-Z0-9*]+)\[normalize-space\(\)="(.*)"\]\)?(?:\[1\])?(?: >> visible=true)?(?: >> nth=0)?$')
_ROLE = re.compile(r'^role=(link|button)\[name="(.*)"\](?: >> visible=true)?(?: >> nth=0)?$')
_TEXT = re.compile(r'^text="(.*)"(?: >> visible=true)?(?: >> nth=0)?$')
_TEXT_IS = re.compile(r'^css=([a-zA-Z0-9*]+):text-is\("(.*)"\)(?: >> visible=true)?(?: >> nth=0)?$')
_HAS_TEXT = re.compile(r'^css=([a-zA-Z0-9*]+):has\(> \*:text-is\("(.*)"\)\)(?: >> visible=true)?(?: >> nth=0)?$')


def _js(s) -> str:
    return json.dumps(str(s), ensure_ascii=False)


def _cy_target(sel: str, inside: bool) -> str:
    """Converte um locator do scraper num comando Cypress (cy.get / .find / .contains)."""
    get = ".find" if inside else "cy.get"
    con = ".contains" if inside else "cy.contains"
    if sel.startswith("id="):
        return f'{get}({_js("[id=" + json.dumps(sel[3:]) + "]")})'
    m = _HAS_TEXT.match(sel)
    if m:   # elemento com texto escondido dentro: no Cypress, o texto visível dele mesmo resolve
        sel = f'css={m.group(1)}:text-is("{m.group(2)}") >> visible=true >> nth=0'
    m = _TEXT_IS.match(sel)
    if m:   # texto visível exato (sem o texto escondido por CSS, como fazem Playwright e Robot)
        tag = m.group(1) + ":visible"
        txt = m.group(2).replace('\\"', '"')
        padrao = _js("^\\s*" + re.escape(txt) + "\\s*$")
        return f"{get}({_js(tag)}).filter((i, el) => new RegExp({padrao}).test(textoVisivel(el))).first()"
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
        return f"{get}({_js(tag)}).filter((i, el) => new RegExp({padrao}).test(textoVisivel(el))).first()"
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
    if a == "selecionar":           return [f"{loc}.select({v}, {{ force: true }})"]   # select2 esconde o <select>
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
    if a == "abrir_nova_aba":       # Cypress não controla abas: confere o link (ou o window.open) sem sair da página
        return ["cy.window().then((w) => { cy.stub(w, 'open').as('novaAba') })",
                f"{loc}.then(($el) => {{",
                "  const link = $el.closest('a')",
                "  if (link.length && link.attr('href')) {",
                "    expect(link.attr('href'), 'endereço da nova aba').to.not.match(/^\\s*(#|javascript:.*)?\\s*$/)",
                "  } else {",
                "    cy.wrap($el).click({ force: true })",
                "    cy.get('@novaAba').should('have.been.called')",
                "  }",
                "})"]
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
    # Senha do login nunca vai escrita no teste: vem da variável de ambiente que o motor preenche
    sec = tem_senha_login(scope)      # mesmo sem tela de login achada: a senha não vai escrita no teste
    ler_senha = f'Cypress.env("{ENV_SENHA_LOGIN}") || ""'
    if sec and "senha" in massa:
        L[-1] = "const DADOS = " + json.dumps({**massa, "senha": MARCA}, ensure_ascii=False, indent=2).replace(
            f'"senha": "{MARCA}"', f'"senha": {ler_senha}')
    if result.login:
        senha = MARCA if sec else str(scope['login'].get('senha', ''))
        L.append("const LOGIN = " + json.dumps({'url': result.login['url'], 'usuario': str(scope['login'].get('usuario', '')),
                                                'senha': senha}, ensure_ascii=False, indent=2).replace(
                                                    f'"senha": "{MARCA}"', f'"senha": {ler_senha}'))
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
          "// Texto que a pessoa vê: ignora partes escondidas por CSS (ex: contador oculto ao lado do nome)",
          "const textoVisivel = (el) => Array.from(el.childNodes).map((n) => {",
          "  if (n.nodeType === 3) return n.textContent",
          "  if (n.nodeType !== 1) return ''",
          "  const st = n.ownerDocument.defaultView.getComputedStyle(n)",
          "  return st.display === 'none' || st.visibility === 'hidden' ? '' : textoVisivel(n)",
          "}).join('')",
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
