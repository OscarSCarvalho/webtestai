"""Configurações globais carregadas do arquivo .env"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Carrega .env da pasta config/
_env_path = Path(__file__).parent / ".env"
load_dotenv(_env_path)

# Garante UTF-8 no stdout/stderr (necessário no Windows com cp1252)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── API ──────────────────────────────────────────────
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# ── Browser ──────────────────────────────────────────
DEFAULT_BROWSER: str  = os.getenv("DEFAULT_BROWSER", "chromium")
BROWSER_CHANNEL: str  = os.getenv("BROWSER_CHANNEL", "")
HEADLESS: bool        = os.getenv("HEADLESS", "true").lower() == "true"
PAGE_TIMEOUT: int     = int(os.getenv("PAGE_TIMEOUT", "30"))
SCRAPE_IDLE_WAIT: int = int(os.getenv("SCRAPE_IDLE_WAIT", "3"))  # segundos esperando a página "acalmar" no mapeamento

# ── Anúncios ─────────────────────────────────────────
# Bloqueia domínios de anúncio no mapeamento e na execução (anúncio de tela cheia
# do Google, o "#google_vignette", cobria a página e quebrava o clique).
BLOQUEAR_ANUNCIOS: bool = os.getenv("BLOQUEAR_ANUNCIOS", "true").lower() == "true"
AD_HOSTS = [
    "googlesyndication.com", "doubleclick.net", "googleadservices.com", "adservice.google.com",
    "googletagservices.com", "fundingchoicesmessages.google.com", "google-analytics.com",
    "amazon-adsystem.com", "adnxs.com", "taboola.com", "outbrain.com", "criteo.com",
    "criteo.net", "pubmatic.com", "rubiconproject.com", "media.net", "moatads.com",
]

# ── Scraper ──────────────────────────────────────────
MAX_ELEMENTS_PER_TYPE: int = int(os.getenv("MAX_ELEMENTS_PER_TYPE", "40"))

# ── Paths ─────────────────────────────────────────────
ROOT_DIR    = Path(__file__).parent.parent
REPORTS_DIR = ROOT_DIR / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

# ── AI Model ─────────────────────────────────────────
AI_MODEL      = os.getenv("AI_MODEL", "gemini-3.5-flash")  # troque no .env quando sair modelo novo
AI_MAX_TOKENS = 32768
AI_TEMPERATURE: float = float(os.getenv("AI_TEMPERATURE", "0.2"))  # baixa = previsível, alta = criativo/aleatório
AI_PROVIDER   = os.getenv("AI_PROVIDER", "gemini")   # provedor de IA (hoje: gemini)
# Formato do schema enviado ao Gemini: "legado" (dialeto antigo, o validado em produção)
# ou "padrao" (JSON Schema padrão, responseJsonSchema). Troque para "padrao" só depois de testar.
GEMINI_SCHEMA = os.getenv("GEMINI_SCHEMA", "legado").strip().lower()
