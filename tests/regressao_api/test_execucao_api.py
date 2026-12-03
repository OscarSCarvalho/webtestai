"""
Execução real dos testes de API gerados contra a Loja API local (Robot e pytest),
inclusive o fluxo criar → consultar → apagar com guardar_como, e pela fila, como a interface faz.
"""
import shutil
import time

import pytest

from regressao_api.cenarios import CENARIOS


@pytest.mark.lento
@pytest.mark.parametrize("framework", ["robot", "pytest"])
@pytest.mark.parametrize("nome", list(CENARIOS))
def test_testes_de_api_passam(nome, framework, execucoes_api, tmp_path):
    from modalidades.api.geradores import FRAMEWORKS
    from modalidades.api.motor import execute_any
    from nucleo.resultados import read_results
    origem, _ = execucoes_api(nome)
    pasta = tmp_path / nome
    shutil.copytree(origem, pasta)
    execute_any(framework, pasta / FRAMEWORKS[framework]["arquivo"], pasta)
    res = read_results(pasta, framework)
    falhas = [f"{r['nome']}: {r['mensagem']}" for r in res if not r["passou"]]
    log = (pasta / "execucao.log").read_text(encoding="utf-8")
    assert len(res) == CENARIOS[nome][2], log[-3000:]
    assert not falhas, "\n".join(falhas)
    for saida in ("output.xml", "junit.xml", "execucao.log"):       # o Robot grava os cabeçalhos enviados
        if (pasta / saida).exists():
            assert "token-fixo" not in (pasta / saida).read_text(encoding="utf-8"), saida


@pytest.mark.lento
@pytest.mark.parametrize("framework", ["robot", "pytest"])
def test_fila_roda_api(framework, execucoes_api, tmp_path):
    from nucleo import armazenamento, fila
    origem, _ = execucoes_api("token_fixo")
    pasta = tmp_path / f"token_{framework}"
    shutil.copytree(origem, pasta)
    eid = fila.enfileirar(pasta, framework)
    limite = time.time() + 120
    while time.time() < limite and armazenamento.obter(eid)["status"] not in ("concluida", "falhou", "cancelada"):
        fila.garantir_trabalhador()
        time.sleep(0.5)
    e = armazenamento.obter(eid)
    assert e["modalidade"] == "api"
    assert e["status"] == "concluida", fila.ler_log(pasta, 60)
    assert (e["total"], e["falhou"]) == (1, 0), fila.ler_log(pasta, 60)
    assert "POST /itens" in (pasta / "relatorio.html").read_text(encoding="utf-8")


@pytest.mark.lento
def test_checagem_de_contrato_schemathesis(execucoes_api, tmp_path):
    """Opcional: só roda se o Schemathesis estiver instalado."""
    from modalidades.api.motor import rodar_contrato, schemathesis_instalado
    from nucleo.relatorio import build_report
    if not schemathesis_instalado():
        pytest.skip("Schemathesis não instalado (opcional)")
    origem, _ = execucoes_api("token_fixo")
    pasta = tmp_path / "contrato"
    shutil.copytree(origem, pasta)
    assert rodar_contrato(pasta) is not None
    log = (pasta / "schemathesis.log").read_text(encoding="utf-8")
    assert "API Operations" in log and "token-fixo" not in log
    execute = __import__("modalidades.api.motor", fromlist=["execute_any"]).execute_any
    execute("pytest", pasta / "test_api.py", pasta)
    assert "Checagem de contrato" in build_report(pasta, "pytest").read_text(encoding="utf-8")
