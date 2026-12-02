"""
Planejador: monta o pedido à IA a partir da modalidade e guarda a parte comum a todas.

A modalidade diz o que é específico dela (instruções, schema do plano, conteúdo do prompt).
O planejador junta tudo num PedidoIA e cuida do que vale para qualquer modalidade,
como a massa de dados: a IA recebe só o NOME e o FORMATO de cada dado, nunca o valor.
"""
from nucleo.contratos import Inventario, PedidoIA


def formato_massa(valor) -> str:
    """'137.208.120-81' -> '999.999.999-99'; 'oscar@x.com' -> 'xxxxx@x.xxx' (formato sem o dado)."""
    out = []
    for ch in str(valor or "")[:40]:
        out.append("9" if ch.isdigit() else ("x" if ch.isalpha() else ch))
    return "".join(out) or "(vazio)"


def massa_para_ia(massa: dict) -> dict:
    """{'cpf': '137...'} -> {'${CPF}': '999.999.999-99'}"""
    return {f"${{{k.upper()}}}": formato_massa(v) for k, v in massa.items()}


def montar_pedido(modalidade, inventario: Inventario, escopo: dict) -> PedidoIA:
    return PedidoIA(instrucoes=modalidade.instrucoes_ia(),
                    conteudo=modalidade.conteudo_ia(inventario, escopo),
                    schema=modalidade.schema_plano(),
                    inventario=inventario)
