"""
Plano Mobile -> pytest com Appium-Python-Client (test_mobile.py + conftest.py).
Os passos usam apoio_mobile.App (copiado para a pasta), que espera, rola e confere.
"""
import json
from pathlib import Path

from core import logger
from modalidades.mobile.tela import xq
from modalidades.mobile.validador import Mapa
from modalidades.mobile.geradores.comum import marcas, plano_pronto, uids_usados
from modalidades.web.geradores.comum import _unique_names
from modalidades.web.geradores.playwright import _py_val
from nucleo.segredos import ENV_SENHA_LOGIN, MARCA, tem_senha_login

CONFTEST = '''"""Gerado pelo WebTestAI — configuração dos testes Mobile (pytest + Appium)."""
import os
from pathlib import Path

import pytest

from apoio_mobile import App, abrir_driver

PAUSA = int(os.getenv("PAUSA_MS", "0") or 0)       # pausa em ms entre ações (para acompanhar no aparelho)
SHOTS = Path(__file__).parent / "screenshots"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)


@pytest.fixture(scope="module")
def driver(request):
    """Uma sessão do Appium para o arquivo todo (abrir leva ~20s)."""
    mod = request.module
    d = abrir_driver(mod.APPIUM, mod.CAPS)
    yield d
    d.quit()


@pytest.fixture
def app(request, driver):
    """A cada teste o app é limpo (sem login, carrinho vazio) e aberto de novo."""
    mod = request.module
    driver.execute_script("mobile: clearApp", {"appId": mod.PACOTE})
    driver.activate_app(mod.PACOTE)
    a = App(driver, mod.LOC, PAUSA)
    a.fechar_avisos()
    a.verificar_tela(mod.INICIO, "inicial", espera=30)
    yield a
    rep = getattr(request.node, "rep_call", None)
    if rep is not None and rep.failed:                  # print da tela quando o teste falha
        SHOTS.mkdir(exist_ok=True)
        try:
            driver.save_screenshot(str(SHOTS / f"{request.node.name}.png"))
        except Exception:
            pass
'''


def _doc(texto: str) -> str:
    """Texto seguro dentro de \"\"\"...\"\"\" (aspas no fim do fluxo fechavam a docstring antes da hora)."""
    return str(texto).replace('"', "'").replace("\\", "/")


def _passo(p: dict, massa: dict, marca: dict, nomes_telas: dict) -> str:
    a = p["acao"]
    uid = p.get("elemento")
    v = _py_val(p.get("valor", ""), massa)
    if a == "login":                return "fazer_login(app)"
    if a == "tocar":                return f'app.tocar("{uid}")'
    if a == "preencher":            return f'app.preencher("{uid}", {v})'
    if a == "marcar":               return f'app.marcar("{uid}", True)'
    if a == "desmarcar":            return f'app.marcar("{uid}", False)'
    if a == "voltar":               return "app.voltar()"
    if a == "rolar_ate":            return f"app.rolar_ate({v})"
    if a == "verificar_visivel":    return f'app.verificar_visivel("{uid}")'
    if a == "verificar_texto":      return f"app.verificar_texto({v})"
    if a == "verificar_sem_texto":  return f"app.verificar_sem_texto({v})"
    if a == "verificar_tela":
        return f'app.verificar_tela(MARCAS["{p["valor"]}"], {nomes_telas.get(p["valor"], p["valor"])!r})'
    if a == "verificar_valor":      return f'app.verificar_valor("{uid}", {v})'
    if a == "verificar_marcado":    return f'app.verificar_marcado("{uid}", True)'
    if a == "verificar_desmarcado": return f'app.verificar_marcado("{uid}", False)'
    raise ValueError(f"Ação desconhecida: {a}")


def build_pytest(plano: dict, app: dict, escopo: dict, path: Path) -> str:
    logger.step(4, "Gerando pytest a partir do plano (etapa 2: código, sem IA)")
    plano = plano_pronto(plano, app)
    els = {e["uid"]: e for e in app["elementos"]}
    usados = uids_usados(plano, app)
    marca = marcas(plano, app)
    inicio = Mapa(app).marca(app["telas"][0]["id"]) or {"by": "xpath", "valor": f"//*[@package={xq(app['pacote'])}]"}
    # título em uma linha só: vai para comentários (o texto de um diálogo pode ter quebra de linha)
    nomes_telas = {t["id"]: f"{t['id']} ({' '.join(t['titulo'].split())})" for t in app["telas"]}
    massa = dict(escopo["massa_de_dados"])
    caps = dict(app.get("capabilities") or {})
    appium = (escopo.get("aparelho") or {}).get("appium") or "http://127.0.0.1:4723"
    sec = tem_senha_login(escopo)
    ler_senha = f'os.getenv("{ENV_SENHA_LOGIN}", "")'

    dados = json.dumps({**massa, **({"senha": MARCA} if sec and "senha" in massa else {})},
                       ensure_ascii=False, indent=4).replace(f'"{MARCA}"', ler_senha)
    L = ['"""',
         "Gerado pelo WebTestAI a partir de plano.json — Mobile Android (pytest + Appium)",
         f"Objetivo: {_doc(escopo['objetivo'][:200])}",
         "Rodar: pytest test_mobile.py -v   (Appium no ar e o aparelho ligado)",
         '"""',
         "import os",
         "",
         f"APPIUM = {appium!r}",
         f"PACOTE = {app['pacote']!r}",
         f"INICIO = ({inicio['by']!r}, {inicio['valor']!r})  # algo da tela inicial: o app terminou de abrir",
         "CAPS = " + json.dumps(caps, ensure_ascii=False, indent=4).replace("true", "True").replace("false", "False"),
         f"DADOS = {dados}",
         ""]
    login = app.get("login")
    if login and escopo.get("login"):
        L.append("LOGIN = {" + f'"usuario": {str(escopo["login"].get("usuario", ""))!r}, "senha": '
                 + (ler_senha if sec else repr(str(escopo["login"].get("senha", "")))) + "}")
        L.append("")
    L.append("# Localizadores capturados no aparelho (a IA não escreve localizador)")
    L.append("LOC = {")
    for uid in usados:
        e = els[uid]
        desc = (e["rotulo"] + (f" ({e['item']})" if e.get("item") else "")).replace("\n", " ")[:60]
        L.append(f'    "{uid}": ({e["localizador"]["by"]!r}, {e["localizador"]["valor"]!r}),  # {desc}')
    L.append("}")
    L.append("# Tela -> elemento que só existe nela (prova de que a tela abriu)")
    L.append("MARCAS = {")
    for t, m in marca.items():
        L.append(f'    "{t}": ({m["by"]!r}, {m["valor"]!r}),  # {nomes_telas.get(t, t)}')
    L += ["}", ""]
    if login and escopo.get("login"):
        L += ["", "def fazer_login(app):"]
        caminho = [u for u in login["caminho"] if u != "login"]
        if caminho:            # a tela de login pode já estar aberta (ex.: o checkout leva até ela)
            L.append(f'    if not app.na_tela("{login["senha"]}"):')
            L += [f'        app.tocar("{u}")' for u in caminho]
        if login.get("usuario"):
            L.append(f'    app.preencher("{login["usuario"]}", LOGIN["usuario"])')
        L.append(f'    app.preencher("{login["senha"]}", LOGIN["senha"])')
        L.append(f'    app.tocar("{login["botao"]}")' if login.get("botao") else "    app.d.press_keycode(66)")
        L.append(f'    app.esperar_sumir("{login["senha"]}")     # o login terminou: a senha saiu da tela')
        L.append("")

    for c, nome in zip(plano["cenarios"], _unique_names(plano)):
        doc = _doc(f'{c["nome"]} — {c.get("fluxo", "")}')
        L += ["", f"def test_{nome}(app):", f'    """{doc}"""']
        for p in c["passos"]:
            L.append("    " + _passo(p, massa, marca, nomes_telas) + ("  # caminho até a tela" if p.get("_auto") else ""))
    content = "\n".join(L) + "\n"
    Path(path).write_text(content, encoding="utf-8")
    (Path(path).parent / "conftest.py").write_text(CONFTEST, encoding="utf-8")
    logger.success(f"Arquivo gerado: {Path(path).name} ({len(plano['cenarios'])} testes, {len(usados)} localizadores)")
    return content
