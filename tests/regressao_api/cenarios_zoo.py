"""
Planos do zoológico (zoo.py), escritos do jeito que o Gemini responde de verdade (visto nos plano_ia.json):
tudo em "parametros" como texto "a=b; c=d", "variavel" sobrando no requisitar, campos vazios,
JSON de lista dentro do valor. Cada escopo é o que um usuário escreveria na tela.

CENARIOS_ZOO[nome] = (api do zoo, escopo(base) -> dict, plano(api, base) -> dict, cenários válidos, cenários)
"""


def R(op, parametros="", **extra):
    """Passo requisitar no formato do Gemini (com os campos vazios que ele costuma mandar)."""
    return {"acao": "requisitar", "operacao": op, "parametros": parametros, "valor": "", "variavel": "", **extra}


def S(st):
    return {"acao": "verificar_status", "valor": str(st)}


def C(campo, valor=""):
    return {"acao": "verificar_campo", "campo": campo, "valor": valor}


def G(campo, var):
    return {"acao": "guardar_como", "campo": campo, "variavel": var}


SCHEMA = {"acao": "verificar_schema"}


# ── pedidos: OpenAPI 3, X-API-Key, corpo aninhado + lista + enum + bool, UUID, envelope, PATCH, 409, 204
def escopo_pedidos(base):
    return {
        "modalidade": "api", "url": base, "openapi": f"{base}/openapi.json",
        "objetivo": "API de pedidos: criar, consultar, listar, mudar status e apagar.",
        "fluxos": ["Criar pedido completo (cliente, endereço, 2 itens, urgente, expresso) e consultar pelo id",
                   "Listar pedidos abertos enviando o cabeçalho de correlação",
                   "Pagar e cancelar um pedido; cancelado não pode mudar (409)",
                   "Apagar pedido (204) e consultar de novo (404)",
                   "Pedido sem itens ou com quantidade zero devolve 422",
                   "Consultar pedido que não existe devolve 404"],
        "autenticacao": {"tipo": "api_key", "nome": "X-API-Key", "onde": "header", "valor": "chave-zoo"},
        "ambiente_de_teste": True, "max_cenarios": 10,
    }


CRIAR = ('cliente.nome=${NOME}; cliente.email=teste${UNICO}@zoo.com; endereco.cep=${CEP}; endereco.cidade=${CIDADE}; '
         'itens=[{"sku": "A1", "qtd": 2}, {"sku": "B2", "qtd": 1}]; urgente=true; tipo=expresso')


def plano_pedidos(api, base):
    return {"cenarios": [
        {"nome": "Criar pedido completo e consultar", "fluxo": "Criar pedido completo", "tags": ["funcional"], "passos": [
            R("OP2", CRIAR, variavel="id_pedido"), S(201), SCHEMA, C("total_itens", "3"), C("urgente", "true"),
            C("endereco.cep", "${CEP}"), C("tipo", "expresso"), G("id", "id_pedido"),
            R("OP3", "id=${id_pedido}"), S(200), SCHEMA, C("cliente.nome", "${NOME}"), C("itens[1].sku", "B2"),
            C("itens[0].qtd", "2"), C("status", "aberto")]},
        {"nome": "Listar pedidos abertos com correlacao", "fluxo": "Listar pedidos abertos", "tags": ["funcional"], "passos": [
            R("OP2", CRIAR), S(201),
            R("OP1", "status=aberto; X-Correlacao=teste-123; pagina=1"), S(200), SCHEMA,
            {"acao": "verificar_header", "campo": "X-Correlacao", "valor": "teste-123"},
            C("pagina", "1"), C("dados.itens[0].status", "aberto"), C("dados.total")]},
        {"nome": "Pagar cancelar e bloquear", "fluxo": "Pagar e cancelar", "tags": ["funcional", "negativo"], "passos": [
            R("OP2", CRIAR), S(201), G("id", "id_pedido"),
            R("OP4", "id=${id_pedido}; status=pago"), S(200), C("status", "pago"),
            R("OP4", "id=${id_pedido}; status=cancelado"), S(200),
            R("OP4", "id=${id_pedido}; status=pago"), S(409), SCHEMA, C("erro")]},
        {"nome": "Apagar pedido", "fluxo": "Apagar pedido", "tags": ["funcional"], "passos": [
            R("OP2", CRIAR), S("201"), G("id", "id"),
            R("OP5", "id=${id}"), S(204), SCHEMA,
            R("OP3", "id=${id}"), S(404), SCHEMA]},
        {"nome": "Pedido sem itens", "fluxo": "Pedido sem itens devolve 422", "tags": ["negativo"], "passos": [
            R("OP2", "cliente.nome=Ana; cliente.email=ana${UNICO}@zoo.com; endereco.cep=01001-000"), S(422), SCHEMA]},
        {"nome": "Pedido com quantidade zero", "fluxo": "quantidade zero devolve 422", "tags": ["negativo"], "passos": [
            R("OP2", 'cliente.nome=Ana; cliente.email=a@zoo.com; endereco.cep=01001-000; itens=[{"sku": "A1", "qtd": 0}]'),
            S(422)]},
        {"nome": "Status invalido no PATCH", "fluxo": "Pagar e cancelar", "tags": ["negativo"], "passos": [
            R("OP2", CRIAR), S(201), G("id", "pid"), R("OP4", "id=${pid}; status=enviado"), S(422)]},
        {"nome": "Consultar pedido inexistente", "fluxo": "Consultar pedido que não existe", "tags": ["negativo"], "passos": [
            R("OP3", "id=00000000-0000-0000-0000-000000000000"), S(404), C("erro")]},
        # Erros típicos da IA que o validador tem que barrar
        {"nome": "Esqueceu o id do caminho", "fluxo": "x", "tags": [], "passos": [R("OP3", ""), S(200)]},
        {"nome": "Corpo sem nada", "fluxo": "x", "tags": ["funcional"], "passos": [R("OP2", ""), S(201)]}],
        "nao_cobertos": []}


# ── clientes: Swagger 2.0, Basic, basePath /v1, $ref circular, data, 409, 400
def escopo_clientes(base):
    return {
        "modalidade": "api", "url": f"{base}/v1", "openapi": f"{base}/openapi.json",
        "objetivo": "Cadastro de clientes.",
        "fluxos": ["Cadastrar cliente com nascimento e consultar pelo id", "CPF repetido devolve 409",
                   "Nascimento fora do formato devolve 400", "Listar só os ativos", "Cliente que não existe devolve 404"],
        "autenticacao": {"tipo": "basic", "usuario": "admin", "senha": "admin123"},
        "ambiente_de_teste": True, "max_cenarios": 8,
    }


def plano_clientes(api, base):
    return {"cenarios": [
        {"nome": "Cadastrar e consultar cliente", "fluxo": "Cadastrar cliente", "tags": ["funcional"], "passos": [
            R("OP2", "nome=${NOME}; cpf=${CPF}; nascimento=1985-03-20; ativo=true"), S(201), SCHEMA, G("clienteId", "id_cliente"),
            R("OP3", "clienteId=${id_cliente}"), S(200), SCHEMA, C("cpf", "${CPF}"), C("ativo", "true"), C("nascimento", "1985-03-20")]},
        {"nome": "CPF repetido", "fluxo": "CPF repetido devolve 409", "tags": ["negativo"], "passos": [
            R("OP2", "nome=Ana; cpf=111.222.333-44"), S(201),
            R("OP2", "nome=Bia; cpf=11122233344"), S(409), SCHEMA, C("mensagem", "CPF já cadastrado")]},
        {"nome": "Nascimento invalido", "fluxo": "Nascimento fora do formato", "tags": ["negativo"], "passos": [
            R("OP2", "nome=Caio; cpf=555.666.777-88; nascimento=20/03/1985"), S(400), SCHEMA]},
        {"nome": "Listar ativos", "fluxo": "Listar só os ativos", "tags": ["funcional"], "passos": [
            R("OP1", "ativo=true"), S(200), SCHEMA]},
        {"nome": "Cliente inexistente", "fluxo": "Cliente que não existe", "tags": ["negativo"], "passos": [
            R("OP3", "clienteId=9999"), S(404), SCHEMA]}],
        "nao_cobertos": []}


# ── gigante: 200 operações, chave na URL, só GET (não é ambiente de teste)
def escopo_gigante(base):
    return {
        "modalidade": "api", "url": base, "openapi": f"{base}/openapi.json",
        "objetivo": "ERP: relatórios de vendas e de estoque.",
        "fluxos": ["Relatório de vendas de janeiro de 2026 (inicio 2026-01-01, fim 2026-01-31)",
                   "Relatório de vendas com período invertido devolve 400", "Relatório de estoque baixo com mínimo 1"],
        "autenticacao": {"tipo": "api_key", "nome": "api_key", "onde": "query", "valor": "chave-gigante"},
        "ambiente_de_teste": False, "max_cenarios": 6,
    }


def plano_gigante(api, base):
    uid = {o["caminho"]: o["uid"] for o in api["operacoes"]}
    vendas, estoque = uid["/relatorios/vendas"], uid["/relatorios/estoque"]
    return {"cenarios": [
        {"nome": "Vendas de janeiro", "fluxo": "Relatório de vendas", "tags": ["funcional"], "passos": [
            R(vendas, "inicio=2026-01-01; fim=2026-01-31"), S(200), SCHEMA, C("quantidade", "42"), C("total_vendas", "1234.5"),
            {"acao": "verificar_tempo", "valor": "3000"}]},
        {"nome": "Periodo invertido", "fluxo": "período invertido", "tags": ["negativo"], "passos": [
            R(vendas, "inicio=2026-02-01; fim=2026-01-01"), S(400), SCHEMA]},
        {"nome": "Estoque baixo", "fluxo": "estoque", "tags": ["funcional"], "passos": [
            R(estoque, "minimo=1"), S(200), SCHEMA, C("[1].qtd", "0"), C("[0].sku", "A1")]},
        {"nome": "Data de hoje", "fluxo": "Relatório de vendas", "tags": ["funcional"], "passos": [
            R(vendas, "inicio=${HOJE}; fim=${HOJE}"), S(200), C("inicio", "${HOJE}")]},
        # Fora de ambiente de teste, nada que altere dados passa (aqui a operação nem existe)
        {"nome": "Inventado", "fluxo": "x", "tags": [], "passos": [R("OP999"), S(200)]}],
        "nao_cobertos": []}


CENARIOS_ZOO = {
    "pedidos":  ("pedidos",  escopo_pedidos,  plano_pedidos,  8),
    "clientes": ("clientes", escopo_clientes, plano_clientes, 5),
    "gigante":  ("gigante",  escopo_gigante,  plano_gigante,  4),
}
