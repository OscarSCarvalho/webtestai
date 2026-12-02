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
    'E1': 'id=Skills',  # Skills
    'E3': 'css=span.select2-selection.select2-selection--single',  # Select Country :
    'E19': 'css=li:text-is("India") >> visible=true >> nth=0',  # India
    'E2': 'id=msdd',  # Languages
    'E5': 'css=a:text-is("English") >> visible=true >> nth=0',  # Languages
    'E7': 'css=button.btn.btn-danger',  # click the button to display an alert box:
    'E14': 'css=a[href="#Textbox"]',  # Alert with Textbox
    'E9': 'css=button.btn.btn-info',  # click the button to demonstrate the prompt box
    'E13': 'css=a[href="#CancelTab"]',  # Alert with OK & Cancel
    'E8': 'css=button.btn.btn-primary',  # click the button to display a confirm box
    'E10': 'css=#singleframe >>> css=section > div > div > div > input',  # input
}


def L(page, uid):
    """Locator pelo uid. 'A >>> B' = elemento B dentro do iframe A."""
    *frames, alvo = LOC[uid].split(" >>> ")
    ctx = page
    for f in frames:
        ctx = ctx.frame_locator(f)
    return ctx.locator(alvo)


def test_selecionar_skill_java(page):
    """Selecionar Skill Java — skills"""
    L(page, "E1").select_option(label='Java')
    expect(L(page, "E1").locator("option:checked")).to_have_text('Java')

def test_escolher_pais_india(page):
    """Escolher Pais India — pais"""
    L(page, "E3").click()
    L(page, "E19").click()
    expect(page.locator("body")).to_contain_text('India')

def test_escolher_idioma_english(page):
    """Escolher Idioma English — idioma"""
    L(page, "E2").click()
    L(page, "E5").click()
    expect(page.locator("body")).to_contain_text('English')

def test_alerta_com_ok(page):
    """Alerta Com OK — alert"""
    page.goto('{BASE}/Alerts.html', wait_until="load")
    page.once("dialog", lambda d: d.accept())
    L(page, "E7").click()
    expect(page).to_have_url(re.compile(re.escape('Alerts')))

def test_alerta_com_texto(page):
    """Alerta Com Texto — prompt"""
    page.goto('{BASE}/Alerts.html', wait_until="load")
    page.once("dialog", lambda d: d.accept('Oscar') if d.type == "prompt" else d.accept())
    L(page, "E14").click()
    L(page, "E9").click()
    expect(page.locator("body")).to_contain_text('Hello Oscar')

def test_confirm_cancelar(page):
    """Confirm Cancelar — confirm"""
    page.goto('{BASE}/Alerts.html', wait_until="load")
    page.once("dialog", lambda d: d.dismiss())
    L(page, "E13").click()
    L(page, "E8").click()
    expect(page.locator("body")).to_contain_text('You Pressed Cancel')

def test_digitar_no_iframe(page):
    """Digitar No Iframe — iframe"""
    page.goto('{BASE}/Frames.html', wait_until="load")
    L(page, "E10").fill('Oscar')
    expect(L(page, "E10")).to_have_value('Oscar')
