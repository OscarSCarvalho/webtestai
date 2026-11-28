"""Carrega o escopo do teste (escopo.yaml) — a diretriz que a IA segue."""

from pathlib import Path
from typing import Optional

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
        "massa_de_dados": {**DEFAULT_MASSA, **{str(k).lower(): str(v) for k, v in (data.get("massa_de_dados") or {}).items()}},
    }
    # Com login no escopo, ${LOGIN} e ${SENHA} da massa passam a ser as credenciais
    # do escopo (antes a IA usava oscar.carvalho/Teste@1234 no login e nunca entrava).
    massa_user = {str(k).lower() for k in (data.get("massa_de_dados") or {})}
    if scope["login"]:
        if "login" not in massa_user and scope["login"].get("usuario"):
            scope["massa_de_dados"]["login"] = str(scope["login"]["usuario"])
        if "senha" not in massa_user and scope["login"].get("senha"):
            scope["massa_de_dados"]["senha"] = str(scope["login"]["senha"])

    if not scope["url"]:
        raise ValueError("Informe a URL (na linha de comando ou no campo 'url' do escopo.yaml)")
    return scope
