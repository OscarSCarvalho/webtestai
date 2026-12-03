"""
Segredos (senhas, tokens): ficam em config/segredos.yaml, fora do Git, e nunca nos relatórios.

  - O escopo cita o segredo pelo nome:   login: {usuario: Admin, senha: "${SEGREDO:login_meusite}"}
  - load_scope() troca a referência pelo valor só em memória, na hora de usar.
  - Os testes gerados leem a senha do login da variável de ambiente WEBTESTAI_LOGIN_SENHA,
    que o motor preenche ao rodar. Fora da ferramenta: defina essa variável antes de rodar.

Hoje é um arquivo local (a ferramenta roda só na sua máquina). Para vender, este módulo é o
único lugar que muda para um cofre de segredos de verdade.
"""
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import yaml

# WEBTESTAI_COFRE troca o arquivo (usado pelos testes da própria ferramenta)
ARQUIVO = Path(os.environ.get("WEBTESTAI_COFRE") or Path(__file__).resolve().parents[1] / "config" / "segredos.yaml")
ENV_SENHA_LOGIN = "WEBTESTAI_LOGIN_SENHA"        # variável lida pelos testes gerados
MARCA = "__WEBTESTAI_SEGREDO__"                  # valor provisório trocado pela leitura da variável
REF_RE = re.compile(r"^\$\{SEGREDO:([A-Za-z0-9_.-]+)\}$")


def _ler() -> dict:
    if not ARQUIVO.exists():
        return {}
    return yaml.safe_load(ARQUIVO.read_text(encoding="utf-8")) or {}


def guardar(nome: str, valor: str) -> str:
    """Grava o segredo e devolve a referência para usar no escopo."""
    dados = _ler()
    dados[nome] = str(valor)
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO.write_text("# Segredos do Web Testaí (senhas e tokens). Arquivo local, fora do Git.\n"
                       + yaml.safe_dump(dados, allow_unicode=True, sort_keys=True), encoding="utf-8")
    return referencia(nome)


def referencia(nome: str) -> str:
    return "${SEGREDO:" + nome + "}"


def eh_referencia(valor) -> bool:
    return bool(REF_RE.match(str(valor or "")))


def resolver(valor):
    """'${SEGREDO:x}' -> valor guardado (ou '' se não existir); qualquer outro valor volta igual."""
    m = REF_RE.match(str(valor or ""))
    if not m:
        return valor
    return str(_ler().get(m.group(1), ""))


def nome_para_login(url: str, usuario: str = "") -> str:
    """Nome estável do segredo: login_<dominio>_<usuario> (ex.: login_www_saucedemo_com_standard_user)."""
    dominio = urlparse(url or "").netloc or "local"
    base = f"login_{dominio}_{usuario}".lower()
    return re.sub(r"[^a-z0-9_.-]+", "_", base).strip("_")


def proteger_escopo(escopo: dict) -> dict:
    """Cópia do escopo para gravar em disco: senha do login vira referência ao cofre
    (guardando o valor) e a massa deixa de repetir login/senha, que vêm sempre do login."""
    saida = {k: (dict(v) if isinstance(v, dict) else v) for k, v in escopo.items()}
    login = saida.get("login")
    if login and login.get("senha") and not eh_referencia(login["senha"]):
        login["senha"] = guardar(nome_para_login(saida.get("url", ""), login.get("usuario", "")), login["senha"])
    if login and isinstance(saida.get("massa_de_dados"), dict):
        saida["massa_de_dados"] = {k: v for k, v in saida["massa_de_dados"].items() if k not in ("login", "senha")}
    return saida


def tem_senha_login(escopo: dict) -> bool:
    return bool((escopo.get("login") or {}).get("senha"))
