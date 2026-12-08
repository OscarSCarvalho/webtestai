"""
Mapeador Mobile: abre o app no aparelho pelo Appium e descobre as telas.

  1. tela inicial (com o app limpo, como cada teste começa)
  2. exploração: toca nos elementos (os que combinam com o escopo primeiro), anota para onde
     cada toque leva e guarda o CAMINHO de toques até cada tela nova
  3. caminhos_extras do escopo ("Sauce Labs Backpack > Add to cart > View cart"): telas que só
     aparecem com algum estado (carrinho com produto, por ex.)
  4. login do escopo: acha a tela com campo de senha, entra e mapeia a tela seguinte

Resultado (vai para telas.json): {"pacote", "telas": [...], "elementos": [...], "login": {...}|None}
O mesmo localizador em várias telas (barra de cima, por ex.) é UM elemento, com a lista de telas.
"""
import base64
import re
import time
import unicodedata

from core import logger
from modalidades.mobile import aparelho
from modalidades.mobile.tela import PACOTES_SISTEMA as SISTEMA, ler_tela, dialogo_do_sistema

PERIGOSOS = ("sair", "logout", "log out", "sign out", "excluir", "apagar", "delete", "remover", "remove",
             "crash", "reset", "desinstalar", "uninstall", "encerrar conta", "close account", "pagar", "place order",
             "finalizar compra", "comprar agora", "buy now", "ligar", "call")
TIPOS_EXPLORAVEIS = ("botão", "tocável", "item", "imagem")
MAX_TELAS = 15
MAX_TOQUES_POR_TELA = 10
PROFUNDIDADE = 2
TEMPO_MAX_S = 300


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _palavras(escopo: dict) -> set:
    texto = " ".join([escopo.get("objetivo") or ""] + list(escopo.get("fluxos") or []))
    return {w for w in re.findall(r"[a-z0-9]{3,}", _norm(texto))}


class Explorador:
    def __init__(self, driver, escopo: dict):
        self.d = driver
        self.escopo = escopo
        self.pacote = driver.current_package
        self.telas: list = []            # {"id", "titulo", "assinatura", "caminho", "elementos": [uid], "print"}
        self.elementos: dict = {}        # uid -> elemento
        self._por_loc: dict = {}         # (by, valor) -> uid
        self.atual = None                # tela em que o app está (se sabemos)
        self._sem_nome: set = set()      # telas em que já tocamos num elemento sem nome
        self.inicio = time.time()

    # ── aparelho ──
    def _achar(self, loc: dict):
        from appium.webdriver.common.appiumby import AppiumBy
        by = {"accessibility_id": AppiumBy.ACCESSIBILITY_ID, "id": AppiumBy.ID, "xpath": AppiumBy.XPATH}[loc["by"]]
        achados = self.d.find_elements(by, loc["valor"])
        return achados[0] if achados else None

    def fechar_avisos(self, xml: str) -> bool:
        """Fecha aviso do sistema por cima do app (compatibilidade, permissão). True se fechou algum."""
        from appium.webdriver.common.appiumby import AppiumBy
        for alvo in dialogo_do_sistema(xml, self.pacote):
            by = AppiumBy.ID if ":id/" in alvo else AppiumBy.XPATH
            valor = alvo if ":id/" in alvo else f'//*[@text="{alvo}"]'
            try:
                achados = self.d.find_elements(by, valor)
                if achados:
                    nome = achados[0].text or alvo
                    achados[0].click()
                    logger.info(f"Aviso do sistema fechado ({nome})")
                    return True
            except Exception:          # o aviso sumiu sozinho entre achar e tocar
                return True
        return False

    def _ler(self, tentativas: int = 4) -> str:
        """XML da tela. Com o app abrindo, o Android às vezes demora a entregar a janela: tenta de novo."""
        for i in range(tentativas):
            try:
                return self.d.page_source
            except Exception:
                if i == tentativas - 1:
                    raise
                time.sleep(1.5)

    def estabilizar(self, max_s: float = 12.0) -> str:
        """Espera a tela parar de mudar (animação, carregamento) e devolve o XML."""
        fim, anterior, avisos = time.time() + max_s, None, 0
        while True:
            xml = self._ler()
            if avisos < 6 and self.fechar_avisos(xml):
                avisos += 1
                time.sleep(0.8)
                continue
            pronta = bool(ler_tela(xml, self.pacote)["elementos"]) or self.fora_do_app()
            if (xml == anterior and pronta) or time.time() > fim:
                if avisos < 6 and dialogo_do_sistema(xml, self.pacote):    # aviso que chegou atrasado
                    avisos += 1
                    self.fechar_avisos(xml)
                    time.sleep(0.8)
                    anterior = None
                    continue
                return xml
            anterior = xml
            time.sleep(0.4)

    def reiniciar(self):
        """App limpo e aberto de novo (igual ao começo de cada teste)."""
        try:
            self.d.execute_script("mobile: clearApp", {"appId": self.pacote})
        except Exception:
            self.d.terminate_app(self.pacote)
        self.d.activate_app(self.pacote)
        time.sleep(1.2)                  # avisos do sistema aparecem logo depois de o app abrir
        self.atual = self.telas[0] if self.telas else None
        return self.estabilizar()

    def fora_do_app(self) -> bool:
        try:
            return self.d.current_package not in (self.pacote,) + SISTEMA
        except Exception:
            return False

    # ── telas e elementos ──
    def registrar(self, xml: str, caminho: list) -> tuple:
        """(tela, nova?) para o XML atual. Elementos repetidos entre telas ganham o mesmo uid."""
        lida = ler_tela(xml, self.pacote)
        conhecida = next((t for t in self.telas if t["assinatura"] == lida["assinatura"]), None)
        if conhecida:
            return conhecida, False
        tid = f"T{len(self.telas) + 1}"
        sem_titulo = " / ".join(e["rotulo"] for e in lida["elementos"] if e["tipo"] != "texto")[:3 * 25]
        nomes = [e["rotulo"] for e in lida["elementos"] if e["tipo"] in ("item", "botão", "tocável")][:3]
        tela = {"id": tid, "titulo": lida["titulo"] or (" / ".join(nomes) if nomes else sem_titulo) or tid,
                "assinatura": lida["assinatura"],
                "caminho": list(caminho), "elementos": []}
        try:
            tela["print"] = self.d.get_screenshot_as_base64()
        except Exception:
            pass
        self.telas.append(tela)
        self.acrescentar(tela, lida)
        logger.info(f"Tela {tid}: {tela['titulo']} ({len(tela['elementos'])} elementos)")
        return tela, True

    def acrescentar(self, tela: dict, lida: dict) -> list:
        """Põe na tela os elementos lidos que ela ainda não tem (o contador do carrinho que aparece depois
        de 'Add to cart'). O mesmo localizador em outra tela é o mesmo elemento, a não ser que seja um
        texto diferente com o mesmo id (o título 'My Cart' e o nome do produto usam o mesmo productTV)."""
        novos = []
        for el in lida["elementos"]:
            chave = (el["localizador"]["by"], el["localizador"]["valor"], el["rotulo"] if el["tipo"] == "texto" else "")
            uid = self._por_loc.get(chave)
            if uid is None:
                uid = f"M{len(self.elementos) + 1}"
                self._por_loc[chave] = uid
                self.elementos[uid] = {"uid": uid, **el, "telas": []}
            if tela["id"] not in self.elementos[uid]["telas"]:
                self.elementos[uid]["telas"].append(tela["id"])
            if uid not in tela["elementos"]:
                tela["elementos"].append(uid)
                novos.append(uid)
        return novos

    def ir_para(self, tela: dict) -> bool:
        """Leva o app até a tela (do início, pelo caminho). False se não conseguiu."""
        if self.atual is tela:
            return True
        xml = self.reiniciar()
        for passo in tela["caminho"]:
            if passo == "login":
                if not self.fazer_login():
                    return False
                continue
            alvo = self._achar(self.elementos[passo]["localizador"])
            if alvo is None:
                return False
            alvo.click()
            xml = self.estabilizar()
        lida = ler_tela(xml, self.pacote)
        self.atual = tela if lida["assinatura"] == tela["assinatura"] else None
        return self.atual is tela

    def candidatos(self, tela: dict) -> list:
        """Elementos para tocar nesta tela, os que combinam com o escopo primeiro."""
        palavras = _palavras(self.escopo)
        fora = [_norm(f) for f in self.escopo.get("fora_do_escopo") or []]
        vistos_item, out = set(), []
        for uid in tela["elementos"]:
            el = self.elementos[uid]
            if el["tipo"] not in TIPOS_EXPLORAVEIS or el.get("desabilitado") or el.get("leva_a"):
                continue
            texto = _norm(" ".join([el["rotulo"], el.get("desc", ""), el.get("id", "").split("/")[-1]]))
            nome = _norm(el["rotulo"])
            if any(p in texto for p in PERIGOSOS) or any(nome and (nome in f or f in nome) for f in fora if f):
                continue
            sem_nome = not (el.get("texto") or el.get("desc"))      # estrela, ícone sem descrição
            if sem_nome:
                if tela["id"] in self._sem_nome:
                    continue
                self._sem_nome.add(tela["id"])               # um por tela basta para saber aonde leva
            if el.get("item"):            # lista: um representante de cada tipo de elemento basta
                tipo_item = (el.get("id"), el.get("desc"), el["classe"])
                if tipo_item in vistos_item:
                    continue
                vistos_item.add(tipo_item)
            pontos = sum(1 for w in re.findall(r"[a-z0-9]{3,}", texto) if w in palavras)
            out.append((-pontos, len(out), uid))
        return [uid for _, _, uid in sorted(out)][:MAX_TOQUES_POR_TELA]

    def tocar_e_ver(self, origem: dict, uid: str):
        """Toca no elemento a partir da tela de origem e registra o destino."""
        el = self.elementos[uid]
        if not self.ir_para(origem):
            return
        alvo = self._achar(el["localizador"])
        if alvo is None:
            return
        try:
            alvo.click()
        except Exception:
            self.atual = None
            return
        xml = self.estabilizar()
        if self.fora_do_app():
            el["leva_a"] = "fora do app"
            self.atual = None
            self.d.activate_app(self.pacote)
            return
        destino, nova = self.registrar(xml, origem["caminho"] + [uid])
        el["leva_a"] = destino["id"] if destino is not origem else "mesma tela"
        if not nova:                         # mesma tela (ou conhecida) com coisa nova: contador, mensagem
            for u in self.acrescentar(destino, ler_tela(xml, self.pacote)):
                self.elementos[u].setdefault("aparece_depois_de", uid)
        self.atual = destino
        if nova:
            self.fila.append(destino)
        if destino is not origem:            # volta com o botão voltar (bem mais rápido que reabrir o app)
            self.d.back()
            xml = self.estabilizar()
            if self.fora_do_app():
                self.d.activate_app(self.pacote)
                self.atual = None
            else:
                self.atual = origem if ler_tela(xml, self.pacote)["assinatura"] == origem["assinatura"] else None

    def explorar(self):
        self.fila = [self.telas[0]]
        while self.fila and len(self.telas) < MAX_TELAS and time.time() - self.inicio < TEMPO_MAX_S:
            tela = self.fila.pop(0)
            if len([p for p in tela["caminho"] if p != "login"]) >= PROFUNDIDADE:
                continue
            for uid in self.candidatos(tela):
                if len(self.telas) >= MAX_TELAS or time.time() - self.inicio > TEMPO_MAX_S:
                    break
                self.tocar_e_ver(tela, uid)
        if time.time() - self.inicio > TEMPO_MAX_S:
            logger.warning(f"Exploração parou no limite de {TEMPO_MAX_S}s. Use caminhos_extras para telas faltando.")

    def seguir_caminho(self, texto: str):
        """'Sauce Labs Backpack > Add to cart > View cart': toca pelos textos, mapeando cada tela."""
        xml = self.reiniciar()
        caminho = []
        for parte in [p.strip() for p in texto.split(">") if p.strip()]:
            tela, _ = self.registrar(xml, caminho)
            alvo_n = _norm(parte)
            tocaveis = [u for u in tela["elementos"] if self.elementos[u]["tipo"] in TIPOS_EXPLORAVEIS + ("texto",)]
            nomes = lambda u: [_norm(self.elementos[u]["rotulo"]), _norm(self.elementos[u].get("desc")),
                               _norm(self.elementos[u].get("item"))]
            uid = next((u for u in tocaveis if alvo_n in nomes(u) and self.elementos[u]["tipo"] != "texto"), None) \
                or next((u for u in tocaveis if alvo_n in nomes(u)), None) \
                or next((u for u in tocaveis if any(alvo_n in n for n in nomes(u) if n)), None)
            alvo = self._achar(self.elementos[uid]["localizador"]) if uid else None
            if alvo is None:
                logger.warning(f"Caminho '{texto}': '{parte}' não encontrado na tela {tela['titulo']}")
                return
            alvo.click()
            caminho.append(uid)
            xml = self.estabilizar()
            destino, nova = self.registrar(xml, caminho)
            if not nova:
                for u in self.acrescentar(destino, ler_tela(xml, self.pacote)):
                    self.elementos[u].setdefault("aparece_depois_de", uid)
            self.elementos[uid].setdefault("leva_a", destino["id"] if destino is not tela else "mesma tela")
        self.atual = None

    # ── login ──
    def tela_de_login(self):
        for t in self.telas:
            if any(self.elementos[u]["tipo"] == "campo" and self.elementos[u].get("senha") for u in t["elementos"]):
                return t
        return None

    def preparar_login(self) -> dict | None:
        tela = self.tela_de_login()
        if tela is None:
            return None
        campos = [u for u in tela["elementos"] if self.elementos[u]["tipo"] == "campo"]
        senha = next(u for u in campos if self.elementos[u].get("senha"))
        usuario = next((u for u in campos if u != senha), None)
        botoes = [u for u in tela["elementos"] if self.elementos[u]["tipo"] == "botão"]
        palavras = ("login", "log in", "entrar", "acessar", "sign in", "continuar")
        botao = next((u for u in botoes if any(p in _norm(self.elementos[u]["rotulo"] + " " +
                                                           self.elementos[u].get("desc", "")) for p in palavras)),
                     botoes[0] if botoes else None)
        return {"tela": tela["id"], "caminho": tela["caminho"], "usuario": usuario, "senha": senha, "botao": botao}

    def fazer_login(self) -> bool:
        login = self.login
        tela = next(t for t in self.telas if t["id"] == login["tela"])
        if not self.ir_para(tela):
            return False
        for uid, valor in ((login["usuario"], self.escopo["login"].get("usuario", "")),
                           (login["senha"], self.escopo["login"].get("senha", ""))):
            if uid:
                campo = self._achar(self.elementos[uid]["localizador"])
                campo.clear()
                campo.send_keys(str(valor))
        if login["botao"]:
            self._achar(self.elementos[login["botao"]]["localizador"]).click()
        else:
            self.d.press_keycode(66)
        self.estabilizar()
        self.atual = None
        return True


def _sessao(escopo: dict):
    from appium import webdriver
    from appium.options.common import AppiumOptions
    pf = aparelho.perfil(escopo)
    if not aparelho.garantir_appium(pf["appium"]):
        raise RuntimeError(f"Appium não está no ar em {pf['appium']}. Rode `appium` num terminal "
                           "(ou instale: npm install -g appium && appium driver install uiautomator2).")
    if not aparelho.aparelhos():
        if pf["avd"]:
            logger.info(f"Ligando o emulador {pf['avd']}...")
            aparelho.ligar_emulador(pf["avd"])
        if not aparelho.aparelhos():
            raise RuntimeError("Nenhum aparelho Android ligado. Ligue o emulador ou conecte o celular (adb devices).")
    opcoes = AppiumOptions()
    opcoes.load_capabilities(aparelho.capabilities(escopo))
    return webdriver.Remote(pf["appium"], options=opcoes)


def mapear(escopo: dict) -> dict:
    logger.step(1, "Abrindo o app no aparelho (Appium)")
    t0 = time.time()
    d = _sessao(escopo)
    try:
        logger.info(f"Sessão aberta em {time.time() - t0:.0f}s: {d.current_package}")
        ex = Explorador(d, escopo)
        ex.login = None
        xml = ex.estabilizar()
        if ex.fora_do_app():
            raise RuntimeError(f"O app não ficou aberto (tela atual: {d.current_package}).")
        ex.registrar(xml, [])
        ex.atual = ex.telas[0]
        logger.step(2, "Explorando as telas do app")
        ex.explorar()
        for caminho in escopo.get("caminhos_extras") or []:
            logger.info(f"Caminho extra: {caminho}")
            ex.seguir_caminho(caminho)
        login = None
        if escopo.get("login"):
            login = ex.preparar_login()
            if login is None:
                logger.warning("O escopo tem login, mas nenhuma tela com campo de senha foi encontrada. "
                               "Indique o caminho até ela em caminhos_extras.")
            else:
                ex.login = login
                logger.info("Fazendo login para mapear a tela seguinte")
                if ex.fazer_login():
                    destino, nova = ex.registrar(ex.estabilizar(), ["login"])
                    login["depois"] = destino["id"]
                    if nova:                         # um nível a partir da tela logada (ex.: menu com "Sair")
                        ex.fila = []
                        for uid in ex.candidatos(destino)[:MAX_TOQUES_POR_TELA]:
                            if time.time() - ex.inicio > TEMPO_MAX_S + 120:
                                break
                            ex.tocar_e_ver(destino, uid)
        atividade = ""
        try:
            atividade = d.current_activity
        except Exception:
            pass
        logger.success(f"{len(ex.telas)} tela(s), {len(ex.elementos)} elemento(s) em {time.time() - t0:.0f}s")
        return {"pacote": ex.pacote, "atividade": atividade, "app": escopo.get("app") or "",
                "telas": ex.telas, "elementos": list(ex.elementos.values()), "login": login,
                "capabilities": aparelho.capabilities(escopo)}
    finally:
        try:
            d.quit()
        except Exception:
            pass


def salvar_prints(app: dict, pasta) -> None:
    """Prints de cada tela em telas/T1.png (saem do telas.json, que fica só com texto)."""
    from pathlib import Path
    destino = Path(pasta) / "telas"
    for t in app["telas"]:
        b64 = t.pop("print", None)
        if b64:
            destino.mkdir(exist_ok=True)
            (destino / f"{t['id']}.png").write_bytes(base64.b64decode(b64))
