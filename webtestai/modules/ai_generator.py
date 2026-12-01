"""
Módulo 2 — Gerador de Cenários com IA (Google Gemini) — em 2 ETAPAS

ETAPA 1 (IA)     → a IA lê o ESCOPO + os elementos mapeados e devolve um PLANO em JSON.
                   Ela só pode citar elementos pelo uid (ex: "E12"). Não escreve locator.
ETAPA 2 (código) → o código valida o plano (uid existe? ação existe?) e converte
                   em .robot de forma determinística. Locators vêm do scraper.

Por que assim: antes a IA recebia só a URL e "invente 5 cenários", escrevia o .robot
inteiro sozinha e inventava seletores. Agora ela só decide O QUE testar, dentro do escopo.
"""

import sys
import json
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.models import PageScrapeResult
from core import logger
from config.settings import GEMINI_API_KEY, AI_MODEL, AI_MAX_TOKENS, AI_TEMPERATURE, BLOQUEAR_ANUNCIOS, AD_HOSTS

GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent?key={key}"
)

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


# ══════════════════════════════════════════════════════════════════════════════
# ETAPA 1 — PLANO (IA)
# ══════════════════════════════════════════════════════════════════════════════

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

PLAN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "cenarios": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "nome":       {"type": "STRING"},
                    "fluxo":      {"type": "STRING", "description": "qual fluxo do escopo este cenário cobre"},
                    "tags":       {"type": "ARRAY", "items": {"type": "STRING"}},
                    "passos": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {
                                "acao":     {"type": "STRING", "enum": list(ACOES.keys())},
                                "elemento": {"type": "STRING"},
                                "valor":    {"type": "STRING"},
                            },
                            "required": ["acao"],
                        },
                    },
                },
                "required": ["nome", "fluxo", "tags", "passos"],
            },
        },
        "nao_cobertos": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"fluxo": {"type": "STRING"}, "motivo": {"type": "STRING"}},
                "required": ["fluxo", "motivo"],
            },
        },
    },
    "required": ["cenarios", "nao_cobertos"],
}


def _formato(valor) -> str:
    """'137.208.120-81' -> '999.999.999-99'; 'oscar@x.com' -> 'xxxxx@x.xxx' (formato sem o dado)."""
    out = []
    for ch in str(valor or "")[:40]:
        out.append("9" if ch.isdigit() else ("x" if ch.isalpha() else ch))
    return "".join(out) or "(vazio)"


def _build_prompt(result: PageScrapeResult, scope: dict) -> str:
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
        "massa_de_dados": {f"${{{k.upper()}}}": _formato(v) for k, v in scope["massa_de_dados"].items()},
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


def _call_gemini(result: PageScrapeResult, scope: dict) -> dict:
    url = GEMINI_API_URL.format(model=AI_MODEL, key=GEMINI_API_KEY)
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": _build_prompt(result, scope)}]}],
        "generationConfig": {
            "maxOutputTokens":  AI_MAX_TOKENS,
            "temperature":      AI_TEMPERATURE,   # baixa = mesmo site, mesmo plano (antes: padrão alto = aleatório)
            "responseMimeType": "application/json",
            "responseSchema":   PLAN_SCHEMA,      # força o formato do plano
        },
    }

    max_retries, retry_delay = 5, 2
    for attempt in range(1, max_retries + 1):
        try:
            with logger.console.status("[cyan]IA planejando cenários dentro do escopo...[/cyan]"):
                resp = requests.post(url, json=payload, timeout=180)
                resp.raise_for_status()
                data = resp.json()
            break
        except requests.exceptions.HTTPError as e:
            code = e.response.status_code
            if code in (429, 500, 503) and attempt < max_retries:
                wait = retry_delay * (2 ** (attempt - 1))
                logger.warning(f"Gemini respondeu {code}. Tentativa {attempt}/{max_retries}, aguardando {wait}s...")
                time.sleep(wait)
                continue
            logger.error(f"Erro HTTP {code}: {e.response.text[:300]}")
            if code == 404:
                logger.error(f"Modelo '{AI_MODEL}' não encontrado ou desligado pelo Google. "
                             "Troque AI_MODEL no config/.env (veja ai.google.dev/gemini-api/docs/models).")
            elif code in (400, 403):
                logger.error("Confira a GEMINI_API_KEY no config/.env (aistudio.google.com/app/apikey).")
            raise

    candidate = data["candidates"][0]
    if candidate.get("finishReason") == "MAX_TOKENS":
        logger.warning("Resposta truncada (MAX_TOKENS). Reduza max_cenarios ou aumente AI_MAX_TOKENS.")
    text = candidate["content"]["parts"][0]["text"]
    return json.loads(text)


def generate_plan(result: PageScrapeResult, scope: dict, plan_path: Path) -> dict:
    """ETAPA 1 — pede o plano à IA (ou usa o plano padrão sem IA) e salva plano.json."""
    logger.step(3, "Planejando cenários (etapa 1: IA decide O QUE testar)")
    logger.info(f"Objetivo: {scope['objetivo'][:100]}")
    logger.info(f"Fluxos no escopo: {len(scope['fluxos'])}")

    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY não configurada. Usando plano padrão (smoke).")
        plan = default_plan(result)
    else:
        logger.info(f"Modelo: {AI_MODEL} | temperatura {AI_TEMPERATURE}")
        plan = _call_gemini(result, scope)

    plan = validate_plan(plan, result, scope)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.success(f"Plano salvo: {plan_path.name} ({len(plan['cenarios'])} cenário(s))")

    for c in plan["cenarios"]:
        logger.info(f"✔ {c['nome']}  [dim]({len(c['passos'])} passos)[/dim]")
    for nc in plan.get("nao_cobertos", []):
        logger.warning(f"Não coberto: {nc['fluxo']} → {nc['motivo']}")
    return plan


def validate_plan(plan: dict, result: PageScrapeResult, scope: dict) -> dict:
    """
    Descarta cenários com uid inexistente ou ação inválida.
    É aqui que a "IA perdida" é barrada antes de virar teste quebrado.
    """
    valid, nao_cobertos = [], list(plan.get("nao_cobertos", []))
    quotes = "\"'“”‘’«»"
    for c in plan.get("cenarios", []):
        for p in c.get("passos", []):
            v = p.get("valor")
            if isinstance(v, str) and len(v) >= 2 and v[0] in quotes and v[-1] in quotes:
                p["valor"] = v[1:-1].strip()   # IA copiou as aspas do fluxo
    names = set()
    for c in plan.get("cenarios", [])[: scope["max_cenarios"]]:
        problems = []
        for i, p in enumerate(c.get("passos", []), start=1):
            acao = p.get("acao")
            if acao not in ACOES:
                problems.append(f"passo {i}: ação '{acao}' não existe")
            elif acao in ACOES_COM_ELEMENTO and not result.by_uid(p.get("elemento", "")):
                problems.append(f"passo {i}: elemento '{p.get('elemento')}' não foi mapeado")
            elif acao in ACOES_COM_VALOR and acao != "preencher" and not p.get("valor"):
                problems.append(f"passo {i}: '{acao}' sem valor")
            elif acao == "login" and not result.login:
                problems.append(f"passo {i}: 'login' usado mas o escopo não tem login")
        if not c.get("passos"):
            problems.append("sem passos")
        # abrir_nova_aba já confere que a aba nova abriu com uma página de verdade
        elif not any(p.get("acao", "").startswith("verificar") or p.get("acao") == "abrir_nova_aba"
                     for p in c["passos"]):
            problems.append("sem nenhuma verificação")

        if problems:
            logger.warning(f"Cenário descartado '{c.get('nome')}': {'; '.join(problems)}")
            nao_cobertos.append({"fluxo": c.get("fluxo") or c.get("nome", "?"),
                                 "motivo": "plano inválido: " + "; ".join(problems)})
            continue

        name = c["nome"].strip() or "Cenario"
        while name in names:
            name += " 2"
        names.add(name)
        c["nome"] = name
        valid.append(c)

    return {"cenarios": valid, "nao_cobertos": nao_cobertos}


def default_plan(result: PageScrapeResult) -> dict:
    """Plano sem IA: smoke de carregamento + até 3 itens de navegação."""
    first_page = result.pages[0]["url"] if result.pages else result.url
    home = [e for e in result.elements if e.page == first_page]
    smoke_steps = [{"acao": "verificar_titulo", "valor": result.title[:40]}] if result.title else []
    smoke_steps += [{"acao": "verificar_visivel", "elemento": e.uid}
                    for e in home if e.priority == "high"][:5]
    if not smoke_steps:
        smoke_steps = [{"acao": "verificar_url", "valor": "http"}]
    cenarios = [{"nome": "Verificar Carregamento Da Pagina", "fluxo": "smoke",
                 "tags": ["smoke"], "passos": smoke_steps}]

    for e in [e for e in home if e.in_nav and e.href and not e.href.startswith("#") and e.text][:3]:
        cenarios.append({
            "nome": f"Navegar Para {e.text.strip()[:30]}", "fluxo": "navegação", "tags": ["navegacao"],
            "passos": [{"acao": "clicar", "elemento": e.uid},
                       {"acao": "verificar_url", "valor": e.href.split("?")[0].rstrip("/").split("/")[-1] or "/"}],
        })
    return {"cenarios": cenarios, "nao_cobertos": []}


# ══════════════════════════════════════════════════════════════════════════════
# ETAPA 2 — PLANO → .robot (código, determinístico)
# ══════════════════════════════════════════════════════════════════════════════

SEP = "    "


def _rf(value: str) -> str:
    """Escapa um valor literal para célula do Robot Framework."""
    v = str(value)
    if v.startswith("${") and v.endswith("}"):
        return v                                  # variável da massa de dados
    v = v.replace("\\", "\\\\").replace("  ", " ${SPACE}")
    if v.startswith("#") or v.startswith(" "):
        v = "\\" + v
    return v or "${EMPTY}"


def _step_to_robot(p: dict, result: PageScrapeResult) -> list:
    a = p["acao"]
    loc = f"${{{p['elemento']}}}" if p.get("elemento") else None
    val = _rf(p.get("valor", "")) if p.get("valor") else "${EMPTY}"

    if a == "abrir":
        target = p["valor"]
        if not target.startswith("http"):
            target = urljoin(result.url, target)
        return [f"Go To{SEP}{_rf(target)}", f"Wait For Load State{SEP}load{SEP}timeout=30s"]
    if a == "login":            return ["Fazer Login"]
    if a == "aceitar_alerta":
        extra = f"{SEP}prompt_input={val}" if p.get("valor") else ""
        return [f"Handle Future Dialogs{SEP}action=accept{extra}"]
    if a == "cancelar_alerta":  return [f"Handle Future Dialogs{SEP}action=dismiss"]
    if a == "clicar":           return [f"Aguardar E Clicar{SEP}{loc}"]
    if a == "_abrir_gatilho":   return [f"Aguardar E Clicar{SEP}{loc}"]      # abre aba/lista
    if a == "_hover":           return [f"Hover{SEP}{loc}"]                   # abre submenu
    if a == "_clicar_texto":    # combo customizado sem opção mapeada: abre e clica pelo texto
        return [f"Aguardar E Clicar{SEP}{loc}",
                f'Aguardar E Clicar{SEP}text="{p.get("valor", "")}" >> visible=true >> nth=0']
    if a == "preencher":        return [f"Preencher Campo{SEP}{loc}{SEP}{val}"]
    if a == "selecionar":       return [f"Wait For Elements State{SEP}{loc}{SEP}visible{SEP}timeout=10s",
                                        f"Select Options By{SEP}{loc}{SEP}label{SEP}{val}"]
    if a == "marcar":           return [f"Check Checkbox{SEP}{loc}"]
    if a == "desmarcar":        return [f"Uncheck Checkbox{SEP}{loc}"]
    if a == "pressionar":       return [f"Keyboard Key{SEP}press{SEP}{val}"]
    if a == "passar_mouse":     return [f"Hover{SEP}{loc}"]
    if a == "abrir_nova_aba":   return [f"Abrir E Validar Nova Aba{SEP}{loc}"]
    if a == "verificar_visivel": return [f"Wait For Elements State{SEP}{loc}{SEP}visible{SEP}timeout=10s"]
    if a == "verificar_texto":  return [f"Get Text{SEP}css=body{SEP}*={SEP}{val}"]
    if a == "verificar_valor":
        v = _rf(p["valor"]) if p.get("valor") else "${EMPTY}"
        el = result.by_uid(p["elemento"])
        if el and el.tag == "select":     # <select>: confere a opção escolhida
            return [f"Get Selected Options{SEP}{loc}{SEP}label{SEP}=={SEP}{v}"]
        return [f"Get Text{SEP}{loc}{SEP}=={SEP}{v}"]
    if a == "verificar_marcado":    return [f"Get Checkbox State{SEP}{loc}{SEP}=={SEP}checked"]
    if a == "verificar_desmarcado": return [f"Get Checkbox State{SEP}{loc}{SEP}=={SEP}unchecked"]
    if a == "verificar_url":    return [f"Get Url{SEP}*={SEP}{val}"]
    if a == "verificar_titulo": return [f"Get Title{SEP}*={SEP}{val}"]
    raise ValueError(f"Ação desconhecida: {a}")



def _norm(u: str) -> str:
    return (u or "").split("#")[0].rstrip("/")


def _prepare_steps(passos: list, result: PageScrapeResult) -> list:
    """
    Ajustes determinísticos antes de virar Robot:
    1. Navegação automática: se o passo usa um elemento de OUTRA página e sabemos onde
       estamos, insere "abrir" para a página certa (a IA às vezes esquece).
    2. "selecionar" num combo customizado (não <select>) vira clique na opção.
    """
    out = []
    first = result.pages[0]["url"] if result.pages else result.url
    current = first
    for p in passos:
        p = dict(p)
        a = p["acao"]
        el = result.by_uid(p["elemento"]) if p.get("elemento") else None

        if a == "selecionar" and el and el.tag != "select":
            alvo = str(p.get("valor", "")).strip().lower()
            same = lambda o: (o.text or "").strip().lower() == alvo
            # opção deste campo; se não houver, opção com esse texto em OUTRO combo da mesma página
            # (a IA às vezes escolhe o campo errado, ex: "English" no campo de país)
            opt = next((o for o in result.elements if o.abre_com == el.uid and same(o)), None) or \
                  next((o for o in result.elements if o.abre_com and o.page == el.page and same(o)), None)
            p = {"acao": "clicar", "elemento": opt.uid} if opt else {"acao": "_clicar_texto", "elemento": el.uid, "valor": p.get("valor", "")}
            a = p["acao"]
            el = result.by_uid(p["elemento"])

        if a == "abrir":
            current = p["valor"] if p["valor"].startswith("http") else urljoin(result.url, p["valor"])
        elif a == "login":
            current = result.pages[1]["url"] if len(result.pages) > 1 else None
        elif el and el.page and current is not None and _norm(el.page) != _norm(current):
            out.append({"acao": "abrir", "valor": el.page})
            current = el.page

        out.append(p)

        if a in ("clicar", "_clicar_texto") and el:
            href = (el.href or "").strip()
            if el.tag == "a" and href and not href.startswith(("#", "javascript:")):
                current = urljoin(el.page or result.url, href)      # link: sabemos o destino
            elif el.tag in ("button", "a") or el.is_submit or (el.input_type or "") in ("submit", "button", "image"):
                current = None                                     # pode ter navegado: não sabemos
        elif a == "pressionar":
            current = None
    return out

def final_steps(passos: list, result: PageScrapeResult) -> list:
    """
    Passos prontos para QUALQUER framework (Robot, Playwright, Cypress):
    _prepare_steps + abertura automática de aba/lista/submenu antes de usar o item
    (pseudo-ações "_abrir_gatilho" = clicar no gatilho e "_hover" = passar o mouse).
    """
    out, prev, aberto = [], None, None   # aberto = gatilho que já está aberto
    for p in _prepare_steps(passos, result):
        el = result.by_uid(p["elemento"]) if p.get("elemento") else None
        if p["acao"] in ("abrir", "login"):
            aberto = None
        if el and el.abre_com and p["acao"] != "passar_mouse":
            continua_aberto = aberto == el.abre_com and prev and prev.get("acao") not in ("clicar", "_clicar_texto")
            ja_clicou = prev and prev.get("acao") == "clicar" and prev.get("elemento") == el.abre_com
            if el.abre_modo == "clique" and not (continua_aberto or ja_clicou):
                out.append({"acao": "_abrir_gatilho", "elemento": el.abre_com})
            elif el.abre_modo != "clique":
                out.append({"acao": "_hover", "elemento": el.abre_com})
            aberto = el.abre_com
        elif p["acao"] == "clicar" and el and any(o.abre_com == el.uid for o in result.elements):
            aberto = el.uid
        prev = p
        out.append(p)
    return out


def used_uids(plan: dict) -> list:
    used = []
    for c in plan["cenarios"]:
        for p in c["passos"]:
            if p.get("elemento") and p["elemento"] not in used:
                used.append(p["elemento"])
    return used


def build_robot(plan: dict, result: PageScrapeResult, scope: dict, output_path: Path) -> str:
    """ETAPA 2 — converte o plano validado em .robot."""
    logger.step(4, "Gerando .robot a partir do plano (etapa 2: código, sem IA)")
    plan = {**plan, "cenarios": [{**c, "passos": final_steps(c["passos"], result)} for c in plan["cenarios"]]}
    used = used_uids(plan)

    L = ["*** Settings ***",
         "Documentation    Gerado pelo WebTestAI a partir de plano.json",
         f"...              Objetivo: {_rf(scope['objetivo'][:200].replace(chr(10), ' '))}",
         # assertions (Get Url, Get Text...) insistem por até 10s: o padrão do Browser é 1s,
         # pouco para sistemas lentos (ex: OrangeHRM leva segundos para sair do login)
         "Library          Browser    retry_assertions_for=10s",
         "Test Setup       Abrir Navegador",
         "Test Teardown    Close Browser",     # antes: browser novo a cada teste e nunca fechado
         "",
         "*** Variables ***",
         f"${{URL}}{SEP}{result.url}",
         f"${{BROWSER}}{SEP}chromium",
         f"${{HEADLESS}}{SEP}True",
         f"${{SLOWMO}}{SEP}0ms{SEP}# pausa entre ações (para acompanhar no navegador)",
         f"${{CHANNEL}}{SEP}${{EMPTY}}",
         f"${{BLOQUEAR_ANUNCIOS}}{SEP}{BLOQUEAR_ANUNCIOS}",
         # Chromium: domínios de anúncio "não existem" (evita anúncio de tela cheia no meio do teste)
         f"${{REGRAS_ANUNCIOS}}{SEP}" + ", ".join(f"MAP *.{h} ~NOTFOUND, MAP {h} ~NOTFOUND" for h in AD_HOSTS)]
    for k, v in scope["massa_de_dados"].items():
        L.append(f"${{{k.upper()}}}{SEP}{_rf(v)}")
    if result.login:
        L += [f"${{LOGIN_URL}}{SEP}{result.login['url']}",
              f"${{LOGIN_CAMPO_USUARIO}}{SEP}{result.login['usuario']}",
              f"${{LOGIN_CAMPO_SENHA}}{SEP}{result.login['senha']}",
              f"${{LOGIN_USUARIO}}{SEP}{_rf(scope['login'].get('usuario', ''))}",
              f"${{LOGIN_SENHA}}{SEP}{_rf(scope['login'].get('senha', ''))}"]
    L.append("")
    L.append("# Locators capturados pelo scraper (a IA não escreve locator)")
    for uid in used:
        e = result.by_uid(uid)
        desc = (e.label or e.text or e.placeholder or e.name or e.element_type or "").strip().replace("\n", " ")[:50]
        L.append(f"${{{uid}}}{SEP}{e.best_locator()}{SEP}# {desc}")

    L += ["", "*** Test Cases ***"]
    for c in plan["cenarios"]:
        L.append(c["nome"])
        L.append(f"{SEP}[Documentation]{SEP}{_rf(c.get('fluxo', ''))}")
        if c.get("tags"):
            L.append(f"{SEP}[Tags]{SEP}" + SEP.join(c["tags"]))
        for p in c["passos"]:
            for line in _step_to_robot(p, result):
                L.append(SEP + line)
        L.append("")

    L += ["*** Keywords ***",
          "Abrir Navegador",
          f"{SEP}IF{SEP}'${{BROWSER}}' == 'chromium' and ${{BLOQUEAR_ANUNCIOS}}",
          f"{SEP}{SEP}New Browser{SEP}${{BROWSER}}{SEP}headless=${{HEADLESS}}{SEP}slowMo=${{SLOWMO}}{SEP}args=[\"--host-resolver-rules=${{REGRAS_ANUNCIOS}}\"]",
          f"{SEP}ELSE",
          f"{SEP}{SEP}New Browser{SEP}${{BROWSER}}{SEP}headless=${{HEADLESS}}{SEP}slowMo=${{SLOWMO}}",
          f"{SEP}END",
          f"{SEP}New Context{SEP}viewport={{'width': 1366, 'height': 768}}",
          f"{SEP}New Page{SEP}${{URL}}",
          f"{SEP}Wait For Load State{SEP}load{SEP}timeout=30s",
          "",
          "Aguardar E Clicar",
          f"{SEP}[Arguments]{SEP}${{locator}}",
          f"{SEP}Wait For Elements State{SEP}${{locator}}{SEP}visible{SEP}timeout=10s",
          f"{SEP}Click{SEP}${{locator}}",
          "",
          "Preencher Campo",
          f"{SEP}[Arguments]{SEP}${{locator}}{SEP}${{valor}}",
          f"{SEP}Wait For Elements State{SEP}${{locator}}{SEP}visible{SEP}timeout=10s",
          f"{SEP}Fill Text{SEP}${{locator}}{SEP}${{valor}}",
          "",
          "Abrir E Validar Nova Aba",
          f"{SEP}[Arguments]{SEP}${{locator}}",
          f"{SEP}Click{SEP}${{locator}}",
          f"{SEP}Switch Page{SEP}NEW",
          f"{SEP}Wait For Load State{SEP}load{SEP}timeout=15s",
          f"{SEP}Get Url{SEP}!={SEP}about:blank",
          f"{SEP}Close Page",
          f"{SEP}Switch Page{SEP}CURRENT"]
    if result.login:
        L += ["",
              "Fazer Login",
              f"{SEP}Go To{SEP}${{LOGIN_URL}}",
              f"{SEP}Wait For Elements State{SEP}${{LOGIN_CAMPO_SENHA}}{SEP}visible{SEP}timeout=15s",
              f"{SEP}Fill Text{SEP}${{LOGIN_CAMPO_USUARIO}}{SEP}${{LOGIN_USUARIO}}",
              f"{SEP}Fill Secret{SEP}${{LOGIN_CAMPO_SENHA}}{SEP}$LOGIN_SENHA"]
        if result.login.get("botao"):
            L.append(f"{SEP}Click{SEP}css={result.login['botao']}")
        else:
            L.append(f"{SEP}Keyboard Key{SEP}press{SEP}Enter")
        L.append(f"{SEP}Wait For Elements State{SEP}${{LOGIN_CAMPO_SENHA}}{SEP}hidden{SEP}timeout=20s")   # login terminou
        L.append(f"{SEP}Wait For Load State{SEP}load{SEP}timeout=30s")

    content = "\n".join(L) + "\n"
    output_path.write_text(content, encoding="utf-8")
    logger.success(f"Arquivo gerado: {output_path.name} ({len(plan['cenarios'])} test cases, {len(used)} locators)")
    return content


# ── Compatibilidade com o fluxo antigo ───────────────────────────────────────

def generate(result: PageScrapeResult, output_path: Path, scope: dict) -> str:
    plan = generate_plan(result, scope, output_path.with_name("plano.json"))
    return build_robot(plan, result, scope, output_path)


def _fallback_template(result: PageScrapeResult, output_path: Path, scope: dict) -> str:
    plan = validate_plan(default_plan(result), result, scope)
    output_path.with_name("plano.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return build_robot(plan, result, scope, output_path)
