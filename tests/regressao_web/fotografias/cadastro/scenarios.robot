*** Settings ***
Documentation    Gerado pelo WebTestAI a partir de plano.json
...              Objetivo: teste
Library          Browser    retry_assertions_for=10s
Test Setup       Abrir Navegador
Test Teardown    Close Browser

*** Variables ***
${URL}    {BASE}/Register.html
${BROWSER}    chromium
${HEADLESS}    True
${SLOWMO}    0ms    # pausa entre ações (para acompanhar no navegador)
${CHANNEL}    ${EMPTY}
${BLOQUEAR_ANUNCIOS}    True
${REGRAS_ANUNCIOS}    MAP *.googlesyndication.com ~NOTFOUND, MAP googlesyndication.com ~NOTFOUND, MAP *.doubleclick.net ~NOTFOUND, MAP doubleclick.net ~NOTFOUND, MAP *.googleadservices.com ~NOTFOUND, MAP googleadservices.com ~NOTFOUND, MAP *.adservice.google.com ~NOTFOUND, MAP adservice.google.com ~NOTFOUND, MAP *.googletagservices.com ~NOTFOUND, MAP googletagservices.com ~NOTFOUND, MAP *.fundingchoicesmessages.google.com ~NOTFOUND, MAP fundingchoicesmessages.google.com ~NOTFOUND, MAP *.google-analytics.com ~NOTFOUND, MAP google-analytics.com ~NOTFOUND, MAP *.amazon-adsystem.com ~NOTFOUND, MAP amazon-adsystem.com ~NOTFOUND, MAP *.adnxs.com ~NOTFOUND, MAP adnxs.com ~NOTFOUND, MAP *.taboola.com ~NOTFOUND, MAP taboola.com ~NOTFOUND, MAP *.outbrain.com ~NOTFOUND, MAP outbrain.com ~NOTFOUND, MAP *.criteo.com ~NOTFOUND, MAP criteo.com ~NOTFOUND, MAP *.criteo.net ~NOTFOUND, MAP criteo.net ~NOTFOUND, MAP *.pubmatic.com ~NOTFOUND, MAP pubmatic.com ~NOTFOUND, MAP *.rubiconproject.com ~NOTFOUND, MAP rubiconproject.com ~NOTFOUND, MAP *.media.net ~NOTFOUND, MAP media.net ~NOTFOUND, MAP *.moatads.com ~NOTFOUND, MAP moatads.com ~NOTFOUND
${LOGIN}    oscar.carvalho
${SENHA}    Teste@1234
${EMPRESA}    Athos Tecnologia
${CNPJ}    62.055.397/0001-76
${NOME}    Oscar
${SOBRENOME}    Carvalho
${CPF}    137.208.120-81
${ENDERECO}    Rua Amaixeiras, 621
${CEP}    06700-000
${EMAIL}    teste@athostecnologia.com.br
${EMAIL_CORPORATIVO}    contato@athostecnologia.com.br
${CELULAR}    11941313160
${SEXO}    Masculino
${VALOR}    100,00
${ESTADO}    SP
${CIDADE}    Cotia

# Locators capturados pelo scraper (a IA não escreve locator)
${E1}    css=input[placeholder="First Name"]    # Full Name
${E2}    css=input[placeholder="Last Name"]    # Full Name
${E3}    css=textarea[ng-model="Adress"]    # Address
${E4}    css=input[ng-model="EmailAdress"]    # Email address
${E5}    css=input[ng-model="Phone"]    # Phone
${E6}    css=input[name="radiooptions"][value="Male"]    # Male
${E12}    id=submitbtn    # Submit
${E8}    id=checkbox1    # Cricket
${E9}    id=checkbox2    # Movies
${E10}    id=monthbox    # Date Of Birth
${E13}    id=Button1    # Refresh
${E16}    css=a[href="WebTable.html"]    # WebTable
${E17}    css=a[href="SwitchTo.html"]    # SwitchTo
${E19}    css=a[href="Windows.html"]    # Windows

*** Test Cases ***
Cadastro com campos obrigatorios
    [Documentation]    válido
    [Tags]    formulario
    Preencher Campo    ${E1}    ${NOME}
    Preencher Campo    ${E2}    ${SOBRENOME}
    Preencher Campo    ${E3}    ${ENDERECO}
    Preencher Campo    ${E4}    ${EMAIL}
    Preencher Campo    ${E5}    1194131316
    Aguardar E Clicar    ${E6}
    Aguardar E Clicar    ${E12}
    Get Text    css=body    *=    Enviado

Cadastro com email invalido
    [Documentation]    negativo
    [Tags]    negativo
    Preencher Campo    ${E1}    Oscar
    Preencher Campo    ${E4}    email-invalido
    Aguardar E Clicar    ${E12}
    Get Url    *=    Register
    Wait For Elements State    ${E12}    visible    timeout=10s

Marcar hobbies e data de nascimento
    [Documentation]    hobbies
    [Tags]    funcional
    Check Checkbox    ${E8}
    Check Checkbox    ${E9}
    Wait For Elements State    ${E10}    visible    timeout=10s
    Select Options By    ${E10}    label    January
    Get Checkbox State    ${E8}    ==    checked
    Get Checkbox State    ${E9}    ==    checked

Limpar campos com Refresh
    [Documentation]    refresh
    [Tags]    funcional
    Preencher Campo    ${E1}    Oscar
    Preencher Campo    ${E4}    ${EMAIL}
    Aguardar E Clicar    ${E13}
    Get Text    ${E1}    ==    ${EMPTY}
    Get Text    ${E4}    ==    ${EMPTY}

Navegar para WebTable
    [Documentation]    menu
    [Tags]    navegacao
    Aguardar E Clicar    ${E16}
    Get Url    *=    WebTable.html

Navegar para Windows via SwitchTo
    [Documentation]    submenu
    [Tags]    navegacao
    Hover    ${E17}
    Aguardar E Clicar    ${E19}
    Get Url    *=    Windows.html

*** Keywords ***
Abrir Navegador
    IF    '${BROWSER}' == 'chromium' and ${BLOQUEAR_ANUNCIOS}
        New Browser    ${BROWSER}    headless=${HEADLESS}    slowMo=${SLOWMO}    args=["--host-resolver-rules=${REGRAS_ANUNCIOS}"]
    ELSE
        New Browser    ${BROWSER}    headless=${HEADLESS}    slowMo=${SLOWMO}
    END
    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${URL}
    Wait For Load State    load    timeout=30s

Aguardar E Clicar
    [Arguments]    ${locator}
    Wait For Elements State    ${locator}    visible    timeout=10s
    Click    ${locator}

Preencher Campo
    [Arguments]    ${locator}    ${valor}
    Wait For Elements State    ${locator}    visible    timeout=10s
    Fill Text    ${locator}    ${valor}

Abrir E Validar Nova Aba
    [Arguments]    ${locator}
    Click    ${locator}
    Switch Page    NEW
    Wait For Load State    load    timeout=15s
    Get Url    !=    about:blank
    Close Page
    Switch Page    CURRENT
