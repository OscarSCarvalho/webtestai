"""
Catálogo da modalidade Web: ações que o plano pode usar, instruções da IA,
schema do plano (JSON Schema padrão) e o conteúdo enviado à IA.
Movido de modules/ai_generator.py sem mudar o comportamento.
"""
import json

from core.models import PageScrapeResult
from ia.planejador import massa_para_ia

# Ações que o plano pode usar. Cada uma vira um trecho fixo de Robot (ver _step_to_robot).
ACOES = {
    "abrir":             "valor = URL ou caminho (ex: /cart.html)",
    "login":             "faz o login configurado no escopo (sem elemento/valor)",
    "clicar":            "elemento",
    "preencher":         "elemento + valor",
    "selecionar":        "elemento + valor (texto da opção)",
    "marcar":            "elemento (checkbox)",
    "desmarcar":         "elemento (checkbox)",
    "pressionar":        "valor = tecla (Enter, Tab, Escape)",
    "passar_mouse":      "elemento",
    "abrir_nova_aba":    "elemento (link que abre nova aba) — valida e volta",
    "aceitar_alerta":    "valor opcional = texto a digitar no prompt. Use ANTES do clique que abre o alerta",
    "cancelar_alerta":   "sem valor. Use ANTES do clique que abre o alerta/confirm",
    "verificar_visivel": "elemento",
    "verificar_texto":   "valor = texto que deve aparecer na página",
    "verificar_valor":   "elemento + valor = conteúdo que o campo deve ter (valor vazio = campo limpo)",
    "verificar_marcado": "elemento (checkbox/radio) que deve estar marcado",
    "verificar_desmarcado": "elemento (checkbox/radio) que deve estar desmarcado",
    "verificar_url":     "valor = trecho que a URL deve conter",
    "verificar_titulo":  "valor = trecho que o título deve conter",
}
ACOES_COM_ELEMENTO = {"clicar", "preencher", "selecionar", "marcar", "desmarcar",
                      "passar_mouse", "abrir_nova_aba", "verificar_visivel",
                      "verificar_valor", "verificar_marcado", "verificar_desmarcado"}
ACOES_COM_VALOR = {"abrir", "preencher", "selecionar", "pressionar",
                   "verificar_texto", "verificar_url", "verificar_titulo"}

SYSTEM_PROMPT = """\
Você é um Engenheiro de QA Sênior. Sua tarefa é PLANEJAR cenários de teste E2E.
Você NÃO escreve código. Você devolve um plano em JSON que outro programa converte em Robot Framework.

REGRAS:
1. Siga o ESCOPO. Crie cenários APENAS para o objetivo e os fluxos pedidos. Nada além disso.
2. Cada fluxo do escopo vira pelo menos 1 cenário. Respeite "fora_do_escopo".
3. Use SOMENTE elementos da lista, citando pelo "uid" (ex: "E12"). Nunca invente uid.
4. Use SOMENTE as ações permitidas.
5. Se um fluxo não puder ser coberto com os elementos disponíveis, NÃO invente:
   coloque em "nao_cobertos" com o motivo (ex: "tela de pagamento não foi mapeada").
6. Todo cenário começa na página 1 com o navegador aberto. Se o elemento estiver em outra
   página, chegue lá antes: use "login" (se a página só existe logado), clique no link/botão,
   ou use "abrir" com a URL da página.
7. Todo cenário termina com pelo menos 1 verificação (verificar_*) que prove o resultado esperado.
8. Formulários: use os campos do mesmo "form" e o botão com "submit": true desse form.
   Para valores, use as variáveis da massa de dados (ex: "${EMAIL}") quando o campo combinar.
   A massa mostra só o FORMATO de cada dado (9 = dígito, x = letra), não o valor: use sempre a
   variável, nunca invente um valor parecido. Pode usar a variável dentro de um texto
   (ex: verificar_texto "Hello ${NOME}").
   TELA DE LOGIN: credenciais válidas são ${LOGIN} e ${SENHA}. Se o fluxo citar outro usuário
   (ex: "usuário locked_out_user"), use esse usuário literal com a senha ${SENHA}.
   Para cenário negativo, use valores inválidos literais (ex: "email-invalido") ou deixe vazio.
9. Em verificar_texto use só textos que com certeza aparecem (de preferência os do escopo
   ou textos de elementos mapeados). Se não souber a mensagem exata, use verificar_url ou
   verificar_visivel.
   CENÁRIO NEGATIVO (campo inválido ou vazio): o balão de validação do PRÓPRIO NAVEGADOR
   ("Preencha este campo", "Inclua um @") NÃO é texto da página. A não ser que o escopo dê a
   mensagem exata, verifique que a página NÃO avançou: verificar_url com o caminho da página
   atual (ex: "Register") e/ou verificar_visivel do botão de envio.
12. Elementos com "abre_com" ficam ESCONDIDOS no início (submenu, aba, lista de opções de
   um combo). Basta usar "clicar" neles: o programa abre o menu/aba/lista (uid indicado)
   automaticamente. "selecionar" é SÓ para tipo "select". Para combo customizado, "clicar" na opção e
   depois verificar_texto com o texto escolhido.
15. Para provar que uma página ABRIU (ex: "deve abrir a página de resumo"), use verificar_url
   com o caminho esperado (ex: "checkout-step-two"). A página de destino NÃO precisa estar
   mapeada para isso: não coloque esse fluxo em "nao_cobertos" por esse motivo.
13. ALERTAS do navegador (alert, confirm, prompt) não são elementos da página. Coloque
   "aceitar_alerta" (com valor = texto, se for um prompt) ou "cancelar_alerta" ANTES do
   clique que abre o alerta, e depois verifique o resultado na página (verificar_texto).
14. Elementos com area "iframe" estão dentro de um iframe: use normalmente pelo uid.
11. Para conferir o estado de campos use verificar_valor (valor vazio = campo limpo, ex:
   depois de um botão "Limpar/Refresh") e verificar_marcado / verificar_desmarcado para
   checkbox e radio.
   Escreva o valor SEM aspas em volta (certo: Senha inválida).
10. Nomes de cenários em português, curtos e únicos. Tags: smoke, navegacao, funcional, formulario, negativo.
"""

# Schema do plano em JSON Schema padrão. O provedor converte para o formato dele
# (o Gemini usa o dialeto antigo por padrão: ia/provedores/gemini.para_dialeto_gemini).
PLANO_SCHEMA = {
    "type": "object",
    "properties": {
        "cenarios": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nome":       {"type": "string"},
                    "fluxo":      {"type": "string", "description": "qual fluxo do escopo este cenário cobre"},
                    "tags":       {"type": "array", "items": {"type": "string"}},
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


def conteudo_ia(result: PageScrapeResult, scope: dict) -> str:
    paginas = []
    for n, pg in enumerate(result.pages, start=1):
        els = [e.for_ai() for e in result.elements if e.page == pg["url"]]
        paginas.append({"pagina": n, "url": pg["url"], "titulo": pg["title"], "elementos": els})

    contexto = {
        "escopo": {
            "objetivo":       scope["objetivo"],
            "fluxos":         scope["fluxos"],
            "fora_do_escopo": scope["fora_do_escopo"],
            "max_cenarios":   scope["max_cenarios"],
            "tem_login":      bool(result.login),
        },
        # Só o NOME e o FORMATO de cada dado (ex: ${CPF}: "999.999.999-99"), nunca o valor:
        # a massa pode ter dados reais e, no plano gratuito, o Google pode usar o que recebe.
        "massa_de_dados": massa_para_ia(scope["massa_de_dados"]),
        "acoes_permitidas": ACOES,
        "paginas_mapeadas": paginas,
    }
    if result.login:
        contexto["escopo"]["observacao_login"] = (
            "A página 1 é a tela de login. Da página 2 em diante tudo foi capturado DEPOIS do login. "
            "Para usar elementos dessas páginas, comece o cenário com a ação 'login'."
        )
    return (
        "Planeje os cenários de teste para o escopo abaixo.\n\n"
        + json.dumps(contexto, ensure_ascii=False, indent=1)
    )
