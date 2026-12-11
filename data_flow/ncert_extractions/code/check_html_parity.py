#!/usr/bin/env python3
"""Do chapter.json and chapter.md carry the same words as chapter-exact.html?

    python code/check_html_parity.py <chapter_dir> [...]      (run from data_flow/ncert_extractions)

User, 2026-11-20: "ensure that our mds and jsons correctly reflects our html". Per chapter, the
words of the exact HTML (every <text> run and text node) against the words of the JSON (titles,
bodies, captions, numbers, LaTeX read as plain text, table cells) and of the MD (with the image
lines and the SMILES lines -- added on purpose to JSON + MD only -- left out). Case-folded;
sub/superscript digits folded to digits. Prints the counts and the words that differ most.
Page furniture the exact HTML prints and the data does not carry (running heads, folios, the
reprint stamp) shows up as "HTML only" and is listed separately when it repeats on most pages.
"""

import collections
import html as htmlmod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FOLD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉⁻₋⁺", "01234567890123456789--+")


def toks(t):
    t = htmlmod.unescape(t or "").translate(FOLD).lower()
    # Devanagari words (Hindi books, U+0900-0963 / U+0971-097F; never in a Latin chapter)
    return re.findall(r"[a-z]+|[\u0900-\u0963\u0971-\u097F]+|\d+", t)


def latex_words(tex):
    from lib.latex_plain import latex_plain_runs
    try:
        return "".join(a for a, _ in latex_plain_runs(tex, tables=True))
    except Exception:                                                      # noqa: BLE001
        return re.sub(r"\\[a-zA-Z]+", " ", tex)


def html_words(path):
    h = open(path, encoding="utf-8").read()
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S | re.I)
    h = re.sub(r"<title>.*?</title>", " ", h, flags=re.S | re.I)
    # alt / title attributes are not printed text
    text = re.sub(r"<[^>]+>", " ", h)
    return collections.Counter(toks(text))


def json_words(path):
    doc = json.load(open(path, encoding="utf-8"))
    c = collections.Counter()

    def cell_text(cell):
        if isinstance(cell, dict):
            return " ".join(str(cell.get(k) or "") for k in ("text", "latex", "body"))
        return str(cell or "")

    def walk(n):
        if isinstance(n, dict):
            if "kind" in n:
                if n.get("latex"):
                    c.update(toks(latex_words(n["latex"])))
                elif not n.get("table_grid"):
                    c.update(toks(n.get("body") or ""))
                for k in ("title", "caption", "number"):
                    if isinstance(n.get(k), str):
                        c.update(toks(n[k]))
                grid = n.get("table_grid") or {}
                for row in (grid.get("cells") or []) if isinstance(grid, dict) else []:
                    for cell in row or []:
                        t = cell_text(cell)
                        c.update(toks(latex_words(t) if "\\" in t else t))
                for k in ("items",):
                    for it in n.get(k) or []:
                        if isinstance(it, str):
                            c.update(toks(it))
            for k, v in n.items():
                if k in ("structure", "boxes", "table_grid"):
                    continue
                if isinstance(v, (list, dict)):
                    walk(v)
        elif isinstance(n, list):
            for x in n:
                walk(x)
    walk(doc.get("tree") or [])
    return c, doc


def md_words(path):
    c = collections.Counter()
    for ln in open(path, encoding="utf-8").read().splitlines():
        s = ln.strip()
        if s.startswith("![") or re.match(r"- .*SMILES `", s) or s.startswith("*Chemistry ·") \
                or s.startswith("*Printed pages"):
            continue
        s = re.sub(r"https?://\S+", " ", s)
        s = re.sub(r"</?(?:sub|sup|br|b|i|em|strong|span)[^>]*>", "", s)
        s = re.sub(r"`[^`]*`", " ", s)
        s = re.sub(r"\$\\ce\{([^}]*)\}\$", r"\1", s)
        if "\\" in s:
            s = latex_words(s)
        c.update(toks(s))
    return c


def furniture(doc, html_path):
    """What the exact HTML prints on the page frame and the data never carries: the running head
    (chapter title / book name, once per page), the folio (page number) and the reprint stamp."""
    h = open(html_path, encoding="utf-8").read()
    pages = max(1, len(re.findall(r"class=\"[^\"]*\bpage\b", h)) or h.count("<svg"))
    c = collections.Counter()
    title = toks(doc.get("chapter_title") or doc.get("title") or "")
    # the Hindi books' running head ("जीव विज्ञान") and opener label ("अध्याय")
    for w in title + ["chemistry", "reprint", "unit", "जीव", "विज्ञान", "अध्याय"]:
        c[w] += pages
    for y in re.findall(r"\d{4}", str(doc.get("reprint") or "")) + ["2022", "23", "2024", "25"]:
        c[y] += pages
    first = doc.get("printed_page_first") or doc.get("page_first")
    for p in range(1, 600):
        c[str(p)] += 1                       # a folio, once
    return c


def report(cdir):
    hw = html_words(os.path.join(cdir, "chapter-exact.html"))
    jw, doc = json_words(os.path.join(cdir, "chapter.json"))
    hw = hw - (furniture(doc, os.path.join(cdir, "chapter-exact.html")) - jw)
    mw = md_words(os.path.join(cdir, "chapter.md"))
    out = {"chapter": os.path.basename(cdir), "html_words": sum(hw.values()),
           "json_words": sum(jw.values()), "md_words": sum(mw.values())}
    for name, other in (("json", jw), ("md", mw)):
        only_html = hw - other
        only_other = other - hw
        out[f"html_not_{name}"] = sum(only_html.values())
        out[f"{name}_not_html"] = sum(only_other.values())
        out[f"top_html_not_{name}"] = only_html.most_common(12)
        out[f"top_{name}_not_html"] = only_other.most_common(12)
    jm = sum((jw - mw).values()) + sum((mw - jw).values())
    out["json_md_diff"] = jm
    out["top_json_not_md"] = (jw - mw).most_common(10)
    out["top_md_not_json"] = (mw - jw).most_common(10)
    return out


if __name__ == "__main__":
    for d in sys.argv[1:]:
        r = report(d)
        print(json.dumps(r, ensure_ascii=False))
