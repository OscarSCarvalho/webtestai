"""
Geradores da modalidade Web: o MESMO plano (plano.json) vira testes em cada framework.

  Robot Framework  -> robot.build_robot()            (scenarios.robot)
  Playwright       -> playwright.build_playwright()  (test_cenarios.py + conftest.py)
  Cypress          -> cypress.build_cypress()        (cenarios.cy.js)

Todos usam final_steps() do validador. Os locators vêm do mapeador (best_locator).
"""
import json
from pathlib import Path

from core.models import PageScrapeResult
from modalidades.web.geradores.comum import FRAMEWORKS, slug
from modalidades.web.geradores.robot import build_robot
from modalidades.web.geradores.playwright import build_playwright
from modalidades.web.geradores.cypress import build_cypress


def build_tests(framework: str, plan: dict, result: PageScrapeResult, scope: dict, out_dir: Path) -> Path:
    """Gera os testes no framework escolhido e devolve o caminho do arquivo principal."""
    path = out_dir / FRAMEWORKS[framework]["arquivo"]
    {"robot": build_robot, "playwright": build_playwright, "cypress": build_cypress}[framework](plan, result, scope, path)
    return path


def regenerate(run_dir: Path, framework: str, forcar: bool = False) -> Path:
    """
    Gera os testes de outro framework para um teste já mapeado/planejado,
    a partir de elements.json + plano.json + escopo.yaml (sem chamar a IA nem o navegador).
    """
    from core.models import WebElement
    from core.scope import load_scope
    path = run_dir / FRAMEWORKS[framework]["arquivo"]
    if path.exists() and not forcar:     # forcar: refaz com o código atual (o trabalhador da fila usa)
        return path
    data = json.loads((run_dir / "elements.json").read_text(encoding="utf-8"))
    fields = WebElement.__dataclass_fields__
    result = PageScrapeResult(
        url=data["url"], title=data["title"], pages=data.get("pages", []), login=data.get("login") or {},
        elements=[WebElement(**{k: v for k, v in e.items() if k in fields}) for e in data["elements"]])
    scope = load_scope(str(run_dir / "escopo.yaml"))
    plan = json.loads((run_dir / "plano.json").read_text(encoding="utf-8"))
    if not result.login and any(p.get("acao") == "login" for c in plan["cenarios"] for p in c["passos"]):
        raise RuntimeError("Este teste foi mapeado numa versão antiga, sem os dados de login. "
                           "Gere o plano de novo para trocar de framework.")
    return build_tests(framework, plan, result, scope, run_dir)
