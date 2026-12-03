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
    with httpx.Client(base_url=BASE_URL, headers={"Authorization": "Bearer " + AUTH["SEGREDO_API"]}, timeout=30, follow_redirects=True) as cliente:
        yield cliente


def test_criar_item_com_token_do_escopo(api):
    "Criar Item Com Token Do Escopo — Criar item"
    v, h = {}, {}          # variáveis guardadas e cabeçalhos do cenário
    # POST /itens (Criar item)
    r = api.request("POST", caminho("/itens", DADOS, v, AUTH), json=json_preenchido("{\"nome\":\"Caneta\",\"preco\":2}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 201)
    v["id"] = campo(r, "id")
    # PUT /itens/{id} (Alterar item)
    r = api.request("PUT", caminho("/itens/${id}", DADOS, v, AUTH), json=json_preenchido("{\"nome\":\"Caneta Azul\",\"preco\":\"${id}\"}", DADOS, v, AUTH), headers=h)
    verificar_status(r, 200)
    verificar_campo(r, "nome", preencher("Caneta Azul", DADOS, v, AUTH))
    verificar_campo(r, "preco", preencher("${id}", DADOS, v, AUTH))
