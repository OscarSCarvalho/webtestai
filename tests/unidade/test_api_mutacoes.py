"""
Estresse da modalidade API, camada 2: o validador bombardeado.

Pega os planos bons (Loja API e zoológico) e gera centenas de versões estragadas de propósito,
imitando tudo o que uma IA pode devolver de errado: campo faltando, tipo trocado, lista no lugar de
texto, operação inventada, variável com nome errado, passos fora de ordem, lixo em unicode, plano
que nem é um dicionário. Regras que não podem quebrar nunca:

  1. o validador nunca levanta exceção: ou corrige, ou descarta explicando o motivo;
  2. todo cenário que sobra é coerente (operação existe, variável guardada antes, tem verificação,
     nada que altere dados fora de ambiente de teste);
  3. o que sobra sempre vira Robot e pytest válidos (o .robot abre no Robot e o .py compila).

Determinístico (semente fixa): uma falha aqui sempre se repete igual.
"""
import copy
import json
import random

import pytest

from modalidades.api import mapeador, validador
from modalidades.api.catalogo import ACOES, VERIFICACOES

SEMENTE, RODADAS = 20261203, 1500
LIXO = [None, 0, -1, 3.5, True, "", " ", "OP", "op1", "${", "${}", "${nada}", "${NOME", "}", "=;=;", "\n\t",
        "çãõ 🤖", "a" * 300, [], {}, [1, 2], {"a": 1}, [{"nome": 1}], [{"campo": None, "valor": {}}], "x=1; y", "=valor"]


def _planos_bons():
    from regressao_api import zoo
    from regressao_api.cenarios import OPENAPI, plano_loja_api, escopo_loja_api
    from regressao_api.cenarios_zoo import CENARIOS_ZOO
    saida = [(mapeador.mapear(OPENAPI), plano_loja_api(None, "http://x"), escopo_loja_api("http://x"))]
    for nome, (api_zoo, escopo_fn, plano_fn, _) in CENARIOS_ZOO.items():
        srv, base = zoo.subir(api_zoo)
        try:
            api = mapeador.mapear(f"{base}/openapi.json", base)
        finally:
            srv.shutdown()
        api.pop("_spec", None)
        saida.append((api, plano_fn(api, base), escopo_fn(base)))
    return saida


def _mutar(plano: dict, rnd: random.Random, ops: list) -> object:
    p = copy.deepcopy(plano)
    for _ in range(rnd.randint(1, 4)):
        tipo = rnd.randrange(16)
        cens = p.get("cenarios") if isinstance(p, dict) else None
        c = rnd.choice(cens) if isinstance(cens, list) and cens and isinstance(cens[0], dict) else None
        passos = c.get("passos") if isinstance(c, dict) and isinstance(c.get("passos"), list) else None
        passo = rnd.choice(passos) if isinstance(passos, list) and passos and isinstance(passos[0], dict) else None
        if tipo == 0:
            return rnd.choice([None, [], "plano", 42, {"cenarios": "x"}, {"cenarios": [None, 1, "a"]}, {}])
        if tipo == 1 and passo:
            passo.pop(rnd.choice(list(passo) or ["acao"]), None)
        elif tipo == 2 and passo:
            passo[rnd.choice(["acao", "operacao", "parametros", "corpo", "corpo_campos", "campo", "valor", "variavel"])] = rnd.choice(LIXO)
        elif tipo == 3 and passo:
            passo["acao"] = rnd.choice(list(ACOES) + ["clicar", "REQUISITAR", "verificar", ""])
        elif tipo == 4 and passo:
            passo["operacao"] = rnd.choice(ops + ["OP0", "OP9999", "GET /x", "op2"])
        elif tipo == 5 and passos:
            rnd.shuffle(passos)
        elif tipo == 6 and passos:
            passos.insert(rnd.randrange(len(passos) + 1), copy.deepcopy(rnd.choice(passos)))
        elif tipo == 7 and passos:
            del passos[rnd.randrange(len(passos))]
        elif tipo == 8 and passo:
            passo["parametros"] = rnd.choice(["id=${id_naoexiste}", "x=1", "id=", "id=${id}; id=2", "=", ";;;",
                                              'itens=[{"sku": 1', "nome=${NOME}; preco=abc", "preco=1e309"])
        elif tipo == 9 and c is not None:
            c[rnd.choice(["nome", "fluxo", "tags", "passos"])] = rnd.choice(LIXO)
        elif tipo == 10 and passo:
            passo["variavel"] = rnd.choice(["Token", "id criado", "${token}", "1abc", "", "token", "TOKEN"])
        elif tipo == 11 and passo:
            passo["valor"] = rnd.choice(["abc", "99999", "2xx", "${id_item}", "${NOME}", "", "200 OK", "1" * 50])
        elif tipo == 12 and passo:
            passo["corpo"] = rnd.choice(['{"a": ', "nao e json", '{"nome": "${NOME}"}', '[1,2]', '"texto"', "{}", 5, {"a": "${x}"}])
        elif tipo == 13 and isinstance(p, dict):
            p["nao_cobertos"] = rnd.choice(LIXO)
        elif tipo == 14 and passo:
            passo["campo"] = rnd.choice(["", "[", "a..b", "[0]", "dados.itens[99].id", "${x}", "a b"])
        elif tipo == 15 and isinstance(cens, list):
            cens.append({"nome": "Repetido", "passos": [{"acao": "verificar_status", "valor": "200"}]})
    return p


def _checar_coerencia(cenario: dict, ops: dict, escopo: dict):
    guardadas, requisitou = set(), False
    assert cenario["nome"] and isinstance(cenario["passos"], list)
    assert any(p["acao"] in VERIFICACOES for p in cenario["passos"])
    for p in cenario["passos"]:
        assert p["acao"] in ACOES
        if p["acao"] == "requisitar":
            op = ops[p["operacao"]]
            assert op["seguro"] or escopo.get("ambiente_de_teste")
            assert "variavel" not in p
            if "corpo" in p:
                json.loads(validador.VAR_RE.sub("0", p["corpo"]))
            requisitou = True
        elif p["acao"] == "guardar_como":
            guardadas.add(p["variavel"])
        elif p["acao"] == "autenticar":
            assert p["variavel"] in guardadas
        else:
            assert requisitou
        for texto in [p.get("valor", ""), p.get("corpo", "")] + [x["valor"] for x in p.get("parametros", [])]:
            for v in validador.VAR_RE.findall(texto):
                assert v == v.upper() or v in guardadas, f"${{{v}}} usada sem guardar"


def test_validador_aguenta_planos_estragados(tmp_path):
    from robot.api import TestSuiteBuilder
    from modalidades.api.geradores.robot import build_robot
    from modalidades.api.geradores.pytest_api import build_pytest
    from core.scope import DEFAULT_MASSA
    rnd = random.Random(SEMENTE)
    bons = _planos_bons()
    sobraram, descartados, gerados = 0, 0, 0
    for i in range(RODADAS):
        api, plano, escopo = rnd.choice(bons)
        escopo = {**escopo, "massa_de_dados": dict(DEFAULT_MASSA), "max_cenarios": 30,
                  "ambiente_de_teste": rnd.random() < 0.7 and escopo.get("ambiente_de_teste")}
        ops = {o["uid"]: o for o in api["operacoes"]}
        estragado = _mutar(plano, rnd, list(ops)[:10])
        try:
            out = validador.validate_plan(estragado, api, escopo)
        except Exception as exc:                                     # regra 1
            pytest.fail(f"rodada {i}: validador quebrou com {type(exc).__name__}: {exc}\n"
                        f"plano: {json.dumps(estragado, ensure_ascii=False, default=str)[:1500]}")
        assert set(out) <= {"cenarios", "nao_cobertos", "avisos"} and {"cenarios", "nao_cobertos"} <= set(out)
        assert all(isinstance(a, str) and a for a in out.get("avisos", []))
        for n in out["nao_cobertos"]:
            assert isinstance(n, dict) and str(n.get("motivo", "")).strip()
        for c in out["cenarios"]:                                    # regra 2
            _checar_coerencia(c, ops, escopo)
        sobraram += len(out["cenarios"])
        descartados += len(out["nao_cobertos"])
        if out["cenarios"] and i % 8 == 0:                           # regra 3 (amostra, para ser rápido)
            build_robot(out, api, escopo, tmp_path / "api.robot")
            assert TestSuiteBuilder().build(str(tmp_path / "api.robot")).tests
            build_pytest(out, api, escopo, tmp_path / "test_api.py")
            compile((tmp_path / "test_api.py").read_text(encoding="utf-8"), "test_api.py", "exec")
            gerados += 1
    assert sobraram and descartados and gerados                     # as mutações exercitaram os dois lados
