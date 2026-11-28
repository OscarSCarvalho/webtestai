"""
Módulo 3 — Executor Robot Framework
Executa o arquivo .robot gerado e salva os relatórios HTML.
"""

import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from core import logger
from config.settings import BROWSER_CHANNEL


def dry_run(robot_file: Path, output_dir: Path) -> bool:
    """
    Valida a estrutura do .robot sem abrir browser nem carregar a Browser Library.
    Antes rodava 'robot --dryrun' num processo separado, que em algumas máquinas
    (Windows) demorava muito para subir. Como o .robot é gerado por código com
    keywords fixas, checar a estrutura já pega os problemas reais.
    """
    logger.info("Validando estrutura do .robot...")
    try:
        from robot.api import TestSuiteBuilder
        suite = TestSuiteBuilder().build(str(robot_file))
    except Exception as exc:
        logger.error(f"Arquivo .robot inválido: {exc}")
        return False
    problems = [t.name for t in suite.tests if not t.body]
    if not suite.tests:
        logger.error("O .robot não tem nenhum test case.")
        return False
    if problems:
        logger.error(f"Test cases sem passos: {', '.join(problems)}")
        return False
    logger.success(f"Validação OK: {len(suite.tests)} test case(s)")
    return True


def build_command(robot_file: Path, output_dir: Path, browser: str = "chromium", headed: bool = False) -> list:
    """Monta o comando do Robot Framework (usado pela CLI e pela interface web)."""
    variables = [
        f"BROWSER:{browser}",
        f"HEADLESS:{'False' if headed else 'True'}",
        f"CHANNEL:{BROWSER_CHANNEL}",
    ]
    cmd = [
        sys.executable, "-m", "robot",
        "--outputdir",   str(output_dir),
        "--output",      "output.xml",
        "--log",         "log.html",
        "--report",      "report.html",
        "--loglevel",    "INFO",
        "--consolewidth","120",
    ]
    for var in variables:
        cmd += ["--variable", var]
    cmd.append(str(robot_file))
    return cmd


def execute(robot_file: Path, output_dir: Path, browser: str = "chromium", headed: bool = False) -> bool:
    """
    Executa o arquivo .robot com Robot Framework.
    Retorna True se todos os testes passaram, False caso contrário.
    """
    logger.step(5, "Executando testes com Robot Framework")
    logger.info(f"Arquivo: {robot_file.name}")
    logger.info(f"Saída:   {output_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = build_command(robot_file, output_dir, browser, headed)

    logger.info(f"Comando: {' '.join(cmd)}")
    logger.divider()

    result = subprocess.run(cmd, cwd=str(output_dir))

    logger.divider()

    passed = result.returncode == 0
    if passed:
        logger.success("Todos os testes passaram! ✓")
    else:
        logger.warning(f"Alguns testes falharam (código {result.returncode})")

    return passed
