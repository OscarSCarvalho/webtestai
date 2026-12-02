"""
Gerado pelo WebTestAI a partir de plano.json — Playwright (Python + pytest)
Objetivo: componentes dificeis
Rodar: pytest test_cenarios.py -v
"""
import re
from playwright.sync_api import expect

URL = '{BASE}/Register.html'
DADOS = {
    "login": "oscar.carvalho",
    "senha": "Teste@1234",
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

# Locators capturados pelo scraper (a IA não escreve locator)
LOC = {
    'E15': 'css=a[href="#Single"]',  # Single Iframe
    'E10': 'css=#singleframe >>> css=section > div > div > div > input',  # input
    'E16': 'css=a[href="#Multiple"]',  # Iframe with in an Iframe
    'E11': 'css=#Multiple > iframe >>> css=section > div > div > iframe >>> css=section > div > div > div > input',  # input
}


def L(page, uid):
    """Locator pelo uid. 'A >>> B' = elemento B dentro do iframe A."""
    *frames, alvo = LOC[uid].split(" >>> ")
    ctx = page
    for f in frames:
        ctx = ctx.frame_locator(f)
    return ctx.locator(alvo)


def test_digitar_no_single_iframe(page):
    """Digitar no Single Iframe — single"""
    page.goto('{BASE}/Frames.html', wait_until="load")
    L(page, "E15").click()
    L(page, "E10").fill('Oscar')
    expect(L(page, "E10")).to_have_value('Oscar')

def test_digitar_no_iframe_aninhado(page):
    """Digitar no Iframe Aninhado — nested"""
    page.goto('{BASE}/Frames.html', wait_until="load")
    L(page, "E16").click()
    L(page, "E11").fill('Oscar')
    expect(L(page, "E11")).to_have_value('Oscar')
