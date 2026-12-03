"""
Motor da modalidade API: valida e roda os testes gerados (Robot com RequestsLibrary ou pytest com httpx).
Não abre navegador. O segredo da autenticação vai para os testes pela variável WEBTESTAI_API_SEGREDO.
"""
import os
import subprocess
import sys
from pathlib import Path

from core import logger
from nucleo.resultados import read_results


def faltando(framework: str) -> list:
    """Bibliotecas que o framework precisa e não estão instaladas."""
    precisa = {"robot": [("RequestsLibrary", "robotframework-requests"), ("jsonschema", "jsonschema")],
               "pytest": [("httpx", "httpx"), ("jsonschema", "jsonschema"), ("pytest", "pytest")]}[framework]
    out = []
    for modulo, pacote in precisa:
        try:
            __import__(modulo)
        except ImportError:
            out.append(pacote)
    return out


def validate(framework: str, arquivo: Path, pasta: Path) -> bool:
    if faltando(framework):
        logger.error(f"Instale antes: pip install {' '.join(faltando(framework))}")
        return False
    if framework == "robot":
        try:
            from robot.api import TestSuiteBuilder
            suite = TestSuiteBuilder().build(str(arquivo))
        except Exception as exc:
            logger.error(f"Arquivo .robot inválido: {exc}")
            return False
        if not suite.tests:
            logger.error("O .robot não tem nenhum test case.")
            return False
        logger.success("Validação OK")
        return True
    r = subprocess.run([sys.executable, "-m", "pytest", arquivo.name, "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=str(pasta), capture_output=True, text=True)
    if r.returncode == 0:
        logger.success("Validação OK")
        return True
    logger.error("Arquivo de testes pytest inválido:")
    for linha in (r.stdout + r.stderr).splitlines()[-15:]:
        logger.console.print(f"    [red]{linha}[/red]")
    return False


def env_segredos(pasta: Path) -> dict:
    from core.scope import load_scope
    from nucleo.segredos import ENV_SEGREDO_API, segredo_api
    escopo = Path(pasta) / "escopo.yaml"
    if not escopo.exists():
        return {}
    try:
        valor = segredo_api(load_scope(str(escopo)))
    except Exception:
        return {}
    return {ENV_SEGREDO_API: valor} if valor else {}


def build_run(framework: str, arquivo: Path, pasta: Path, only: list | None = None):
    """(comando, pasta, ambiente) para rodar os testes. only = nomes dos cenários escolhidos."""
    pasta = Path(pasta)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", **env_segredos(pasta)}
    if framework == "robot":
        cmd = [sys.executable, "-m", "robot", "--outputdir", str(pasta), "--consolecolors", "off",
               "--consolewidth", "100"]
        for nome in only or []:
            cmd += ["--test", nome.replace("[", "[[]")]
        return cmd + [str(Path(arquivo).name)], pasta, env
    if framework == "pytest":
        import json
        from modalidades.api.geradores.comum import nomes_de_teste
        cmd = [sys.executable, "-m", "pytest", Path(arquivo).name, "-v", "-p", "no:cacheprovider",
               "--junitxml=junit.xml", "-o", "junit_family=xunit2"]
        if only:
            nomes = nomes_de_teste(json.loads((pasta / "plano.json").read_text(encoding="utf-8")))
            cmd += ["-k", " or ".join(nomes[n] for n in only if n in nomes)]
        return cmd, pasta, env
    return None


def schemathesis_instalado() -> bool:
    import importlib.util
    return importlib.util.find_spec("schemathesis") is not None


def comando_contrato(pasta: Path):
    """Checagem extra de contrato com Schemathesis (opcional, sem IA): gera muitas requisições a partir
    do OpenAPI e confere as respostas. Sem 'ambiente de teste', só GET. Devolve (cmd, env) ou None."""
    from core.scope import load_scope
    from nucleo.segredos import segredo_api
    pasta = Path(pasta)
    if not schemathesis_instalado() or not (pasta / "openapi.json").exists():
        return None
    escopo = load_scope(str(pasta / "escopo.yaml"))
    cmd = [sys.executable, "-m", "schemathesis.cli", "run", str(pasta / "openapi.json"), "--url", escopo["url"],
           "--max-examples", "20", "--max-time", "60", "--no-color"]
    if not escopo.get("ambiente_de_teste"):
        cmd += ["--include-method", "GET"]
    auth, segredo = escopo.get("autenticacao") or {}, segredo_api(escopo)
    if segredo and auth.get("tipo") == "bearer":
        cmd += ["-H", f"Authorization: Bearer {segredo}"]
    elif segredo and auth.get("tipo") == "api_key" and (auth.get("onde") or "header") == "header":
        cmd += ["-H", f"{auth.get('nome') or 'X-API-Key'}: {segredo}"]
    elif segredo and auth.get("tipo") == "basic":
        cmd += ["-a", f"{auth.get('usuario', '')}:{segredo}"]
    return cmd, {**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1", **env_segredos(pasta)}


def rodar_contrato(pasta: Path) -> int | None:
    """Roda a checagem de contrato e grava schemathesis.log (sem segredos). None = não instalado."""
    from nucleo.segredos import limpar_saidas, valores_do_ambiente
    feito = comando_contrato(pasta)
    if feito is None:
        return None
    cmd, env = feito
    with open(Path(pasta) / "schemathesis.log", "w", encoding="utf-8") as log:
        codigo = subprocess.run(cmd, cwd=str(pasta), env=env, stdout=log, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL).returncode
    limpar_saidas(Path(pasta), valores_do_ambiente(env))
    return codigo


def execute_any(framework: str, arquivo: Path, pasta: Path) -> bool:
    """Execução pela linha de comando: mostra o log e grava execucao.log."""
    cmd, cwd, env = build_run(framework, arquivo, pasta)
    logger.step(5, f"Executando testes de API ({framework})")
    with open(Path(pasta) / "execucao.log", "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace")
        for linha in proc.stdout:
            print(linha, end="")
            log.write(linha)
        proc.wait()
    from nucleo.segredos import limpar_saidas, valores_do_ambiente
    limpar_saidas(Path(pasta), valores_do_ambiente(env))
    res = read_results(Path(pasta), framework)
    return bool(res) and all(r["passou"] for r in res)
