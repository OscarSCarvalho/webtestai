"""
WebTestAI — Ponto de entrada principal
Uso: python main.py <URL> [opções]
"""

import sys
import argparse
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

# Garante que o projeto está no path
sys.path.insert(0, str(Path(__file__).parent))

from core import logger
from config.settings import REPORTS_DIR, DEFAULT_BROWSER, HEADLESS
from modules.scraper      import scrape
from modules.ai_generator import generate_plan, build_robot, default_plan, validate_plan
from modules.exporters    import build_tests, FRAMEWORKS
from modules.executor     import validate, execute_any
from core.scope           import load_scope
from modules.reporter     import save_elements_json, print_summary, open_report


def parse_args():
    parser = argparse.ArgumentParser(
        description="WebTestAI — Automação de testes web com IA",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python main.py --escopo escopo.yaml --headed      (recomendado)
  python main.py --escopo escopo.yaml --so-plano     (só gera o plano para revisar)
  python main.py https://meusite.com                 (sem escopo = só smoke test)
  python main.py https://meusite.com --only-scrape
  python main.py https://meusite.com --no-ai --browser firefox
        """,
    )
    parser.add_argument("url", nargs="?", default=None, help="URL (opcional se estiver no escopo.yaml)")
    parser.add_argument("--escopo",     default=None, help="Arquivo YAML com objetivo, fluxos e login (a diretriz da IA)")
    parser.add_argument("--framework",  default="robot", choices=list(FRAMEWORKS),
                        help="Framework dos testes gerados (padrão: robot)")
    parser.add_argument("--saida",      default=None, help="Pasta de saída (padrão: reports/dominio_data)")
    parser.add_argument("--so-plano",   action="store_true", help="Gera plano.json e scenarios.robot mas não executa")
    parser.add_argument("--only-scrape",action="store_true", help="Só captura elementos, não executa testes")
    parser.add_argument("--no-ai",      action="store_true", help="Gera template padrão sem chamar a IA")
    parser.add_argument("--browser",    default=DEFAULT_BROWSER, choices=["chromium","firefox","webkit"],
                        help="Browser a usar (padrão: chromium)")
    parser.add_argument("--headed",     action="store_true", help="Mostra o browser durante execução")
    parser.add_argument("--lento",      type=int, default=0, metavar="MS",
                        help="Pausa em milissegundos entre cada ação (ex: --headed --lento 800)")
    parser.add_argument("--no-report",  action="store_true", help="Não abre o relatório no browser")
    return parser.parse_args()


def make_report_dir(url: str) -> Path:
    """Cria pasta de relatório com nome: dominio_YYYYMMDD_HHMMSS"""
    domain    = urlparse(url).netloc.replace(".", "_").replace(":", "_") or "local"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = REPORTS_DIR / f"{domain}_{timestamp}"
    report_dir.mkdir(parents=True, exist_ok=True)
    return report_dir


def main(
    url=None,
    browser=None,
    headed=False,
    no_ai=False,
    only_scrape=False,
    no_report=False,
    escopo=None,
    so_plano=False,
    saida=None,
    framework="robot",
    slowmo=0,
):
    # Modo CLI: lê sys.argv quando chamado sem URL e sem escopo
    if url is None and escopo is None:
        args = parse_args()
        url         = args.url
        headed      = args.headed
        slowmo      = args.lento
        no_ai       = args.no_ai
        browser     = args.browser
        only_scrape = args.only_scrape
        no_report   = args.no_report
        escopo      = args.escopo
        so_plano    = args.so_plano
        saida       = args.saida
        framework   = args.framework
    else:
        browser = browser or DEFAULT_BROWSER

    logger.header(
        "WebTestAI",
        "Automação inteligente de testes web"
    )

    # Sem escopo explícito, usa escopo.yaml da pasta do projeto se existir
    if escopo is None and url is None and (Path(__file__).parent / "escopo.yaml").exists():
        escopo = str(Path(__file__).parent / "escopo.yaml")
    scope = load_scope(escopo, url)
    url   = scope["url"]
    logger.info(f"Escopo: {escopo or 'nenhum (modo smoke)'}")

    if saida:
        report_dir = Path(saida)
        report_dir.mkdir(parents=True, exist_ok=True)
    else:
        report_dir = make_report_dir(url)
    logger.info(f"Pasta de saída: {report_dir}")
    if not (report_dir / "escopo.yaml").exists():      # necessário para trocar de framework depois
        import yaml as _yaml
        (report_dir / "escopo.yaml").write_text(
            _yaml.safe_dump({k: v for k, v in scope.items() if v not in (None, [], "")},
                            allow_unicode=True, sort_keys=False), encoding="utf-8")

    # ── Módulo 1: Scraping ────────────────────────────────────────────────────
    scrape_result = scrape(
        url          = url,
        browser_name = browser,
        headless     = not headed,
        extra_pages  = scope["paginas_extras"],
        login        = scope["login"],
    )

    # Salva JSON dos elementos
    save_elements_json(scrape_result, report_dir / "elements.json")

    if only_scrape:
        logger.success("Modo --only-scrape: concluído.")
        print_summary(scrape_result, report_dir, passed=True)
        return

    # ── Módulo 2: Plano (IA) + testes (código) ───────────────────────────────
    if no_ai:
        import json as _json
        plan = validate_plan(default_plan(scrape_result), scrape_result, scope)
        (report_dir / "plano.json").write_text(_json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        plan = generate_plan(scrape_result, scope, report_dir / "plano.json")
    if not plan["cenarios"]:
        logger.error("Nenhum cenário válido no plano. Revise o escopo.yaml (fluxos/paginas_extras).")
        return
    logger.info(f"Framework: {FRAMEWORKS[framework]['nome']}")
    test_file = build_tests(framework, plan, scrape_result, scope, report_dir)

    # ── Módulo 3: Validação + Execução ────────────────────────────────────────
    if not validate(framework, test_file, report_dir):
        logger.error(f"Corrija o problema acima antes de executar (veja {test_file.name}).")
        return

    if so_plano:
        logger.success(f"Modo --so-plano: revise {report_dir / 'plano.json'} e {test_file.name}")
        logger.elapsed()
        return

    passed = execute_any(framework, test_file, report_dir, browser, headed, slowmo)
    from modules.report_html import build_report
    rel = build_report(report_dir, framework)
    if rel:
        logger.success(f"Relatório: {rel}")

    # ── Módulo 4: Relatório ───────────────────────────────────────────────────
    print_summary(scrape_result, report_dir, passed)
    logger.elapsed()

    if not no_report:
        open_report(report_dir)


if __name__ == "__main__":
    main()
