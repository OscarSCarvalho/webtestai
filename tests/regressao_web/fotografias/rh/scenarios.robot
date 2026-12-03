*** Settings ***
Documentation    Gerado pelo WebTestAI a partir de plano.json
...              Objetivo: RH
Library          Browser    retry_assertions_for=10s
Test Setup       Abrir Navegador
Test Teardown    Close Browser

*** Variables ***
${URL}    {BASE}/login.html
${BROWSER}    chromium
${HEADLESS}    True
${SLOWMO}    0ms    # pausa entre ações (para acompanhar no navegador)
${CHANNEL}    ${EMPTY}
${BLOQUEAR_ANUNCIOS}    True
${REGRAS_ANUNCIOS}    MAP *.googlesyndication.com ~NOTFOUND, MAP googlesyndication.com ~NOTFOUND, MAP *.doubleclick.net ~NOTFOUND, MAP doubleclick.net ~NOTFOUND, MAP *.googleadservices.com ~NOTFOUND, MAP googleadservices.com ~NOTFOUND, MAP *.adservice.google.com ~NOTFOUND, MAP adservice.google.com ~NOTFOUND, MAP *.googletagservices.com ~NOTFOUND, MAP googletagservices.com ~NOTFOUND, MAP *.fundingchoicesmessages.google.com ~NOTFOUND, MAP fundingchoicesmessages.google.com ~NOTFOUND, MAP *.google-analytics.com ~NOTFOUND, MAP google-analytics.com ~NOTFOUND, MAP *.amazon-adsystem.com ~NOTFOUND, MAP amazon-adsystem.com ~NOTFOUND, MAP *.adnxs.com ~NOTFOUND, MAP adnxs.com ~NOTFOUND, MAP *.taboola.com ~NOTFOUND, MAP taboola.com ~NOTFOUND, MAP *.outbrain.com ~NOTFOUND, MAP outbrain.com ~NOTFOUND, MAP *.criteo.com ~NOTFOUND, MAP criteo.com ~NOTFOUND, MAP *.criteo.net ~NOTFOUND, MAP criteo.net ~NOTFOUND, MAP *.pubmatic.com ~NOTFOUND, MAP pubmatic.com ~NOTFOUND, MAP *.rubiconproject.com ~NOTFOUND, MAP rubiconproject.com ~NOTFOUND, MAP *.media.net ~NOTFOUND, MAP media.net ~NOTFOUND, MAP *.moatads.com ~NOTFOUND, MAP moatads.com ~NOTFOUND
${LOGIN}    Admin
${SENHA}    %{WEBTESTAI_LOGIN_SENHA=}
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
${LOGIN_URL}    {BASE}/login.html
${LOGIN_CAMPO_USUARIO}    css=input[name="username"]
${LOGIN_CAMPO_SENHA}    css=input[name="password"]
${LOGIN_USUARIO}    Admin
${LOGIN_SENHA}    %{WEBTESTAI_LOGIN_SENHA=}

# Locators capturados pelo scraper (a IA não escreve locator)
${E10}    css=a[href="pim.html"]    # PIM
${E4}    css=button:text-is("Add") >> visible=true >> nth=0    # Add
${E7}    css=input[name="firstName"]    # First Name
${E8}    css=input[name="lastName"]    # Last Name
${E9}    css=button[type="submit"]    # Save
${E11}    css=span.oxd-userdropdown-tab    # Paul Collings
${E15}    css=a[href="login.html"]    # Logout

*** Test Cases ***
Adicionar funcionario com sucesso
    [Documentation]    add
    [Tags]    formulario
    Fazer Login
    Aguardar E Clicar    ${E10}
    Aguardar E Clicar    ${E4}
    Preencher Campo    ${E7}    Teste
    Preencher Campo    ${E8}    Automacao
    Aguardar E Clicar    ${E9}
    Get Url    *=    viewPersonalDetails

Adicionar funcionario sem First Name
    [Documentation]    neg
    [Tags]    negativo
    Fazer Login
    Aguardar E Clicar    ${E10}
    Aguardar E Clicar    ${E4}
    Aguardar E Clicar    ${E9}
    Get Text    css=body    *=    Required

Logout do sistema
    [Documentation]    logout
    [Tags]    smoke
    Fazer Login
    Aguardar E Clicar    ${E11}
    Aguardar E Clicar    ${E15}
    Get Url    *=    login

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

Fazer Login
    Go To    ${LOGIN_URL}
    Wait For Elements State    ${LOGIN_CAMPO_SENHA}    visible    timeout=15s
    Fill Text    ${LOGIN_CAMPO_USUARIO}    ${LOGIN_USUARIO}
    Fill Secret    ${LOGIN_CAMPO_SENHA}    $LOGIN_SENHA
    Keyboard Key    press    Enter
    Wait For Elements State    ${LOGIN_CAMPO_SENHA}    hidden    timeout=20s
    Wait For Load State    load    timeout=30s
