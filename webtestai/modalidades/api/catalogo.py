"""
Catálogo da modalidade API: ações que o plano pode usar, instruções da IA,
schema do plano (JSON Schema padrão) e o conteúdo enviado à IA.

Mesma ideia da Web: a IA só PLANEJA, citando operações pelo uid (OP3). O código decide
como cada ação vira Robot (RequestsLibrary) ou pytest (httpx).
"""
import json
import re

from ia.planejador import massa_para_ia
from modalidades.api.mapeador import resumo_schema

ACOES = {
    "requisitar":        "operacao (uid) + parametros = TODOS os dados da requisição em 'nome=valor; nome=valor' (caminho, consulta e campos do corpo)",
    "autenticar":        "variavel = nome da variável que guarda o token; daí em diante as requisições enviam Authorization: Bearer <token>",
    "guardar_como":      "campo (caminho no JSON da última resposta, ex: id, dados.itens[0].id) + variavel = nome para usar depois como ${nome}",
    "verificar_status":  "valor = código HTTP esperado (ex: 201)",
    "verificar_campo":   "campo (caminho no JSON da resposta) + valor esperado (valor vazio = só confere que o campo existe)",
    "verificar_header":  "campo = nome do cabeçalho + valor = trecho que ele deve conter",
    "verificar_schema":  "sem valor: confere a resposta contra o schema do OpenAPI para o status recebido",
    "verificar_tempo":   "valor = tempo máximo em milissegundos (ex: 2000)",
}
VERIFICACOES = {a for a in ACOES if a.startswith("verificar_")}

SYSTEM_PROMPT = """\
Você é um Engenheiro de QA Sênior especialista em testes de API REST. Sua tarefa é PLANEJAR cenários.
Você NÃO escreve código. Você devolve um plano em JSON que outro programa converte em Robot Framework e pytest.

REGRAS:
1. Siga o ESCOPO. Crie cenários APENAS para o objetivo e os fluxos pedidos. Respeite "fora_do_escopo".
2. Cada fluxo do escopo vira pelo menos 1 cenário.
3. Use SOMENTE operações da lista, citando pelo "uid" (ex: "OP3"). Nunca invente uid, caminho ou parâmetro.
4. Use SOMENTE as ações permitidas. Toda verificação vale para a ÚLTIMA requisição feita.
5. Se um fluxo não puder ser coberto pelas operações disponíveis, NÃO invente: coloque em
   "nao_cobertos" com o motivo (ex: "não há operação para cancelar pedido").
6. Operações com "altera_dados": true (POST, PUT, PATCH, DELETE) só podem ser usadas se
   "ambiente_de_teste" for true no escopo. Se for false, coloque o fluxo em "nao_cobertos"
   com o motivo "o projeto não está marcado como ambiente de teste".
7. Todo cenário é independente: não dependa de dados criados por outro cenário. Para consultar,
   alterar ou apagar algo, crie no próprio cenário (requisitar o POST), guarde o id com
   "guardar_como" e use ${nome_da_variavel} nos passos seguintes.
8. "parametros" leva TODOS os dados da requisição, em texto "nome=valor; nome=valor": parâmetros
   de caminho ({id}), de consulta E os campos do corpo, com os nomes EXATOS da operação.
   Ex.: login -> "usuario=oscar; senha=secret"; criar -> "nome=${NOME}; preco=10.5";
   consultar -> "id=${id_item}". O programa separa o que vai no caminho, na consulta e no corpo,
   monta o JSON e converte números e true/false pelo schema. Campo dentro de objeto:
   "endereco.cep=01001-000". Toda operação com corpo PRECISA dos campos do corpo em "parametros".
   Para teste negativo, omita de propósito só o campo pedido (ex: "nome=Caneta" sem o preco).
9. VALOR ESCRITO NO FLUXO VEM PRIMEIRO: se o fluxo do escopo der um valor literal (ex: "usuario oscar
   e senha secret", "preço 10.5", "id 999"), use exatamente esse valor no corpo ou nos parâmetros,
   sem trocar por variável da massa. Isso vale principalmente para credenciais de login.
   Massa de dados: só quando o fluxo NÃO der o valor, use as variáveis (ex: "${EMAIL}") se o campo
   combinar. A massa mostra só o FORMATO de cada dado (9 = dígito, x = letra), nunca o valor: não
   invente valores parecidos.
   Variáveis em MAIÚSCULAS são da massa; em minúsculas são as criadas por "guardar_como".
   Uma variável só pode ser usada DEPOIS do "guardar_como" que a cria, no mesmo cenário.
   Variáveis prontas: ${UNICO} (número de 8 dígitos), ${CPF_UNICO} (CPF válido, 11 dígitos),
   ${CNPJ_UNICO} (CNPJ válido, 14 dígitos) e ${HOJE} (data AAAA-MM-DD). Cada CENÁRIO ganha os seus
   valores: dentro do cenário a mesma variável repete o mesmo valor (bom para testar duplicidade),
   e outro cenário recebe valores novos.
   Campo que a API não deixa repetir: CPF -> ${CPF_UNICO}; CNPJ -> ${CNPJ_UNICO}; e-mail, login ou
   código -> ${UNICO} dentro do valor (ex: "email=teste${UNICO}@exemplo.com"); id numérico -> ${UNICO}.
   Nunca use ${UNICO} sozinho num campo que exige outro tamanho (CPF tem 11 dígitos).
   Lista ou objeto num campo do corpo: escreva o JSON no valor (ex: itens=[{"sku": "A1", "qtd": 2}]).
10. Se a API exigir login por operação (ex: POST /login devolve um token), TODO cenário que precisa
   de autenticação começa com o próprio login, nesta ordem exata (cenários não compartilham token):
     {"acao": "requisitar", "operacao": "<uid do login>", "corpo": "{...credenciais...}"}
     {"acao": "verificar_status", "valor": "200"}
     {"acao": "guardar_como", "campo": "<campo do token na resposta>", "variavel": "token"}
     {"acao": "autenticar", "variavel": "token"}
   Nunca use "autenticar" com uma variável que não foi guardada antes no MESMO cenário.
   Se o escopo já tiver "autenticacao" configurada, NÃO faça login: ela é enviada sozinha em toda requisição.
11. Todo cenário tem pelo menos 1 verificação. Depois de cada requisitar importante use
   verificar_status com o código documentado. Use verificar_schema quando a resposta tiver schema.
   Em verificar_campo use valores que você controla (os que você enviou ou guardou), não invente.
12. Cenários negativos (ex: corpo sem campo obrigatório, id inexistente, sem autenticação) são
   bem-vindos quando o fluxo pedir: verifique o código de erro documentado (400, 401, 404, 422).
   Para "id que não existe", use um valor literal do tipo certo e improvável (ex: 999999999 para
   número, 00000000-0000-0000-0000-000000000000 para UUID), nunca uma variável da massa.
13. Nomes de cenários em português, curtos e únicos. Tags: smoke, funcional, contrato, negativo, seguranca.
14. Campos de cada passo: "parametros" só no requisitar; "variavel" SÓ em guardar_como e
   autenticar (NUNCA no requisitar: o requisitar não guarda nada sozinho); valores são o VALOR real ou uma variável ${NOME}, nunca o formato da
   massa (xxxxx, 999). Toda requisição deve ser seguida de pelo menos verificar_status.

EXEMPLO de cenário bem montado (API com POST /login = OP2, POST /itens = OP4, GET /itens/{id} = OP5):
{"nome": "Criar e consultar item", "fluxo": "...", "tags": ["funcional"], "passos": [
  {"acao": "requisitar", "operacao": "OP2", "parametros": "usuario=oscar; senha=secret"},
  {"acao": "verificar_status", "valor": "200"},
  {"acao": "guardar_como", "campo": "token", "variavel": "token"},
  {"acao": "autenticar", "variavel": "token"},
  {"acao": "requisitar", "operacao": "OP4", "parametros": "nome=${NOME}; preco=10.5"},
  {"acao": "verificar_status", "valor": "201"},
  {"acao": "guardar_como", "campo": "id", "variavel": "id_item"},
  {"acao": "requisitar", "operacao": "OP5", "parametros": "id=${id_item}"},
  {"acao": "verificar_status", "valor": "200"},
  {"acao": "verificar_campo", "campo": "nome", "valor": "${NOME}"}]}
"""

PLANO_SCHEMA = {
    "type": "object",
    "properties": {
        "cenarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nome":  {"type": "string"},
                    "fluxo": {"type": "string", "description": "qual fluxo do escopo este cenário cobre"},
                    "tags":  {"type": "array", "items": {"type": "string"}},
                    "passos": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "acao":     {"type": "string", "enum": list(ACOES.keys())},
                                "operacao": {"type": "string", "description": "uid da operação (OP3). Só no requisitar"},
                                # Texto "nome=valor; nome=valor": o Gemini descarta listas aninhadas
                                # neste nível do schema (visto na prática: nunca vinham preenchidas)
                                "parametros": {"type": "string", "description": "Só no requisitar: TODOS os dados "
                                               "da requisição (caminho, consulta e campos do corpo), ex: "
                                               "usuario=oscar; senha=secret  ou  id=${id_item}"},
                                "campo":    {"type": "string", "description": "caminho no JSON da resposta (ex: id, dados.token)"},
                                "valor":    {"type": "string"},
                                "variavel": {"type": "string", "description": "Só em guardar_como e autenticar: "
                                             "nome da variável, em minúsculas"},
                            },
                            "required": ["acao"],
                        },
                    },
                },
                "required": ["nome", "fluxo", "tags", "passos"],
            },
        },
        "nao_cobertos": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"fluxo": {"type": "string"}, "motivo": {"type": "string"}},
                "required": ["fluxo", "motivo"],
            },
        },
    },
    "required": ["cenarios", "nao_cobertos"],
}

MAX_OPERACOES_IA = 60       # API grande: só as operações ligadas aos fluxos vão para a IA


def _palavras(texto: str) -> set:
    return {w for w in re.findall(r"[a-zà-ú0-9]{3,}", (texto or "").lower())}


def operacoes_para_ia(ops: list, escopo: dict) -> list:
    """Com muitas operações, manda só as que têm palavras em comum com o objetivo e os fluxos."""
    if len(ops) <= MAX_OPERACOES_IA:
        return ops
    alvo = _palavras(escopo.get("objetivo", "") + " " + " ".join(escopo.get("fluxos") or []))
    def pontos(op):
        texto = " ".join([op["caminho"].replace("/", " ").replace("{", " ").replace("}", " "),
                          op["resumo"], op["operation_id"], " ".join(op["tags"])])
        return len(alvo & _palavras(texto))
    escolhidas = sorted(ops, key=lambda o: -pontos(o))[:MAX_OPERACOES_IA]
    return [o for o in ops if o in escolhidas]             # mantém a ordem do arquivo


def op_para_ia(op: dict) -> dict:
    d = {"uid": op["uid"], "operacao": f"{op['metodo']} {op['caminho']}"}
    if op["resumo"]:
        d["resumo"] = op["resumo"]
    if not op["seguro"]:
        d["altera_dados"] = True
    if op["parametros"]:
        d["parametros"] = [f"{p['nome']} ({p['em']}{', obrigatório' if p['obrigatorio'] else ''}): {p['tipo']}"
                           for p in op["parametros"]]
    if op["corpo"]:
        d["corpo"] = ("obrigatório " if op["corpo"]["obrigatorio"] else "") + resumo_schema(op["corpo"]["schema"])
    d["respostas"] = {st: (resumo_schema(r["schema"]) if r["schema"] else r["descricao"] or "-")
                      for st, r in op["respostas"].items()}
    return d


def conteudo_ia(api: dict, escopo: dict) -> str:
    ops = operacoes_para_ia(api["operacoes"], escopo)
    auth = escopo.get("autenticacao") or {}
    contexto = {
        "escopo": {
            "objetivo":          escopo["objetivo"],
            "fluxos":            escopo["fluxos"],
            "fora_do_escopo":    escopo["fora_do_escopo"],
            "max_cenarios":      escopo["max_cenarios"],
            "ambiente_de_teste": bool(escopo.get("ambiente_de_teste")),
            "autenticacao":      auth.get("tipo") or "nenhuma",   # configurada: enviada sozinha em toda requisição
        },
        # Só o NOME e o FORMATO de cada dado, nunca o valor (igual à Web)
        "massa_de_dados": massa_para_ia(escopo["massa_de_dados"]),
        "variaveis_prontas": {"${UNICO}": "número de 8 dígitos, muda a cada execução",
                              "${CPF_UNICO}": "CPF válido de 11 dígitos, muda a cada execução",
                              "${CNPJ_UNICO}": "CNPJ válido de 14 dígitos, muda a cada execução",
                              "${HOJE}": "data de hoje, AAAA-MM-DD"},
        "acoes_permitidas": ACOES,
        "api": {"titulo": api["titulo"], "formato": api["formato"]},
        "operacoes": [op_para_ia(o) for o in ops],
    }
    if len(ops) < len(api["operacoes"]):
        contexto["api"]["observacao"] = (f"A API tem {len(api['operacoes'])} operações; aqui estão as "
                                         f"{len(ops)} mais ligadas aos fluxos do escopo.")
    return "Planeje os cenários de teste de API para o escopo abaixo.\n\n" + json.dumps(contexto, ensure_ascii=False, indent=1)
