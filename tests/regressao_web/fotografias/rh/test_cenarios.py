"""
Gerado pelo WebTestAI a partir de plano.json — Playwright (Python + pytest)
Objetivo: RH
Rodar: pytest test_cenarios.py -v
"""
import os
import re
from playwright.sync_api import expect

URL = '{BASE}/login.html'
DADOS = {
    "login": "Admin",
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

LOGIN = {'url': '{BASE}/login.html',
 'usuario': 'Admin',
 'senha': os.getenv("WEBTESTAI_LOGIN_SENHA", ""),
 'campo_usuario': 'css=input[name="username"]',
 'campo_senha': 'css=input[name="password"]',
 'botao': None}

# Locators capturados pelo scraper (a IA não escreve locator)
LOC = {
    'E10': 'css=a[href="pim.html"]',  # PIM
    'E4': 'css=button:text-is("Add") >> visible=true >> nth=0',  # Add
    'E7': 'css=input[name="firstName"]',  # First Name
    'E8': 'css=input[name="lastName"]',  # Last Name
    'E9': 'css=button[type="submit"]',  # Save
    'E11': 'css=span.oxd-userdropdown-tab',  # Paul Collings
    'E15': 'css=a[href="login.html"]',  # Logout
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


def test_adicionar_funcionario_com_sucesso(page):
    """Adicionar funcionario com sucesso — add"""
    fazer_login(page)
    L(page, "E10").click()
    L(page, "E4").click()
    L(page, "E7").fill('Teste')
    L(page, "E8").fill('Automacao')
    L(page, "E9").click()
    expect(page).to_have_url(re.compile(re.escape('viewPersonalDetails')))

def test_adicionar_funcionario_sem_first_name(page):
    """Adicionar funcionario sem First Name — neg"""
    fazer_login(page)
    L(page, "E10").click()
    L(page, "E4").click()
    L(page, "E9").click()
    expect(page.locator("body")).to_contain_text('Required')

def test_logout_do_sistema(page):
    """Logout do sistema — logout"""
    fazer_login(page)
    L(page, "E11").click()
    L(page, "E15").click()
    expect(page).to_have_url(re.compile(re.escape('login')))
