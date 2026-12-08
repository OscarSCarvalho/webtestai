"""
Motor da modalidade Mobile: valida e roda os testes gerados (Robot com AppiumLibrary ou pytest com Appium).
Antes de rodar, garante o Appium no ar e um aparelho ligado. A senha do login vai pela variável
WEBTESTAI_LOGIN_SENHA, como na Web.
"""
import os
import subprocess
import sys
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pasta webtestai/ (rodando como lançador)
from core import logger
from modalidades.mobile import aparelho
from nucleo.resultados import read_results


def faltando(framework: str) -> list:
    """Pacotes ausentes ou velhos demais. Versão velha (ex.: Appium-Python-Client 3 com selenium 4.32, num
    Python fora do .venv) quebra o Open Application com "'NoneType' object has no attribute 'ca_certs'"."""
    precisa = {"robot": [("AppiumLibrary", "robotframework-appiumlibrary", 3), ("appium", "Appium-Python-Client", 4)],
               "pytest": [("appium", "Appium-Python-Client", 4), ("pytest", "pytest", 0)]}[framework]
    out = []
    for modulo, pacote, minima in precisa:
        try:
            __import__(modulo)
            if int(metadata.version(pacote).split(".")[0]) < minima:
                raise ImportError
        except (ImportError, ValueError):
            out.append(f'"{pacote}>={minima}"' if minima else pacote)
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
        logger.success(f"Validação OK: {len(suite.tests)} test case(s)")
        return True
    r = subprocess.run([sys.executable, "-m", "pytest", Path(arquivo).name, "--collect-only", "-q",
                        "-p", "no:cacheprovider"], cwd=str(pasta), capture_output=True, text=True)
    if r.returncode == 0:
        logger.success("Validação OK")
        return True
    logger.error("Arquivo de testes pytest inválido:")
    for linha in (r.stdout + r.stderr).splitlines()[-15:]:
        logger.console.print(f"    [red]{linha}[/red]")
    return False


def _escopo(pasta: Path) -> dict:
    from core.scope import load_scope
    try:
        return load_scope(str(Path(pasta) / "escopo.yaml"))
    except Exception:
        return {}


def preparar(pasta: Path) -> list:
    """Appium no ar e aparelho ligado (liga o emulador do perfil, se houver). Devolve o que faltou."""
    escopo = _escopo(pasta)
    pf = aparelho.perfil(escopo)
    if not aparelho.garantir_appium(pf["appium"]):
        return [f"Appium não está no ar em {pf['appium']} (rode `appium` num terminal)."]
    if not aparelho.aparelhos() and pf["avd"]:
        logger.info(f"Ligando o emulador {pf['avd']}...")
        aparelho.ligar_emulador(pf["avd"])
    if not aparelho.aparelhos():
        return ["Nenhum aparelho Android ligado (adb devices): ligue o emulador ou conecte o celular."]
    return []


def build_run(framework: str, arquivo: Path, pasta: Path, only: list | None = None, pausa_ms: int = 0,
              preparar_antes: bool = True):
    """(comando, pasta, ambiente) para rodar os testes. only = nomes dos cenários escolhidos.
    preparar_antes: o comando passa pelo lançador deste arquivo, que sobe o Appium e liga o aparelho
    antes (assim a tela pode montar o comando sem efeito colateral e a fila só executa)."""
    cmd, cwd, env = _comando(framework, arquivo, pasta, only, pausa_ms)
    if preparar_antes:
        cmd = [sys.executable, str(Path(__file__).resolve()), "--pasta", str(pasta), "--", *cmd]
    return cmd, cwd, env


def _comando(framework: str, arquivo: Path, pasta: Path, only: list | None, pausa_ms: int):
    from modalidades.web.motor import env_segredos
    pasta = Path(pasta).resolve()       # o Robot roda dentro da pasta: --outputdir relativo criaria outra dentro
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "PAUSA_MS": str(int(pausa_ms)),
           **env_segredos(pasta)}
    if framework == "robot":
        cmd = [sys.executable, "-m", "robot", "--outputdir", str(pasta), "--consolecolors", "off",
               "--consolewidth", "100", "--variable", f"PAUSA:{int(pausa_ms)}"]
        for nome in only or []:
            cmd += ["--test", nome.replace("[", "[[]")]
        return cmd + [Path(arquivo).name], pasta, env
    if framework == "pytest":
        from modalidades.web.geradores.comum import slug
        cmd = [sys.executable, "-m", "pytest", Path(arquivo).name, "-v", "-p", "no:cacheprovider",
               "--junitxml=junit.xml", "-o", "junit_family=xunit2"]
        if only:
            cmd += ["-k", " or ".join(f"test_{slug(n)}" for n in only)]
        return cmd, pasta, env
    raise ValueError(f"Framework {framework} não existe para Mobile")


def execute_any(framework: str, arquivo: Path, pasta: Path, pausa_ms: int = 0) -> bool:
    """Execução pela linha de comando: prepara o aparelho, mostra o log e grava execucao.log."""
    logger.step(5, f"Executando testes Mobile ({framework})")
    faltou = preparar(pasta)
    if faltou:
        for f in faltou:
            logger.error(f)
        return False
    cmd, cwd, env = build_run(framework, arquivo, pasta, pausa_ms=pausa_ms, preparar_antes=False)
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
    passou = bool(res) and all(r["passou"] for r in res)
    (logger.success if passou else logger.warning)(
        "Todos os testes passaram! ✓" if passou else "Houve falhas (veja relatorio.html)")
    return passou


if __name__ == "__main__":      # lançador: python motor.py --pasta <pasta> -- <comando do Robot/pytest>
    i = sys.argv.index("--")
    pasta_arg = Path(sys.argv[sys.argv.index("--pasta") + 1])
    print("[Web Testaí] Preparando o Appium e o aparelho...", flush=True)
    problemas = preparar(pasta_arg)
    if problemas:
        for p in problemas:
            print(f"[Web Testaí] {p}", flush=True)
        sys.exit(3)
    sys.exit(subprocess.call(sys.argv[i + 1:], cwd=str(pasta_arg)))
