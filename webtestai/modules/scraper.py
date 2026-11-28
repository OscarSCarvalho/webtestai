"""
Módulo 1 — Scraper de Elementos Web
Usa Playwright com avaliação JavaScript para detectar TODOS os elementos interativos,
incluindo componentes customizados de frameworks modernos (React, Vue, Angular, Next.js),
divs clicáveis, itens de navbar, menus, tabs, modais e qualquer elemento com cursor:pointer.
"""

import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.models import WebElement, PageScrapeResult, Priority, ElementType
from core import logger
from config.settings import MAX_ELEMENTS_PER_TYPE, HEADLESS, PAGE_TIMEOUT, DEFAULT_BROWSER, SCRAPE_IDLE_WAIT


# ── JavaScript de extração completa ──────────────────────────────────────────
#
# Executado diretamente no contexto do browser após renderização completa.
# Detecta qualquer elemento interativo independente do tag HTML.

_JS_EXTRACT = """
() => {
    const INTERACTIVE_TAGS = new Set(['a', 'button', 'input', 'select', 'textarea', 'details', 'summary', 'label']);
    const INTERACTIVE_ROLES = new Set([
        'button', 'link', 'menuitem', 'menuitemcheckbox', 'menuitemradio',
        'tab', 'option', 'checkbox', 'radio', 'switch', 'combobox',
        'listbox', 'spinbutton', 'slider', 'searchbox', 'textbox',
        'treeitem', 'row', 'gridcell', 'columnheader', 'rowheader'
    ]);

    function getCssSelector(el) {
        if (el.id) return '#' + el.id;
        const testId = el.getAttribute('data-testid');
        if (testId) return '[data-testid="' + testId + '"]';
        const ariaLabel = el.getAttribute('aria-label');
        if (ariaLabel && ariaLabel.length < 60) return '[aria-label="' + ariaLabel + '"]';
        // name vem antes de classes: input[name="email"] é muito mais específico que input.form-control
        const name = el.getAttribute('name');
        if (name) return el.tagName.toLowerCase() + '[name="' + name + '"]';
        const classes = Array.from(el.classList).filter(c =>
            !c.match(/^(js-|ng-|v-|_[a-z0-9]{6}|ember|svelte-|css-|sc-)/)
        ).slice(0, 2);
        if (classes.length) return el.tagName.toLowerCase() + '.' + classes.join('.');
        return el.tagName.toLowerCase();
    }

    function getXPath(el) {
        if (el.id) return "//*[@id='" + el.id + "']";
        const testId = el.getAttribute('data-testid');
        if (testId) return "//*[@data-testid='" + testId + "']";
        const ariaLabel = el.getAttribute('aria-label');
        if (ariaLabel && ariaLabel.length < 50) return "//*[@aria-label='" + ariaLabel.replace(/'/g, "\\'") + "']";
        const name = el.getAttribute('name');
        if (name) return '//' + el.tagName.toLowerCase() + "[@name='" + name + "']";
        const text = (el.innerText || el.textContent || '').trim();
        if (text && text.length > 0 && text.length < 50) {
            const safe = text.replace(/'/g, "\\'");
            return '//' + el.tagName.toLowerCase() + "[normalize-space()='" + safe + "']";
        }
        return '//' + el.tagName.toLowerCase();
    }

    function getContext(el) {
        return {
            inNav:     !!el.closest('nav, [role="navigation"], .navbar, .nav-bar, .navigation, .main-nav, .site-nav, .top-nav, header ul, .menu-primary, .primary-menu, .nav-list'),
            inHeader:  !!el.closest('header, [role="banner"], .site-header, .page-header, .top-header'),
            inFooter:  !!el.closest('footer, [role="contentinfo"], .site-footer, .page-footer'),
            inSidebar: !!el.closest('aside, [role="complementary"], .sidebar, .side-nav, .lateral'),
            inMenu:    !!el.closest('[role="menu"], [role="menubar"], .dropdown-menu, .submenu, .sub-menu'),
            inForm:    !!el.closest('form'),
            inDialog:  !!el.closest('[role="dialog"], dialog'),
        };
    }

    function isInteractive(el) {
        const tn = el.tagName;
        if (!tn || tn === 'BODY' || tn === 'HTML' || tn === 'HEAD' || tn === 'SCRIPT' || tn === 'STYLE') return false;
        if (el.closest('script, style, noscript, template')) return false;

        const tag  = tn.toLowerCase();
        const role = (el.getAttribute('role') || '').toLowerCase();

        if (INTERACTIVE_TAGS.has(tag)) return true;
        if (role && INTERACTIVE_ROLES.has(role)) return true;
        if (el.hasAttribute('onclick')) return true;
        if (el.hasAttribute('ng-click') || el.hasAttribute('@click') || el.hasAttribute('v-on:click')) return true;
        if (el.hasAttribute('data-action') || el.hasAttribute('data-toggle') || el.hasAttribute('data-bs-toggle')) return true;

        const tabindex = el.getAttribute('tabindex');
        if (tabindex !== null && tabindex !== '-1') return true;

        try {
            const style = window.getComputedStyle(el);
            if (style.cursor === 'pointer') {
                const text  = (el.innerText || '').trim();
                const label = el.getAttribute('aria-label');
                if ((text && text.length > 0 && text.length < 120) || label) return true;
            }
        } catch(e) {}

        return false;
    }

    function isVisible(el) {
        try {
            const rect  = el.getBoundingClientRect();
            const style = window.getComputedStyle(el);
            return (
                rect.width  > 0 &&
                rect.height > 0 &&
                style.visibility !== 'hidden' &&
                style.display    !== 'none'   &&
                parseFloat(style.opacity) > 0
            );
        } catch(e) { return true; }
    }

    function getElementType(tag, role, context) {
        if (tag === 'a' || role === 'link')                                return 'link';
        if (tag === 'button' || role === 'button')                         return 'button';
        if (tag === 'input')                                               return 'input';
        if (tag === 'select' || role === 'combobox' || role === 'listbox') return 'select';
        if (tag === 'textarea')                                            return 'textarea';
        if (tag === 'form')                                                return 'form';
        if (role === 'tab')                                                return 'tab';
        if (role === 'checkbox')                                           return 'checkbox';
        if (role === 'radio')                                              return 'radio';
        if (role === 'switch')                                             return 'switch';
        if (role === 'menuitem' || role === 'menuitemcheckbox' || role === 'menuitemradio') return 'menu_item';
        if (context.inMenu)    return 'menu_item';
        if (context.inNav || context.inHeader) return 'nav_item';
        if (context.inFooter)  return 'link';
        return 'interactive';
    }

    // Antes quase tudo era 'high' e a ordenação não servia para nada.
    // Agora: formulário e ação = high | navegação = medium | rodapé e resto = low
    function getPriority(elementType, context) {
        if (context.inFooter) return 'low';
        if (context.inForm) return 'high';
        if (['input', 'select', 'textarea', 'tab', 'checkbox', 'radio', 'switch'].includes(elementType)) return 'high';
        if (elementType === 'button') return 'high';
        if (context.inNav || context.inMenu || elementType === 'nav_item' || elementType === 'menu_item') return 'medium';
        if (elementType === 'link') return 'medium';
        return 'low';
    }

    function getLabel(el) {
        try {
            if (el.labels && el.labels.length) return el.labels[0].innerText.trim().substring(0, 60) || null;
            const lb = el.getAttribute('aria-labelledby');
            if (lb) {
                const ref = document.getElementById(lb.split(' ')[0]);
                if (ref) return ref.innerText.trim().substring(0, 60) || null;
            }
            const wrap = el.closest('label');
            if (wrap) return wrap.innerText.trim().substring(0, 60) || null;
        } catch(e) {}
        return null;
    }

    const FORMS = Array.from(document.querySelectorAll('form'));
    function getFormId(el) {
        const f = el.closest('form');
        if (!f) return null;
        return 'F' + (FORMS.indexOf(f) + 1);
    }

    function isSubmit(el, tag) {
        const t = (el.getAttribute('type') || '').toLowerCase();
        if (tag === 'input' && (t === 'submit' || t === 'image')) return true;
        if (tag === 'button' && el.closest('form') && (t === '' || t === 'submit')) return true;
        return false;
    }

    const results   = [];
    const seenKeys  = new Set();
    const allEls    = document.querySelectorAll('*');

    allEls.forEach(el => {
        if (!isInteractive(el)) return;
        // Invisível (menu mobile escondido, modal fechado...) sai ANTES da deduplicação,
        // senão a cópia escondida pode "roubar" o lugar da visível
        if (!isVisible(el)) return;

        const tag      = el.tagName.toLowerCase();
        const id       = el.id || null;
        const testId   = el.getAttribute('data-testid') || null;
        const ariaLbl  = el.getAttribute('aria-label')  || null;
        const rawText  = (el.innerText || el.textContent || '').trim().substring(0, 80);
        const role     = el.getAttribute('role') || null;

        // <label> já é representado pelo campo dele; não manda duplicado para a IA
        if (tag === 'label' && el.control) return;

        const key = tag + '|' + (id || '') + '|' + (testId || '') + '|' + (el.getAttribute('name') || '') + '|' + (getFormId(el) || '') + '|' + (ariaLbl || rawText).substring(0, 30);
        if (seenKeys.has(key)) return;
        seenKeys.add(key);

        const context     = getContext(el);
        const roleNorm    = (role || '').toLowerCase();
        const elementType = getElementType(tag, roleNorm, context);
        const visible     = isVisible(el);

        results.push({
            tag:           tag,
            role:          role,
            element_type:  elementType,
            text:          rawText || null,
            id:            id,
            name:          el.getAttribute('name')        || null,
            placeholder:   el.getAttribute('placeholder') || null,
            href:          (tag === 'a' ? el.getAttribute('href') : null),
            aria_label:    ariaLbl,
            data_testid:   testId,
            css_selector:  getCssSelector(el),
            xpath:         getXPath(el),
            has_onclick:   el.hasAttribute('onclick') || el.hasAttribute('ng-click') || el.hasAttribute('@click'),
            target:        el.getAttribute('target') || null,
            opens_new_tab: el.getAttribute('target') === '_blank',
            is_visible:    visible,
            is_enabled:    !el.disabled,
            in_nav:        context.inNav,
            in_header:     context.inHeader,
            in_footer:     context.inFooter,
            in_sidebar:    context.inSidebar,
            in_menu:       context.inMenu,
            in_form:       context.inForm,
            in_dialog:     context.inDialog,
            form_id:       getFormId(el),
            label:         getLabel(el),
            is_submit:     isSubmit(el, tag),
            priority:      getPriority(elementType, context),
            // tipo real do campo — essencial para IA escolher a keyword correta
            input_type:    (tag === 'input' ? (el.getAttribute('type') || 'text').toLowerCase()
                           : tag === 'select'   ? 'select'
                           : tag === 'textarea' ? 'textarea'
                           : null),
            // opções do <select> nativo para IA gerar Select Options By com valores reais
            options:       (tag === 'select'
                           ? Array.from(el.options).slice(0, 10).map(o => o.text.trim()).filter(t => t && t.length > 0)
                           : null),
        });
    });

    return results;
}
"""

PRIORITY_ORDER = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}


def _goto(page, url: str) -> None:
    """Carrega a página tolerando sites que nunca ficam 'networkidle'."""
    from playwright.sync_api import TimeoutError as PWTimeout
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT * 1000)
    except Exception as exc:
        logger.warning(f"Falha ao carregar {url}: {str(exc)[:100]}. Continuando com o que carregou.")
    # Aguarda frameworks JS (React/Vue/Angular) hidratarem
    try:
        # Sites como Amazon nunca ficam "networkidle" (anúncios, rastreamento, vídeo).
        # Antes esperava 8s por página; agora no máximo SCRAPE_IDLE_WAIT (padrão 3s).
        page.wait_for_load_state("networkidle", timeout=SCRAPE_IDLE_WAIT * 1000)
    except PWTimeout:
        pass
    page.wait_for_timeout(700)


def _do_login(page, login: dict) -> dict:
    """
    Faz login automático: acha o campo de senha visível, o campo de usuário
    do mesmo formulário e envia com Enter. Retorna os locators usados
    (para o .robot repetir o mesmo login).
    Campos opcionais no escopo: usuario_campo, senha_campo, botao_entrar.
    """
    user_sel = login.get("usuario_campo")
    pass_sel = login.get("senha_campo")

    if not pass_sel:
        pwd = page.locator("input[type=password]:visible").first
        pass_sel = pwd.evaluate(
            "el => el.id ? '#' + el.id : (el.name ? `input[name=\"${el.name}\"]` : 'input[type=password]')"
        )
    if not user_sel:
        user_sel = page.locator(pass_sel).first.evaluate("""el => {
            const scope = el.closest('form') || document;
            const cands = Array.from(scope.querySelectorAll(
                'input[type=email], input[type=text], input:not([type])'
            )).filter(i => i.offsetParent !== null);
            const u = cands[0];
            if (!u) return null;
            return u.id ? '#' + u.id : (u.name ? `input[name="${u.name}"]` : null);
        }""")
    if not user_sel:
        raise RuntimeError("Não achei o campo de usuário no login. Informe 'usuario_campo' no escopo.yaml")

    page.locator(user_sel).first.fill(str(login.get("usuario", "")))
    page.locator(pass_sel).first.fill(str(login.get("senha", "")))
    if login.get("botao_entrar"):
        page.locator(login["botao_entrar"]).first.click()
    else:
        page.locator(pass_sel).first.press("Enter")
    try:
        page.wait_for_load_state("networkidle", timeout=SCRAPE_IDLE_WAIT * 1000)
    except Exception:
        pass
    page.wait_for_timeout(700)

    logger.success(f"Login realizado → {page.url}")
    return {"usuario": f"css={user_sel}", "senha": f"css={pass_sel}",
            "botao": login.get("botao_entrar")}


def scrape(
    url: str,
    browser_name: Optional[str] = None,
    headless: Optional[bool] = None,
    extra_pages: Optional[list] = None,
    login: Optional[dict] = None,
) -> PageScrapeResult:
    """
    Abre o browser e captura os elementos VISÍVEIS de cada página do escopo.
    - url:         página inicial
    - extra_pages: outras URLs a mapear (ex: /dashboard, /cadastro)
    - login:       {usuario, senha, url?} — se informado, loga antes de mapear as páginas internas
    """
    from playwright.sync_api import sync_playwright

    _browser  = browser_name or DEFAULT_BROWSER
    _headless = headless if headless is not None else HEADLESS

    logger.step(1, "Abrindo browser e mapeando páginas do escopo")
    logger.info(f"Browser: {_browser} | headless={_headless}")

    pages_raw: list = []          # [(url, title, [raw elements])]
    login_info: dict = {}

    with sync_playwright() as p:
        browser = getattr(p, _browser).launch(headless=_headless)
        page    = browser.new_page(viewport={"width": 1366, "height": 768})

        def capture(target_url: str):
            _goto(page, target_url)
            try:
                raw = page.evaluate(_JS_EXTRACT)
            except Exception as exc:
                logger.warning(f"Extração JS falhou ({exc}), usando fallback HTML")
                raw = _fallback_html_extract(page)
            pages_raw.append((page.url, page.title(), raw))
            logger.success(f"Página mapeada: {page.title() or page.url}  ({len(raw)} elementos brutos)")

        # 1) Página inicial (ou página de login) — sempre capturada ANTES do login
        login_url = (login or {}).get("url") or url
        capture(login_url if login else url)

        # 2) Login (opcional)
        if login and login.get("usuario"):
            try:
                login_info = _do_login(page, login)
                login_info["url"] = login_url
                capture(page.url)      # página que abre depois do login
            except Exception as exc:
                logger.warning(f"Login automático falhou ({str(exc)[:120]}). "
                               "Preencha usuario_campo / senha_campo no escopo.yaml. Seguindo sem login.")

        # 3) Páginas extras do escopo
        for extra in extra_pages or []:
            capture(extra)

        browser.close()

    # ── Conversão para WebElement ─────────────────────────────────────────────
    logger.step(2, "Filtrando e classificando elementos")

    elements: list[WebElement] = []
    hidden = 0
    seen_global: set = set()

    for page_idx, (page_url, _title, raw_list) in enumerate(pages_raw, start=1):
        type_counts: dict[str, int] = {}
        for raw in raw_list:
            # Elemento invisível (menu mobile escondido, modal fechado...) só confunde a IA
            if not raw.get("is_visible", True):
                hidden += 1
                continue

            el_type = raw.get("element_type", "interactive")
            count = type_counts.get(el_type, 0)
            if count >= MAX_ELEMENTS_PER_TYPE:
                continue

            # Navbar/rodapé repetem em todas as páginas — manda só uma vez
            if raw.get("in_nav") or raw.get("in_footer"):
                gkey = (raw.get("tag"), raw.get("text"), raw.get("href"))
                if gkey in seen_global:
                    continue
                seen_global.add(gkey)

            type_counts[el_type] = count + 1
            form_id = raw.get("form_id")
            elements.append(WebElement(
                tag           = raw.get("tag", ""),
                element_type  = el_type,
                text          = raw.get("text"),
                id            = raw.get("id"),
                name          = raw.get("name"),
                placeholder   = raw.get("placeholder"),
                href          = raw.get("href"),
                aria_label    = raw.get("aria_label"),
                css_selector  = raw.get("css_selector", ""),
                xpath         = raw.get("xpath", ""),
                priority      = raw.get("priority", Priority.MEDIUM),
                role          = raw.get("role"),
                data_testid   = raw.get("data_testid"),
                is_visible    = True,
                is_enabled    = raw.get("is_enabled", True),
                opens_new_tab = raw.get("opens_new_tab", False),
                has_js_event  = raw.get("has_onclick", False),
                in_nav        = raw.get("in_nav", False),
                in_header     = raw.get("in_header", False),
                in_footer     = raw.get("in_footer", False),
                input_type    = raw.get("input_type"),
                options       = raw.get("options") or None,
                label         = raw.get("label"),
                in_form       = raw.get("in_form", False),
                # form_id só é único dentro da página → prefixa com o nº da página
                form_id       = f"P{page_idx}{form_id}" if form_id else None,
                in_menu       = raw.get("in_menu", False),
                in_dialog     = raw.get("in_dialog", False),
                is_submit     = raw.get("is_submit", False),
                page          = page_url,
            ))

    # Ordena por prioridade (mantendo a ordem da página dentro de cada nível)
    elements.sort(key=lambda e: PRIORITY_ORDER.get(e.priority, 3))
    for i, e in enumerate(elements, start=1):
        e.uid = f"E{i}"

    first_url, first_title, _ = pages_raw[0]
    result = PageScrapeResult(
        url=first_url if not login else url,
        title=first_title,
        elements=elements,
        pages=[{"url": u, "title": t} for u, t, _ in pages_raw],
        login=login_info,
    )

    forms = len({e.form_id for e in elements if e.form_id})
    logger.success(
        f"{len(elements)} elementos visíveis em {len(pages_raw)} página(s) | "
        f"{forms} formulário(s) (invisíveis já descartados)"
    )
    logger.divider()
    for e in result.high_priority[:20]:
        logger.element_row(e.priority, e.element_type, e.best_locator(), e.label or e.placeholder or e.text or "")

    return result


# ── Fallback HTML (BeautifulSoup) usado apenas se JS falhar ──────────────────

def _fallback_html_extract(page) -> list:
    """Extração via BeautifulSoup como fallback se o evaluate JS falhar."""
    from bs4 import BeautifulSoup

    html = page.content()
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "meta", "head"]):
        tag.decompose()

    TARGETS = [
        ("input",    "input"),
        ("button",   "button"),
        ("a",        "link"),
        ("select",   "select"),
        ("textarea", "textarea"),
        ("form",     "form"),
    ]

    results = []
    seen    = set()

    for selector, el_type in TARGETS:
        for el in soup.find_all(selector)[:MAX_ELEMENTS_PER_TYPE]:
            text_raw = el.get_text(separator=" ", strip=True)
            xp_key   = f"{el.name}|{el.get('id','')}|{text_raw[:20]}"
            if xp_key in seen:
                continue
            seen.add(xp_key)

            id_val   = el.get("id") or None
            testid   = el.get("data-testid") or None
            name_val = el.get("name") or None

            if id_val:
                css_sel = f"#{id_val}"
                xpath   = f"//*[@id='{id_val}']"
            elif testid:
                css_sel = f"[data-testid='{testid}']"
                xpath   = f"//*[@data-testid='{testid}']"
            elif name_val:
                css_sel = f"{el.name}[name='{name_val}']"
                xpath   = f"//{el.name}[@name='{name_val}']"
            else:
                txt_safe = (text_raw[:40]).replace("'", "\\'") if text_raw else ""
                xpath    = f"//{el.name}[normalize-space()='{txt_safe}']" if txt_safe else f"//{el.name}"
                css_sel  = el.name

            in_nav    = bool(el.find_parent("nav"))
            in_header = bool(el.find_parent("header"))
            in_footer = bool(el.find_parent("footer"))

            priority = "high"
            if el_type in ("input", "button", "select", "textarea", "form"):
                priority = "high"
            elif el_type == "link" and el.get("href"):
                priority = "high"

            results.append({
                "tag":          el.name,
                "role":         el.get("role"),
                "element_type": el_type,
                "text":         text_raw[:80] if text_raw else None,
                "id":           id_val,
                "name":         name_val,
                "placeholder":  el.get("placeholder"),
                "href":         el.get("href"),
                "aria_label":   el.get("aria-label"),
                "data_testid":  testid,
                "css_selector": css_sel,
                "xpath":        xpath,
                "has_onclick":  bool(el.get("onclick")),
                "opens_new_tab": el.get("target") == "_blank",
                "is_visible":   True,
                "is_enabled":   not el.get("disabled"),
                "in_nav":       in_nav,
                "in_header":    in_header,
                "in_footer":    in_footer,
                "in_menu":      False,
                "in_form":      bool(el.find_parent("form")),
                "priority":     priority,
            })

    return results
