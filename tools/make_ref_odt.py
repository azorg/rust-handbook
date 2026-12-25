#!/usr/bin/env python3
"""Build a styled Pandoc reference ODT for the Rust reference."""
import copy
import os
import zipfile
from lxml import etree

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "reference.odt")
OUT = os.path.join(BASE, "rust-ref.odt")

NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
}
PREFIX = {v: k for k, v in NS.items()}


def qn(name):
    prefix, local = name.split(":", 1)
    return "{%s}%s" % (NS[prefix], local)


def set_attrs(el, mapping):
    for key, val in mapping.items():
        el.set(qn(key), str(val))


def child(el, tag):
    for c in el:
        if c.tag == qn(tag):
            return c
    return etree.SubElement(el, qn(tag))


def get_or_create_style(styles, name, family, parent=None, display=None, extra=None):
    for st in styles.findall(qn("style:style")):
        if st.get(qn("style:name")) == name:
            return st
    attrs = {
        qn("style:name"): name,
        qn("style:family"): family,
    }
    if parent:
        attrs[qn("style:parent-style-name")] = parent
    if display:
        attrs[qn("style:display-name")] = display
    if extra:
        attrs.update({qn(k): str(v) for k, v in extra.items()})
    st = etree.SubElement(styles, qn("style:style"), attrs)
    return st


def clear_children(el, tag=None):
    for c in list(el):
        if tag is None or c.tag == qn(tag):
            el.remove(c)


def add_font_faces(root):
    decls = root.find(qn("office:font-face-decls"))
    if decls is None:
        decls = etree.Element(qn("office:font-face-decls"))
        root.insert(0, decls)
    existing = {f.get(qn("style:name")) for f in decls.findall(qn("style:font-face"))}
    for name, family, pitch in [
        ("DejaVu Sans", "'DejaVu Sans'", "variable"),
        ("JetBrains Mono", "'JetBrains Mono'", "fixed"),
    ]:
        if name not in existing:
            f = etree.SubElement(decls, qn("style:font-face"))
            set_attrs(f, {
                "style:name": name,
                "svg:font-family": family,
                "style:font-family-generic": "swiss" if pitch == "variable" else "modern",
                "style:font-pitch": pitch,
            })


def set_text_props(style, **kw):
    tp = child(style, "style:text-properties")
    set_attrs(tp, kw)
    return tp


def set_para_props(style, **kw):
    pp = child(style, "style:paragraph-properties")
    set_attrs(pp, kw)
    return pp


def main():
    with zipfile.ZipFile(SRC) as z:
        parts = {n: z.read(n) for n in z.namelist()}

    parser = etree.XMLParser(remove_blank_text=False)
    root = etree.fromstring(parts["styles.xml"], parser)

    add_font_faces(root)

    # ---------- page layout ----------
    for pl in root.findall(".//" + qn("style:page-layout")):
        props = child(pl, "style:page-layout-properties")
        set_attrs(props, {
            "fo:page-width": "210mm",
            "fo:page-height": "297mm",
            "fo:margin-top": "20mm",
            "fo:margin-bottom": "18mm",
            "fo:margin-left": "18mm",
            "fo:margin-right": "18mm",
            "style:num-format": "1",
            "style:print-orientation": "portrait",
        })
        fs = pl.find(qn("style:footer-style"))
        if fs is not None:
            hf = child(fs, "style:header-footer-properties")
            set_attrs(hf, {
                "style:min-height": "0.35cm",
                "fo:margin-top": "0.15cm",
                "fo:margin-bottom": "0mm",
            })

    # ---------- footer ----------
    for mp in root.findall(".//" + qn("style:master-page")):
        footer = mp.find(qn("style:footer"))
        if footer is None:
            footer = etree.SubElement(mp, qn("style:footer"))
        clear_children(footer)
        p = etree.SubElement(footer, qn("text:p"), {qn("text:style-name"): "MP1"})
        p.text = "Rust: краткий справочник"
        tab = etree.SubElement(p, qn("text:tab"))
        tab.tail = "Стр. "
        pn = etree.SubElement(p, qn("text:page-number"), {qn("text:select-page"): "current"})
        pn.text = "1"

    styles = root.find(qn("office:styles"))
    if styles is None:
        styles = etree.SubElement(root, qn("office:styles"))

    # ---------- base styles ----------
    standard = get_or_create_style(styles, "Standard", "paragraph")
    set_text_props(standard,
                   **{"style:font-name": "DejaVu Sans",
                      "style:font-name-asian": "DejaVu Sans",
                      "style:font-name-complex": "DejaVu Sans",
                      "fo:font-size": "9.5pt",
                      "fo:color": "#292524",
                      "fo:language": "ru", "fo:country": "RU"})
    set_para_props(standard,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0cm",
                      "fo:line-height": "118%", "fo:orphans": "2", "fo:widows": "2",
                      "fo:text-align": "left"})

    body = get_or_create_style(styles, "Text_20_body", "paragraph", parent="Standard")
    set_para_props(body,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.14cm",
                      "fo:line-height": "118%", "fo:orphans": "2", "fo:widows": "2"})

    firstp = get_or_create_style(styles, "First_20_paragraph", "paragraph", parent="Text_20_body")
    set_para_props(firstp, **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.14cm"})

    heading = get_or_create_style(styles, "Heading", "paragraph", parent="Standard")
    set_text_props(heading,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "12pt", "fo:font-weight": "bold",
                      "fo:color": "#1c1917"})
    set_para_props(heading,
                   **{"fo:margin-top": "0.35cm", "fo:margin-bottom": "0.15cm",
                      "fo:keep-with-next": "always", "fo:line-height": "115%"})

    h1 = get_or_create_style(styles, "Heading_20_1", "paragraph", parent="Heading",
                             extra={"style:next-style-name": "Text_20_body",
                                    "style:default-outline-level": "1"})
    set_text_props(h1,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "17pt", "fo:font-weight": "bold",
                      "fo:color": "#1c1917"})
    set_para_props(h1,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.34cm",
                      "fo:padding-bottom": "0.14cm", "fo:padding-top": "0cm",
                      "fo:border-bottom": "1.5pt solid #c2410c",
                      "fo:break-before": "page",
                      "fo:keep-with-next": "always",
                      "fo:line-height": "112%"})

    h1first = get_or_create_style(styles, "Heading_20_1_First", "paragraph", parent="Heading_20_1",
                                  extra={"style:next-style-name": "Text_20_body",
                                         "style:default-outline-level": "1"})
    set_para_props(h1first,
                   **{"fo:break-before": "auto", "fo:margin-top": "0.45cm",
                      "fo:margin-bottom": "0.34cm"})

    h2 = get_or_create_style(styles, "Heading_20_2", "paragraph", parent="Heading",
                             extra={"style:next-style-name": "Text_20_body",
                                    "style:default-outline-level": "2"})
    set_text_props(h2,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "11.5pt", "fo:font-weight": "bold",
                      "fo:font-style": "normal", "fo:color": "#9a3412"})
    set_para_props(h2,
                   **{"fo:margin-top": "0.38cm", "fo:margin-bottom": "0.12cm",
                      "fo:keep-with-next": "always", "fo:line-height": "115%"})

    h3 = get_or_create_style(styles, "Heading_20_3", "paragraph", parent="Heading",
                             extra={"style:default-outline-level": "3"})
    set_text_props(h3,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "10.5pt", "fo:font-weight": "bold",
                      "fo:color": "#1c1917"})
    set_para_props(h3, **{"fo:margin-top": "0.3cm", "fo:margin-bottom": "0.1cm"})

    # ---------- cover ----------
    title = get_or_create_style(styles, "Title", "paragraph", parent="Standard")
    set_text_props(title,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "28pt", "fo:font-weight": "bold",
                      "fo:color": "#1c1917"})
    set_para_props(title,
                   **{"fo:margin-top": "0.9cm", "fo:margin-bottom": "0.35cm",
                      "fo:margin-left": "0cm", "fo:padding-left": "0.45cm",
                      "fo:border-left": "4pt solid #c2410c",
                      "fo:line-height": "104%", "fo:keep-with-next": "always"})

    banner = get_or_create_style(styles, "CoverBanner", "paragraph", parent="Standard")
    set_text_props(banner,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "8.5pt", "fo:font-weight": "bold",
                      "fo:color": "#fb923c", "fo:letter-spacing": "0.18em"})
    set_para_props(banner,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.55cm",
                      "fo:padding-top": "0.32cm", "fo:padding-bottom": "0.32cm",
                      "fo:padding-left": "0.45cm", "fo:padding-right": "0.45cm",
                      "fo:background-color": "#1c1917", "fo:line-height": "110%"})

    subtitle = get_or_create_style(styles, "Subtitle", "paragraph", parent="Standard")
    set_text_props(subtitle,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "13.5pt", "fo:font-weight": "normal",
                      "fo:font-style": "normal", "fo:color": "#57534e"})
    set_para_props(subtitle,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.2cm",
                      "fo:margin-left": "0.5cm", "fo:line-height": "122%"})

    author = get_or_create_style(styles, "Author", "paragraph", parent="Standard")
    set_text_props(author,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "9pt", "fo:font-weight": "normal",
                      "fo:color": "#78716c"})
    set_para_props(author,
                   **{"fo:text-align": "left", "fo:margin-top": "1.35cm",
                      "fo:margin-bottom": "0.12cm", "fo:margin-left": "0.5cm"})

    date = get_or_create_style(styles, "Date", "paragraph", parent="Standard")
    set_text_props(date,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "9pt", "fo:font-weight": "bold",
                      "fo:color": "#c2410c"})
    set_para_props(date,
                   **{"fo:text-align": "left", "fo:margin-top": "0cm",
                      "fo:margin-bottom": "0cm", "fo:margin-left": "0.5cm",
                      "fo:break-after": "page"})

    # ---------- intro ----------
    intro = get_or_create_style(styles, "Intro", "paragraph", parent="Standard")
    set_text_props(intro,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "8.8pt", "fo:color": "#57534e"})
    set_para_props(intro,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0.32cm",
                      "fo:padding-top": "0.22cm", "fo:padding-bottom": "0.22cm",
                      "fo:padding-left": "0.35cm", "fo:padding-right": "0.3cm",
                      "fo:border-left": "2.5pt solid #c2410c",
                      "fo:background-color": "#faf6f1",
                      "fo:line-height": "125%",
                      "fo:break-before": "page", "fo:keep-with-next": "always"})

    # ---------- code ----------
    def code_props(st, **para_extra):
        set_text_props(st,
                       **{"style:font-name": "JetBrains Mono",
                          "style:font-name-asian": "JetBrains Mono",
                          "style:font-name-complex": "JetBrains Mono",
                          "fo:font-size": "8pt",
                          "fo:color": "#292524",
                          "fo:font-weight": "normal"})
        base = {
            "fo:margin-top": "0cm", "fo:margin-bottom": "0cm",
            "fo:margin-left": "0cm", "fo:margin-right": "0cm",
            "fo:padding-left": "0.32cm", "fo:padding-right": "0.25cm",
            "fo:border-left": "2.5pt solid #c2410c",
            "fo:border-right": "0.5pt solid #eadfd3",
            "fo:background-color": "#fbf8f4",
            "fo:line-height": "108%",
            "fo:keep-together": "always",
        }
        base.update(para_extra)
        set_para_props(st, **base)

    pre = get_or_create_style(styles, "Preformatted_20_Text", "paragraph", parent="Standard")
    code_props(pre)

    sf = get_or_create_style(styles, "CodeFirst", "paragraph", parent="Preformatted_20_Text")
    code_props(sf,
               **{"fo:border-top": "0.5pt solid #eadfd3",
                  "fo:padding-top": "0.2cm",
                  "fo:margin-top": "0.2cm",
                  "fo:keep-with-next": "always"})
    sm = get_or_create_style(styles, "CodeMid", "paragraph", parent="Preformatted_20_Text")
    code_props(sm, **{"fo:keep-with-next": "always"})
    sl = get_or_create_style(styles, "CodeLast", "paragraph", parent="Preformatted_20_Text")
    code_props(sl,
               **{"fo:border-bottom": "0.5pt solid #eadfd3",
                  "fo:padding-bottom": "0.2cm",
                  "fo:margin-bottom": "0.25cm"})
    ss = get_or_create_style(styles, "CodeSingle", "paragraph", parent="Preformatted_20_Text")
    code_props(ss,
               **{"fo:border-top": "0.5pt solid #eadfd3",
                  "fo:border-bottom": "0.5pt solid #eadfd3",
                  "fo:padding-top": "0.2cm",
                  "fo:padding-bottom": "0.2cm",
                  "fo:margin-top": "0.2cm",
                  "fo:margin-bottom": "0.25cm"})

    source = get_or_create_style(styles, "Source_Text", "text")
    set_text_props(source,
                   **{"style:font-name": "JetBrains Mono",
                      "style:font-name-asian": "JetBrains Mono",
                      "style:font-name-complex": "JetBrains Mono",
                      "fo:font-size": "8.2pt",
                      "fo:color": "#7c2d12",
                      "fo:background-color": "#f5efe7",
                      "fo:font-weight": "normal"})
    tele = get_or_create_style(styles, "Teletype", "text")
    set_text_props(tele,
                   **{"style:font-name": "JetBrains Mono",
                      "style:font-name-asian": "JetBrains Mono",
                      "style:font-name-complex": "JetBrains Mono",
                      "fo:font-size": "8.2pt",
                      "fo:color": "#7c2d12"})

    strong = get_or_create_style(styles, "Strong_20_Emphasis", "text")
    set_text_props(strong, **{"fo:font-weight": "bold", "fo:color": "#1c1917"})
    em = get_or_create_style(styles, "Emphasis", "text")
    set_text_props(em, **{"fo:font-style": "italic"})

    link = get_or_create_style(styles, "Internet_20_link", "text")
    set_text_props(link,
                   **{"fo:color": "#9a3412",
                      "style:text-underline-style": "none"})

    # syntax token colours
    tokens = {
        "KeywordTok": ("#9a3412", "bold", "normal"),
        "ControlFlowTok": ("#9a3412", "bold", "normal"),
        "DataTypeTok": ("#7e22ce", "normal", "normal"),
        "DecValTok": ("#1d4ed8", "normal", "normal"),
        "BaseNTok": ("#1d4ed8", "normal", "normal"),
        "FloatTok": ("#1d4ed8", "normal", "normal"),
        "StringTok": ("#15803d", "normal", "normal"),
        "CharTok": ("#15803d", "normal", "normal"),
        "SpecialStringTok": ("#15803d", "normal", "normal"),
        "VerbatimStringTok": ("#15803d", "normal", "normal"),
        "CommentTok": ("#78716c", "normal", "italic"),
        "CommentVarTok": ("#78716c", "normal", "italic"),
        "DocumentationTok": ("#78716c", "normal", "italic"),
        "OperatorTok": ("#44403c", "normal", "normal"),
        "PreprocessorTok": ("#b45309", "normal", "normal"),
        "AttributeTok": ("#0f766e", "normal", "normal"),
        "BuiltInTok": ("#9a3412", "normal", "normal"),
        "FunctionTok": ("#0f766e", "normal", "normal"),
        "ImportTok": ("#9a3412", "normal", "normal"),
        "ConstantTok": ("#1d4ed8", "normal", "normal"),
        "NormalTok": ("#292524", "normal", "normal"),
        "OtherTok": ("#292524", "normal", "normal"),
        "ErrorTok": ("#b91c1c", "bold", "normal"),
    }
    for name, (color, weight, style) in tokens.items():
        ts = get_or_create_style(styles, name, "text")
        tp = set_text_props(ts, **{"fo:color": color, "fo:font-weight": weight,
                                   "fo:font-style": style,
                                   "style:font-name": "JetBrains Mono",
                                   "fo:font-size": "8pt"})
        for c in list(ts):
            if c.tag != qn("style:text-properties"):
                ts.remove(c)

    # ---------- tables ----------
    tc = get_or_create_style(styles, "Table_20_Contents", "paragraph", parent="Standard")
    set_text_props(tc, **{"style:font-name": "DejaVu Sans", "fo:font-size": "8.25pt",
                          "fo:color": "#292524"})
    set_para_props(tc,
                   **{"fo:margin-top": "0cm", "fo:margin-bottom": "0cm",
                      "fo:margin-left": "0cm", "fo:margin-right": "0cm",
                      "fo:line-height": "114%", "fo:text-align": "left"})
    th = get_or_create_style(styles, "Table_20_Heading", "paragraph", parent="Table_20_Contents")
    set_text_props(th, **{"style:font-name": "DejaVu Sans", "fo:font-size": "8.25pt",
                          "fo:font-weight": "bold", "fo:color": "#7c2d12"})
    set_para_props(th, **{"fo:margin-top": "0cm", "fo:margin-bottom": "0cm",
                          "fo:text-align": "left"})

    # ---------- TOC ----------
    ch = get_or_create_style(styles, "Contents_20_Heading", "paragraph", parent="Standard")
    set_text_props(ch,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "21pt", "fo:font-weight": "bold",
                      "fo:color": "#1c1917"})
    set_para_props(ch,
                   **{"fo:margin-top": "0.2cm", "fo:margin-bottom": "0.65cm",
                      "fo:padding-bottom": "0.28cm",
                      "fo:border-bottom": "1.5pt solid #c2410c",
                      "fo:keep-with-next": "always"})
    c1 = get_or_create_style(styles, "Contents_20_1", "paragraph", parent="Standard")
    set_text_props(c1,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "10.5pt", "fo:color": "#292524"})
    set_para_props(c1,
                   **{"fo:margin-top": "0.08cm", "fo:margin-bottom": "0.08cm",
                      "fo:padding-top": "0.08cm", "fo:padding-bottom": "0.1cm",
                      "fo:border-bottom": "0.5pt solid #f1ece7",
                      "fo:line-height": "125%"})
    c2 = get_or_create_style(styles, "Contents_20_2", "paragraph", parent="Contents_20_1")
    set_text_props(c2, **{"fo:font-size": "9.5pt", "fo:color": "#57534e"})

    # ---------- footer paragraph ----------
    mp1 = get_or_create_style(styles, "MP1", "paragraph", parent="Footer")
    set_text_props(mp1,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "7.5pt", "fo:color": "#a8a29e"})
    pp = set_para_props(mp1,
                        **{"fo:text-align": "left",
                           "fo:margin-top": "0cm", "fo:margin-bottom": "0cm",
                           "fo:padding-top": "0.12cm",
                           "fo:border-top": "0.5pt solid #e7e5e4",
                           "fo:line-height": "110%"})
    clear_children(pp, "style:tab-stops")
    tabs = etree.SubElement(pp, qn("style:tab-stops"))
    ts = etree.SubElement(tabs, qn("style:tab-stop"))
    set_attrs(ts, {"style:position": "17.4cm", "style:type": "right"})

    # footer base style
    footer_style = get_or_create_style(styles, "Footer", "paragraph", parent="Standard")
    set_text_props(footer_style,
                   **{"style:font-name": "DejaVu Sans",
                      "fo:font-size": "7.5pt", "fo:color": "#a8a29e"})

    # ---------- write ----------
    parts["styles.xml"] = etree.tostring(root, xml_declaration=True,
                                          encoding="UTF-8", standalone=True)

    with zipfile.ZipFile(OUT, "w") as z:
        z.writestr("mimetype", parts.pop("mimetype"), compress_type=zipfile.ZIP_STORED)
        for name, data in parts.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
