"""
Plano Mobile -> Robot Framework com AppiumLibrary (mobile.robot). Determinístico, sem IA.
Cada teste abre o app limpo (noReset falso) e fecha no fim, com print da tela se falhar.
"""
from pathlib import Path

from core import logger
from modalidades.mobile.apoio_mobile import AVISO, xpath_texto
from modalidades.mobile.tela import xq
from modalidades.mobile.validador import Mapa
from modalidades.mobile.geradores.comum import loc_robot, marcas, plano_pronto, uids_usados
from modalidades.web.geradores.robot import _rf
from nucleo.segredos import ENV_SENHA_LOGIN, tem_senha_login

SEP = "    "


def _cap(valor) -> str:
    if isinstance(valor, bool):
        return "${True}" if valor else "${False}"
    if isinstance(valor, int):
        return f"${{{valor}}}"
    return _rf(valor)


def _passo(p: dict, app: dict, marca: dict, senhas: set) -> list:
    a = p["acao"]
    loc = f"${{{p['elemento']}}}" if p.get("elemento") else None
    val = _rf(p.get("valor", "")) if p.get("valor") else "${EMPTY}"
    if a == "login":
        return ["Fazer Login"]
    if a == "tocar":
        return [f"Tocar{SEP}{loc}"]
    if a == "preencher":
        return [f"{'Preencher Senha' if p['elemento'] in senhas else 'Preencher'}{SEP}{loc}{SEP}{val}"]
    if a == "marcar":
        return [f"Marcar{SEP}{loc}{SEP}true"]
    if a == "desmarcar":
        return [f"Marcar{SEP}{loc}{SEP}false"]
    if a == "voltar":
        return ["Voltar"]
    if a == "rolar_ate":
        return [f"Rolar Ate Elemento{SEP}{_rf('xpath=' + xpath_texto(p['valor']))}"]
    if a == "verificar_visivel":
        return [f"Rolar Ate Elemento{SEP}{loc}"]
    if a == "verificar_texto":
        return [f"Wait Until Page Contains Element{SEP}{_rf('xpath=' + xpath_texto(p['valor']))}{SEP}15s"]
    if a == "verificar_sem_texto":
        return [f"Wait Until Page Does Not Contain Element{SEP}{_rf('xpath=' + xpath_texto(p['valor']))}{SEP}10s"]
    if a == "verificar_tela":
        return [f"Wait Until Page Contains Element{SEP}{_rf(loc_robot(marca[p['valor']]))}{SEP}15s"
                f"{SEP}error=A tela {p['valor']} não abriu"]
    if a == "verificar_valor":
        return [f"Rolar Ate Elemento{SEP}{loc}", f"Element Text Should Be{SEP}{loc}{SEP}{val}"]
    if a == "verificar_marcado":
        return [f"Rolar Ate Elemento{SEP}{loc}", f"Element Attribute Should Match{SEP}{loc}{SEP}checked{SEP}true"]
    if a == "verificar_desmarcado":
        return [f"Rolar Ate Elemento{SEP}{loc}", f"Element Attribute Should Match{SEP}{loc}{SEP}checked{SEP}false"]
    raise ValueError(f"Ação desconhecida: {a}")


def build_robot(plano: dict, app: dict, escopo: dict, path: Path) -> str:
    logger.step(4, "Gerando .robot a partir do plano (etapa 2: código, sem IA)")
    plano = plano_pronto(plano, app)
    els = {e["uid"]: e for e in app["elementos"]}
    usados = uids_usados(plano, app)
    marca = marcas(plano, app)
    inicio = Mapa(app).marca(app["telas"][0]["id"]) or {"by": "xpath", "valor": f"//*[@package={xq(app['pacote'])}]"}
    senhas = {u for u in usados if els[u].get("senha")}
    caps = dict(app.get("capabilities") or {})
    appium = caps.pop("_appium", None) or (escopo.get("aparelho") or {}).get("appium") or "http://127.0.0.1:4723"

    L = ["*** Settings ***",
         "Documentation    Gerado pelo WebTestAI a partir de plano.json (Mobile Android)",
         f"...              Objetivo: {_rf(escopo['objetivo'][:200].replace(chr(10), ' '))}",
         "Library          AppiumLibrary    timeout=15",
         # uma sessão do Appium para a suíte (abrir leva ~20s); a cada teste o app é limpo e reaberto
         "Suite Setup      Abrir App",
         "Suite Teardown   Close All Applications",
         "Test Setup       Reiniciar App",
         "Test Teardown    Run Keyword If Test Failed    Capture Page Screenshot    screenshots/${TEST NAME}.png",
         "",
         "*** Variables ***",
         f"${{APPIUM}}{SEP}{_rf(appium)}",
         f"${{PACOTE}}{SEP}{_rf(app['pacote'])}",
         f"${{INICIO}}{SEP}{_rf(loc_robot(inicio))}{SEP}# algo da tela inicial: o app terminou de abrir",
         f"${{PAUSA}}{SEP}0{SEP}# milissegundos entre ações (para acompanhar no aparelho)",
         f"${{AVISO}}{SEP}{_rf('xpath=' + AVISO)}{SEP}# botão de aviso do Android por cima do app"]
    segredo = f"%{{{ENV_SENHA_LOGIN}=}}"
    sec = tem_senha_login(escopo)
    for k, v in escopo["massa_de_dados"].items():
        L.append(f"${{{k.upper()}}}{SEP}{segredo if (sec and k == 'senha') else _rf(v)}")
    if app.get("login") and escopo.get("login"):
        L += [f"${{LOGIN_USUARIO}}{SEP}{_rf(escopo['login'].get('usuario', ''))}",
              f"${{LOGIN_SENHA}}{SEP}{segredo if sec else _rf(escopo['login'].get('senha', ''))}"]
    L += ["", "# Localizadores capturados no aparelho (a IA não escreve localizador)"]
    for uid in usados:
        e = els[uid]
        desc = (e["rotulo"] + (f" ({e['item']})" if e.get("item") else "")).replace("\n", " ")[:60]
        aviso = "  [frágil: depende da posição]" if e["localizador"].get("fragil") else ""
        L.append(f"${{{uid}}}{SEP}{_rf(loc_robot(e['localizador']))}{SEP}# {desc}{aviso}")

    L += ["", "*** Test Cases ***"]
    for c in plano["cenarios"]:
        L.append(c["nome"])
        L.append(f"{SEP}[Documentation]{SEP}{_rf(c.get('fluxo', ''))}")
        if c.get("tags"):
            L.append(f"{SEP}[Tags]{SEP}" + SEP.join(c["tags"]))
        for p in c["passos"]:
            for linha in _passo(p, app, marca, senhas):
                L.append(SEP + linha + (f"{SEP}# caminho até a tela" if p.get("_auto") else ""))
        L.append("")

    abrir = [f"{SEP}Open Application{SEP}${{APPIUM}}"]
    for k, v in caps.items():
        abrir.append(f"{SEP}...{SEP}{k}={_cap(v)}")
    L += ["*** Keywords ***",
          "Abrir App",
          *abrir,
          "",
          "Reiniciar App",
          f"{SEP}[Documentation]{SEP}App limpo (sem login, carrinho vazio) e aberto de novo, como na primeira vez.",
          f"{SEP}Execute Script{SEP}mobile: clearApp{SEP}appId=${{PACOTE}}",
          f"{SEP}Activate Application{SEP}${{PACOTE}}",
          f"{SEP}Fechar Avisos Do Sistema",
          f"{SEP}Wait Until Page Contains Element{SEP}${{INICIO}}{SEP}30s{SEP}error=O app não abriu na tela inicial",
          "",
          "Fechar Avisos Do Sistema",
          f"{SEP}[Documentation]{SEP}Aviso do Android por cima do app (compatibilidade, permissão): toca no botão positivo.",
          f"{SEP}FOR{SEP}${{i}}{SEP}IN RANGE{SEP}5",
          f"{SEP}{SEP}${{tem}}={SEP}Run Keyword And Return Status{SEP}Wait Until Page Contains Element{SEP}${{AVISO}}{SEP}2s",
          f"{SEP}{SEP}IF{SEP}not ${{tem}}{SEP}BREAK",
          f"{SEP}{SEP}${{positivo}}={SEP}Run Keyword And Return Status{SEP}Page Should Contain Element{SEP}id=android:id/button1",
          f"{SEP}{SEP}IF{SEP}${{positivo}}",
          f"{SEP}{SEP}{SEP}Run Keyword And Ignore Error{SEP}Click Element{SEP}id=android:id/button1",
          f"{SEP}{SEP}ELSE",
          f"{SEP}{SEP}{SEP}Run Keyword And Ignore Error{SEP}Click Element{SEP}${{AVISO}}",
          f"{SEP}{SEP}END",
          f"{SEP}{SEP}Sleep{SEP}0.5s",
          f"{SEP}END",
          "",
          "Pausa",
          f"{SEP}IF{SEP}${{PAUSA}} > 0{SEP}Sleep{SEP}${{PAUSA}}ms",
          "",
          "Rolar Ate Elemento",
          f"{SEP}[Documentation]{SEP}Espera o elemento; se não estiver na tela, rola para baixo procurando.",
          f"{SEP}[Arguments]{SEP}${{loc}}",
          f"{SEP}${{ok}}={SEP}Run Keyword And Return Status{SEP}Wait Until Element Is Visible{SEP}${{loc}}{SEP}10s",
          f"{SEP}IF{SEP}${{ok}}{SEP}RETURN",
          f"{SEP}FOR{SEP}${{i}}{SEP}IN RANGE{SEP}6",
          f"{SEP}{SEP}Swipe By Percent{SEP}50{SEP}70{SEP}50{SEP}35",
          f"{SEP}{SEP}${{ok}}={SEP}Run Keyword And Return Status{SEP}Wait Until Element Is Visible{SEP}${{loc}}{SEP}2s",
          f"{SEP}{SEP}IF{SEP}${{ok}}{SEP}RETURN",
          f"{SEP}END",
          f"{SEP}Wait Until Element Is Visible{SEP}${{loc}}{SEP}2s",
          "",
          "Tocar",
          f"{SEP}[Arguments]{SEP}${{loc}}",
          f"{SEP}Rolar Ate Elemento{SEP}${{loc}}",
          f"{SEP}Click Element{SEP}${{loc}}",
          f"{SEP}Pausa",
          "",
          "Preencher",
          f"{SEP}[Arguments]{SEP}${{loc}}{SEP}${{valor}}",
          f"{SEP}Rolar Ate Elemento{SEP}${{loc}}",
          f"{SEP}Clear Text{SEP}${{loc}}",
          f"{SEP}Input Text{SEP}${{loc}}{SEP}${{valor}}",
          f"{SEP}Run Keyword And Ignore Error{SEP}Hide Keyboard",
          f"{SEP}Pausa",
          "",
          "Preencher Senha",
          f"{SEP}[Arguments]{SEP}${{loc}}{SEP}${{valor}}",
          f"{SEP}Rolar Ate Elemento{SEP}${{loc}}",
          f"{SEP}Clear Text{SEP}${{loc}}",
          f"{SEP}Input Password{SEP}${{loc}}{SEP}${{valor}}",
          f"{SEP}Run Keyword And Ignore Error{SEP}Hide Keyboard",
          f"{SEP}Pausa",
          "",
          "Marcar",
          f"{SEP}[Arguments]{SEP}${{loc}}{SEP}${{quero}}",
          f"{SEP}Rolar Ate Elemento{SEP}${{loc}}",
          f"{SEP}${{atual}}={SEP}Get Element Attribute{SEP}${{loc}}{SEP}checked",
          f"{SEP}IF{SEP}'${{atual}}' != '${{quero}}'{SEP}Click Element{SEP}${{loc}}",
          f"{SEP}Pausa",
          "",
          "Voltar",
          f"{SEP}Go Back",
          f"{SEP}Pausa"]
    login = app.get("login")
    if login and escopo.get("login"):
        L += ["", "Fazer Login"]
        caminho = [u for u in login["caminho"] if u != "login"]
        if caminho:            # a tela de login pode já estar aberta (ex.: o checkout leva até ela)
            L.append(f"{SEP}${{aberta}}={SEP}Run Keyword And Return Status{SEP}Wait Until Element Is Visible"
                     f"{SEP}${{{login['senha']}}}{SEP}1s")
            L.append(f"{SEP}IF{SEP}not ${{aberta}}")
            L += [f"{SEP}{SEP}Tocar{SEP}${{{u}}}" for u in caminho]
            L.append(f"{SEP}END")
        if login.get("usuario"):
            L.append(f"{SEP}Preencher{SEP}${{{login['usuario']}}}{SEP}${{LOGIN_USUARIO}}")
        L.append(f"{SEP}Preencher Senha{SEP}${{{login['senha']}}}{SEP}${{LOGIN_SENHA}}")
        L.append(f"{SEP}Tocar{SEP}${{{login['botao']}}}" if login.get("botao") else f"{SEP}Press Keycode{SEP}66")
        L.append(f"{SEP}Wait Until Page Does Not Contain Element{SEP}${{{login['senha']}}}{SEP}20s"
                 f"{SEP}error=O login não terminou: o campo de senha continua na tela")

    content = "\n".join(L) + "\n"
    Path(path).write_text(content, encoding="utf-8")
    logger.success(f"Arquivo gerado: {Path(path).name} ({len(plano['cenarios'])} test cases, {len(usados)} localizadores)")
    return content
