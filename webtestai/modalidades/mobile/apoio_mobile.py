"""
Apoio dos testes Mobile gerados em pytest (copiado para a pasta do teste pelo Web Testaí).

  app = App(driver, LOC)          LOC = {"M3": ("accessibility_id", "View cart"), ...}
  app.tocar("M3"); app.preencher("M7", "texto"); app.verificar_texto("Products")

Cada ação espera o elemento aparecer e, se ele não estiver na tela, rola para achar.
"""
import os
import time

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, WebDriverException
from selenium.webdriver.support.ui import WebDriverWait

BY = {"accessibility_id": AppiumBy.ACCESSIBILITY_ID, "id": AppiumBy.ID, "xpath": AppiumBy.XPATH}
ESPERA = 10
PACOTES_SISTEMA = ("android", "com.android.permissioncontroller", "com.google.android.permissioncontroller")
AVISO = "|".join(f'//*[@package="{p}"]//android.widget.Button' for p in PACOTES_SISTEMA)


def xq(s: str) -> str:
    s = str(s)
    if '"' not in s:
        return f'"{s}"'
    if "'" not in s:
        return f"'{s}'"
    return "concat(" + ", '\"', ".join(f'"{p}"' for p in s.split('"')) + ")"


def xpath_texto(texto: str) -> str:
    """Elemento com o texto. Texto curto ('1', 'OK') tem de ser exato: 'contém 1' acharia '$ 19.99'."""
    if len(str(texto).strip()) <= 3:
        return f"//*[@text={xq(texto)} or @content-desc={xq(texto)}]"
    return f"//*[contains(@text, {xq(texto)}) or contains(@content-desc, {xq(texto)})]"


class App:
    def __init__(self, driver, loc: dict, pausa_ms: int = 0):
        self.d = driver
        self.loc = loc
        self.pausa = pausa_ms / 1000

    # ── básico ──
    def _por(self, uid_ou_loc):
        by, valor = self.loc[uid_ou_loc] if isinstance(uid_ou_loc, str) else uid_ou_loc
        return BY[by], valor

    def _pausa(self):
        if self.pausa:
            time.sleep(self.pausa)

    def _visivel(self, by, valor, espera: float):
        try:
            return WebDriverWait(self.d, espera, poll_frequency=0.4).until(
                lambda d: next((e for e in d.find_elements(by, valor) if self._ainda_na_tela(e)), False))
        except TimeoutException:
            return None

    def rolar(self, para_baixo: bool = True):
        tam = self.d.get_window_size()
        x, y1, y2 = tam["width"] // 2, int(tam["height"] * 0.70), int(tam["height"] * 0.35)
        self.d.swipe(x, y1 if para_baixo else y2, x, y2 if para_baixo else y1, 400)

    def achar(self, alvo, espera: float = ESPERA):
        """Elemento visível; se não aparecer, rola a tela (até 6 vezes) procurando."""
        by, valor = self._por(alvo)
        el = self._visivel(by, valor, espera)
        for _ in range(6):
            if el is not None:
                return el
            self.rolar()
            el = self._visivel(by, valor, 2)
        if el is None:
            raise AssertionError(f"Elemento não encontrado na tela: {valor}")
        return el

    def fechar_avisos(self, espera: float = 2.0):
        """Aviso do Android por cima do app (compatibilidade, permissão): toca no botão positivo."""
        for _ in range(5):
            if self._visivel(AppiumBy.XPATH, AVISO, espera) is None:
                return
            botoes = self.d.find_elements(AppiumBy.ID, "android:id/button1") or \
                self.d.find_elements(AppiumBy.XPATH, AVISO)
            try:
                botoes[0].click()
            except (WebDriverException, IndexError):
                pass
            time.sleep(0.5)

    # ── ações do plano ──
    def tocar(self, uid):
        self.achar(uid).click()
        self._pausa()

    def preencher(self, uid, valor):
        el = self.achar(uid)
        el.clear()
        el.send_keys(str(valor))
        try:
            self.d.hide_keyboard()
        except WebDriverException:
            pass
        self._pausa()

    def marcar(self, uid, marcado: bool = True):
        el = self.achar(uid)
        if (el.get_attribute("checked") == "true") != marcado:
            el.click()
        self._pausa()

    def voltar(self):
        self.d.back()
        self._pausa()

    def rolar_ate(self, texto):
        self.achar((("xpath", xpath_texto(texto))))

    # ── verificações ──
    def verificar_visivel(self, uid):
        self.achar(uid)

    def verificar_texto(self, texto, espera: float = 15):
        if self._visivel(AppiumBy.XPATH, xpath_texto(texto), espera) is None:
            raise AssertionError(f"Texto não apareceu na tela: {texto}")

    def verificar_sem_texto(self, texto, espera: float = 10):
        fim = time.time() + espera
        while time.time() < fim:
            if not self.d.find_elements(AppiumBy.XPATH, xpath_texto(texto)):
                return
            time.sleep(0.5)
        raise AssertionError(f"O texto continua na tela: {texto}")

    def verificar_tela(self, marca, nome: str = "", espera: float = 15):
        by, valor = self._por(marca)
        if self._visivel(by, valor, espera) is None:
            raise AssertionError(f"A tela {nome} não abriu (não achei {valor})")

    def verificar_valor(self, uid, valor):
        el = self.achar(uid)
        atual = el.text or ""
        assert atual == str(valor), f"Esperado '{valor}', a tela mostra '{atual}'"

    def verificar_marcado(self, uid, marcado: bool = True):
        el = self.achar(uid)
        atual = el.get_attribute("checked") == "true"
        assert atual == marcado, f"Esperado {'marcado' if marcado else 'desmarcado'}"

    def na_tela(self, uid, espera: float = 1.0) -> bool:
        """O elemento já está visível (sem rolar nem falhar)."""
        by, valor = self._por(uid)
        return self._visivel(by, valor, espera) is not None

    def esperar_sumir(self, uid, espera: float = 20):
        by, valor = self._por(uid)
        fim = time.time() + espera
        while time.time() < fim:
            if not [e for e in self.d.find_elements(by, valor) if self._ainda_na_tela(e)]:
                return
            time.sleep(0.5)
        raise AssertionError(f"A tela não mudou: {valor} continua aparecendo")

    @staticmethod
    def _ainda_na_tela(el) -> bool:
        try:
            return el.is_displayed()
        except StaleElementReferenceException:     # a tela trocou entre achar e conferir: já sumiu
            return False


def abrir_driver(appium: str, caps: dict):
    from appium import webdriver
    from appium.options.common import AppiumOptions
    opcoes = AppiumOptions()
    opcoes.load_capabilities(caps)
    return webdriver.Remote(os.getenv("APPIUM_URL") or appium, options=opcoes)
