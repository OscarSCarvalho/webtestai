"""
Cenários de regressão da Web.

Cada cenário tem:
  - site:   pasta em tests/regressao_web/sites/ servida por um servidor local
  - escopo: função (base_url) -> dict, o mesmo formato do escopo.yaml
  - plano:  função (resultado_do_mapeamento, base_url) -> dict, que faz o papel da IA
            (resposta fixa, para o teste não variar nem gastar chamadas)

Os planos são os mesmos usados para validar a ferramenta (todos passaram em Robot e Playwright).
"""


# ── Loja com login (site "loja") ─────────────────────────────────────────────
def escopo_loja(base):
    return {
        "url": f"{base}/index.html",
        "objetivo": "Loja de teste. Validar login e carrinho.",
        "fluxos": ["Login válido abre produtos", "Login inválido mostra erro",
                   "Adicionar produto muda contador para 1"],
        "fora_do_escopo": ["Rodapé"],
        "login": {"usuario": "oscar", "senha": "secret"},
        "paginas_extras": [f"{base}/carrinho.html"],
        "max_cenarios": 6,
    }


def plano_loja(result, base):
    uid = {e.label or e.text: e.uid for e in result.elements}
    return {"cenarios": [
        {"nome": "Login Valido Abre Produtos", "fluxo": "Login válido abre produtos", "tags": ["smoke"],
         "passos": [{"acao": "preencher", "elemento": uid["Usuário"], "valor": "oscar"},
                    {"acao": "preencher", "elemento": uid["Senha"], "valor": "secret"},
                    {"acao": "clicar", "elemento": uid["Entrar"]},
                    {"acao": "verificar_url", "valor": "produtos"}]},
        {"nome": "Login Invalido Mostra Erro", "fluxo": "Login inválido mostra erro", "tags": ["negativo"],
         "passos": [{"acao": "preencher", "elemento": uid["Usuário"], "valor": "oscar"},
                    {"acao": "preencher", "elemento": uid["Senha"], "valor": "errada"},
                    {"acao": "clicar", "elemento": uid["Entrar"]},
                    {"acao": "verificar_texto", "valor": "Usuário ou senha inválidos"}]},
        {"nome": "Adicionar Produto", "fluxo": "Adicionar produto muda contador para 1", "tags": ["funcional"],
         "passos": [{"acao": "login"}, {"acao": "clicar", "elemento": uid["Adicionar Mochila"]},
                    {"acao": "verificar_texto", "valor": "1"}]},
        # Cenário com elemento inexistente: o validador deve descartá-lo (vira "Não coberto")
        {"nome": "Cenario Inventado", "fluxo": "pagamento", "tags": ["funcional"],
         "passos": [{"acao": "clicar", "elemento": "E999"}, {"acao": "verificar_url", "valor": "pagamento"}]}],
        "nao_cobertos": []}


# ── Formulário de cadastro, menus e submenus (site "cadastro") ───────────────
def escopo_cadastro(base):
    return {"url": f"{base}/Register.html", "objetivo": "teste", "fluxos": ["x"]}


def plano_cadastro(result, base):
    def by(lbl, ph=None):
        return next(e.uid for e in result.elements
                    if (ph and e.placeholder == ph) or (not ph and (e.label == lbl or e.text == lbl)))
    fn, ln, em, ph, male = by(0, "First Name"), by(0, "Last Name"), by("Email address"), by("Phone"), by("Male")
    sub, ref = by("Submit"), by("Refresh")
    return {"cenarios": [
        {"nome": "Cadastro com campos obrigatorios", "fluxo": "válido", "tags": ["formulario"], "passos": [
            {"acao": "preencher", "elemento": fn, "valor": "${NOME}"},
            {"acao": "preencher", "elemento": ln, "valor": "${SOBRENOME}"},
            {"acao": "preencher", "elemento": by("Address"), "valor": "${ENDERECO}"},
            {"acao": "preencher", "elemento": em, "valor": "${EMAIL}"},
            {"acao": "preencher", "elemento": ph, "valor": "1194131316"},
            {"acao": "clicar", "elemento": male},
            {"acao": "clicar", "elemento": sub}, {"acao": "verificar_texto", "valor": "Enviado"}]},
        {"nome": "Cadastro com email invalido", "fluxo": "negativo", "tags": ["negativo"], "passos": [
            {"acao": "preencher", "elemento": fn, "valor": "Oscar"},
            {"acao": "preencher", "elemento": em, "valor": "email-invalido"},
            {"acao": "clicar", "elemento": sub}, {"acao": "verificar_url", "valor": "Register"},
            {"acao": "verificar_visivel", "elemento": sub}]},
        {"nome": "Marcar hobbies e data de nascimento", "fluxo": "hobbies", "tags": ["funcional"], "passos": [
            {"acao": "marcar", "elemento": by("Cricket")}, {"acao": "marcar", "elemento": by("Movies")},
            {"acao": "selecionar", "elemento": "E10", "valor": "January"},
            {"acao": "verificar_marcado", "elemento": by("Cricket")},
            {"acao": "verificar_marcado", "elemento": by("Movies")}]},
        {"nome": "Limpar campos com Refresh", "fluxo": "refresh", "tags": ["funcional"], "passos": [
            {"acao": "preencher", "elemento": fn, "valor": "Oscar"},
            {"acao": "preencher", "elemento": em, "valor": "${EMAIL}"},
            {"acao": "clicar", "elemento": ref}, {"acao": "verificar_valor", "elemento": fn, "valor": ""},
            {"acao": "verificar_valor", "elemento": em}]},
        {"nome": "Navegar para WebTable", "fluxo": "menu", "tags": ["navegacao"], "passos": [
            {"acao": "clicar", "elemento": by("WebTable")}, {"acao": "verificar_url", "valor": "WebTable.html"}]},
        {"nome": "Navegar para Windows via SwitchTo", "fluxo": "submenu", "tags": ["navegacao"], "passos": [
            {"acao": "clicar", "elemento": by("Windows")}, {"acao": "verificar_url", "valor": "Windows.html"}]}],
        "nao_cobertos": []}


# ── Componentes difíceis: combos, alertas, iframe (site "componentes") ───────
def escopo_componentes(base):
    return {"url": f"{base}/Register.html", "objetivo": "componentes dificeis", "fluxos": ["x"],
            "paginas_extras": [f"{base}/Alerts.html", f"{base}/Frames.html"], "max_cenarios": 10}


def plano_componentes(result, base):
    def by(txt=None, lbl=None, tag=None, page=None):
        for e in result.elements:
            if page and not e.page.endswith(page):
                continue
            if tag and e.tag != tag:
                continue
            if txt and not (e.text or "").strip().startswith(txt):
                continue
            if lbl and e.label != lbl:
                continue
            return e.uid
        raise KeyError((txt, lbl, tag, page))
    ok = next(e.uid for e in result.elements if e.tag == "button" and "alert box" in (e.text or ""))
    cf = by("click the button to display a confirm", tag="button")
    tb = by("click the button to demonstrate", tag="button")
    fr = by(tag="input", page="Frames.html")
    return {"cenarios": [
        {"nome": "Selecionar Skill Java", "fluxo": "skills", "tags": ["formulario"], "passos": [
            {"acao": "selecionar", "elemento": by(lbl="Skills"), "valor": "Java"},
            {"acao": "verificar_valor", "elemento": by(lbl="Skills"), "valor": "Java"}]},
        {"nome": "Escolher Pais India", "fluxo": "pais", "tags": ["formulario"], "passos": [
            {"acao": "clicar", "elemento": by("India")}, {"acao": "verificar_texto", "valor": "India"}]},
        {"nome": "Escolher Idioma English", "fluxo": "idioma", "tags": ["formulario"], "passos": [
            {"acao": "selecionar", "elemento": by(lbl="Languages"), "valor": "English"},
            {"acao": "verificar_texto", "valor": "English"}]},
        {"nome": "Alerta Com OK", "fluxo": "alert", "tags": ["funcional"], "passos": [
            {"acao": "abrir", "valor": f"{base}/Alerts.html"}, {"acao": "aceitar_alerta"},
            {"acao": "clicar", "elemento": ok}, {"acao": "verificar_url", "valor": "Alerts"}]},
        {"nome": "Alerta Com Texto", "fluxo": "prompt", "tags": ["funcional"], "passos": [
            {"acao": "abrir", "valor": f"{base}/Alerts.html"}, {"acao": "aceitar_alerta", "valor": "Oscar"},
            {"acao": "clicar", "elemento": tb}, {"acao": "verificar_texto", "valor": "Hello Oscar"}]},
        {"nome": "Confirm Cancelar", "fluxo": "confirm", "tags": ["funcional"], "passos": [
            {"acao": "abrir", "valor": f"{base}/Alerts.html"}, {"acao": "cancelar_alerta"},
            {"acao": "clicar", "elemento": cf}, {"acao": "verificar_texto", "valor": "You Pressed Cancel"}]},
        {"nome": "Digitar No Iframe", "fluxo": "iframe", "tags": ["funcional"], "passos": [
            {"acao": "preencher", "elemento": fr, "valor": "Oscar"},
            {"acao": "verificar_valor", "elemento": fr, "valor": "Oscar"}]}],
        "nao_cobertos": []}


# ── Iframe simples e aninhado (mesmo site "componentes") ─────────────────────
def plano_iframes(result, base):
    fr = [e for e in result.elements if e.page.endswith("Frames.html") and e.tag == "input"]
    single = next(e.uid for e in fr if e.frame == "css=#singleframe")
    nested = next(e.uid for e in fr if e.frame != "css=#singleframe")
    tab_single = next(e.uid for e in result.elements if (e.text or "").startswith("Single Iframe"))
    return {"cenarios": [
        {"nome": "Digitar no Single Iframe", "fluxo": "single", "tags": ["funcional"], "passos": [
            {"acao": "abrir", "valor": f"{base}/Frames.html"}, {"acao": "clicar", "elemento": tab_single},
            {"acao": "preencher", "elemento": single, "valor": "Oscar"},
            {"acao": "verificar_valor", "elemento": single, "valor": "Oscar"}]},
        {"nome": "Digitar no Iframe Aninhado", "fluxo": "nested", "tags": ["funcional"], "passos": [
            {"acao": "preencher", "elemento": nested, "valor": "Oscar"},
            {"acao": "verificar_valor", "elemento": nested, "valor": "Oscar"}]}],
        "nao_cobertos": []}


# ── Réplica do OrangeHRM: login lento, menu, cadastro, logout (site "rh") ────
def escopo_rh(base):
    return {"url": f"{base}/login.html", "objetivo": "RH", "fluxos": ["x"],
            "login": {"usuario": "Admin", "senha": "admin123"},
            "paginas_extras": [f"{base}/pim.html", f"{base}/addEmployee.html"]}


def plano_rh(result, base):
    def t(txt, tag=None):
        return next(e.uid for e in result.elements
                    if (e.text or "").strip() == txt and (not tag or e.tag == tag))

    def nm(n):
        return next(e.uid for e in result.elements if e.name == n)
    return {"cenarios": [
        {"nome": "Adicionar funcionario com sucesso", "fluxo": "add", "tags": ["formulario"], "passos": [
            {"acao": "login"}, {"acao": "clicar", "elemento": t("PIM")},
            {"acao": "clicar", "elemento": t("Add", "button")},
            {"acao": "preencher", "elemento": nm("firstName"), "valor": "Teste"},
            {"acao": "preencher", "elemento": nm("lastName"), "valor": "Automacao"},
            {"acao": "clicar", "elemento": t("Save", "button")},
            {"acao": "verificar_url", "valor": "viewPersonalDetails"}]},
        {"nome": "Adicionar funcionario sem First Name", "fluxo": "neg", "tags": ["negativo"], "passos": [
            {"acao": "login"}, {"acao": "clicar", "elemento": t("PIM")},
            {"acao": "clicar", "elemento": t("Add", "button")},
            {"acao": "clicar", "elemento": t("Save", "button")},
            {"acao": "verificar_texto", "valor": "Required"}]},
        {"nome": "Logout do sistema", "fluxo": "logout", "tags": ["smoke"], "passos": [
            {"acao": "login"}, {"acao": "clicar", "elemento": t("Logout")},
            {"acao": "verificar_url", "valor": "login"}]}],
        "nao_cobertos": []}


# nome -> (pasta do site, escopo, plano, quantos cenários devem sobrar após o validador)
CENARIOS = {
    "loja":        ("loja",        escopo_loja,        plano_loja,        3),
    "cadastro":    ("cadastro",    escopo_cadastro,    plano_cadastro,    6),
    "componentes": ("componentes", escopo_componentes, plano_componentes, 7),
    "iframes":     ("componentes", escopo_componentes, plano_iframes,     2),
    "rh":          ("rh",          escopo_rh,          plano_rh,          3),
}
