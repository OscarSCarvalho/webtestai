"""
Apoio aos testes de API gerados pelo Web Testaí.
Este arquivo é copiado para a pasta de cada teste; o Robot (como Library) e o pytest (import)
usam as mesmas funções, para os dois frameworks darem as mesmas mensagens de erro.

contratos.json (na mesma pasta) tem o schema de resposta de cada operação, tirado do OpenAPI.
"""
import json
import random
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote

__all__ = ["preencher", "caminho", "json_preenchido", "campo", "verificar_status", "verificar_campo",
           "verificar_header", "verificar_tempo", "verificar_schema"]      # o que o Robot vê como keyword

VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_CONTRATOS = None
def _digito(numeros, pesos):
    r = sum(int(n) * p for n, p in zip(numeros, pesos)) % 11
    return "0" if r < 2 else str(11 - r)


def cpf_valido():
    base = f"{random.randint(100000000, 999999999)}"
    d1 = _digito(base, range(10, 1, -1))
    return base + d1 + _digito(base + d1, range(11, 1, -1))


def cnpj_valido():
    base = f"{random.randint(10000000, 99999999)}0001"
    d1 = _digito(base, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return base + d1 + _digito(base + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])


# Variáveis prontas (para o que a API não deixa repetir). Cada CENÁRIO ganha os seus valores:
# iguais dentro do cenário (cadastrar duas vezes o mesmo ${CPF_UNICO} dá "já cadastrado") e
# diferentes entre cenários (um cenário não esbarra no que o outro cadastrou).
GERADORES = {"UNICO": lambda: f"{random.randint(10000000, 99999999)}", "HOJE": lambda: date.today().isoformat(),
             "CPF_UNICO": cpf_valido, "CNPJ_UNICO": cnpj_valido}
PRONTAS = {k: f() for k, f in GERADORES.items()}      # valores usados fora de um cenário


def _valor(nome, fontes):
    for f in fontes:
        if f is not None and nome in f:
            return f[nome]
    if nome in GERADORES:
        valor = GERADORES[nome]()
        if len(fontes) > 1 and isinstance(fontes[1], dict):   # fontes = DADOS, variáveis do cenário, AUTH
            fontes[1][nome] = valor                            # guarda no cenário: o mesmo valor até o fim dele
        return valor
    raise AssertionError(f"Variável ${{{nome}}} sem valor")


def preencher(texto, *fontes):
    """'Olá ${NOME}' -> 'Olá Oscar'. fontes = DADOS (massa) e as variáveis guardadas no cenário."""
    return VAR.sub(lambda m: str(_valor(m.group(1), fontes)), str(texto))


def caminho(texto, *fontes):
    """Como preencher, mas o valor entra codificado na URL ('/itens/${id}' -> '/itens/12')."""
    return VAR.sub(lambda m: quote(str(_valor(m.group(1), fontes)), safe=""), str(texto))


def _trocar(no, fontes):
    if isinstance(no, dict) and set(no) == {"$numero"}:   # campo numérico no OpenAPI: "${UNICO}" vai como número
        v = _trocar(no["$numero"], fontes)
        try:
            return int(v) if str(v).lstrip("-").isdigit() else float(v)
        except (TypeError, ValueError):
            return v
    if isinstance(no, dict):
        return {k: _trocar(v, fontes) for k, v in no.items()}
    if isinstance(no, list):
        return [_trocar(v, fontes) for v in no]
    if isinstance(no, str):
        m = VAR.fullmatch(no)
        if m:                                   # "${id}" sozinho mantém o tipo (número continua número)
            return _valor(m.group(1), fontes)
        return preencher(no, *fontes)
    return no


def json_preenchido(texto, *fontes):
    """Texto JSON da requisição -> objeto, com as variáveis trocadas."""
    return _trocar(json.loads(texto), fontes)


def _dados(resposta):
    try:
        return resposta.json()
    except Exception:
        raise AssertionError(f"A resposta não é JSON (status {resposta.status_code}): {resposta.text[:300]}")


def campo(resposta, caminho_campo):
    """'dados.itens[0].id' no JSON da resposta."""
    atual = _dados(resposta)
    for parte in re.findall(r"[^.\[\]]+|\[\d+\]", str(caminho_campo)):
        try:
            atual = atual[int(parte[1:-1])] if parte.startswith("[") else (
                atual[int(parte)] if isinstance(atual, list) and parte.isdigit() else atual[parte])
        except (KeyError, IndexError, TypeError, ValueError):
            raise AssertionError(f"Campo '{caminho_campo}' não existe na resposta: {json.dumps(_dados(resposta), ensure_ascii=False)[:300]}")
    return atual


def _txt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def verificar_status(resposta, esperado):
    if resposta.status_code != int(esperado):
        raise AssertionError(f"Status {resposta.status_code}, esperado {esperado}. Resposta: {resposta.text[:300]}")


def verificar_campo(resposta, caminho_campo, esperado=""):
    valor = campo(resposta, caminho_campo)
    if str(esperado) != "" and _txt(valor) != str(esperado):
        raise AssertionError(f"Campo '{caminho_campo}' = {_txt(valor)!r}, esperado {str(esperado)!r}")


def verificar_header(resposta, nome, trecho=""):
    valor = resposta.headers.get(nome)
    if valor is None:
        raise AssertionError(f"Cabeçalho '{nome}' não veio na resposta")
    if str(trecho) and str(trecho).lower() not in valor.lower():
        raise AssertionError(f"Cabeçalho '{nome}' = {valor!r}, deveria conter {trecho!r}")


def verificar_tempo(resposta, maximo_ms):
    ms = resposta.elapsed.total_seconds() * 1000
    if ms > int(maximo_ms):
        raise AssertionError(f"Resposta levou {ms:.0f} ms, máximo {maximo_ms} ms")


def verificar_schema(resposta, operacao):
    """Confere a resposta contra o schema do OpenAPI para o status recebido."""
    global _CONTRATOS
    if _CONTRATOS is None:
        arq = Path(__file__).with_name("contratos.json")
        _CONTRATOS = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    por_status = _CONTRATOS.get(operacao) or {}
    st = str(resposta.status_code)
    if st in por_status:
        schema = por_status[st]
    elif f"{st[0]}XX" in por_status:
        schema = por_status[f"{st[0]}XX"]
    elif "default" in por_status:
        schema = por_status["default"]
    else:
        raise AssertionError(f"Status {st} não está documentado no OpenAPI para {operacao}")
    if not schema:
        return
    import jsonschema
    try:
        jsonschema.validate(_dados(resposta), schema)
    except jsonschema.ValidationError as e:
        local = "/".join(map(str, e.absolute_path)) or "(raiz)"
        raise AssertionError(f"Resposta fora do contrato em '{local}': {e.message}")
