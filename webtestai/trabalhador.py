"""
Trabalhador da fila (Fase 2). A interface sobe este processo sozinha ao clicar em Rodar;
ele roda os testes da fila, um por vez, e sai quando a fila esvazia.
Para rodar à mão (diagnóstico):   python trabalhador.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo.fila import trabalhar   # noqa: E402

if __name__ == "__main__":
    trabalhar()
