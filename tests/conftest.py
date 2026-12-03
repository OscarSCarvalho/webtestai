"""
Configuração comum dos testes da própria ferramenta.

  python -m pytest tests                  # tudo (inclui os testes lentos, que abrem navegador)
  python -m pytest tests -m "not lento"   # só os rápidos
  python -m pytest tests --atualizar-fotografias   # regrava as fotografias (use só de propósito)
"""
import functools
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
PACOTE = RAIZ / "webtestai"
SITES = Path(__file__).resolve().parent / "regressao_web" / "sites"
if str(PACOTE) not in sys.path:
    sys.path.insert(0, str(PACOTE))


def pytest_addoption(parser):
    parser.addoption("--atualizar-fotografias", action="store_true", default=False,
                     help="Regrava as fotografias dos testes gerados em vez de comparar")


@pytest.fixture(scope="session")
def cofre_de_teste(tmp_path_factory):
    return tmp_path_factory.mktemp("cofre") / "segredos.yaml"


@pytest.fixture(autouse=True)
def massa_de_fabrica(monkeypatch, tmp_path, cofre_de_teste):
    """Ignora a massa salva pela interface (config/massa.yaml): os testes usam sempre a de fábrica.
    O cofre de senhas também é um arquivo temporário: os testes nunca tocam no config/segredos.yaml real."""
    import core.scope as scope
    import nucleo.segredos as segredos
    monkeypatch.setattr(scope, "MASSA_FILE", tmp_path / "massa_inexistente.yaml")
    import nucleo.armazenamento as armazenamento
    monkeypatch.setattr(segredos, "ARQUIVO", cofre_de_teste)
    monkeypatch.setattr(armazenamento, "ARQUIVO", tmp_path / "dados" / "webtestai.db")   # banco também é temporário


class _Silencioso(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def servidores():
    """Sobe um servidor local por site, em porta livre. Devolve {site: base_url}."""
    ativos, bases = [], {}
    for pasta in sorted(p for p in SITES.iterdir() if p.is_dir()):
        handler = functools.partial(_Silencioso, directory=str(pasta))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ativos.append(srv)
        bases[pasta.name] = f"http://127.0.0.1:{srv.server_address[1]}"
    yield bases
    for srv in ativos:
        srv.shutdown()


_GERADOS = {}


def gerar_execucao(nome, servidores, pasta_base: Path) -> tuple[Path, str]:
    """Roda o fluxo real (mapeamento + validador + gerador Robot) com a IA simulada.
    Depois gera Playwright e Cypress a partir do mesmo plano, como a interface faz.
    Devolve (pasta da execução, base_url). O resultado é reaproveitado na sessão."""
    if nome in _GERADOS:
        return _GERADOS[nome]
    from regressao_web.cenarios import CENARIOS
    import main as m
    from ia import adaptador
    from nucleo.contratos import RespostaIA
    from modules.exporters import regenerate

    site, escopo_fn, plano_fn, _ = CENARIOS[nome]
    base = servidores[site]
    pasta = pasta_base / nome
    pasta.mkdir(parents=True, exist_ok=True)
    escopo = pasta.parent / f"escopo_{nome}.yaml"
    escopo.write_text(yaml.safe_dump(escopo_fn(base), allow_unicode=True), encoding="utf-8")

    class Simulado:
        """Provedor de IA simulado: devolve o plano fixo do cenário (sem rede, sem custo)."""
        NOME = "simulado"
        disponivel = staticmethod(lambda: True)
        descricao = staticmethod(lambda: "IA simulada (testes)")
        planejar = staticmethod(lambda pedido: RespostaIA(plano=plano_fn(pedido.inventario.fonte, base),
                                                          provedor="simulado"))

    adaptador.usar(Simulado)
    try:
        m.main(escopo=str(escopo), no_report=True, so_plano=True, saida=str(pasta), framework="robot")
    finally:
        adaptador.usar(None)
    assert (pasta / "plano.json").exists(), f"{nome}: o fluxo não gerou plano.json"
    for fw in ("playwright", "cypress"):
        regenerate(pasta, fw)
    _GERADOS[nome] = (pasta, base)
    return _GERADOS[nome]


@pytest.fixture(scope="session")
def execucoes(servidores, tmp_path_factory):
    base = tmp_path_factory.mktemp("execucoes")
    return lambda nome: gerar_execucao(nome, servidores, base)


# ── API (Fase 3) ─────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def api_local():
    """Loja API local (tests/regressao_api/servidor_api.py) em porta livre. Devolve a base_url."""
    from regressao_api.servidor_api import subir
    srv, base = subir()
    yield base
    srv.shutdown()


_GERADOS_API = {}


def gerar_execucao_api(nome, base, pasta_base: Path) -> tuple[Path, str]:
    """Fluxo real da API (OpenAPI + validador + gerador Robot) com a IA simulada; depois o pytest
    a partir do mesmo plano, como a interface faz ao trocar de framework."""
    if nome in _GERADOS_API:
        return _GERADOS_API[nome]
    from regressao_api.cenarios import CENARIOS
    import main as m
    from ia import adaptador
    from nucleo.contratos import RespostaIA
    from modalidades.api.geradores import regenerate

    escopo_fn, plano_fn, _ = CENARIOS[nome]
    pasta = pasta_base / nome
    pasta.mkdir(parents=True, exist_ok=True)
    escopo = pasta.parent / f"escopo_{nome}.yaml"
    escopo.write_text(yaml.safe_dump(escopo_fn(base), allow_unicode=True), encoding="utf-8")

    class Simulado:
        NOME = "simulado"
        disponivel = staticmethod(lambda: True)
        descricao = staticmethod(lambda: "IA simulada (testes)")
        planejar = staticmethod(lambda pedido: RespostaIA(plano=plano_fn(pedido.inventario.fonte, base),
                                                          provedor="simulado"))

    adaptador.usar(Simulado)
    try:
        m.main(escopo=str(escopo), no_report=True, so_plano=True, saida=str(pasta), framework="robot")
    finally:
        adaptador.usar(None)
    assert (pasta / "plano.json").exists(), f"{nome}: o fluxo não gerou plano.json"
    regenerate(pasta, "pytest")
    _GERADOS_API[nome] = (pasta, base)
    return _GERADOS_API[nome]


@pytest.fixture(scope="session")
def execucoes_api(api_local, tmp_path_factory):
    base = tmp_path_factory.mktemp("execucoes_api")
    return lambda nome: gerar_execucao_api(nome, api_local, base)
