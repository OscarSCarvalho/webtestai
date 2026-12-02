*** Settings ***
Documentation    Gerado pelo WebTestAI a partir de plano.json
...              Objetivo: Loja de teste. Validar login e carrinho.
Library          Browser    retry_assertions_for=10s
Test Setup       Abrir Navegador
Test Teardown    Close Browser

*** Variables ***
${URL}    {BASE}/index.html
${BROWSER}    chromium
${HEADLESS}    True
${SLOWMO}    0ms    # pausa entre ações (para acompanhar no navegador)
${CHANNEL}    ${EMPTY}
${BLOQUEAR_ANUNCIOS}    True
${REGRAS_ANUNCIOS}    MAP *.googlesyndication.com ~NOTFOUND, MAP googlesyndication.com ~NOTFOUND, MAP *.doubleclick.net ~NOTFOUND, MAP doubleclick.net ~NOTFOUND, MAP *.googleadservices.com ~NOTFOUND, MAP googleadservices.com ~NOTFOUND, MAP *.adservice.google.com ~NOTFOUND, MAP adservice.google.com ~NOTFOUND, MAP *.googletagservices.com ~NOTFOUND, MAP googletagservices.com ~NOTFOUND, MAP *.fundingchoicesmessages.google.com ~NOTFOUND, MAP fundingchoicesmessages.google.com ~NOTFOUND, MAP *.google-analytics.com ~NOTFOUND, MAP google-analytics.com ~NOTFOUND, MAP *.amazon-adsystem.com ~NOTFOUND, MAP amazon-adsystem.com ~NOTFOUND, MAP *.adnxs.com ~NOTFOUND, MAP adnxs.com ~NOTFOUND, MAP *.taboola.com ~NOTFOUND, MAP taboola.com ~NOTFOUND, MAP *.outbrain.com ~NOTFOUND, MAP outbrain.com ~NOTFOUND, MAP *.criteo.com ~NOTFOUND, MAP criteo.com ~NOTFOUND, MAP *.criteo.net ~NOTFOUND, MAP criteo.net ~NOTFOUND, MAP *.pubmatic.com ~NOTFOUND, MAP pubmatic.com ~NOTFOUND, MAP *.rubiconproject.com ~NOTFOUND, MAP rubiconproject.com ~NOTFOUND, MAP *.media.net ~NOTFOUND, MAP media.net ~NOTFOUND, MAP *.moatads.com ~NOTFOUND, MAP moatads.com ~NOTFOUND
${LOGIN}    oscar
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
${LOGIN_URL}    {BASE}/index.html
${LOGIN_CAMPO_USUARIO}    css=#user
${LOGIN_CAMPO_SENHA}    css=#pass
${LOGIN_USUARIO}    oscar
${LOGIN_SENHA}    %{WEBTESTAI_LOGIN_SENHA=}

# Locators capturados pelo scraper (a IA não escreve locator)
${E1}    id=user    # Usuário
${E2}    id=pass    # Senha
${E3}    css=button[type="submit"]    # Entrar
${E4}    css=[data-testid="add-mochila"]    # Adicionar Mochila

*** Test Cases ***
Login Valido Abre Produtos
    [Documentation]    Login válido abre produtos
    [Tags]    smoke
    Preencher Campo    ${E1}    oscar
    Preencher Campo    ${E2}    secret
    Aguardar E Clicar    ${E3}
    Get Url    *=    produtos

Login Invalido Mostra Erro
    [Documentation]    Login inválido mostra erro
    [Tags]    negativo
    Preencher Campo    ${E1}    oscar
    Preencher Campo    ${E2}    errada
    Aguardar E Clicar    ${E3}
    Get Text    css=body    *=    Usuário ou senha inválidos

Adicionar Produto
    [Documentation]    Adicionar produto muda contador para 1
    [Tags]    funcional
    Fazer Login
    Aguardar E Clicar    ${E4}
    Get Text    css=body    *=    1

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
