"""
Catálogo da modalidade Mobile: ações que o plano pode usar, instruções da IA,
schema do plano (JSON Schema padrão) e o conteúdo enviado à IA.

Mesma ideia da Web: a IA só PLANEJA, citando elementos pelo uid (M12) e telas pelo id (T3).
O código decide como cada ação vira Robot (AppiumLibrary) ou pytest (Appium-Python-Client)
e põe sozinho os toques que levam de uma tela a outra.
"""
import json

from ia.planejador import massa_para_ia

ACOES = {
    "login":                "faz o login configurado no escopo (sem elemento/valor)",
    "tocar":                "elemento",
    "preencher":            "elemento (campo) + valor",
    "marcar":               "elemento (caixa ou chave) que deve ficar marcado",
    "desmarcar":            "elemento (caixa ou chave) que deve ficar desmarcado",
    "voltar":               "botão voltar do Android (sem elemento/valor)",
    "rolar_ate":            "valor = texto que aparece mais abaixo na tela (rola até ele)",
    "verificar_visivel":    "elemento que deve estar na tela",
    "verificar_texto":      "valor = texto que deve aparecer na tela",
    "verificar_sem_texto":  "valor = texto que NÃO deve aparecer na tela",
    "verificar_tela":       "valor = id da tela que deve estar aberta (ex: T3)",
    "verificar_valor":      "elemento + valor = texto que o elemento deve ter",
    "verificar_marcado":    "elemento (caixa ou chave) que deve estar marcado",
    "verificar_desmarcado": "elemento (caixa ou chave) que deve estar desmarcado",
}
ACOES_COM_ELEMENTO = {"tocar", "preencher", "marcar", "desmarcar", "verificar_visivel", "verificar_valor",
                      "verificar_marcado", "verificar_desmarcado"}
ACOES_COM_VALOR = {"preencher", "rolar_ate", "verificar_texto", "verificar_sem_texto", "verificar_tela",
                   "verificar_valor"}

SYSTEM_PROMPT = """\
Você é um Engenheiro de QA Sênior especialista em apps Android. Sua tarefa é PLANEJAR cenários de teste.
Você NÃO escreve código. Você devolve um plano em JSON que outro programa converte em Robot Framework e pytest.

REGRAS:
1. Siga o ESCOPO. Crie cenários APENAS para o objetivo e os fluxos pedidos. Respeite "fora_do_escopo".
2. Cada fluxo do escopo vira pelo menos 1 cenário.
3. Use SOMENTE elementos da lista, citando pelo "uid" (ex: "M12"). Nunca invente uid. Telas pelo "id" (ex: "T3").
4. Use SOMENTE as ações permitidas.
5. Se um fluxo não puder ser coberto com as telas mapeadas, NÃO invente: coloque em "nao_cobertos"
   com o motivo (ex: "a tela de pagamento não foi mapeada").
6. Todo cenário começa com o app RECÉM-ABERTO e limpo, na tela T1 (sem login, carrinho vazio).
   "como_chegar" de cada tela mostra os toques a partir da T1. Para usar um elemento de outra tela,
   toque nos elementos do caminho antes (o programa completa o caminho se você esquecer).
   "leva_a" diz para qual tela o toque no elemento leva.
7. Todo cenário termina com pelo menos 1 verificação (verificar_*) que prove o resultado esperado.
8. Para provar que uma tela ABRIU (ex: "deve abrir o carrinho"), use verificar_tela com o id da tela.
   Para conteúdo, use verificar_texto com textos que aparecem nos elementos mapeados ou no escopo.
   NÚMEROS E CONTADORES (ex: "1 no ícone do carrinho", quantidade, total): use verificar_valor no
   elemento que mostra o número (o mapeado com "aparece_depois_de" ou o do ícone), nunca verificar_texto
   com só o número: "1" aparece em muitos lugares da tela.
9. Campos: use "preencher". Para valores, use as variáveis da massa de dados (ex: "${EMAIL}") quando o
   campo combinar. A massa mostra só o FORMATO de cada dado (9 = dígito, x = letra), não o valor: use
   sempre a variável, nunca invente um valor parecido.
   VALOR ESCRITO NO FLUXO VEM PRIMEIRO: se o fluxo der um valor literal (usuário, senha, quantidade),
   use exatamente esse valor.
   LOGIN: com "tem_login", use a ação "login" para entrar com as credenciais do escopo (${LOGIN} e
   ${SENHA}). Para outro usuário ou senha errada, vá até a tela de login e use "preencher" nos campos
   e "tocar" no botão, com os valores literais do fluxo.
10. Elementos com "item" pertencem a um item de lista (ex: a imagem do produto "Sauce Labs Backpack").
   Escolha o item que o fluxo pede. "rolar_ate" serve para alcançar um texto que fica mais abaixo.
11. Não use elementos com "desabilitado". Elementos sem nome (rótulo igual ao id, ex: "start1IV") só se
   o fluxo pedir exatamente aquilo.
12. Escreva o valor SEM aspas em volta (certo: Senha inválida).
13. Nomes de cenários em português, curtos e únicos. Tags: smoke, navegacao, funcional, formulario, negativo.
"""

PLANO_SCHEMA = {
    "type": "object",
    "properties": {
        "cenarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nome":   {"type": "string"},
                    "fluxo":  {"type": "string", "description": "qual fluxo do escopo este cenário cobre"},
                    "tags":   {"type": "array", "items": {"type": "string"}},
                    "passos": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "acao":     {"type": "string", "enum": list(ACOES.keys())},
                                "elemento": {"type": "string"},
                                "valor":    {"type": "string"},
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


def descrever_caminho(app: dict, caminho: list) -> str:
    """['M1', 'M45'] -> 'tocar M1 (View menu) → tocar M45 (Log In)'."""
    if not caminho:
        return "tela inicial"
    els = {e["uid"]: e for e in app["elementos"]}
    partes = []
    for p in caminho:
        if p == "login":
            partes.append("login")
        else:
            e = els.get(p, {})
            nome = e.get("rotulo", p) + (f" de {e['item']}" if e.get("item") else "")
            partes.append(f"tocar {p} ({nome})")
    return " → ".join(partes)


def elemento_para_ia(e: dict) -> dict:
    out = {"uid": e["uid"], "tipo": e["tipo"], "rotulo": e["rotulo"]}
    for k in ("item", "leva_a", "aparece_depois_de", "senha", "marcado", "desabilitado"):
        if e.get(k) not in (None, "", False):
            out[k] = e[k]
    if e.get("desc") and e["desc"] != e["rotulo"]:
        out["descricao"] = e["desc"][:60]
    if e["tipo"] == "texto" and e.get("id"):
        out["id"] = e["id"].split("/")[-1]           # ajuda a achar o contador (cartTV, itemsTV)
    return out


def conteudo_ia(app: dict, escopo: dict) -> str:
    els = {e["uid"]: e for e in app["elementos"]}
    telas = []
    for t in app["telas"]:
        telas.append({"tela": t["id"], "titulo": t["titulo"], "como_chegar": descrever_caminho(app, t["caminho"]),
                      "elementos": [elemento_para_ia(els[u]) for u in t["elementos"]]})
    contexto = {
        "escopo": {
            "objetivo":       escopo["objetivo"],
            "fluxos":         escopo["fluxos"],
            "fora_do_escopo": escopo["fora_do_escopo"],
            "max_cenarios":   escopo["max_cenarios"],
            "tem_login":      bool(app.get("login")),
        },
        "massa_de_dados": massa_para_ia(escopo["massa_de_dados"]),
        "acoes_permitidas": ACOES,
        "telas_mapeadas": telas,
    }
    if app.get("login"):
        contexto["escopo"]["observacao_login"] = (
            f"A tela de login é a {app['login']['tela']}; depois do login o app vai para a "
            f"{app['login'].get('depois') or '?'}. A ação 'login' faz tudo isso sozinha.")
    return "Planeje os cenários de teste para o escopo abaixo.\n\n" + json.dumps(contexto, ensure_ascii=False, indent=1)
