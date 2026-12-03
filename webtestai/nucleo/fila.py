"""
Fila de execução (Fase 2): a tela não espera mais o teste terminar.

  Rodar -> enfileirar() grava o pedido no banco (status na_fila) e garante um trabalhador
  -> trabalhador.py (processo separado, sem janela) pega um pedido por vez, roda, grava
     execucao.log enquanto roda, monta o relatório e salva os resultados no banco
  -> a tela só lê o status e o log.

Se a tela fechar ou recarregar, o teste continua. Um pedido por vez: dois testes não disputam
o navegador. O status fica no banco (na_fila, rodando, concluida, falhou, cancelada).
"""
import os
import sys
import shutil
import subprocess
from pathlib import Path

from nucleo import armazenamento

PKG = Path(__file__).resolve().parents[1]                       # pasta webtestai/


# ── Processo vivo? (sem dependências; funciona no Windows e no Linux/Mac) ─────

def processo_vivo(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k32.OpenProcess(0x1000 | 0x100000, False, pid)        # QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if not h:
            return False
        try:
            return k32.WaitForSingleObject(h, 0) == 0x102              # WAIT_TIMEOUT = ainda rodando
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:                                                              # processo zumbi (filho já terminado)
        return os.waitpid(pid, os.WNOHANG) == (0, 0)
    except ChildProcessError:
        return True


def _pid_arq() -> Path:
    return armazenamento.ARQUIVO.parent / "trabalhador.pid"


def _pid_trabalhador():
    try:
        return int(_pid_arq().read_text().strip())
    except (OSError, ValueError):
        return None


def trabalhador_ativo() -> bool:
    return processo_vivo(_pid_trabalhador())


# ── Lado da tela ─────────────────────────────────────────────────────────────

def enfileirar(pasta: Path, framework: str, navegador: str = "chromium", visivel: bool = False,
               pausa_ms: int = 0, cenarios: list | None = None, chave_ia: str = "", contrato: bool = False) -> int:
    """Põe o pedido na fila e garante que há um trabalhador rodando. Devolve o id da execução."""
    from nucleo.orquestrador import modalidade_da_pasta
    modalidade = modalidade_da_pasta(Path(pasta))
    pedido = {"pasta": str(pasta), "framework": framework, "navegador": navegador, "visivel": bool(visivel),
              "pausa_ms": int(pausa_ms), "cenarios": list(cenarios or []), "modalidade": modalidade,
              "contrato": bool(contrato)}
    eid = armazenamento.criar_execucao(Path(pasta), framework, pedido,
                                       navegador=navegador if modalidade == "web" else "", modalidade=modalidade)
    garantir_trabalhador(chave_ia)
    return eid


def garantir_trabalhador(chave_ia: str = ""):
    """Sobe o trabalhador se não houver um vivo. Também recolhe execuções que ficaram 'rodando'
    porque o computador desligou ou o processo caiu."""
    recolher_orfas()
    if trabalhador_ativo():
        return
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    if chave_ia:
        env["GEMINI_API_KEY"] = chave_ia
    opcoes = {}
    if os.name == "nt":
        opcoes["creationflags"] = 0x08000000 | 0x00000200          # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    else:
        opcoes["start_new_session"] = True
    _pid_arq().parent.mkdir(parents=True, exist_ok=True)
    env["WEBTESTAI_BANCO"] = str(armazenamento.ARQUIVO)       # o trabalhador usa o mesmo banco e o mesmo cofre
    from nucleo import segredos
    env["WEBTESTAI_COFRE"] = str(segredos.ARQUIVO)
    proc = subprocess.Popen([sys.executable, str(PKG / "trabalhador.py")], cwd=str(PKG), env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            **opcoes)
    _pid_arq().write_text(str(proc.pid))


def recolher_orfas():
    for e in armazenamento.listar(limite=50, status=("rodando",)):
        if not processo_vivo(e.get("pid")):
            _anotar_log(Path(e["pasta"]), "\n[Web Testaí] Execução interrompida (o processo parou antes de terminar).\n")
            armazenamento.marcar(e["id"], "falhou")


def cancelar(execucao_id: int):
    """Tira da fila (se ainda não começou) ou encerra o teste em andamento."""
    e = armazenamento.obter(execucao_id)
    if not e or e["status"] not in ("na_fila", "rodando"):
        return
    if e["status"] == "rodando" and processo_vivo(e.get("pid")):
        _encerrar(e["pid"])
    _anotar_log(Path(e["pasta"]), "\n[Web Testaí] Execução cancelada.\n")
    armazenamento.marcar(execucao_id, "cancelada")


def _encerrar(pid: int):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(pid), signal.SIGTERM)
    except Exception:
        pass


def _anotar_log(pasta: Path, texto: str):
    try:
        with open(pasta / "execucao.log", "a", encoding="utf-8") as f:
            f.write(texto)
    except OSError:
        pass


def ler_log(pasta: Path, ultimas: int = 40) -> str:
    arq = Path(pasta) / "execucao.log"
    if not arq.exists():
        return ""
    linhas = [l for l in arq.read_text(encoding="utf-8", errors="replace").splitlines()
              if l.strip() and not set(l.strip()) <= set("─━═╭╮╰╯│ ")]
    return "\n".join(linhas[-ultimas:])


# ── Lado do trabalhador ──────────────────────────────────────────────────────

def rodar(execucao: dict) -> str:
    """Executa um pedido da fila. Cada teste roda num processo-filho com o seu próprio grupo,
    para que Cancelar encerre o navegador junto. Devolve o status final."""
    import json
    from nucleo.contratos import PedidoExecucao
    from nucleo.orquestrador import MODALIDADES
    from nucleo.relatorio import build_report
    from nucleo.resultados import read_results

    pedido = json.loads(execucao["pedido"])
    pasta, fw = Path(pedido["pasta"]), pedido["framework"]
    mod = MODALIDADES[pedido.get("modalidade") or execucao.get("modalidade") or "web"]
    for antigo in ("output.xml", "junit.xml", "relatorio.html", "execucao.log", "report.html", "log.html"):
        (pasta / antigo).unlink(missing_ok=True)                    # resultado anterior não conta
    shutil.rmtree(pasta / "screenshots", ignore_errors=True)

    try:
        # Refaz o teste a partir do plano com o código ATUAL: a interface pode ter gerado o arquivo
        # com código velho na memória (git pull sem reiniciar o Streamlit)
        arquivo = mod.regenerar(pasta, fw, forcar=True)
        run = mod.motor.comando(PedidoExecucao(framework=fw, arquivo=arquivo, pasta=pasta,
                                               navegador=pedido.get("navegador") or "chromium",
                                               visivel=pedido.get("visivel", False), pausa_ms=pedido.get("pausa_ms", 0),
                                               cenarios=pedido.get("cenarios") or None))
    except Exception as exc:
        _anotar_log(pasta, f"[Web Testaí] Não foi possível preparar o teste: {exc}\n")
        armazenamento.concluir(execucao["id"], "falhou", [])
        return "falhou"
    if run is None:
        _anotar_log(pasta, "[Web Testaí] Cypress não está instalado: cd webtestai/cypress_runner && npm install\n")
        armazenamento.concluir(execucao["id"], "falhou", [])
        return "falhou"

    cmd, cwd, env = run
    opcoes = {"creationflags": 0x08000000} if os.name == "nt" else {}
    with open(pasta / "execucao.log", "w", encoding="utf-8", buffering=1) as log:
        proc = subprocess.Popen(cmd, cwd=str(cwd), env={**env, "COLUMNS": "160", "TERM": "dumb"},
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **opcoes)
        codigo = proc.wait()
    from nucleo.segredos import limpar_saidas, valores_do_ambiente
    limpar_saidas(pasta, valores_do_ambiente(env))         # senha/token nunca ficam no log do teste

    if (armazenamento.obter(execucao["id"]) or {}).get("status") == "cancelada":
        return "cancelada"
    if pedido.get("contrato") and mod.nome == "api":          # checagem extra (Schemathesis), opcional
        from modalidades.api.motor import rodar_contrato
        _anotar_log(pasta, "\n[Web Testaí] Checagem de contrato com Schemathesis...\n")
        if rodar_contrato(pasta) is None:
            _anotar_log(pasta, "[Web Testaí] Schemathesis não instalado: pip install schemathesis\n")
    try:
        build_report(pasta, fw)
    except Exception as exc:
        _anotar_log(pasta, f"[Web Testaí] Relatório não gerado: {exc}\n")
    res = read_results(pasta, fw)
    status = "concluida" if res else "falhou"           # sem resultado = o framework parou antes dos testes
    armazenamento.concluir(execucao["id"], status, res, codigo_saida=codigo)
    return status


def trabalhar():
    """Laço do trabalhador: roda a fila até esvaziar e sai."""
    _pid_arq().parent.mkdir(parents=True, exist_ok=True)
    _pid_arq().write_text(str(os.getpid()))
    try:
        while True:
            execucao = armazenamento.pegar_proxima(os.getpid())
            if execucao is None:
                break
            try:
                rodar(execucao)
            except Exception as exc:                         # nunca deixa a execução presa em 'rodando'
                _anotar_log(Path(execucao["pasta"]), f"\n[Web Testaí] Erro inesperado: {exc}\n")
                armazenamento.concluir(execucao["id"], "falhou", [])
    finally:
        if _pid_trabalhador() == os.getpid():
            _pid_arq().unlink(missing_ok=True)
