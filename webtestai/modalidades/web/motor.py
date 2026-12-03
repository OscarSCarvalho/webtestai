"""
Motor da modalidade Web (antigo modules/executor.py, Fase 1: só mudou de lugar).
Valida e executa os testes gerados em Robot Framework, Playwright (pytest) ou Cypress.
A leitura dos resultados no formato comum fica em nucleo/resultados.py.
"""

import os
import sys
import json
import shutil
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pasta webtestai/
from core import logger
from config.settings import BROWSER_CHANNEL
from nucleo.resultados import read_results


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


def build_command(robot_file: Path, output_dir: Path, browser: str = "chromium", headed: bool = False,
                  slowmo: int = 0) -> list:
    """Monta o comando do Robot Framework (usado pela CLI e pela interface web).
    slowmo = pausa em milissegundos entre cada ação (para acompanhar o teste no navegador)."""
    variables = [
        f"BROWSER:{browser}",
        f"HEADLESS:{'False' if headed else 'True'}",
        f"CHANNEL:{BROWSER_CHANNEL}",
        f"SLOWMO:{int(slowmo)}ms",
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


# ══════════════════════════════════════════════════════════════════════════════
# Vários frameworks
# ══════════════════════════════════════════════════════════════════════════════

# Fica em webtestai/cypress_runner (onde está o node_modules do npm install)
CYPRESS_RUNNER = Path(__file__).resolve().parents[2] / "cypress_runner"


CYPRESS_CLI = CYPRESS_RUNNER / "node_modules" / "cypress" / "bin" / "cypress"


def _node() -> str | None:
    """Caminho do Node.js (no Windows prefere node.exe)."""
    return shutil.which("node.exe") or shutil.which("node") if os.name == "nt" else shutil.which("node")


def cypress_installed() -> bool:
    """Cypress roda a partir de webtestai/cypress_runner (npm install feito uma vez)."""
    return _node() is not None and CYPRESS_CLI.exists()


def validate(framework: str, test_file: Path, output_dir: Path) -> bool:
    """Confere se o arquivo gerado é válido antes de executar."""
    if framework == "robot":
        return dry_run(test_file, output_dir)
    if framework == "playwright":
        logger.info("Validando testes Playwright (pytest --collect-only)...")
        r = subprocess.run([sys.executable, "-m", "pytest", test_file.name, "--collect-only", "-q",
                            "-p", "no:cacheprovider"], cwd=str(output_dir), capture_output=True, text=True)
        if r.returncode == 0:
            logger.success("Validação OK")
            return True
        logger.error("Arquivo de testes Playwright inválido:")
        for line in (r.stdout + r.stderr).splitlines()[-15:]:
            logger.console.print(f"    [red]{line}[/red]")
        return False
    if framework == "cypress":
        node = _node()
        if not node:
            logger.warning("Node.js não encontrado: arquivo Cypress gerado, mas não validado.")
            return True
        r = subprocess.run([node, "--check", str(test_file)], capture_output=True, text=True)
        if r.returncode == 0:
            logger.success("Validação OK (sintaxe JavaScript)")
            return True
        logger.error(f"Arquivo Cypress inválido: {r.stderr[-400:]}")
        return False
    return False


def env_segredos(output_dir: Path) -> dict:
    """Senha do login para os testes gerados (eles a leem de WEBTESTAI_LOGIN_SENHA; o Cypress, de
    CYPRESS_WEBTESTAI_LOGIN_SENHA). Vem do escopo da execução, resolvido do cofre só em memória."""
    from core.scope import load_scope
    from nucleo.segredos import ENV_SENHA_LOGIN
    escopo = output_dir / "escopo.yaml"
    if not escopo.exists():
        return {}
    try:
        senha = str((load_scope(str(escopo)).get("login") or {}).get("senha") or "")
    except Exception:          # escopo antigo/incompleto: o teste roda como antes
        return {}
    return {ENV_SENHA_LOGIN: senha, f"CYPRESS_{ENV_SENHA_LOGIN}": senha} if senha else {}


def build_run(framework: str, test_file: Path, output_dir: Path, browser: str = "chromium",
              headed: bool = False, only: list | None = None, slowmo: int = 0):
    """
    Monta (comando, pasta, variáveis de ambiente) para executar os testes.
    only = nomes dos cenários a rodar (None = todos). Retorna None se o framework não estiver instalado.
    """
    env = {**os.environ, "BROWSER": browser, "HEADLESS": "false" if headed else "true", "SLOWMO": str(int(slowmo)),
           "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", **env_segredos(output_dir)}
    if framework == "robot":
        cmd = build_command(test_file, output_dir, browser, headed, slowmo)
        for name in only or []:
            cmd[-1:-1] = ["--test", name.replace("[", "[[]")]
        return cmd, output_dir, env
    if framework == "playwright":
        from modalidades.web.geradores.comum import slug
        cmd = [sys.executable, "-m", "pytest", test_file.name, "-v", "-p", "no:cacheprovider",
               "--junitxml=junit.xml", "-o", "junit_family=xunit2"]
        if only:
            cmd += ["-k", " or ".join(f"test_{slug(n)}" for n in only)]
        return cmd, output_dir, env
    if framework == "cypress":
        if not cypress_installed():
            return None
        spec = CYPRESS_RUNNER / "cypress" / "e2e" / "cenarios.cy.js"
        spec.parent.mkdir(parents=True, exist_ok=True)
        content = test_file.read_text(encoding="utf-8")
        if only:   # roda só os escolhidos: it(...) dos outros vira it.skip(...)
            for line in list(content.splitlines()):
                st = line.strip()
                if st.startswith("it(") and not any(json.dumps(n, ensure_ascii=False) in st for n in only):
                    content = content.replace(line, line.replace("it(", "it.skip(", 1))
        spec.write_text(content, encoding="utf-8")
        # Chama o Node direto com o CLI do Cypress (sem npx): no Windows o "npx" achado pelo
        # Git Bash é um script de Linux e dava "WinError 193 não é um aplicativo Win32 válido"
        cmd = [_node(), str(CYPRESS_CLI), "run", "--spec", "cypress/e2e/cenarios.cy.js",
               "--reporter", "junit",
               "--reporter-options", f"mochaFile={output_dir / 'junit.xml'},toConsole=false",
               "--config", f"screenshotsFolder={output_dir / 'screenshots'},video=false"]
        if headed:
            cmd.append("--headed")
        if slowmo:
            cmd += ["--env", f"SLOWMO={int(slowmo)}"]
        return cmd, CYPRESS_RUNNER, env
    return None


def execute_any(framework: str, test_file: Path, output_dir: Path, browser: str = "chromium",
                headed: bool = False, slowmo: int = 0) -> bool:
    """Execução pela linha de comando (main.py). Mostra o log e salva em execucao.log."""
    run = build_run(framework, test_file, output_dir, browser, headed, slowmo=slowmo)
    if run is None:
        logger.warning("Cypress não está instalado. Para rodar: cd webtestai/cypress_runner && npm install")
        logger.info(f"O arquivo gerado está em: {test_file}")
        return False
    cmd, cwd, env = run
    logger.step(5, f"Executando testes ({framework})")
    with open(output_dir / "execucao.log", "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace")
        for line in proc.stdout:
            print(line, end="")
            log.write(line)
        proc.wait()
    from nucleo.segredos import limpar_saidas, valores_do_ambiente
    limpar_saidas(output_dir, valores_do_ambiente(env))     # senha nunca fica no output.xml / log.html
    passed = proc.returncode == 0
    (logger.success if passed else logger.warning)(
        "Todos os testes passaram! ✓" if passed else f"Alguns testes falharam (código {proc.returncode})")
    return passed
