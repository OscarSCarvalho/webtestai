"""
Cenários de regressão da API (Loja API local, servidor_api.py).

Cada cenário tem: escopo (base_url) -> dict, plano (api, base_url) -> dict (faz o papel da IA)
e quantos cenários devem sobrar depois do validador.
"""
from pathlib import Path

OPENAPI = str(Path(__file__).resolve().parent / "openapi.json")


def escopo_loja_api(base):
    return {
        "modalidade": "api",
        "url": base,
        "openapi": OPENAPI,
        "objetivo": "Loja API: saúde, login e ciclo de vida de um item.",
        "fluxos": ["API responde", "Criar, consultar e apagar item", "Login inválido",
                   "Criar sem autenticação", "Buscar item por nome"],
        "ambiente_de_teste": True,
        "max_cenarios": 8,
    }


def plano_loja_api(api, base):
    return {"cenarios": [
        {"nome": "Saude Da API", "fluxo": "API responde", "tags": ["smoke"], "passos": [
            {"acao": "requisitar", "operacao": "OP1"},
            {"acao": "verificar_status", "valor": "200"},
            {"acao": "verificar_campo", "campo": "status", "valor": "ok"},
            {"acao": "verificar_schema"},
            {"acao": "verificar_tempo", "valor": "3000"}]},
        {"nome": "Criar Consultar E Apagar Item", "fluxo": "Criar, consultar e apagar item", "tags": ["funcional"],
         "passos": [
            {"acao": "requisitar", "operacao": "OP2", "corpo": "{\"usuario\": \"oscar\", \"senha\": \"secret\"}"},
            {"acao": "verificar_status", "valor": "200"},
            {"acao": "guardar_como", "campo": "token", "variavel": "token"},
            {"acao": "autenticar", "variavel": "token"},
            {"acao": "requisitar", "operacao": "OP4", "corpo": "{\"nome\": \"${NOME}\", \"preco\": 10.5}"},
            {"acao": "verificar_status", "valor": "201"},
            {"acao": "verificar_schema"},
            {"acao": "verificar_header", "campo": "Location", "valor": "/itens/"},
            {"acao": "guardar_como", "campo": "id", "variavel": "id_item"},
            {"acao": "requisitar", "operacao": "OP5", "parametros": [{"nome": "id", "valor": "${id_item}"}]},
            {"acao": "verificar_status", "valor": "200"},
            {"acao": "verificar_campo", "campo": "nome", "valor": "${NOME}"},
            {"acao": "verificar_campo", "campo": "id", "valor": "${id_item}"},
            {"acao": "requisitar", "operacao": "OP7", "parametros": {"id": "${id_item}"}},
            {"acao": "verificar_status", "valor": 204},
            {"acao": "requisitar", "operacao": "OP5", "parametros": [{"nome": "id", "valor": "${id_item}"}]},
            {"acao": "verificar_status", "valor": "404"}]},
        {"nome": "Login Invalido", "fluxo": "Login inválido", "tags": ["negativo"], "passos": [
            {"acao": "requisitar", "operacao": "op2", "corpo": {"usuario": "oscar", "senha": "errada"}},
            {"acao": "verificar_status", "valor": "401"},
            {"acao": "verificar_campo", "campo": "erro"}]},
        {"nome": "Criar Sem Autenticacao", "fluxo": "Criar sem autenticação", "tags": ["seguranca", "negativo"],
         "passos": [
            {"acao": "requisitar", "operacao": "OP4", "corpo": "{\"nome\": \"x\", \"preco\": 1}"},
            {"acao": "verificar_status", "valor": "401"}]},
        {"nome": "Buscar Item Por Nome", "fluxo": "Buscar item por nome", "tags": ["funcional"], "passos": [
            {"acao": "requisitar", "operacao": "OP3", "parametros": [{"nome": "nome", "valor": "${NOME}"}]},
            {"acao": "verificar_status", "valor": "200"},
            {"acao": "verificar_schema"}]},
        # Os três abaixo o validador deve descartar (viram "Não coberto")
        {"nome": "Operacao Inventada", "fluxo": "cancelar pedido", "tags": [], "passos": [
            {"acao": "requisitar", "operacao": "OP99"}, {"acao": "verificar_status", "valor": "200"}]},
        {"nome": "Variavel Antes De Guardar", "fluxo": "consultar", "tags": [], "passos": [
            {"acao": "requisitar", "operacao": "OP5", "parametros": [{"nome": "id", "valor": "${id_nao_existe}"}]},
            {"acao": "verificar_status", "valor": "200"}]},
        {"nome": "Sem Verificacao", "fluxo": "listar", "tags": [], "passos": [
            {"acao": "requisitar", "operacao": "OP3"}]}],
        "nao_cobertos": []}


def escopo_token_fixo(base):
    """Autenticação configurada no escopo (o token vai para o cofre e chega pela variável de ambiente)."""
    return {
        "modalidade": "api", "url": base, "openapi": OPENAPI,
        "objetivo": "Criar item com o token fixo do escopo.", "fluxos": ["Criar item", "Alterar item"],
        "autenticacao": {"tipo": "bearer", "token": "token-fixo"},
        "ambiente_de_teste": True, "max_cenarios": 4,
    }


def plano_token_fixo(api, base):
    return {"cenarios": [
        {"nome": "Criar Item Com Token Do Escopo", "fluxo": "Criar item", "tags": ["funcional"], "passos": [
            {"acao": "requisitar", "operacao": "OP4", "corpo": "{\"nome\": \"Caneta\", \"preco\": 2}"},
            {"acao": "verificar_status", "valor": "201"},
            {"acao": "guardar_como", "campo": "id", "variavel": "id"},
            {"acao": "requisitar", "operacao": "OP6", "parametros": [{"nome": "id", "valor": "${id}"}],
             "corpo": "{\"nome\": \"Caneta Azul\", \"preco\": \"${id}\"}"},
            {"acao": "verificar_status", "valor": "200"},
            {"acao": "verificar_campo", "campo": "nome", "valor": "Caneta Azul"},
            {"acao": "verificar_campo", "campo": "preco", "valor": "${id}"}]}],
        "nao_cobertos": []}


CENARIOS = {
    #  nome          escopo              plano              cenários que sobram
    "loja_api":    (escopo_loja_api,   plano_loja_api,    5),
    "token_fixo":  (escopo_token_fixo, plano_token_fixo,  1),
}
