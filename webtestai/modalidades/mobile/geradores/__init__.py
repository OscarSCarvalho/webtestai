"""
Geradores da modalidade Mobile: o mesmo plano.json vira Robot (AppiumLibrary) ou pytest (Appium-Python-Client).
O pytest usa apoio_mobile.py, copiado para a pasta do teste.
"""
import json
import shutil
from pathlib import Path

from modalidades.mobile.geradores.comum import FRAMEWORKS
from modalidades.mobile.geradores.robot import build_robot
from modalidades.mobile.geradores.pytest_mobile import build_pytest

APOIO = Path(__file__).resolve().parents[1] / "apoio_mobile.py"


def build_tests(framework: str, plano: dict, app: dict, escopo: dict, pasta: Path) -> Path:
    pasta = Path(pasta)
    path = pasta / FRAMEWORKS[framework]["arquivo"]
    if framework == "pytest":
        shutil.copyfile(APOIO, pasta / "apoio_mobile.py")
    {"robot": build_robot, "pytest": build_pytest}[framework](plano, app, escopo, path)
    return path


def regenerate(pasta: Path, framework: str, forcar: bool = False) -> Path:
    """Testes de outro framework a partir de telas.json + plano.json + escopo.yaml (sem IA nem aparelho)."""
    from core.scope import load_scope
    pasta = Path(pasta)
    path = pasta / FRAMEWORKS[framework]["arquivo"]
    if path.exists() and not forcar:     # forcar: refaz com o código atual (o trabalhador da fila usa)
        return path
    app = json.loads((pasta / "telas.json").read_text(encoding="utf-8"))
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    escopo = load_scope(str(pasta / "escopo.yaml"))
    return build_tests(framework, plano, app, escopo, pasta)
