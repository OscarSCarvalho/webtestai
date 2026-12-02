"""
Execução real dos testes gerados contra os sites locais.

Abre navegador de verdade, por isso é marcado como "lento":
  python -m pytest tests -m "not lento"   # pula estes
  python -m pytest tests -m lento         # só estes

Cypress só roda se estiver instalado (webtestai/cypress_runner com npm install);
sem ele, o teste confere ao menos a sintaxe do arquivo gerado com o Node.
"""
import shutil
import subprocess

import pytest

from regressao_web.cenarios import CENARIOS

ARQUIVO = {"robot": "scenarios.robot", "playwright": "test_cenarios.py", "cypress": "cenarios.cy.js"}


def _rodar(nome, framework, execucoes, tmp_path):
    from modules.executor import execute_any, read_results, cypress_installed
    origem, _ = execucoes(nome)
    pasta = tmp_path / f"{nome}_{framework}"          # cópia: cada framework roda isolado
    shutil.copytree(origem, pasta)
    if framework == "cypress" and not cypress_installed():
        pytest.skip("Cypress não instalado nesta máquina")
    execute_any(framework, pasta / ARQUIVO[framework], pasta, "chromium", False)
    return read_results(pasta, framework), (pasta / "execucao.log")


@pytest.mark.lento
@pytest.mark.parametrize("framework", ["robot", "playwright", "cypress"])
@pytest.mark.parametrize("nome", list(CENARIOS))
def test_todos_passam(nome, framework, execucoes, tmp_path):
    resultados, log = _rodar(nome, framework, execucoes, tmp_path)
    esperado = CENARIOS[nome][3]
    falhas = [f"{r['nome']}: {r['mensagem'][:200]}" for r in resultados if not r["passou"]]
    assert len(resultados) == esperado, \
        f"{nome}/{framework}: esperava {esperado} resultados, veio {len(resultados)}. Log: {log}"
    assert not falhas, f"{nome}/{framework} falhou:\n" + "\n".join(falhas)


@pytest.mark.parametrize("nome", list(CENARIOS))
def test_sintaxe_cypress(nome, execucoes):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node não encontrado")
    pasta, _ = execucoes(nome)
    proc = subprocess.run([node, "--check", str(pasta / "cenarios.cy.js")], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
