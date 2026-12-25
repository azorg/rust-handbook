#!/usr/bin/env python3
"""Post-process a Pandoc ODT: style tables, code blocks and the first page."""
import sys
import zipfile
from lxml import etree

NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
}


def qn(name):
    p, l = name.split(":", 1)
    return "{%s}%s" % (NS[p], l)


def set_attrs(el, mapping):
    for k, v in mapping.items():
        el.set(qn(k), str(v))


def get_cell_style(auto, name, parent=None):
    for st in auto.findall(qn("style:style")):
        if st.get(qn("style:name")) == name:
            return st
    attrs = {qn("style:name"): name, qn("style:family"): "table-cell"}
    if parent:
        attrs[qn("style:parent-style-name")] = parent
    return etree.SubElement(auto, qn("style:style"), attrs)


def set_cell_props(st, props):
    for c in list(st):
        if c.tag == qn("style:table-cell-properties"):
            st.remove(c)
    p = etree.SubElement(st, qn("style:table-cell-properties"))
    set_attrs(p, props)


def main(src, dst):
    with zipfile.ZipFile(src) as z:
        parts = {n: z.read(n) for n in z.namelist()}

    root = etree.fromstring(parts["content.xml"])
    auto = root.find(qn("office:automatic-styles"))
    if auto is None:
        auto = etree.SubElement(root, qn("office:automatic-styles"))
        # automatic-styles must precede body; move it just before body
        body = root.find(qn("office:body"))
        root.remove(auto)
        root.insert(list(root).index(body), auto)

    # ---------- table cell styles ----------
    common_none = {
        "fo:border-top": "none",
        "fo:border-left": "none",
        "fo:border-right": "none",
    }
    hdr = get_cell_style(auto, "TableHeaderRowCell")
    set_cell_props(hdr, {
        "fo:padding": "0.13cm",
        "fo:background-color": "#f1e7dc",
        "fo:border-bottom": "1pt solid #d6b8a0",
        "style:vertical-align": "bottom",
        **common_none,
    })
    row = get_cell_style(auto, "TableRowCell")
    set_cell_props(row, {
        "fo:padding": "0.12cm",
        "fo:border-bottom": "0.5pt solid #eee7df",
        "style:vertical-align": "top",
        **common_none,
    })
    alt = get_cell_style(auto, "TableRowCellAlt")
    set_cell_props(alt, {
        "fo:padding": "0.12cm",
        "fo:border-bottom": "0.5pt solid #eee7df",
        "fo:background-color": "#fcfaf7",
        "style:vertical-align": "top",
        **common_none,
    })

    # table styles: add breathing room
    for st in auto.findall(qn("style:style")):
        if st.get(qn("style:family")) == "table":
            tp = st.find(qn("style:table-properties"))
            if tp is None:
                tp = etree.SubElement(st, qn("style:table-properties"))
            set_attrs(tp, {
                "style:rel-width": "100%",
                "table:align": "center",
                "fo:margin-top": "0.16cm",
                "fo:margin-bottom": "0.22cm",
                "style:may-break-between-rows": "true",
            })

    body = root.find(qn("office:body")).find(qn("office:text"))

    # ---------- alternating table rows ----------
    for tbl in body.iter(qn("table:table")):
        data_idx = 0
        for tr in tbl.findall(qn("table:table-row")):
            # rows may be nested inside table:table-header-rows
            in_header = any(a.tag == qn("table:table-header-rows") for a in tr.iterancestors())
            if in_header:
                continue
            for cell in tr.findall(qn("table:table-cell")):
                if cell.get(qn("table:style-name")) == "TableRowCell" and data_idx % 2 == 1:
                    cell.set(qn("table:style-name"), "TableRowCellAlt")
            data_idx += 1
        # also rows inside header-rows may contain normal cells; ensure header style
        for hrows in tbl.findall(qn("table:table-header-rows")):
            for tr in hrows.findall(qn("table:table-row")):
                for cell in tr.findall(qn("table:table-cell")):
                    cell.set(qn("table:style-name"), "TableHeaderRowCell")

    # ---------- code blocks ----------
    children = list(body)
    groups = []
    i = 0
    while i < len(children):
        ch = children[i]
        if ch.tag == qn("text:p") and ch.get(qn("text:style-name")) == "Preformatted_20_Text":
            j = i
            while (j + 1 < len(children) and children[j + 1].tag == qn("text:p")
                   and children[j + 1].get(qn("text:style-name")) == "Preformatted_20_Text"):
                j += 1
            groups.append((i, j))
            i = j + 1
        else:
            i += 1
    for a, b in groups:
        if a == b:
            children[a].set(qn("text:style-name"), "CodeSingle")
        else:
            children[a].set(qn("text:style-name"), "CodeFirst")
            for k in range(a + 1, b):
                children[k].set(qn("text:style-name"), "CodeMid")
            children[b].set(qn("text:style-name"), "CodeLast")

    # ---------- cover banner ----------
    for idx, ch in enumerate(list(body)):
        if (ch.tag == qn("text:p")
                and ch.get(qn("text:style-name")) == "Title"):
            p = etree.Element(qn("text:p"), {qn("text:style-name"): "CoverBanner"})
            p.text = "RUST · СПРАВОЧНИК"
            body.insert(idx, p)
            break

    # ---------- intro paragraph + first heading ----------
    toc_idx = None
    for idx, ch in enumerate(children):
        if ch.tag == qn("text:table-of-content"):
            toc_idx = idx
            # set title
            for tmpl in ch.iter(qn("text:index-title-template")):
                tmpl.text = "Содержание"
            break
    if toc_idx is not None:
        for idx in range(toc_idx + 1, len(children)):
            ch = children[idx]
            if ch.tag == qn("text:p") and ch.get(qn("text:style-name")) in ("Text_20_body", "First_20_paragraph"):
                ch.set(qn("text:style-name"), "Intro")
                break
    for idx, ch in enumerate(children):
        if ch.tag == qn("text:h") and ch.get(qn("text:style-name")) == "Heading_20_1":
            ch.set(qn("text:style-name"), "Heading_20_1_First")
            break

    parts["content.xml"] = etree.tostring(root, xml_declaration=True,
                                           encoding="UTF-8", standalone=True)

    with zipfile.ZipFile(dst, "w") as z:
        z.writestr("mimetype", parts.pop("mimetype"), compress_type=zipfile.ZIP_STORED)
        for name, data in parts.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    print("wrote", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
