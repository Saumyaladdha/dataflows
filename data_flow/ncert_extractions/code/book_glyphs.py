#!/usr/bin/env python3
"""The letters NCERT draws as OUTLINES inside a chemical structure, read back as text.

User, 2026-11-19, on the FIGC drawings: "the smiles generated looks different from the original
book figures, we need the exact same ... as they are in the ncert, do it for all the figures".

A structure's atom letters (C, H, O, D, OH, CH3, +) are filled vector paths in the NCERT PDFs, not
text -- only captions are text. The paper pipeline's lib/print_trace reads a structure from its
bonds AND its text labels; without the letters it saw a bare skeleton ("labels: skeleton only")
and could neither check a SMILES against the print nor draw the book's own geometry. Here each
outline is classified against the book's own font (the Bookman faces embedded in the chapter PDF,
plus Times and Georgia for the artwork that uses them) and handed to print_trace as a text glyph,
so the paper's vector match runs as it does for the NEET booklets: every atom, every label's H
count, the book's bond geometry.

A glyph is accepted only when it matches one template clearly better than any other; anything
else (an arrowhead, a wedge bond, a lone-pair dot) stays a path.
"""

import functools
import os

import numpy as np

#: what can be printed inside a structure
ALPHABET = "CHNODSPFIBrlRXKaMgieu0123456789+-()"
SIDE = 24                     # template raster side, pixels
ACCEPT = 0.55                 # minimum similarity of the best template
MARGIN = 0.08                 # ...and how much better than the second-best char


def _norm(mask):
    """A glyph mask cropped to its ink and scaled into SIDE x SIDE keeping its aspect."""
    from PIL import Image
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None, 0.0
    crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = crop.shape
    scale = (SIDE - 2) / max(h, w)
    img = Image.fromarray((crop * 255).astype("uint8")).resize(
        (max(1, round(w * scale)), max(1, round(h * scale))), Image.BILINEAR)
    out = np.zeros((SIDE, SIDE), dtype="float32")
    a = np.asarray(img, dtype="float32") / 255.0
    oy, ox = (SIDE - a.shape[0]) // 2, (SIDE - a.shape[1]) // 2
    out[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
    return out, w / float(h)


def _render_path(drawing, zoom=12.0):
    """The filled outline `drawing` (page.get_drawings item) as a boolean mask."""
    import pymupdf
    r = pymupdf.Rect(drawing["rect"])
    pad = 1.0
    doc = pymupdf.open()
    page = doc.new_page(width=r.width + 2 * pad, height=r.height + 2 * pad)
    shape = page.new_shape()
    off = pymupdf.Point(r.x0 - pad, r.y0 - pad)
    for it in drawing["items"]:
        if it[0] == "l":
            shape.draw_line(it[1] - off, it[2] - off)
        elif it[0] == "c":
            shape.draw_bezier(it[1] - off, it[2] - off, it[3] - off, it[4] - off)
        elif it[0] == "re":
            shape.draw_rect(pymupdf.Rect(it[1]) - (off.x, off.y, off.x, off.y))
        elif it[0] == "qu":
            q = it[1]
            shape.draw_quad(pymupdf.Quad(q.ul - off, q.ur - off, q.ll - off, q.lr - off))
    shape.finish(fill=(0, 0, 0), color=None, even_odd=bool(drawing.get("even_odd", True)),
                 closePath=True)
    shape.commit()
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False, colorspace=pymupdf.csGRAY)
    a = np.frombuffer(pix.samples, dtype="uint8").reshape(pix.height, pix.width)
    return a < 128


def _font_files(pdf_path):
    """(name, buffer) of the Bookman faces embedded in the chapter, then system serif faces."""
    import pymupdf
    out, seen = [], set()
    try:
        doc = pymupdf.open(pdf_path)
        for pno in range(len(doc)):
            for f in doc[pno].get_fonts():
                xref, name = f[0], f[3]
                if xref in seen or "Bookman" not in name or "Italic" in name:
                    continue
                seen.add(xref)
                try:
                    _n, ext, _t, buf = doc.extract_font(xref)
                except Exception:                                          # noqa: BLE001
                    continue
                if buf and ext in ("ttf", "cff", "otf", "pfa", "pfb"):
                    out.append((name, buf))
    except Exception:                                                      # noqa: BLE001
        pass
    for path in ("C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/georgia.ttf",
                 "C:/Windows/Fonts/cambria.ttc", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(path):
            with open(path, "rb") as fh:
                out.append((os.path.basename(path), fh.read()))
    return out


CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "steps", "FIGC",
                     "glyph_templates")


@functools.lru_cache(maxsize=8)
def templates(pdf_path):
    """{char: [(normalized mask, aspect), ...]} from every face that has the char (cached on disk:
    building them takes ~15 s and every figure check is its own process)."""
    import hashlib
    import pickle
    tag = hashlib.sha1(os.path.abspath(pdf_path).lower().encode()).hexdigest()[:16]
    cached = os.path.join(CACHE, tag + ".pkl")
    if os.path.exists(cached):
        with open(cached, "rb") as fh:
            return pickle.load(fh)
    out = _build_templates(pdf_path)
    os.makedirs(CACHE, exist_ok=True)
    tmp = cached + ".%d.tmp" % os.getpid()
    with open(tmp, "wb") as fh:
        pickle.dump(out, fh)
    os.replace(tmp, cached)
    return out


def _build_templates(pdf_path):
    import pymupdf
    out = {}
    for name, buf in _font_files(pdf_path):
        try:
            font = pymupdf.Font(fontbuffer=buf)
        except Exception:                                                  # noqa: BLE001
            continue
        for ch in ALPHABET:
            if not font.has_glyph(ord(ch)):
                continue
            doc = pymupdf.open()
            page = doc.new_page(width=80, height=80)
            tw = pymupdf.TextWriter(page.rect)
            try:
                tw.append((10, 60), ch, font=font, fontsize=48)
                tw.write_text(page)
            except Exception:                                              # noqa: BLE001
                continue
            pix = page.get_pixmap(alpha=False, colorspace=pymupdf.csGRAY)
            a = np.frombuffer(pix.samples, dtype="uint8").reshape(pix.height, pix.width) < 128
            m, aspect = _norm(a)
            if m is not None:
                out.setdefault(ch, []).append((m, aspect))
    return out


def classify(mask, tpl):
    """(char, score, second-best score) for one glyph mask."""
    m, aspect = _norm(mask)
    if m is None:
        return None, 0.0, 0.0
    best = {}
    for ch, items in tpl.items():
        for t, ta in items:
            inter = float(np.minimum(m, t).sum())
            union = float(np.maximum(m, t).sum()) or 1.0
            s = inter / union
            # the aspect ratio separates I from l from -, O from 0
            s *= min(aspect, ta) / max(aspect, ta) if ch not in "+" else 1.0
            if s > best.get(ch, 0.0):
                best[ch] = s
    if not best:
        return None, 0.0, 0.0
    ranked = sorted(best.items(), key=lambda kv: -kv[1])
    (c1, s1), s2 = ranked[0], (ranked[1][1] if len(ranked) > 1 else 0.0)
    return c1, s1, s2


def outline_glyphs(page, rect, pdf_path, body_size=10.0):
    """[(drawing, char, score)] for every filled outline in `rect` read as a letter.

    `rect` in PDF points. A fill larger than a capital letter at twice the body size is a shape
    (a ring circle, an arrowhead block), not a letter."""
    import pymupdf
    tpl = templates(pdf_path)
    R = pymupdf.Rect(rect)
    cands = []
    for d in page.get_drawings():
        if d.get("type") != "f":
            continue
        fill = d.get("fill")
        if fill is not None and min(fill[:3]) > 0.85:
            continue                                            # white
        r = pymupdf.Rect(d["rect"])
        if not R.intersects(r) or r.height > 2.0 * body_size or r.width > 2.2 * body_size:
            continue
        if max(r.width, r.height) < 0.6:
            continue                                            # a speck
        cands.append(d)
    if not cands:
        return []
    # A LONE-PAIR DOT (the ".." over an N, CHE11L-ch08-p276) is a fill well under letter height:
    # it stays the book's own dot -- read as a letter it came out "e"
    tall = sorted(max(pymupdf.Rect(d["rect"]).width, pymupdf.Rect(d["rect"]).height) for d in cands)
    letter = tall[(3 * len(tall)) // 4]
    out = []
    for d in cands:
        r = pymupdf.Rect(d["rect"])
        if max(r.width, r.height) < 0.4 * letter and abs(r.width - r.height) < 0.35 * max(r.width, r.height):
            continue
        mask = _render_path(d)
        ch, s1, s2 = classify(mask, tpl)
        if ch and s1 >= ACCEPT and s1 - s2 >= MARGIN:
            out.append((d, ch, round(s1, 3)))
    return out
