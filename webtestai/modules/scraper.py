"""Repasse (Fase 1): o mapeador Web agora está em modalidades/web/mapeador.py.
Este arquivo será apagado numa fase seguinte; importe do novo lugar."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modalidades.web import mapeador as _novo

sys.modules[__name__] = _novo
