"""Repasse (Fase 1): os geradores agora estão em modalidades/web/geradores/
(comum.py, robot.py, playwright.py, cypress.py; build_tests e regenerate no __init__).
Este arquivo será apagado numa fase seguinte; importe dos novos lugares."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modalidades.web import geradores as _g
from modalidades.web.geradores import comum as _comum, playwright as _pw, cypress as _cy

for _m in (_comum, _pw, _cy, _g):
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
