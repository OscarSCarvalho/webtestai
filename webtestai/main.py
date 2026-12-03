"""
WebTestAI — Ponto de entrada principal
Uso: python main.py <URL> [opções]
"""

import sys
import argparse
from pathlib import Path

# Garante que o projeto está no path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import DEFAULT_BROWSER
from modalidades.web.geradores import FRAMEWORKS
from modalidades.api.geradores import FRAMEWORKS as FRAMEWORKS_API
from nucleo.orquestrador import executar, pasta_da_execucao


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
  python main.py --escopo exemplos/api/loja_api.yaml --framework pytest   (API REST, a partir do OpenAPI)
        """,
    )
    parser.add_argument("url", nargs="?", default=None, help="URL (opcional se estiver no escopo.yaml)")
    parser.add_argument("--escopo",     default=None, help="Arquivo YAML com objetivo, fluxos e login (a diretriz da IA)")
    parser.add_argument("--framework",  default="robot", choices=list(dict.fromkeys([*FRAMEWORKS, *FRAMEWORKS_API])),
                        help="Framework dos testes gerados (padrão: robot). Web: robot, playwright, cypress; "
                             "API (escopo com modalidade: api): robot, pytest")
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
    """Compatibilidade: a pasta agora é criada pelo orquestrador."""
    return pasta_da_execucao(url)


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

    # O fluxo inteiro fica no núcleo (nucleo/orquestrador.py); aqui só a linha de comando.
    return executar(url=url, browser=browser, headed=headed, no_ai=no_ai, only_scrape=only_scrape,
                    no_report=no_report, escopo=escopo, so_plano=so_plano, saida=saida,
                    framework=framework, slowmo=slowmo, escopo_padrao=Path(__file__).parent / "escopo.yaml")


if __name__ == "__main__":
    main()
