"""Carrega o escopo do teste (escopo.yaml) — a diretriz que a IA segue."""

import re
import unicodedata
from pathlib import Path
from typing import Optional

# Massa padrão do usuário (editada pela interface). Fica fora do Git: pode ter dados reais.
MASSA_FILE = Path(__file__).parent.parent / "config" / "massa.yaml"

DEFAULT_MASSA = {
    "login": "oscar.carvalho",
    "senha": "Teste@1234",
    "empresa": "Athos Tecnologia",
    "cnpj": "62.055.397/0001-76",
    "nome": "Oscar",
    "sobrenome": "Carvalho",
    "cpf": "137.208.120-81",
    "endereco": "Rua Amaixeiras, 621",
    "cep": "06700-000",
    "email": "teste@athostecnologia.com.br",
    "email_corporativo": "contato@athostecnologia.com.br",
    "celular": "11941313160",
    "sexo": "Masculino",
    "valor": "100,00",
    "estado": "SP",
    "cidade": "Cotia",
}



def massa_key(nome: str) -> str:
    """'E-mail Corporativo' -> 'email_corporativo' (nome válido de variável)."""
    s = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def load_default_massa() -> dict:
    """Massa padrão: a salva pelo usuário (config/massa.yaml) ou a original de fábrica."""
    if MASSA_FILE.exists():
        import yaml
        data = yaml.safe_load(MASSA_FILE.read_text(encoding="utf-8")) or {}
        massa = {massa_key(k): "" if v is None else str(v) for k, v in data.items() if massa_key(k)}
        if massa:
            return massa
    return dict(DEFAULT_MASSA)


def save_default_massa(massa: dict) -> Path:
    """Grava a massa padrão do usuário em config/massa.yaml."""
    import yaml
    clean = {massa_key(k): "" if v is None else str(v) for k, v in massa.items() if massa_key(k)}
    MASSA_FILE.write_text(
        "# Massa de dados padrão do Web Testaí (editada pela interface). Não vai para o Git.\n"
        + yaml.safe_dump(clean, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return MASSA_FILE


def reset_default_massa() -> dict:
    """Volta para a massa original de fábrica (apaga config/massa.yaml)."""
    MASSA_FILE.unlink(missing_ok=True)
    return dict(DEFAULT_MASSA)


DEFAULT_OBJETIVO = (
    "Sem escopo informado. Faça apenas um smoke test: verificar que a página "
    "carrega, que os elementos principais estão visíveis e que os itens do "
    "menu principal navegam. NÃO invente fluxos de negócio."
)


def load_scope(path: Optional[str], url: Optional[str] = None) -> dict:
    """
    Lê o escopo.yaml. Sem arquivo, devolve um escopo mínimo (smoke)
    para a IA não sair testando coisas aleatórias.
    A URL passada na linha de comando tem prioridade sobre a do arquivo.
    """
    data: dict = {}
    if path:
        import yaml
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Arquivo de escopo não encontrado: {p}")
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}

    scope = {
        "url":            url or data.get("url"),
        "objetivo":       (data.get("objetivo") or DEFAULT_OBJETIVO).strip(),
        "fluxos":         data.get("fluxos") or [],
        "fora_do_escopo": data.get("fora_do_escopo") or [],
        "login":          data.get("login") or None,
        "paginas_extras": data.get("paginas_extras") or [],
        "max_cenarios":   int(data.get("max_cenarios") or 8),
        "massa_de_dados": {**load_default_massa(),
                           **{massa_key(k): "" if v is None else str(v)
                              for k, v in (data.get("massa_de_dados") or {}).items() if massa_key(k)}},
    }
    # Com login no escopo, ${LOGIN} e ${SENHA} são SEMPRE as credenciais do login.
    # A tabela de massa da interface sempre envia login/senha (valores de fábrica), então
    # eles não podem ter prioridade: o teste de "usuário bloqueado" digitava a senha da
    # massa e o site respondia "senha errada". Para outra senha num fluxo, use outro campo
    # da massa (ex.: senha_nova -> ${SENHA_NOVA}).
    if scope["login"]:
        # A senha pode vir como referência ao cofre (${SEGREDO:nome}): o valor só existe em memória.
        from nucleo.segredos import resolver
        scope["login"] = {**scope["login"], "senha": resolver(scope["login"].get("senha"))}
        if scope["login"].get("usuario"):
            scope["massa_de_dados"]["login"] = str(scope["login"]["usuario"])
        if scope["login"].get("senha"):
            scope["massa_de_dados"]["senha"] = str(scope["login"]["senha"])

    # Modalidade API (Fase 3): OpenAPI, autenticação e a trava de ambiente de teste.
    # Só aparecem no escopo de API, para o escopo da Web continuar igual.
    if (data.get("modalidade") or "web") == "api":
        from nucleo.segredos import resolver
        auth = dict(data.get("autenticacao") or {})
        for k in ("token", "senha", "valor"):
            if auth.get(k):
                auth[k] = resolver(auth[k])
        scope.update({
            "modalidade": "api",
            "openapi": data.get("openapi") or "",
            "autenticacao": auth or None,
            # POST, PUT, PATCH e DELETE só rodam se o projeto for declarado ambiente de teste
            "ambiente_de_teste": bool(data.get("ambiente_de_teste")),
        })

    # Modalidade Mobile (Fase 4): o app (apk ou pacote instalado) e o aparelho onde ele roda.
    if (data.get("modalidade") or "web") == "mobile":
        scope.pop("paginas_extras", None)
        scope.update({
            "modalidade": "mobile",
            "app": str(data.get("app") or ""),
            "pacote": str(data.get("pacote") or ""),
            "atividade": str(data.get("atividade") or ""),
            "aparelho": data.get("aparelho") or None,
            # toques pelos textos para chegar a telas que dependem de estado ("Produto > Add to cart > Carrinho")
            "caminhos_extras": [str(c) for c in data.get("caminhos_extras") or []],
        })
        scope["url"] = scope["url"] or scope["app"] or scope["pacote"]
        if not scope["url"]:
            raise ValueError("Informe o app (campo 'app' com o .apk ou 'pacote' de um app já instalado)")

    if not scope["url"]:
        raise ValueError("Informe a URL (na linha de comando ou no campo 'url' do escopo.yaml)")
    return scope
