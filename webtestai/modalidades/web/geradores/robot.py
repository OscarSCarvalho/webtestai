"""
Gerador Robot Framework (Browser Library) da modalidade Web: plano validado -> .robot.
Determinístico, sem IA. Movido de modules/ai_generator.py sem mudar o comportamento.
"""
from pathlib import Path
from urllib.parse import urljoin

from core.models import PageScrapeResult
from core import logger
from config.settings import BLOQUEAR_ANUNCIOS, AD_HOSTS
from modalidades.web.validador import final_steps, used_uids
from nucleo.segredos import ENV_SENHA_LOGIN, tem_senha_login

SEP = "    "


def _rf(value: str) -> str:
    """Escapa um valor literal para célula do Robot Framework."""
    v = str(value)
    if v.startswith("${") and v.endswith("}"):
        return v                                  # variável da massa de dados
    v = v.replace("\\", "\\\\").replace("  ", " ${SPACE}")
    v = v.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")   # quebra de linha crua partia a célula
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
    # Senha do login nunca vai escrita no teste: vem da variável de ambiente que o motor preenche
    segredo = f"%{{{ENV_SENHA_LOGIN}=}}"
    sec = tem_senha_login(scope)      # mesmo sem tela de login achada: a senha não vai escrita no teste
    for k, v in scope["massa_de_dados"].items():
        L.append(f"${{{k.upper()}}}{SEP}{segredo if (sec and k == 'senha') else _rf(v)}")
    if result.login:
        L += [f"${{LOGIN_URL}}{SEP}{result.login['url']}",
              f"${{LOGIN_CAMPO_USUARIO}}{SEP}{result.login['usuario']}",
              f"${{LOGIN_CAMPO_SENHA}}{SEP}{result.login['senha']}",
              f"${{LOGIN_USUARIO}}{SEP}{_rf(scope['login'].get('usuario', ''))}",
              f"${{LOGIN_SENHA}}{SEP}{segredo if sec else _rf(scope['login'].get('senha', ''))}"]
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
