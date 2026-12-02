"""
Partes comuns dos geradores Playwright e Cypress: frameworks disponíveis, nomes de teste
e leitura de variáveis da massa. Movido de modules/exporters.py sem mudar o comportamento.
"""
import re
import unicodedata

from core.models import PageScrapeResult
from modalidades.web.validador import final_steps

FRAMEWORKS = {
    "robot":      {"nome": "Robot Framework", "arquivo": "scenarios.robot"},
    "playwright": {"nome": "Playwright",      "arquivo": "test_cenarios.py"},
    "cypress":    {"nome": "Cypress",         "arquivo": "cenarios.cy.js"},
}

VAR_RE = re.compile(r"^\$\{([A-Za-z0-9_]+)\}$")


def slug(nome: str) -> str:
    """'Login Válido' -> 'login_valido' (nome de função de teste)."""
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s or "cenario"


def _massa_key(value: str):
    """'${EMAIL}' -> 'email' (ou None se for valor literal)."""
    m = VAR_RE.match(str(value or ""))
    return m.group(1).lower() if m else None


def _plan_steps(plan: dict, result: PageScrapeResult) -> dict:
    return {**plan, "cenarios": [{**c, "passos": final_steps(c["passos"], result)} for c in plan["cenarios"]]}


def _unique_names(plan: dict) -> list:
    seen, out = set(), []
    for c in plan["cenarios"]:
        n = slug(c["nome"])
        base, i = n, 2
        while n in seen:
            n, i = f"{base}_{i}", i + 1
        seen.add(n)
        out.append(n)
    return out


EMBED_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")
