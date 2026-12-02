"""
Adaptador de IA: um único ponto de entrada para qualquer provedor.

  resposta = adaptador.planejar(pedido)        # PedidoIA -> RespostaIA

Provedores ficam em ia/provedores/<nome>.py e expõem: NOME, disponivel(), descricao(), planejar(pedido).
Hoje: gemini. Claude, OpenAI e modelo local entram como arquivos novos (Fase 5), sem mexer aqui.
Os testes registram um provedor "simulado" com usar(), para não gastar chamadas.
"""
import json
from datetime import datetime
from pathlib import Path

from config.settings import AI_PROVIDER
from nucleo.contratos import PedidoIA, RespostaIA
from ia.provedores import gemini

PROVEDORES = {gemini.NOME: gemini}
_ativo = None          # provedor forçado por usar() (testes); None = o do .env


def usar(provedor) -> None:
    """Força um provedor (objeto com NOME, disponivel, descricao, planejar). None volta ao do .env."""
    global _ativo
    _ativo = provedor


def provedor():
    if _ativo is not None:
        return _ativo
    if AI_PROVIDER not in PROVEDORES:
        raise ValueError(f"AI_PROVIDER '{AI_PROVIDER}' não existe. Opções: {', '.join(PROVEDORES)}")
    return PROVEDORES[AI_PROVIDER]


def disponivel() -> bool:
    return provedor().disponivel()


def descricao() -> str:
    return provedor().descricao()


def planejar(pedido: PedidoIA) -> RespostaIA:
    return provedor().planejar(pedido)


def registrar_uso(resposta: RespostaIA, pasta: Path) -> Path:
    """Guarda provedor, modelo e tokens da chamada em uso_ia.json (para medir o custo real)."""
    destino = pasta / "uso_ia.json"
    destino.write_text(json.dumps({
        "data": datetime.now().isoformat(timespec="seconds"),
        "provedor": resposta.provedor, "modelo": resposta.modelo,
        "tokens_entrada": resposta.tokens_entrada, "tokens_saida": resposta.tokens_saida,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino
