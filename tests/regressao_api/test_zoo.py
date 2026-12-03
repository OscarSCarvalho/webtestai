"""
Estresse da modalidade API, camada 1: o zoológico (zoo.py) com planos no formato real do Gemini.

  - o validador deixa passar exatamente os cenários bons e explica os ruins;
  - Robot e pytest, a partir do mesmo plano, dão o MESMO resultado e passam tudo;
  - nenhum segredo (chave, senha, Basic codificado, token do login) sobra em nenhuma saída;
  - API gigante: a IA recebe só as operações ligadas aos fluxos.

Cada execução sobe a API do zero (estado limpo) e aponta os testes para ela com WEBTESTAI_API_URL,
sem gerar de novo: é também a prova de que essa variável funciona.
"""
import base64
import contextlib
import io
import json
import shutil

import pytest
import yaml

from regressao_api import zoo
from regressao_api.cenarios_zoo import CENARIOS_ZOO

_GERADOS = {}
SEGREDOS = ["chave-zoo", "admin123", "chave-gigante", base64.b64encode(b"admin:admin123").decode()]


def _base_da(api_zoo: str, base: str) -> str:
    return base + ("/v1" if api_zoo == "clientes" else "")


def gerar(nome, pasta_base):
    if nome in _GERADOS:
        return _GERADOS[nome]
    import main as m
    from ia import adaptador
    from nucleo.contratos import RespostaIA
    from modalidades.api.geradores import regenerate
    api_zoo, escopo_fn, plano_fn, _ = CENARIOS_ZOO[nome]
    srv, base = zoo.subir(api_zoo)
    try:
        pasta = pasta_base / nome
        escopo = pasta_base / f"escopo_{nome}.yaml"
        escopo.write_text(yaml.safe_dump(escopo_fn(base), allow_unicode=True), encoding="utf-8")

        class Simulado:
            NOME = "simulado"
            disponivel = staticmethod(lambda: True)
            descricao = staticmethod(lambda: "IA simulada (zoológico)")
            planejar = staticmethod(lambda pedido: RespostaIA(plano=plano_fn(pedido.inventario.fonte, base),
                                                              provedor="simulado"))
        adaptador.usar(Simulado)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                m.main(escopo=str(escopo), no_report=True, so_plano=True, saida=str(pasta), framework="robot")
        finally:
            adaptador.usar(None)
        regenerate(pasta, "pytest")
    finally:
        srv.shutdown()
    _GERADOS[nome] = pasta
    return pasta


@pytest.fixture(scope="module")
def zoo_gerado(tmp_path_factory):
    base = tmp_path_factory.mktemp("zoo")
    return lambda nome: gerar(nome, base)


@pytest.mark.parametrize("nome", list(CENARIOS_ZOO))
def test_validador_no_zoo(nome, zoo_gerado):
    plano = json.loads((zoo_gerado(nome) / "plano.json").read_text(encoding="utf-8"))
    assert len(plano["cenarios"]) == CENARIOS_ZOO[nome][3], [n["motivo"] for n in plano["nao_cobertos"]]
    for c in plano["cenarios"]:
        for p in c["passos"]:
            assert not (p["acao"] == "requisitar" and "variavel" in p), "variavel sobrou no requisitar"


def test_corpo_aninhado_lista_e_tipos(zoo_gerado):
    plano = json.loads((zoo_gerado("pedidos") / "plano.json").read_text(encoding="utf-8"))
    corpo = json.loads(plano["cenarios"][0]["passos"][0]["corpo"])
    assert corpo["cliente"] == {"nome": "${NOME}", "email": "teste${UNICO}@zoo.com"}
    assert corpo["itens"] == [{"sku": "A1", "qtd": 2}, {"sku": "B2", "qtd": 1}]
    assert corpo["urgente"] is True and corpo["tipo"] == "expresso"
    listar = plano["cenarios"][1]["passos"][2]
    assert {x["nome"] for x in listar["parametros"]} == {"status", "X-Correlacao", "pagina"} and "corpo" not in listar


def test_api_gigante_manda_so_o_que_importa(zoo_gerado):
    from modalidades.api.catalogo import conteudo_ia, MAX_OPERACOES_IA
    from core.scope import load_scope
    pasta = zoo_gerado("gigante")
    api = json.loads((pasta / "operacoes.json").read_text(encoding="utf-8"))
    texto = conteudo_ia(api, load_scope(str(pasta / "escopo.yaml")))
    assert len(api["operacoes"]) == 200
    assert texto.count('"uid"') == MAX_OPERACOES_IA
    assert "/relatorios/vendas" in texto and "/relatorios/estoque" in texto


@pytest.mark.lento
@pytest.mark.parametrize("nome", list(CENARIOS_ZOO))
def test_robot_e_pytest_dao_o_mesmo_resultado(nome, zoo_gerado, tmp_path, monkeypatch):
    from modalidades.api.geradores import FRAMEWORKS
    from modalidades.api.motor import execute_any
    from nucleo.resultados import read_results
    origem = zoo_gerado(nome)
    api_zoo = CENARIOS_ZOO[nome][0]
    resultados = {}
    for fw in ("robot", "pytest"):
        pasta = tmp_path / fw
        shutil.copytree(origem, pasta)
        srv, base = zoo.subir(api_zoo)                       # estado limpo em cada framework
        monkeypatch.setenv("WEBTESTAI_API_URL", _base_da(api_zoo, base))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                execute_any(fw, pasta / FRAMEWORKS[fw]["arquivo"], pasta)
        finally:
            srv.shutdown()
        res = read_results(pasta, fw)
        falhas = [f"{r['nome']}: {r['mensagem']}" for r in res if not r["passou"]]
        assert len(res) == CENARIOS_ZOO[nome][3], (pasta / "execucao.log").read_text(encoding="utf-8")[-3000:]
        assert not falhas, f"{fw}:\n" + "\n".join(falhas)
        resultados[fw] = {r["nome"]: r["passou"] for r in res}
        for arq in pasta.iterdir():                          # nenhum segredo em nada, nem codificado
            if arq.is_file() and arq.suffix in (".xml", ".log", ".json", ".yaml", ".robot", ".py"):
                texto = arq.read_text(encoding="utf-8", errors="ignore")
                for segredo in SEGREDOS:
                    assert segredo not in texto, f"{segredo!r} apareceu em {fw}/{arq.name}"
    assert resultados["robot"] == resultados["pytest"]
