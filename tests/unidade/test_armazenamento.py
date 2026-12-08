"""Fase 2: histórico no SQLite e fila de execução (sem abrir navegador)."""
import json
import os
import shutil
from pathlib import Path

import yaml

from nucleo import armazenamento, fila

JUNIT = """<?xml version="1.0"?><testsuites><testsuite name="s">
<testcase name="test_login_valido" time="1.5"/>
<testcase name="test_login_invalido" time="0.7"><failure message="esperava erro"/></testcase>
</testsuite></testsuites>"""


def _pasta(tmp_path, nome="site_x_20260101_120000", com_resultado=False):
    p = tmp_path / "reports" / nome
    p.mkdir(parents=True)
    (p / "escopo.yaml").write_text(yaml.safe_dump({"url": "https://loja.exemplo.com/"}), encoding="utf-8")
    (p / "uso_ia.json").write_text(json.dumps({"tokens_entrada": 1200, "tokens_saida": 300}), encoding="utf-8")
    (p / "plano.json").write_text(json.dumps({"cenarios": [{"nome": "Login Válido"}, {"nome": "Login Inválido"}]}),
                                  encoding="utf-8")
    if com_resultado:
        (p / "test_cenarios.py").write_text("", encoding="utf-8")
        (p / "junit.xml").write_text(JUNIT, encoding="utf-8")
    return p


def test_fila_pega_um_por_vez_em_ordem_e_guarda_resultado(tmp_path):
    a = armazenamento.criar_execucao(_pasta(tmp_path, "a"), "robot", {"x": 1})
    b = armazenamento.criar_execucao(_pasta(tmp_path, "b"), "playwright", {"x": 2})
    primeira = armazenamento.pegar_proxima(pid=111)
    assert primeira["id"] == a and armazenamento.obter(a)["status"] == "rodando"
    assert armazenamento.pegar_proxima(pid=222)["id"] == b
    assert armazenamento.pegar_proxima(pid=333) is None              # fila vazia

    armazenamento.concluir(a, "concluida", [{"nome": "ok", "passou": True, "tempo": 1.0, "mensagem": ""},
                                             {"nome": "ko", "passou": False, "tempo": 2.0, "mensagem": "x"}])
    e = armazenamento.obter(a)
    assert (e["status"], e["total"], e["passou"], e["falhou"]) == ("concluida", 2, 1, 1)
    assert (e["tokens_entrada"], e["tokens_saida"]) == (1200, 300)
    assert [r["nome"] for r in armazenamento.resultados(a)] == ["ok", "ko"]
    assert armazenamento.listar()[0]["projeto"] == "loja.exemplo.com"


def test_importa_testes_antigos_uma_vez(tmp_path):
    _pasta(tmp_path, "antigo", com_resultado=True)
    _pasta(tmp_path, "so_plano")                                       # sem resultado: fica de fora
    assert armazenamento.importar_pastas(tmp_path / "reports") == 1
    assert armazenamento.importar_pastas(tmp_path / "reports") == 0
    e = armazenamento.listar()[0]
    assert (e["framework"], e["status"], e["passou"], e["falhou"]) == ("playwright", "concluida", 1, 1)


def test_importa_mobile_com_tipo_framework_e_nome_do_app(tmp_path):
    p = _pasta(tmp_path, "mda_20261207_210756", com_resultado=True)
    (p / "test_cenarios.py").unlink()
    (p / "test_mobile.py").write_text("", encoding="utf-8")
    (p / "escopo.yaml").write_text(yaml.safe_dump({"url": "dados/apps/mda-2.3.0-27.apk", "modalidade": "mobile"}),
                                   encoding="utf-8")
    assert armazenamento.importar_pastas(tmp_path / "reports") == 1
    e = armazenamento.listar()[0]
    assert (e["modalidade"], e["framework"], e["projeto"]) == ("mobile", "pytest", "mda-2.3.0-27")


def test_execucao_orfa_vira_falhou(tmp_path):
    eid = armazenamento.criar_execucao(_pasta(tmp_path), "robot", {})
    armazenamento.pegar_proxima(pid=2_000_000_000)                    # pid que não existe
    fila.recolher_orfas()
    assert armazenamento.obter(eid)["status"] == "falhou"
    assert "interrompida" in fila.ler_log(Path(armazenamento.obter(eid)["pasta"]))


def test_cancelar_antes_de_comecar(tmp_path):
    eid = armazenamento.criar_execucao(_pasta(tmp_path), "robot", {})
    fila.cancelar(eid)
    assert armazenamento.obter(eid)["status"] == "cancelada"
    assert armazenamento.pegar_proxima(pid=os.getpid()) is None


def test_processo_vivo():
    assert fila.processo_vivo(os.getpid())
    assert not fila.processo_vivo(2_000_000_000)
    assert not fila.processo_vivo(None)


def test_nenhuma_senha_no_banco(tmp_path):
    p = _pasta(tmp_path)
    from nucleo.segredos import proteger_escopo
    (p / "escopo.yaml").write_text(yaml.safe_dump(proteger_escopo(
        {"url": "https://loja.exemplo.com/", "login": {"usuario": "u", "senha": "Senha!Secreta"}})), encoding="utf-8")
    armazenamento.criar_execucao(p, "robot", {})
    assert b"Senha!Secreta" not in Path(armazenamento.ARQUIVO).read_bytes()
    shutil.rmtree(p)
