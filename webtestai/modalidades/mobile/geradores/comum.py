"""Partes comuns aos geradores Mobile: frameworks, localizadores e a massa de dados."""
from modalidades.mobile.validador import Mapa, final_steps

FRAMEWORKS = {
    "robot":  {"nome": "Robot Framework", "arquivo": "mobile.robot"},
    "pytest": {"nome": "pytest",          "arquivo": "test_mobile.py"},
}


def loc_robot(loc: dict) -> str:
    """{'by': 'accessibility_id', 'valor': 'View cart'} -> 'accessibility_id=View cart' (AppiumLibrary)."""
    return f"{loc['by']}={loc['valor']}"


def plano_pronto(plano: dict, app: dict) -> dict:
    """Plano com a navegação completada (os mesmos passos para Robot e pytest)."""
    return {**plano, "cenarios": [{**c, "passos": final_steps(c["passos"], app)} for c in plano["cenarios"]]}


def uids_usados(plano: dict, app: dict) -> list:
    """Elementos citados nos passos e no login, na ordem em que aparecem."""
    usados = []
    login = app.get("login") or {}
    if any(p["acao"] == "login" for c in plano["cenarios"] for p in c["passos"]):
        usados += [u for u in login.get("caminho", []) if u != "login"]
        usados += [login.get(k) for k in ("usuario", "senha", "botao") if login.get(k)]
    for c in plano["cenarios"]:
        for p in c["passos"]:
            if p.get("elemento"):
                usados.append(p["elemento"])
    return list(dict.fromkeys(usados))


def marcas(plano: dict, app: dict) -> dict:
    """Tela -> localizador que só existe nela (para verificar_tela)."""
    mapa = Mapa(app)
    telas = {p["valor"] for c in plano["cenarios"] for p in c["passos"] if p["acao"] == "verificar_tela"}
    return {t: mapa.marca(t) for t in sorted(telas)}
