"""
Aparelho e Appium: o que o mapeador e o motor precisam para falar com o celular.

O escopo Mobile diz QUAL app (apk ou pacote já instalado) e, opcionalmente, QUAL aparelho
(perfil: endereço do Appium, udid, AVD). Daqui saem as capabilities, iguais no mapeamento
e nos testes gerados, para o teste rodar no mesmo ambiente em que o app foi mapeado.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APPIUM_PADRAO = "http://127.0.0.1:4723"
ESPERA_INSTALACAO_MS = 180_000     # 1ª instalação num emulador recém-ligado passa dos 20s padrão do Appium
LOG_APPIUM = Path(__file__).resolve().parents[2] / "dados" / "appium.log"


def perfil(escopo: dict) -> dict:
    """Perfil do aparelho do escopo, com os padrões preenchidos."""
    p = dict(escopo.get("aparelho") or {})
    return {"plataforma": (p.get("plataforma") or "android").lower(),
            "appium": (p.get("appium") or APPIUM_PADRAO).rstrip("/"),
            "udid": str(p.get("udid") or ""), "avd": str(p.get("avd") or "")}


def caminho_app(escopo: dict) -> str:
    """Caminho absoluto do .apk (relativo à pasta webtestai/ ou à raiz do projeto)."""
    app = str(escopo.get("app") or "").strip()
    if not app or app.startswith(("http://", "https://")):
        return app
    p = Path(app)
    if not p.is_absolute():
        base = Path(__file__).resolve().parents[2]
        p = next((c for c in (base / app, base.parent / app) if c.exists()), base / app)
    return str(p)


def capabilities(escopo: dict) -> dict:
    """Capabilities W3C do Appium (UiAutomator2). noReset falso: cada sessão começa com o app limpo."""
    pf = perfil(escopo)
    caps = {
        "platformName": "Android",
        "appium:automationName": "UiAutomator2",
        "appium:autoGrantPermissions": True,
        # aceita qualquer tela inicial (o splash de muitos apps some antes de o Appium ver)
        "appium:appWaitActivity": "*",
        "appium:noReset": False,
        "appium:newCommandTimeout": 300,
        "appium:disableWindowAnimation": True,
        "appium:uiautomator2ServerInstallTimeout": ESPERA_INSTALACAO_MS,
        "appium:adbExecTimeout": ESPERA_INSTALACAO_MS,
        "appium:androidInstallTimeout": ESPERA_INSTALACAO_MS,
        "appium:uiautomator2ServerLaunchTimeout": 120_000,
        # o padrão (10s) espera a tela "parar" a cada comando: com animação, um voltar levava 14s.
        # As esperas dos testes já são explícitas (esperar o elemento aparecer).
        "appium:settings[waitForIdleTimeout]": 300,
    }
    if escopo.get("app"):
        caps["appium:app"] = caminho_app(escopo)
    if escopo.get("pacote"):
        caps["appium:appPackage"] = escopo["pacote"]
    if escopo.get("atividade"):
        caps["appium:appActivity"] = escopo["atividade"]
    if pf["udid"]:
        caps["appium:udid"] = pf["udid"]
    return caps


# ── Android SDK ──────────────────────────────────────────────────────────────

def _sdk() -> Path | None:
    for v in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(v) and Path(os.environ[v]).exists():
            return Path(os.environ[v])
    padrao = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
    return padrao if padrao.exists() else None


def adb() -> str | None:
    sdk = _sdk()
    exe = "adb.exe" if os.name == "nt" else "adb"
    if sdk and (sdk / "platform-tools" / exe).exists():
        return str(sdk / "platform-tools" / exe)
    return shutil.which("adb")


def emulador() -> str | None:
    sdk = _sdk()
    exe = "emulator.exe" if os.name == "nt" else "emulator"
    return str(sdk / "emulator" / exe) if sdk and (sdk / "emulator" / exe).exists() else None


def aparelhos() -> list:
    """Aparelhos prontos no adb (['emulator-5554', ...])."""
    exe = adb()
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "devices"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    return [l.split()[0] for l in out.splitlines()[1:] if l.strip().endswith("device")]


def avds() -> list:
    exe = emulador()
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "-list-avds"], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return []
    return [l.strip() for l in out.splitlines() if l.strip() and not l.startswith(("INFO", "WARNING", "ERROR"))]


def ligar_emulador(avd: str, espera_s: int = 240) -> bool:
    """Liga o emulador (sem janela de terminal) e espera o Android terminar de iniciar."""
    exe = emulador()
    if not exe or avd not in avds():
        return False
    _destacado([exe, "-avd", avd, "-no-snapshot-save", "-no-boot-anim", "-no-audio"],
               LOG_APPIUM.with_name("emulador.log"))
    fim = time.time() + espera_s
    while time.time() < fim:
        for serial in aparelhos():
            r = subprocess.run([adb(), "-s", serial, "shell", "getprop", "sys.boot_completed"],
                               capture_output=True, text=True)
            if r.stdout.strip() == "1":
                return True
        time.sleep(5)
    return False


# ── Appium ───────────────────────────────────────────────────────────────────

def appium_pronto(url: str = APPIUM_PADRAO) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/status", timeout=3) as r:
            return bool(json.loads(r.read()).get("value", {}).get("ready"))
    except Exception:
        return False


def appium_exe() -> str | None:
    return shutil.which("appium.cmd") or shutil.which("appium") if os.name == "nt" else shutil.which("appium")


def driver_uiautomator2() -> bool:
    """O driver UiAutomator2 do Appium está instalado (appium driver install uiautomator2)?"""
    exe = appium_exe()
    if not exe:
        return False
    try:
        out = subprocess.run([exe, "driver", "list", "--installed", "--json"], capture_output=True, text=True,
                             timeout=60, shell=False).stdout
        return "uiautomator2" in json.loads(out or "{}")
    except Exception:
        return False


def _destacado(cmd: list, log: Path):
    """Processo que continua vivo depois que o Web Testaí termina (Appium, emulador)."""
    log.parent.mkdir(parents=True, exist_ok=True)
    extra = {}
    if os.name == "nt":
        extra["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | \
            subprocess.CREATE_NO_WINDOW
    else:
        extra["start_new_session"] = True
    return subprocess.Popen(cmd, stdout=open(log, "w", encoding="utf-8"), stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, **extra)


def garantir_appium(url: str = APPIUM_PADRAO, espera_s: int = 60) -> bool:
    """Appium no ar: usa o que já está rodando ou sobe um (só para endereço local)."""
    if appium_pronto(url):
        return True
    from urllib.parse import urlparse
    u = urlparse(url)
    exe = appium_exe()
    if not exe or u.hostname not in ("127.0.0.1", "localhost"):
        return False
    _destacado([exe, "--address", "127.0.0.1", "--port", str(u.port or 4723), "--log-level", "warn"], LOG_APPIUM)
    fim = time.time() + espera_s
    while time.time() < fim:
        if appium_pronto(url):
            return True
        time.sleep(1)
    return False


def pendencias(escopo: dict | None = None) -> list:
    """O que falta para mapear/rodar no Android, com o comando que resolve."""
    out = []
    for modulo, pacote in (("appium", "Appium-Python-Client"), ("AppiumLibrary", "robotframework-appiumlibrary")):
        try:
            __import__(modulo)
        except ImportError:
            out.append(f"Instale: pip install {pacote}")
    if not adb():
        out.append("Android SDK não encontrado: instale o Android Studio (ou as platform-tools) e defina ANDROID_HOME.")
    url = perfil(escopo or {})["appium"]
    if not appium_pronto(url):
        if not appium_exe():
            out.append("Appium não instalado: npm install -g appium && appium driver install uiautomator2")
        elif not driver_uiautomator2():
            out.append("Driver do Android não instalado: appium driver install uiautomator2")
    if adb() and not aparelhos():
        nomes = avds()
        out.append("Nenhum aparelho ligado: " + (f"ligue o emulador ({', '.join(nomes)}) no Ambiente ou no Android Studio"
                                                 if nomes else "conecte um celular com depuração USB ou crie um emulador "
                                                               "no Android Studio (Device Manager)."))
    if escopo and escopo.get("app") and not str(escopo["app"]).startswith("http") \
            and not Path(caminho_app(escopo)).exists():
        out.append(f"Arquivo do app não encontrado: {caminho_app(escopo)}")
    return out


if __name__ == "__main__":       # diagnóstico rápido: python -m modalidades.mobile.aparelho
    print("adb:", adb(), "| aparelhos:", aparelhos(), "| AVDs:", avds())
    print("appium:", appium_exe(), "| no ar:", appium_pronto())
    print("pendências:", pendencias() or "nenhuma")
    sys.exit(0)
