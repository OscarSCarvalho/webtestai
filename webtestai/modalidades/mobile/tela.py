"""
Leitura de uma tela Android (XML do UiAutomator2) sem aparelho: só texto.

  ler_tela(xml) -> {"assinatura", "titulo", "elementos": [...]}

Cada elemento sai com um localizador ÚNICO na tela, na ordem de preferência:
  accessibility_id (content-desc) > id (resource-id) > texto exato > item de lista > posição.
Elementos encobertos (menu lateral aberto por cima do catálogo, por ex.) e invisíveis ficam de fora.
"""
import re

from lxml import etree

LISTAS = ("RecyclerView", "ListView", "GridView", "ScrollView", "HorizontalScrollView", "ViewPager")
CAMPOS = ("EditText", "AutoCompleteTextView", "TextInputEditText")
MARCAVEIS = {"CheckBox": "caixa", "Switch": "chave", "SwitchCompat": "chave", "SwitchMaterial": "chave",
             "RadioButton": "opção", "ToggleButton": "chave", "CheckedTextView": "caixa"}
_BOUNDS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")
MAX_TEXTOS = 40
PACOTES_SISTEMA = ("android", "com.android.systemui", "com.android.permissioncontroller",
                   "com.google.android.permissioncontroller")


def _caixa(n) -> tuple | None:
    m = _BOUNDS.match(n.get("bounds") or "")
    if not m:
        return None
    x1, y1, x2, y2 = map(int, m.groups())
    return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None


def _classe(n) -> str:
    return (n.get("class") or n.tag or "").split(".")[-1]


def _id_curto(rid: str) -> str:
    return rid.split("/")[-1] if rid else ""


def xq(s: str) -> str:
    """Texto como literal de XPath (aceita aspas simples e duplas)."""
    if '"' not in s:
        return f'"{s}"'
    if "'" not in s:
        return f"'{s}'"
    return "concat(" + ", '\"', ".join(f'"{p}"' for p in s.split('"')) + ")"


def _ancestral(a, b) -> bool:
    """a é ancestral de b?"""
    p = b.getparent()
    while p is not None:
        if p is a:
            return True
        p = p.getparent()
    return False


def _textos_de(n, limite=2) -> list:
    out = []
    for d in n.iter():
        if d is n:
            continue
        t = (d.get("text") or "").strip() or (d.get("content-desc") or "").strip()
        if t and t not in out:
            out.append(t)
        if len(out) >= limite:
            break
    return out


def _visiveis(raiz) -> list:
    """Nós exibidos, com área, que nenhum painel desenhado depois (menu lateral, folha de baixo) encobre."""
    nos = [n for n in raiz.iter() if n.get("displayed", "true") == "true" and _caixa(n)]
    tela = max((_caixa(n) for n in nos), key=lambda c: (c[2] - c[0]) * (c[3] - c[1]), default=(0, 0, 1, 1))
    area_tela = max(1, (tela[2] - tela[0]) * (tela[3] - tela[1]))
    ordem = {n: i for i, n in enumerate(nos)}
    # painel = nó grande desenhado depois, com conteúdo próprio (clicável ou texto)
    paineis = [n for n in nos if (lambda c: (c[2] - c[0]) * (c[3] - c[1]))(_caixa(n)) >= 0.2 * area_tela
               and any(d.get("clickable") == "true" or (d.get("text") or "").strip() for d in n.iter() if d is not n)]
    def cobre(p, n) -> bool:
        x1, y1, x2, y2 = _caixa(n)
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        px1, py1, px2, py2 = _caixa(p)
        return px1 <= cx <= px2 and py1 <= cy <= py2

    # painel que encobre conteúdo desenhado antes (menu lateral, folha de baixo) é modal:
    # o resto da tela fica sob o véu escuro e um toque ali só fecha o painel
    modais = [p for p in paineis if any(ordem[n] < ordem[p] and not _ancestral(n, p) and cobre(p, n)
                                        and (n.get("clickable") == "true" or (n.get("text") or "").strip())
                                        for n in nos)]
    out = []
    for n in nos:
        if any(ordem[n] < ordem[p] and not _ancestral(n, p) and not _ancestral(p, n) for p in modais):
            continue
        out.append(n)
    return out


def _item_de_lista(n):
    """(nó da lista, nó do item) se n estiver dentro de um item de lista."""
    filho, p = n, n.getparent()
    while p is not None:
        if any(_classe(p).endswith(l) for l in LISTAS) or p.get("scrollable") == "true":
            if len([c for c in p if _caixa(c)]) > 1:     # lista com um item só não precisa de chave
                return p, filho
        filho, p = p, p.getparent()
    return None, None


def chaves_do_item(item, n) -> list:
    """Textos que identificam o item da lista (o nome do produto antes da descrição da imagem)."""
    proprio = {(n.get("content-desc") or "").strip(), (n.get("text") or "").strip()} if item is not n else set()
    irmaos = [c for c in item.getparent()] if item.getparent() is not None else [item]

    def estavel(d) -> int:
        """Em quantos itens da lista existe um nó com o mesmo id (colorIV sim; o marcador de seleção não)."""
        rid = d.get("resource-id")
        return sum(1 for i in irmaos if rid and i.xpath(f".//*[@resource-id={xq(rid)}]")) if rid else 0

    textos, descs = [], []
    for d in item.iter():
        if d is item and item is not n:
            continue
        t, ds = (d.get("text") or "").strip(), (d.get("content-desc") or "").strip()
        if t and t not in proprio and t not in [x for _, x in textos]:
            textos.append((estavel(d), t))
        if ds and ds not in proprio and ds not in [x for _, x in descs] and d is not n:
            descs.append((estavel(d), ds))
    ordenar = lambda xs: [x for _, x in sorted(xs, key=lambda p: -p[0])]   # sorted é estável: mantém a ordem
    return ordenar(textos) + ordenar(descs)


def _contar(raiz, xpath: str) -> int:
    try:
        return len(raiz.xpath(xpath))
    except etree.XPathError:
        return 0


def localizador(n, raiz) -> dict:
    """{'by': 'accessibility_id'|'id'|'xpath', 'valor': ..., 'fragil': bool} único nesta tela."""
    desc = (n.get("content-desc") or "").strip()
    rid = n.get("resource-id") or ""
    texto = (n.get("text") or "").strip()
    editavel = any(_classe(n).endswith(c) for c in CAMPOS)
    if desc and _contar(raiz, f"//*[@content-desc={xq(desc)}]") == 1:
        return {"by": "accessibility_id", "valor": desc}
    if rid and _contar(raiz, f"//*[@resource-id={xq(rid)}]") == 1:
        return {"by": "id", "valor": rid}
    classe = n.get("class") or "*"
    if texto and not editavel and _contar(raiz, f"//*[@text={xq(texto)}]") == 1:
        return {"by": "xpath", "valor": f"//{classe}[@text={xq(texto)}]"}
    # item de lista: elemento achado pelo texto do item (ex.: a imagem do produto "Sauce Labs Backpack")
    lista, item = _item_de_lista(n)
    if lista is not None:
        alvo = (f"*[@resource-id={xq(rid)}]" if rid else f"*[@content-desc={xq(desc)}]" if desc
                else f"{classe}")
        base = (f"//*[@resource-id={xq(lista.get('resource-id'))}]" if lista.get("resource-id")
                else f"//{lista.get('class')}")
        for chave in chaves_do_item(item, n):
            xp = f"{base}/*[.//*[@text={xq(chave)} or @content-desc={xq(chave)}]]"
            xp = xp if item is n else f"{xp}//{alvo}"
            if _contar(raiz, xp) == 1:
                return {"by": "xpath", "valor": xp}
    if texto and not editavel:
        xp = f"(//{classe}[@text={xq(texto)}])[1]"
        return {"by": "xpath", "valor": xp, "fragil": True}
    # último recurso: posição entre os da mesma classe (quebra se a tela mudar)
    iguais = raiz.xpath(f"//{classe}") if classe != "*" else []
    pos = next((i for i, x in enumerate(iguais, start=1) if x is n), 1)
    return {"by": "xpath", "valor": f"(//{classe})[{pos}]", "fragil": True}


def _rotulo_ligado(n, visiveis) -> str:
    """Rótulo de um campo: dica (hint) ou o texto logo acima dele (ex.: 'Username' sobre o campo)."""
    dica = (n.get("hint") or "").strip()
    if dica:
        return dica
    x1, y1, x2, _ = _caixa(n)
    melhor, dist = "", 10 ** 9
    for t in visiveis:
        if t is n or _classe(t) != "TextView" or not (t.get("text") or "").strip():
            continue
        tx1, ty1, tx2, ty2 = _caixa(t)
        if ty2 <= y1 + 5 and tx1 < x2 and tx2 > x1 and y1 - ty2 < dist and y1 - ty2 < 250:
            melhor, dist = t.get("text").strip(), y1 - ty2
    return melhor


def _tipo(n) -> str:
    c = _classe(n)
    if any(c.endswith(x) for x in CAMPOS):
        return "campo"
    for k, v in MARCAVEIS.items():
        if c.endswith(k):
            return v
    if n.get("checkable") == "true":
        return "caixa"
    if "Button" in c:
        return "botão"
    if n.get("clickable") == "true" or n.get("long-clickable") == "true":
        lista, _ = _item_de_lista(n)
        return "item" if lista is not None else ("imagem" if "Image" in c else "tocável")
    return "texto"


def assinatura(raiz, visiveis=None) -> str:
    """Identidade da tela pelo que ela TEM (ids), não pelos dados: todos os produtos abrem a mesma tela."""
    visiveis = visiveis if visiveis is not None else _visiveis(raiz)
    tela = max((_caixa(n) for n in visiveis), key=lambda c: (c[2] - c[0]) * (c[3] - c[1]), default=(0, 0, 1, 1))
    minimo = 0.004 * (tela[2] - tela[0]) * (tela[3] - tela[1])
    grandes = [n for n in visiveis if (lambda c: (c[2] - c[0]) * (c[3] - c[1]))(_caixa(n)) >= minimo]
    # ids do próprio Android (barra de navegação, de status) variam com a versão: não são a tela do app
    ids = sorted({_id_curto(n.get("resource-id")) for n in grandes
                  if n.get("resource-id") and not n.get("resource-id").startswith("android:id/")})
    if len(ids) >= 3:
        return "|".join(ids)
    textos = sorted({(n.get("text") or "").strip() for n in visiveis if (n.get("text") or "").strip()})[:15]
    return "|".join(ids + textos)


def _titulavel(t: str) -> bool:
    return len(t) > 2 and not t.replace(".", "").replace(",", "").replace("$", "").strip().isdigit()


def titulo(visiveis) -> str:
    """Título da tela: o cabeçalho declarado ou o texto marcado como título mais ALTO na tela."""
    visiveis = [n for n in visiveis if _titulavel((n.get("text") or "").strip())]
    alto = lambda n: _caixa(n)[1]
    cabecalhos = [n for n in visiveis if n.get("heading") == "true"]
    if cabecalhos:
        return min(cabecalhos, key=alto).get("text").strip()
    altura = max((_caixa(n)[3] for n in visiveis), default=1)
    no_alto = [n for n in visiveis if _classe(n) == "TextView" and n.get("clickable") != "true"
               and alto(n) < 0.25 * altura and len((n.get("text") or "").strip()) <= 40]
    if no_alto:                       # o primeiro texto do alto da tela ("My Cart", "Products", "Login")
        return min(no_alto, key=alto).get("text").strip()
    marcados = [n for n in visiveis if "title" in _id_curto(n.get("resource-id")).lower()
                or "titulo" in _id_curto(n.get("resource-id")).lower()
                or (n.get("content-desc") or "").lower() in ("title", "título", "titulo")]
    if marcados:
        return min(marcados, key=alto).get("text").strip()
    for n in visiveis:
        t = (n.get("text") or "").strip()
        if _classe(n) == "TextView" and _item_de_lista(n)[0] is None and len(t) <= 40:
            return t
    return ""


def ler_tela(xml: str, pacote: str = "") -> dict:
    """Elementos que a IA pode citar nesta tela (sem uid: o mapeador numera)."""
    raiz = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    visiveis = _visiveis(raiz)
    vis = set(visiveis)
    elementos, absorvidos = [], set()
    for n in visiveis:
        if n in absorvidos:
            continue
        if pacote and n.get("package") and n.get("package") != pacote:
            continue                                         # aviso do sistema por cima do app
        tipo = _tipo(n)
        texto = (n.get("text") or "").strip()
        desc = (n.get("content-desc") or "").strip()
        if tipo == "texto":
            if not texto or any(e["tipo"] == "texto" for e in elementos) and \
                    sum(e["tipo"] == "texto" for e in elementos) >= MAX_TEXTOS:
                continue
        if tipo != "texto" and tipo != "campo":
            # o que está dentro de um tocável vira o rótulo dele, não um alvo separado. Se o tocável já tem
            # nome próprio, um texto dentro dele é informação (o contador "1" no ícone do carrinho)
            tem_nome = bool((n.get("text") or "").strip() or (n.get("content-desc") or "").strip())
            for d in n.iter():
                if d is not n and d.get("clickable") != "true" and not (tem_nome and (d.get("text") or "").strip()):
                    absorvidos.add(d)
        if tipo == "campo":
            rotulo = _rotulo_ligado(n, visiveis) or desc or _id_curto(n.get("resource-id"))
        else:
            rotulo = texto or desc or next(iter(chaves_do_item(n, n)), "") or _id_curto(n.get("resource-id")) \
                or _classe(n)
        lista, item = _item_de_lista(n)
        el = {"tipo": tipo, "rotulo": rotulo[:80], "classe": _classe(n),
              "id": n.get("resource-id") or "", "desc": desc, "texto": texto[:120],
              "localizador": localizador(n, raiz)}
        if lista is not None and item is not None and item is not n:
            chave = next(iter(chaves_do_item(item, n)), "")
            if chave and chave != rotulo:
                el["item"] = chave[:60]                      # de qual item da lista ele é
        if tipo == "campo":
            el["senha"] = n.get("password") == "true"
            if texto and n.get("showing-hint") != "true":
                el["valor_atual"] = texto[:60]
        if tipo in ("caixa", "chave", "opção"):
            el["marcado"] = n.get("checked") == "true"
        if n.get("enabled") == "false":
            el["desabilitado"] = True
        elementos.append(el)
    return {"assinatura": assinatura(raiz, visiveis), "titulo": titulo(visiveis), "elementos": elementos,
            "pacotes": sorted({n.get("package") for n in vis if n.get("package")})}


def dialogo_do_sistema(xml: str, pacote: str) -> list:
    """Botões de um aviso do sistema por cima do app (pacote 'android', permissões etc.), o positivo primeiro."""
    raiz = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    pacotes = {n.get("package") for n in raiz.iter() if n.get("package")}
    # só janela do PRÓPRIO sistema (aviso, permissão); outro app (launcher, câmera) nunca é tocado
    if not pacote or pacote in pacotes or not pacotes or not pacotes <= set(PACOTES_SISTEMA):
        return []
    botoes = [n for n in raiz.iter() if n.get("clickable") == "true" and "Button" in _classe(n)]
    botoes.sort(key=lambda n: 0 if (n.get("resource-id") or "").endswith(("button1", "allow_button")) else 1)
    return [n.get("resource-id") or n.get("text") for n in botoes]
