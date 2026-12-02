"""
Camada de IA (Fase 1): o schema novo (JSON Schema padrão) tem que chegar ao Gemini
exatamente como o schema antigo, e o adaptador tem que aceitar outro provedor.
"""
import json

from ia import adaptador, planejador
from ia.provedores import gemini
from modalidades.web import catalogo
from modalidades.web.modalidade import ModalidadeWeb, inventario_de
from nucleo.contratos import RespostaIA
from core.models import PageScrapeResult, WebElement

# Cópia literal do PLAN_SCHEMA que o Gemini recebia antes da Fase 1 (dialeto antigo).
SCHEMA_ANTIGO = {
    "type": "OBJECT",
    "properties": {
        "cenarios": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "nome":       {"type": "STRING"},
                    "fluxo":      {"type": "STRING", "description": "qual fluxo do escopo este cenário cobre"},
                    "tags":       {"type": "ARRAY", "items": {"type": "STRING"}},
                    "passos": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "acao":     {"type": "STRING", "enum": list(catalogo.ACOES.keys())},
                                "elemento": {"type": "STRING"},
                                "valor":    {"type": "STRING"},
                            },
                            "required": ["acao"],
                        },
                    },
                },
                "required": ["nome", "fluxo", "tags", "passos"],
            },
        },
        "nao_cobertos": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"fluxo": {"type": "STRING"}, "motivo": {"type": "STRING"}},
                "required": ["fluxo", "motivo"],
            },
        },
    },
    "required": ["cenarios", "nao_cobertos"],
}


def test_schema_padrao_vira_o_schema_antigo_do_gemini():
    convertido = gemini.para_dialeto_gemini(catalogo.PLANO_SCHEMA)
    assert json.dumps(convertido, sort_keys=True) == json.dumps(SCHEMA_ANTIGO, sort_keys=True)


def _resultado():
    e = WebElement(tag="button", element_type="button", text="Entrar", uid="E1", page="http://x/")
    return PageScrapeResult(url="http://x/", title="x", elements=[e], pages=[{"url": "http://x/", "title": "x"}])


def test_pedido_leva_so_o_formato_da_massa():
    escopo = {"objetivo": "o", "fluxos": ["f"], "fora_do_escopo": [], "max_cenarios": 3,
              "massa_de_dados": {"cpf": "137.208.120-81"}}
    pedido = planejador.montar_pedido(ModalidadeWeb(), inventario_de(_resultado()), escopo)
    assert "999.999.999-99" in pedido.conteudo and "137.208.120-81" not in pedido.conteudo
    assert pedido.instrucoes == catalogo.SYSTEM_PROMPT and pedido.schema is catalogo.PLANO_SCHEMA


def test_adaptador_aceita_outro_provedor_e_registra_tokens(tmp_path):
    class Outro:
        NOME = "outro"
        disponivel = staticmethod(lambda: True)
        descricao = staticmethod(lambda: "outro")
        planejar = staticmethod(lambda pedido: RespostaIA(plano={"cenarios": [], "nao_cobertos": []},
                                                          provedor="outro", modelo="m1",
                                                          tokens_entrada=1200, tokens_saida=300))
    adaptador.usar(Outro)
    try:
        assert adaptador.disponivel() and adaptador.descricao() == "outro"
        resposta = adaptador.planejar(None)
        uso = json.loads(adaptador.registrar_uso(resposta, tmp_path).read_text(encoding="utf-8"))
        assert (uso["provedor"], uso["tokens_entrada"], uso["tokens_saida"]) == ("outro", 1200, 300)
    finally:
        adaptador.usar(None)
    assert adaptador.provedor() is gemini
