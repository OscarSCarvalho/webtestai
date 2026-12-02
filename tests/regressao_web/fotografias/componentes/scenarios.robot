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
${E1}    id=Skills    # Skills
${E3}    css=span.select2-selection.select2-selection--single    # Select Country :
${E19}    css=li:text-is("India") >> visible=true >> nth=0    # India
${E2}    id=msdd    # Languages
${E5}    css=a:text-is("English") >> visible=true >> nth=0    # Languages
${E7}    css=button.btn.btn-danger    # click the button to display an alert box:
${E14}    css=a[href="#Textbox"]    # Alert with Textbox
${E9}    css=button.btn.btn-info    # click the button to demonstrate the prompt box
${E13}    css=a[href="#CancelTab"]    # Alert with OK & Cancel
${E8}    css=button.btn.btn-primary    # click the button to display a confirm box
${E10}    css=#singleframe >>> css=section > div > div > div > input    # input

*** Test Cases ***
Selecionar Skill Java
    [Documentation]    skills
    [Tags]    formulario
    Wait For Elements State    ${E1}    visible    timeout=10s
    Select Options By    ${E1}    label    Java
    Get Selected Options    ${E1}    label    ==    Java

Escolher Pais India
    [Documentation]    pais
    [Tags]    formulario
    Aguardar E Clicar    ${E3}
    Aguardar E Clicar    ${E19}
    Get Text    css=body    *=    India

Escolher Idioma English
    [Documentation]    idioma
    [Tags]    formulario
    Aguardar E Clicar    ${E2}
    Aguardar E Clicar    ${E5}
    Get Text    css=body    *=    English

Alerta Com OK
    [Documentation]    alert
    [Tags]    funcional
    Go To    {BASE}/Alerts.html
    Wait For Load State    load    timeout=30s
    Handle Future Dialogs    action=accept
    Aguardar E Clicar    ${E7}
    Get Url    *=    Alerts

Alerta Com Texto
    [Documentation]    prompt
    [Tags]    funcional
    Go To    {BASE}/Alerts.html
    Wait For Load State    load    timeout=30s
    Handle Future Dialogs    action=accept    prompt_input=Oscar
    Aguardar E Clicar    ${E14}
    Aguardar E Clicar    ${E9}
    Get Text    css=body    *=    Hello Oscar

Confirm Cancelar
    [Documentation]    confirm
    [Tags]    funcional
    Go To    {BASE}/Alerts.html
    Wait For Load State    load    timeout=30s
    Handle Future Dialogs    action=dismiss
    Aguardar E Clicar    ${E13}
    Aguardar E Clicar    ${E8}
    Get Text    css=body    *=    You Pressed Cancel

Digitar No Iframe
    [Documentation]    iframe
    [Tags]    funcional
    Go To    {BASE}/Frames.html
    Wait For Load State    load    timeout=30s
    Preencher Campo    ${E10}    Oscar
    Get Text    ${E10}    ==    Oscar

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
