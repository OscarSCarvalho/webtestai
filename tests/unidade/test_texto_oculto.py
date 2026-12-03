"""
Elemento com texto escondido por CSS dentro (visto no WebTable do automationtesting, angular ui-grid:
"Email" + contador de ordenação oculto). O :text-is do Playwright compara o texto inteiro e não achava;
o mapeador marca texto_oculto e o localizador passa a procurar pelo filho com o texto exato.
Elementos normais continuam com o localizador de sempre (fotografias iguais).
"""
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PAGINA = """<html><body>
<div role="columnheader"><div role="button" onclick="1">
  <span>Email</span><span style="visibility:hidden"><i>&nbsp;</i><sub>NaN</sub></span>
</div></div>
<button>Salvar</button>
<button style="text-transform:uppercase">Entrar</button>
<a href="#x">Contato<span style="display:none">(3)</span></a>
</body></html>"""


class _Q(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def test_texto_oculto_gera_localizador_que_acha(tmp_path):
    from playwright.sync_api import sync_playwright
    from modalidades.web.mapeador import scrape
    from modalidades.web.geradores.cypress import _cy_target
    (tmp_path / "index.html").write_text(PAGINA, encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Q, directory=str(tmp_path)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    try:
        res = scrape(url=url, browser_name="chromium", headless=True, extra_pages=[], login=None)
        por_texto = {e.text: e for e in res.elements if e.text}
        email, salvar, entrar = por_texto["Email"], por_texto["Salvar"], por_texto["ENTRAR"]
        assert email.texto_oculto and not salvar.texto_oculto and not entrar.texto_oculto
        assert email.best_locator() == 'css=div:has(> *:text-is("Email")) >> visible=true >> nth=0'
        assert salvar.best_locator() == 'css=button:text-is("Salvar") >> visible=true >> nth=0'
        assert _cy_target(email.best_locator(), False).startswith('cy.get("div:visible").filter(')
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page()
            pg.goto(url)
            for e in (email, salvar):
                assert pg.locator(e.best_locator()[4:]).count() == 1, e.best_locator()
            b.close()
    finally:
        srv.shutdown()
