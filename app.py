"""
Web Testaí — Interface web
Rode na raiz do repositório:   streamlit run app.py

Fluxo (inspirado em ferramentas como TestSprite):
  1. Escopo (o que testar)  →  2. Plano da IA  →  3. Execução  →  4. Resultado
Web: Robot Framework, Playwright (pytest) e Cypress — o mesmo plano gera os três.
API REST (a partir do OpenAPI): Robot Framework (RequestsLibrary) e pytest (httpx).
"""

import io
import os
import sys
import json
import shutil
import zipfile
import subprocess
from pathlib import Path

import yaml
import streamlit as st

ROOT = Path(__file__).resolve().parent
PKG = ROOT / "webtestai"
REPORTS = PKG / "reports"
sys.path.insert(0, str(PKG))

from dotenv import dotenv_values  # noqa: E402
from modalidades.web.geradores import FRAMEWORKS as FW_WEB  # noqa: E402
from modalidades.api.geradores import FRAMEWORKS as FW_API  # noqa: E402
from modalidades.mobile.geradores import FRAMEWORKS as FW_MOBILE  # noqa: E402
from nucleo.orquestrador import MODALIDADES, modalidade_da_pasta  # noqa: E402
from nucleo.relatorio import nome_framework  # noqa: E402
from core.scope import load_default_massa, save_default_massa, reset_default_massa, massa_key  # noqa: E402
from nucleo import armazenamento, fila  # noqa: E402

ENV = dotenv_values(PKG / "config" / ".env")
st.set_page_config(page_title="Web Testaí", page_icon="🤖", layout="wide")


# ══════════════════════════════════════════════════════════════════════════════
# Tema (claro/escuro) e identidade visual
# ══════════════════════════════════════════════════════════════════════════════

THEMES = {
    "light": {"base": "light", "primaryColor": "#0F8B8D", "backgroundColor": "#F3F5F9",
              "secondaryBackgroundColor": "#E6EBF3", "textColor": "#16213A"},
    "dark":  {"base": "dark", "primaryColor": "#2BC4C6", "backgroundColor": "#0E1626",
              "secondaryBackgroundColor": "#1A2742", "textColor": "#E8EDF7"},
}
PALETTE = {
    "light": {"surface": "#FFFFFF", "border": "#DCE2EC", "muted": "#5B6683", "brand": "#0F8B8D",
              "brand_soft": "#E2F3F3", "amber": "#F4A63A", "ink": "#16213A", "pass": "#1F9D55",
              "fail": "#D64545"},
    "dark":  {"surface": "#14203A", "border": "#26344F", "muted": "#93A0BD", "brand": "#2BC4C6",
              "brand_soft": "#123A44", "amber": "#F7B955", "ink": "#E8EDF7", "pass": "#3CCB7F",
              "fail": "#F07171"},
}

st.session_state.setdefault("theme", "light")
MODE = st.session_state.theme
for k, v in THEMES[MODE].items():
    st._config.set_option(f"theme.{k}", v)
if st.session_state.get("_theme_applied") != MODE:     # primeira pintura já com o tema certo
    st.session_state["_theme_applied"] = MODE
    st.rerun()

C = PALETTE[MODE]
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap');
:root {{
  --surface:{C['surface']}; --border:{C['border']}; --muted:{C['muted']}; --brand:{C['brand']};
  --brand-soft:{C['brand_soft']}; --amber:{C['amber']}; --ink:{C['ink']}; --pass:{C['pass']}; --fail:{C['fail']};
}}
html, body, .stMarkdown, input, textarea, button, label, p {{ font-family:'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif; }}
h1, h2, h3, .wt-title, .wt-step-title {{ font-family:'Space Grotesk', 'Segoe UI', system-ui, sans-serif !important; letter-spacing:-0.01em; }}
code, pre, [data-testid="stCode"] * {{ font-family:'IBM Plex Mono', monospace !important; }}
.block-container {{ padding-top:1.4rem; max-width:1180px; }}
[data-testid="stHeader"] {{ background:transparent; }}

/* Cabeçalho */
.wt-header {{ display:flex; align-items:center; gap:14px; }}
.wt-header .wt-title {{ font-size:2.1rem; font-weight:700; color:var(--ink); line-height:1; margin:0; }}
.wt-sub {{ color:var(--muted); font-size:.95rem; margin-top:4px; }}

/* Progresso dos 4 passos */
.wt-steps {{ display:flex; margin:18px 0 6px; }}
.wt-step {{ flex:1; display:flex; align-items:center; gap:10px; color:var(--muted); font-size:.9rem; }}
.wt-step .dot {{ width:28px; height:28px; border-radius:50%; border:2px solid var(--border); display:grid;
  place-items:center; font-weight:600; font-family:'Space Grotesk', 'Segoe UI', system-ui, sans-serif; background:var(--surface); flex:none; }}
.wt-step .bar {{ flex:1; height:2px; background:var(--border); margin-right:10px; }}
.wt-step.done .dot {{ background:var(--brand); border-color:var(--brand); color:#fff; }}
.wt-step.done .bar {{ background:var(--brand); }}
.wt-step.now .dot {{ border-color:var(--brand); color:var(--brand); }}
.wt-step.now, .wt-step.done {{ color:var(--ink); font-weight:500; }}

/* Seções */
.wt-step-title {{ font-size:1.25rem; font-weight:600; color:var(--ink); margin:22px 0 8px;
  display:flex; align-items:center; gap:10px; }}
.wt-step-title .n {{ width:26px; height:26px; border-radius:7px; background:var(--brand-soft); color:var(--brand);
  display:grid; place-items:center; font-size:.9rem; }}
[data-testid="stForm"] {{ background:var(--surface); border:1px solid var(--border) !important; border-radius:12px;
  padding:1.2rem 1.3rem; }}

/* Resultado */
.wt-score {{ display:flex; gap:12px; margin:6px 0 14px; }}
.wt-score div {{ flex:1; border:1px solid var(--border); border-radius:12px; padding:14px 16px; background:var(--surface); }}
.wt-score b {{ display:block; font-family:'Space Grotesk', 'Segoe UI', system-ui, sans-serif; font-size:2rem; line-height:1.1; color:var(--ink); }}
.wt-score span {{ color:var(--muted); font-size:.85rem; }}
.wt-score .ok b {{ color:var(--pass); }}
.wt-score .ko b {{ color:var(--fail); }}
.wt-bar {{ height:8px; border-radius:6px; background:var(--fail); overflow:hidden; margin:-4px 0 14px; }}
.wt-bar i {{ display:block; height:100%; background:var(--pass); }}
[data-testid="stSidebar"] {{ border-right:1px solid var(--border); }}
[data-testid="stSidebar"] [data-testid="stButtonGroup"] > div {{ flex-wrap:nowrap; }}
[data-testid="stSidebar"] [data-testid="stButtonGroup"] button {{ padding-left:.7rem; padding-right:.7rem; }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition:none !important; animation:none !important; }} }}
</style>
""", unsafe_allow_html=True)

ROBOT_SVG = f"""
<svg width="52" height="52" viewBox="0 0 64 64" role="img" aria-label="Robô do Web Testaí">
  <line x1="32" y1="6" x2="32" y2="14" stroke="{C['ink']}" stroke-width="3" stroke-linecap="round"/>
  <circle cx="32" cy="6" r="4" fill="{C['amber']}"/>
  <rect x="6" y="26" width="6" height="14" rx="3" fill="{C['brand']}"/>
  <rect x="52" y="26" width="6" height="14" rx="3" fill="{C['brand']}"/>
  <rect x="11" y="14" width="42" height="38" rx="11" fill="{C['brand']}"/>
  <rect x="17" y="21" width="30" height="17" rx="7" fill="{C['ink'] if MODE == 'light' else '#0B1222'}"/>
  <circle cx="25" cy="29.5" r="4" fill="{C['amber']}"/>
  <circle cx="39" cy="29.5" r="4" fill="{C['amber']}"/>
  <rect x="22" y="43" width="20" height="3.5" rx="1.75" fill="#FFFFFF" opacity=".85"/>
</svg>"""


# ══════════════════════════════════════════════════════════════════════════════
# Estado e utilitários
# ══════════════════════════════════════════════════════════════════════════════

FORM_DEFAULTS = {"url": "", "objetivo": "", "fluxos": "", "fora": "", "extras": "",
                 "login_user": "", "login_pass": "", "max_cenarios": 8,
                 # API
                 "openapi": "", "auth_tipo": "nenhuma", "auth_valor": "", "auth_nome": "X-API-Key",
                 "auth_onde": "header", "auth_usuario": "", "ambiente_teste": False,
                 # Mobile
                 "app_apk": "", "app_pacote": "", "caminhos": "", "avd": "", "appium_url": ""}
MOD_NOMES = {"web": "Site (Web)", "api": "API REST", "mobile": "App Android"}
FW_DE = {"web": FW_WEB, "api": FW_API, "mobile": FW_MOBILE}
TIPO_TXT = {"web": "Web", "api": "API", "mobile": "Mobile"}
AUTH_TIPOS = {"nenhuma": "Nenhuma (ou login pelo próprio fluxo)", "bearer": "Token Bearer",
              "api_key": "Chave de API", "basic": "Usuário e senha (Basic)"}
RUN_DEFAULTS = {"run_dir": None, "plan": None, "ran": False, "plan_fw": None, "ran_fw": None, "exec_id": None}

def massa_rows(massa: dict) -> list:
    return [{"Campo": k, "Valor": v} for k, v in massa.items()]


def rows_to_massa(rows: list) -> dict:
    """Linhas da tabela -> {campo: valor}; ignora linhas sem nome de campo."""
    out = {}
    for r in rows or []:
        k = massa_key(r.get("Campo") or "")
        if k:
            out[k] = "" if r.get("Valor") is None else str(r.get("Valor"))
    return out


def set_massa(massa: dict):
    """Troca o conteúdo da tabela de massa (nova versão da tabela = redesenha)."""
    st.session_state["massa"] = massa_rows(massa)
    st.session_state["massa_ver"] = st.session_state.get("massa_ver", 0) + 1


if st.session_state.pop("_reset", False):                 # botão "Novo teste"
    st.session_state.update({**FORM_DEFAULTS, **RUN_DEFAULTS, "_loaded": None})
    set_massa(load_default_massa())
for k, v in {**FORM_DEFAULTS, **RUN_DEFAULTS}.items():
    st.session_state.setdefault(k, v)
if "massa" not in st.session_state:
    set_massa(load_default_massa())

_up = st.session_state.pop("_upload", None)               # escopo carregado na barra lateral
if _up is not None:
    st.session_state.update({
        "url": _up.get("url", "") or "", "objetivo": _up.get("objetivo", "") or "",
        "fluxos": "\n".join(_up.get("fluxos") or []), "fora": "\n".join(_up.get("fora_do_escopo") or []),
        "extras": "\n".join(_up.get("paginas_extras") or []),
        "login_user": str((_up.get("login") or {}).get("usuario", "") or ""),
        "login_pass": str((_up.get("login") or {}).get("senha", "") or ""),
        "max_cenarios": int(_up.get("max_cenarios") or 8)})
    _auth = _up.get("autenticacao") or {}
    st.session_state.update({
        "modalidade": _up.get("modalidade") if _up.get("modalidade") in MOD_NOMES else "web",
        "app_apk": str(_up.get("app") or ""), "app_pacote": str(_up.get("pacote") or ""),
        "caminhos": "\n".join(_up.get("caminhos_extras") or []),
        "avd": str((_up.get("aparelho") or {}).get("avd") or ""),
        "appium_url": str((_up.get("aparelho") or {}).get("appium") or ""),
        "openapi": str(_up.get("openapi") or ""), "ambiente_teste": bool(_up.get("ambiente_de_teste")),
        "auth_tipo": _auth.get("tipo") if _auth.get("tipo") in AUTH_TIPOS else "nenhuma",
        "auth_valor": str(_auth.get("token") or _auth.get("valor") or _auth.get("senha") or ""),
        "auth_nome": str(_auth.get("nome") or "X-API-Key"), "auth_onde": _auth.get("onde") or "header",
        "auth_usuario": str(_auth.get("usuario") or "")})
    st.session_state.update(RUN_DEFAULTS)
    set_massa({**load_default_massa(),
               **{massa_key(k): "" if v is None else str(v)
                  for k, v in (_up.get("massa_de_dados") or {}).items() if massa_key(k)}})


if not st.session_state.get("_importou"):                 # testes de antes da Fase 2 entram no histórico
    st.session_state["_importou"] = True
    try:
        armazenamento.importar_pastas(REPORTS)
        andamento = armazenamento.listar(limite=1, status=("rodando", "na_fila"))
        if andamento and (Path(andamento[0]["pasta"]) / "plano.json").exists():
            st.session_state["_abrir"] = andamento[0]     # página recarregada: volta para o teste em andamento
    except Exception as exc:                                # histórico nunca impede de testar
        st.toast(f"Histórico não carregado: {exc}", icon=":material/warning:")

STATUS_TXT = {"na_fila": "Na fila", "rodando": "Rodando", "concluida": "Concluída", "falhou": "Falhou",
              "cancelada": "Cancelada"}


def tokens_txt(run_dir: Path) -> str:
    te, ts = armazenamento.tokens_da_pasta(run_dir)
    return f"{te + ts:,} tokens da IA ({te:,} de entrada, {ts:,} de saída)".replace(",", ".") if te or ts else ""


def abrir_execucao(e: dict):
    """Leva um teste do histórico para a tela Testar (plano, código e resultado)."""
    d = Path(e["pasta"])
    plano = d / "plano.json"
    if not plano.exists():
        st.error("A pasta deste teste não existe mais ou não tem plano.json.")
        return
    st.session_state["_abrir"] = e                       # aplicado no início da próxima execução (antes dos campos)
    st.rerun()


_ab = st.session_state.pop("_abrir", None)
if _ab is not None:
    st.session_state.update(
        run_dir=_ab["pasta"], plan=json.loads((Path(_ab["pasta"]) / "plano.json").read_text(encoding="utf-8")),
        plan_fw=_ab["framework"], ran=_ab["status"] in ("concluida", "falhou"), ran_fw=_ab["framework"],
        exec_id=_ab["id"] if _ab["status"] in ("na_fila", "rodando") else None, visao="Testar")
    _m = modalidade_da_pasta(Path(_ab["pasta"]))
    st.session_state.update(modalidade=_m, **{f"fw_{_m}": _ab["framework"]})


def lines(text: str) -> list:
    return [l.strip() for l in (text or "").splitlines() if l.strip()]


def new_run_dir(url: str) -> Path:
    from nucleo.orquestrador import pasta_da_execucao     # mesmo nome de pasta da linha de comando
    return pasta_da_execucao(url)


def run_streaming(cmd: list, box, cwd: Path = ROOT, env: dict | None = None, log_path: Path | None = None) -> int:
    """Roda um comando, mostra o log ao vivo e (opcional) salva o log completo em arquivo."""
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
           "COLUMNS": "160", "TERM": "dumb", **(env or {})}
    proc = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    log, full = [], []
    for line in proc.stdout:
        full.append(line)
        if line.strip() and not set(line.strip()) <= set("─━═╭╮╰╯│ "):
            log.append(line.rstrip())
            box.code("\n".join(log[-22:]), language=None)
    proc.wait()
    if log_path:
        Path(log_path).write_text("".join(full), encoding="utf-8")
    return proc.returncode


@st.cache_data(ttl=60, show_spinner=False)
def lista_avds() -> list:
    from modalidades.mobile.aparelho import avds
    return avds()


def api_key_env() -> dict:
    key = st.session_state.get("api_key") or ""
    return {"GEMINI_API_KEY": key} if key else {}


def has_key() -> bool:
    k = ENV.get("GEMINI_API_KEY") or ""
    return bool(st.session_state.get("api_key")) or (bool(k) and "sua_chave" not in k)


def build_scope() -> dict:
    s = st.session_state
    scope = {"url": s.url.strip(), "objetivo": s.objetivo.strip(), "fluxos": lines(s.fluxos),
             "fora_do_escopo": lines(s.fora), "paginas_extras": lines(s.extras),
             "max_cenarios": int(s.max_cenarios)}
    if s.login_user.strip():
        scope["login"] = {"usuario": s.login_user.strip(), "senha": s.login_pass}
    massa = rows_to_massa(s.get("massa_editado") or s.massa)
    if massa:
        scope["massa_de_dados"] = massa
    if s.modalidade == "mobile":
        scope.pop("paginas_extras", None)
        scope.update({"modalidade": "mobile", "url": s.app_apk.strip() or s.app_pacote.strip()})
        if s.app_apk.strip():
            scope["app"] = s.app_apk.strip()
        if s.app_pacote.strip():
            scope["pacote"] = s.app_pacote.strip()
        if lines(s.caminhos):
            scope["caminhos_extras"] = lines(s.caminhos)
        aparelho = {"plataforma": "android", "avd": s.avd, "appium": s.appium_url.strip()}
        if any(aparelho[k] for k in ("avd", "appium")):
            scope["aparelho"] = {k: v for k, v in aparelho.items() if v}
    if s.modalidade == "api":
        scope.pop("paginas_extras", None)
        scope.pop("login", None)
        scope.update({"modalidade": "api", "openapi": s.openapi.strip(), "ambiente_de_teste": bool(s.ambiente_teste)})
        if s.auth_tipo != "nenhuma":
            auth = {"tipo": s.auth_tipo, ("token" if s.auth_tipo == "bearer" else
                                          "valor" if s.auth_tipo == "api_key" else "senha"): s.auth_valor}
            if s.auth_tipo == "api_key":
                auth.update(nome=s.auth_nome.strip() or "X-API-Key", onde=s.auth_onde)
            if s.auth_tipo == "basic":
                auth["usuario"] = s.auth_usuario.strip()
            scope["autenticacao"] = auth
    return scope


def mod_da_tela():
    return MODALIDADES[st.session_state.get("modalidade") or "web"]


def test_file(run_dir: Path, fw: str) -> Path:
    return run_dir / FRAMEWORKS[fw]["arquivo"]


def ensure_tests(run_dir: Path, fw: str) -> Path:
    """Gera os testes do framework a partir do plano já existente (sem chamar a IA de novo)."""
    return mod_da_tela().regenerar(run_dir, fw)


def zip_run(run_dir: Path) -> bytes:
    """Pasta do teste em .zip (escopo sem a senha)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in run_dir.rglob("*"):
            if not f.is_file() or "__pycache__" in f.parts:
                continue
            if f.name == "escopo.yaml":
                data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
                if data.get("login"):
                    data["login"]["senha"] = ""
                for k in ("token", "valor", "senha"):           # API: segredo da autenticação
                    if (data.get("autenticacao") or {}).get(k):
                        data["autenticacao"][k] = ""
                z.writestr(f.relative_to(run_dir).as_posix(), yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
            else:
                z.write(f, f.relative_to(run_dir).as_posix())
    return buf.getvalue()


def passo_txt(p: dict, nomes: dict | None = None) -> str:
    """Um passo do plano em texto (Web: elemento; API: operação e campos).
    nomes: uid/tela -> nome legível (Mobile: 'M47' -> 'Log In', 'T6' -> 'Login')."""
    nomes = nomes or {}
    partes = [f"`{p['acao']}`"]
    for k in ("operacao", "elemento", "campo"):
        if p.get(k):
            partes.append(f"{p[k]} ({nomes[p[k]]})" if p[k] in nomes else str(p[k]))
    if p.get("parametros"):
        partes.append(", ".join(f"{x['nome']}={x['valor']}" for x in p["parametros"]))
    if p.get("corpo"):
        partes.append(f"corpo `{p['corpo'][:80]}`")
    if p.get("variavel"):
        partes.append(f"→ ${{{p['variavel']}}}")
    if p.get("valor"):
        v = p["valor"]
        partes.append(f"→ {v} ({nomes[v]})" if p["acao"] == "verificar_tela" and v in nomes else f"→ {v}")
    return " ".join(partes)


def nomes_mobile(run_dir: Path) -> dict:
    """Mobile: nome legível de cada elemento e tela do telas.json (vazio nas outras modalidades)."""
    arq = run_dir / "telas.json"
    if not arq.exists():
        return {}
    app = json.loads(arq.read_text(encoding="utf-8"))
    nomes = {t["id"]: t["titulo"] for t in app.get("telas", [])}
    for e in app.get("elementos", []):
        nomes[e["uid"]] = e["rotulo"] + (f" de {e['item']}" if e.get("item") else "")
    return nomes


def section(n: int, title: str):
    st.markdown(f'<div class="wt-step-title"><span class="n">{n}</span>{title}</div>', unsafe_allow_html=True)


@st.fragment(run_every=2)
def acompanhar(eid: int):
    """Mostra o andamento do teste que está na fila (atualiza sozinho a cada 2 s)."""
    e = armazenamento.obter(eid)
    if e is None:
        st.session_state.exec_id = None
        st.rerun(scope="app")
    if e["status"] in ("na_fila", "rodando"):
        fila.garantir_trabalhador(st.session_state.get("api_key") or "")
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        if e["status"] == "na_fila":
            c1.info("Na fila: começa assim que o teste anterior terminar.", icon=":material/schedule:")
        else:
            c1.info(f"Rodando em {nome_framework(e['framework'])}... você pode recarregar a página "
                    "ou ir ao Histórico: o teste continua.", icon=":material/progress_activity:")
        if c2.button("Cancelar", icon=":material/stop:", use_container_width=True, key=f"cancelar_{eid}"):
            fila.cancelar(eid)
            st.rerun(scope="app")
        st.code(fila.ler_log(Path(e["pasta"]), 22) or "Preparando...", language=None)
        return
    st.session_state.update(exec_id=None, ran=e["status"] in ("concluida", "falhou"), ran_fw=e["framework"])
    if e["status"] == "cancelada":
        st.toast("Execução cancelada", icon=":material/stop:")
    st.rerun(scope="app")


# ══════════════════════════════════════════════════════════════════════════════
# Barra lateral
# ══════════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown("### Gerar testes em")
    if st.session_state.get("modalidade") not in MOD_NOMES:      # clicar de novo no botão desmarca
        st.session_state["modalidade"] = "web"
    MODALIDADE = st.session_state.modalidade
    FRAMEWORKS = FW_DE[MODALIDADE]
    SHORT = {"robot": "Robot", "playwright": "Playwright", "cypress": "Cypress", "pytest": "pytest"}
    fw = st.segmented_control("Framework", list(FRAMEWORKS), default="robot", key=f"fw_{MODALIDADE}",
                              format_func=lambda k: SHORT[k], label_visibility="collapsed") or "robot"
    from modalidades.web.motor import cypress_installed
    FW_NOTES = {
        "robot": ("Robot Framework: gera `api.robot` com RequestsLibrary e roda aqui." if MODALIDADE == "api" else
                  "Robot Framework: gera `mobile.robot` com AppiumLibrary e roda no aparelho." if MODALIDADE == "mobile"
                  else "Robot Framework: gera `.robot` com Browser Library e roda aqui."),
        "playwright": "Gera testes Python (pytest) e roda aqui.",
        "pytest": ("Gera `test_mobile.py` (pytest + Appium) e roda no aparelho." if MODALIDADE == "mobile" else
                   "Gera `test_api.py` (pytest + httpx) e roda aqui."),
        "cypress": ("Gera `cenarios.cy.js` e roda aqui." if cypress_installed() else
                    "Gera `cenarios.cy.js`. Para rodar aqui, instale uma vez: "
                    "`cd webtestai/cypress_runner && npm install`"),
    }
    st.caption(FW_NOTES[fw])

    st.markdown("### Configuração")
    if has_key() and not st.session_state.get("api_key"):
        st.success("Chave do Gemini carregada do .env", icon=":material/key:")
    else:
        st.text_input("Chave do Gemini", type="password", key="api_key",
                      help="Crie grátis em aistudio.google.com/app/apikey. Sem chave, a ferramenta faz só um smoke test.")
    usar_ia = st.toggle("Usar IA para planejar", value=True)
    browser, headed, slowmo = "chromium", False, 0
    if MODALIDADE == "web":                      # API não abre navegador
        browser = st.selectbox("Navegador", ["chromium", "firefox", "webkit"])
        headed = st.toggle("Mostrar navegador ao rodar", value=False)
        VELOCIDADES = {"Normal": 0, "Devagar": 500, "Bem devagar": 1000, "Passo a passo": 2000}
        velocidade = st.select_slider("Velocidade", options=list(VELOCIDADES), value="Devagar", disabled=not headed,
                                      help="Pausa entre cada ação para você acompanhar o teste no navegador "
                                           "(Devagar = 0,5s, Bem devagar = 1s, Passo a passo = 2s). "
                                           "Só vale com o navegador visível.")
        slowmo = VELOCIDADES[velocidade] if headed else 0
    elif MODALIDADE == "mobile":                 # o aparelho (emulador) já fica visível
        VELOCIDADES = {"Normal": 0, "Devagar": 500, "Bem devagar": 1000, "Passo a passo": 2000}
        velocidade = st.select_slider("Velocidade no aparelho", options=list(VELOCIDADES), value="Normal",
                                      help="Pausa entre cada ação para acompanhar o teste no emulador ou no celular.")
        slowmo = VELOCIDADES[velocidade]
    st.number_input("Máximo de cenários", 1, 30, key="max_cenarios")

    st.markdown("### Escopo salvo")
    up = st.file_uploader("Carregar escopo (.yaml)", type=["yaml", "yml"], label_visibility="collapsed")
    if up and st.session_state.get("_loaded") != up.name:
        # Guarda o escopo e aplica no início da próxima execução, antes de criar os campos
        # (o Streamlit não deixa mudar um campo que já foi desenhado, ex: Máximo de cenários)
        st.session_state["_upload"] = yaml.safe_load(up.read()) or {}
        st.session_state["_loaded"] = up.name
        st.rerun()

    st.caption("No plano gratuito do Gemini, o Google pode usar os dados enviados. "
               "Para sistemas internos, use o plano pago ou desligue a IA.")


# ══════════════════════════════════════════════════════════════════════════════
# Cabeçalho + progresso
# ══════════════════════════════════════════════════════════════════════════════

h1, h2 = st.columns([5, 3], vertical_alignment="center")
with h1:
    st.markdown(f"""<div class="wt-header">{ROBOT_SVG}<div>
      <div class="wt-title">Web Testaí</div>
      <div class="wt-sub">Descreva o que testar. A IA planeja, você revisa e a ferramenta roda.</div>
    </div></div>""", unsafe_allow_html=True)
with h2:
    st.session_state.setdefault("visao", "Testar")
    st.segmented_control("Tela", ["Testar", "Histórico", "Ambiente"], key="visao", label_visibility="collapsed")
    b1, b2 = st.columns([3, 2])
    if b1.button("Novo teste", icon=":material/add:", use_container_width=True,
                 help="Limpa o formulário e começa do zero (os testes salvos continuam na pasta reports)"):
        st.session_state["_reset"] = True
        st.rerun()
    dark_label = "Claro" if MODE == "dark" else "Escuro"
    if b2.button(dark_label, icon=":material/light_mode:" if MODE == "dark" else ":material/dark_mode:",
                 use_container_width=True, help="Alternar tema claro/escuro"):
        st.session_state.theme = "light" if MODE == "dark" else "dark"
        st.rerun()

has_plan, has_run = bool(st.session_state.plan), bool(st.session_state.ran)
states = ["done" if has_plan else "now",
          "done" if has_run else ("now" if has_plan else ""),
          "done" if has_run else ("now" if has_plan else ""),
          "done" if has_run else ""]
labels = ["Escopo", "Plano", "Execução", "Resultado"]
steps_html = "".join(
    f'<div class="wt-step {s}"><span class="dot">{i + 1}</span>{lbl}'
    f'{"<span class=bar></span>" if i < 3 else ""}</div>'
    for i, (s, lbl) in enumerate(zip(states, labels)))
VISAO = st.session_state.get("visao") or "Testar"
if VISAO == "Testar":
    st.markdown(f'<div class="wt-steps">{steps_html}</div>', unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# Histórico
# ══════════════════════════════════════════════════════════════════════════════

if VISAO == "Histórico":
    st.markdown('<div class="wt-step-title">Histórico de execuções</div>', unsafe_allow_html=True)
    execs = armazenamento.listar()
    if not execs:
        st.info("Nenhuma execução ainda. Gere um plano em Testar e clique em Rodar.", icon=":material/history:")
        st.stop()
    if any(e["status"] in ("na_fila", "rodando") for e in execs):
        fila.garantir_trabalhador(st.session_state.get("api_key") or "")
    total_tokens = sum((e["tokens_entrada"] or 0) + (e["tokens_saida"] or 0) for e in execs)
    st.caption(f"{len(execs)} execução(ões) · {total_tokens:,} tokens da IA no total".replace(",", "."))

    def rotulo(e):
        quando = (e["criado_em"] or "").replace("T", " ")[:16]
        return f"#{e['id']} · {quando} · {e['projeto'] or '-'} · {nome_framework(e['framework'])}"

    st.dataframe([{"#": e["id"], "Data": (e["criado_em"] or "").replace("T", " ")[:16], "Site": e["projeto"] or "-",
                   "Tipo": TIPO_TXT.get(e.get("modalidade"), "Web"),
                   "Framework": nome_framework(e["framework"]), "Status": STATUS_TXT.get(e["status"], e["status"]),
                   "Passou": f"{e['passou']}/{e['total']}" if e["total"] else "-",
                   "Tokens IA": (e["tokens_entrada"] or 0) + (e["tokens_saida"] or 0)} for e in execs],
                 hide_index=True, use_container_width=True)
    por_id = {e["id"]: e for e in execs}
    c1, c2, c3 = st.columns([4, 1, 1], vertical_alignment="bottom")
    esc = c1.selectbox("Execução", list(por_id), format_func=lambda i: rotulo(por_id[i]))
    if c2.button("Abrir", icon=":material/open_in_new:", type="primary", use_container_width=True):
        abrir_execucao(por_id[esc])
    if por_id[esc]["status"] in ("na_fila", "rodando"):
        if c3.button("Cancelar", icon=":material/stop:", use_container_width=True):
            fila.cancelar(esc)
            st.rerun()
    st.stop()


# ══════════════════════════════════════════════════════════════════════════════
# Ambiente
# ══════════════════════════════════════════════════════════════════════════════

def checar_ambiente() -> list:
    """(item, ok, detalhe) para cada coisa que a ferramenta precisa."""
    import shutil as _sh
    out = []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            caminho = Path(p.chromium.executable_path)
        out.append(("Navegadores do Playwright", caminho.exists(),
                    "Chromium instalado" if caminho.exists() else "Rode: python -m playwright install chromium"))
    except Exception as exc:
        out.append(("Navegadores do Playwright", False, f"{exc}"[:200]))
    try:
        import Browser as _b
        wrapper = Path(_b.__file__).parent / "wrapper" / "node_modules"
        out.append(("Robot Framework Browser", wrapper.exists(),
                    "Pronto" if wrapper.exists() else "Rode uma vez: rfbrowser init"))
    except Exception as exc:
        out.append(("Robot Framework Browser", False, f"Não instalado ({exc})"[:200]))
    node = _sh.which("node")
    out.append(("Node.js (para Cypress)", bool(node), node or "Opcional. Instale em nodejs.org para usar Cypress"))
    from modalidades.web.motor import cypress_installed
    out.append(("Cypress", cypress_installed(),
                "Pronto" if cypress_installed() else "Opcional: cd webtestai/cypress_runner && npm install"))
    import importlib.util as _iu
    falta_api = [p for m, p in (("RequestsLibrary", "robotframework-requests"), ("httpx", "httpx"),
                                ("jsonschema", "jsonschema")) if _iu.find_spec(m) is None]
    out.append(("Testes de API", not falta_api,
                "Pronto (RequestsLibrary, httpx, jsonschema)" if not falta_api else f"Rode: pip install {' '.join(falta_api)}"))
    tem_st = _iu.find_spec("schemathesis") is not None
    out.append(("Schemathesis (checagem de contrato da API)", tem_st,
                "Pronto" if tem_st else "Opcional: pip install schemathesis"))
    from modalidades.mobile import aparelho as _ap
    falta_mob = [p for m, p in (("appium", "Appium-Python-Client"), ("AppiumLibrary", "robotframework-appiumlibrary"))
                 if _iu.find_spec(m) is None]
    out.append(("Testes Mobile (bibliotecas)", not falta_mob,
                "Pronto (AppiumLibrary, Appium-Python-Client)" if not falta_mob else f"Rode: pip install {' '.join(falta_mob)}"))
    out.append(("Android SDK (adb)", bool(_ap.adb()), _ap.adb() or
                "Opcional, para Mobile: instale o Android Studio e defina ANDROID_HOME"))
    no_ar = _ap.appium_pronto()
    if no_ar:
        out.append(("Appium", True, "No ar em " + _ap.APPIUM_PADRAO))
    elif _ap.appium_exe():
        tem_drv = _ap.driver_uiautomator2()
        out.append(("Appium", tem_drv, "Instalado; o Web Testaí sobe sozinho ao testar" if tem_drv else
                    "Falta o driver do Android: appium driver install uiautomator2"))
    else:
        out.append(("Appium", False, "Opcional, para Mobile: npm install -g appium && appium driver install uiautomator2"))
    if _ap.adb():
        ligados = _ap.aparelhos()
        out.append(("Aparelho Android", bool(ligados), ", ".join(ligados) + " ligado(s)" if ligados else
                    "Nenhum ligado. " + (f"Emuladores: {', '.join(_ap.avds())} (use Ligar emulador abaixo)"
                                         if _ap.avds() else "Crie um emulador no Android Studio ou conecte o celular")))
    out.append(("Chave do Gemini", has_key(), "Configurada" if has_key() else
                "Sem chave a ferramenta faz só smoke test. Coloque em config/.env ou na barra lateral"))
    try:
        n = len(armazenamento.listar(limite=100000))
        out.append(("Banco de histórico", True, f"{armazenamento.ARQUIVO} ({n} execução(ões))"))
    except Exception as exc:
        out.append(("Banco de histórico", False, f"{exc}"[:200]))
    from nucleo import segredos
    out.append(("Cofre de senhas", True, f"{segredos.ARQUIVO}" + ("" if segredos.ARQUIVO.exists() else " (ainda vazio)")))
    return out


if VISAO == "Ambiente":
    st.markdown('<div class="wt-step-title">Verificar ambiente</div>', unsafe_allow_html=True)
    st.caption("Confere se o que a ferramenta usa está instalado nesta máquina.")
    if st.button("Verificar agora", icon=":material/fact_check:", type="primary"):
        with st.spinner("Verificando..."):
            st.session_state["_ambiente"] = checar_ambiente()
    for item, ok, det in st.session_state.get("_ambiente", []):
        (st.success if ok else st.warning)(f"**{item}**: {det}", icon=":material/check_circle:" if ok else ":material/error:")
    from modalidades.mobile import aparelho as _ap
    if _ap.adb() and not _ap.aparelhos() and lista_avds():
        e1, e2 = st.columns([3, 2], vertical_alignment="bottom")
        qual = e1.selectbox("Emulador Android", lista_avds())
        if e2.button("Ligar emulador", icon=":material/smartphone:", use_container_width=True):
            with st.spinner(f"Ligando {qual} (pode levar alguns minutos)..."):
                ok = _ap.ligar_emulador(qual)
            (st.success if ok else st.error)("Emulador pronto." if ok else "O emulador não terminou de ligar. "
                                             "Veja webtestai/dados/emulador.log.")
    st.stop()


# ══════════════════════════════════════════════════════════════════════════════
# 1. Escopo
# ══════════════════════════════════════════════════════════════════════════════

section(1, "O que você quer testar?")


def _trocou_modalidade():
    st.session_state.update(RUN_DEFAULTS)          # o plano aberto é da outra modalidade


st.segmented_control("Tipo de teste", list(MOD_NOMES), key="modalidade", format_func=MOD_NOMES.get,
                     on_change=_trocou_modalidade, label_visibility="collapsed")
spec_enviada = apk_enviado = None



with st.form("escopo", border=False):
    if MODALIDADE == "api":
        st.text_input("URL base da API *", key="url", placeholder="https://api.minhaempresa.com/v1",
                      help="Endereço onde a API responde. Os caminhos do OpenAPI (ex: /itens) entram depois dele.")
        c1, c2 = st.columns([3, 2])
        c1.text_input("OpenAPI / Swagger (URL)", key="openapi", placeholder="https://api.minhaempresa.com/openapi.json",
                      help="OpenAPI 3.x ou Swagger 2.0, em JSON ou YAML. Ou envie o arquivo ao lado.")
        spec_enviada = c2.file_uploader("ou envie o arquivo", type=["json", "yaml", "yml"])
        st.text_area("Objetivo", key="objetivo", height=70,
                     placeholder="API de pedidos. Validar criação, consulta e cancelamento.")
        st.text_area("Fluxos a testar (um por linha)", key="fluxos", height=130,
                     placeholder="Criar pedido com dados válidos devolve 201 e o id\n"
                                 "Consultar o pedido criado devolve os mesmos dados\n"
                                 "Criar pedido sem o cliente devolve 422")
        st.checkbox("É ambiente de teste: pode criar, alterar e apagar dados (POST, PUT, PATCH, DELETE)",
                    key="ambiente_teste",
                    help="Desmarcado, a ferramenta só faz consultas (GET). Nunca marque para uma API de produção.")
        with st.expander("Autenticação", icon=":material/lock:"):
            st.caption("Enviada sozinha em toda requisição. O valor vai para o cofre local "
                       "(config/segredos.yaml) e nunca aparece nos testes nem nos relatórios. "
                       "Se a API tem uma operação de login, deixe Nenhuma e descreva o login nos fluxos.")
            a1, a2 = st.columns(2)
            a1.selectbox("Tipo", list(AUTH_TIPOS), key="auth_tipo", format_func=AUTH_TIPOS.get)
            a2.text_input("Token, chave ou senha", key="auth_valor", type="password")
            a3, a4, a5 = st.columns(3)
            a3.text_input("Nome da chave (Chave de API)", key="auth_nome")
            a4.selectbox("Vai no (Chave de API)", ["header", "query"], key="auth_onde",
                         format_func={"header": "cabeçalho", "query": "endereço (query)"}.get)
            a5.text_input("Usuário (Basic)", key="auth_usuario")
        with st.expander("Mais opções"):
            st.text_area("Fora do escopo (o que não testar, um por linha)", key="fora", height=70)
    elif MODALIDADE == "mobile":
        c1, c2 = st.columns([3, 2])
        c1.text_input("App Android (.apk) *", key="app_apk", placeholder="dados/apps/meu-app.apk",
                      help="Caminho do .apk nesta máquina (relativo à pasta webtestai/ ou completo). "
                           "Ou envie o arquivo ao lado. Para um app já instalado no aparelho, use o pacote abaixo.")
        apk_enviado = c2.file_uploader("ou envie o .apk", type=["apk"])
        st.text_input("Pacote do app já instalado (opcional)", key="app_pacote",
                      placeholder="com.empresa.app", help="Use no lugar do .apk quando o app já está no aparelho.")
        st.text_area("Objetivo", key="objetivo", height=70,
                     placeholder="App da loja. Validar login, catálogo e carrinho.")
        st.text_area("Fluxos a testar (um por linha)", key="fluxos", height=130,
                     placeholder="Login com usuário e senha válidos deve abrir o catálogo\n"
                                 "Login com usuário bloqueado deve mostrar a mensagem de bloqueio\n"
                                 "Adicionar um produto ao carrinho deve mostrar 1 no ícone do carrinho")
        c1, c2 = st.columns(2)
        c1.text_input("Usuário de login (opcional)", key="login_user")
        c2.text_input("Senha de login (opcional)", key="login_pass", type="password")
        with st.expander("Aparelho", icon=":material/smartphone:"):
            st.caption("Sem escolher, usa o aparelho que estiver ligado (emulador ou celular com depuração USB). "
                       "Escolhendo um emulador, ele é ligado sozinho quando não houver aparelho.")
            nomes_avd = [""] + lista_avds()
            if st.session_state.avd not in nomes_avd:
                nomes_avd.append(st.session_state.avd)
            a1, a2 = st.columns(2)
            a1.selectbox("Emulador", nomes_avd, key="avd", format_func=lambda n: n or "o que estiver ligado")
            a2.text_input("Endereço do Appium", key="appium_url", placeholder="http://127.0.0.1:4723",
                          help="Vazio = Appium local, que o Web Testaí sobe sozinho.")
        with st.expander("Mais opções"):
            st.text_area("Caminhos até telas que dependem de estado (um por linha, toques pelos textos)",
                         key="caminhos", height=70,
                         placeholder="Sauce Labs Backpack > Add to cart > View cart > Proceed To Checkout",
                         help="O mapeamento explora as telas a partir do app recém-aberto. Telas que só existem "
                              "depois de alguma ação (carrinho com produto, checkout) entram por aqui.")
            st.text_area("Fora do escopo (o que não testar, um por linha)", key="fora", height=70)
    else:
        st.text_input("URL do sistema *", key="url", placeholder="https://www.saucedemo.com")
        st.text_area("Objetivo", key="objetivo", height=70,
                     placeholder="Loja virtual. Validar login e adição de produto ao carrinho.")
        st.text_area("Fluxos a testar (um por linha)", key="fluxos", height=130,
                     placeholder="Login com usuário e senha válidos deve abrir a lista de produtos\n"
                                 "Login com senha errada deve mostrar mensagem de erro\n"
                                 "Adicionar um produto ao carrinho deve mostrar 1 no contador")
        c1, c2 = st.columns(2)
        c1.text_input("Usuário de login (opcional)", key="login_user")
        c2.text_input("Senha de login (opcional)", key="login_pass", type="password")
        with st.expander("Mais opções"):
            st.text_area("Outras páginas para mapear (uma URL por linha, acessadas após o login)", key="extras", height=70)
            st.text_area("Fora do escopo (o que não testar, um por linha)", key="fora", height=70)
    with st.expander("Massa de dados", icon=":material/badge:"):
        st.caption("Dados usados nos formulários. No fluxo, use o campo como variável: "
                   "`nome` vira `${NOME}`, `email` vira `${EMAIL}`. Para criar um campo, use o + acima da tabela; "
                   "para apagar, marque a linha e use a lixeira. A IA recebe só o formato (ex: 999.999.999-99), nunca o valor. "
                   "Com usuário de login preenchido, `login` e `senha` vêm sempre do login; "
                   "para outra senha num fluxo, crie um campo como `senha_nova`.")
        st.session_state["massa_editado"] = st.data_editor(
            st.session_state.massa, num_rows="dynamic", hide_index=True, use_container_width=True,
            key=f"massa_editor_{st.session_state.massa_ver}",
            column_config={"Campo": st.column_config.TextColumn("Campo", required=True, width="small"),
                           "Valor": st.column_config.TextColumn("Valor", width="large")})
        m1, m2 = st.columns(2)
        salvar_massa = m1.form_submit_button("Salvar como padrão", icon=":material/save:", use_container_width=True,
                                             help="Grava em config/massa.yaml (fora do Git) e passa a ser a massa de todos os testes")
        restaurar_massa = m2.form_submit_button("Restaurar original", icon=":material/restart_alt:",
                                                use_container_width=True,
                                                help="Volta para a massa que vem com a ferramenta")
    gerar = st.form_submit_button(f"Gerar plano de testes em {FRAMEWORKS[fw]['nome']}", type="primary",
                                  icon=":material/auto_awesome:", use_container_width=True)

if salvar_massa:
    massa = rows_to_massa(st.session_state.get("massa_editado"))
    if massa:
        save_default_massa(massa)
        set_massa(massa)
        st.toast(f"Massa padrão salva ({len(massa)} campos)", icon=":material/save:")
    else:
        st.warning("A tabela está vazia: nada foi salvo.")
    st.rerun()
if restaurar_massa:
    set_massa(reset_default_massa())
    st.toast("Massa original restaurada", icon=":material/restart_alt:")
    st.rerun()

if gerar and MODALIDADE == "mobile":
    if apk_enviado is not None:                      # .apk enviado: fica em dados/apps (fora do Git)
        destino = PKG / "dados" / "apps" / Path(apk_enviado.name).name
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(apk_enviado.getvalue())
        st.session_state.app_apk = str(destino.relative_to(PKG)).replace("\\", "/")
    if not (st.session_state.app_apk.strip() or st.session_state.app_pacote.strip()):
        st.error("Informe o app: o caminho do .apk, envie o arquivo ou o pacote de um app já instalado.")
        st.stop()
    from modalidades.mobile.aparelho import caminho_app
    if st.session_state.app_apk.strip() and not Path(caminho_app({"app": st.session_state.app_apk.strip()})).exists():
        st.error(f"Arquivo não encontrado: {caminho_app({'app': st.session_state.app_apk.strip()})}")
        st.stop()
if gerar:
    if MODALIDADE != "mobile" and not st.session_state.url.strip().startswith(("http://", "https://")):
        st.error("Informe a URL completa, começando com http:// ou https://")
        st.stop()
    if MODALIDADE == "api" and not (st.session_state.openapi.strip() or spec_enviada):
        st.error("Informe o OpenAPI da API: a URL do arquivo ou envie o arquivo.")
        st.stop()
    if usar_ia and not has_key():
        st.info("Sem chave do Gemini: será gerado só um smoke test "
                + ("(consultas GET sem parâmetro). " if MODALIDADE == "api" else
                   "(o app abre e as telas principais). " if MODALIDADE == "mobile" else "(carregamento + menu). ")
                + "Coloque a chave na barra lateral para a IA seguir os seus fluxos.")
    elif usar_ia and not st.session_state.fluxos.strip():
        st.warning("Sem fluxos, a IA faz só um smoke test. Para testes melhores, descreva os fluxos.")

    scope = build_scope()
    run_dir = new_run_dir(scope["url"])
    if spec_enviada is not None:                     # OpenAPI enviado: fica na pasta do teste
        ext = Path(spec_enviada.name).suffix.lower() or ".json"
        (run_dir / f"openapi_enviado{ext}").write_bytes(spec_enviada.getvalue())
        scope["openapi"] = str(run_dir / f"openapi_enviado{ext}")
    from nucleo.segredos import proteger_escopo   # senha vai para o cofre; o arquivo leva só a referência
    (run_dir / "escopo.yaml").write_text(yaml.safe_dump(proteger_escopo(scope), allow_unicode=True, sort_keys=False),
                                         encoding="utf-8")
    cmd = [sys.executable, str(PKG / "main.py"), "--escopo", str(run_dir / "escopo.yaml"), "--saida", str(run_dir),
           "--so-plano", "--no-report", "--browser", browser, "--framework", fw]
    if not usar_ia:
        cmd.append("--no-ai")

    with st.status("Lendo o OpenAPI e planejando os cenários..." if MODALIDADE == "api" else
                   "Abrindo o app no aparelho, explorando as telas e planejando (alguns minutos)..."
                   if MODALIDADE == "mobile" else "Mapeando o site e planejando os cenários...", expanded=True) as status:
        code = run_streaming(cmd, st.empty(), env=api_key_env())
        if code == 0 and (run_dir / "plano.json").exists() and test_file(run_dir, fw).exists():
            status.update(label="Plano pronto", state="complete", expanded=False)
            st.session_state.update(run_dir=str(run_dir), ran=False, plan_fw=fw,
                                    plan=json.loads((run_dir / "plano.json").read_text(encoding="utf-8")))
            st.rerun()
        status.update(label="Não foi possível gerar o plano (veja o log acima)", state="error")
        st.session_state.update(plan=None, run_dir=None)


# ══════════════════════════════════════════════════════════════════════════════
# 2. Plano  ·  3. Execução  ·  4. Resultado
# ══════════════════════════════════════════════════════════════════════════════

plan = st.session_state.plan
if plan:
    run_dir = Path(st.session_state.run_dir)
    if not run_dir.exists():           # pasta apagada por fora
        st.session_state.update(RUN_DEFAULTS)
        st.rerun()

    # trocar de framework depois do plano não chama a IA de novo
    try:
        tf = ensure_tests(run_dir, fw)
    except RuntimeError as exc:
        st.error(str(exc))
        st.stop()

    hdr, act = st.columns([3, 2], vertical_alignment="bottom")
    with hdr:
        section(2, "Revise o plano")
    with act:
        a1, a2 = st.columns(2)
        a1.download_button("Salvar testes", zip_run(run_dir), icon=":material/download:",
                           file_name=f"webtestai_{run_dir.name}.zip", use_container_width=True,
                           help="Baixa o plano, os testes nos frameworks gerados e os relatórios (.zip, sem a senha)")
        with a2.popover("Apagar testes", icon=":material/delete:", use_container_width=True):
            olds = [d for d in REPORTS.iterdir() if d.is_dir()] if REPORTS.exists() else []
            st.caption("Os arquivos são removidos do seu computador.")
            if st.button("Apagar este teste", type="primary", use_container_width=True):
                shutil.rmtree(run_dir, ignore_errors=True)
                armazenamento.apagar_da_pasta(run_dir)
                st.session_state.update(RUN_DEFAULTS)
                st.toast("Teste apagado", icon=":material/delete:")
                st.rerun()
            if st.button(f"Apagar todos os testes gerados ({len(olds)})", use_container_width=True):
                for d in olds:
                    shutil.rmtree(d, ignore_errors=True)
                    armazenamento.apagar_da_pasta(d)
                st.session_state.update(RUN_DEFAULTS)
                st.toast(f"{len(olds)} teste(s) apagado(s)", icon=":material/delete:")
                st.rerun()

    if not plan["cenarios"]:
        st.error("Nenhum cenário válido. Ajuste os fluxos ou adicione as páginas que faltam em Mais opções.")
    else:
        rows = [{"Rodar": True, "Cenário": c["nome"], "Fluxo do escopo": c.get("fluxo", ""),
                 "Tipo": ", ".join(c.get("tags", [])), "Passos": len(c["passos"])} for c in plan["cenarios"]]
        edited = st.data_editor(rows, hide_index=True, use_container_width=True, key="sel",
                                disabled=["Cenário", "Fluxo do escopo", "Tipo", "Passos"])
        with st.expander("Passos de cada cenário"):
            nomes = nomes_mobile(run_dir)
            for c in plan["cenarios"]:
                st.markdown(f"**{c['nome']}**")
                st.markdown("\n".join(f"{i}. {passo_txt(p, nomes)}" for i, p in enumerate(c["passos"], 1)))
        lang = {"robot": "robotframework", "playwright": "python", "pytest": "python", "cypress": "javascript"}[fw]
        with st.expander(f"Código gerado em {FRAMEWORKS[fw]['nome']} ({tf.name})"):
            st.code(tf.read_text(encoding="utf-8"), language=lang)
            st.download_button(f"Baixar {tf.name}", tf.read_bytes(), file_name=tf.name, icon=":material/code:")

    prints = sorted((run_dir / "telas").glob("T*.png"), key=lambda p: int(p.stem[1:]) if p.stem[1:].isdigit() else 0)
    if prints:                                            # Mobile: o que o mapeamento viu no aparelho
        titulos = {}
        if (run_dir / "telas.json").exists():
            titulos = {t["id"]: t["titulo"] for t in
                       json.loads((run_dir / "telas.json").read_text(encoding="utf-8")).get("telas", [])}
        with st.expander(f"Telas mapeadas no aparelho ({len(prints)})", icon=":material/smartphone:"):
            for linha in range(0, len(prints), 4):
                cols = st.columns(4)
                for col, img in zip(cols, prints[linha:linha + 4]):
                    col.image(str(img), caption=f"{img.stem} · {titulos.get(img.stem, '')}", use_container_width=True)
    for nc in plan.get("nao_cobertos", []):
        st.warning(f"**Não coberto:** {nc['fluxo']} — {nc['motivo']}")
    for aviso in plan.get("avisos", []):
        st.info(f"**Aviso:** {aviso}", icon=":material/info:")
    if tokens_txt(run_dir):
        st.caption(f":material/token: Este plano usou {tokens_txt(run_dir)}.")

    # ── 3. Execução ──────────────────────────────────────────────────────────
    if plan["cenarios"]:
        escolhidos = [r["Cenário"] for r in edited if r["Rodar"]]
        section(3, "Rodar os testes")
        from nucleo.contratos import PedidoExecucao
        run = mod_da_tela().motor.comando(PedidoExecucao(framework=fw, arquivo=tf, pasta=run_dir, navegador=browser,
                                                         visivel=headed, pausa_ms=slowmo, cenarios=escolhidos))
        contrato = False
        if MODALIDADE == "api":
            from modalidades.api.motor import faltando, schemathesis_instalado
            if faltando(fw):
                st.warning(f"Para rodar testes de API em {FRAMEWORKS[fw]['nome']}, instale uma vez: "
                           f"`pip install {' '.join(faltando(fw))}` e reinicie a interface.", icon=":material/info:")
                run = None
            elif schemathesis_instalado() and not st.session_state.exec_id:
                contrato = st.checkbox("Também fazer a checagem extra de contrato (Schemathesis, sem IA)",
                                       help="Gera muitas requisições a partir do OpenAPI e confere as respostas. "
                                            "Sem ambiente de teste, só consultas (GET). Leva até 1 minuto a mais.")
        if MODALIDADE == "mobile" and run is None:
            from modalidades.mobile.motor import faltando as falta_mobile
            st.warning(f"Para rodar testes Mobile em {FRAMEWORKS[fw]['nome']}, instale uma vez: "
                       f"`pip install {' '.join(falta_mobile(fw))}` e reinicie a interface.\n\n"
                       f"Python em uso: `{sys.executable}`. Se o projeto tem `.venv`, abra a interface por ele.",
                       icon=":material/info:")
        if run is None and MODALIDADE in ("api", "mobile"):
            pass
        elif run is None:
            st.info("O arquivo Cypress está pronto para baixar. Para rodar aqui, instale o Cypress uma vez "
                    "(precisa do Node.js):\n\n```\ncd webtestai/cypress_runner\nnpm install\n```\n"
                    "Depois reinicie a interface.", icon=":material/info:")
        elif st.session_state.exec_id:
            acompanhar(st.session_state.exec_id)
        elif st.button(f"Rodar {len(escolhidos)} cenário(s) em {FRAMEWORKS[fw]['nome']}", type="primary",
                       icon=":material/play_arrow:", disabled=not escolhidos, use_container_width=True,
                       help="O teste roda em segundo plano: pode recarregar a página ou ir ao Histórico."):
            eid = fila.enfileirar(run_dir, fw, browser, headed, slowmo, escolhidos,
                                  chave_ia=st.session_state.get("api_key") or "", contrato=contrato)
            st.session_state.update(exec_id=eid, ran=False, ran_fw=fw)
            st.rerun()

    # ── 4. Resultado ─────────────────────────────────────────────────────────
    if st.session_state.ran:
        from nucleo.resultados import read_results
        rfw = st.session_state.ran_fw or fw
        res = read_results(run_dir, rfw)
        if res:
            section(4, "Resultado")
            ok = sum(r["passou"] for r in res)
            pct = round(100 * ok / len(res))
            st.markdown(f"""
            <div class="wt-score">
              <div><b>{len(res)}</b><span>cenários em {FRAMEWORKS[rfw]['nome']}</span></div>
              <div class="ok"><b>{ok}</b><span>passaram</span></div>
              <div class="ko"><b>{len(res) - ok}</b><span>falharam</span></div>
              <div><b>{pct}%</b><span>de sucesso</span></div>
            </div><div class="wt-bar"><i style="width:{pct}%"></i></div>""", unsafe_allow_html=True)
            st.dataframe([{"Cenário": r["nome"], "Status": "✅ Passou" if r["passou"] else "❌ Falhou",
                           "Tempo (s)": r["tempo"], "Mensagem": r["mensagem"][:240]} for r in res],
                         hide_index=True, use_container_width=True)

            # telas/ guarda os prints do mapeamento Mobile (aparecem em "Telas mapeadas"), não de falhas
            shots = sorted(p for p in run_dir.rglob("*.png") if "telas" not in p.relative_to(run_dir).parts[:1])
            if shots:
                with st.expander(f"Prints das falhas ({len(shots)})", icon=":material/photo_camera:"):
                    for img in shots:
                        st.image(str(img), caption=img.name)
            reps = [(n, l, i) for n, l, i in (
                        ("relatorio.html", "Relatório", ":material/assessment:"),
                        ("execucao.log", "Log da execução", ":material/terminal:"),
                        ("schemathesis.log", "Checagem de contrato", ":material/rule:"),
                        ("report.html", "Relatório Robot", ":material/description:"),
                        ("log.html", "Log Robot", ":material/description:"))
                    if (run_dir / n).exists() and (rfw == "robot" or n in ("relatorio.html", "execucao.log",
                                                                               "schemathesis.log"))]
            if reps:
                cols = st.columns(len(reps))
                for col, (n, l, i) in zip(cols, reps):
                    col.download_button(l, (run_dir / n).read_bytes(), file_name=n, icon=i,
                                        use_container_width=True,
                                        mime="text/html" if n.endswith(".html") else "text/plain")
            if tokens_txt(run_dir):
                st.caption(f":material/token: O plano deste teste usou {tokens_txt(run_dir)}.")
            st.caption(f"Arquivos em: {run_dir}")
        else:
            st.warning("A execução terminou sem gerar resultado: o framework parou antes de rodar os testes. "
                       "A causa costuma estar no final do log abaixo.", icon=":material/warning:")
            logf = run_dir / "execucao.log"
            if logf.exists():
                txt = logf.read_text(encoding="utf-8", errors="replace")
                st.code("\n".join(txt.splitlines()[-40:]) or "(log vazio)", language=None)
                st.download_button("Log da execução", txt.encode("utf-8"), file_name="execucao.log",
                                   icon=":material/terminal:", mime="text/plain")
