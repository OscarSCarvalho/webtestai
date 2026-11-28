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
    Valida o .robot sem abrir browser (sintaxe, keywords e variáveis).
    Se falhar aqui, o problema é na geração — não adianta executar.
    """
    logger.info("Validando .robot com --dryrun...")
    dry_dir = output_dir / "dryrun"
    cmd = [sys.executable, "-m", "robot", "--dryrun", "--outputdir", str(dry_dir),
           "--output", "NONE", "--report", "NONE", "--log", "NONE", "--console", "dotted",
           str(robot_file)]
    result = subprocess.run(cmd, cwd=str(output_dir), capture_output=True, text=True)
    if result.returncode == 0:
        logger.success("Dry-run OK: arquivo .robot válido")
        return True
    logger.error("Dry-run encontrou erros no .robot gerado:")
    for line in (result.stdout + result.stderr).splitlines()[-25:]:
        if line.strip():
            logger.console.print(f"    [red]{line}[/red]")
    return False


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
