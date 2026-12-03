"""A bateria (tests/bateria_api.py) classifica falhas e reconhece fluxos reescritos pela IA."""
import bateria_api as b


def test_classificacao_das_falhas():
    assert b.classificar("Status 404, esperado 200. Resposta: {}", False).startswith("IA")
    assert b.classificar("Status 500, esperado 200", False).startswith("API")
    assert b.classificar("ConnectError: [Errno 111]", False).startswith("rede")
    assert b.classificar("Resposta fora do contrato em 'id'", False).startswith("API")
    assert b.classificar("Campo 'token' não existe na resposta", False).startswith("IA")
    assert b.classificar("qualquer", True).startswith("ferramenta")


def test_fluxo_reescrito_pela_ia_conta_como_coberto():
    f = "Login com usuario oscar e senha secret devolve um token; com senha errada devolve 401"
    assert b.parecido(f, "Login com usuário oscar e senha secret devolve um token")
    assert b.parecido(f, f.upper())
    assert not b.parecido(f, "Buscar itens pelo nome devolve uma lista")
