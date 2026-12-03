"""
Testes de unidade dos pontos mais sensíveis: validador do plano, massa enviada à IA
e conversão de seletores para o Cypress. Rápidos, sem navegador nem rede.
"""
import pytest

from core.models import PageScrapeResult, WebElement
from core.scope import load_scope, massa_key
from modules.ai_generator import _formato, validate_plan
from modules.exporters import _cy_target


# ── Validador do plano ──────────────────────────────────────────────────────
def _resultado(login=False):
    botao = WebElement(tag="button", element_type="button", text="Entrar", uid="E1")
    campo = WebElement(tag="input", element_type="input", label="Usuário", uid="E2")
    return PageScrapeResult(url="http://x/", title="x", elements=[botao, campo],
                            login={"url": "http://x/"} if login else {})


def _escopo(maximo=8):
    return {"max_cenarios": maximo}


def _cenario(nome, passos, fluxo="f"):
    return {"nome": nome, "fluxo": fluxo, "tags": [], "passos": passos}


VERIFICA = {"acao": "verificar_url", "valor": "home"}


def test_validador_aceita_cenario_correto():
    plano = {"cenarios": [_cenario("Ok", [{"acao": "clicar", "elemento": "E1"}, VERIFICA])]}
    saida = validate_plan(plano, _resultado(), _escopo())
    assert [c["nome"] for c in saida["cenarios"]] == ["Ok"]
    assert saida["nao_cobertos"] == []


@pytest.mark.parametrize("passos, motivo", [
    ([{"acao": "clicar", "elemento": "E99"}, VERIFICA], "não foi mapeado"),
    ([{"acao": "voar"}, VERIFICA], "não existe"),
    ([{"acao": "clicar", "elemento": "E1"}], "sem nenhuma verificação"),
    ([{"acao": "verificar_url"}], "sem valor"),
    ([{"acao": "login"}, VERIFICA], "escopo não tem login"),
    ([], "sem passos"),
])
def test_validador_descarta_e_explica(passos, motivo):
    saida = validate_plan({"cenarios": [_cenario("Ruim", passos, fluxo="fluxo ruim")]}, _resultado(), _escopo())
    assert saida["cenarios"] == []
    assert saida["nao_cobertos"][0]["fluxo"] == "fluxo ruim"
    assert motivo in saida["nao_cobertos"][0]["motivo"]


def test_validador_remove_aspas_copiadas_do_fluxo():
    plano = {"cenarios": [_cenario("Aspas", [{"acao": "verificar_texto", "valor": "\"Bem-vindo\""}])]}
    saida = validate_plan(plano, _resultado(), _escopo())
    assert saida["cenarios"][0]["passos"][0]["valor"] == "Bem-vindo"


def test_validador_respeita_maximo_e_nomes_repetidos():
    bom = [{"acao": "clicar", "elemento": "E1"}, VERIFICA]
    plano = {"cenarios": [_cenario("Igual", list(bom)), _cenario("Igual", list(bom)), _cenario("Extra", list(bom))]}
    saida = validate_plan(plano, _resultado(), _escopo(maximo=2))
    assert [c["nome"] for c in saida["cenarios"]] == ["Igual", "Igual 2"]


# ── Massa de dados: a IA recebe só o formato ────────────────────────────────
@pytest.mark.parametrize("valor, formato", [
    ("137.208.120-81", "999.999.999-99"),
    ("oscar@athos.com", "xxxxx@xxxxx.xxx"),
    ("", "(vazio)"),
    (None, "(vazio)"),
])
def test_formato_da_massa(valor, formato):
    assert _formato(valor) == formato


def test_massa_key():
    assert massa_key("E-mail Corporativo") == "e_mail_corporativo"
    assert massa_key("  Endereço ") == "endereco"


def test_escopo_usa_credenciais_do_login_na_massa(tmp_path):
    arq = tmp_path / "escopo.yaml"
    arq.write_text("url: http://x/\nlogin: {usuario: ana, senha: s3nha}\nmassa_de_dados: {nome: Maria}\n",
                   encoding="utf-8")
    escopo = load_scope(str(arq))
    assert escopo["massa_de_dados"]["login"] == "ana"
    assert escopo["massa_de_dados"]["senha"] == "s3nha"
    assert escopo["massa_de_dados"]["nome"] == "Maria"


def test_credenciais_do_login_vencem_a_massa_da_interface(tmp_path):
    """A tabela da interface sempre manda login/senha de fábrica junto com o escopo.
    Mesmo assim, ${LOGIN}/${SENHA} têm que ser as do login (bug do usuário bloqueado no saucedemo)."""
    arq = tmp_path / "escopo.yaml"
    arq.write_text("url: https://www.saucedemo.com/\n"
                   "login: {usuario: standard_user, senha: secret_sauce}\n"
                   "massa_de_dados: {login: oscar.carvalho, senha: Teste@1234, nome: Oscar}\n",
                   encoding="utf-8")
    massa = load_scope(str(arq))["massa_de_dados"]
    assert (massa["login"], massa["senha"]) == ("standard_user", "secret_sauce")
    assert massa["nome"] == "Oscar"


# ── Seletores no Cypress ────────────────────────────────────────────────────
@pytest.mark.parametrize("seletor, esperado", [
    ("id=user", 'cy.get("[id=\\"user\\"]")'),
    ("css=#login >> nth=0", 'cy.get("#login").first()'),
    ('css=button:text-is("Save") >> visible=true >> nth=0', 'cy.get("button:visible").filter((i, el) => new RegExp('),
    ('role=link[name="PIM"]', 'cy.contains("a:visible", "PIM")'),
])
def test_conversao_de_seletor_cypress(seletor, esperado):
    assert _cy_target(seletor, inside=False).startswith(esperado)


def test_seletor_dentro_de_iframe_usa_find():
    assert _cy_target("css=input", inside=True) == '.find("input")'
