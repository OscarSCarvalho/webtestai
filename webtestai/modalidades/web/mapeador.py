"""
Mapeador da modalidade Web (antigo modules/scraper.py, Fase 1: só mudou de lugar)
Usa Playwright com avaliação JavaScript para detectar TODOS os elementos interativos,
incluindo componentes customizados de frameworks modernos (React, Vue, Angular, Next.js),
divs clicáveis, itens de navbar, menus, tabs, modais e qualquer elemento com cursor:pointer.
"""

import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pasta webtestai/
from core.models import WebElement, PageScrapeResult, Priority, ElementType
from core import logger
from config.settings import MAX_ELEMENTS_PER_TYPE, HEADLESS, PAGE_TIMEOUT, DEFAULT_BROWSER, SCRAPE_IDLE_WAIT, BLOQUEAR_ANUNCIOS, AD_HOSTS


# ── JavaScript de extração completa ──────────────────────────────────────────
#
# Executado diretamente no contexto do browser após renderização completa.
# Detecta qualquer elemento interativo independente do tag HTML.

_JS_EXTRACT = r"""
(opts) => {
    opts = opts || {};
    // Gatilhos que mostram conteúdo escondido ao clicar (abas, combos, multiselect)
    const TRIGGER_Q = '[role="tab"], [data-toggle="tab"], [data-bs-toggle="tab"], .nav-tabs a, ' +
                      '[role="combobox"], [aria-haspopup="listbox"], .select2-selection, ' +
                      '[class*="multiselect"], [class*="MultiSelect"], ' +
                      // menus dropdown (ex: menu do usuário do OrangeHRM, que só é criado após o clique)
                      '[class*="dropdown-toggle"], [class*="dropdown-tab"], [class*="dropdown-trigger"], ' +
                      '[data-toggle="dropdown"], [data-bs-toggle="dropdown"], ' +
                      '[aria-haspopup="true"], [aria-haspopup="menu"]';

    // <label> NÃO entra: é rótulo, não alvo. O texto dele vai no campo "label" do input.
    const INTERACTIVE_TAGS = new Set(['a', 'button', 'input', 'select', 'textarea', 'details', 'summary']);
    const INTERACTIVE_ROLES = new Set([
        'button', 'link', 'menuitem', 'menuitemcheckbox', 'menuitemradio',
        'tab', 'option', 'checkbox', 'radio', 'switch', 'combobox',
        'listbox', 'spinbutton', 'slider', 'searchbox', 'textbox',
        'treeitem', 'row', 'gridcell', 'columnheader', 'rowheader'
    ]);

    // Seletor CSS ÚNICO na página: testa candidatos estáveis e fica com o primeiro
    // que encontra exatamente 1 elemento. Se nenhum servir, monta o caminho na árvore.
    function cssEsc(v) { return String(v).replace(/\\/g, '\\\\').replace(/"/g, '\\"'); }
    function isUnique(sel, el) {
        try { const r = document.querySelectorAll(sel); return r.length === 1 && r[0] === el; }
        catch (e) { return false; }
    }
    function getCssSelector(el) {
        const tag = el.tagName.toLowerCase();
        const type = (el.getAttribute('type') || '').toLowerCase();
        const cands = [];
        if (el.id) cands.push('#' + CSS.escape(el.id));
        for (const a of ['data-testid', 'data-test', 'data-cy', 'data-qa'])
            if (el.getAttribute(a)) cands.push(`[${a}="${cssEsc(el.getAttribute(a))}"]`);
        const name = el.getAttribute('name');
        const value = el.getAttribute('value');
        if (name && value && (type === 'radio' || type === 'checkbox'))
            cands.push(`${tag}[name="${cssEsc(name)}"][value="${cssEsc(value)}"]`);
        if (name) cands.push(`${tag}[name="${cssEsc(name)}"]`);
        for (const a of ['placeholder', 'ng-model', 'formcontrolname', 'v-model', 'aria-label', 'title', 'alt'])
            if (el.getAttribute(a)) cands.push(`${tag}[${a}="${cssEsc(el.getAttribute(a))}"]`);
        if (value && (type === 'radio' || type === 'checkbox' || type === 'submit' || type === 'button'))
            cands.push(`${tag}[type="${type}"][value="${cssEsc(value)}"]`);
        if (type && !['text', 'hidden'].includes(type)) cands.push(`${tag}[type="${type}"]`);
        if (tag === 'a' && el.getAttribute('href') && el.getAttribute('href').length < 120)
            cands.push(`a[href="${cssEsc(el.getAttribute('href'))}"]`);
        const classes = Array.from(el.classList).filter(c =>
            !c.match(/^(js-|ng-|v-|_[a-z0-9]{6}|ember|svelte-|css-|sc-)/)).slice(0, 3);
        if (classes.length) cands.push(tag + '.' + classes.map(c => CSS.escape(c)).join('.'));
        for (const c of cands) if (isUnique(c, el)) return { css: c, kind: 'attr' };
        // Caminho na árvore (sempre único, mas quebra se o layout mudar)
        const parts = [];
        let cur = el;
        while (cur && cur.nodeType === 1 && cur !== document.body) {
            if (cur.id) { parts.unshift('#' + CSS.escape(cur.id)); break; }
            const t = cur.tagName.toLowerCase();
            const sibs = Array.from(cur.parentElement ? cur.parentElement.children : []).filter(x => x.tagName === cur.tagName);
            parts.unshift(sibs.length > 1 ? `${t}:nth-of-type(${sibs.indexOf(cur) + 1})` : t);
            cur = cur.parentElement;
        }
        return { css: parts.join(' > '), kind: 'path' };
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

        if (tag === 'label') return false;
        if (INTERACTIVE_TAGS.has(tag)) return true;
        // Gatilho de aba/combo/multiselect: clicável mesmo sem texto, tabindex ou onclick
        // (ex: caixa de idiomas do demo.automationtesting.in é um <div> "vazio")
        try { if (el.matches(TRIGGER_Q) && !el.closest('select')) return true; } catch(e) {}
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

    // Texto que descreve o campo. Muitos sites (Angular, Bootstrap) não ligam o
    // <label> ao <input>, então procura também ao lado e no grupo do formulário.
    function getLabel(el) {
        const clean = t => (t || '').replace(/\s+/g, ' ').replace(/\*/g, '').trim().substring(0, 60) || null;
        try {
            if (el.labels && el.labels.length) return clean(el.labels[0].innerText);
            const lb = el.getAttribute('aria-labelledby');
            if (lb) { const ref = document.getElementById(lb.split(' ')[0]); if (ref) return clean(ref.innerText); }
            const wrap = el.closest('label');
            if (wrap) return clean(wrap.innerText);
            const type = (el.getAttribute('type') || '').toLowerCase();
            if (type === 'checkbox' || type === 'radio') {
                const nxt = el.nextElementSibling;
                if (nxt && nxt.tagName === 'LABEL') return clean(nxt.innerText);
                if (el.nextSibling && el.nextSibling.nodeType === 3 && el.nextSibling.textContent.trim())
                    return clean(el.nextSibling.textContent);
            }
            const group = el.closest('.form-group, .form-row, .field, .mb-3, .row');
            if (group) {
                const l = group.querySelector('label, .control-label, .form-label');
                if (l && !l.contains(el)) return clean(l.innerText);
            }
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

    // Item de submenu escondido (abre passando o mouse): devolve o elemento que abre o menu
    function submenuTrigger(el) {
        const menu = el.closest('.dropdown-menu, [role="menu"], .submenu, .sub-menu, nav ul ul, .navbar ul ul, .menu ul');
        if (!menu || !menu.parentElement) return null;
        const host = menu.parentElement;
        const trig = Array.from(host.children).find(c => c !== menu && !c.contains(menu) && isVisible(c));
        if (trig) return trig.matches('a, button, [role="button"], [role="menuitem"]') ? trig
                         : (trig.querySelector('a, button') || trig);
        return isVisible(host) ? host : null;
    }

    // Modo "selector": devolve o seletor único de um elemento (usado para iframes)
    if (opts.mode === 'selector') return getCssSelector(opts.el).css;

    // Modo "triggers": elementos que, ao clicar, mostram conteúdo escondido
    // (abas, combos customizados tipo select2, listas de seleção múltipla)
    if (opts.mode === 'triggers') {
        const realLink = el => el.tagName === 'A' && el.getAttribute('href') &&
            !/^(#|javascript:)/i.test(el.getAttribute('href').trim());
        const out = [];
        document.querySelectorAll(TRIGGER_Q).forEach(el => {
            if (!isVisible(el) || realLink(el)) return;
            if (['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName) && el.getAttribute('role') !== 'combobox') return;
            const c = getCssSelector(el).css;
            if (!out.includes(c)) out.push(c);
        });
        return out.slice(0, 15);
    }

    const results   = [];
    const seenKeys  = new Set();
    const allEls    = document.querySelectorAll('*');

    allEls.forEach(el => {
        if (!isInteractive(el)) return;
        // Invisível (menu mobile escondido, modal fechado...) sai ANTES da deduplicação,
        // senão a cópia escondida pode "roubar" o lugar da visível.
        // EXCEÇÃO: item de submenu que abre passando o mouse (ex: SwitchTo > Windows).
        let trigger = null;
        if (!isVisible(el)) {
            const t = el.tagName.toLowerCase();
            if (!(t === 'a' || t === 'button' || (el.getAttribute('role') || '').startsWith('menuitem'))) return;
            if (!(el.textContent || '').trim()) return;
            trigger = submenuTrigger(el);
            if (!trigger) return;
        }

        const tag      = el.tagName.toLowerCase();
        const id       = el.id || null;
        const testId   = el.getAttribute('data-testid') || null;
        const ariaLbl  = el.getAttribute('aria-label')  || null;
        const rawText  = (el.innerText || el.textContent || '').trim().substring(0, 80);
        const role     = el.getAttribute('role') || null;

        if (tag === 'label') return;
        // Contêiner que só embrulha um link/botão com o mesmo texto (li > a "English"): fica o de dentro
        if (tag !== 'a' && tag !== 'button') {
            const inner = el.querySelector('a, button');
            if (inner && (inner.textContent || '').trim() === rawText) return;
        }
        // Lista/menu que só agrupa opções (a IA usa as opções, não a lista)
        if (['listbox', 'menu', 'tree'].includes((role || '').toLowerCase()) &&
            el.querySelector('[role="option"], [role="menuitem"], [role="treeitem"], li')) return;

        // Chave = seletor único. Antes era tag+texto, e campos sem texto e sem id
        // (Sobrenome, E-mail, Telefone...) eram descartados como "duplicados".
        const sel = getCssSelector(el);
        if (seenKeys.has(sel.css)) return;
        seenKeys.add(sel.css);

        const context     = getContext(el);
        const roleNorm    = (role || '').toLowerCase();
        const elementType = getElementType(tag, roleNorm, context);
        const visible     = isVisible(el);

        results.push({
            tag:           tag,
            role:          role,
            element_type:  elementType,
            text:          (tag === 'select' ? null : (rawText || null)),
            // Texto escondido por CSS dentro do elemento (ex: contador oculto ao lado de "Email"):
            // o :text-is do Playwright compara o texto inteiro e não acharia o elemento
            texto_oculto:  !!rawText && tag !== 'select' &&
                           ((el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase() !==
                            (el.innerText || '').replace(/\s+/g, ' ').trim().toLowerCase()),
            id:            id,
            name:          el.getAttribute('name')        || null,
            placeholder:   el.getAttribute('placeholder') || null,
            href:          (tag === 'a' ? el.getAttribute('href') : null),
            aria_label:    ariaLbl,
            data_testid:   testId,
            css_selector:  sel.css,
            css_kind:      sel.kind,
            xpath:         getXPath(el),
            has_onclick:   el.hasAttribute('onclick') || el.hasAttribute('ng-click') || el.hasAttribute('@click'),
            target:        el.getAttribute('target') || null,
            opens_new_tab: el.getAttribute('target') === '_blank',
            is_visible:    visible,
            abre_com_css:  trigger ? getCssSelector(trigger).css : null,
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
                           ? Array.from(el.options).slice(0, 200).map(o => o.text.trim()).filter(t => t && t.length > 0)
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
    # Espera o login TERMINAR (campo de senha sumir), não um tempo fixo: sistemas como o
    # OrangeHRM demoram vários segundos e o mapeamento capturava a própria tela de login.
    try:
        page.locator(pass_sel).first.wait_for(state="hidden", timeout=max(PAGE_TIMEOUT, 20) * 1000)
    except Exception:
        raise RuntimeError("a tela de login não sumiu após entrar (usuário/senha errados, captcha ou site lento)")
    try:
        page.wait_for_load_state("networkidle", timeout=SCRAPE_IDLE_WAIT * 1000)
    except Exception:
        pass
    page.wait_for_timeout(700)

    logger.success(f"Login realizado → {page.url}")
    return {"usuario": f"css={user_sel}", "senha": f"css={pass_sel}",
            "botao": login.get("botao_entrar")}


def _expand_hidden(page, base_raw: list) -> list:
    """
    Clica em abas, combos customizados (select2) e listas de seleção múltipla e
    captura o que aparece. Cada item novo ganha abre_com = seletor do gatilho e
    abre_modo = "clique" (o .robot clica no gatilho antes de usar o item).
    """
    try:
        triggers = page.evaluate(_JS_EXTRACT, {"mode": "triggers"})
    except Exception:
        return []
    key = lambda r: (r.get("frame"), r.get("css_selector"))
    seen = {key(r) for r in base_raw}
    found = []
    start_url = page.url
    for trig in triggers:
        try:
            page.locator(f"css={trig}").first.click(timeout=2000)
            page.wait_for_timeout(400)
            if page.url.split("#")[0] != start_url.split("#")[0]:     # navegou: volta e ignora
                _goto(page, start_url)
                continue
            for r in page.evaluate(_JS_EXTRACT) + _scrape_frames(page, quiet=True):
                if key(r) in seen or not r.get("is_visible", True) or r.get("abre_com_css"):
                    continue
                seen.add(key(r))
                r["abre_com_css"], r["abre_modo"], r["abre_com_frame"] = trig, "clique", None
                found.append(r)
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)
        except Exception:
            continue
    if found:
        logger.info(f"Itens que aparecem após clique (abas/listas): {len(found)}")
    return found


def _scrape_frames(page, quiet: bool = False) -> list:
    """Mapeia elementos dentro de iframes visíveis (até 5). Locator vira 'iframe >>> campo'."""
    found = []
    for frame in page.frames[1:6]:
        try:
            fe = frame.frame_element()
            if not fe.is_visible():
                continue
            chain, f = [], frame
            while f.parent_frame is not None:                 # iframe dentro de iframe
                el = f.frame_element()
                chain.insert(0, "css=" + f.parent_frame.evaluate(_JS_EXTRACT, {"mode": "selector", "el": el}))
                f = f.parent_frame
            prefix = " >>> ".join(chain)
            for r in frame.evaluate(_JS_EXTRACT):
                r["frame"] = prefix
                if r.get("abre_com_css"):          # submenu (hover) dentro do próprio iframe
                    r["abre_com_frame"] = prefix
                found.append(r)
        except Exception:
            continue
    if found and not quiet:
        logger.info(f"Elementos dentro de iframes: {len(found)}")
    return found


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

        if BLOQUEAR_ANUNCIOS:
            from urllib.parse import urlparse as _up
            blocked = {"n": 0}

            def _block_ads(route):
                host = _up(route.request.url).hostname or ""
                if any(host == h or host.endswith("." + h) for h in AD_HOSTS):
                    blocked["n"] += 1
                    return route.abort()
                return route.continue_()

            page.route("**/*", _block_ads)

        def capture(target_url: str):
            _goto(page, target_url)
            try:
                raw = page.evaluate(_JS_EXTRACT)
            except Exception as exc:
                logger.warning(f"Extração JS falhou ({exc}), usando fallback HTML")
                raw = _fallback_html_extract(page)
            raw += _scrape_frames(page)          # iframes no estado INICIAL da página
            raw += _expand_hidden(page, raw)     # depois abas/combos (e iframes que eles mostram)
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

        if BLOQUEAR_ANUNCIOS and blocked["n"]:
            logger.info(f"Anúncios bloqueados no mapeamento: {blocked['n']} requisição(ões)")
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
            if not raw.get("is_visible", True) and not raw.get("abre_com_css"):
                hidden += 1
                continue
            # submenu escondido que repete um item visível (menu mobile, por ex.) não interessa
            if raw.get("abre_com_css") and not raw.get("is_visible", True) and any(
                r is not raw and r.get("is_visible", True) and not r.get("abre_com_css")
                and r.get("text") == raw.get("text") and r.get("href") == raw.get("href")
                for r in raw_list
            ):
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
                texto_oculto  = raw.get("texto_oculto", False),
                id            = raw.get("id"),
                name          = raw.get("name"),
                placeholder   = raw.get("placeholder"),
                href          = raw.get("href"),
                aria_label    = raw.get("aria_label"),
                css_selector  = raw.get("css_selector", ""),
                css_kind      = raw.get("css_kind", "attr"),
                xpath         = raw.get("xpath", ""),
                priority      = raw.get("priority", Priority.MEDIUM),
                role          = raw.get("role"),
                data_testid   = raw.get("data_testid"),
                is_visible    = not raw.get("abre_com_css"),   # item de submenu/aba/lista = escondido no início
                abre_com      = raw.get("abre_com_css"),   # trocado pelo uid do gatilho logo abaixo
                abre_modo     = raw.get("abre_modo", "hover"),
                frame         = raw.get("frame"),
                abre_com_frame= raw.get("abre_com_frame"),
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
    # liga cada item de submenu ao uid do elemento que abre o menu (mesma página)
    for e in elements:
        if e.abre_com:
            trig = next((t for t in elements if t.page == e.page and t.css_selector == e.abre_com
                         and t.frame == e.abre_com_frame), None)
            e.abre_com = trig.uid if trig else None
            if not trig:
                e.is_visible = False
    elements = [e for e in elements if e.is_visible or e.abre_com]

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
