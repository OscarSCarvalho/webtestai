"""
Fotografia dos testes de API gerados (mesma ideia da Web): o fluxo real (OpenAPI + plano
simulado + validador + geradores) tem que gerar exatamente os arquivos guardados em fotografias/.
Mudança intencional: python -m pytest tests/regressao_api --atualizar-fotografias
"""
import difflib
import json
from pathlib import Path

import pytest

from regressao_api.cenarios import CENARIOS

FOTOS = Path(__file__).resolve().parent / "fotografias"
ARQUIVOS = ["plano.json", "api.robot", "test_api.py", "contratos.json"]


@pytest.mark.parametrize("nome", list(CENARIOS))
def test_plano_validado(nome, execucoes_api):
    pasta, _ = execucoes_api(nome)
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    assert len(plano["cenarios"]) == CENARIOS[nome][2]


def test_validador_explica_o_que_descartou(execucoes_api):
    pasta, _ = execucoes_api("loja_api")
    motivos = [n["motivo"] for n in json.loads((pasta / "plano.json").read_text(encoding="utf-8"))["nao_cobertos"]]
    assert any("OP99" in m and "não existe" in m for m in motivos)
    assert any("${id_nao_existe}" in m and "antes de ser guardada" in m for m in motivos)
    assert any("nenhuma verificação" in m for m in motivos)


def test_token_do_escopo_nao_aparece_em_nenhum_arquivo(execucoes_api):
    pasta, _ = execucoes_api("token_fixo")
    for nome in ("escopo.yaml", "plano.json", "api.robot", "test_api.py", "contratos.json", "operacoes.json"):
        arq = pasta / nome
        if arq.exists():
            assert "token-fixo" not in arq.read_text(encoding="utf-8", errors="ignore"), arq.name


@pytest.mark.parametrize("arquivo", ARQUIVOS)
@pytest.mark.parametrize("nome", list(CENARIOS))
def test_fotografia_api(nome, arquivo, execucoes_api, request):
    pasta, base = execucoes_api(nome)
    from regressao_api.cenarios import OPENAPI
    gerado = (pasta / arquivo).read_text(encoding="utf-8").replace(base, "{BASE}").replace(OPENAPI, "{OPENAPI}")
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
