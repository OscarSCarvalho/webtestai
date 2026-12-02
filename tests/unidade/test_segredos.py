"""Fase 2: senha do login fica no cofre (config/segredos.yaml), nunca em escopo.yaml nem nos testes gerados."""
import pytest
import yaml

import nucleo.segredos as segredos
from core.scope import load_scope


ESCOPO = {
    "url": "https://www.saucedemo.com/",
    "login": {"usuario": "standard_user", "senha": "secret_sauce"},
    "massa_de_dados": {"login": "x", "senha": "y", "cep": "01001-000"},
}


def test_proteger_troca_senha_por_referencia_e_guarda_no_cofre():
    salvo = segredos.proteger_escopo(ESCOPO)
    assert segredos.eh_referencia(salvo["login"]["senha"])
    assert "secret_sauce" not in yaml.safe_dump(salvo)
    assert salvo["massa_de_dados"] == {"cep": "01001-000"}          # login/senha vêm sempre do login
    assert ESCOPO["login"]["senha"] == "secret_sauce"                 # original intocado
    assert segredos.resolver(salvo["login"]["senha"]) == "secret_sauce"


def test_proteger_duas_vezes_nao_cria_outro_segredo():
    uma = segredos.proteger_escopo(ESCOPO)
    duas = segredos.proteger_escopo(uma)
    assert uma["login"]["senha"] == duas["login"]["senha"]


def test_load_scope_resolve_a_referencia_em_memoria(tmp_path):
    arq = tmp_path / "escopo.yaml"
    arq.write_text(yaml.safe_dump(segredos.proteger_escopo(ESCOPO)), encoding="utf-8")
    escopo = load_scope(str(arq))
    assert escopo["login"]["senha"] == "secret_sauce"
    assert escopo["massa_de_dados"]["senha"] == "secret_sauce"


def test_referencia_inexistente_vira_vazio_e_texto_comum_passa_igual():
    assert segredos.resolver("${SEGREDO:nao_existe}") == ""
    assert segredos.resolver("senha123") == "senha123"
    assert segredos.resolver(None) is None


@pytest.mark.parametrize("framework", ["robot", "playwright", "cypress"])
def test_senha_nunca_escrita_no_teste_mesmo_sem_tela_de_login(framework, tmp_path):
    """Plano sem IA num site onde o mapeador não achou a tela de login: a massa ainda leva a senha."""
    from core.models import PageScrapeResult, WebElement
    from modalidades.web.geradores import build_tests
    resultado = PageScrapeResult(url="http://x/", title="x", login={},
                                 elements=[WebElement(tag="a", element_type="link", text="Início", uid="E1")])
    escopo = {"url": "http://x/", "objetivo": "o", "fluxos": ["f"], "fora_do_escopo": [], "max_cenarios": 8, "login": {"usuario": "u", "senha": "S3nh@Real"},
              "massa_de_dados": {"nome": "Oscar", "login": "u", "senha": "S3nh@Real"}}
    plano = {"cenarios": [{"nome": "Abre", "fluxo": "f", "tags": [], "passos": [
        {"acao": "verificar_url", "valor": "x"}]}], "nao_cobertos": []}
    arquivo = build_tests(framework, plano, resultado, escopo, tmp_path)
    assert "S3nh@Real" not in arquivo.read_text(encoding="utf-8")
    assert segredos.ENV_SENHA_LOGIN in arquivo.read_text(encoding="utf-8")
