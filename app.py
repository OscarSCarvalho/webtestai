"""
Web Testaí — Interface web
Rode na raiz do repositório:   streamlit run app.py

Fluxo (inspirado em ferramentas como TestSprite):
  1. Preencher o que testar  →  2. Revisar o plano da IA  →  3. Rodar  →  4. Ver o resultado
"""

import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import json
import yaml
import streamlit as st

ROOT = Path(__file__).resolve().parent
PKG = ROOT / "webtestai"
REPORTS = PKG / "reports"
sys.path.insert(0, str(PKG))

from dotenv import dotenv_values  # noqa: E402

ENV = dotenv_values(PKG / "config" / ".env")

st.set_page_config(page_title="Web Testaí", page_icon="🧪", layout="wide")


# ── Utilitários ───────────────────────────────────────────────────────────────

def lines(text: str) -> list:
    return [l.strip() for l in (text or "").splitlines() if l.strip()]


def new_run_dir(url: str) -> Path:
    domain = urlparse(url).netloc.replace(".", "_").replace(":", "_") or "local"
    d = REPORTS / f"{domain}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_streaming(cmd: list, box, extra_env: dict | None = None) -> int:
    """Roda um comando e mostra o log ao vivo na tela."""
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
           "COLUMNS": "160", "TERM": "dumb", **(extra_env or {})}
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    log = []
    for line in proc.stdout:
        if line.strip() and not set(line.strip()) <= set("─━═╭╮╰╯│ "):
            log.append(line.rstrip())
            box.code("\n".join(log[-25:]), language=None)
    proc.wait()
    return proc.returncode


def ai_env() -> dict:
    key = st.session_state.get("api_key") or ""
    return {"GEMINI_API_KEY": key} if key else {}


def build_scope() -> dict:
    s = st.session_state
    scope = {
        "url": s.url.strip(),
        "objetivo": s.objetivo.strip(),
        "fluxos": lines(s.fluxos),
        "fora_do_escopo": lines(s.fora),
        "paginas_extras": lines(s.extras),
        "max_cenarios": int(s.max_cenarios),
    }
    if s.login_user.strip():
        scope["login"] = {"usuario": s.login_user.strip(), "senha": s.login_pass}
    return scope


def results_from_xml(xml: Path) -> list:
    from robot.api import ExecutionResult
    res = ExecutionResult(str(xml))
    return [{"Cenário": t.name, "Status": "✅ Passou" if t.passed else "❌ Falhou",
             "Tempo (s)": round(t.elapsed_time.total_seconds(), 1), "Mensagem": t.message[:200]}
            for t in res.suite.all_tests]


# ── Estado inicial ────────────────────────────────────────────────────────────

DEFAULTS = {"url": "", "objetivo": "", "fluxos": "", "fora": "", "extras": "",
            "login_user": "", "login_pass": "", "max_cenarios": 8,
            "run_dir": None, "plan": None, "ran": False}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


# ── Barra lateral: configuração ───────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Configuração")

    if ENV.get("GEMINI_API_KEY") and "sua_chave" not in ENV.get("GEMINI_API_KEY", ""):
        st.success("Chave do Gemini carregada do .env")
    else:
        st.text_input("Chave do Gemini", type="password", key="api_key",
                      help="Crie grátis em aistudio.google.com/app/apikey. Sem chave, roda só um smoke test.")

    usar_ia = st.toggle("Usar IA para planejar", value=True)
    browser = st.selectbox("Navegador", ["chromium", "firefox", "webkit"])
    headed = st.toggle("Mostrar navegador ao rodar", value=False)
    st.number_input("Máximo de cenários", 1, 30, key="max_cenarios")

    st.divider()
    up = st.file_uploader("Carregar escopo salvo (.yaml)", type=["yaml", "yml"])
    if up and st.session_state.get("_loaded") != up.name:
        data = yaml.safe_load(up.read()) or {}
        st.session_state.update({
            "url": data.get("url", ""), "objetivo": data.get("objetivo", "") or "",
            "fluxos": "\n".join(data.get("fluxos") or []),
            "fora": "\n".join(data.get("fora_do_escopo") or []),
            "extras": "\n".join(data.get("paginas_extras") or []),
            "login_user": (data.get("login") or {}).get("usuario", ""),
            "login_pass": str((data.get("login") or {}).get("senha", "")),
            "max_cenarios": int(data.get("max_cenarios") or 8), "_loaded": up.name,
        })
        st.rerun()

    st.caption("No plano gratuito do Gemini, o Google pode usar os dados enviados. "
               "Para sistemas internos, use o plano pago ou desligue a IA.")


# ── Cabeçalho ─────────────────────────────────────────────────────────────────

st.title("🧪 Web Testaí")
st.caption("Descreva o que testar. A IA monta o plano, você revisa e a ferramenta roda os testes no Robot Framework.")

# ── Passo 1: o que testar ─────────────────────────────────────────────────────

st.subheader("1. O que você quer testar?")
with st.form("escopo"):
    st.text_input("URL do sistema *", key="url", placeholder="https://www.saucedemo.com")
    st.text_area("Objetivo", key="objetivo", height=70,
                 placeholder="Loja virtual. Validar login e adição de produto ao carrinho.")
    st.text_area("Fluxos a testar (um por linha)", key="fluxos", height=120,
                 placeholder="Login com usuário e senha válidos deve abrir a lista de produtos\n"
                             "Login com senha errada deve mostrar mensagem de erro\n"
                             "Adicionar um produto ao carrinho deve mostrar 1 no contador")
    c1, c2 = st.columns(2)
    c1.text_input("Usuário de login (opcional)", key="login_user")
    c2.text_input("Senha de login (opcional)", key="login_pass", type="password")
    with st.expander("Mais opções"):
        st.text_area("Outras páginas para mapear (uma URL por linha, acessadas após o login)", key="extras", height=70)
        st.text_area("Fora do escopo (o que NÃO testar, um por linha)", key="fora", height=70)
    gerar = st.form_submit_button("🔍 Gerar plano de testes", type="primary", use_container_width=True)

if gerar:
    if not st.session_state.url.strip().startswith(("http://", "https://")):
        st.error("Informe a URL completa, começando com http:// ou https://")
        st.stop()
    tem_chave = bool(st.session_state.get("api_key")) or (
        ENV.get("GEMINI_API_KEY") and "sua_chave" not in ENV.get("GEMINI_API_KEY", ""))
    if usar_ia and not tem_chave:
        st.info("Sem chave do Gemini: será gerado só um smoke test (carregamento + menu). "
                "Coloque a chave na barra lateral para a IA seguir os seus fluxos.")
    if usar_ia and not st.session_state.fluxos.strip():
        st.warning("Sem fluxos, a IA faz só um smoke test. Para testes melhores, descreva os fluxos.")

    scope = build_scope()
    run_dir = new_run_dir(scope["url"])
    (run_dir / "escopo.yaml").write_text(yaml.safe_dump(scope, allow_unicode=True, sort_keys=False), encoding="utf-8")

    cmd = [sys.executable, str(PKG / "main.py"), "--escopo", str(run_dir / "escopo.yaml"),
           "--saida", str(run_dir), "--so-plano", "--no-report", "--browser", browser]
    if not usar_ia:
        cmd.append("--no-ai")

    with st.status("Mapeando o site e planejando os cenários...", expanded=True) as status:
        code = run_streaming(cmd, st.empty(), ai_env())
        plan_file = run_dir / "plano.json"
        if code == 0 and plan_file.exists() and (run_dir / "scenarios.robot").exists():
            status.update(label="Plano pronto", state="complete", expanded=False)
            st.session_state.update(run_dir=str(run_dir), ran=False,
                                    plan=json.loads(plan_file.read_text(encoding="utf-8")))
        else:
            status.update(label="Não foi possível gerar o plano (veja o log acima)", state="error")
            st.session_state.update(plan=None, run_dir=None)

# ── Passo 2: revisar plano ────────────────────────────────────────────────────

plan = st.session_state.plan
if plan:
    run_dir = Path(st.session_state.run_dir)
    st.subheader("2. Revise o plano")

    if not plan["cenarios"]:
        st.error("Nenhum cenário válido. Ajuste os fluxos ou adicione as páginas que faltam em 'Mais opções'.")
    else:
        rows = [{"Rodar": True, "Cenário": c["nome"], "Fluxo do escopo": c.get("fluxo", ""),
                 "Tipo": ", ".join(c.get("tags", [])), "Passos": len(c["passos"])} for c in plan["cenarios"]]
        edited = st.data_editor(rows, hide_index=True, use_container_width=True,
                                disabled=["Cenário", "Fluxo do escopo", "Tipo", "Passos"], key="sel")

        with st.expander("Ver passos de cada cenário"):
            for c in plan["cenarios"]:
                st.markdown(f"**{c['nome']}**")
                st.markdown("\n".join(
                    f"{i}. `{p['acao']}` {p.get('elemento', '')} {('→ ' + p['valor']) if p.get('valor') else ''}"
                    for i, p in enumerate(c["passos"], 1)))
        with st.expander("Ver arquivo .robot gerado"):
            st.code((run_dir / "scenarios.robot").read_text(encoding="utf-8"), language="robotframework")

    for nc in plan.get("nao_cobertos", []):
        st.warning(f"**Não coberto:** {nc['fluxo']} — {nc['motivo']}")

    # ── Passo 3: rodar ────────────────────────────────────────────────────────
    if plan["cenarios"]:
        escolhidos = [r["Cenário"] for r in edited if r["Rodar"]]
        st.subheader("3. Rodar os testes")
        if st.button(f"▶️ Rodar {len(escolhidos)} cenário(s)", type="primary",
                     disabled=not escolhidos, use_container_width=True):
            from modules.executor import build_command
            cmd = build_command(run_dir / "scenarios.robot", run_dir, browser, headed)
            # roda só os cenários marcados ([ ] escapado porque o Robot usa padrão glob)
            for name in escolhidos:
                cmd[-1:-1] = ["--test", name.replace("[", "[[]")]
            with st.status("Executando no navegador...", expanded=True) as status:
                code = run_streaming(cmd, st.empty())
                status.update(label="Execução finalizada", state="complete" if code == 0 else "error",
                              expanded=False)
            st.session_state.ran = True

    # ── Passo 4: resultado ────────────────────────────────────────────────────
    xml = run_dir / "output.xml"
    if st.session_state.ran and xml.exists():
        st.subheader("4. Resultado")
        res = results_from_xml(xml)
        ok = sum(r["Status"].startswith("✅") for r in res)
        m1, m2, m3 = st.columns(3)
        m1.metric("Cenários", len(res))
        m2.metric("Passaram", ok)
        m3.metric("Falharam", len(res) - ok)
        st.dataframe(res, hide_index=True, use_container_width=True)

        shots = sorted((run_dir / "browser" / "screenshot").glob("*.png")) if (run_dir / "browser").exists() else []
        if shots:
            with st.expander(f"📸 Prints das falhas ({len(shots)})"):
                for img in shots:
                    st.image(str(img), caption=img.name)

        d1, d2, d3 = st.columns(3)
        for col, fname, label in [(d1, "report.html", "📄 Relatório"), (d2, "log.html", "🧾 Log detalhado")]:
            f = run_dir / fname
            if f.exists():
                col.download_button(label, f.read_bytes(), file_name=fname, use_container_width=True)
        # escopo para reutilizar depois — SEM a senha
        saved = yaml.safe_load((run_dir / "escopo.yaml").read_text(encoding="utf-8"))
        if saved.get("login"):
            saved["login"]["senha"] = ""
        d3.download_button("💾 Salvar escopo (sem senha)",
                           yaml.safe_dump(saved, allow_unicode=True, sort_keys=False).encode("utf-8"),
                           file_name="escopo.yaml", use_container_width=True)
        st.caption(f"Arquivos salvos em: {run_dir}")
