"""
Fotografia dos testes gerados.

Para cada cenário, roda o fluxo real (mapeamento + plano simulado + validador + geradores)
e compara os arquivos gerados com a fotografia guardada em fotografias/<cenário>/.
Qualquer diferença, por menor que seja, falha o teste e mostra o trecho que mudou.

Quando uma mudança for intencional, regrave com:
  python -m pytest tests/regressao_web --atualizar-fotografias
e confira a diferença no Git antes de commitar.
"""
import difflib
import json
from pathlib import Path

import pytest

from regressao_web.cenarios import CENARIOS

FOTOS = Path(__file__).resolve().parent / "fotografias"
ARQUIVOS = ["plano.json", "scenarios.robot", "test_cenarios.py", "conftest.py", "cenarios.cy.js"]


def _normalizar(texto: str, base: str) -> str:
    return texto.replace(base, "{BASE}")


@pytest.mark.parametrize("nome", list(CENARIOS))
def test_plano_validado(nome, execucoes):
    pasta, _ = execucoes(nome)
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    esperado = CENARIOS[nome][3]
    assert len(plano["cenarios"]) == esperado, \
        f"{nome}: esperava {esperado} cenários após o validador, veio {len(plano['cenarios'])}"


def test_cenario_inventado_vira_nao_coberto(execucoes):
    pasta, _ = execucoes("loja")
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    assert [n["fluxo"] for n in plano["nao_cobertos"]] == ["pagamento"]


@pytest.mark.parametrize("arquivo", ARQUIVOS)
@pytest.mark.parametrize("nome", list(CENARIOS))
def test_fotografia(nome, arquivo, execucoes, request):
    pasta, base = execucoes(nome)
    gerado = _normalizar((pasta / arquivo).read_text(encoding="utf-8"), base)
    foto = FOTOS / nome / arquivo
    if request.config.getoption("--atualizar-fotografias"):
        foto.parent.mkdir(parents=True, exist_ok=True)
        foto.write_text(gerado, encoding="utf-8")
        pytest.skip("fotografia regravada")
    assert foto.exists(), f"Sem fotografia para {nome}/{arquivo}. Rode com --atualizar-fotografias."
    esperado = foto.read_text(encoding="utf-8")
    if gerado != esperado:
        diff = "".join(difflib.unified_diff(esperado.splitlines(True), gerado.splitlines(True),
                                            "fotografia", "gerado agora", n=2))
        pytest.fail(f"{nome}/{arquivo} mudou em relação à fotografia:\n{diff[:4000]}")
