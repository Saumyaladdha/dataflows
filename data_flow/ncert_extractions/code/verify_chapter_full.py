#!/usr/bin/env python3
"""ONE verification of a built chapter: chapter.json, chapter.md and chapter-exact.html against
the PDF and against each other, as one consolidated report.

    python -X utf8 code/verify_chapter_full.py BIO11H-ch15
    python -X utf8 code/verify_chapter_full.py BIO11L-ch15 --no-render     # skip the browser print
    python -X utf8 code/verify_chapter_full.py BIO11H-ch15 --no-cdn        # skip the network
    (run from data_flow/ncert_extractions)

Read-only on data/: writes qa/verify/<id>/report.json, report.md and compare/ (page pairs).

USER, 2026-12-10 (first Hindi chapter, BIO11H-ch15): "verify that JSON, HTML and MD are fully
consistent with the PDF" -- content, element types, bold/italic/headings, every element's
position, CSS/layout, CDN links, and a JSON that carries content + formatting + placement.

PART 0 runs the checks that already exist, unchanged (their own scripts / functions):
check_chapter.check, check_words_vs_print, text_layer_residue (dry run), check_html_parity,
check_json_vs_html (print-rendered books only: it reads <text> runs), compare_render
(diff + collide) and cdn_publish.verify.

PARTS 1-7 are the checks that did not exist:
  1 TYPES     every picture the JSON stores (figure / table crop / panel / header art / QR) lies on
              a raster or vector picture region of the print; no text block is stored only as an
              image (a table kept as crop + grid -- the English pipeline's pattern -- is allowed);
              every table has a text grid that holds the printed cells; every raster / vector
              picture of the print is some JSON picture or page art.
  2 MARKS     each text node's bold/italic (marks, caption_marks, parts' marks) against the PDF's
              fonts: bold = span flag 16 or a Bold/Demi/Black/Heavy face; italic = flag 2, an
              Italic/Oblique face or a slanted text matrix (lib.hindi_layer.mark_sheared; the
              Chanakya face names are truncated so flags decide). Lone punctuation is ignored.
              Headings: per level, the printed style, and headings that print unlike their level.
  3 POSITIONS every node box (page-fraction bbox) against where its text sits in the PDF text
              layer (aligned by text): an edge off by > TOL of the page, or the text on another
              page, is reported. Figure image boxes against the picture's ink.
  4 MD        every JSON text node in chapter.md, in order, with the same ** / * marks; headings
              at depth+2 '#'; figures as images with the JSON's link and the caption; tables as
              tables. Also: chapter.md == build_chapter_json.to_markdown(chapter.json).
  5 HTML      every JSON text node in chapter-exact.html (the overlay text of a print render), in
              order, at the JSON's position, with the JSON's marks; every <img> src is a JSON
              link; no local figures/ path once published.
  6 CDN       every image URL in JSON, MD and HTML: HTTP 200 and sha256 == the recorded sha. Before
              cdn_publish, local paths are reported as the expected state.
  7 LAYOUT    compare_render's per-page diff and collide; page colours (header band, footer band,
              tinted panels, heading ink) of the print against the JSON's decor, the HTML's CSS
              and the rendered HTML.
"""

import argparse
import collections
import difflib
import hashlib
import html as _html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lib  # noqa: F401,E402 -- Hindi books: Walkman-Chanakya text layers read as Unicode
from lib import hindi_layer  # noqa: E402

TOL = 0.015                     # a box edge further than this (page fraction) from its text
HEADING_KINDS = ("section", "summary", "exercises", "chapter_title")
BOLD_FACE = re.compile(r"bold|demi|black|heavy|semibold", re.I)
ITAL_FACE = re.compile(r"italic|oblique", re.I)
FOLD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
LIG = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


# ================================================================================ text model ===

def _fold(ch):
    """The comparable form of one character: '' (dropped), or 1+ chars (ligatures, NFKD)."""
    ch = LIG.get(ch, ch).translate(FOLD)
    out = []
    for c in unicodedata.normalize("NFKD", ch):
        if c == "़":                       # nukta: the converter and the agent disagree
            continue
        if c == "ँ":                       # chandrabindu read as anusvara (and back)
            c = "ं"
        cat = unicodedata.category(c)
        if cat[0] in "LN" or (cat[0] == "M" and "ऀ" <= c <= "ॿ"):
            out.append(c.lower())
    return "".join(out)


def norm_map(text):
    """(normalised string, [index into `text` for each normalised char])."""
    s, m = [], []
    for i, ch in enumerate(text or ""):
        for c in _fold(ch):
            s.append(c)
            m.append(i)
    return "".join(s), m


def align(a, b, minblk=4):
    """[(i, j)] character pairs of a and b, from difflib blocks of >= minblk chars."""
    if not a or not b:
        return []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    out = []
    for blk in sm.get_matching_blocks():
        if blk.size >= minblk:
            out.extend((blk.a + k, blk.b + k) for k in range(blk.size))
    return out


def has_letter(s):
    return any(unicodedata.category(c)[0] in "LN" for c in s or "")


# ================================================================================ JSON model ===

def walk(nodes, depth=0, parent=None):
    for n in nodes or []:
        yield n, depth, parent
        yield from walk(n.get("children"), depth + 1, n)


def mark_arrays(text, marks):
    """Per character (bold, italic) from the JSON's marks; None when the field has no marks."""
    if marks is None:
        return None
    b = [False] * len(text)
    i = [False] * len(text)
    for mk in marks or []:
        for k in range(max(0, mk.get("from", 0)), min(len(text), mk.get("to", 0))):
            if mk.get("b"):
                b[k] = True
            if mk.get("i"):
                i[k] = True
    return list(zip(b, i))


def node_segments(n):
    """[(field, text, marks-or-None)]: the node's printed text in reading order. marks None =
    the field's bold/italic is not stored as marks (a heading: its level is its style)."""
    k = n.get("kind")
    segs = []
    if k in ("section", "summary", "exercises"):
        if n.get("number"):
            segs.append(("number", str(n["number"]), None))
        if n.get("title"):
            segs.append(("title", n["title"], n.get("title_marks")))
        return segs
    if k == "chapter_title":
        return [("body", n.get("body") or "", None)]
    if k == "figure":
        if n.get("caption"):
            segs.append(("caption", n["caption"], n.get("caption_marks") or []))
        return segs
    if k == "table":
        if n.get("caption"):
            segs.append(("caption", n["caption"], n.get("caption_marks") or []))
        for r, row in enumerate((n.get("table_grid") or {}).get("cells") or []):
            for c, cell in enumerate(row or []):
                t = cell.get("text") if isinstance(cell, dict) else cell
                if t:
                    segs.append((f"cell[{r}][{c}]", str(t), None))
        return segs
    if k == "question" and n.get("number"):
        segs.append(("number", str(n["number"]), None))
    # HINDI: a list's `body` is its items joined, and the MD/HTML print the items once; checked
    # twice, BIO11H-ch14 p005's list read 75% in the MD and 58% in the HTML. The body is skipped
    # when it is exactly the items (Devanagari lists only; other books keep the old count).
    _its = [it["body"] for it in n.get("items") or [] if isinstance(it, dict) and it.get("body")]
    _dup = (k == "list" and _its and re.search(r"[ऀ-ॿ]", n.get("body") or "")
            and norm_map(n["body"])[0] == "".join(norm_map(t)[0] for t in _its))
    if n.get("body") and not n.get("table_grid") and not _dup:
        segs.append(("body", n["body"], n.get("marks") or []))
    for j, p in enumerate(n.get("parts") or []):
        if p.get("body"):
            segs.append((f"part[{j}]", p["body"], p.get("marks") or []))
    for j, it in enumerate(n.get("items") or []):
        if isinstance(it, dict) and it.get("body"):
            segs.append((f"item[{j}]", it["body"], it.get("marks") or []))
    return segs


class NodeText:
    """A node's segments joined: normalised string + per normalised char (seg, char, b/i)."""

    def __init__(self, n):
        self.segs = node_segments(n)
        self.s, self.ref = [], []        # ref: (seg index, char index in seg text)
        self.mk = []                     # (b, i) or None
        # GROUPS aligned on their own: a table's caption prints after its cells in the PDF's
        # text order (BIO11H-ch15 Table 15.1), and an order-keeping alignment then paired the
        # caption's words with the header cells
        self.groups = []
        for si, (_f, text, marks) in enumerate(self.segs):
            if not self.groups or (n.get("kind") == "table" and si > 0
                                   and self.segs[si - 1][0] == "caption"):
                self.groups.append(len(self.s))
            arr = mark_arrays(text, marks)
            ns, m = norm_map(text)
            for c, ci in zip(ns, m):
                self.s.append(c)
                self.ref.append((si, ci))
                self.mk.append(arr[ci] if arr else None)
        self.s = "".join(self.s)
        self.groups = [(a, b) for a, b in zip(self.groups, self.groups[1:] + [len(self.s)]) if b > a]

    def align(self, S, minblk=None):
        out = []
        for a, b in self.groups:
            t = self.s[a:b]
            out.extend((a + i, j) for i, j in align(t, S, minblk or (2 if len(t) < 12 else 4)))
        return out

    def word_of(self, k):
        si, ci = self.ref[k]
        text = self.segs[si][1]
        a = text.rfind(" ", 0, ci) + 1
        b = text.find(" ", ci)
        b = len(text) if b < 0 else b
        return si, a, b


def boxes_by_page(n):
    out = collections.OrderedDict()
    for b in n.get("boxes") or []:
        if b.get("page_file") and b.get("bbox"):
            out.setdefault(b["page_file"], []).append(list(b["bbox"]))
    return out


# ================================================================================= PDF model ===

class PdfPage:
    """One PDF page's text layer as lines of characters with style, in page fractions."""

    def __init__(self, page):
        self.page = page
        W, H = page.rect.width, page.rect.height
        self.W, self.H = W, H
        d = page.get_text("rawdict")                       # Chanakya spans already Unicode
        hindi_layer.mark_sheared(page, d)                  # a slanted Tm is italic (any book)
        self.lines = []
        for blk in d.get("blocks", []):
            for ln in blk.get("lines", []):
                chars = []
                for sp in ln.get("spans", []):
                    if sp.get("alpha", 255) == 0:
                        continue
                    font = sp.get("font") or ""
                    fl = sp.get("flags", 0)
                    bold = bool(fl & 16) or bool(BOLD_FACE.search(font))
                    ital = bool(fl & 2) or bool(ITAL_FACE.search(font))
                    col = "#%06x" % (sp.get("color") or 0)
                    for c in sp.get("chars", []):
                        x0, y0, x1, y1 = c["bbox"]
                        if y0 > H - 2 or y1 < 2:                     # slug line off the page
                            continue
                        chars.append((c["c"], (x0 / W, y0 / H, x1 / W, y1 / H), bold, ital,
                                      col, sp.get("size") or 0, font))
                if any(c[0].strip() for c in chars):
                    xs = [c[1] for c in chars if c[0].strip()]
                    bb = (min(b[0] for b in xs), min(b[1] for b in xs),
                          max(b[2] for b in xs), max(b[3] for b in xs))
                    self.lines.append({"bbox": bb, "chars": chars})
        self._hindi_overprint_bold()
        for li, L in enumerate(self.lines):
            s, m = [], []
            for ci, c in enumerate(L["chars"]):
                for f in _fold(c[0]):
                    s.append(f)
                    m.append(ci)
            L["s"], L["m"] = "".join(s), m

    def _hindi_overprint_bold(self, tol=1.0):
        """HINDI PAGES: a Latin glyph drawn again within `tol` pt is fake bold. BIO11H-ch16 p006
        prints `(DCT)` bold by drawing the Bookman `DCT` five times (as the folio `210`); the
        regular face read plain, and part 2 called the JSON's bold `(DCT)` a mismatch. Pages
        without a Chanakya span are untouched."""
        if not any("Chanakya" in c[6] for L in self.lines for c in L["chars"]):
            return
        groups = collections.defaultdict(list)
        for li, L in enumerate(self.lines):
            for ci, c in enumerate(L["chars"]):
                if c[0].strip() and "Chanakya" not in c[6]:
                    groups[c[0]].append((li, ci, c[1][0] * self.W, c[1][3] * self.H))
        hit = set()
        for g in groups.values():
            for a in range(len(g)):
                for b in range(a + 1, len(g)):
                    if (g[a][0] != g[b][0] and abs(g[a][2] - g[b][2]) < tol
                            and abs(g[a][3] - g[b][3]) < tol):
                        hit.update({g[a][:2], g[b][:2]})
        for li, ci in hit:
            c = self.lines[li]["chars"][ci]
            self.lines[li]["chars"][ci] = c[:2] + (True,) + c[3:]

    def stream(self, line_ids):
        """Normalised string over the given lines + per char (line id, char id)."""
        s, ref = [], []
        for li in line_ids:
            L = self.lines[li]
            s.append(L["s"])
            ref.extend((li, ci) for ci in L["m"])
        return "".join(s), ref

    def lines_near(self, boxes, mx=0.03, my=0.04):
        out = []
        for li, L in enumerate(self.lines):
            a = L["bbox"]
            for b in boxes:
                if a[2] >= b[0] - mx and a[0] <= b[2] + mx and a[3] >= b[1] - my and a[1] <= b[3] + my:
                    out.append(li)
                    break
        return out

    def chars_in(self, bb):
        return [c for L in self.lines for c in L["chars"]
                if c[0].strip() and bb[0] <= (c[1][0] + c[1][2]) / 2 <= bb[2]
                and bb[1] <= (c[1][1] + c[1][3]) / 2 <= bb[3]]


def union(bbs):
    bbs = [b for b in bbs if b]
    if not bbs:
        return None
    return (min(b[0] for b in bbs), min(b[1] for b in bbs), max(b[2] for b in bbs),
            max(b[3] for b in bbs))


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def edge_delta(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]), abs(a[3] - b[3]))


def r4(b):
    return [round(x, 4) for x in b] if b else b


def overlap_frac(a, b):
    """Share of a's area inside b."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    ar = max(1e-9, (a[2] - a[0]) * (a[3] - a[1]))
    return ix * iy / ar


# ================================================================================ HTML model ===

def _len_mm(v, font_pt=10.0):
    v = (v or "").strip()
    m = re.match(r"(-?[\d.]+)(mm|pt|px|%)?$", v)
    if not m:
        return None
    x, u = float(m.group(1)), m.group(2)
    if u == "mm":
        return x
    if u == "pt":
        return x * 25.4 / 72
    if u == "px":
        return x * 25.4 / 96
    if u is None:                                   # unitless line-height
        return x * font_pt * 25.4 / 72
    return None


def _style(s):
    out = {}
    for part in (s or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _is_bold(v):
    v = (v or "").strip().lower()
    return v in ("bold", "bolder") or (v.isdigit() and int(v) >= 600)


class HtmlSheets(HTMLParser):
    """chapter-exact.html as sheets: positioned text items (with char-level b/i) and images.
    Works for both renderers: the tree renderer's `.blk`/`.furn` divs (mm on the sheet) and the
    print renderer's SVG `<text>` runs (points in the sheet's viewBox)."""

    VOID = {"img", "br", "meta", "link", "input", "hr", "source", "wbr", "col", "area", "base"}

    def __init__(self, css):
        super().__init__(convert_charrefs=True)
        self.cls_bold, self.cls_ital = set(), set()
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css or ""):
            st = _style(body)
            for c in re.findall(r"^\s*\.([\w-]+)\s*$", sel.split(",")[0]):
                if _is_bold(st.get("font-weight")):
                    self.cls_bold.add(c)
                if st.get("font-style") == "italic":
                    self.cls_ital.add(c)
        m = re.search(r"\.sheet\{[^}]*width:([\d.]+mm)[^}]*height:([\d.]+mm)", css or "")
        self.default_mm = (float(m.group(1)[:-2]), float(m.group(2)[:-2])) if m else (215.9, 279.4)
        self.sheets = []
        self.stack = []
        self.skip = 0
        self.css_colours = []                       # (sheet, bbox, kind, colour)

    # -- structure
    def _cur(self):
        return self.sheets[-1] if self.sheets else None

    def _item_box_div(self, st, sh):
        W, H = sh["mm"]
        fs = float(re.match(r"[\d.]+", st.get("font-size", "10.5pt")).group(0)) \
            if re.match(r"[\d.]+", st.get("font-size", "10.5pt")) else 10.5
        left, top = _len_mm(st.get("left"), fs), _len_mm(st.get("top"), fs)
        if left is None or top is None:
            return None
        w = _len_mm(st.get("width"), fs) or 0.0
        h = _len_mm(st.get("height"), fs) or _len_mm(st.get("line-height"), fs) or fs * 1.27 * 25.4 / 72
        return (left / W, top / H, (left + w) / W, (top + h) / H)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "title", "head"):
            if tag != "head":
                self.skip += 1
            return
        sh = self._cur()
        cls = (a.get("class") or "").split()
        st = _style(a.get("style"))
        if tag == "section" and "sheet" in cls:
            m = re.match(r"x?(.+)", a.get("id") or "")
            W = _len_mm(st.get("width")) or self.default_mm[0]
            H = _len_mm(st.get("height")) or self.default_mm[1]
            self.sheets.append({"pf": m.group(1) if m else str(len(self.sheets) + 1), "mm": (W, H),
                                "vb": None, "items": [], "imgs": [], "print": False})
            self.stack = []
            return
        if sh is None:
            return
        parent = self.stack[-1] if self.stack else {"b": False, "i": False, "item": None, "op": 1.0}
        b, i = parent["b"], parent["i"]
        # render_print sets a book face's bold as a stroked faux bold: `data-weight="bold"`
        if tag in ("b", "strong") or _is_bold(st.get("font-weight")) or _is_bold(a.get("font-weight")) \
                or _is_bold(a.get("data-weight")) \
                or any(c in self.cls_bold for c in cls):
            b = True
        if "font-weight" in st and not _is_bold(st.get("font-weight")):
            b = False
        if a.get("font-weight") and not _is_bold(a.get("font-weight")) and not _is_bold(a.get("data-weight")):
            b = False
        if tag in ("i", "em") or st.get("font-style") == "italic" or a.get("font-style") == "italic" \
                or any(c in self.cls_ital for c in cls):
            i = True
        if st.get("font-style") == "normal" or a.get("font-style") == "normal":
            i = False
        item = parent["item"]
        if tag == "svg" and "type" in cls:
            vb = [float(x) for x in (a.get("viewbox") or "0 0 612 792").split()]
            sh["vb"] = (vb[2], vb[3])
            sh["print"] = True
        elif tag == "text" and sh.get("vb"):
            W, H = sh["vb"]
            xs = [float(x) for x in (a.get("x") or "0").split()]
            y = float((a.get("y") or "0").split()[0])
            fs = float(a.get("font-size") or 10)
            x1 = xs[0] + float(a["textlength"]) if a.get("textlength") else xs[-1] + 0.6 * fs
            item = {"bbox": (xs[0] / W, (y - 0.8 * fs) / H, x1 / W, (y + 0.25 * fs) / H),
                    "chars": [], "cls": "svgtext", "color": a.get("fill"),
                    "visible": a.get("fill-opacity") not in ("0", "0.0"), "lang": a.get("lang")}
            sh["items"].append(item)
        elif tag == "tspan" and item is not None and sh.get("vb") and a.get("x"):
            # a fitted piece (the Hindi overlay sets one per printed word): widen the run's box
            W, H = sh["vb"]
            xs = [float(x) for x in a["x"].split()]
            fs = (item["bbox"][3] - item["bbox"][1]) * H / 1.05
            x1 = xs[0] + float(a["textlength"]) if a.get("textlength") else xs[-1] + 0.6 * fs
            bb = item["bbox"]
            item["bbox"] = (min(bb[0], xs[0] / W), bb[1], max(bb[2], x1 / W), bb[3])
            if item.get("lang") == "hi":       # (see handle_data: the line-end space)
                item["_hi_tail"] = (bb[2], x1 / W, 0.25 * fs / W)
        elif tag == "div" and ({"blk", "furn"} & set(cls)) and "left" in st and "top" in st:
            bb = self._item_box_div(st, sh)
            if bb:
                item = {"bbox": bb, "chars": [], "cls": " ".join(cls), "color": st.get("color"),
                        "visible": True, "bg": st.get("background") or st.get("background-color")}
                sh["items"].append(item)
                if item["bg"] and re.match(r"#[0-9a-fA-F]{6}", item["bg"]):
                    self.css_colours.append((sh["pf"], bb, " ".join(cls), item["bg"][:7].lower()))
        if tag == "img":
            src = a.get("src") or ""
            if "left" in st and "top" in st:
                if "%" in st.get("left", ""):
                    f = [float(re.match(r"-?[\d.]+", st.get(k, "0")).group(0)) / 100
                         for k in ("left", "top", "width", "height")]
                    bb = (f[0], f[1], f[0] + f[2], f[1] + f[3])
                else:
                    bb = self._item_box_div(st, sh)
            elif item is not None:
                bb = item["bbox"]
            else:
                bb = None
            sh["imgs"].append({"src": _html.unescape(src), "cls": " ".join(cls), "bbox": bb,
                               "alt": a.get("alt") or ""})
        if tag not in self.VOID:
            self.stack.append({"tag": tag, "b": b, "i": i, "item": item})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID and self.stack and self.stack[-1]["tag"] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in ("style", "script", "title"):
            self.skip = max(0, self.skip - 1)
            return
        if tag == "section":
            self.stack = []
            return
        for k in range(len(self.stack) - 1, -1, -1):
            if self.stack[k]["tag"] == tag:
                del self.stack[k:]
                break

    def handle_data(self, data):
        if self.skip or not self.sheets or not self.stack:
            return
        top = self.stack[-1]
        it = top["item"]
        if it is None:
            return
        # HINDI OVERLAY: render_print `_word_gaps` runs a line's last word a quarter size past its
        # ink so the copied text keeps the space; that space is no printed extent (BIO11H-ch14
        # p001 `इकाई पाँच` at 50pt read 12.5pt past its box). Its tspan's box ends at the ink.
        tail = it.pop("_hi_tail", None) if top["tag"] == "tspan" else None
        if tail and data.endswith(" ") and abs(it["bbox"][2] - tail[1]) < 1e-9:
            it["bbox"] = (it["bbox"][0], it["bbox"][1],
                          max(tail[0], tail[1] - tail[2]), it["bbox"][3])
        for ch in data:
            it["chars"].append((ch, top["b"], top["i"]))


def html_model(path):
    h = open(path, encoding="utf-8").read()
    css = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", h, re.S))
    css = re.sub(r"url\(data:[^)]*\)", "url()", css)
    p = HtmlSheets(css)
    p.feed(h)
    for sh in p.sheets:
        s, ref = [], []
        for ii, it in enumerate(sh["items"]):
            for ci, (ch, b, i) in enumerate(it["chars"]):
                for f in _fold(ch):
                    s.append(f)
                    ref.append((ii, ci))
        sh["s"], sh["ref"] = "".join(s), ref
        sh["ilen"] = collections.Counter(ii for ii, _ci in ref)
    return p, h


# ================================================================================== reporting ===

class Check:
    def __init__(self, cid, title):
        self.id, self.title = cid, title
        self.findings = []
        self.summary = ""
        self.stats = {}

    def add(self, level, code, msg, **kw):
        self.findings.append(dict(level=level, code=code, msg=msg, **kw))

    @property
    def status(self):
        lv = {f["level"] for f in self.findings}
        for s in ("FAIL", "WARN"):
            if s in lv:
                return s
        if "SKIP" in lv and not (lv - {"SKIP", "INFO", "DESIGN"}):
            return "SKIP"
        return "PASS"

    def as_dict(self):
        return {"id": self.id, "title": self.title, "status": self.status, "summary": self.summary,
                "stats": self.stats,
                "counts": dict(collections.Counter(f["level"] for f in self.findings)),
                "findings": self.findings}


# ============================================================================== the verifier ===

class Verifier:
    def __init__(self, cid, render=True, cdn=True, dpi=60, cdir=None, out=None):
        import cdn_publish
        import render_print as R
        self.cid, self.do_render, self.do_cdn, self.dpi = cid, render, cdn, dpi
        self.R = R
        self.cdir = cdir or cdn_publish.chapter_dir(cid)
        self.out = out or os.path.join(ROOT, "qa", "verify", cid)
        os.makedirs(self.out, exist_ok=True)
        self.doc = json.load(open(os.path.join(self.cdir, "chapter.json"), encoding="utf-8"))
        self.md = open(os.path.join(self.cdir, "chapter.md"), encoding="utf-8").read()
        self.html_path = os.path.join(self.cdir, "chapter-exact.html")
        self.pdf = R.open_pdf(self.doc)                     # watermark stripped, in memory
        self.pages = {p["page_file"]: p for p in self.doc["pages"]}
        self.order = [p["page_file"] for p in self.doc["pages"]]
        self._pp = {}
        self.nodes = list(walk(self.doc["tree"]))
        self.hm, self.html = html_model(self.html_path)
        self.print_mode = any(sh["print"] for sh in self.hm.sheets)
        self.sheet = {sh["pf"]: sh for sh in self.hm.sheets}
        self.checks = []
        self.pdf_hits = {}                                  # node id -> located text info
        self.render_pdf = None

    def pp(self, pf):
        if pf not in self._pp:
            self._pp[pf] = PdfPage(self.pdf[self.R.page_index(self.pages[pf])])
        return self._pp[pf]

    def label(self, n):
        t = " ".join(s[1] for s in node_segments(n))
        return f"{n.get('kind')} {n.get('id')} p{n.get('page_file')} {t[:60]!r}"

    # ------------------------------------------------------------------ 0: existing checks ---
    def existing(self):
        c = Check("0", "Existing checks (unchanged)")
        py = [sys.executable, "-X", "utf8"]

        def run(args, timeout=900):
            r = subprocess.run(py + args, cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
            return r.returncode, (r.stdout or "") + (r.stderr or "")
        # check_chapter
        import check_chapter
        res = check_chapter.check(self.doc, self.cdir)
        for lvl, code, msg in res:
            c.add("FAIL" if lvl == "FAIL" else "WARN", f"check_chapter.{code}", msg)
        c.stats["check_chapter"] = f"{sum(r[0] == 'FAIL' for r in res)} fail, " \
                                   f"{sum(r[0] == 'WARN' for r in res)} warn"
        # words vs print
        rc, out = run(["code/check_words_vs_print.py", self.cdir])
        m = re.search(r"TOTAL missing (\d+) extra (\d+)", out)
        c.stats["check_words_vs_print"] = m.group(0) if m else f"failed rc={rc}: {out[-300:]}"
        c.stats["check_words_vs_print_pages"] = [ln.strip() for ln in out.splitlines()
                                                 if ln.startswith("p") or ln.startswith("      extra")]
        if not m:
            c.add("WARN", "check_words_vs_print", f"did not finish: {out[-300:]}")
        else:
            miss, extra = int(m.group(1)), int(m.group(2))
            words = sum(len(re.findall(r"\w+", " ".join(s[1] for s in node_segments(n))))
                        for n, _d, _p in self.nodes)
            rate = (miss + extra) / max(1, words)
            c.stats["words_vs_print_rate"] = round(rate, 4)
            c.add("WARN" if rate > 0.08 else "INFO", "check_words_vs_print",
                  f"{miss} printed words missing from the JSON, {extra} JSON words the page does "
                  f"not print ({rate:.1%} of ~{words} words); per page in stats")
        # residue
        rc, out = run(["code/text_layer_residue.py", self.cdir])
        m = re.search(r"(\d+) residue node\(s\), (\d+) page-turn repeat", out)
        c.stats["text_layer_residue"] = out.strip().splitlines()
        if m and (int(m.group(1)) or int(m.group(2))):
            c.add("FAIL", "text_layer_residue", f"{m.group(0)} -- text-layer leftovers in the JSON")
        for ln in out.splitlines():
            if "KEPT" in ln:
                c.add("INFO", "text_layer_residue", ln.strip())
            if "part repeat" in ln:
                c.add("INFO", "text_layer_residue", ln.strip() + " (header part also in the "
                      "match table; same in the English twin)")
        # html parity
        import check_html_parity
        try:
            hp = check_html_parity.report(self.cdir)
            c.stats["check_html_parity"] = {k: v for k, v in hp.items() if not k.startswith("top_")}
            c.stats["check_html_parity_top"] = {k: v for k, v in hp.items() if k.startswith("top_")}
            if hp["json_not_html"] > 5:
                c.add("WARN", "check_html_parity",
                      f"json_not_html {hp['json_not_html']}, json_md_diff {hp['json_md_diff']} "
                      f"(top json-not-html {hp['top_json_not_html'][:5]})")
            else:
                c.add("INFO", "check_html_parity",
                      f"html {hp['html_words']} / json {hp['json_words']} / md {hp['md_words']} "
                      f"words; json_not_html {hp['json_not_html']}, html_not_json "
                      f"{hp['html_not_json']} (furniture), json_md_diff {hp['json_md_diff']}")
        except Exception as exc:                                       # noqa: BLE001
            c.add("WARN", "check_html_parity", f"crashed: {exc}")
        # json vs html (print renderer only)
        if self.print_mode:
            rc, out = run(["code/check_json_vs_html.py", self.cdir, "--detail"])
            first = out.strip().splitlines()[0] if out.strip() else f"rc={rc}"
            c.stats["check_json_vs_html"] = out.strip().splitlines()[:12]
            m = re.search(r"JSON-not-printed (\d+)", first)
            hindi_runs = self.html.count('<text lang="hi"')
            if m and int(m.group(1)) > 50 and hindi_runs:
                c.add("INFO", "check_json_vs_html",
                      f"{first} -- NOT a chapter defect: the script's regex only reads "
                      f"`<text x=...` and this HTML's {hindi_runs} Hindi runs start "
                      f"`<text lang=\"hi\" x=...`; it also counts only CDN `image` fields (0 "
                      f"before publish). Part 5 below does this comparison for Hindi.")
            else:
                c.add("INFO", "check_json_vs_html", first)
        else:
            c.add("INFO", "check_json_vs_html", "skipped: tree-rendered HTML (the script reads "
                  "the print renderer's <text> runs only); part 5 covers it")
        self.checks.append(c)
        return c

    # ------------------------------------------------------------- locate every node in PDF ---
    def locate(self):
        """Align every text node with the PDF text layer near its boxes (fallback: any page)."""
        for n, depth, parent in self.nodes:
            nt = NodeText(n)
            if len(nt.s) < 2:
                continue
            bp = boxes_by_page(n)
            if n.get("kind") == "figure":                # text = caption: its own box
                cb = (n.get("caption_box") or {}).get("bbox")
                bp = collections.OrderedDict()
                if cb:
                    bp[(n.get("caption_box") or {}).get("page_file") or n.get("page_file")] = [cb]
            if not bp and n.get("page_file"):
                bp[n["page_file"]] = []
            hit = self._align_on(nt, bp, near=True)
            if hit["cov"] < 0.5:
                best = None
                for pf in self.order:
                    h2 = self._align_on(nt, {pf: []}, near=False)
                    if best is None or h2["cov"] > best["cov"]:
                        best = h2
                hit["global"] = best
            self.pdf_hits[n["id"]] = (n, nt, bp, hit)

    def _align_on(self, nt, bp, near):
        S, ref = [], []
        for pf, boxes in bp.items():
            if pf not in self.pages:
                continue
            P = self.pp(pf)
            ids = P.lines_near(boxes) if (near and boxes) else list(range(len(P.lines)))
            s, r = P.stream(ids)
            S.append(s)
            ref.extend((pf, li, ci) for li, ci in r)
        S = "".join(S)
        pairs = nt.align(S)
        # per line: share of its chars matched -> the node's lines
        per_line = collections.Counter()
        tot_line = collections.Counter()
        for _pf, li, _ci in ref:
            pass
        for j, (pf, li, ci) in enumerate(ref):
            tot_line[(pf, li)] += 1
        for _i, j in pairs:
            per_line[ref[j][:2]] += 1
        good = {k for k, v in per_line.items() if v >= 0.5 * tot_line[k] or v >= 12}
        pairs = [(i, j) for i, j in pairs if ref[j][:2] in good]
        cov = len({i for i, _ in pairs}) / max(1, len(nt.s))
        return {"pairs": pairs, "ref": ref, "cov": cov, "pages": list(bp)}

    # -------------------------------------------------------------------- 1: element types ---
    def _picture_ink(self, pf):
        """Page picture ink: raster image rects and vector path rects (not big panels)."""
        P = self.pp(pf)
        page = P.page
        W, H = P.W, P.H
        rast = []
        for im in page.get_image_info():
            x0, y0, x1, y1 = im["bbox"]
            if (x1 - x0) * (y1 - y0) > 0.9 * W * H:
                continue                                    # a full-page scan / background
            rast.append((max(0, x0) / W, max(0, y0) / H, min(W, x1) / W, min(H, y1) / H))
        vec = []
        # HINDI PAGES: a path is ink where it PRINTS (cut by its clip), and a white shape with no
        # stroke is paper, not ink. BIO11H-ch16's kidney gradient rings (p003) have raw rects
        # running up into the head band, and the white folio tab (p004, p006) sat within the
        # figure's 0.04 margin: all three read FIGURE_CUT on crops that held the whole figure.
        hindi = hindi_layer._page_has_chanakya(page)
        if hindi:
            from extract_page_layout import visible_drawings
            draws = [d for d in visible_drawings(page, hairlines=True)
                     if not (d.get("color") is None and d.get("fill") is not None
                             and min(d["fill"]) > 0.98)]
        else:
            draws = page.get_drawings()
        for d in draws:
            r = d.get("rect")
            if r is None:
                continue
            bb = (r.x0 / W, r.y0 / H, r.x1 / W, r.y1 / H)
            area = (bb[2] - bb[0]) * (bb[3] - bb[1])
            items = d.get("items") or []
            is_rect = len(items) == 1 and items[0][0] in ("re", "qu")
            if area > 0.4 or (is_rect and area > 0.01 and d.get("fill") is not None):
                continue                                    # page frames, tinted panels
            vec.append((bb, d.get("fill"), d.get("color"), area))
        return rast, vec

    @staticmethod
    def _cov(bb, rects):
        """Share of bb's area covered by the union of rects (grid sampling)."""
        import numpy as np
        nx, ny = 80, 80
        xs = np.linspace(bb[0], bb[2], nx)
        ys = np.linspace(bb[1], bb[3], ny)
        X, Y = np.meshgrid(xs, ys)
        m = np.zeros_like(X, dtype=bool)
        for r in rects:
            m |= (X >= r[0]) & (X <= r[2]) & (Y >= r[1]) & (Y <= r[3])
        return float(m.mean())

    def element_types(self):
        c = Check("1", "Element types (pictures vs text)")
        pics = []                                          # (label, pf, bbox, kind, node)
        for n, _d, _p in self.nodes:
            k = n.get("kind")
            img = n.get("image") or n.get("image_local") or n.get("image_drawn")
            if k not in ("figure", "table") and (img or n.get("image_bbox")) \
                    and not n.get("drawn_structure"):
                c.add("FAIL", "TEXT_NODE_WITH_IMAGE", f"{self.label(n)} carries an image field")
            if k == "table":
                g = n.get("table_grid") or {}
                cells = [x for r in g.get("cells") or [] for x in r or [] if str(x or "").strip()]
                if not cells:
                    c.add("FAIL", "TABLE_NO_GRID", f"{self.label(n)} has no text grid")
            if k in ("figure", "table") and n.get("image_bbox"):
                pics.append((f"{k} {n.get('number') or n.get('id')}", n.get("page_file"),
                             n["image_bbox"], k, n))
            elif k == "figure":
                c.add("FAIL", "FIGURE_NO_IMAGE", f"{self.label(n)} has no image_bbox")
            for q in n.get("panels") or []:
                if q.get("bbox"):
                    pics.append((f"panel {n.get('number')} {q.get('label')}", n.get("page_file"),
                                 q["bbox"], "panel", n))
        for p in self.doc["pages"]:
            for a in p.get("art") or []:
                if a.get("kind") in ("print_ground", "page ground"):
                    continue
                if a.get("bbox"):
                    pics.append((f"art {a['kind']}", p["page_file"], a["bbox"], a["kind"], None))
        rows = []
        for lab, pf, bb, kind, n in pics:
            if pf not in self.pages:
                continue
            P = self.pp(pf)
            rast, vec = self._picture_ink(pf)
            cb = [max(0, bb[0]), max(0, bb[1]), min(1, bb[2]), min(1, bb[3])]
            rc = self._cov(cb, rast)
            vn = sum(1 for v in vec if cb[0] <= (v[0][0] + v[0][2]) / 2 <= cb[2]
                     and cb[1] <= (v[0][1] + v[0][3]) / 2 <= cb[3])
            tchars = len(P.chars_in(cb))
            picture = rc >= 0.10 or vn >= 6
            rows.append({"what": lab, "page": pf, "bbox": r4(bb), "raster_cov": round(rc, 3),
                         "vector_paths": vn, "text_chars": tchars, "picture": picture})
            if kind == "table":
                c.add("INFO", "TABLE_IMAGE_PLUS_GRID",
                      f"{lab} p{pf}: kept as crop + text grid (the English pipeline's pattern); "
                      f"region raster {rc:.0%}, {vn} vector paths, {tchars} text chars")
                # the grid must hold the region's printed words
                words = collections.Counter(re.findall(r"\w+", " ".join(ch[0] for ch in P.chars_in(cb))))
                gtxt = " ".join(str(x) for r in (n.get("table_grid") or {}).get("cells") or []
                                for x in r or [])
                region = "".join(_fold(ch[0]) for ch in P.chars_in(cb))
                gn = norm_map(gtxt)[0]
                cap = norm_map(n.get("caption") or "")[0]
                pairs = align(region, gn + cap, 3)
                share = len({i for i, _ in pairs}) / max(1, len(region))
                # HINDI: the layer may run the caption BEFORE the cells (BIO11H-ch14 Table 14.1;
                # ch15's ran it after), and the order-keeping match then found only one of the
                # two (71% of a complete grid). Devanagari tables also try caption-first.
                if share < 0.85 and re.search(r"[ऀ-ॿ]", region):
                    p2 = align(region, cap + gn, 3)
                    share = max(share, len({i for i, _ in p2}) / max(1, len(region)))
                c.stats.setdefault("table_grid_cover", {})[lab] = round(share, 3)
                if share < 0.85:
                    c.add("FAIL", "TABLE_GRID_INCOMPLETE",
                          f"{lab} p{pf}: the grid + caption hold only {share:.0%} of the printed "
                          f"table text")
                continue
            if not picture:
                if tchars > 15:
                    c.add("FAIL", "TEXT_AS_IMAGE",
                          f"{lab} p{pf} {r4(bb)}: no picture ink under it (raster {rc:.0%}, "
                          f"{vn} paths) but {tchars} text-layer chars -- text stored as an image")
                elif kind in ("header art",):
                    c.add("INFO", "ART_NO_INK", f"{lab} p{pf}: header art over a region with "
                          f"raster {rc:.0%}, {vn} vector paths (tinted band only)")
                else:
                    c.add("WARN", "IMAGE_OVER_NOTHING",
                          f"{lab} p{pf} {r4(bb)}: raster {rc:.0%}, {vn} vector paths, "
                          f"{tchars} chars -- no picture printed there")
        c.stats["pictures"] = rows
        # reverse: printed pictures the JSON does not hold
        for pf in self.order:
            p = self.pages[pf]
            P = self.pp(pf)
            rast, vec = self._picture_ink(pf)
            holders = [bb for lab, ppf, bb, k, n in pics if ppf == pf]
            for f in p.get("furniture") or []:
                if f.get("bbox") and f.get("kind") not in ("page ground", "watermark"):
                    holders.append(f["bbox"])
            for blob in self._blobs(rast + [v[0] for v in vec if v[3] < 0.05]):
                bb, nrect = blob
                area = (bb[2] - bb[0]) * (bb[3] - bb[1])
                if area < 0.004 or nrect < 3 and area < 0.01:
                    continue
                held = max([overlap_frac(bb, h) for h in holders] or [0])
                if held < 0.5:
                    txt = "".join(ch[0] for ch in P.chars_in(bb))[:50]
                    c.add("WARN", "PICTURE_NOT_IN_JSON",
                          f"p{pf} {r4(bb)}: printed picture ink ({nrect} raster/vector pieces, "
                          f"{area:.1%} of the page) that no JSON picture or page art covers "
                          f"(best {held:.0%}); text there {txt!r}")
        # the HTML: what shows the text to the reader
        if self.print_mode:
            hindi = self.html.count('<text lang="hi"')
            if hindi:
                c.add("DESIGN", "HTML_TEXT_IN_GROUND",
                      f"print-rendered HTML: the visible Devanagari is the page ground raster "
                      f"(PNG per page); {hindi} transparent <text lang=\"hi\"> runs carry the "
                      f"selectable Unicode over it (render_print design for Walkman-Chanakya). "
                      f"JSON and MD hold it as text. Visible text in the HTML is therefore an "
                      f"image, by design.")
        self.checks.append(c)
        return c

    @staticmethod
    def _blobs(rects, gap=0.006):
        """Group rects that touch (within gap) -> [(bbox, count)]."""
        groups = []
        for r in rects:
            r = list(r)
            hit = [g for g in groups if r[0] <= g[0][2] + gap and r[2] >= g[0][0] - gap
                   and r[1] <= g[0][3] + gap and r[3] >= g[0][1] - gap]
            if not hit:
                groups.append([r, 1])
                continue
            g0 = hit[0]
            for g in [g0] + hit[1:]:
                g0[0] = [min(g0[0][0], g[0][0], r[0]), min(g0[0][1], g[0][1], r[1]),
                         max(g0[0][2], g[0][2], r[2]), max(g0[0][3], g[0][3], r[3])]
                if g is not g0:
                    g0[1] += g[1]
                    groups.remove(g)
            g0[1] += 1
        # one more pass so chains merge
        changed = True
        while changed:
            changed = False
            for a in groups:
                for b in groups:
                    if a is not b and a[0][0] <= b[0][2] + gap and a[0][2] >= b[0][0] - gap \
                            and a[0][1] <= b[0][3] + gap and a[0][3] >= b[0][1] - gap:
                        a[0] = [min(a[0][0], b[0][0]), min(a[0][1], b[0][1]),
                                max(a[0][2], b[0][2]), max(a[0][3], b[0][3])]
                        a[1] += b[1]
                        groups.remove(b)
                        changed = True
                        break
                if changed:
                    break
        return [(tuple(g[0]), g[1]) for g in groups]

    # ------------------------------------------------------------------------------ 2: marks ---
    def _mark_diffs(self, nt, pairs, got_attr):
        """Words whose bold/italic differs: [(seg field, phrase, attr, expected, actual)].
        got_attr(j) -> (b, i) of the other side's char j (the expected side)."""
        words = collections.OrderedDict()
        for i, j in pairs:
            mk = nt.mk[i]
            if mk is None:
                continue
            si, a, b = nt.word_of(i)
            w = words.setdefault((si, a, b), {"n": 0, "db": 0, "di": 0, "eb": 0, "ei": 0})
            eb, ei = got_attr(j)
            w["n"] += 1
            w["eb"] += eb
            w["ei"] += ei
            w["db"] += (eb != mk[0])
            w["di"] += (ei != mk[1])
        out = []
        for (si, a, b), w in words.items():
            text = nt.segs[si][1][a:b]
            if not has_letter(text) or w["n"] == 0:
                continue
            for attr, dk, ek in (("bold", "db", "eb"), ("italic", "di", "ei")):
                if w[dk] > w["n"] / 2:
                    exp = w[ek] > w["n"] / 2
                    out.append((si, a, b, text, attr, exp, not exp))
        # merge neighbouring words with the same verdict
        merged = []
        for si, a, b, text, attr, exp, act in out:
            if merged and merged[-1][0] == si and merged[-1][4] == attr and merged[-1][5] == exp \
                    and a - merged[-1][2] <= 2:
                m = merged[-1]
                merged[-1] = (si, m[1], b, nt.segs[si][1][m[1]:b], attr, exp, act)
            else:
                merged.append((si, a, b, text, attr, exp, act))
        return [(nt.segs[si][0], text, attr, exp, act) for si, a, b, text, attr, exp, act in merged]

    def marks(self):
        c = Check("2", "Bold / italic / headings vs the PDF fonts")
        nmis = 0
        checked = 0
        body_sizes, body_inks = [], []
        heads = []
        for nid, (n, nt, bp, hit) in self.pdf_hits.items():
            ref = hit["ref"]

            def pdf_attr(j, ref=ref):
                pf, li, ci = ref[j]
                ch = self.pp(pf).lines[li]["chars"][ci]
                return ch[2], ch[3]
            if n.get("kind") in HEADING_KINDS:
                st = [self.pp(ref[j][0]).lines[ref[j][1]]["chars"][ref[j][2]] for _i, j in hit["pairs"]]
                if st:
                    heads.append((n, st))
                continue
            if n.get("kind") == "para":
                for _i, j in hit["pairs"][:400]:
                    pf, li, ci = ref[j]
                    body_sizes.append(round(self.pp(pf).lines[li]["chars"][ci][5], 1))
                    body_inks.append(self.pp(pf).lines[li]["chars"][ci][4])
            if not hit["pairs"]:
                continue
            checked += 1
            for field, text, attr, exp, act in self._mark_diffs(nt, hit["pairs"], pdf_attr):
                nmis += 1
                c.add("FAIL" if field != "number" else "WARN", "MARK_MISMATCH",
                      f"p{n.get('page_file')} {n.get('kind')} {n.get('id')} [{field}] {text!r}: "
                      f"PDF {attr} {'yes' if exp else 'no'}, JSON {attr} {'yes' if act else 'no'}",
                      page=n.get("page_file"), node=n.get("id"), text=text, attr=attr,
                      pdf=exp, json=act)
        # headings: one printed style per level
        body = collections.Counter(body_sizes).most_common(1)[0][0] if body_sizes else 0
        body_ink = collections.Counter(body_inks).most_common(1)[0][0] if body_inks else None
        sig = {}
        for n, st in heads:
            d = next(dd for nn, dd, _p in self.nodes if nn is n)
            lvl = "chapter_title" if n["kind"] == "chapter_title" else f"{n['kind']}@depth{d}"
            bold = sum(s[2] for s in st) / len(st) > 0.5
            ital = sum(s[3] for s in st) / len(st) > 0.5
            size = round(max(s[5] for s in st))          # small caps: smaller capitals
            col = collections.Counter(s[4] for s in st).most_common(1)[0][0]
            sig.setdefault(lvl, []).append((n, (bold, ital, size, col)))
            if not bold and not ital and size <= body + 0.5 and col == body_ink \
                    and n["kind"] != "chapter_title":
                c.add("WARN", "HEADING_NOT_HEADING_STYLE",
                      f"{self.label(n)}: prints like body text (not bold/italic/larger/coloured, "
                      f"{size}pt {col})")
        c.stats["heading_styles"] = {}
        for lvl, lst in sig.items():
            if lvl == "chapter_title":         # `Chapter 15` and the title are two roles
                c.stats["heading_styles"][lvl] = [list(s_) for _n, s_ in lst]
                continue
            common = collections.Counter(s for _n, s in lst).most_common(1)[0][0]
            c.stats["heading_styles"][lvl] = {"bold": common[0], "italic": common[1],
                                              "size": common[2], "ink": common[3],
                                              "count": len(lst)}
            for n, s in lst:
                if s[:3] != common[:3]:
                    c.add("WARN", "HEADING_LEVEL_STYLE",
                          f"{self.label(n)} prints bold={s[0]} italic={s[1]} {s[2]}pt {s[3]}, "
                          f"unlike the other {lvl} headings (bold={common[0]} italic={common[1]} "
                          f"{common[2]}pt) -- wrong level?")
        # whole-bold short paragraphs set like a heading
        hsizes = {v["size"] for v in c.stats["heading_styles"].values() if isinstance(v, dict)}
        for nid, (n, nt, bp, hit) in self.pdf_hits.items():
            if n.get("kind") != "para" or len(nt.s) > 60 or not hit["pairs"]:
                continue
            st = [self.pp(hit["ref"][j][0]).lines[hit["ref"][j][1]]["chars"][hit["ref"][j][2]]
                  for _i, j in hit["pairs"]]
            if sum(s[2] for s in st) / len(st) > 0.9 and round(max(s[5] for s in st)) in hsizes \
                    and max(s[5] for s in st) > body + 0.5:
                c.add("WARN", "PARA_SET_AS_HEADING", f"{self.label(n)} prints like a heading")
        c.stats["nodes_checked"] = checked
        c.stats["mismatched_phrases"] = nmis
        c.stats["body_size_pt"] = body
        self.checks.append(c)
        return c

    # -------------------------------------------------------------------------- 3: positions ---
    def positions(self):
        c = Check("3", "Positions: JSON boxes vs the PDF")
        nbox = nbad = 0
        rows = []
        for nid, (n, nt, bp, hit) in self.pdf_hits.items():
            if hit["cov"] < 0.5:
                g = hit.get("global") or {"cov": 0}
                if g["cov"] >= 0.6:
                    pfs = sorted({g["ref"][j][0] for _i, j in g["pairs"]})
                    if not set(pfs) & set(bp):
                        c.add("FAIL", "WRONG_PAGE", f"{self.label(n)}: boxes on p{list(bp)}, text "
                              f"prints on p{pfs} ({g['cov']:.0%} found)", node=nid)
                    else:
                        tb = self._tight(g, pfs[0])
                        c.add("FAIL", "BOX_MISPLACED",
                              f"{self.label(n)}: {hit['cov']:.0%} of the text near its box; it "
                              f"prints at p{pfs[0]} {r4(tb)}, box {r4(bp.get(pfs[0]))}", node=nid)
                    continue
                c.add("WARN", "TEXT_NOT_LOCATED",
                      f"{self.label(n)}: only {max(hit['cov'], g['cov']):.0%} of its text found "
                      f"in the PDF text layer (agent-read text the layer lacks, or text in a "
                      f"picture)", node=nid)
                continue
            if n.get("kind") == "table" and len(nt.groups) > 1:
                # the box holds the cells, and the caption too when the build boxed it with
                # them (BIO11H); an English table box leaves its caption out (BIO11L)
                c0 = nt.groups[1][0]
                cap_hit = dict(hit, pairs=[(i, j) for i, j in hit["pairs"] if i < c0])
                cell_hit = dict(hit, pairs=[(i, j) for i, j in hit["pairs"] if i >= c0])
                for pf, boxes in bp.items():
                    cb = self._tight(cap_hit, pf)
                    tb = self._tight(cell_hit, pf)
                    if cb and boxes and max(union(boxes)[1] - cb[1], cb[3] - union(boxes)[3]) > TOL:
                        hit = cell_hit
                        c.add("INFO", "TABLE_CAPTION_UNBOXED",
                              f"{self.label(n)} p{pf}: caption prints at {r4(cb)}, outside the "
                              f"table box {r4(union(boxes))}; the JSON has no caption_box for it")
                    ib = n.get("image_bbox")
                    if ib and tb:
                        cut = max(ib[0] - tb[0], ib[1] - tb[1], tb[2] - ib[2], tb[3] - ib[3])
                        if cut > TOL:
                            c.add("FAIL", "TABLE_CROP_CUT", f"{self.label(n)} p{pf}: crop "
                                  f"{r4(ib)} cuts the printed cells {r4(tb)} by {cut:.3f}")
            for pf, boxes in bp.items():
                tight_all = self._tight(hit, pf)
                if not boxes:
                    continue
                # each matched char to its nearest box on this page
                per_box = [[] for _ in boxes]
                for _i, j in hit["pairs"]:
                    if hit["ref"][j][0] != pf:
                        continue
                    _pf, li, ci = hit["ref"][j]
                    cb = self.pp(pf).lines[li]["chars"][ci][1]
                    cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
                    k = min(range(len(boxes)), key=lambda q: (
                        max(0, boxes[q][0] - cx, cx - boxes[q][2]) +
                        max(0, boxes[q][1] - cy, cy - boxes[q][3])))
                    per_box[k].append(cb)
                for b, cbs in zip(boxes, per_box):
                    nbox += 1
                    tb = union(cbs)
                    if tb is None:
                        if tight_all is not None:
                            nbad += 1
                            c.add("FAIL", "BOX_EMPTY", f"{self.label(n)} box {r4(b)} p{pf} holds "
                                  f"none of its text", node=nid)
                        continue
                    d = edge_delta(b, tb)
                    side = ["left", "top", "right", "bottom"]
                    # CUT: printed text outside the box. LOOSE: box past the text on the left,
                    # top or bottom (a ragged right -- a short last line -- is how text prints)
                    cut = [b[0] - tb[0], b[1] - tb[1], tb[2] - b[2], tb[3] - b[3]]
                    loose = [tb[0] - b[0], tb[1] - b[1],
                             b[2] - tb[2] if n.get("kind") in HEADING_KINDS else 0.0, b[3] - tb[3]]
                    rows.append({"node": nid, "kind": n.get("kind"), "page": pf, "box": r4(b),
                                 "text_bbox": r4(tb), "delta": round(d, 4),
                                 "cut": round(max(cut), 4), "loose": round(max(loose), 4)})
                    if max(cut) > TOL:
                        nbad += 1
                        q = max(range(4), key=lambda k_: cut[k_])
                        c.add("FAIL", "BOX_CUTS_TEXT",
                              f"{self.label(n)} p{pf}: box {r4(b)} vs printed text {r4(tb)}: "
                              f"text runs {cut[q]:.3f} of the page past the box's {side[q]} edge",
                              node=nid, page=pf, box=r4(b), text_bbox=r4(tb), delta=round(d, 4))
                    elif max(loose) > TOL:
                        nbad += 1
                        q = max(range(4), key=lambda k_: loose[k_])
                        c.add("FAIL" if loose[q] > 3 * TOL else "WARN", "BOX_LOOSE",
                              f"{self.label(n)} p{pf}: box {r4(b)} vs printed text {r4(tb)}: "
                              f"{side[q]} edge {loose[q]:.3f} of the page away from the text",
                              node=nid, page=pf, box=r4(b), text_bbox=r4(tb), delta=round(d, 4))
            # the node's page keys agree with its boxes
            if n.get("page_file") and bp and n["page_file"] not in bp and n.get("kind") != "figure":
                c.add("WARN", "PAGE_KEY", f"{self.label(n)}: page_file {n['page_file']} but boxes "
                      f"on {list(bp)}")
        # figure image boxes vs the picture's ink
        claimed = {(h["ref"][j][0], h["ref"][j][1]) for (_n, _nt, _bp, h) in self.pdf_hits.values()
                   for _i, j in h["pairs"]}
        for n, _d, _p in self.nodes:
            if n.get("kind") != "figure" or not n.get("image_bbox"):
                continue
            pf = n.get("page_file")
            rast, vec = self._picture_ink(pf)
            ib = n["image_bbox"]
            grow = (ib[0] - 0.04, ib[1] - 0.04, ib[2] + 0.04, ib[3] + 0.04)
            ink = [r for r in rast if overlap_frac(r, grow) > 0.5] + \
                  [v[0] for v in vec if overlap_frac(v[0], grow) > 0.5]
            if ink:
                core = union(ink)
                # the picture's own labels: text lines over/around the ink no text node claims
                for li, L in enumerate(self.pp(pf).lines):
                    if (pf, li) not in claimed and overlap_frac(L["bbox"], grow) > 0.5 and \
                            overlap_frac(L["bbox"], (core[0] - 0.08, core[1] - 0.02,
                                                     core[2] + 0.08, core[3] + 0.02)) > 0.5:
                        ink.append(L["bbox"])
            if not ink:
                continue
            tb = union(ink)
            d = edge_delta(ib, tb)
            nbox += 1
            rows.append({"node": n["id"], "kind": "figure image", "page": pf, "box": r4(ib),
                         "ink_bbox": r4(tb), "delta": round(d, 4)})
            # the crop may run past the ink by a margin (labels, white space); it may not cut it
            cut = max(ib[0] - tb[0], ib[1] - tb[1], tb[2] - ib[2], tb[3] - ib[3])
            if cut > TOL:
                nbad += 1
                c.add("FAIL", "FIGURE_CUT", f"figure {n.get('number')} p{pf}: image box "
                      f"{r4(ib)} cuts the printed picture {r4(tb)} by {cut:.3f}", node=n["id"])
            elif d > 3 * TOL:
                c.add("WARN", "FIGURE_LOOSE", f"figure {n.get('number')} p{pf}: image box "
                      f"{r4(ib)} vs picture ink {r4(tb)} (off {d:.3f}; labels may widen it)",
                      node=n["id"])
        c.stats.update({"boxes_checked": nbox, "boxes_off": nbad, "tolerance": TOL})
        c.stats["worst"] = sorted(rows, key=lambda r: -r["delta"])[:15]
        self.checks.append(c)
        return c

    def _tight(self, hit, pf):
        bbs = []
        for _i, j in hit["pairs"]:
            p, li, ci = hit["ref"][j]
            if p == pf:
                bbs.append(self.pp(pf).lines[li]["chars"][ci][1])
        return union(bbs)

    # ------------------------------------------------------------------------------ 4: MD ---
    def md_check(self):
        c = Check("4", "MD <-> JSON")
        import build_chapter_json as bcj
        try:
            regen = bcj.to_markdown(self.doc)
            same = regen.strip() == self.md.strip()
            c.stats["md_equals_to_markdown(json)"] = same
            if not same:
                dl = list(difflib.unified_diff(self.md.splitlines(), regen.splitlines(), "file",
                                               "to_markdown", n=0, lineterm=""))
                c.add("FAIL", "MD_STALE", f"chapter.md differs from to_markdown(chapter.json) in "
                      f"{sum(1 for x in dl if x[:1] in '+-' and x[:3] not in ('+++', '---'))} "
                      f"line(s): {' | '.join(dl[2:8])[:400]}")
        except Exception as exc:                                       # noqa: BLE001
            c.add("WARN", "MD_REGEN", f"to_markdown failed: {exc}")
        # parse the MD: plain chars with b/i, line kind, heading level
        chars, lines = self._parse_md(self.md)
        S = "".join(x[0] for x in chars)
        ptr = 0
        missing = order = 0
        last = -1
        for n, depth, parent in self.nodes:
            nt = NodeText(n)
            if len(nt.s) < 2:
                continue
            pairs, cov = [], 0.0
            hit = S.find(nt.s, ptr) if len(nt.s) < 60 else -1
            if hit >= 0 and hit - ptr < 3000:
                pairs, cov = [(i, hit + i) for i in range(len(nt.s))], 1.0
            for lo, hi in ((ptr, ptr + 4 * len(nt.s) + 4000),
                           (max(0, ptr - 3000), ptr + 4 * len(nt.s) + 4000), (0, len(S))):
                if cov >= 0.8:
                    break
                p2 = [(i, j + lo) for i, j in align(nt.s, S[lo:hi], 2 if len(nt.s) < 12 else 4)]
                c2 = len({i for i, _ in p2}) / len(nt.s)
                if c2 > cov:
                    pairs, cov = p2, c2
            if cov < 0.8:
                missing += 1
                c.add("FAIL", "MD_MISSING", f"{self.label(n)}: only {cov:.0%} of its text in the MD")
                continue
            pos = sorted(j for _i, j in pairs)[len(pairs) // 2]
            if n.get("kind") == "chapter_title":
                continue                       # the `#` title line; not a place in the order
            if pos < last - 50:
                order += 1
                c.add("WARN", "MD_ORDER", f"{self.label(n)} comes before the previous node in the MD")
            last = max(last, pos)
            ptr = max(ptr, max(j for _i, j in pairs))
            for field, text, attr, exp, act in self._mark_diffs(
                    nt, pairs, lambda j: (chars[j][1], chars[j][2])):
                c.add("FAIL", "MD_MARKS", f"{self.label(n)} [{field}] {text!r}: MD {attr} "
                      f"{'yes' if exp else 'no'}, JSON {attr} {'yes' if act else 'no'}")
            k = n.get("kind")
            ln = lines[chars[pos][3]]
            if k in ("section", "summary", "exercises"):
                want = min(6, depth + 2)
                if ln["level"] != want:
                    c.add("FAIL", "MD_HEADING_LEVEL", f"{self.label(n)}: MD line {ln['no']} is "
                          f"{'#' * ln['level'] or 'not a heading'}, expected {'#' * want}")
            elif k == "table" and n.get("table_grid"):
                rows = [ln2 for ln2 in lines if ln2["kind"] == "table"]
                head = (n["table_grid"].get("cells") or [[]])[0]
                hs = norm_map(" ".join(str(x) for x in head))[0]
                if not any(hs and hs in norm_map(r["raw"])[0] for r in rows):
                    c.add("FAIL", "MD_TABLE", f"{self.label(n)}: header row not a Markdown table row")
            if k in ("figure", "table") and (n.get("image") or n.get("image_local")
                                             or n.get("image_drawn")) and not \
                    (k == "table" and n.get("table_grid")):
                src = n.get("image_drawn") or n.get("image") or n.get("image_local")
                if f"]({src})" not in self.md:
                    c.add("FAIL", "MD_IMAGE", f"{self.label(n)}: MD has no image line with the "
                          f"JSON link {src}")
        local = re.findall(r"\]\((figures/[^)]+)\)", self.md)
        if local:
            c.add("INFO", "MD_LOCAL_PATHS", f"{len(local)} image line(s) still point at local "
                  f"figures/ (expected before cdn_publish)")
        c.stats.update({"nodes_missing": missing, "out_of_order": order})
        self.checks.append(c)
        return c

    @staticmethod
    def _parse_md(md):
        """[(norm char, bold, italic, line idx)], [{no, kind, level, raw}]."""
        chars, lines = [], []
        for no, raw in enumerate(md.splitlines(), 1):
            s = raw.rstrip()
            kind, level = "text", 0
            m = re.match(r"^(#{1,6})\s+(.*)$", s)
            if m:
                kind, level, s = "heading", len(m.group(1)), m.group(2)
            elif s.startswith("!["):
                kind = "image"
                s = re.sub(r"\]\([^)]*\)", "]", s)[2:-1]
            elif s.lstrip().startswith("|"):
                kind = "table"
                if re.match(r"^\s*\|(\s*-+\s*\|)+\s*$", s):
                    lines.append({"no": no, "kind": kind, "level": 0, "raw": raw})
                    continue
            li = len(lines)
            lines.append({"no": no, "kind": kind, "level": level, "raw": raw})
            if kind == "image":
                continue                                   # alt text is not printed text
            s = re.sub(r"</?(sup|sub|br|span|b|i|em|strong)[^>]*>", "", s)
            s = re.sub(r"^\s*-\s+", "", s)
            b = i = False
            k = 0
            while k < len(s):
                ch = s[k]
                if ch == "\\" and k + 1 < len(s):
                    for f in _fold(s[k + 1]):
                        chars.append((f, b, i, li))
                    k += 2
                    continue
                if s.startswith("***", k):
                    b, i = not b, not i
                    k += 3
                    continue
                if s.startswith("**", k):
                    b = not b
                    k += 2
                    continue
                if ch == "*":
                    i = not i
                    k += 1
                    continue
                for f in _fold(ch):
                    chars.append((f, b, i, li))
                k += 1
        return chars, lines

    # ---------------------------------------------------------------------------- 5: HTML ---
    def html_check(self):
        c = Check("5", "HTML <-> JSON")
        c.stats["renderer"] = "print (ground + SVG text)" if self.print_mode else "tree (.blk divs)"
        missing = 0
        per_page_pos = collections.defaultdict(list)
        mark_bad = pos_bad = unplaced = 0
        for n, depth, parent in self.nodes:
            nt = NodeText(n)
            if len(nt.s) < 2:
                continue
            bp = boxes_by_page(n)
            if n.get("kind") == "figure":
                cb = n.get("caption_box") or {}
                bp = collections.OrderedDict()
                if cb.get("bbox"):
                    bp[cb.get("page_file") or n.get("page_file")] = [cb["bbox"]]
            pfs = [pf for pf in (list(bp) or [n.get("page_file")]) if pf in self.sheet]
            if not pfs:
                missing += 1
                c.add("FAIL", "HTML_NO_SHEET", f"{self.label(n)}: no sheet for its page")
                continue
            S, ref = [], []
            for pf in pfs:
                sh = self.sheet[pf]
                S.append(sh["s"])
                ref.extend((pf, ii, ci) for ii, ci in sh["ref"])
            S = "".join(S)
            pairs = nt.align(S)
            if len(nt.s) < 60 and S.count(nt.s) > 1 and bp.get(pfs[0]):
                jb0 = union(bp[pfs[0]])
                best = None
                for mm in re.finditer(re.escape(nt.s), S):
                    its = {ref[mm.start() + k][:2] for k in range(len(nt.s))}
                    hb0 = union([self.sheet[p_]["items"][ii]["bbox"] for p_, ii in its])
                    dd = edge_delta(hb0, jb0) if hb0 else 9
                    if best is None or dd < best[0]:
                        best = (dd, mm.start())
                pairs = [(i, best[1] + i) for i in range(len(nt.s))]
            # keep matches inside items that are mostly this node's
            per_item = collections.Counter(ref[j][:2] for _i, j in pairs)
            tot = collections.Counter(r[:2] for r in ref)
            good = {k for k, v in per_item.items() if v >= 0.5 * tot[k] or v >= 12}
            pairs = [(i, j) for i, j in pairs if ref[j][:2] in good]
            cov = len({i for i, _ in pairs}) / len(nt.s)
            # HINDI EQUATIONS ARE TWO-DIMENSIONAL: the print sheet carries the live glyphs in the
            # PDF's drawing order (labels over the arrows, then every subscript, then the base
            # letters), so an order-keeping match found 35% of BIO11H-ch14 p010's carbonic-
            # anhydrase equation that is all there. For a Devanagari node with `latex` the text
            # is counted order-free inside its own box on its sheet.
            if (cov < 0.8 and n.get("latex") and re.search(r"[ऀ-ॿ]", n.get("body") or "")
                    and bp.get(pfs[0])):
                jb = union(bp[pfs[0]])
                sh = self.sheet[pfs[0]]
                inbox = {ii for ii, it in enumerate(sh["items"]) if it.get("bbox")
                         and jb[0] - 0.005 <= (it["bbox"][0] + it["bbox"][2]) / 2 <= jb[2] + 0.005
                         and jb[1] - 0.005 <= (it["bbox"][1] + it["bbox"][3]) / 2 <= jb[3] + 0.005}
                free = collections.defaultdict(list)       # char -> its places in the box
                for j, (ch, (ii, _ci)) in enumerate(zip(sh["s"], sh["ref"])):
                    if ii in inbox:
                        free[ch].append(j)
                bag_pairs = [(i, free[ch].pop(0)) for i, ch in enumerate(nt.s) if free[ch]]
                bag = len(bag_pairs) / len(nt.s)
                if bag >= 0.8:
                    c.add("INFO", "HTML_EQUATION_2D",
                          f"{self.label(n)}: {bag:.0%} of its characters in its box on the sheet "
                          f"(order-free; {cov:.0%} in reading order)", node=n["id"])
                    cov, pairs = bag, bag_pairs            # (one sheet: S starts with it)
            if cov < 0.8:
                # a page-turn node whose text is on the next sheet
                more = [pf for pf in self.order if pf not in pfs]
                cov_any = cov
                for pf in more:
                    sh = self.sheet.get(pf)
                    if sh:
                        p2 = align(nt.s, sh["s"], 4)
                        cov_any = max(cov_any, len({i for i, _ in p2}) / len(nt.s))
                missing += 1
                c.add("FAIL", "HTML_MISSING",
                      f"{self.label(n)}: {cov:.0%} of its text on its sheet(s) "
                      f"(best on any sheet {cov_any:.0%})", node=n["id"])
                continue
            first = pfs[0]
            fp = sorted(j for _i, j in pairs if ref[j][0] == first)
            if fp:
                per_page_pos[first].append((fp[len(fp) // 2], n))
            # marks (non-heading text)
            if n.get("kind") not in HEADING_KINDS:
                def hattr(j, ref=ref):
                    pf, ii, ci = ref[j]
                    ch = self.sheet[pf]["items"][ii]["chars"][ci]
                    return ch[1], ch[2]
                for field, text, attr, exp, act in self._mark_diffs(nt, pairs, hattr):
                    mark_bad += 1
                    # a print render's Hindi overlay is invisible: what the reader sees is the
                    # print's own ink; the overlay's weight/slant is what copy/paste carries
                    inv = any(not self.sheet[ref[j][0]]["items"][ref[j][1]].get("visible", True)
                              for _i, j in pairs[:50])
                    c.add("WARN" if inv else "FAIL",
                          "HTML_OVERLAY_MARKS" if inv else "HTML_MARKS",
                          f"{self.label(n)} [{field}] {text!r}: HTML {attr} "
                          f"{'yes' if exp else 'no'}, JSON {attr} {'yes' if act else 'no'}"
                          + (" (transparent overlay; the visible ink is the print's)" if inv else ""),
                          node=n["id"])
            # position: the matched items' boxes vs the JSON boxes on that page
            for pf in pfs:
                boxes = bp.get(pf) or []
                if not boxes:
                    continue
                cnt = collections.Counter(ref[j][1] for _i, j in pairs if ref[j][0] == pf)
                # only items that are mostly this node's text place it (a tree render sets the
                # exercises as one group box: that box says nothing about one question)
                own = [ii for ii, v in cnt.items() if v >= 0.5 * self.sheet[pf]["ilen"][ii]]
                bbs = [self.sheet[pf]["items"][ii]["bbox"] for ii in own]
                if not bbs:
                    if cnt:
                        unplaced += 1
                    continue
                jb = union(boxes)
                hb = union(bbs)
                if n.get("kind") == "table" and len(nt.groups) > 1:
                    # the cells place the table (an English table box leaves its caption out)
                    c0 = nt.groups[1][0]
                    cells = {ref[j][1] for i, j in pairs if i >= c0 and ref[j][0] == pf} & set(own)
                    capi = {ref[j][1] for i, j in pairs if i < c0 and ref[j][0] == pf} & set(own)
                    cb_ = union([self.sheet[pf]["items"][ii]["bbox"] for ii in capi])
                    if not (cb_ and jb[1] - TOL <= cb_[1] and cb_[3] <= jb[3] + TOL):
                        hb = union([self.sheet[pf]["items"][ii]["bbox"] for ii in cells]) or hb
                # a tree render places each line at the JSON box; its height is a line pitch,
                # so only left / top / right are compared; a print render: all four edges
                cut = [jb[0] - hb[0], jb[1] - hb[1], hb[2] - jb[2], hb[3] - jb[3]]
                loose = [hb[0] - jb[0], hb[1] - jb[1],
                         jb[2] - hb[2] if n.get("kind") in HEADING_KINDS else 0.0, jb[3] - hb[3]]
                if not self.print_mode:
                    cut[3] = loose[3] = 0.0
                if self.print_mode and n.get("kind") not in HEADING_KINDS:
                    loose[3] = 0.0 if len(pfs) > 1 else loose[3]
                side = ["left", "top", "right", "bottom"]
                if max(cut) > TOL or max(loose) > TOL:
                    pos_bad += 1
                    bad = cut if max(cut) > TOL else loose
                    q = max(range(4), key=lambda k_: bad[k_])
                    what = "runs past the JSON box's" if bad is cut else "stops short of the JSON box's"
                    c.add("FAIL" if bad is cut or bad[q] > 3 * TOL else "WARN", "HTML_POSITION",
                          f"{self.label(n)} p{pf}: HTML text {r4(hb)} {what} {side[q]} edge "
                          f"{r4(jb)} by {bad[q]:.3f}", node=n["id"])
        # order within each sheet
        order_bad = 0
        for pf, lst in per_page_pos.items():
            seq = [p for p, _n in lst]
            keep = self._lis(seq)
            for k, (p, n) in enumerate(lst):
                if k not in keep:
                    order_bad += 1
                    flt = n.get("kind") in ("figure", "table", "chapter_title")
                    c.add("INFO" if flt else "WARN", "HTML_ORDER",
                          f"{self.label(n)} is out of the JSON order on sheet {pf}"
                          + (" (a float / title: the print sets it apart from the text flow)"
                             if flt else ""), node=n["id"])
        # images
        jpics = self._json_pictures()
        published = self._published()
        for sh in self.hm.sheets:
            for im in sh["imgs"]:
                src = im["src"]
                if src.startswith("data:"):
                    continue
                if src.startswith("figures/"):
                    if published:
                        c.add("FAIL", "HTML_LOCAL_PATH", f"sheet {sh['pf']}: <img {im['cls']}> "
                              f"{src} after publish")
                if src not in jpics["all"]:
                    c.add("FAIL", "HTML_IMG_NOT_IN_JSON", f"sheet {sh['pf']}: <img "
                          f"class={im['cls']!r}> src {src} is no JSON image")
        html_srcs = {(sh["pf"], im["src"]): im for sh in self.hm.sheets for im in sh["imgs"]}
        for pf, src, bb, what in jpics["shown"]:
            im = html_srcs.get((pf, src))
            if im is None:
                c.add("FAIL", "HTML_IMG_MISSING", f"{what} p{pf}: JSON image {src} not on its sheet")
                continue
            if bb and im["bbox"]:
                d = edge_delta(bb, im["bbox"])
                if d > TOL:
                    c.add("WARN", "HTML_IMG_POSITION", f"{what} p{pf}: HTML img at "
                          f"{r4(im['bbox'])}, JSON {r4(bb)} (off {d:.3f})")
        nlocal = sum(1 for sh in self.hm.sheets for im in sh["imgs"] if im["src"].startswith("figures/"))
        if nlocal and not published:
            c.add("INFO", "HTML_LOCAL_PATHS", f"{nlocal} <img> still point at local figures/ "
                  f"(expected before cdn_publish)")
        c.stats.update({"nodes_missing": missing, "marks_mismatch": mark_bad,
                        "unplaced_in_group_boxes": unplaced,
                        "positions_off": pos_bad, "out_of_order": order_bad,
                        "sheets": len(self.hm.sheets)})
        self.checks.append(c)
        return c

    @staticmethod
    def _lis(seq):
        """Indices of one longest non-decreasing subsequence."""
        import bisect
        tails, tails_i, prev = [], [], [-1] * len(seq)
        for i, x in enumerate(seq):
            k = bisect.bisect_right(tails, x)
            if k == len(tails):
                tails.append(x)
                tails_i.append(i)
            else:
                tails[k] = x
                tails_i[k] = i
            prev[i] = tails_i[k - 1] if k else -1
        out, i = set(), tails_i[-1] if tails_i else -1
        while i >= 0:
            out.add(i)
            i = prev[i]
        return out

    def _json_pictures(self):
        """Every image reference the JSON holds, and those the HTML must show (page, src, bbox)."""
        allr = set()

        def grab(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("image", "image_local", "image_drawn", "file", "url", "drawn") \
                            and isinstance(v, str) and (v.startswith("http") or v.startswith("figures/")):
                        allr.add(v)
                    else:
                        grab(v)
            elif isinstance(o, list):
                for v in o:
                    grab(v)
        grab(self.doc)
        shown = []
        if self.print_mode:
            for pf, lst in self.R._pictures(self.doc).items():
                for bb, url, alt in lst:
                    shown.append((pf, url, bb, alt[:40] or "picture"))
            for p in self.doc["pages"]:
                for a in p.get("art") or []:
                    if a.get("kind") == "print_ground":
                        shown.append((p["page_file"], a.get("url") or a.get("file"), None, "ground"))
        else:
            for n, _d, _p in self.nodes:
                src = n.get("image_drawn") or n.get("image") or n.get("image_local")
                if n.get("kind") == "figure" and src:
                    shown.append((n.get("page_file"), src, None, f"figure {n.get('number')}"))
            for p in self.doc["pages"]:
                for a in p.get("art") or []:
                    if a.get("kind") in ("header art", "qr code", "opener art"):
                        shown.append((p["page_file"], a.get("url") or a.get("file"), None, a["kind"]))
        return {"all": allr, "shown": shown}

    def _published(self):
        return os.path.exists(os.path.join(self.cdir, "figures", "_cdn_map.json"))

    # ----------------------------------------------------------------------------- 6: CDN ---
    def cdn(self):
        c = Check("6", "CDN links")
        import cdn_publish
        recorded = {}                                         # url/path -> sha

        def grab(o):
            if isinstance(o, dict):
                for k, sk in (("image", "image_sha256"), ("image_drawn", "image_drawn_sha256"),
                              ("url", "sha256"), ("file", "sha256"), ("drawn", "drawn_sha256"),
                              ("image_local", "image_sha256")):
                    v = o.get(k)
                    if isinstance(v, str) and (v.startswith("http") or v.startswith("figures/")):
                        recorded.setdefault(v, o.get(sk))
                for v in o.values():
                    grab(v)
            elif isinstance(o, list):
                for v in o:
                    grab(v)
        grab(self.doc)
        md_urls = set(re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", self.md))
        html_urls = {im["src"] for sh in self.hm.sheets for im in sh["imgs"]
                     if not im["src"].startswith("data:")}
        html_urls |= set(u for u in re.findall(r"url\(([^)\"']+)\)", self.html)
                         if not u.startswith("data:"))
        allu = set(recorded) | md_urls | html_urls
        local = sorted(u for u in allu if not u.startswith("http"))
        remote = sorted(u for u in allu if u.startswith("http"))
        cmap = {}
        mp = os.path.join(self.cdir, "figures", "_cdn_map.json")
        if os.path.exists(mp):
            cmap = {v["url"]: v["sha256"] for v in json.load(open(mp, encoding="utf-8")).values()}
        for u in sorted(md_urls | html_urls):
            if u not in recorded:
                c.add("FAIL", "LINK_NOT_IN_JSON", f"{'MD' if u in md_urls else 'HTML'} link {u} "
                      f"is not an image the JSON records")
        if local:
            lvl = "FAIL" if self._published() else "INFO"
            c.add(lvl, "LOCAL_PATHS", f"{len(local)} local figures/ path(s) remain in the "
                  f"deliverables" + ("" if self._published() else
                                     " -- expected: the chapter is not published to the CDN yet"))
            bad = []
            for u in local:
                p = os.path.join(self.cdir, u)
                if not os.path.exists(p):
                    bad.append(f"{u} missing on disk")
                elif recorded.get(u) and recorded[u] != cdn_publish._sha(p):
                    bad.append(f"{u} bytes differ from its recorded sha")
            for b in bad:
                c.add("FAIL", "LOCAL_FILE", b)
            c.stats["local_paths"] = len(local)
        c.stats["remote_urls"] = len(remote)
        if remote and self.do_cdn:
            import urllib.request
            ok = 0
            for u in remote:
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": "cdn-verify"})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        status, body = r.status, r.read()
                except Exception as exc:                              # noqa: BLE001
                    c.add("FAIL", "FETCH", f"{u}: {exc}")
                    continue
                sha = hashlib.sha256(body).hexdigest()
                want = recorded.get(u) or cmap.get(u)
                if status != 200:
                    c.add("FAIL", "HTTP", f"{u}: HTTP {status}")
                elif not want:
                    c.add("WARN", "NO_SHA", f"{u}: served {len(body)} B, no sha recorded to compare")
                elif sha != want:
                    c.add("FAIL", "SHA", f"{u}: served sha {sha[:12]}, recorded {want[:12]}")
                else:
                    ok += 1
            c.stats["fetched_ok"] = ok
        elif remote:
            c.add("SKIP", "FETCH", f"--no-cdn: {len(remote)} URL(s) not fetched")
        if self._published() and self.do_cdn:
            n, problems = cdn_publish.verify(self.cid)
            c.stats["cdn_publish.verify"] = f"{n} files, {len(problems)} problem(s)"
            for p in problems:
                c.add("FAIL", "cdn_publish.verify", p)
        elif not self._published():
            c.stats["cdn_publish.verify"] = "not run: no figures/_cdn_map.json (never published)"
        if not remote and not local:
            c.add("WARN", "NO_IMAGES", "no image references at all")
        self.checks.append(c)
        return c

    # -------------------------------------------------------------------------- 7: layout ---
    def layout(self):
        c = Check("7", "CSS / layout vs the print")
        import compare_render
        rows = []
        if self.do_render:
            cap = {}
            orig = compare_render.print_html

            def rec(html_path, pdf_out):
                orig(html_path, pdf_out)
                cap["pdf"] = pdf_out
            compare_render.print_html = rec
            try:
                rows, out_dir = compare_render.compare(self.cid, None, self.dpi,
                                                       os.path.join(self.out, "compare"))
            except SystemExit as exc:
                c.add("WARN", "COMPARE", f"compare_render failed: {exc}")
            finally:
                compare_render.print_html = orig
            self.render_pdf = cap.get("pdf")
            c.stats["compare"] = [{"page": p, "diff": d, "collide": k} for p, d, k in rows]
            for p, d, k in rows:
                if d > 12 or k > 6:
                    c.add("WARN", "COMPARE_PAGE", f"page {p}: diff {d} collide {k} (compare_render "
                          f"flags diff > 12 or collide > 6)")
            if rows:
                c.stats["diff_mean"] = round(sum(r[1] for r in rows) / len(rows), 2)
                c.stats["collide_total"] = sum(r[2] for r in rows)
        else:
            c.add("SKIP", "COMPARE", "--no-render")
        self._colours(c)
        self.checks.append(c)
        return c

    def _colours(self, c):
        import fitz
        import numpy as np
        rend = fitz.open(self.render_pdf) if self.render_pdf and os.path.exists(self.render_pdf) else None
        if rend is not None and len(rend) != len(self.order):
            c.add("WARN", "RENDER_PAGES", f"render has {len(rend)} pages, book {len(self.order)}")
        dpi = 72

        def pix(page, dpi_=None):
            p = page.get_pixmap(dpi=dpi_ or dpi, alpha=False)
            return np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, p.n)[:, :, :3]

        def region(img, bb, inset=0.15):
            h, w = img.shape[:2]
            x0, x1 = bb[0] + (bb[2] - bb[0]) * inset, bb[2] - (bb[2] - bb[0]) * inset
            y0, y1 = bb[1] + (bb[3] - bb[1]) * inset, bb[3] - (bb[3] - bb[1]) * inset
            a = img[max(0, int(y0 * h)):max(int(y0 * h) + 1, int(y1 * h)),
                    max(0, int(x0 * w)):max(int(x0 * w) + 1, int(x1 * w))]
            return a.reshape(-1, 3) if a.size else None

        def med(a):
            return tuple(int(x) for x in np.median(a, axis=0)) if a is not None and len(a) else None

        def hexc(t):
            return "#%02x%02x%02x" % t if t else None

        def rgb(h):
            h = h.lstrip("#")
            return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))

        def dist(a, b):
            return max(abs(x - y) for x, y in zip(a, b)) if a and b else None
        fills, inks = [], []
        for k, pf in enumerate(self.order):
            P = self.pp(pf)
            page = P.page
            W, H = P.W, P.H
            bimg = pix(page)
            rimg = pix(rend[k]) if rend is not None and k < len(rend) else None
            hi = {}

            def bimg_hi(page=page, hi=hi):
                if "b" not in hi:
                    hi["b"] = pix(page, 200)
                return hi["b"]

            def rimg_hi(k=k, hi=hi):
                if rend is None or k >= len(rend):
                    return None
                if "r" not in hi:
                    hi["r"] = pix(rend[k], 200)
                return hi["r"]
            seen = []
            for d in page.get_drawings():
                f, r = d.get("fill"), d.get("rect")
                if f is None or r is None:
                    continue
                bb = (max(0, r.x0) / W, max(0, r.y0) / H, min(W, r.x1) / W, min(H, r.y1) / H)
                if (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.004 or (bb[2] - bb[0]) < 0.05 \
                        or (bb[3] - bb[1]) < 0.006:
                    continue
                fc = tuple(int(round(x * 255)) for x in f[:3])
                if min(fc) > 245:
                    continue                                    # white
                if any(overlap_frac(bb, s) > 0.9 and overlap_frac(s, bb) > 0.9 for s in seen):
                    continue
                seen.append(bb)
                where = ("header band" if bb[3] < 0.16 else "footer band" if bb[1] > 0.88
                         else "panel")
                book = med(region(bimg, bb))
                if dist(book, fc) is None or dist(book, fc) > 25:
                    continue                                    # covered by something else
                ren = med(region(rimg, bb)) if rimg is not None else None
                # the JSON's own record of it (pages[].decor / furniture fills)
                cands = [(iou(bb, dd["bbox"]), dd["fill"].lower())
                         for dd in (self.pages[pf].get("decor") or []) + (self.pages[pf].get("furniture") or [])
                         if dd.get("fill") and dd.get("bbox")]
                cands = [x for x in cands if x[0] > 0.6]
                jfill = max(cands)[1] if cands else None
                cands = [(iou(bb, cbb), col) for spf, cbb, cls, col in self.hm.css_colours if spf == pf]
                cands = [x for x in cands if x[0] > 0.6]
                css = max(cands)[1] if cands else None
                row = {"page": pf, "where": where, "bbox": r4(bb), "pdf_fill": hexc(fc),
                       "book_pixels": hexc(book), "json": jfill, "html_css": css,
                       "html_render": hexc(ren)}
                fills.append(row)
                if ren is not None and dist(ren, fc) > 20:
                    c.add("FAIL" if dist(ren, fc) > 40 else "WARN", "COLOUR_RENDER",
                          f"p{pf} {where} {r4(bb)}: print {hexc(fc)}, rendered HTML {hexc(ren)}")
                if css and dist(rgb(css), fc) > 20:
                    c.add("WARN", "COLOUR_CSS", f"p{pf} {where}: print {hexc(fc)}, HTML CSS {css}")
                if jfill is None and where != "panel":
                    c.add("WARN", "COLOUR_JSON", f"p{pf} {where} {hexc(fc)}: no JSON decor/furniture "
                          f"fill records it")
                elif jfill and dist(rgb(jfill), fc) > 20:
                    c.add("WARN", "COLOUR_JSON", f"p{pf} {where}: print {hexc(fc)}, JSON {jfill}")
            # heading ink: the print's span colour vs the JSON ink, the CSS and the render
            for nid, (n, nt, bp, hit) in self.pdf_hits.items():
                if n.get("kind") not in HEADING_KINDS or n.get("page_file") != pf or not hit["pairs"]:
                    continue
                st = [self.pp(hit["ref"][j][0]).lines[hit["ref"][j][1]]["chars"][hit["ref"][j][2]]
                      for _i, j in hit["pairs"] if hit["ref"][j][0] == pf]
                if not st:
                    continue
                col = collections.Counter(s[4] for s in st).most_common(1)[0][0]
                tb = self._tight(hit, pf)

                def ink(img):
                    if img is None or tb is None:
                        return None
                    a = region(img, tb, inset=0.0)
                    if a is None or not len(a):
                        return None
                    bg = np.median(a, axis=0)
                    dd = np.abs(a.astype(int) - bg).max(axis=1)
                    sel = a[dd >= np.percentile(dd, 95)]       # stroke cores, not edges
                    return med(sel) if len(sel) else None
                bi, ri = ink(bimg_hi()), ink(rimg_hi())
                jink = (n.get("ink") or "").lower() or None
                hcss = None
                sh = self.sheet.get(pf)
                if sh is not None:
                    for it in sh["items"]:
                        if it.get("visible") and it.get("color") and tb and overlap_frac(it["bbox"], tb) > 0.5 \
                                and re.match(r"#[0-9a-fA-F]{6}", it["color"]):
                            hcss = it["color"][:7].lower()
                            break
                inks.append({"page": pf, "heading": " ".join(s[1] for s in nt.segs)[:40],
                             "pdf_span": col, "json_ink": jink, "html_css": hcss,
                             "book_pixels": hexc(bi), "html_render": hexc(ri)})
                if jink and dist(rgb(jink), rgb(col)) > 25:
                    c.add("WARN", "HEADING_INK_JSON", f"{self.label(n)}: print {col}, JSON ink {jink}")
                if hcss and dist(rgb(hcss), rgb(col)) > 25:
                    c.add("WARN", "HEADING_INK_CSS", f"{self.label(n)}: print {col}, HTML CSS {hcss}")
                if bi and ri and dist(bi, ri) > 45:
                    c.add("WARN", "HEADING_INK_RENDER", f"{self.label(n)}: book pixels {hexc(bi)}, "
                          f"rendered HTML {hexc(ri)}")
        c.stats["fills"] = fills
        c.stats["heading_inks"] = inks
        if rend is None:
            c.add("INFO", "COLOUR_RENDER", "no render: rendered-colour comparison skipped")

    # ------------------------------------------------------------------------- the report ---
    def structure_summary(self):
        c = Check("S", "JSON structure: content + formatting + placement fields")
        need = {"page_file": 0, "boxes": 0}
        fmt = collections.Counter()
        total = 0
        for n, _d, _p in self.nodes:
            total += 1
            if not n.get("page_file"):
                need["page_file"] += 1
            if not n.get("boxes"):
                need["boxes"] += 1
                c.add("FAIL", "NO_BOXES", f"{self.label(n)} has no boxes")
            if n.get("kind") in ("para", "question") and n.get("body"):
                for f in ("body_md", "print_font", "print_size_pt", "ink"):
                    if f not in n:
                        fmt[f] += 1
            if n.get("kind") == "figure":
                for f in ("caption", "caption_box", "caption_marks", "image_bbox"):
                    if not n.get(f):
                        c.add("WARN", "FIGURE_FIELD", f"{self.label(n)} lacks {f}")
        for f, k in fmt.items():
            c.add("WARN", "FORMAT_FIELD", f"{k} para/question node(s) lack `{f}`")
        for p in self.doc["pages"]:
            for f in ("size_pt", "furniture", "header", "footer"):
                if not p.get(f):
                    c.add("WARN", "PAGE_FIELD", f"page {p['page_file']} lacks `{f}`")
        c.stats.update({"nodes": total, "kinds": dict(collections.Counter(n["kind"] for n, _d, _p in self.nodes)),
                        "missing": need, "pages": len(self.doc["pages"])})
        self.checks.append(c)
        return c

    def run(self):
        t0 = time.time()
        steps = [("existing", self.existing), ("locate", self.locate),
                 ("structure", self.structure_summary), ("types", self.element_types),
                 ("marks", self.marks), ("positions", self.positions), ("md", self.md_check),
                 ("html", self.html_check), ("cdn", self.cdn), ("layout", self.layout)]
        for name, fn in steps:
            t = time.time()
            try:
                fn()
            except Exception as exc:                                   # noqa: BLE001
                import traceback
                c = Check(name, f"{name} (crashed)")
                c.add("FAIL", "CRASH", f"{exc}\n{traceback.format_exc()[-1200:]}")
                self.checks.append(c)
            print(f"   .. {name} {time.time() - t:.0f}s", file=sys.stderr)
        self.checks.sort(key=lambda k: k.id)
        rep = {"chapter": self.cid, "dir": os.path.relpath(self.cdir, ROOT),
               "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
               "renderer": "print" if self.print_mode else "tree",
               "published": self._published(), "seconds": round(time.time() - t0),
               "checks": [k.as_dict() for k in self.checks]}
        with open(os.path.join(self.out, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(rep, fh, indent=1, ensure_ascii=False)
        md = self.to_md(rep)
        with open(os.path.join(self.out, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(md)
        return rep, md

    @staticmethod
    def to_md(rep, cap=40):
        out = [f"# Verification {rep['chapter']}", "",
               f"`{rep['dir']}` -- HTML renderer: {rep['renderer']}, published to CDN: "
               f"{rep['published']}, generated {rep['generated']} ({rep['seconds']}s)", "",
               "| # | check | status | counts | summary |", "|---|---|---|---|---|"]
        for k in rep["checks"]:
            cnt = ", ".join(f"{v} {l}" for l, v in sorted(k["counts"].items()))
            st = {kk: vv for kk, vv in k["stats"].items()
                  if isinstance(vv, (int, float, str, bool)) and kk != "renderer"}
            out.append(f"| {k['id']} | {k['title']} | **{k['status']}** | {cnt or '-'} | "
                       f"{'; '.join(f'{a}={b}' for a, b in list(st.items())[:6])} |")
        out.append("")
        for k in rep["checks"]:
            out.append(f"## {k['id']}. {k['title']} -- {k['status']}")
            out.append("")
            order = {"FAIL": 0, "WARN": 1, "DESIGN": 2, "INFO": 3, "SKIP": 4}
            fs = sorted(k["findings"], key=lambda f: order.get(f["level"], 9))
            by = collections.Counter((f["level"], f["code"]) for f in fs)
            if by:
                out.append("Codes: " + ", ".join(f"{l} {c} x{v}" for (l, c), v in by.items()))
                out.append("")
            for f in fs[:cap]:
                out.append(f"- **{f['level']}** `{f['code']}` {f['msg']}".replace("\n", " "))
            if len(fs) > cap:
                out.append(f"- ... {len(fs) - cap} more in report.json")
            out.append("")
        return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter_id")
    ap.add_argument("--no-render", action="store_true", help="skip the headless print (part 7)")
    ap.add_argument("--no-cdn", action="store_true", help="do not fetch CDN links (part 6)")
    ap.add_argument("--dpi", type=int, default=60)
    ap.add_argument("--dir", help="verify a copy of the chapter folder (scratch); implies "
                    "--no-render, and cdn_publish.verify still reads the real folder")
    ap.add_argument("--out", help="report folder (default qa/verify/<id>)")
    a = ap.parse_args()
    v = Verifier(a.chapter_id, render=not (a.no_render or a.dir), cdn=not a.no_cdn, dpi=a.dpi,
                 cdir=a.dir, out=a.out)
    rep, md = v.run()
    print(f"== {rep['chapter']}  renderer={rep['renderer']}  published={rep['published']}  "
          f"({rep['seconds']}s)")
    for k in rep["checks"]:
        cnt = ", ".join(f"{v_} {l}" for l, v_ in sorted(k["counts"].items()))
        print(f"  [{k['status']:<4}] {k['id']} {k['title']:<52} {cnt}")
        for f in [f for f in k["findings"] if f["level"] in ("FAIL", "WARN")][:6]:
            print(f"         {f['level']} {f['code']}: {f['msg'][:170]}".replace("\n", " "))
    print(f"report -> {os.path.relpath(v.out, ROOT)}/report.md, report.json")
    if any(k["status"] == "FAIL" for k in rep["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
