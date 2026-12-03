"""
Validador do plano de API: o que a IA devolveu só vira teste se fizer sentido.

Descarta o cenário (e explica em "nao_cobertos") quando:
  - cita operação que não existe no OpenAPI;
  - usa variável antes do guardar_como que a cria (ou variável da massa que não existe);
  - não tem nenhuma verificação, ou verifica antes de qualquer requisição;
  - usa POST/PUT/PATCH/DELETE num projeto que não é ambiente de teste;
  - esquece parâmetro de caminho, corpo obrigatório, ou manda corpo que não é JSON.
"""
import json
import re

from modalidades.api.catalogo import ACOES, VERIFICACOES

PRONTAS = ("UNICO", "HOJE", "CPF_UNICO", "CNPJ_UNICO")    # variáveis prontas (apoio_api.PRONTAS)
COM_CORPO = ("POST", "PUT", "PATCH")
VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
NOME_VAR = re.compile(r"^[a-z_][a-z0-9_]*$")


class Descartar(Exception):
    pass


# Campos que cada ação usa: o resto que a IA mandar no passo é jogado fora (não confunde o gerador)
CAMPOS_DA_ACAO = {
    "requisitar": ("operacao", "parametros", "corpo"), "autenticar": ("variavel",),
    "guardar_como": ("campo", "variavel"), "verificar_status": ("valor",), "verificar_tempo": ("valor",),
    "verificar_campo": ("campo", "valor"), "verificar_header": ("campo", "valor"), "verificar_schema": ("operacao",),
}


def _texto(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _pares(texto: str) -> list:
    """'usuario=oscar; senha=secret' -> [("usuario", "oscar"), ("senha", "secret")]. Aceita ; ou quebra de linha."""
    import re as _re
    out = []
    for parte in _re.split(r";|\n", str(texto or "")):
        if "=" in parte:
            k, v = parte.split("=", 1)
            if k.strip():
                out.append((k.strip(), v.strip()))
    return out


def _norm_passo(p: dict) -> dict:
    """Aceita pequenas variações da IA (dict em vez de lista, número em vez de texto)."""
    out = {"acao": str(p.get("acao", "")).strip()}
    if p.get("operacao"):
        out["operacao"] = str(p["operacao"]).strip().upper()
    params = p.get("parametros") or []
    if isinstance(params, str):
        params = [{"nome": k, "valor": v} for k, v in _pares(params)]
    if isinstance(params, dict):
        params = [{"nome": k, "valor": v} for k, v in params.items()]
    params = [{"nome": str(x.get("nome", "")).strip(), "valor": _texto(x.get("valor"))}
              for x in params if isinstance(x, dict) and str(x.get("nome", "")).strip()]
    if params:
        out["parametros"] = params
    corpo = p.get("corpo")
    if corpo not in (None, "", {}, []):
        out["corpo"] = corpo if isinstance(corpo, str) else json.dumps(corpo, ensure_ascii=False)
    campos = p.get("corpo_campos") or []
    if isinstance(campos, str):
        campos = [{"campo": k, "valor": v} for k, v in _pares(campos)]
    if isinstance(campos, dict):
        campos = [{"campo": k, "valor": v} for k, v in campos.items()]
    campos = [{"campo": str(x.get("campo", "")).strip(), "valor": _texto(x.get("valor"))}
              for x in campos if isinstance(x, dict) and str(x.get("campo", "")).strip()]
    if campos and "corpo" not in out:
        out["corpo_campos"] = campos
    for k in ("campo", "valor", "variavel"):
        if p.get(k) not in (None, ""):
            out[k] = _texto(p[k]).strip()
    return out


def _variaveis(texto: str) -> list:
    return VAR_RE.findall(texto or "")


def _checar_variaveis(texto: str, guardadas: set, massa: dict, onde: str):
    for v in _variaveis(texto):
        if v == v.upper():                                   # MAIÚSCULAS = massa de dados
            if v.lower() not in massa and v not in PRONTAS:
                raise Descartar(f"a variável ${{{v}}} não existe na massa de dados ({onde})")
        elif v not in guardadas:                             # minúsculas = criada por guardar_como
            raise Descartar(f"a variável ${{{v}}} é usada antes de ser guardada com guardar_como ({onde})")


def campo_de_token(op: dict):
    """Campo da resposta de sucesso que parece um token (token, access_token, jwt...), ou None."""
    for st, r in sorted((op or {}).get("respostas", {}).items()):
        props = ((r or {}).get("schema") or {}).get("properties") or {}
        if st.startswith("2"):
            achados = [k for k in props if "token" in k.lower() or k.lower() == "jwt"]
            if achados:
                return sorted(achados, key=lambda k: (k.lower() not in ("token", "access_token"), k))[0]
    return None


def _completar_login(passos: list, ops: dict) -> list:
    """Ajuste automático: 'autenticar' com uma variável que não foi guardada, logo depois de requisitar
    uma operação que devolve token (o login), ganha o 'guardar_como' que faltou."""
    saida, guardadas, ultima = [], set(), None
    for p in passos:
        if p["acao"] == "requisitar":
            ultima = ops.get(p.get("operacao", ""))
        elif p["acao"] == "guardar_como":
            guardadas.add(p.get("variavel", "").lstrip("${").rstrip("}"))
        elif p["acao"] == "autenticar":
            v = p.get("variavel", "").lstrip("${").rstrip("}") or "token"
            campo = campo_de_token(ultima)
            if v not in guardadas and campo:
                saida.append({"acao": "guardar_como", "campo": campo, "variavel": v})
                guardadas.add(v)
                p = {**p, "variavel": v}
        saida.append(p)
    return saida


def _formato_para_variavel(massa: dict):
    """'xxxxx' -> '${NOME}': a IA às vezes copia o FORMATO da massa como se fosse o valor."""
    from ia.planejador import formato_massa
    por_formato = {}
    for k, v in massa.items():
        por_formato.setdefault(formato_massa(v), []).append(k)
    unicos = {f: ks[0] for f, ks in por_formato.items() if len(ks) == 1 and f != "(vazio)" and set(f) & set("x9")}

    def trocar(valor: str) -> str:
        k = unicos.get(valor)
        return "${" + k.upper() + "}" if k else valor
    return trocar


def _tipo_no_schema(schema: dict, caminho: list):
    no = schema or {}
    for parte in caminho:
        no = ((no.get("properties") or {}).get(parte)) or {}
    t = no.get("type")
    return t[0] if isinstance(t, list) else t


def _converter(valor: str, tipo):
    """'10.5' -> 10.5 se o schema diz number; variáveis ${x} ficam texto (o apoio troca mantendo o tipo)."""
    if VAR_RE.fullmatch(valor or ""):
        return {"$numero": valor} if tipo in ("integer", "number") else valor
    try:
        if tipo == "integer":
            return int(valor)
        if tipo == "number":
            return float(valor) if any(c in valor for c in ".eE") else int(valor)
        if tipo == "boolean" and valor.lower() in ("true", "false"):
            return valor.lower() == "true"
        if tipo in ("array", "object") or (tipo is None and valor[:1] in "[{"):
            return json.loads(valor)
        if valor == "null":
            return None
    except (ValueError, TypeError):
        pass
    return valor


def montar_corpo(campos: list, schema: dict) -> str:
    """[{campo: "endereco.cep", valor: "0100"}] -> '{"endereco": {"cep": "0100"}}', tipos pelo schema."""
    corpo = {}
    for x in campos:
        partes = [p for p in x["campo"].split(".") if p]
        if not partes:
            continue
        no = corpo
        for parte in partes[:-1]:
            if not isinstance(no.get(parte), dict):
                no[parte] = {}
            no = no[parte]
        no[partes[-1]] = _converter(x["valor"], _tipo_no_schema(schema, partes))
    return json.dumps(corpo, ensure_ascii=False)


def _corrigir_requisicoes(passos: list, ops: dict, massa: dict) -> list:
    """Ajustes automáticos nos passos 'requisitar':
      - "variavel" no requisitar não existe (é de guardar_como/autenticar): é descartada;
      - parâmetro/corpo com o formato da massa no lugar do valor (xxxxx) vira a variável (${NOME})."""
    trocar = _formato_para_variavel(massa)
    for p in passos:
        if p["acao"] != "requisitar":
            continue
        p.pop("variavel", None)
        campos = p.pop("corpo_campos", None)
        op = ops.get(p.get("operacao", ""))
        if op and not op["corpo"] and op["metodo"] in COM_CORPO and "corpo" not in p and p.get("parametros"):
            # OpenAPI incompleto (não declara o corpo, como o /post do httpbin): o que não é parâmetro vira corpo
            nomes = {x["nome"] for x in op["parametros"]}
            extras = [x for x in p["parametros"] if x["nome"] not in nomes]
            if extras:
                p["parametros"] = [x for x in p["parametros"] if x["nome"] in nomes]
                p["corpo"] = montar_corpo([{"campo": x["nome"], "valor": x["valor"]} for x in extras], {})
                p["_aviso"] = (f"{op['metodo']} {op['caminho']} não declara corpo no OpenAPI; "
                               f"{', '.join(x['nome'] for x in extras)} foi enviado no corpo")
        if op and op["corpo"] and "corpo" not in p:
            # A IA manda tudo em "parametros": o que não é parâmetro da operação vai para o corpo
            nomes = {x["nome"] for x in op["parametros"]}
            extras = [x for x in p.get("parametros", []) if x["nome"] not in nomes]
            if extras:
                p["parametros"] = [x for x in p.get("parametros", []) if x["nome"] in nomes]
                if not p["parametros"]:
                    p.pop("parametros")
                campos = (campos or []) + [{"campo": x["nome"], "valor": x["valor"]} for x in extras]
        if campos and "corpo" not in p:                      # formato novo: campo + valor
            p["corpo"] = montar_corpo(campos, ((op or {}).get("corpo") or {}).get("schema") or {})
        for x in p.get("parametros", []):
            x["valor"] = trocar(x["valor"])
        if p.get("corpo"):
            try:
                dados = json.loads(p["corpo"])
            except ValueError:
                continue
            def andar(no):
                if isinstance(no, dict):
                    return {k: andar(v) for k, v in no.items()}
                if isinstance(no, list):
                    return [andar(v) for v in no]
                return trocar(no) if isinstance(no, str) else no
            novo = andar(dados)
            if novo != dados:
                p["corpo"] = json.dumps(novo, ensure_ascii=False)
    return passos


def _validar_cenario(c: dict, ops: dict, escopo: dict, avisos: list | None = None) -> dict:
    avisos = [] if avisos is None else avisos
    massa = escopo.get("massa_de_dados") or {}
    negativo = any("negativ" in str(t).lower() for t in c.get("tags") or [])
    brutos = c.get("passos") if isinstance(c.get("passos"), list) else []
    passos = _corrigir_requisicoes([_norm_passo(p) for p in brutos if isinstance(p, dict)], ops, massa)
    passos = _completar_login(passos, ops)
    guardadas, houve_requisicao, verificacoes, ultima = set(), False, 0, None
    for i, p in enumerate(passos, start=1):
        acao = p["acao"]
        onde = f"passo {i}"
        if acao not in ACOES:
            raise Descartar(f"ação '{acao}' não existe ({onde})")

        if acao == "requisitar":
            uid = p.get("operacao", "")
            op = ops.get(uid)
            if op is None:
                raise Descartar(f"a operação '{uid or '(vazia)'}' não existe no OpenAPI ({onde})")
            if not op["seguro"] and not escopo.get("ambiente_de_teste"):
                raise Descartar(f"{op['metodo']} {op['caminho']} altera dados e o projeto não está "
                                "marcado como ambiente de teste")
            conhecidos = {x["nome"] for x in op["parametros"]}
            enviados = {x["nome"] for x in p.get("parametros", [])}
            for x in p.get("parametros", []):
                if x["nome"] not in conhecidos:      # OpenAPI incompleto é comum: vai na URL, com aviso
                    avisos.append(f"{op['metodo']} {op['caminho']} não declara o parâmetro '{x['nome']}' "
                                  "no OpenAPI; ele foi enviado na URL (?nome=valor)")
                _checar_variaveis(x["valor"], guardadas, massa, onde)
            if p.get("_aviso"):
                avisos.append(p["_aviso"])
            faltando = [x["nome"] for x in op["parametros"] if x["em"] == "path" and x["nome"] not in enviados]
            if faltando:
                raise Descartar(f"falta o parâmetro de caminho {', '.join(faltando)} em {op['caminho']} ({onde})")
            if "corpo" in p:
                if not op["corpo"] and op["metodo"] not in COM_CORPO:
                    p.pop("corpo")                     # GET/DELETE não levam corpo: só ignora
                else:
                    if not op["corpo"] and not p.get("_aviso"):
                        avisos.append(f"{op['metodo']} {op['caminho']} não declara corpo no OpenAPI; o corpo foi enviado mesmo assim")
                    _checar_variaveis(p["corpo"], guardadas, massa, onde)
                    try:
                        json.loads(VAR_RE.sub("0", p["corpo"]))
                    except ValueError:
                        raise Descartar(f"o corpo não é um JSON válido ({onde})")
            elif op["corpo"] and op["corpo"]["obrigatorio"] and not negativo:
                raise Descartar(f"{op['metodo']} {op['caminho']} exige corpo e o plano não mandou nenhum ({onde})")
            houve_requisicao, ultima = True, op
            continue

        if acao == "autenticar":
            v = p.get("variavel", "").lstrip("${").rstrip("}")
            if v not in guardadas:
                raise Descartar(f"autenticar usa '{v or '(vazia)'}', que não foi guardada antes ({onde}). "
                                "Cada cenário precisa fazer o próprio login antes de autenticar")
            p["variavel"] = v
            continue

        if not houve_requisicao:
            raise Descartar(f"'{acao}' antes de qualquer requisição ({onde})")

        if acao == "guardar_como":
            v = p.get("variavel", "").lstrip("${").rstrip("}")
            if not NOME_VAR.match(v):
                raise Descartar(f"nome de variável inválido '{v}': use minúsculas, ex: id_criado ({onde})")
            if not p.get("campo"):
                raise Descartar(f"guardar_como sem o campo da resposta ({onde})")
            p["variavel"] = v
            guardadas.add(v)
            continue

        verificacoes += 1
        if acao == "verificar_status":
            if not re.fullmatch(r"[1-5]\d\d", p.get("valor", "")):
                raise Descartar(f"verificar_status precisa de um código HTTP, ex: 200 ({onde})")
        elif acao == "verificar_tempo":
            if not p.get("valor", "").isdigit():
                raise Descartar(f"verificar_tempo precisa do tempo máximo em ms ({onde})")
        elif acao in ("verificar_campo", "verificar_header"):
            if not p.get("campo"):
                raise Descartar(f"{acao} sem o campo ({onde})")
            _checar_variaveis(p.get("valor", ""), guardadas, massa, onde)
        elif acao == "verificar_schema":
            if not any(r.get("schema") for r in ultima["respostas"].values()):
                raise Descartar(f"{ultima['metodo']} {ultima['caminho']} não tem schema de resposta no OpenAPI ({onde})")
            p["operacao"] = ultima["uid"]
    if not verificacoes or not any(p["acao"] in VERIFICACOES for p in passos):
        raise Descartar("o cenário não tem nenhuma verificação")
    passos = [{"acao": p["acao"], **{k: p[k] for k in CAMPOS_DA_ACAO[p["acao"]] if k in p}} for p in passos]
    tags = c.get("tags") if isinstance(c.get("tags"), list) else []
    return {"nome": _texto(c.get("nome")).strip()[:120] or "Cenário", "fluxo": _texto(c.get("fluxo")),
            "tags": [_texto(t) for t in tags if _texto(t).strip()], "passos": passos}


def validate_plan(plano: dict, api: dict, escopo: dict) -> dict:
    """Nunca levanta exceção: o que a IA mandar de estranho vira cenário descartado, com o motivo."""
    ops = {o["uid"]: o for o in api["operacoes"]}
    plano = plano if isinstance(plano, dict) else {}
    brutos = plano.get("cenarios") if isinstance(plano.get("cenarios"), list) else []
    nao = [{"fluxo": _texto(n.get("fluxo")), "motivo": _texto(n.get("motivo")) or "sem motivo informado pela IA"}
           for n in (plano.get("nao_cobertos") if isinstance(plano.get("nao_cobertos"), list) else [])
           if isinstance(n, dict)]
    cenarios, nomes, todos_avisos = [], set(), []
    for c in brutos:
        if not isinstance(c, dict):
            nao.append({"fluxo": "", "motivo": "A IA mandou um cenário em formato inválido (descartado)"})
            continue
        avisos = []
        try:
            ok = _validar_cenario(c, ops, escopo, avisos)
        except Exception as e:
            if not isinstance(e, Descartar):          # formato que ninguém previu: descarta, não trava
                e = Descartar(f"o plano veio num formato inesperado ({type(e).__name__}: {str(e)[:80]})")
            nao.append({"fluxo": _texto(c.get("fluxo") or c.get("nome") or ""),
                        "motivo": f"Cenário '{_texto(c.get('nome'))}' descartado: {e}"})
            continue
        base, n = ok["nome"], 2
        while ok["nome"].lower() in nomes:                    # nomes repetidos viram "Nome (2)"
            ok["nome"] = f"{base} ({n})"
            n += 1
        nomes.add(ok["nome"].lower())
        cenarios.append(ok)
        todos_avisos += [f"Cenário '{ok['nome']}': {a}" for a in dict.fromkeys(avisos)]
    maximo = int(escopo.get("max_cenarios") or 8)
    for c in cenarios[maximo:]:
        nao.append({"fluxo": c["fluxo"] or c["nome"], "motivo": f"Cenário '{c['nome']}' ficou de fora: limite de {maximo} cenários"})
    saida = {"cenarios": cenarios[:maximo], "nao_cobertos": nao}
    if todos_avisos:
        saida["avisos"] = todos_avisos               # o teste roda, mas vale conferir (ex: OpenAPI incompleto)
    return saida


def default_plan(api: dict) -> dict:
    """Sem IA: smoke das consultas (GET sem parâmetro de caminho), conferindo status e schema."""
    cenarios = []
    for op in api["operacoes"]:
        if op["metodo"] != "GET" or any(p["em"] == "path" or p["obrigatorio"] for p in op["parametros"]):
            continue
        ok = sorted(s for s in op["respostas"] if s.startswith("2")) or ["200"]
        passos = [{"acao": "requisitar", "operacao": op["uid"]}, {"acao": "verificar_status", "valor": ok[0]}]
        if (op["respostas"].get(ok[0]) or {}).get("schema"):
            passos.append({"acao": "verificar_schema"})
        cenarios.append({"nome": f"Consultar {op['caminho']}", "fluxo": "smoke", "tags": ["smoke"], "passos": passos})
    return {"cenarios": cenarios, "nao_cobertos": []}
