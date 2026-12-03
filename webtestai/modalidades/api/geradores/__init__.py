"""
Geradores da modalidade API: o mesmo plano.json vira Robot (RequestsLibrary) ou pytest (httpx).
Os dois usam apoio_api.py (copiado para a pasta do teste) e contratos.json (schemas do OpenAPI).
"""
import json
import shutil
from pathlib import Path

from modalidades.api.geradores.comum import FRAMEWORKS, contratos
from modalidades.api.geradores.robot import build_robot
from modalidades.api.geradores.pytest_api import build_pytest

APOIO = Path(__file__).resolve().parents[1] / "apoio_api.py"


def build_tests(framework: str, plano: dict, api: dict, escopo: dict, pasta: Path) -> Path:
    pasta = Path(pasta)
    path = pasta / FRAMEWORKS[framework]["arquivo"]
    shutil.copyfile(APOIO, pasta / "apoio_api.py")
    (pasta / "contratos.json").write_text(json.dumps(contratos(plano, api), ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    {"robot": build_robot, "pytest": build_pytest}[framework](plano, api, escopo, path)
    return path


def regenerate(pasta: Path, framework: str, forcar: bool = False) -> Path:
    """Gera os testes de outro framework a partir de operacoes.json + plano.json + escopo.yaml (sem IA)."""
    from core.scope import load_scope
    pasta = Path(pasta)
    path = pasta / FRAMEWORKS[framework]["arquivo"]
    if path.exists() and not forcar:     # forcar: refaz com o código atual (o trabalhador da fila usa)
        return path
    api = json.loads((pasta / "operacoes.json").read_text(encoding="utf-8"))
    plano = json.loads((pasta / "plano.json").read_text(encoding="utf-8"))
    escopo = load_scope(str(pasta / "escopo.yaml"))
    return build_tests(framework, plano, api, escopo, pasta)
