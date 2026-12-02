"""
Execução pela fila (Fase 2), como a interface faz: Rodar enfileira, o trabalhador (processo
separado) roda e grava o resultado no banco. Usa a loja, que tem login: prova também que a
senha chega aos testes pela variável de ambiente, vinda do cofre.
"""
import shutil
import time

import pytest

from regressao_web.cenarios import CENARIOS


@pytest.mark.lento
@pytest.mark.parametrize("framework", ["robot", "playwright"])
def test_fila_roda_a_loja_com_login(framework, execucoes, tmp_path):
    from nucleo import armazenamento, fila
    origem, _ = execucoes("loja")
    pasta = tmp_path / f"loja_{framework}"
    shutil.copytree(origem, pasta)

    eid = fila.enfileirar(pasta, framework)
    limite = time.time() + 240
    while time.time() < limite:
        e = armazenamento.obter(eid)
        if e["status"] in ("concluida", "falhou", "cancelada"):
            break
        fila.garantir_trabalhador()          # como a tela faz a cada atualização
        time.sleep(1)
    e = armazenamento.obter(eid)
    log = fila.ler_log(pasta, 60)
    assert e["status"] == "concluida", f"status {e['status']}\n{log}"
    assert (e["total"], e["falhou"]) == (CENARIOS["loja"][3], 0), log
    assert (pasta / "relatorio.html").exists()
