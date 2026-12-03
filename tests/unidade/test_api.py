"""Fase 3 (API): mapeador do OpenAPI/Swagger, validador, filtro para a IA e apoio dos testes gerados."""
import json
from types import SimpleNamespace
from datetime import timedelta

import pytest

from modalidades.api import catalogo, mapeador, validador

SWAGGER2 = {
    "swagger": "2.0", "info": {"title": "Pet", "version": "1"}, "host": "api.pet.com", "basePath": "/v2",
    "schemes": ["https"],
    "definitions": {"Pet": {"type": "object", "required": ["nome"],
                            "properties": {"id": {"type": "integer"}, "nome": {"type": "string"},
                                           "dono": {"type": "string", "x-nullable": True},
                                           "filhotes": {"type": "array", "items": {"$ref": "#/definitions/Pet"}}}}},
    "paths": {
        "/pets": {"post": {"operationId": "criar", "parameters": [
            {"in": "body", "name": "body", "required": True, "schema": {"$ref": "#/definitions/Pet"}}],
            "responses": {"201": {"description": "ok", "schema": {"$ref": "#/definitions/Pet"}}}}},
        "/pets/{petId}": {"get": {"summary": "Ver pet", "parameters": [
            {"in": "path", "name": "petId", "type": "integer", "required": True},
            {"in": "header", "name": "X-Canal", "type": "string"}],
            "responses": {"200": {"description": "ok", "schema": {"$ref": "#/definitions/Pet"}}, "404": {"description": "não"}}}},
    },
}


@pytest.fixture
def swagger(tmp_path):
    arq = tmp_path / "swagger.json"
    arq.write_text(json.dumps(SWAGGER2), encoding="utf-8")
    return mapeador.mapear(str(arq))


def test_swagger2_vira_o_formato_comum(swagger):
    assert swagger["formato"] == "Swagger 2.0"
    assert swagger["base_url"] == "https://api.pet.com/v2"
    criar, ver = swagger["operacoes"]
    assert (criar["uid"], criar["metodo"], criar["seguro"]) == ("OP1", "POST", False)
    assert criar["corpo"]["obrigatorio"] and criar["corpo"]["schema"]["required"] == ["nome"]
    assert [(p["nome"], p["em"], p["obrigatorio"]) for p in ver["parametros"]] == \
        [("petId", "path", True), ("X-Canal", "header", False)]
    pet = ver["respostas"]["200"]["schema"]
    assert pet["properties"]["dono"]["type"] == ["string", "null"]          # x-nullable vira JSON Schema
    assert pet["properties"]["filhotes"]["items"] == {"type": "object"}            # referência circular


def test_arquivo_que_nao_e_openapi(tmp_path):
    arq = tmp_path / "x.yaml"
    arq.write_text("nome: qualquer coisa\n", encoding="utf-8")
    with pytest.raises(ValueError, match="OpenAPI"):
        mapeador.mapear(str(arq))


def test_resumo_do_schema_para_a_ia(swagger):
    texto = catalogo.op_para_ia(swagger["operacoes"][0])["corpo"]
    assert texto.startswith("obrigatório {") and "nome*: string" in texto


ESCOPO = {"ambiente_de_teste": False, "max_cenarios": 8, "massa_de_dados": {"nome": "Oscar"}}


def _plano(*passos):
    return {"cenarios": [{"nome": "C", "fluxo": "f", "tags": [], "passos": list(passos)}], "nao_cobertos": []}


def test_sem_ambiente_de_teste_bloqueia_post(swagger):
    p = _plano({"acao": "requisitar", "operacao": "OP1", "corpo": '{"nome": "Rex"}'},
               {"acao": "verificar_status", "valor": "201"})
    out = validador.validate_plan(p, swagger, ESCOPO)
    assert out["cenarios"] == [] and "ambiente de teste" in out["nao_cobertos"][0]["motivo"]
    assert validador.validate_plan(p, swagger, {**ESCOPO, "ambiente_de_teste": True})["cenarios"]


@pytest.mark.parametrize("passos, motivo", [
    ([{"acao": "requisitar", "operacao": "OP2"}, {"acao": "verificar_status", "valor": "200"}],
     "falta o parâmetro de caminho petId"),
    ([{"acao": "verificar_status", "valor": "200"}], "antes de qualquer requisição"),
    ([{"acao": "requisitar", "operacao": "OP2", "parametros": [{"nome": "petId", "valor": "${CPF}"}]},
      {"acao": "verificar_status", "valor": "200"}], "não existe na massa"),
    ([{"acao": "requisitar", "operacao": "OP2", "parametros": [{"nome": "petId", "valor": "1"}]},
      {"acao": "verificar_status", "valor": "ok"}], "código HTTP"),
    ([{"acao": "requisitar", "operacao": "OP2", "parametros": [{"nome": "petId", "valor": "1"}]},
      {"acao": "autenticar", "variavel": "token"}, {"acao": "verificar_status", "valor": "200"}], "não foi guardada"),
])
def test_validador_descarta_e_explica(swagger, passos, motivo):
    out = validador.validate_plan(_plano(*passos), swagger, ESCOPO)
    assert out["cenarios"] == []
    assert motivo in out["nao_cobertos"][0]["motivo"]


def test_corpo_que_nao_e_json(swagger):
    out = validador.validate_plan(_plano({"acao": "requisitar", "operacao": "OP1", "corpo": "{nome: Rex"},
                                         {"acao": "verificar_status", "valor": "201"}),
                                  swagger, {**ESCOPO, "ambiente_de_teste": True})
    assert "não é um JSON válido" in out["nao_cobertos"][0]["motivo"]


def test_plano_sem_ia_so_consulta(swagger):
    assert validador.default_plan(swagger)["cenarios"] == []          # o único GET exige petId
    from regressao_api.cenarios import OPENAPI
    smoke = validador.default_plan(mapeador.mapear(OPENAPI))
    assert [c["nome"] for c in smoke["cenarios"]] == ["Consultar /saude", "Consultar /itens"]


def test_api_grande_manda_so_operacoes_dos_fluxos():
    ops = [{"uid": f"OP{i}", "caminho": f"/recurso{i}", "resumo": "", "operation_id": "", "tags": []}
           for i in range(100)]
    ops[73]["resumo"] = "Cancelar pedido"
    escolhidas = catalogo.operacoes_para_ia(ops, {"objetivo": "x", "fluxos": ["cancelar pedido"]})
    assert len(escolhidas) == catalogo.MAX_OPERACOES_IA and ops[73] in escolhidas


# ── apoio_api.py (vai junto com os testes gerados) ───────────────────────────
def _resp(status=200, corpo=None, cabecalhos=None, ms=10):
    return SimpleNamespace(status_code=status, json=lambda: corpo, text=json.dumps(corpo),
                           headers=cabecalhos or {}, elapsed=timedelta(milliseconds=ms))


def test_apoio_troca_variaveis_mantendo_o_tipo():
    from modalidades.api import apoio_api as a
    corpo = a.json_preenchido('{"id": "${id}", "nome": "Sr. ${NOME}", "lista": ["${id}"]}', {"NOME": "Oscar"}, {"id": 7})
    assert corpo == {"id": 7, "nome": "Sr. Oscar", "lista": [7]}
    assert a.caminho("/busca/${q}", {"q": "a b/c"}) == "/busca/a%20b%2Fc"
    with pytest.raises(AssertionError, match="sem valor"):
        a.preencher("${nada}", {})


def test_apoio_verificacoes():
    from modalidades.api import apoio_api as a
    r = _resp(201, {"dados": {"itens": [{"id": 5, "ativo": True}]}}, {"Location": "/itens/5"}, ms=50)
    assert a.campo(r, "dados.itens[0].id") == 5
    a.verificar_campo(r, "dados.itens[0].ativo", "true")
    a.verificar_campo(r, "dados.itens[0].id")                     # só existe
    a.verificar_header(r, "Location", "/itens/")
    a.verificar_status(r, "201")
    with pytest.raises(AssertionError, match="esperado 200"):
        a.verificar_status(r, 200)
    with pytest.raises(AssertionError, match="não existe"):
        a.campo(r, "dados.nada")
    with pytest.raises(AssertionError, match="máximo 20 ms"):
        a.verificar_tempo(r, 20)


def test_segredo_sai_das_saidas_do_teste(tmp_path):
    from nucleo.segredos import limpar_saidas, valores_do_ambiente
    (tmp_path / "execucao.log").write_text("Authorization: Bearer abc123xyz\n", encoding="utf-8")
    (tmp_path / "junit.xml").write_text('<x m="senha &amp; abc123xyz"/>', encoding="utf-8")
    valores = valores_do_ambiente({"WEBTESTAI_API_SEGREDO": "abc123xyz", "PATH": "/bin"})
    assert valores == ["abc123xyz"]
    assert limpar_saidas(tmp_path, valores)
    assert "abc123xyz" not in (tmp_path / "execucao.log").read_text() + (tmp_path / "junit.xml").read_text()


def test_login_sem_guardar_o_token_ganha_o_guardar_como():
    """A IA às vezes pula o guardar_como entre o login e o autenticar: o validador completa."""
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    escopo = {**ESCOPO, "ambiente_de_teste": True}
    p = _plano({"acao": "requisitar", "operacao": "OP2", "corpo": '{"usuario": "oscar", "senha": "secret"}'},
               {"acao": "autenticar", "variavel": "meu_token"},
               {"acao": "requisitar", "operacao": "OP4", "corpo": '{"nome": "x", "preco": 1}'},
               {"acao": "verificar_status", "valor": "201"})
    passos = validador.validate_plan(p, api, escopo)["cenarios"][0]["passos"]
    assert passos[1] == {"acao": "guardar_como", "campo": "token", "variavel": "meu_token"}
    # Sem login antes, não há o que completar: continua descartado, com a explicação
    sem_login = validador.validate_plan(_plano(*_plano()["cenarios"][0]["passos"][1:] or [
        {"acao": "autenticar", "variavel": "meu_token"}, {"acao": "requisitar", "operacao": "OP1"},
        {"acao": "verificar_status", "valor": "200"}]), api, escopo)
    assert "próprio login" in sem_login["nao_cobertos"][0]["motivo"]


def test_erros_comuns_da_ia_no_requisitar():
    """Visto com o Gemini: nome de variável no lugar do corpo e o formato da massa (xxxxx) como valor."""
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    escopo = {**ESCOPO, "ambiente_de_teste": True}
    sem_corpo = _plano({"acao": "requisitar", "operacao": "OP2", "variavel": "token_auth"},
                       {"acao": "verificar_status", "valor": "200"})
    out = validador.validate_plan(sem_corpo, api, escopo)
    assert "exige corpo e o plano não mandou" in out["nao_cobertos"][0]["motivo"]
    negativo = {"cenarios": [{**sem_corpo["cenarios"][0], "tags": ["negativo"]}], "nao_cobertos": []}
    assert "variavel" not in validador.validate_plan(negativo, api, escopo)["cenarios"][0]["passos"][0]

    formato = _plano({"acao": "requisitar", "operacao": "OP3", "parametros": [{"nome": "nome", "valor": "xxxxx"}]},
                     {"acao": "verificar_status", "valor": "200"})
    passo = validador.validate_plan(formato, api, escopo)["cenarios"][0]["passos"][0]
    assert passo["parametros"] == [{"nome": "nome", "valor": "${NOME}"}]


def test_corpo_por_campos_vira_json_com_os_tipos_do_schema():
    """O Gemini erra o JSON em texto; em campo + valor ele acerta. Os tipos vêm do schema."""
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    p = _plano({"acao": "requisitar", "operacao": "OP4", "corpo_campos": [
                    {"campo": "nome", "valor": "${NOME}"}, {"campo": "preco", "valor": "10.5"}]},
               {"acao": "verificar_status", "valor": "201"})
    passo = validador.validate_plan(p, api, {**ESCOPO, "ambiente_de_teste": True})["cenarios"][0]["passos"][0]
    assert json.loads(passo["corpo"]) == {"nome": "${NOME}", "preco": 10.5}
    assert "corpo_campos" not in passo
    schema = {"type": "object", "properties": {"qtd": {"type": "integer"}, "ativo": {"type": "boolean"},
                                               "end": {"type": "object", "properties": {"cep": {"type": "string"}}}}}
    assert json.loads(validador.montar_corpo(
        [{"campo": "qtd", "valor": "3"}, {"campo": "ativo", "valor": "true"}, {"campo": "end.cep", "valor": "01001"},
         {"campo": "qtd_texto", "valor": "abc"}], schema)) == \
        {"qtd": 3, "ativo": True, "end": {"cep": "01001"}, "qtd_texto": "abc"}


def test_parametros_e_corpo_em_texto_como_o_gemini_manda():
    """Visto no plano_ia.json real: o Gemini não preenche listas aninhadas; em texto 'a=b; c=d' preenche."""
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    p = _plano({"acao": "requisitar", "operacao": "OP2", "corpo_campos": "usuario=oscar; senha=secret", "variavel": "token"},
               {"acao": "verificar_status", "valor": "200"},
               {"acao": "guardar_como", "campo": "token", "variavel": "token"},
               {"acao": "autenticar", "variavel": "token"},
               {"acao": "requisitar", "operacao": "OP4", "corpo_campos": "nome=${NOME}\npreco=10.5"},
               {"acao": "verificar_status", "valor": "201"},
               {"acao": "guardar_como", "campo": "id", "variavel": "id_item"},
               {"acao": "requisitar", "operacao": "OP5", "parametros": "id=${id_item}"},
               {"acao": "verificar_status", "valor": "200"})
    passos = validador.validate_plan(p, api, {**ESCOPO, "ambiente_de_teste": True})["cenarios"][0]["passos"]
    assert json.loads(passos[0]["corpo"]) == {"usuario": "oscar", "senha": "secret"} and "variavel" not in passos[0]
    assert json.loads(passos[4]["corpo"]) == {"nome": "${NOME}", "preco": 10.5}
    assert passos[7]["parametros"] == [{"nome": "id", "valor": "${id_item}"}]


def test_corpo_dentro_de_parametros():
    """Visto no plano_ia.json real: o Gemini preenche 'parametros' mas não 'corpo_campos'.
    O que não é parâmetro da operação vai para o corpo."""
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    p = _plano({"acao": "requisitar", "operacao": "OP2", "parametros": "usuario=oscar; senha=secret", "valor": "", "variavel": ""},
               {"acao": "verificar_status", "valor": "200"},
               {"acao": "guardar_como", "campo": "token", "variavel": "token"},
               {"acao": "autenticar", "variavel": "token"},
               {"acao": "requisitar", "operacao": "OP4", "parametros": "nome=${NOME}; preco=10.5"},
               {"acao": "verificar_status", "valor": "201"},
               {"acao": "guardar_como", "campo": "id", "variavel": "id_item"},
               {"acao": "requisitar", "operacao": "OP6", "parametros": "id=${id_item}; nome=Novo; preco=2"},
               {"acao": "verificar_status", "valor": "200"})
    passos = validador.validate_plan(p, api, {**ESCOPO, "ambiente_de_teste": True})["cenarios"][0]["passos"]
    assert json.loads(passos[0]["corpo"]) == {"usuario": "oscar", "senha": "secret"} and "parametros" not in passos[0]
    assert json.loads(passos[4]["corpo"]) == {"nome": "${NOME}", "preco": 10.5}
    assert passos[7]["parametros"] == [{"nome": "id", "valor": "${id_item}"}]
    assert json.loads(passos[7]["corpo"]) == {"nome": "Novo", "preco": 2}
    # Parâmetro que o OpenAPI não declara: vai na URL, com aviso (OpenAPI incompleto é comum)
    fora = _plano({"acao": "requisitar", "operacao": "OP1", "parametros": "x=1"}, {"acao": "verificar_status", "valor": "200"})
    out = validador.validate_plan(fora, api, ESCOPO)
    assert out["cenarios"] and "não declara o parâmetro 'x'" in out["avisos"][0]



def test_openapi_incompleto_como_o_do_httpbin():
    """Visto na bateria: o /get do httpbin não declara ?nome= e o /post não declara corpo."""
    spec = {"swagger": "2.0", "info": {"title": "eco", "version": "1"}, "host": "x", "paths": {
        "/get": {"get": {"responses": {"200": {"description": "ok"}}}},
        "/post": {"post": {"responses": {"200": {"description": "ok"}}}}}}
    import tempfile, pathlib
    arq = pathlib.Path(tempfile.mkdtemp()) / "s.json"
    arq.write_text(json.dumps(spec), encoding="utf-8")
    api = mapeador.mapear(str(arq))
    p = {"cenarios": [
        {"nome": "Eco GET", "passos": [{"acao": "requisitar", "operacao": "OP1", "parametros": "nome=Oscar"},
                                       {"acao": "verificar_status", "valor": "200"}, {"acao": "verificar_campo", "campo": "args.nome", "valor": "Oscar"}]},
        {"nome": "Eco POST", "passos": [{"acao": "requisitar", "operacao": "OP2", "parametros": "cidade=Cotia; qtd=2"},
                                        {"acao": "verificar_status", "valor": "200"}]}], "nao_cobertos": []}
    out = validador.validate_plan(p, api, {**ESCOPO, "ambiente_de_teste": True})
    assert len(out["cenarios"]) == 2 and len(out["avisos"]) == 2
    assert out["cenarios"][0]["passos"][0]["parametros"] == [{"nome": "nome", "valor": "Oscar"}]
    assert json.loads(out["cenarios"][1]["passos"][0]["corpo"]) == {"cidade": "Cotia", "qtd": "2"}
    from modalidades.api.geradores.comum import requisicao
    r = requisicao(out["cenarios"][0]["passos"][0], {o["uid"]: o for o in api["operacoes"]}, {})
    assert json.loads(r["consulta"]) == {"nome": "Oscar"}


def test_variaveis_prontas_cpf_cnpj_e_numero():
    """Visto na bateria: cpf=${UNICO} (8 dígitos) virou 400; id inteiro com ${UNICO} ia como texto."""
    from modalidades.api import apoio_api as a
    for _ in range(50):
        cpf, cnpj = a.cpf_valido(), a.cnpj_valido()
        assert len(cpf) == 11 and len(cnpj) == 14
        assert cpf[9:] == a._digito(cpf[:9], range(10, 1, -1)) + a._digito(cpf[:10], range(11, 1, -1))
    assert a.cpf_valido.__module__ and len(a.PRONTAS["UNICO"]) == 8
    from regressao_api.cenarios import OPENAPI
    api = mapeador.mapear(OPENAPI)
    p = _plano({"acao": "requisitar", "operacao": "OP4", "parametros": "nome=x; preco=${UNICO}"},
               {"acao": "verificar_status", "valor": "201"})
    corpo = validador.validate_plan(p, api, {**ESCOPO, "ambiente_de_teste": True})["cenarios"][0]["passos"][0]["corpo"]
    assert json.loads(corpo) == {"nome": "x", "preco": {"$numero": "${UNICO}"}}
    v = {}
    final = a.json_preenchido(corpo, {}, v)
    assert isinstance(final["preco"], int) and final["preco"] == int(v["UNICO"])


def test_valores_unicos_por_cenario():
    """Visto na 2ª bateria: com um CPF único por execução, o 2º cenário esbarrava no CPF do 1º (409)."""
    from modalidades.api import apoio_api as a
    cenario1, cenario2 = {}, {}
    cpf1 = a.preencher("${CPF_UNICO}", {}, cenario1)
    assert a.preencher("${CPF_UNICO}", {}, cenario1) == cpf1          # mesmo valor dentro do cenário
    assert a.preencher("${CPF_UNICO}", {}, cenario2) != cpf1          # outro cenário, outro valor
    assert a.json_preenchido('{"cpf": "${CPF_UNICO}"}', {}, cenario1) == {"cpf": cpf1}
