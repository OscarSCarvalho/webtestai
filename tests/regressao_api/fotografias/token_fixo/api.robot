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
    &{cab}=    Create Dictionary    Authorization=Bearer ${SEGREDO}
    Create Session    api    ${BASE_URL}    headers=${cab}    disable_warnings=1
    &{auth}=    Create Dictionary    SEGREDO_API=${SEGREDO}
    Set Suite Variable    ${AUTH}    ${auth}

*** Test Cases ***
Criar Item Com Token Do Escopo
    [Documentation]    Criar item
    [Tags]    funcional
    &{V}=    Create Dictionary
    &{H}=    Create Dictionary
    # POST /itens (Criar item)
    ${url}=    Caminho    /itens    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"nome":"Caneta","preco":2}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    POST On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    201
    ${valor}=    Campo    ${resp}    id
    Set To Dictionary    ${V}    id=${valor}
    # PUT /itens/{id} (Alterar item)
    ${url}=    Caminho    /itens/\${id}    ${DADOS}    ${V}    ${AUTH}
    ${corpo}=    Json Preenchido    {"nome":"Caneta Azul","preco":"\${id}"}    ${DADOS}    ${V}    ${AUTH}
    ${resp}=    PUT On Session    api    ${url}    json=${corpo}    headers=${H}    expected_status=any
    Verificar Status    ${resp}    200
    ${esperado}=    Preencher    Caneta Azul    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    nome    ${esperado}
    ${esperado}=    Preencher    \${id}    ${DADOS}    ${V}    ${AUTH}
    Verificar Campo    ${resp}    preco    ${esperado}
