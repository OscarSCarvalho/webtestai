"""Modelos de dados compartilhados entre os módulos."""

from dataclasses import dataclass, field, asdict
from typing import Optional, List
from enum import Enum


class Priority(str, Enum):
    HIGH   = "high"
    MEDIUM = "medium"
    LOW    = "low"


class ElementType(str, Enum):
    INPUT       = "input"
    BUTTON      = "button"
    LINK        = "link"
    SELECT      = "select"
    TEXTAREA    = "textarea"
    FORM        = "form"
    HEADING     = "heading"
    IMAGE       = "image"
    NAV_ITEM    = "nav_item"     # itens de navbar/menu de navegação
    MENU_ITEM   = "menu_item"    # itens de menu (role=menuitem, dropdown)
    TAB         = "tab"          # abas (role=tab)
    CHECKBOX    = "checkbox"     # checkboxes customizadas
    RADIO       = "radio"        # radio buttons customizados
    SWITCH      = "switch"       # toggles/switches
    INTERACTIVE = "interactive"  # qualquer elemento clicável customizado
    OTHER       = "other"


@dataclass
class WebElement:
    tag:           str
    element_type:  str
    text:          Optional[str] = None
    id:            Optional[str] = None
    name:          Optional[str] = None
    placeholder:   Optional[str] = None
    href:          Optional[str] = None
    aria_label:    Optional[str] = None
    css_selector:  str = ""
    xpath:         str = ""
    priority:      str = Priority.MEDIUM
    # Campos estendidos de detecção moderna
    role:          Optional[str] = None
    data_testid:   Optional[str] = None
    is_visible:    bool = True
    is_enabled:    bool = True
    opens_new_tab: bool = False
    has_js_event:  bool = False
    in_nav:        bool = False
    in_header:     bool = False
    in_footer:     bool = False
    input_type:    Optional[str] = None   # "text","email","password","checkbox","radio","select","date","file","textarea"
    options:       Optional[List[str]] = None  # opções disponíveis para <select>
    # Contexto (antes era calculado no JS e descartado aqui)
    uid:           str = ""                # ID curto e único (ex: "E12") usado pela IA no plano
    label:         Optional[str] = None    # texto do <label> associado ao campo
    in_form:       bool = False
    form_id:       Optional[str] = None    # agrupa campos e botões do mesmo formulário (ex: "F1")
    in_menu:       bool = False
    in_dialog:     bool = False
    page:          str = ""                # URL da página onde o elemento foi capturado
    is_submit:     bool = False            # botão de envio do formulário
    abre_com:      Optional[str] = None    # uid do elemento que abre o submenu/aba/lista
    abre_modo:     str = "hover"           # "hover" (passar o mouse) ou "clique"
    frame:         Optional[str] = None    # seletor do iframe onde o elemento está (ex: css=#singleframe)
    abre_com_frame: Optional[str] = None   # iframe onde fica o gatilho (None = página principal)
    css_kind:      str = "attr"            # "attr" = seletor único por atributo | "path" = caminho na árvore
    texto_oculto:  bool = False            # há texto escondido por CSS dentro (o :text-is não acharia)

    def to_dict(self) -> dict:
        return asdict(self)

    def best_locator(self) -> str:
        """Locator final; dentro de iframe vira 'css=iframe >>> locator'."""
        inner = self._locator()
        return f"{self.frame} >>> {inner}" if self.frame else inner

    def _locator(self) -> str:
        """
        Retorna o locator mais estável disponível (formato Browser Library).
        Quem escolhe o locator é o CÓDIGO, não a IA — assim ela não inventa seletor.
        O css_selector já vem do scraper testado como ÚNICO na página.
        """
        def q(v: str) -> str:
            return v.replace('"', '\\"')

        if self.id and not self.id[0].isdigit() and " " not in self.id:
            return f"id={self.id}"
        if self.css_selector and self.css_kind == "attr":
            return f"css={self.css_selector}"
        name = (self.text or "").strip()
        if name and len(name) < 60 and "\n" not in name:
            # Pelo TEXTO VISÍVEL exato (:text-is), não pelo nome de acessibilidade (role=...[name]):
            # no OrangeHRM o "Add" tinha nome de acessibilidade diferente/oculto e não era achado.
            # ">> visible=true" pula cópias escondidas do mesmo texto.
            tag = self.tag if self.tag and self.tag != "input" else "*"
            if self.texto_oculto:
                # Texto escondido dentro (ex: ui-grid: "Email" + contador oculto): procura o elemento
                # cujo FILHO tem exatamente o texto visível
                return f'css={tag}:has(> *:text-is("{q(name)}")) >> visible=true >> nth=0'
            return f'css={tag}:text-is("{q(name)}") >> visible=true >> nth=0'
        if self.css_selector:
            return f"css={self.css_selector}"
        return f"xpath=({self.xpath})[1]"

    def for_ai(self) -> dict:
        """Versão enxuta do elemento para mandar à IA (menos ruído, menos tokens)."""
        d = {
            "uid": self.uid,
            "tipo": self.input_type or self.element_type,
            "texto": (self.text or "")[:60] or None,
            "label": self.label,
            "placeholder": self.placeholder,
            "name": self.name,
            "href": self.href,
            "aria_label": self.aria_label,
            "opcoes": self.options,
            "form": self.form_id,
            "submit": self.is_submit or None,
            "nova_aba": self.opens_new_tab or None,
            "abre_com": self.abre_com,
            "iframe": (self.frame.replace("css=", "") if self.frame else None),
            "area": ("iframe" if self.frame else
                     "menu" if self.in_nav or self.in_menu else
                     "modal" if self.in_dialog else
                     "rodape" if self.in_footer else
                     "cabecalho" if self.in_header else None),
        }
        return {k: v for k, v in d.items() if v not in (None, "", [])}

    def display(self) -> str:
        parts = [f"[{self.element_type}]", self.xpath]
        if self.text:
            parts.append(f'"{self.text[:40]}"')
        if self.placeholder:
            parts.append(f"placeholder='{self.placeholder}'")
        return "  ".join(parts)


@dataclass
class PageScrapeResult:
    url:      str
    title:    str
    elements: List[WebElement] = field(default_factory=list)
    pages:    List[dict] = field(default_factory=list)   # [{"url":..., "title":...}] de cada página capturada
    login:    dict = field(default_factory=dict)         # locators de login detectados {url, usuario, senha}

    def by_uid(self, uid: str) -> Optional["WebElement"]:
        return next((e for e in self.elements if e.uid == uid), None)

    @property
    def high_priority(self) -> List[WebElement]:
        return [e for e in self.elements if e.priority == Priority.HIGH]

    @property
    def inputs(self) -> List[WebElement]:
        return [e for e in self.elements if e.element_type == ElementType.INPUT]

    @property
    def buttons(self) -> List[WebElement]:
        return [e for e in self.elements if e.element_type == ElementType.BUTTON]

    @property
    def links(self) -> List[WebElement]:
        return [e for e in self.elements if e.element_type == ElementType.LINK]

    @property
    def nav_items(self) -> List[WebElement]:
        return [e for e in self.elements if e.element_type in (ElementType.NAV_ITEM, ElementType.MENU_ITEM) or e.in_nav]

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "title": self.title,
            "pages": self.pages,
            "login": self.login,     # url e campos do login (sem senha) — usado ao trocar de framework
            "total": len(self.elements),
            "elements": [e.to_dict() for e in self.elements],
        }
