"""Repasse (Fase 1): o antigo ai_generator foi dividido em
  ia/adaptador.py, ia/planejador.py, ia/provedores/gemini.py   (chamada à IA)
  modalidades/web/catalogo.py    (ações, instruções e schema do plano)
  modalidades/web/validador.py   (validador e ajustes dos passos)
  modalidades/web/geradores/robot.py   (gerador Robot)
  nucleo/orquestrador.py         (planejar: IA ou plano padrão, validar, salvar)
Este arquivo será apagado numa fase seguinte; importe dos novos lugares."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import GEMINI_API_KEY, AI_MODEL, AI_MAX_TOKENS, AI_TEMPERATURE  # noqa: F401
from modalidades.web import catalogo as _catalogo, validador as _validador
from modalidades.web.geradores import robot as _robot
from ia import planejador as _planejador
from ia.provedores import gemini as _gemini

for _m in (_catalogo, _validador, _robot):
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})

GEMINI_API_URL = _gemini.GEMINI_API_URL
PLAN_SCHEMA = _gemini.para_dialeto_gemini(_catalogo.PLANO_SCHEMA)   # dialeto antigo, como antes
_formato = _planejador.formato_massa
_build_prompt = _catalogo.conteudo_ia


def _web():
    from modalidades.web.modalidade import ModalidadeWeb, inventario_de
    return ModalidadeWeb(), inventario_de


def _call_gemini(result, scope):
    mod, inventario_de = _web()
    return _gemini.planejar(_planejador.montar_pedido(mod, inventario_de(result), scope)).plano


def generate_plan(result, scope, plan_path):
    from nucleo.orquestrador import planejar
    mod, inventario_de = _web()
    return planejar(mod, inventario_de(result), scope, plan_path, usar_ia=True)


def generate(result, output_path, scope):
    plan = generate_plan(result, scope, output_path.with_name("plano.json"))
    return build_robot(plan, result, scope, output_path)   # noqa: F821 (vem do gerador Robot)


def _fallback_template(result, output_path, scope):
    import json
    plan = validate_plan(default_plan(result), result, scope)   # noqa: F821
    output_path.with_name("plano.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return build_robot(plan, result, scope, output_path)   # noqa: F821
