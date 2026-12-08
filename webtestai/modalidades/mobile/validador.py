"""
Validador e ajustes do plano da modalidade Mobile.

validate_plan  descarta cenários com uid ou tela inventados, ação inválida ou sem verificação
final_steps    passos prontos para os geradores: põe os toques que levam até a tela do elemento
               (a IA às vezes esquece de abrir o menu antes de tocar no item do menu)

A navegação usa o grafo do mapeamento: elemento (em tal tela) --leva_a--> outra tela.
A barra de cima, que existe em todas as telas, leva ao mesmo lugar de qualquer uma delas.
"""
from collections import deque

from core import logger
from modalidades.mobile.catalogo import ACOES, ACOES_COM_ELEMENTO, ACOES_COM_VALOR

ASPAS = "\"'“”‘’«»"


class Mapa:
    """Acesso rápido ao telas.json: elementos, telas e caminhos entre telas."""

    def __init__(self, app: dict):
        self.app = app
        self.els = {e["uid"]: e for e in app["elementos"]}
        self.telas = {t["id"]: t for t in app["telas"]}
        self.inicial = app["telas"][0]["id"] if app["telas"] else None
        self.login = app.get("login") or None
        self.arestas = {}                     # tela -> [(uid, destino)]
        for e in app["elementos"]:
            if e.get("leva_a") in self.telas:
                for t in e.get("telas", []):
                    if t != e["leva_a"]:
                        self.arestas.setdefault(t, []).append((e["uid"], e["leva_a"]))

    def tela_por_valor(self, valor: str):
        """'T3' ou o título da tela ('Login') -> id."""
        v = str(valor or "").strip()
        if v in self.telas:
            return v
        return next((t["id"] for t in self.app["telas"] if t["titulo"].strip().lower() == v.lower()), None)

    def rota(self, origem: str, destino: str) -> list | None:
        """Toques (uids) de uma tela a outra pelo grafo, o caminho mais curto."""
        if origem == destino:
            return []
        vistos, fila = {origem}, deque([(origem, [])])
        while fila:
            t, caminho = fila.popleft()
            for uid, prox in self.arestas.get(t, []):
                if prox in vistos:
                    continue
                if prox == destino:
                    return caminho + [uid]
                vistos.add(prox)
                fila.append((prox, caminho + [uid]))
        return None

    def marca(self, tid: str) -> dict | None:
        """Localizador que só existe nesta tela (prova de que ela abriu)."""
        tela = self.telas.get(tid)
        if not tela:
            return None
        # nada com o mesmo id, descrição ou texto em outra tela (titleTV é título no carrinho e nome no catálogo)
        fora = [self.els[u] for t in self.app["telas"] if t["id"] != tid for u in t["elementos"]]
        ids = {e.get("id") for e in fora if e.get("id")}
        descs = {e.get("desc") for e in fora if e.get("desc")}
        textos = {e.get("texto") for e in fora if e.get("texto")}

        def so_aqui(e) -> bool:
            loc = e["localizador"]
            if loc["by"] == "id":
                return loc["valor"] not in ids
            if loc["by"] == "accessibility_id":
                return loc["valor"] not in descs
            return bool(e.get("texto")) and e["texto"] not in textos and not e.get("id") in ids

        so_dela = [self.els[u] for u in tela["elementos"]
                   if self.els[u].get("telas") == [tid] and not self.els[u].get("aparece_depois_de")
                   and so_aqui(self.els[u])]
        # o título da tela (texto fixo) antes de um botão de mesmo nome; nunca um item de lista
        prefer = sorted(so_dela, key=lambda e: (e["localizador"].get("fragil", False), bool(e.get("item")),
                                                 e["localizador"]["by"] == "xpath",
                                                 e["rotulo"] != tela["titulo"], e["tipo"] != "texto"))
        if prefer:
            return prefer[0]["localizador"]
        if tela["titulo"] and tela["titulo"] != tid:
            from modalidades.mobile.tela import xq
            return {"by": "xpath", "valor": f"//*[@text={xq(tela['titulo'])}]"}
        return None


def validate_plan(plan: dict, app: dict, scope: dict) -> dict:
    mapa = Mapa(app)
    valid, nao_cobertos = [], list(plan.get("nao_cobertos", []))
    for c in plan.get("cenarios", []):
        for p in c.get("passos", []):
            v = p.get("valor")
            if isinstance(v, str) and len(v) >= 2 and v[0] in ASPAS and v[-1] in ASPAS:
                p["valor"] = v[1:-1].strip()                 # IA copiou as aspas do fluxo
            if p.get("acao") == "verificar_tela" and v:
                p["valor"] = mapa.tela_por_valor(p["valor"]) or p["valor"]
    names = set()
    for c in plan.get("cenarios", [])[: scope["max_cenarios"]]:
        problems = []
        for i, p in enumerate(c.get("passos", []), start=1):
            acao = p.get("acao")
            if acao not in ACOES:
                problems.append(f"passo {i}: ação '{acao}' não existe")
            elif acao in ACOES_COM_ELEMENTO and p.get("elemento") not in mapa.els:
                problems.append(f"passo {i}: elemento '{p.get('elemento')}' não foi mapeado")
            elif acao in ACOES_COM_VALOR and acao != "preencher" and not p.get("valor"):
                problems.append(f"passo {i}: '{acao}' sem valor")
            elif acao == "verificar_tela" and p["valor"] not in mapa.telas:
                problems.append(f"passo {i}: tela '{p['valor']}' não foi mapeada")
            elif acao == "verificar_tela" and mapa.marca(p["valor"]) is None:
                problems.append(f"passo {i}: a tela {p['valor']} não tem nada só dela para conferir")
            elif acao == "login" and not mapa.login:
                problems.append(f"passo {i}: 'login' usado mas a tela de login não foi mapeada")
        if not c.get("passos"):
            problems.append("sem passos")
        elif not any(p.get("acao", "").startswith("verificar") for p in c["passos"]):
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


def default_plan(app: dict) -> dict:
    """Plano sem IA: o app abre na tela inicial + até 3 toques que abrem outra tela."""
    mapa = Mapa(app)
    if not mapa.inicial:
        return {"cenarios": [], "nao_cobertos": []}
    cenarios = [{"nome": "App Abre Na Tela Inicial", "fluxo": "smoke", "tags": ["smoke"],
                 "passos": [{"acao": "verificar_tela", "valor": mapa.inicial}]}]
    for uid, destino in mapa.arestas.get(mapa.inicial, [])[:6]:
        if len(cenarios) > 3 or mapa.marca(destino) is None:
            continue
        cenarios.append({"nome": f"Abrir {mapa.telas[destino]['titulo'][:30]}", "fluxo": "navegação",
                         "tags": ["navegacao"], "passos": [{"acao": "tocar", "elemento": uid},
                                                           {"acao": "verificar_tela", "valor": destino}]})
    return {"cenarios": cenarios, "nao_cobertos": []}


def final_steps(passos: list, app: dict) -> list:
    """
    Passos prontos para Robot e pytest. Acompanha em que tela o app está e, antes de usar um
    elemento de outra tela, põe os toques do caminho (pelo grafo; do início, se for a tela inicial).
    """
    mapa = Mapa(app)
    out, atual = [], mapa.inicial
    for p in passos:
        p = dict(p)
        a = p["acao"]
        el = mapa.els.get(p.get("elemento") or "")
        if el and atual is not None and atual not in el.get("telas", []):
            rotas = [(r, t) for t in el.get("telas", []) for r in [mapa.rota(atual, t)] if r is not None]
            if rotas:
                rota, atual = min(rotas, key=lambda x: len(x[0]))
                out += [{"acao": "tocar", "elemento": uid, "_auto": True} for uid in rota]
        out.append(p)
        if a == "login":
            atual = (mapa.login or {}).get("depois")
        elif a == "tocar" and el:
            destino = el.get("leva_a")
            atual = destino if destino in mapa.telas else (atual if destino == "mesma tela" else None)
        elif a in ("voltar", "rolar_ate"):
            atual = None if a == "voltar" else atual
        elif a == "verificar_tela":
            atual = p["valor"]
    return out


def used_uids(plan: dict) -> list:
    used = []
    for c in plan["cenarios"]:
        for p in c["passos"]:
            if p.get("elemento") and p["elemento"] not in used:
                used.append(p["elemento"])
    return used
