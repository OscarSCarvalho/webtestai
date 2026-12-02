"""Repasse (Fase 1): o executor virou o motor Web (modalidades/web/motor.py) e a leitura
de resultados foi para o núcleo (nucleo/resultados.py).
Este arquivo será apagado numa fase seguinte; importe dos novos lugares."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modalidades.web import motor as _motor
from nucleo import resultados as _resultados

globals().update({k: v for k, v in vars(_motor).items() if not k.startswith("__")})
globals().update({k: v for k, v in vars(_resultados).items() if not k.startswith("__")})
