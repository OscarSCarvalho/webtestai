"""
Zoológico de APIs difíceis (só biblioteca padrão): cada uma junta os formatos que mais confundem
a IA e os geradores. Servem para a suíte (planos simulados) e para a bateria com o Gemini real.

  pedidos   OpenAPI 3.0 · chave no cabeçalho (X-API-Key) · corpo com objeto dentro de objeto, lista,
            enum, booleano · id UUID · resposta em envelope com paginação · PATCH · 409 · 204
  clientes  Swagger 2.0 · Basic · $ref circular (indicadoPor -> Cliente) · data · 409 por CPF repetido
  gigante   OpenAPI 3.0 · 200 operações (testa o filtro do que vai para a IA) · chave na URL (?api_key=)

  python tests/regressao_api/zoo.py      # sobe as três (8771, 8772, 8773) para usar na interface
"""
import base64
import json
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CHAVE_PEDIDOS = "chave-zoo"
BASIC_CLIENTES = ("admin", "admin123")
CHAVE_GIGANTE = "chave-gigante"


# ══════════════════════════════════════════════════════════════════════════════
# Base comum
# ══════════════════════════════════════════════════════════════════════════════

class Base(BaseHTTPRequestHandler):
    spec: dict = {}
    dados: dict = None

    def log_message(self, *a):
        pass

    def enviar(self, status, corpo=None, cab=None):
        b = b"" if corpo is None else json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        if corpo is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        for k, v in (cab or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n)) if n else None
        except ValueError:
            return "INVALIDO"

    def __getattr__(self, nome):
        if nome.startswith("do_"):
            return lambda: self._despachar(nome[3:])
        raise AttributeError(nome)

    def _despachar(self, metodo):
        u = urlparse(self.path)
        self.caminho, self.q = (u.path.rstrip("/") or "/"), {k: v[0] for k, v in parse_qs(u.query).items()}
        if self.caminho == "/openapi.json" and metodo == "GET":
            return self.enviar(200, self.spec)
        return self.rota(metodo)


def _erro(msg):
    return {"erro": msg}


# ══════════════════════════════════════════════════════════════════════════════
# pedidos (OpenAPI 3.0, X-API-Key)
# ══════════════════════════════════════════════════════════════════════════════

ERRO = {"type": "object", "required": ["erro"], "properties": {"erro": {"type": "string"}}}
ITEM_PEDIDO = {"type": "object", "required": ["sku", "qtd"],
               "properties": {"sku": {"type": "string"}, "qtd": {"type": "integer", "minimum": 1}}}
NOVO_PEDIDO = {
    "type": "object", "required": ["cliente", "endereco", "itens"],
    "properties": {
        "cliente": {"type": "object", "required": ["nome", "email"],
                    "properties": {"nome": {"type": "string"}, "email": {"type": "string"}}},
        "endereco": {"type": "object", "required": ["cep"],
                     "properties": {"cep": {"type": "string"}, "cidade": {"type": "string"}}},
        "itens": {"type": "array", "minItems": 1, "items": {"$ref": "#/components/schemas/ItemPedido"}},
        "urgente": {"type": "boolean"},
        "tipo": {"type": "string", "enum": ["normal", "expresso"]},
    },
}
PEDIDO = {
    "type": "object", "required": ["id", "status", "cliente", "itens", "total_itens"],
    "properties": {
        "id": {"type": "string", "format": "uuid"},
        "status": {"type": "string", "enum": ["aberto", "pago", "cancelado"]},
        "cliente": {"type": "object", "properties": {"nome": {"type": "string"}, "email": {"type": "string"}}},
        "endereco": {"type": "object", "properties": {"cep": {"type": "string"}, "cidade": {"type": "string", "nullable": True}}},
        "itens": {"type": "array", "items": {"$ref": "#/components/schemas/ItemPedido"}},
        "total_itens": {"type": "integer"}, "urgente": {"type": "boolean"},
        "tipo": {"type": "string", "enum": ["normal", "expresso"]},
    },
}

SPEC_PEDIDOS = {
    "openapi": "3.0.3",
    "info": {"title": "Pedidos API", "version": "2.1"},
    "components": {
        "securitySchemes": {"chave": {"type": "apiKey", "in": "header", "name": "X-API-Key"}},
        "schemas": {"ItemPedido": ITEM_PEDIDO, "NovoPedido": NOVO_PEDIDO, "Pedido": PEDIDO, "Erro": ERRO},
        "parameters": {"IdPedido": {"name": "id", "in": "path", "required": True,
                                    "schema": {"type": "string", "format": "uuid"}}},
    },
    "security": [{"chave": []}],
    "paths": {
        "/pedidos": {
            "get": {"operationId": "listarPedidos", "summary": "Listar pedidos (paginado, filtro por status)",
                    "parameters": [
                        {"name": "status", "in": "query", "schema": {"type": "string", "enum": ["aberto", "pago", "cancelado"]}},
                        {"name": "pagina", "in": "query", "schema": {"type": "integer", "default": 1}},
                        {"name": "X-Correlacao", "in": "header", "schema": {"type": "string"}}],
                    "responses": {
                        "200": {"description": "Página de pedidos", "content": {"application/json": {"schema": {
                            "type": "object", "required": ["dados", "pagina"],
                            "properties": {"pagina": {"type": "integer"},
                                           "dados": {"type": "object", "required": ["itens", "total"],
                                                     "properties": {"total": {"type": "integer"},
                                                                    "itens": {"type": "array", "items": {"$ref": "#/components/schemas/Pedido"}}}}}}}},
                                "headers": {"X-Correlacao": {"schema": {"type": "string"}}}},
                        "401": {"description": "Sem chave", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}}}},
            "post": {"operationId": "criarPedido", "summary": "Criar pedido",
                     "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/NovoPedido"}}}},
                     "responses": {
                         "201": {"description": "Criado", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Pedido"}}}},
                         "401": {"description": "Sem chave", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}},
                         "422": {"description": "Dados inválidos", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}}}},
        },
        "/pedidos/{id}": {
            "parameters": [{"$ref": "#/components/parameters/IdPedido"}],
            "get": {"operationId": "consultarPedido", "summary": "Consultar pedido",
                    "responses": {"200": {"description": "Pedido", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Pedido"}}}},
                                  "404": {"description": "Não existe", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}}}},
            "patch": {"operationId": "mudarStatus", "summary": "Mudar o status do pedido (cancelado não muda mais)",
                      "requestBody": {"required": True, "content": {"application/json": {"schema": {
                          "type": "object", "required": ["status"],
                          "properties": {"status": {"type": "string", "enum": ["pago", "cancelado"]}}}}}},
                      "responses": {"200": {"description": "Pedido", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Pedido"}}}},
                                    "404": {"description": "Não existe", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}},
                                    "409": {"description": "Pedido cancelado", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}},
                                    "422": {"description": "Status inválido", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}}}},
            "delete": {"operationId": "apagarPedido", "summary": "Apagar pedido",
                       "responses": {"204": {"description": "Apagado"},
                                     "404": {"description": "Não existe", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}}}},
        },
    },
}


class Pedidos(Base):
    spec = SPEC_PEDIDOS

    def rota(self, metodo):
        if self.headers.get("X-API-Key") != CHAVE_PEDIDOS:
            return self.enviar(401, _erro("chave de API ausente ou inválida"))
        d = self.dados
        cab = {"X-Correlacao": self.headers["X-Correlacao"]} if self.headers.get("X-Correlacao") else {}
        if self.caminho == "/pedidos" and metodo == "GET":
            itens = [p for p in d.values() if not self.q.get("status") or p["status"] == self.q["status"]]
            return self.enviar(200, {"pagina": int(self.q.get("pagina") or 1), "dados": {"itens": itens, "total": len(itens)}}, cab)
        if self.caminho == "/pedidos" and metodo == "POST":
            c = self.corpo()
            ok = (isinstance(c, dict) and isinstance(c.get("cliente"), dict) and c["cliente"].get("nome")
                  and c["cliente"].get("email") and isinstance(c.get("endereco"), dict) and c["endereco"].get("cep")
                  and isinstance(c.get("itens"), list) and c["itens"]
                  and all(isinstance(i, dict) and i.get("sku") and isinstance(i.get("qtd"), int) and i["qtd"] >= 1 for i in c["itens"])
                  and c.get("tipo", "normal") in ("normal", "expresso")
                  and isinstance(c.get("urgente", False), bool))
            if not ok:
                return self.enviar(422, _erro("pedido inválido: confira cliente, endereco.cep e itens"))
            p = {"id": str(uuid.uuid4()), "status": "aberto", "cliente": c["cliente"],
                 "endereco": {"cep": c["endereco"]["cep"], "cidade": c["endereco"].get("cidade")},
                 "itens": c["itens"], "total_itens": sum(i["qtd"] for i in c["itens"]),
                 "urgente": c.get("urgente", False), "tipo": c.get("tipo", "normal")}
            d[p["id"]] = p
            return self.enviar(201, p, {"Location": f"/pedidos/{p['id']}"})
        m = re.fullmatch(r"/pedidos/([^/]+)", self.caminho)
        if m:
            p = d.get(m.group(1))
            if metodo not in ("GET", "PATCH", "DELETE"):
                return self.enviar(405, _erro("método não permitido"), {"Allow": "GET, PATCH, DELETE"})
            if p is None:
                return self.enviar(404, _erro("pedido não encontrado"))
            if metodo == "GET":
                return self.enviar(200, p)
            if metodo == "PATCH":
                c = self.corpo()
                if not isinstance(c, dict) or c.get("status") not in ("pago", "cancelado"):
                    return self.enviar(422, _erro("status deve ser pago ou cancelado"))
                if p["status"] == "cancelado":
                    return self.enviar(409, _erro("pedido cancelado não pode mudar"))
                p["status"] = c["status"]
                return self.enviar(200, p)
            del d[p["id"]]
            return self.enviar(204)
        if self.caminho == "/pedidos":
            return self.enviar(405, _erro("método não permitido"), {"Allow": "GET, POST"})
        return self.enviar(404, _erro("rota não existe"))


# ══════════════════════════════════════════════════════════════════════════════
# clientes (Swagger 2.0, Basic)
# ══════════════════════════════════════════════════════════════════════════════

SPEC_CLIENTES = {
    "swagger": "2.0",
    "info": {"title": "Clientes API", "version": "1.0"},
    "basePath": "/v1", "schemes": ["http"], "consumes": ["application/json"], "produces": ["application/json"],
    "securityDefinitions": {"basico": {"type": "basic"}},
    "security": [{"basico": []}],
    "definitions": {
        "NovoCliente": {"type": "object", "required": ["nome", "cpf"],
                        "properties": {"nome": {"type": "string"}, "cpf": {"type": "string"},
                                       "nascimento": {"type": "string", "format": "date"},
                                       "ativo": {"type": "boolean"}}},
        "Cliente": {"type": "object", "required": ["clienteId", "nome", "cpf", "ativo"],
                    "properties": {"clienteId": {"type": "integer"}, "nome": {"type": "string"},
                                   "cpf": {"type": "string"}, "nascimento": {"type": "string", "x-nullable": True},
                                   "ativo": {"type": "boolean"},
                                   "indicadoPor": {"$ref": "#/definitions/Cliente"}}},
        "Erro": {"type": "object", "required": ["mensagem"], "properties": {"mensagem": {"type": "string"}}},
    },
    "paths": {
        "/clientes": {
            "get": {"operationId": "listarClientes", "summary": "Listar clientes",
                    "parameters": [{"name": "ativo", "in": "query", "type": "boolean"}],
                    "responses": {"200": {"description": "ok", "schema": {"type": "array", "items": {"$ref": "#/definitions/Cliente"}}},
                                  "401": {"description": "sem login"}}},
            "post": {"operationId": "criarCliente", "summary": "Cadastrar cliente (CPF único)",
                     "parameters": [{"in": "body", "name": "cliente", "required": True, "schema": {"$ref": "#/definitions/NovoCliente"}}],
                     "responses": {"201": {"description": "criado", "schema": {"$ref": "#/definitions/Cliente"}},
                                   "400": {"description": "inválido", "schema": {"$ref": "#/definitions/Erro"}},
                                   "409": {"description": "CPF já cadastrado", "schema": {"$ref": "#/definitions/Erro"}},
                                   "401": {"description": "sem login"}}},
        },
        "/clientes/{clienteId}": {
            "get": {"operationId": "consultarCliente", "summary": "Consultar cliente",
                    "parameters": [{"name": "clienteId", "in": "path", "required": True, "type": "integer"}],
                    "responses": {"200": {"description": "ok", "schema": {"$ref": "#/definitions/Cliente"}},
                                  "404": {"description": "não existe", "schema": {"$ref": "#/definitions/Erro"}}}},
        },
    },
}


class Clientes(Base):
    spec = SPEC_CLIENTES

    def rota(self, metodo):
        if not self.caminho.startswith("/v1/"):
            return self.enviar(404, {"mensagem": "rota não existe"})
        esperado = "Basic " + base64.b64encode(":".join(BASIC_CLIENTES).encode()).decode()
        if self.headers.get("Authorization") != esperado:
            return self.enviar(401, {"mensagem": "login necessário"}, {"WWW-Authenticate": 'Basic realm="clientes"'})
        d, c = self.dados, self.caminho[3:]
        if c == "/clientes" and metodo == "GET":
            ativo = self.q.get("ativo")
            return self.enviar(200, [x for x in d.values() if ativo is None or str(x["ativo"]).lower() == ativo.lower()])
        if c == "/clientes" and metodo == "POST":
            b = self.corpo()
            if not isinstance(b, dict) or not b.get("nome") or not re.fullmatch(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}", str(b.get("cpf", ""))):
                return self.enviar(400, {"mensagem": "nome e cpf válidos são obrigatórios"})
            if b.get("nascimento") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(b["nascimento"])):
                return self.enviar(400, {"mensagem": "nascimento deve ser AAAA-MM-DD"})
            cpf = re.sub(r"\D", "", b["cpf"])
            if any(re.sub(r"\D", "", x["cpf"]) == cpf for x in d.values()):
                return self.enviar(409, {"mensagem": "CPF já cadastrado"})
            novo = {"clienteId": len(d) + 1, "nome": b["nome"], "cpf": b["cpf"], "nascimento": b.get("nascimento"),
                    "ativo": bool(b.get("ativo", True))}
            d[novo["clienteId"]] = novo
            return self.enviar(201, novo)
        m = re.fullmatch(r"/clientes/(\d+)", c)
        if m and metodo == "GET":
            x = d.get(int(m.group(1)))
            return self.enviar(200, x) if x else self.enviar(404, {"mensagem": "cliente não encontrado"})
        return self.enviar(404, {"mensagem": "rota não existe"})


# ══════════════════════════════════════════════════════════════════════════════
# gigante (200 operações, chave na URL)
# ══════════════════════════════════════════════════════════════════════════════

def _spec_gigante():
    paths = {}
    for i in range(1, 100):
        r = f"/cadastros/recurso{i:03d}"
        item = {"type": "object", "properties": {"id": {"type": "integer"}, "descricao": {"type": "string"}}}
        paths[r] = {"get": {"operationId": f"listarRecurso{i:03d}", "summary": f"Listar recurso {i:03d}", "tags": ["cadastros"],
                            "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {"type": "array", "items": item}}}}}}}
        paths[r + "/{id}"] = {"get": {"operationId": f"consultarRecurso{i:03d}", "summary": f"Consultar recurso {i:03d}", "tags": ["cadastros"],
                                      "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                                      "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": item}}}}}}
    paths["/relatorios/vendas"] = {"get": {
        "operationId": "relatorioVendas", "summary": "Relatório de vendas por período", "tags": ["relatorios"],
        "parameters": [{"name": "inicio", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}},
                       {"name": "fim", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}}],
        "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {
            "type": "object", "required": ["inicio", "fim", "total_vendas", "quantidade"],
            "properties": {"inicio": {"type": "string"}, "fim": {"type": "string"},
                           "total_vendas": {"type": "number"}, "quantidade": {"type": "integer"}}}}}},
                      "400": {"description": "período inválido", "content": {"application/json": {"schema": ERRO}}}}}}
    paths["/relatorios/estoque"] = {"get": {
        "operationId": "relatorioEstoque", "summary": "Relatório de estoque baixo", "tags": ["relatorios"],
        "parameters": [{"name": "minimo", "in": "query", "schema": {"type": "integer"}}],
        "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {
            "type": "array", "items": {"type": "object", "properties": {"sku": {"type": "string"}, "qtd": {"type": "integer"}}}}}}}}}}
    return {"openapi": "3.0.3", "info": {"title": "ERP Gigante API", "version": "9.0"},
            "components": {"securitySchemes": {"chave": {"type": "apiKey", "in": "query", "name": "api_key"}}},
            "security": [{"chave": []}], "paths": paths}


SPEC_GIGANTE = _spec_gigante()


class Gigante(Base):
    spec = SPEC_GIGANTE

    def rota(self, metodo):
        if self.q.get("api_key") != CHAVE_GIGANTE:
            return self.enviar(401, _erro("api_key ausente ou inválida"))
        if metodo != "GET":
            return self.enviar(405, _erro("só GET"), {"Allow": "GET"})
        if self.caminho == "/relatorios/vendas":
            ini, fim = self.q.get("inicio", ""), self.q.get("fim", "")
            if not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", ini) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", fim)) or ini > fim:
                return self.enviar(400, _erro("período inválido: use inicio <= fim, AAAA-MM-DD"))
            return self.enviar(200, {"inicio": ini, "fim": fim, "total_vendas": 1234.5, "quantidade": 42})
        if self.caminho == "/relatorios/estoque":
            return self.enviar(200, [{"sku": "A1", "qtd": 2}, {"sku": "B7", "qtd": 0}])
        m = re.fullmatch(r"/cadastros/recurso(\d{3})(?:/(\d+))?", self.caminho)
        if m and 1 <= int(m.group(1)) <= 99:
            item = {"id": int(m.group(2) or 1), "descricao": f"recurso {m.group(1)}"}
            return self.enviar(200, item if m.group(2) else [item])
        return self.enviar(404, _erro("rota não existe"))


# ══════════════════════════════════════════════════════════════════════════════

APIS = {"pedidos": Pedidos, "clientes": Clientes, "gigante": Gigante}
PORTAS = {"pedidos": 8771, "clientes": 8772, "gigante": 8773}


def subir(nome: str, porta: int = 0):
    """Sobe a API em segundo plano. Devolve (servidor, base_url). A base da API clientes já tem /v1."""
    h = type(nome, (APIS[nome],), {"dados": {}})
    srv = ThreadingHTTPServer(("127.0.0.1", porta), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    return srv, base


if __name__ == "__main__":
    for nome, porta in PORTAS.items():
        _, base = subir(nome, porta)
        print(f"{nome:9s} {base}/openapi.json")
    print("Ctrl+C para parar.")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
