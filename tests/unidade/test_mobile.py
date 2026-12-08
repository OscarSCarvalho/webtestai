"""Fase 4 (Mobile): leitura das telas Android, validador com navegação entre telas e geradores (sem aparelho)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from lxml import etree

from modalidades.mobile import tela as tela_mod
from modalidades.mobile import validador
from modalidades.mobile.catalogo import conteudo_ia, descrever_caminho
from modalidades.mobile.geradores import build_tests

TELAS = Path(__file__).resolve().parents[1] / "regressao_mobile" / "telas"
PACOTE = "com.saucelabs.mydemoapp.android"


def ler(nome: str) -> dict:
    return tela_mod.ler_tela((TELAS / f"{nome}.xml").read_text(encoding="utf-8"), PACOTE)


def por_rotulo(t: dict, rotulo: str, tipo: str = None) -> dict:
    return next(e for e in t["elementos"] if e["rotulo"] == rotulo and (tipo is None or e["tipo"] == tipo))


# ── leitura da tela (XML real do My Demo App) ────────────────────────────────

@pytest.mark.parametrize("nome", ["catalogo", "menu", "login", "produto"])
def test_todo_localizador_acha_um_elemento_so(nome):
    xml = (TELAS / f"{nome}.xml").read_text(encoding="utf-8")
    raiz = etree.fromstring(xml.encode("utf-8"))
    for e in tela_mod.ler_tela(xml, PACOTE)["elementos"]:
        loc = e["localizador"]
        if loc["by"] == "xpath":
            assert len(raiz.xpath(loc["valor"])) == 1, (e["rotulo"], loc)
        else:
            attr = "content-desc" if loc["by"] == "accessibility_id" else "resource-id"
            assert len(raiz.xpath(f"//*[@{attr}={tela_mod.xq(loc['valor'])}]")) == 1, (e["rotulo"], loc)


def test_item_de_lista_e_achado_pelo_nome_do_produto():
    t = ler("catalogo")
    assert t["titulo"] == "Products"
    imagens = [e for e in t["elementos"] if e["rotulo"] == "Product Image"]
    assert [e["item"] for e in imagens][:2] == ["Sauce Labs Backpack", "Sauce Labs Backpack (green)"]
    assert '@text="Sauce Labs Backpack"' in imagens[0]["localizador"]["valor"]
    assert not any(e["localizador"].get("fragil") for e in t["elementos"] if e["tipo"] != "texto")


def test_menu_lateral_aberto_esconde_o_que_esta_por_baixo():
    rotulos = [e["rotulo"] for e in ler("menu")["elementos"]]
    assert "Log In" in rotulos and "Catalog" in rotulos
    assert "Product Image" not in rotulos and "View menu" not in rotulos


def test_campos_do_login_com_rotulo_e_senha():
    t = ler("login")
    usuario, senha = por_rotulo(t, "Username", "campo"), por_rotulo(t, "Password", "campo")
    assert (usuario["tipo"], usuario["senha"]) == ("campo", False)
    assert (senha["tipo"], senha["senha"]) == ("campo", True)
    assert senha["localizador"] == {"by": "id", "valor": f"{PACOTE}:id/passwordET"}
    assert por_rotulo(t, "Login", "botão")["localizador"]["by"] in ("accessibility_id", "id")


def test_cor_do_produto_usa_chave_estavel_e_nao_o_marcador_de_selecao():
    t = ler("produto")
    preta = por_rotulo(t, "Black color")
    assert "Black color" in preta["localizador"]["valor"] and "Indicates" not in preta["localizador"]["valor"]


def test_contador_dentro_do_icone_vira_elemento_e_titulo_e_o_do_alto():
    produto = ler("produto_no_carrinho")
    contador = next(e for e in produto["elementos"] if e["id"].endswith("cartTV"))
    assert (contador["tipo"], contador["texto"]) == ("texto", "1")
    assert any(e["rotulo"] == "View cart" for e in produto["elementos"])       # o ícone continua tocável
    assert ler("carrinho")["titulo"] == "My Cart"
    assert ler("produto")["assinatura"] == produto["assinatura"]       # o contador não faz outra tela


def test_texto_curto_e_conferido_exato():
    from modalidades.mobile.apoio_mobile import xpath_texto
    assert xpath_texto("1") == '//*[@text="1" or @content-desc="1"]'
    assert "contains" in xpath_texto("My Cart")


def test_assinatura_ignora_dados_e_contador_pequeno():
    assert ler("catalogo")["assinatura"] != ler("produto")["assinatura"]
    assert ler("catalogo")["assinatura"] != ler("menu")["assinatura"]


def test_aviso_do_sistema_toca_no_positivo_mas_nunca_em_outro_app():
    aviso = (TELAS / "aviso_16kb.xml").read_text(encoding="utf-8")
    assert tela_mod.dialogo_do_sistema(aviso, PACOTE)[0] == "android:id/button1"
    launcher = ('<hierarchy><node package="com.google.android.apps.nexuslauncher" class="android.widget.Button" '
                'clickable="true" resource-id="com.google.android.apps.nexuslauncher:id/lens_icon" '
                'bounds="[0,0][10,10]"/></hierarchy>')
    assert tela_mod.dialogo_do_sistema(launcher, PACOTE) == []


# ── validador e navegação ─────────────────────────────────────────────────────

def el(uid, rotulo, telas, by="accessibility_id", valor=None, tipo="botão", **extra):
    return {"uid": uid, "tipo": tipo, "rotulo": rotulo, "classe": "View", "id": "", "desc": rotulo, "texto": "",
            "telas": telas, "localizador": {"by": by, "valor": valor or rotulo}, **extra}


APP = {
    "pacote": PACOTE, "app": "dados/apps/mda.apk",
    "capabilities": {"platformName": "Android", "appium:automationName": "UiAutomator2", "appium:noReset": False,
                     "appium:newCommandTimeout": 300, "appium:app": "C:\\apps\\mda.apk"},
    "telas": [{"id": "T1", "titulo": "Products", "caminho": [], "elementos": ["M1", "M2", "M3", "M9"]},
              {"id": "T2", "titulo": "T2", "caminho": ["M1"], "elementos": ["M4", "M5"]},
              {"id": "T3", "titulo": "Login", "caminho": ["M1", "M5"],
               "elementos": ["M1", "M3", "M6", "M7", "M8", "M10"]},
              {"id": "T4", "titulo": "My Cart", "caminho": ["M3"], "elementos": ["M1", "M3", "M11"]}],
    "elementos": [
        el("M1", "View menu", ["T1", "T3", "T4"], leva_a="T2"),
        el("M2", "Product Image", ["T1"], by="xpath", valor='//*[@text="Sauce Labs Backpack"]', item="Sauce Labs Backpack"),
        el("M3", "View cart", ["T1", "T3", "T4"], leva_a="T4"),
        el("M4", "Catalog", ["T2"], tipo="item", leva_a="T1"),
        el("M5", "Log In", ["T2"], tipo="item", leva_a="T3"),
        el("M6", "Username", ["T3"], by="id", valor=f"{PACOTE}:id/nameET", tipo="campo", senha=False),
        el("M7", "Password", ["T3"], by="id", valor=f"{PACOTE}:id/passwordET", tipo="campo", senha=True),
        el("M8", "Login", ["T3"], valor="Tap to login with given credentials"),
        el("M9", "Products", ["T1"], by="id", valor=f"{PACOTE}:id/productTV", tipo="texto"),
        el("M10", "Login", ["T3"], by="id", valor=f"{PACOTE}:id/loginTV", tipo="texto"),
        el("M11", "My Cart", ["T4"], by="id", valor=f"{PACOTE}:id/myCartTV", tipo="texto"),
    ],
    "login": {"tela": "T3", "caminho": ["M1", "M5"], "usuario": "M6", "senha": "M7", "botao": "M8", "depois": "T1"},
}


@pytest.fixture
def escopo():
    from core.scope import load_scope
    import tempfile
    import yaml
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        yaml.safe_dump({"modalidade": "mobile", "app": "dados/apps/mda.apk", "objetivo": "Loja",
                        "fluxos": ["Login válido"], "login": {"usuario": "bod@example.com", "senha": "10203040"}}, f)
    return load_scope(f.name)


def test_escopo_mobile(escopo):
    assert escopo["modalidade"] == "mobile" and escopo["url"] == "dados/apps/mda.apk"
    assert escopo["caminhos_extras"] == [] and "paginas_extras" not in escopo
    assert escopo["massa_de_dados"]["login"] == "bod@example.com"


def test_rota_pelo_grafo_e_marca_da_tela():
    m = validador.Mapa(APP)
    assert m.rota("T1", "T3") == ["M1", "M5"]
    assert m.rota("T4", "T3") == ["M1", "M5"]          # a barra de cima leva ao menu de qualquer tela
    assert m.marca("T3")["valor"].endswith("loginTV")
    assert m.tela_por_valor("login") == "T3"


def test_navegacao_esquecida_e_completada():
    passos = validator_steps = validador.final_steps(
        [{"acao": "preencher", "elemento": "M6", "valor": "alice@example.com"},
         {"acao": "tocar", "elemento": "M8"}, {"acao": "verificar_texto", "valor": "locked out"}], APP)
    assert [(p["acao"], p.get("elemento")) for p in passos[:3]] == [("tocar", "M1"), ("tocar", "M5"), ("preencher", "M6")]
    assert passos[0]["_auto"] and validator_steps is passos


def test_depois_do_login_o_caminho_parte_da_tela_seguinte():
    passos = validador.final_steps([{"acao": "login"}, {"acao": "tocar", "elemento": "M4"},
                                    {"acao": "verificar_tela", "valor": "T1"}], APP)
    assert [p.get("elemento") for p in passos] == [None, "M1", "M4", None]


def test_validador_descarta_o_inventado_e_aceita_titulo_como_tela(escopo):
    plano = {"cenarios": [
        {"nome": "Ok", "fluxo": "a", "tags": [], "passos": [{"acao": "tocar", "elemento": "M3"},
                                                            {"acao": "verificar_tela", "valor": "My Cart"}]},
        {"nome": "Inventado", "fluxo": "b", "tags": [], "passos": [{"acao": "tocar", "elemento": "M99"},
                                                                   {"acao": "verificar_texto", "valor": "x"}]},
        {"nome": "Sem verificar", "fluxo": "c", "tags": [], "passos": [{"acao": "tocar", "elemento": "M3"}]},
        {"nome": "Tela inventada", "fluxo": "d", "tags": [], "passos": [{"acao": "verificar_tela", "valor": "T9"}]}],
        "nao_cobertos": []}
    v = validador.validate_plan(plano, APP, escopo)
    assert [c["nome"] for c in v["cenarios"]] == ["Ok"]
    assert v["cenarios"][0]["passos"][1]["valor"] == "T4"
    assert len(v["nao_cobertos"]) == 3


def test_plano_padrao_abre_o_app_e_as_telas_principais():
    plano = validador.default_plan(APP)
    assert plano["cenarios"][0]["passos"] == [{"acao": "verificar_tela", "valor": "T1"}]
    assert any(c["passos"][-1] == {"acao": "verificar_tela", "valor": "T4"} for c in plano["cenarios"])


def test_conteudo_da_ia_tem_caminho_e_nao_tem_localizador(escopo):
    txt = conteudo_ia(APP, escopo)
    assert "tocar M1 (View menu) → tocar M5 (Log In)" in txt and "nameET" not in txt and "10203040" not in txt
    assert descrever_caminho(APP, []) == "tela inicial"


# ── geradores ─────────────────────────────────────────────────────────────────

PLANO = {"cenarios": [
    # fluxo terminando em aspas: no pytest, fechava a docstring antes da hora (SyntaxError)
    {"nome": "Login Válido", "fluxo": 'Login válido deve mostrar "Log Out"', "tags": ["smoke"],
     "passos": [{"acao": "login"}, {"acao": "verificar_tela", "valor": "T1"}]},
    {"nome": "Usuário Bloqueado", "fluxo": "Bloqueado", "tags": ["negativo"],
     "passos": [{"acao": "preencher", "elemento": "M6", "valor": "alice@example.com"},
                {"acao": "preencher", "elemento": "M7", "valor": "${SENHA}"}, {"acao": "tocar", "elemento": "M8"},
                {"acao": "verificar_texto", "valor": "Sorry this user has been locked out."}]},
    {"nome": "Carrinho Vazio", "fluxo": "Carrinho", "tags": ["navegacao"],
     "passos": [{"acao": "tocar", "elemento": "M3"}, {"acao": "verificar_sem_texto", "valor": "Sauce \"Labs\""},
                {"acao": "verificar_tela", "valor": "T4"}]}],
    "nao_cobertos": []}


def test_robot_gerado_e_valido_e_sem_senha(tmp_path, escopo):
    arq = build_tests("robot", PLANO, APP, escopo, tmp_path)
    txt = arq.read_text(encoding="utf-8")
    from robot.api import TestSuiteBuilder
    suite = TestSuiteBuilder().build(str(arq))
    assert [t.name for t in suite.tests] == ["Login Válido", "Usuário Bloqueado", "Carrinho Vazio"]
    assert "10203040" not in txt and "%{WEBTESTAI_LOGIN_SENHA=}" in txt
    assert "Library          AppiumLibrary" in txt and "Suite Setup      Abrir App" in txt
    assert "Tocar    ${M1}    # caminho até a tela" in txt            # navegação completada no bloqueado
    assert "Input Password" in txt and "Preencher Senha    ${M7}    ${SENHA}" in txt
    assert "appium:noReset=${False}" in txt and "appium:newCommandTimeout=${300}" in txt
    # login: só vai pelo menu se a tela de login ainda não estiver aberta (o checkout pode levar até ela)
    assert "    IF    not ${aberta}" in txt and "Wait Until Element Is Visible    ${M7}    1s" in txt


def test_pytest_gerado_coleta_e_sem_senha(tmp_path, escopo):
    arq = build_tests("pytest", PLANO, APP, escopo, tmp_path)
    txt = arq.read_text(encoding="utf-8")
    assert "10203040" not in txt and 'os.getenv("WEBTESTAI_LOGIN_SENHA", "")' in txt
    assert (tmp_path / "apoio_mobile.py").exists() and (tmp_path / "conftest.py").exists()
    assert '"appium:noReset": False' in txt
    assert '    if not app.na_tela("M7"):' in txt
    r = subprocess.run([sys.executable, "-m", "pytest", arq.name, "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "3 tests collected" in r.stdout


def test_tela_com_titulo_de_duas_linhas_nao_quebra_os_arquivos(tmp_path, escopo):
    """Diálogo do ApiDemos: o texto (e o título da tela) tem quebra de linha."""
    import copy
    app = copy.deepcopy(APP)
    texto = "Lorem ipsum dolor\nPlloaso mako nuto"
    app["telas"][3]["titulo"] = texto
    m11 = next(e for e in app["elementos"] if e["uid"] == "M11")
    m11.update(texto=texto, rotulo=texto, localizador={"by": "xpath", "valor": f'//*[@text="{texto}"]'})
    plano = {"cenarios": [{"nome": "Abrir Dialogo", "fluxo": "Diálogo", "tags": ["navegacao"],
                           "passos": [{"acao": "tocar", "elemento": "M3"}, {"acao": "verificar_tela", "valor": "T4"}]}],
             "nao_cobertos": []}
    from robot.api import TestSuiteBuilder
    rob = build_tests("robot", plano, app, escopo, tmp_path)
    assert [t.name for t in TestSuiteBuilder().build(str(rob)).tests] == ["Abrir Dialogo"]
    assert "Lorem ipsum dolor\\nPlloaso" in rob.read_text(encoding="utf-8")       # \n do Robot, não quebra crua
    py = build_tests("pytest", plano, app, escopo, tmp_path)
    r = subprocess.run([sys.executable, "-m", "pytest", py.name, "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_regerar_outro_framework_sem_aparelho(tmp_path, escopo, monkeypatch):
    import yaml
    from modalidades.mobile.geradores import regenerate
    (tmp_path / "telas.json").write_text(json.dumps(APP), encoding="utf-8")
    (tmp_path / "plano.json").write_text(json.dumps(PLANO), encoding="utf-8")
    (tmp_path / "escopo.yaml").write_text(yaml.safe_dump({"modalidade": "mobile", "app": "dados/apps/mda.apk"}),
                                          encoding="utf-8")
    assert regenerate(tmp_path, "pytest").name == "test_mobile.py"
    from nucleo import orquestrador
    from nucleo.orquestrador import modalidade_da_pasta, pasta_da_execucao
    monkeypatch.setattr(orquestrador, "REPORTS_DIR", tmp_path / "reports")   # não cria pasta vazia no reports/ real
    assert modalidade_da_pasta(tmp_path) == "mobile"
    assert pasta_da_execucao("dados/apps/mda-2.3.0-27.apk").name.startswith("mda-2_3_0-27_")
