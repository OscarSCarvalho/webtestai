"""
Modalidade Web: liga o mapeador, o catálogo, o validador, os geradores e o motor ao contrato
nucleo.contratos.Modalidade. Não tem lógica nova: só chama as funções que já existiam.

O formato nativo da Web (PageScrapeResult) continua por baixo, em Inventario.fonte.
Os geradores e o validador usam esse formato; o núcleo só enxerga o Inventario.
"""
from pathlib import Path
from typing import Optional

from core.models import PageScrapeResult
from nucleo.contratos import Alvo, Inventario, PedidoExecucao
from modalidades.web import catalogo, validador, motor as _motor
from modalidades.web.geradores import FRAMEWORKS, build_tests


def inventario_de(result: PageScrapeResult) -> Inventario:
    """PageScrapeResult -> Inventario (formato comum), mantendo o original em .fonte."""
    alvos = [Alvo(uid=e.uid, tipo=e.element_type or e.tag,
                  rotulo=(e.label or e.text or e.placeholder or e.name or "").strip(),
                  contexto=e.page, localizadores={"web": e.best_locator()})
             for e in result.elements]
    meta = {"url": result.url, "titulo": result.title, "paginas": result.pages, "login": result.login}
    return Inventario(modalidade="web", alvos=alvos, meta=meta, fonte=result)


class MotorWeb:
    """Motor Web: Robot (Browser), Playwright (pytest) e Cypress. Antigo modules/executor.py."""

    def validar(self, framework: str, arquivo: Path, pasta: Path) -> bool:
        return _motor.validate(framework, arquivo, pasta)

    def executar(self, pedido: PedidoExecucao) -> bool:
        return _motor.execute_any(pedido.framework, pedido.arquivo, pedido.pasta,
                                  pedido.navegador, pedido.visivel, pedido.pausa_ms)

    def ler_resultado(self, pasta: Path, framework: str) -> list:
        return _motor.read_results(pasta, framework)

    def comando(self, pedido: PedidoExecucao):
        """(comando, pasta, ambiente) para a fila rodar; None se o framework não estiver instalado."""
        return _motor.build_run(pedido.framework, pedido.arquivo, pedido.pasta, pedido.navegador, pedido.visivel,
                                only=pedido.cenarios or None, slowmo=pedido.pausa_ms)


class ModalidadeWeb:
    nome = "web"
    frameworks = FRAMEWORKS
    motor = MotorWeb()

    def verificar_ambiente(self, framework: Optional[str] = None) -> list:
        pendencias = []
        if framework == "cypress" and not _motor.cypress_installed():
            pendencias.append("Cypress não instalado: rode `npm install` em webtestai/cypress_runner.")
        return pendencias

    def mapear(self, escopo: dict, navegador: str, visivel: bool) -> Inventario:
        from modalidades.web.mapeador import scrape
        result = scrape(url=escopo["url"], browser_name=navegador, headless=not visivel,
                        extra_pages=escopo["paginas_extras"], login=escopo["login"])
        return inventario_de(result)

    def salvar_inventario(self, inventario: Inventario, pasta: Path) -> None:
        from modules.reporter import save_elements_json
        save_elements_json(inventario.fonte, pasta / "elements.json")

    # ── IA ──
    def instrucoes_ia(self) -> str:
        return catalogo.SYSTEM_PROMPT

    def schema_plano(self) -> dict:
        return catalogo.PLANO_SCHEMA

    def conteudo_ia(self, inventario: Inventario, escopo: dict) -> str:
        return catalogo.conteudo_ia(inventario.fonte, escopo)

    def plano_padrao(self, inventario: Inventario) -> dict:
        return validador.default_plan(inventario.fonte)

    # ── Plano e testes ──
    def validar(self, plano: dict, inventario: Inventario, escopo: dict) -> dict:
        return validador.validate_plan(plano, inventario.fonte, escopo)

    def gerar(self, plano: dict, inventario: Inventario, escopo: dict, framework: str, pasta: Path) -> Path:
        return build_tests(framework, plano, inventario.fonte, escopo, pasta)

    def regenerar(self, pasta: Path, framework: str, forcar: bool = False) -> Path:
        """Testes em outro framework para um plano já feito (sem IA nem navegador)."""
        from modalidades.web.geradores import regenerate
        return regenerate(pasta, framework, forcar)
