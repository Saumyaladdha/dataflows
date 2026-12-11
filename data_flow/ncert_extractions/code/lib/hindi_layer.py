"""Read a Hindi NCERT page's text layer as Unicode, everywhere, by patching `Page.get_text`.

WHY. The Hindi books' text is set in Walkman-Chanakya, a pre-Unicode font (see lib/chanakya).
Some 35 call sites in 18 modules read the layer through `page.get_text(...)`; converting at each
one would be 35 chances to miss one. The patch converts the spans whose FONT is Chanakya and
nothing else, so a page without a Chanakya font goes straight to PyMuPDF's own method and every
English / Chemistry / Physics book is byte-for-byte unaffected.

WHAT IT RETURNS. "dict"/"rawdict"/"json"/"rawjson": the same structure with each Chanakya span's
text converted (the runs of one line are first rebalanced so a sign split into the next run
follows its letter); rawdict `chars` are re-spread evenly over the span's box. "text", "words"
and "blocks" are rebuilt from that converted dict. Other options pass through unchanged.

`install()` is idempotent; lib/__init__ calls it, so any module that imports from `lib` gets it.
"""
import json
import re

import pymupdf

from . import chanakya

_orig = pymupdf.Page.get_text
_has = {}


def _page_has_chanakya(page):
    try:
        key = (id(page.parent), page.parent.name, page.number)
    except Exception:                                   # noqa: BLE001
        return False
    hit = _has.get(key)
    if hit is None:
        try:
            hit = any(chanakya.is_chanakya(f[3]) for f in page.get_fonts(full=True))
        except Exception:                               # noqa: BLE001
            hit = False
        _has[key] = hit
    return hit


def _spread_chars(span, text):
    x0, y0, x1, y1 = span["bbox"]
    oy = span.get("origin", (x0, y1))[1]
    n = max(len(text), 1)
    w = (x1 - x0) / n
    return [{"c": c, "origin": (x0 + i * w, oy), "bbox": (x0 + i * w, y0, x0 + (i + 1) * w, y1),
             "synthetic": False} for i, c in enumerate(text)]


def convert_dict(d, raw=False):
    """Convert every Chanakya span of a get_text('dict'/'rawdict') result in place."""
    for b in d.get("blocks", []):
        for line in b.get("lines", []):
            spans = line.get("spans", [])
            if not any(chanakya.is_chanakya(s.get("font")) for s in spans):
                continue
            src = [("".join(c["c"] for c in s["chars"]) if raw else s.get("text", ""))
                   for s in spans]
            # rebalance only between ADJACENT Chanakya runs
            i = 0
            while i < len(spans):
                j = i
                while j + 1 < len(spans) and chanakya.is_chanakya(spans[j + 1].get("font")) \
                        and chanakya.is_chanakya(spans[i].get("font")):
                    j += 1
                if j > i:
                    src[i:j + 1] = chanakya.rebalance(src[i:j + 1])
                i = j + 1
            for s, t in zip(spans, src):
                if not chanakya.is_chanakya(s.get("font")):
                    continue
                u = chanakya.convert(t)
                if raw:
                    s["chars"] = _spread_chars(s, u)
                else:
                    s["text"] = u
    return d


_NUM = r"([-+]?(?:\d+\.?\d*|\.\d+))"
_TM = re.compile(r"(?<![\w.])" + r"\s+".join([_NUM] * 6) + r"\s+Tm\b")
_sheared = {}


def _sheared_origins(page):
    """Page-space origins of text set with a SLANTED text matrix (`a 0 c d e f Tm`, c != 0).

    WHY. The Hindi books set a Latin word inside a bold-italic heading in an upright Bookman
    and slant it with the text matrix: `15.1.3.2 Rh समूह` (BIO11H-ch15 p004) sets `Rh` in
    `Bookman,Bold` under `0.9787 0 0.2055 0.9787 243.36 635.04 Tm` -- printed italic, but
    PyMuPDF reports neither an italic font nor the italic flag, so the heading came out with
    `Rh` upright and `समूह` marked italic on its own. Only the page's own content stream is
    read, and only a matrix set directly (the origin must land on a span's origin to count).
    """
    try:
        key = (id(page.parent), page.parent.name, page.number)
    except Exception:                                   # noqa: BLE001
        return []
    hit = _sheared.get(key)
    if hit is None:
        hit = []
        try:
            raw = page.read_contents().decode("latin-1")
            for m in _TM.finditer(raw):
                a, b, c, d, e, f = (float(x) for x in m.groups())
                if abs(b) < 1e-3 and d > 0 and 0.1 <= c / d <= 0.6:
                    p = pymupdf.Point(e, f) * page.transformation_matrix
                    hit.append((p.x, p.y))
        except Exception:                               # noqa: BLE001
            hit = []
        _sheared[key] = hit
    return hit


def mark_sheared(page, d):
    """Flag italic (bit 2) every span that starts at a slanted text matrix (`_sheared_origins`)."""
    pts = _sheared_origins(page)
    if not pts:
        return d
    for b in d.get("blocks", []):
        for line in b.get("lines", []):
            for s in line.get("spans", []):
                o = s.get("origin")
                if o and any(abs(o[0] - x) < 0.5 and abs(o[1] - y) < 0.5 for x, y in pts):
                    s["flags"] = s.get("flags", 0) | 2
    return d


def _dict(page, raw, args, kw):
    kw = {k: v for k, v in kw.items() if k != "delimiters"}
    return mark_sheared(page, convert_dict(_orig(page, "rawdict" if raw else "dict", *args, **kw),
                                           raw=raw))


def _span_words(span, block_no, line_no, start_no):
    text = span["text"]
    x0, y0, x1, y1 = span["bbox"]
    n = max(len(text), 1)
    w = (x1 - x0) / n
    out, i = [], 0
    for part in text.split(" "):
        if part.strip():
            out.append((x0 + i * w, y0, x0 + (i + len(part)) * w, y1, part.strip(),
                        block_no, line_no, start_no + len(out)))
        i += len(part) + 1
    return out


def get_text(self, option="text", *args, **kw):
    opt = (option or "text").lower()
    if opt not in ("text", "words", "blocks", "dict", "rawdict", "json", "rawjson") \
            or not _page_has_chanakya(self):
        return _orig(self, option, *args, **kw)
    if opt in ("dict", "rawdict"):
        return _dict(self, opt == "rawdict", args, kw)
    if opt in ("json", "rawjson"):
        return json.dumps(_dict(self, opt == "rawjson", args, kw))
    d = _dict(self, False, args, kw)
    if opt == "text":
        out = []
        for b in d["blocks"]:
            if b.get("type", 0) != 0:
                continue
            for line in b["lines"]:
                out.append("".join(s["text"] for s in line["spans"]) + "\n")
        return "".join(out)
    if opt == "blocks":
        res = []
        for n, b in enumerate(d["blocks"]):
            if b.get("type", 0) != 0:
                continue
            t = "".join("".join(s["text"] for s in line["spans"]) + "\n" for line in b["lines"])
            res.append((*b["bbox"], t, n, 0))
        return res
    words = []                                           # "words"
    for bn, b in enumerate(d["blocks"]):
        if b.get("type", 0) != 0:
            continue
        for ln, line in enumerate(b["lines"]):
            k = 0
            for s in line["spans"]:
                ws = _span_words(s, bn, ln, k)
                words += ws
                k += len(ws)
    return words


def install():
    if pymupdf.Page.get_text is not get_text:
        pymupdf.Page.get_text = get_text
