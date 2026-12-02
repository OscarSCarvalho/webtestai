"""
Gerado pelo WebTestAI a partir de plano.json — Playwright (Python + pytest)
Objetivo: teste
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
    'E1': 'css=input[placeholder="First Name"]',  # Full Name
    'E2': 'css=input[placeholder="Last Name"]',  # Full Name
    'E3': 'css=textarea[ng-model="Adress"]',  # Address
    'E4': 'css=input[ng-model="EmailAdress"]',  # Email address
    'E5': 'css=input[ng-model="Phone"]',  # Phone
    'E6': 'css=input[name="radiooptions"][value="Male"]',  # Male
    'E12': 'id=submitbtn',  # Submit
    'E8': 'id=checkbox1',  # Cricket
    'E9': 'id=checkbox2',  # Movies
    'E10': 'id=monthbox',  # Date Of Birth
    'E13': 'id=Button1',  # Refresh
    'E16': 'css=a[href="WebTable.html"]',  # WebTable
    'E17': 'css=a[href="SwitchTo.html"]',  # SwitchTo
    'E19': 'css=a[href="Windows.html"]',  # Windows
}


def L(page, uid):
    """Locator pelo uid. 'A >>> B' = elemento B dentro do iframe A."""
    *frames, alvo = LOC[uid].split(" >>> ")
    ctx = page
    for f in frames:
        ctx = ctx.frame_locator(f)
    return ctx.locator(alvo)


def test_cadastro_com_campos_obrigatorios(page):
    """Cadastro com campos obrigatorios — válido"""
    L(page, "E1").fill(DADOS["nome"])
    L(page, "E2").fill(DADOS["sobrenome"])
    L(page, "E3").fill(DADOS["endereco"])
    L(page, "E4").fill(DADOS["email"])
    L(page, "E5").fill('1194131316')
    L(page, "E6").click()
    L(page, "E12").click()
    expect(page.locator("body")).to_contain_text('Enviado')

def test_cadastro_com_email_invalido(page):
    """Cadastro com email invalido — negativo"""
    L(page, "E1").fill('Oscar')
    L(page, "E4").fill('email-invalido')
    L(page, "E12").click()
    expect(page).to_have_url(re.compile(re.escape('Register')))
    expect(L(page, "E12")).to_be_visible()

def test_marcar_hobbies_e_data_de_nascimento(page):
    """Marcar hobbies e data de nascimento — hobbies"""
    L(page, "E8").check()
    L(page, "E9").check()
    L(page, "E10").select_option(label='January')
    expect(L(page, "E8")).to_be_checked()
    expect(L(page, "E9")).to_be_checked()

def test_limpar_campos_com_refresh(page):
    """Limpar campos com Refresh — refresh"""
    L(page, "E1").fill('Oscar')
    L(page, "E4").fill(DADOS["email"])
    L(page, "E13").click()
    expect(L(page, "E1")).to_have_value('')
    expect(L(page, "E4")).to_have_value('')

def test_navegar_para_webtable(page):
    """Navegar para WebTable — menu"""
    L(page, "E16").click()
    expect(page).to_have_url(re.compile(re.escape('WebTable.html')))

def test_navegar_para_windows_via_switchto(page):
    """Navegar para Windows via SwitchTo — submenu"""
    L(page, "E17").hover()
    L(page, "E19").click()
    expect(page).to_have_url(re.compile(re.escape('Windows.html')))
