"""Repasse (Fase 1): o relatório agora está em nucleo/relatorio.py.
Este arquivo será apagado numa fase seguinte; importe do novo lugar."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nucleo import relatorio as _novo

sys.modules[__name__] = _novo
