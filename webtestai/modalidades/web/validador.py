"""
Validador e ajustes do plano da modalidade Web.
Descarta o que a IA inventou e prepara os passos para qualquer framework.
Movido de modules/ai_generator.py sem mudar o comportamento.
"""
from urllib.parse import urljoin

from core.models import PageScrapeResult
from core import logger
from modalidades.web.catalogo import ACOES, ACOES_COM_ELEMENTO, ACOES_COM_VALOR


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

