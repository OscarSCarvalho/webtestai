*** Settings ***
Documentation    Gerado pelo WebTestAI a partir de plano.json
...              Objetivo: componentes dificeis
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
${E15}    css=a[href="#Single"]    # Single Iframe
${E10}    css=#singleframe >>> css=section > div > div > div > input    # input
${E16}    css=a[href="#Multiple"]    # Iframe with in an Iframe
${E11}    css=#Multiple > iframe >>> css=section > div > div > iframe >>> css=section > div > div > div > input    # input

*** Test Cases ***
Digitar no Single Iframe
    [Documentation]    single
    [Tags]    funcional
    Go To    {BASE}/Frames.html
    Wait For Load State    load    timeout=30s
    Aguardar E Clicar    ${E15}
    Preencher Campo    ${E10}    Oscar
    Get Text    ${E10}    ==    Oscar

Digitar no Iframe Aninhado
    [Documentation]    nested
    [Tags]    funcional
    Go To    {BASE}/Frames.html
    Wait For Load State    load    timeout=30s
    Aguardar E Clicar    ${E16}
    Preencher Campo    ${E11}    Oscar
    Get Text    ${E11}    ==    Oscar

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
