"""
Testes de API gerados pelo Web Testaí a partir de plano.json.
API: Loja API (OpenAPI 3.0.3).
Rodar por fora: pytest test_api.py -v   (o segredo da autenticação vem de WEBTESTAI_API_SEGREDO)
"""
import os

import httpx
import pytest

from apoio_api import (caminho, campo, json_preenchido, preencher, verificar_campo, verificar_header,
                       verificar_schema, verificar_status, verificar_tempo)

BASE_URL = os.getenv("WEBTESTAI_API_URL") or "{BASE}"
AUTH = {"SEGREDO_API": os.getenv("WEBTESTAI_API_SEGREDO", "")}
DADOS = {
    "LOGIN": "oscar.carvalho",
    "SENHA": "Teste@1234",
    "EMPRESA": "Athos Tecnologia",
    "CNPJ": "62.055.397/0001-76",
    "NOME": "Oscar",
    "SOBRENOME": "Carvalho",
    "CPF": "137.208.120-81",
    "ENDERECO": "Rua Amaixeiras, 621",
    "CEP": "06700-000",
    "EMAIL": "teste@athostecnologia.com.br",
    "EMAIL_CORPORATIVO": "contato@athostecnologia.com.br",
    "CELULAR": "11941313160",
    "SEXO": "Masculino",
    "VALOR": "100,00",
    "ESTADO": "SP",
    "CIDADE": "Cotia"
}


@pytest.fixture
def api():
    with httpx.Client(base_url=BASE_URL, headers={}, timeout=30, follow_redirects=True) as cliente:
        yield cliente


def test_saude_da_api(api):
    "Saude Da API — API responde"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # GET /saude (Situação da API)
    r = api.request("GET", caminho("/saude", DADOS, v, AUTH), headers=h)
    verificar_status(r, 200)
    verificar_campo(r, "status", preencher("ok", DADOS, v, AUTH))
    verificar_schema(r, "OP1")
    verificar_tempo(r, 3000)


def test_criar_consultar_e_apagar_item(api):
    "Criar Consultar E Apagar Item — Criar, consultar e apagar item"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # POST /login (Entrar e receber o token)
    r = api.request("POST", caminho("/login", DADOS, v, AUTH), json=json_preenchido("{\"usuario\":\"oscar\",\"senha\":\"secret\"}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 200)
    v["token"] = campo(r, "token")
    h["Authorization"] = "Bearer " + str(v["token"])
    # POST /itens (Criar item)
    r = api.request("POST", caminho("/itens", DADOS, v, AUTH), json=json_preenchido("{\"nome\":\"${NOME}\",\"preco\":10.5}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 201)
    verificar_schema(r, "OP4")
    verificar_header(r, "Location", preencher("/itens/", DADOS, v, AUTH))
    v["id_item"] = campo(r, "id")
    # GET /itens/{id} (Consultar item)
    r = api.request("GET", caminho("/itens/${id_item}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 200)
    verificar_campo(r, "nome", preencher("${NOME}", DADOS, v, AUTH))
    verificar_campo(r, "id", preencher("${id_item}", DADOS, v, AUTH))
    # DELETE /itens/{id} (Apagar item)
    r = api.request("DELETE", caminho("/itens/${id_item}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 204)
    # GET /itens/{id} (Consultar item)
    r = api.request("GET", caminho("/itens/${id_item}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 404)


def test_login_invalido(api):
    "Login Invalido — Login inválido"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # POST /login (Entrar e receber o token)
    r = api.request("POST", caminho("/login", DADOS, v, AUTH), json=json_preenchido("{\"usuario\":\"oscar\",\"senha\":\"errada\"}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 401)
    verificar_campo(r, "erro", preencher("", DADOS, v, AUTH))


def test_criar_sem_autenticacao(api):
    "Criar Sem Autenticacao — Criar sem autenticação"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # POST /itens (Criar item)
    r = api.request("POST", caminho("/itens", DADOS, v, AUTH), json=json_preenchido("{\"nome\":\"x\",\"preco\":1}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 401)


def test_buscar_item_por_nome(api):
    "Buscar Item Por Nome — Buscar item por nome"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # GET /itens (Listar itens (filtro por nome))
    r = api.request("GET", caminho("/itens", DADOS, v, AUTH), params=json_preenchido("{\"nome\":\"${NOME}\"}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 200)
    verificar_schema(r, "OP3")
