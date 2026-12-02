"""
Gerado pelo WebTestAI a partir de plano.json — Playwright (Python + pytest)
Objetivo: Loja de teste. Validar login e carrinho.
Rodar: pytest test_cenarios.py -v
"""
import os
import re
from playwright.sync_api import expect

URL = '{BASE}/index.html'
DADOS = {
    "login": "oscar",
    "senha": os.getenv("WEBTESTAI_LOGIN_SENHA", ""),
    "empresa": "Athos Tecnologia",
    "cnpj": "62.055.397/0001-76",
    "nome": "Oscar",
    "sobrenome": "Carvalho",
    "cpf": "137.208.120-81",
    "endereco": "Rua Amaixeiras, 621",
    "cep": "06700-000",
    "email": "teste@athostecnologia.com.br",
    "email_corporativo": "contato@athostecnologia.com.br",
    "celular": "11941313160",
    "sexo": "Masculino",
    "valor": "100,00",
    "estado": "SP",
    "cidade": "Cotia"
}

LOGIN = {'url': '{BASE}/index.html',
 'usuario': 'oscar',
 'senha': os.getenv("WEBTESTAI_LOGIN_SENHA", ""),
 'campo_usuario': 'css=#user',
 'campo_senha': 'css=#pass',
 'botao': None}

# Locators capturados pelo scraper (a IA não escreve locator)
LOC = {
    'E1': 'id=user',  # Usuário
    'E2': 'id=pass',  # Senha
    'E3': 'css=button[type="submit"]',  # Entrar
    'E4': 'css=[data-testid="add-mochila"]',  # Adicionar Mochila
}


def L(page, uid):
    """Locator pelo uid. 'A >>> B' = elemento B dentro do iframe A."""
    *frames, alvo = LOC[uid].split(" >>> ")
    ctx = page
    for f in frames:
        ctx = ctx.frame_locator(f)
    return ctx.locator(alvo)


def fazer_login(page):
    page.goto(LOGIN["url"], wait_until="load")
    page.locator(LOGIN["campo_usuario"]).fill(LOGIN["usuario"])
    page.locator(LOGIN["campo_senha"]).fill(LOGIN["senha"])
    if LOGIN["botao"]:
        page.locator("css=" + LOGIN["botao"]).click()
    else:
        page.locator(LOGIN["campo_senha"]).press("Enter")
    page.locator(LOGIN["campo_senha"]).first.wait_for(state="hidden", timeout=20_000)  # login terminou
    page.wait_for_load_state("load")


def test_login_valido_abre_produtos(page):
    """Login Valido Abre Produtos — Login válido abre produtos"""
    L(page, "E1").fill('oscar')
    L(page, "E2").fill('secret')
    L(page, "E3").click()
    expect(page).to_have_url(re.compile(re.escape('produtos')))

def test_login_invalido_mostra_erro(page):
    """Login Invalido Mostra Erro — Login inválido mostra erro"""
    L(page, "E1").fill('oscar')
    L(page, "E2").fill('errada')
    L(page, "E3").click()
    expect(page.locator("body")).to_contain_text('Usuário ou senha inválidos')

def test_adicionar_produto(page):
    """Adicionar Produto — Adicionar produto muda contador para 1"""
    fazer_login(page)
    L(page, "E4").click()
    expect(page.locator("body")).to_contain_text('1')
