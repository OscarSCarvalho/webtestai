*** Settings ***
Documentation     Testes de API gerados pelo Web Testaí a partir de plano.json.
...               API: Loja API (OpenAPI 3.0.3). Rodar por fora: robot api.robot
Library           RequestsLibrary
Library           Collections
Library           apoio_api.py
Suite Setup       Criar Sessao

*** Variables ***
${BASE_URL}       %{WEBTESTAI_API_URL={BASE}}
${SEGREDO}        %{WEBTESTAI_API_SEGREDO=}
&{DADOS}          LOGIN=oscar.carvalho    SENHA=Teste@1234    EMPRESA=Athos Tecnologia    CNPJ=62.055.397/0001-76    NOME=Oscar    SOBRENOME=Carvalho    CPF=137.208.120-81    ENDERECO=Rua Amaixeiras, 621    CEP=06700-000    EMAIL=teste@athostecnologia.com.br    EMAIL_CORPORATIVO=contato@athostecnologia.com.br    CELULAR=11941313160    SEXO=Masculino    VALOR=100,00    ESTADO=SP    CIDADE=Cotia

*** Keywords ***
Criar Sessao
    [Documentation]    Sessão HTTP com a autenticação do escopo (o segredo vem de WEBTESTAI_API_SEGREDO)
    &{cab}=    Create Dictionary
    Create Session    api    ${BASE_URL}    headers=${cab}    disable_warnings=1
    &{auth}=    Create Dictionary    SEGREDO_API=${SEGREDO}
    Set Suite Variable    ${AUTH}    ${auth}

*** Test Cases ***
Saude Da API
    [Documentation]    API responde
    [Tags]    smoke
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # GET /saude (Situação da API)
    ${url}=    Caminho    /saude    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    GET On Session    api    ${url}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    200
    ${esperado}=    Preencher    ok    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    status    ${esperado}
    Verificar Schema    ${resp}    OP1
    Verificar Tempo    ${resp}    3000

Criar Consultar E Apagar Item
    [Documentation]    Criar, consultar e apagar item
    [Tags]    funcional
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # POST /login (Entrar e receber o token)
    ${url}=    Caminho    /login    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"usuario":"oscar","senha":"secret"}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    POST On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    200
    ${valor}=    Campo    ${resp}    token
    Set To Dictionary    ${V}    token=${valor}
    Set To Dictionary    ${H}    Authorization=Bearer ${V}[token]
    # POST /itens (Criar item)
    ${url}=    Caminho    /itens    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"nome":"\${NOME}","preco":10.5}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    POST On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    201
    Verificar Schema    ${resp}    OP4
    ${esperado}=    Preencher    /itens/    ${DADOS}    ${V}    ${AUTH}
    Verificar Header    ${resp}    Location    ${esperado}
    ${valor}=    Campo    ${resp}    id
    Set To Dictionary    ${V}    id_item=${valor}
    # GET /itens/{id} (Consultar item)
    ${url}=    Caminho    /itens/\${id_item}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    GET On Session    api    ${url}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    200
    ${esperado}=    Preencher    \${NOME}    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    nome    ${esperado}
    ${esperado}=    Preencher    \${id_item}    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    id    ${esperado}
    # DELETE /itens/{id} (Apagar item)
    ${url}=    Caminho    /itens/\${id_item}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    DELETE On Session    api    ${url}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    204
    # GET /itens/{id} (Consultar item)
    ${url}=    Caminho    /itens/\${id_item}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    GET On Session    api    ${url}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    404

Login Invalido
    [Documentation]    Login inválido
    [Tags]    negativo
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # POST /login (Entrar e receber o token)
    ${url}=    Caminho    /login    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"usuario":"oscar","senha":"errada"}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    POST On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    401
    ${esperado}=    Preencher    ${EMPTY}    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    erro    ${esperado}

Criar Sem Autenticacao
    [Documentation]    Criar sem autenticação
    [Tags]    seguranca    negativo
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # POST /itens (Criar item)
    ${url}=    Caminho    /itens    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"nome":"x","preco":1}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    POST On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    401

Buscar Item Por Nome
    [Documentation]    Buscar item por nome
    [Tags]    funcional
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # GET /itens (Listar itens (filtro por nome))
    ${url}=    Caminho    /itens    ${DADOS}    ${V}    ${AUTH}
    ${consulta}=    Json Preenchido    {"nome":"\${NOME}"}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    GET On Session    api    ${url}    params=${consulta}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    200
    Verificar Schema    ${resp}    OP3
