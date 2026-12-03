"""
API local de teste (só biblioteca padrão do Python): uma "Loja API" pequena com login por token,
CRUD de itens e o próprio OpenAPI em /openapi.json. Serve para a suíte e para os exemplos.

  python tests/regressao_api/servidor_api.py          # sobe em http://127.0.0.1:8770
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PASTA = Path(__file__).resolve().parent
TOKENS = {"token-fixo"}                     # aceito sempre (autenticação configurada no escopo)


class Loja:
    def __init__(self):
        self.itens, self.proximo, self.trava = {}, 1, threading.Lock()


class Handler(BaseHTTPRequestHandler):
    loja: Loja = None

    def log_message(self, *args):
        pass

    def _enviar(self, status, corpo=None, cabecalhos=None):
        dados = b"" if corpo is None else json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        if corpo is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        for k, v in (cabecalhos or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _corpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return None

    def _autenticado(self):
        auth = self.headers.get("Authorization", "")
        return auth.startswith("Bearer ") and (auth[7:] in TOKENS or auth[7:].startswith("tok-"))

    def _rota(self, metodo):
        caminho, _, consulta = self.path.partition("?")
        caminho = caminho.rstrip("/") or "/"
        loja = self.loja
        if caminho == "/openapi.json" and metodo == "GET":
            return self._enviar(200, json.loads((PASTA / "openapi.json").read_text(encoding="utf-8")))
        if caminho == "/saude" and metodo == "GET":
            return self._enviar(200, {"status": "ok", "versao": "1.0"})
        if caminho == "/login" and metodo == "POST":
            c = self._corpo() or {}
            if c.get("usuario") == "oscar" and c.get("senha") == "secret":
                return self._enviar(200, {"token": "tok-oscar", "expira_em": 3600})
            return self._enviar(401, {"erro": "credenciais inválidas"})
        if caminho == "/itens" and metodo == "GET":
            filtro = dict(p.split("=", 1) for p in consulta.split("&") if "=" in p).get("nome", "")
            return self._enviar(200, [i for i in loja.itens.values() if filtro.lower() in i["nome"].lower()])
        if caminho == "/itens" and metodo == "POST":
            if not self._autenticado():
                return self._enviar(401, {"erro": "não autenticado"})
            c = self._corpo()
            if not isinstance(c, dict) or not isinstance(c.get("nome"), str) or not isinstance(c.get("preco"), (int, float)):
                return self._enviar(422, {"erro": "nome e preco são obrigatórios"})
            with loja.trava:
                item = {"id": loja.proximo, "nome": c["nome"], "preco": c["preco"]}
                loja.itens[item["id"]] = item
                loja.proximo += 1
            return self._enviar(201, item, {"Location": f"/itens/{item['id']}"})
        m = re.fullmatch(r"/itens/(\d+)", caminho)
        if m:
            iid = int(m.group(1))
            if metodo in ("PUT", "DELETE") and not self._autenticado():
                return self._enviar(401, {"erro": "não autenticado"})
            if iid not in loja.itens:
                return self._enviar(404, {"erro": "item não encontrado"})
            if metodo == "GET":
                return self._enviar(200, loja.itens[iid])
            if metodo == "PUT":
                c = self._corpo() or {}
                loja.itens[iid].update({k: c[k] for k in ("nome", "preco") if k in c})
                return self._enviar(200, loja.itens[iid])
            if metodo == "DELETE":
                del loja.itens[iid]
                return self._enviar(204)
        permitidos = {"/saude": "GET", "/login": "POST", "/itens": "GET, POST", "/openapi.json": "GET"}.get(
            caminho, "GET, PUT, DELETE" if m else "")
        if permitidos:
            return self._enviar(405, {"erro": "método não permitido"}, {"Allow": permitidos})
        return self._enviar(404, {"erro": "rota não existe"})

    def do_GET(self):
        self._rota("GET")

    def do_POST(self):
        self._rota("POST")

    def do_PUT(self):
        self._rota("PUT")

    def do_DELETE(self):
        self._rota("DELETE")

    def __getattr__(self, nome):
        """Qualquer outro método HTTP (PATCH, TRACE, QUERY...) responde 405 em vez de 501."""
        if nome.startswith("do_"):
            return lambda: self._rota(nome[3:])
        raise AttributeError(nome)


def subir(porta: int = 0):
    """Sobe em segundo plano. Devolve (servidor, base_url)."""
    handler = type("H", (Handler,), {"loja": Loja()})
    srv = ThreadingHTTPServer(("127.0.0.1", porta), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


if __name__ == "__main__":
    srv, base = subir(8770)
    print(f"Loja API em {base}  (OpenAPI: {base}/openapi.json). Ctrl+C para parar.")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
