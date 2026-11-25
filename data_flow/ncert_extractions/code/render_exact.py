#!/usr/bin/env python3
"""Render a chapter EXACTLY as the book sets it: one positioned block per measured box.

    python code/render_exact.py BIO11L-ch01      -> .../chapter-exact.html

WHY THERE ARE TWO RENDERERS
---------------------------
`render_from_tree.py` reflows the semantic tree into a page. It is the right renderer for
reading, search, translation and a PYQ citing "1.2.1 Species, paragraph 2" -- and it can never
be pixel-exact, because reflow depends on the reader's font metrics, which are not the book's.

This renderer does the opposite and makes no attempt to be semantic. Every node is drawn at the
coordinates the book printed it at, absolutely positioned, with no flow at all. Nothing can
drift, overlap, overflow or move to another page, because nothing is being laid out -- it is
being PLACED.

Two external reviews of this pipeline, on two different chapters, reached the same conclusion
independently:

    Keep two linked representations: a semantic chapter tree for reading and search, and a
    page-layout representation for PDF-faithful rendering. The current HTML tries to recover
    the second from the first after the layout information has been discarded.

That is what this file is. The two renders come from ONE chapter.json and stay in step, because
the boxes and the `char_ranges` that place things here are the same ones the tree carries.

WHAT IT WILL NOT DO
-------------------
It refuses to place a box whose `src` is `estimated`. An estimated box is a reading-order guess
-- 0.10-0.90 wide, evenly subdivided -- and placing it confidently would put content in a
precise, wrong position, which is worse than not placing it. Chapters built from scans with no
a2l-layout-reader read therefore render nothing here, and say so.
"""

import argparse
import base64
import collections
import glob
import html as html_mod
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import book_design as design_lib   # noqa: E402

PT_MM = 25.4 / 72.0


def esc(s):
    return html_mod.escape(s or "", quote=True)


def is_tint(c):
    """True if this measured fill is a TINT a table can sit on, not ink and not bare paper.

    `_sample_fills` records the largest filled rect CONTAINING an element, and on a scanned book
    that is sometimes the standing watermark: BIO11L ch01's two tables both come back
    `table_fill: #000000`. Painted as the ground it would set the table solid black -- so a fill
    is used only when it reads as a tint, and anything darker falls back to the stylesheet's
    default. Measured tints in this corpus: #d1d3d4 and #e6e7e8 (physics tables), #00aeef (the
    physics header bar), #fef1e1 / #fdd9b0 (the biology peach).
    """
    c = (c or "").strip().lower()
    if not re.fullmatch(r"#[0-9a-f]{6}", c):
        return False
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    return 0.30 <= lum <= 0.985


def fig_src(n):
    """What this render DRAWS for a figure node, in priority order.

    `image` is the CDN url and `image_local` the crop cut from the page; both are the BOOK'S
    OWN artwork, which on a scanned book (every Physics page is a scan) is a raster of a raster.
    `image_drawn` is our own redraw of the same figure from a checked spec of primitives
    (`figp-figure-redrawer` writes the spec, `render_figure.py` draws it), so it is vector, has
    no page wash or watermark, and carries the labels as real text.

    The owner's rule: the CDN link is kept in `chapter.json` for reference and the REDRAW is
    what the chapter renders; a figure we cannot draw falls back to the CDN image, then to the
    local crop. So the redraw wins here and only here -- nothing about the data changes.
    """
    # (MERGE NOTE 2026-11-24: the exact page shows the BOOK'S OWN picture first -- every page
    # checked against the print in the PHY12L ch02-ch14 review was set that way, and the redraws
    # differ from the print (PHY12L ch01 p010's Fig. 1.4: blue halos, black for cyan). The redraw
    # stays in the JSON (`image_drawn`) and the Markdown, and is drawn only when there is no crop.)
    return n.get("image") or n.get("image_local") or n.get("image_drawn")


_SUB_CH, _SUP_CH = "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾"
_PLAIN = "0123456789+-=()"
# letter subscripts too: the book fonts have no glyph for `ₒ` (U+2092), so `R = Rₒ [1 + α (T – Tₒ)]`
# printed `R = R. [...]`, its subscript a dot (PHY11L ch10 exercise 10.3)
_SUB_LET, _SUB_LET_PLAIN = "ₐₑₒₓₔₕₖₗₘₙₚₛₜᵢᵣᵤᵥⱼ", "aeoxəhklmnpstiruvj"
_SUB_RUN = re.compile("[" + _SUB_CH + _SUB_LET + "]+")
_SUP_RUN = re.compile("[" + _SUP_CH + "]+")
_SUB_MAP = str.maketrans(_SUB_CH + _SUB_LET, _PLAIN + _SUB_LET_PLAIN)


def _scripts(html):
    """Unicode sub/superscript digits and combining under/overlines, set as real type.

    A floral formula is stored as the book prints it -- `K₍₅₎ C₍₅₎ A₅ G̲₍₂₎` -- and the
    body face has no glyphs for those characters, so a fallback font drew them at a different
    size and the line's fit shrank it into an unreadable smear (BIO11L ch05 p069). The text
    stays exactly as stored; only the page sets it with <sub>/<sup> and a drawn line.
    """
    # Lines over and under FIRST, while every character is still a character: after the scripts
    # the mark that followed `²` in `vₓ²̅` stood after `</sup>`, the `>` was taken as the barred
    # character, the tag broke, and (12.13)'s text spilled out of its formula as
    # `=v_y_2>=v_z^2>=...` across the page (PHY11L ch12 p006).
    html = re.sub("(.)[̲̱]", r'<u>\1</u>', html)
    html = re.sub("(.)[̅̄]",
                  r'<span style="text-decoration:overline">\1</span>', html)
    html = _SUB_RUN.sub(lambda m: "<sub>" + m.group(0).translate(_SUB_MAP) + "</sub>", html)
    html = _SUP_RUN.sub(lambda m: "<sup>" + m.group(0).translate(
        str.maketrans(_SUP_CH, _PLAIN)) + "</sup>", html)
    return html


# Set when a prose block carried inline `$...$` LaTeX, so the page loads KaTeX for it.
_INLINE_TEX = [False]
_PH = re.compile("\ue000\ue001*\ue002")


def _tex_width_em(tex):
    """A rough printed width of LaTeX, in em at its own size: a character half an em, scripts
    at seven-tenths, each command one character."""
    # (a space in the SOURCE takes no room in a formula -- only one inside \text does: counted
    # as half an em, p009's `= (0.25 kg × ... + 0.14 kg ×` read wider than its column and was
    # broken again although the book prints it as one line)
    t = re.sub(r"\\(?:text|mathrm|mathit|mathbf|operatorname)\{([^{}]*)\}",
               lambda m_: m_.group(1).replace(" ", "~"), tex or "")
    w, depth_sc = 0.0, []
    i = 0
    while i < len(t):
        c = t[i]
        if c == " ":
            i += 1
            continue
        if c == "~":
            w += 0.3
            i += 1
            continue
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", t[i:])
            name = m.group(1)
            i += len(m.group(0))
            w += 0.0 if name in (",", ";", "!", "left", "right") else (
                1.0 if name in ("quad",) else 2.0 if name == "qquad" else 0.5)
            continue
        if c in "^_" and i + 1 < len(t):
            if t[i + 1] == "{":
                j, d = i + 1, 0
                while j < len(t):
                    d += (t[j] == "{") - (t[j] == "}")
                    if d == 0:
                        break
                    j += 1
                w += 0.35 * len(re.sub(r"\\[A-Za-z]+|[{}]", "x", t[i + 2:j]))
                i = j + 1
            else:
                w += 0.35
                i += 2
            continue
        if c not in "{}&":
            w += 0.5
        i += 1
    return w


def _wrap_long_rows(tex, width_mm, size_pt=10.0):
    r"""A ROW WIDER THAN THE COLUMN IS BROKEN WHERE THE BOOK BREAKS IT: at an operator, the
    operator ending the line. A2S read PHY11L ch10 p010's `= (0.25 kg × 4.18 × 10^3 J kg^-1 K^-1
    + 0.14 kg × 0.386 × 10^3 J kg^-1 K^-1)(3 °C)` as one row; the book carries `0.386 × ...`
    onto a second line, and set as one the whole derivation shrank to 60% to fit. Rows holding a
    fraction or a \left...\right pair are left whole (a break could not fall inside them)."""
    if not tex or "\\begin{" in tex:
        return tex
    max_em = width_mm / (size_pt * PT_MM)
    rows = re.split(r"\\\\", tex)
    out = []
    for row in rows:
        if (_tex_width_em(row) <= 1.08 * max_em
                or re.search(r"\\(?:d?frac|left|right|sqrt|over)\b", row)):
            out.append(row)
            continue
        # (each word its own \text{} and the space BETWEEN them a math space, `\ `: a space at
        # the end of a \text{} is dropped, and PHY11L ch14 p009's `(mass of one mole of air)`
        # printed `(massofonemoleofair)`)
        # A PHRASE IN WORDS breaks between its words, as the book breaks it: PHY11L ch10 p012's
        # `Heat required to raise temperature of ice` / `water to final temperature = m_I s_w
        # ...` was one \text{}, no break could fall in it, and the whole answer shrank to fit
        row = re.sub(r"\\text\{([^{}]*)\}",
                     lambda m_: ("".join("\\text{" + w_ + "}\\ " for w_ in m_.group(1).split()[:-1])
                                 + "\\text{" + m_.group(1).split()[-1] + "}")
                     if len(m_.group(1).split()) >= 4 else m_.group(0), row)
        # operators at brace depth 0, and the end of each word set as text, where a break may fall
        cuts, d = [], 0
        for m_ in re.finditer(r"\\text\{[^{}]*\}\\ |[{}]|\\times|\\cdot|[+=]", row):
            tok = m_.group(0)
            if tok.startswith("\\text{"):
                if d == 0:
                    cuts.append(m_.end())
                continue
            if tok == "{":
                d += 1
            elif tok == "}":
                d -= 1
            elif d == 0 and m_.start() > 0:
                cuts.append(m_.end())
        pieces, start = [], 0
        while _tex_width_em(row[start:]) > 1.08 * max_em:
            # (never a stub: a cut leaving under a third of the line -- the lone `=` of
            # `= (0.30 kg) ...` -- is no break the book makes)
            ok = [c for c in cuts if c > start and 0.33 * max_em <= _tex_width_em(row[start:c]) <= max_em]
            if not ok:
                break
            pieces.append(row[start:ok[-1]].strip())
            start = ok[-1]
        pieces.append(row[start:].strip())
        out.extend([pieces[0]] + ["\\qquad " + p_ for p_ in pieces[1:]])
    return " \\\\ ".join(r.strip() for r in out)


def _katex_safe(tex):
    r"""LaTeX KaTeX will parse. A SPACE CARRYING A SCRIPT -- A2S writes `27\,^{\circ}\text{C}` for
    "27 °C" -- is a parse error in KaTeX ("Got group of unknown type: 'internal'"), and the whole
    formula printed blank: PHY11L ch10 p006's Example 10.2 answer showed `Answer` and nothing under
    it. The script is given an empty base after the space, which sets identically."""
    return re.sub(r"(\\[,;:!> ]|\\q?quad)\s*(?=[\^_])", r"\1{}", tex or "")


def marked(body, marks, breaks=()):
    """`_marked`, with inline `$...$` LaTeX typeset. A2 writes inline maths in prose as LaTeX
    (`where the symbol $\\lim_{\\Delta t \\to 0}$ stands for ...`); only table cells typeset it,
    so prose printed the dollars and backslashes (PHY11L ch03 p014's range, PHY11O ch03 p005).
    Each `$...$` is held as a same-length placeholder while the marks are applied -- so every
    other mark keeps its offsets -- then becomes a KaTeX span."""
    texs = []
    if body and "$" in body:
        def _hold(m_):
            texs.append(m_.group(1))
            return "\ue000" + "\ue001" * (len(m_.group(0)) - 2) + "\ue002"
        held = re.sub(r"\$([^$\n]+?)\$", _hold, body)
        if texs:
            spans = [(m_.start(), m_.end()) for m_ in _PH.finditer(held)]
            marks = [mk for mk in marks or []
                     if not any(mk["from"] < e and mk["to"] > s_ for s_, e in spans)]
            breaks = [b for b in breaks or () if not any(s_ < b < e for s_, e in spans)]
            body = held
    html = _marked(body, marks, breaks)
    if texs:
        _INLINE_TEX[0] = True
        it = iter(texs)

        def _span(_m):
            t = next(it, "")
            # (a formula the book STACKS inside its sentence -- PHY12L ch07 p008's `relation
            # i = dq/dt` -- is read as `\displaystyle`, and set at the text's own size)
            cls_ = "tex dtex" if t.lstrip().startswith(r"\displaystyle") else "tex"
            return f'<span class="{cls_}" data-tex="{esc(_katex_safe(t))}">{esc(t)}</span>'
        html = _PH.sub(_span, html)
    return html


def _marked(body, marks, breaks=()):
    """The body with its character-offset marks as real tags, and a line break before each
    offset in `breaks` -- where the book started a new printed line."""
    breaks = {b for b in breaks if 0 < b < len(body)}
    if not marks and not breaks:
        return _scripts(esc(body))
    cuts = sorted({0, len(body)} | {m["from"] for m in marks} | {m["to"] for m in marks}
                  | breaks)
    out = []
    for a, b in zip(cuts, cuts[1:]):
        if b <= a:
            continue
        if a in breaks:
            out.append("<br>")
        here = [m for m in marks if m["from"] <= a and m["to"] >= b]
        piece = _scripts(esc(body[a:b]))
        for m in here:
            # `2123/2123` stacked, as the book sets the dental formula (BIO11O ch16 p258).
            if m.get("frac") and "/" in piece:
                num, den = piece.split("/", 1)
                piece = f'<span class="frac"><span>{num}</span><span>{den}</span></span>'
            if m.get("sub"):
                piece = f"<sub>{piece}</sub>"
            if m.get("sup"):
                piece = f"<sup>{piece}</sup>"
            if m.get("i"):
                piece = f"<i>{piece}</i>"
            if m.get("b"):
                piece = f"<b>{piece}</b>"
            if m.get("sc"):
                piece = f'<span class="sc">{piece}</span>'
            # Coloured type (BIO12L ch05 p097 prints the inserted `B`, `BI`, `BIG` red).
            if re.fullmatch(r"#[0-9a-fA-F]{6}", str(m.get("color") or "")):
                piece = f'<span style="color:{m["color"]}">{piece}</span>'
        out.append(piece)
    return "".join(out)


def _q_full_text(n, accent="#00aeef"):
    """A question as ONE text -- `13.11 Figures 13.20 correspond ... (a) ... (b) ...` -- and its
    marks, the number bold in the book's accent. `build_chapter_json._q_full_text` forms the
    same text, so `q_line_geom`'s offsets index it."""
    num = (n.get("number") or "").strip()
    text = (num + " ") if num else ""
    marks = [{"from": 0, "to": len(num), "b": True, "color": accent}] if num else []
    for t, mk in [(n.get("body") or "", n.get("marks") or [])] + [
            (p.get("body") or "", p.get("marks") or []) for p in n.get("parts") or []
            if not (p.get("page_file") and n.get("page_file") and p["page_file"] != n["page_file"])]:
        if not t:
            continue
        if text and not text.endswith(" "):
            text += " "
        at = len(text)
        text += t
        marks += [dict(m, **{"from": m["from"] + at, "to": m["to"] + at}) for m in mk]
    return text, marks


def _is_formula_seg(seg):
    return "=" in seg and not re.search(r"[A-Za-z]{4,}", seg)


def _q_lines(body, marks, starts, first):
    """The question's text as the book's own lines (`line_starts`, `_book_line_starts`): each a
    block, justified to the measure but for a paragraph's last line, a word broken over a line
    end hyphenated as printed. The first line keeps the number or label (`first`) and the
    hanging indent; a set-apart formula line is indented as `_q_marked` sets it."""
    out, at = [], 0
    pieces = []                                      # (from, to, formula, last_of_para)
    for seg in body.split("\n"):
        end = at + len(seg)
        if _is_formula_seg(seg) and at > 0:
            pieces.append((at, end, True, True))
        else:
            cuts = [at] + [s for s in starts if at < s < end] + [end]
            for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
                pieces.append((a, b, False, k == len(cuts) - 2))
        at = end + 1
    for k, (a, b, formula, last) in enumerate(pieces):
        seg = body[a:b]
        sub = [{**mk, "from": max(mk["from"], a) - a, "to": min(mk["to"], b) - a}
               for mk in marks or [] if min(mk["to"], b) > max(mk["from"], a)]
        html = marked(seg.rstrip() if not formula else seg, sub)
        # a word the book broke over the line end: `tempera-` / `ture`
        if (not formula and not last and b < len(body) and seg[-1:].isalpha()
                and body[b:b + 1].isalpha()):
            html += "-"
        if k == 0:
            html = first(html)
        if formula:
            out.append(f'<span style="display:block;text-indent:0;text-align:left;'
                       f'margin:1.5pt 0 1.5pt 15mm">{html}</span>')
        else:
            ind = "" if k == 0 else "text-indent:0;"
            align = ("text-align:justify;text-align-last:left" if last
                     else "text-align:justify;text-align-last:justify")
            # one book line, never wrapped: a line a touch wide in the substitute face is
            # tightened by `unclip` (11.4's `... at standard temperature` wrapped `temperature`)
            out.append(f'<span class="qln" style="display:block;white-space:nowrap;{ind}{align}">'
                       f'{html}</span>')
    return "".join(out)


def _q_marked(body, marks, starts=None, first=None):
    """A question's text, a formula the book set on a line of its own (`_set_apart_formulas`
    put line breaks round it) drawn centred on its own line: PHY11L ch10 10.3's
    `R = Ro [1 + α (T – To)]`, 10.4(c)'s `tc = T – 273.15`."""
    first = first or (lambda h: h)
    if starts and body:
        return _q_lines(body, marks, [s for s in starts if 0 < s < len(body)], first)
    if "\n" not in (body or ""):
        return first(marked(body, marks))
    out, at = [], 0
    for seg in body.split("\n"):
        end = at + len(seg)
        sub = [{**mk, "from": max(mk["from"], at) - at, "to": min(mk["to"], end) - at}
               for mk in marks or [] if min(mk["to"], end) > max(mk["from"], at)]
        html = marked(seg, sub)
        if "=" in seg and not re.search(r"[A-Za-z]{4,}", seg):
            # indented, not centred: the book starts it ~42pt in from the question's text
            # (10.3's `R = Ro ...` at x 182 against the text's 140)
            out.append(f'<span style="display:block;text-align:left;margin:1.5pt 0 1.5pt 15mm">'
                       f'{html}</span>')
        else:
            out.append(html + " ")
        at = end + 1
    return first("".join(out).rstrip())


def _walk(nodes):
    for n in nodes:
        yield n
        if n.get("children"):
            yield from _walk(n["children"])


# The faces NCERT prints with, mapped to what a browser can draw. The book's own fonts are not
# shipped, so each maps to its nearest metric family: AvantGarde (the unit openers) is a
# geometric sans; Bookman is the body serif the stylesheet already defaults to.
_SANS_FACES = ("AvantGarde", "CenturyGothic", "Century Gothic", "Gothic", "Futura")
# Single quotes: this goes inside a double-quoted style attribute, which a `"` would end early.
_SANS_STACK = "NcertDisplay,'URW Gothic','Century Gothic','Avant Garde Gothic',Futura,sans-serif"


def _cell(text, italics):
    """A table cell, with the fragments the page printed in italic set in italic."""
    out = esc(text)
    for frag in sorted(italics, key=len, reverse=True):
        e = esc(frag)
        if e in out and f"<i>{e}" not in out:
            out = out.replace(e, f"<i>{e}</i>")
    return out


def _join_items(items):
    """(text, marks) for list items joined one per line as `N. body`, marks re-based."""
    parts, marks, at = [], [], 0
    for it in items:
        lead = f'{it["number"]}. ' if it.get("number") else ""
        # an item's own printed line breaks are not new items: kept, PHY11L ch13 p004's (ii)
        # set each of its nine lines as a row of its own, spaced down the column (same length,
        # so the marks' offsets hold)
        body = (it.get("body") or "").replace("\n", " ")
        for m in it.get("marks") or []:
            marks.append({**m, "from": m["from"] + at + len(lead),
                          "to": m["to"] + at + len(lead)})
        parts.append(lead + body)
        at += len(lead) + len(body) + 1
    return "\n".join(parts), marks


def _items_html(text, marks, pitch_mm=None, bullet=False, hang_mm=None):
    """Each `N. body` / `(i) body` / `(a) body` line as its own row with a hanging marker,
    marks sliced to the row. `pitch_mm`: the book's measured line pitch -- the stylesheet's 1.2mm
    gap under each row made BIO12L ch04 p010's three items 1.9mm deeper than their box, and the
    fit script shrank them to 8pt. `hang_mm`: where a bulleted row's text starts, measured from
    the bullet at the box's left edge (BIO11L ch12 p161: 18pt)."""
    css = [f"margin:0;line-height:{pitch_mm:.2f}mm"] if pitch_mm else []
    if bullet and hang_mm:
        css.append(f"padding-left:{hang_mm:.2f}mm")
    row_css = f' style="{";".join(css)}"' if css else ""
    ln_css = ' style="text-align:left"' if bullet and hang_mm else ""
    rows, at = [], 0
    for line in text.split("\n"):
        # (`10.6`, chapter.question, is ONE number: matched as `10.` it printed `10. 6 A steel
        # tape ...`, the question's own number split, PHY11L ch10 p023)
        m = re.match(r"^(\d{1,2}\.\d{1,2}(?=\s)|\d{1,2}\.|\((?:[ivx]+|[a-z])\))\s*", line)
        # a bulleted list (`marker` on the node, BIO11L ch10): the book's bullet hangs on each row
        lead = m.group(1) if m else ("●" if bullet else "")
        start = at + (len(m.group(0)) if m else 0)
        end = at + len(line)
        sub = [{**mk, "from": max(mk["from"], start) - start, "to": min(mk["to"], end) - start}
               for mk in marks if min(mk["to"], end) > max(mk["from"], start)]
        # (a number of four characters, `10.6`, needs a wider hang than `6.`: in the 6.5mm one
        # the question ran into it, `10.6A steel tape`)
        if len(lead) >= 4 and not (bullet and hang_mm):
            wide = 2.0 * len(lead) + 1.2
            row_css_ = (row_css[:-1] + f";padding-left:{wide:.1f}mm\"" if row_css
                        else f' style="padding-left:{wide:.1f}mm"')
            ln_css_ = f' style="width:{wide - 0.3:.1f}mm"'
        else:
            row_css_, ln_css_ = row_css, ln_css
        # the lead keeps its own marks: `10.6` is bold blue in the book, and its mark was sliced
        # away with the number, so 10.6-10.20 printed plain black (PHY11L ch10 p023)
        lead_mk = [{**mk, "from": max(mk["from"], at) - at, "to": min(mk["to"], at + len(lead)) - at}
                   for mk in marks if m and min(mk["to"], at + len(lead)) > max(mk["from"], at)]
        lead_html = marked(lead, lead_mk) if lead_mk else esc(lead)
        rows.append(f'<div class="li"{row_css_}><span class="ln"{ln_css_}>{lead_html}</span>'
                    f'{marked(text[start:end], sub)}</div>')
        at = end + 1
    return "".join(rows)


def _face(font):
    """CSS for a PDF font name -- family, weight and style -- or "" for the default body face."""
    if not font:
        return ""
    css = ""
    # A SCRIPT FACE: PHY12L ch06 sets `Experiment 6.1` in BallroomTango, a brush script; set in
    # the body face it read as plain text. The nearest widely available faces of its class.
    if any(k in font for k in ("BallroomTango", "Crazy1")):
        return (";font-family:'Apple Chancery','Snell Roundhand','Lucida Calligraphy',"
                "'Segoe Script','Brush Script MT',cursive;font-weight:400")
    if any(k in font for k in _SANS_FACES):
        css += f";font-family:{_SANS_STACK}"
    elif any(k in font for k in ("Arial", "Helvetica")):
        css += ";font-family:Arial,Helvetica,sans-serif"
    css += ";font-weight:" + ("700" if re.search(r"Demi|Bold|Heavy|Black", font) else "400")
    if re.search(r"Italic|Oblique", font):
        css += ";font-style:italic"
    return css


# FIT EACH BLOCK TO THE HEIGHT THE BOOK PRINTED IT AT.
#
# Positions are measured; the type that fills them is not quite the book's. NCERT sets its body
# in Bookman Light, and no free font has its metrics: TeX Gyre Bonum (Bookman regular) and
# Georgia both set wider, so a paragraph the book prints on 2 lines took 3 and its last line
# printed over the next block -- `living or non-living?` on top of `Virus means venom` on BIO11L
# ch02 p020, and the same on most dense pages. An absolutely positioned block cannot push its
# neighbour down, so the only correct fix is for the block to take the room it was measured in.
#
# Each block carries `data-h`, its measured height. Once the fonts have loaded, a block taller
# than that is tightened in small steps -- word spacing first (the book's own tool), then
# letter-spacing, then size -- until it fits, with a floor so nothing becomes unreadable. Nothing moves; the
# type is only ever adjusted inside the box the book gave it.
_FIT_JS = """<script>
(function(){
  var MM = 96 / 25.4;
  function fit(el){
    var want = parseFloat(el.dataset.h) * MM * (el.dataset.wfit ? 1.15 : 1) + 1.5;
    if (!(want > 0) || el.offsetHeight <= want) return;
    var fs = parseFloat(getComputedStyle(el).fontSize), base = fs, ls = 0;
    // A GROUP OF QUESTIONS GIVES UP LEADING FIRST. Each question carries its own measured
    // pitch, and the gaps between questions are where a group overruns; closing word spacing
    // first ran `Mangifera Indica` together on BIO11L ch01 p009 while the leading stayed loose.
    if (el.classList.contains('grpbox')) {
      var k = 1.0;
      while (el.offsetHeight > want && k > 0.88) {
        k -= 0.01;
        el.querySelectorAll('.grp').forEach(function(g){
          if (!g.dataset.lh) g.dataset.lh = parseFloat(getComputedStyle(g).lineHeight);
          g.style.lineHeight = (g.dataset.lh * k) + 'px';
        });
      }
    }
    var ws = -0.7;
    while (el.offsetHeight > want && ws > -1.3) { ws -= 0.1; el.style.wordSpacing = ws + 'pt'; }
    // ...then LEADING, before letters or size: a pitch measured off lines a hat or a script
    // opened up (PHY11L ch03 p006, 14pt where the book's text runs 12.7) is the paragraph's
    // excess, and closing it keeps the book's type size.
    if (!el.classList.contains('eqtex') && !el.classList.contains('grpbox')) {
      var lh0 = parseFloat(getComputedStyle(el).lineHeight), lh = lh0;
      while (lh0 > 0 && el.offsetHeight > want && lh > lh0 * 0.88) {
        lh -= lh0 * 0.01; el.style.lineHeight = lh + 'px';
      }
    }
    while (el.offsetHeight > want && ls > -0.3) { ls -= 0.05; el.style.letterSpacing = ls + 'pt'; }
    // A TYPESET EQUATION SHRINKS AS FAR AS ITS BOX NEEDS. KaTeX sets integrals and stacked
    // fractions taller than the book's text-size formulas: PHY11L ch02 p006's three-line
    // integral derivation ran down over `The advantage of this method ...`. Prose stops at 86%.
    // (prose to 75%, not 86%: a block still too deep at 86% printed its last lines over the
    // block under it -- PHY11O ch14 p004's Answer list, set beside its equations -- and type a
    // little smaller is the lesser fault; the PAGE_OVERFLOW check allows 72%)
    var floor = el.classList.contains('eqtex') ? 0.55 : 0.75;
    while (el.offsetHeight > want && fs > base * floor) {
      fs -= base * 0.01; el.style.fontSize = fs + 'px';
      el.querySelectorAll('.grp').forEach(function(g){
        g.style.fontSize = (parseFloat(getComputedStyle(g).fontSize) * 0.99) + 'px';
      });
    }
  }
  // NO TEXT IS EVER CLIPPED. A placed line holds exactly the words the book printed on it,
  // in a font with the book's own widths; if a line still does not fit its box (a substitute
  // glyph, a symbol), it is tightened -- spacing, then size -- until every word shows. A line
  // running off the sheet and losing its last words is the one outcome this page must never
  // produce, so this runs on every placed line, whatever else the page does.
  // WORD SPACE FIRST, THEN A LITTLE SIZE, LETTERS LAST: tightening letters first to -0.6pt ran
  // PHY11L ch06 p007's `geometric centres and have coordinates (½,½), ...` together into one word.
  function unclip(el){
    var ls = 0, ws = 0, fs = parseFloat(getComputedStyle(el).fontSize), base = fs;
    // (a line holding a FORMULA may overhang by KaTeX's own trailing strut, about 2px whatever
    // the size: PHY12L ch08 p006's `sinusoidally with z. ... fields E_x` fit its measure to the
    // pixel, yet that overhang drove it down to three-quarters size)
    var tol = el.querySelector('.katex') && !el.classList.contains('eqtex') ? 3 : 1;
    while (el.scrollWidth > el.clientWidth + tol && ws > -1.2) { ws -= 0.1; el.style.wordSpacing = ws + 'pt'; }
    while (el.scrollWidth > el.clientWidth + tol && fs > base * 0.88) { fs -= base * 0.01; el.style.fontSize = fs + 'px'; }
    while (el.scrollWidth > el.clientWidth + tol && ls > -0.3) { ls -= 0.05; el.style.letterSpacing = ls + 'pt'; }
    // (a chapter title may give more: set in a wider substitute face, PHY11L ch06's `Systems
    // of Particles and Rotational Motion` ran past its band at three-quarters)
    var floor = el.classList.contains('ct') ? 0.55 : 0.75;
    while (el.scrollWidth > el.clientWidth + tol && fs > base * floor) { fs -= base * 0.01; el.style.fontSize = fs + 'px'; }
  }
  // A TABLE STAYS INSIDE THE WIDTH THE BOOK GAVE IT. The book fits Table 4.2's nine columns
  // (BIO11L ch04 p051) into its measure by hyphenating `Organi-sation` and `Segmen-tation`;
  // with no hyphenation dictionary the grid ran past the page edge and lost its last column.
  // Cell padding gives way first, then spacing, then size -- the same order as a line.
  function fitTable(el){
    var t = el.querySelector('table.grid');
    if (!t) return;
    // The grid gets the box's depth less its caption AS SET: a two-line caption (Table 9.1,
    // BIO11L ch09 p105) left a grid sized for one line, and the last row fell onto the footnote.
    var cap = el.querySelector('.tcap');
    if (el.dataset.boxh && t.style.height) {
      var room = parseFloat(el.dataset.boxh) * MM - (cap ? cap.offsetHeight + 8 : 0);
      if (room > 20) t.style.height = (room / MM) + 'mm';
    }
    var cells = t.querySelectorAll('th,td'), pad = 1.2, ls = 0;
    var fs = parseFloat(getComputedStyle(t).fontSize), base = fs;
    while (t.offsetWidth > el.clientWidth + 1 && pad > 0.5) {
      pad -= 0.1;
      cells.forEach(function(c){ c.style.paddingLeft = c.style.paddingRight = pad + 'mm'; });
    }
    while (t.offsetWidth > el.clientWidth + 1 && ls > -0.3) { ls -= 0.05; t.style.letterSpacing = ls + 'pt'; }
    while (t.offsetWidth > el.clientWidth + 1 && fs > base * 0.8) { fs -= base * 0.01; t.style.fontSize = fs + 'px'; }
    // ...and inside the DEPTH: narrower columns wrap more, and the grid then ran over the foot
    // (Table 9.1, BIO11L ch09 p105, over its own `* Adapted from` footnote). The book's rows are
    // tight: row padding and leading give way first, then the size.
    var want = parseFloat(t.style.height) * MM + 1.5;
    var vp = 0.5, lh = 1.2;
    while (want > 0 && t.offsetHeight > want && vp > 0.1) {
      vp -= 0.1;
      cells.forEach(function(c){ c.style.paddingTop = c.style.paddingBottom = vp + 'mm'; });
    }
    while (want > 0 && t.offsetHeight > want && lh > 1.02) { lh -= 0.03; t.style.lineHeight = lh; }
    while (want > 0 && t.offsetHeight > want && fs > base * 0.75) {
      fs -= base * 0.01; t.style.fontSize = fs + 'px';
    }
    // ...and depth to SPARE goes to every row, as the book spaces them. Left to the browser, a
    // fixed-height table gave it all to the last row: Table 17.1 (BIO11O ch17 p272) printed its
    // two rows and then an empty ruled band where the book has none.
    // Only a MODEST spare: a box measured far past the table (Table 9.1, BIO11O ch09 p143, ran
    // to the foot of the column) is wrong, and spreading into it set the rows over Table 9.2 --
    // there the grid keeps its own depth.
    if (want > 0) {
      var h0 = t.style.height, trs = t.querySelectorAll('tr');
      t.style.height = '';
      var natural = t.offsetHeight, spare = parseFloat(h0) * MM - natural;
      if (spare > natural) return;
      if (spare > 1 && trs.length) {
        var hs = Array.prototype.map.call(trs, function(r){ return r.offsetHeight; });
        trs.forEach(function(r, i){ r.style.height = (hs[i] + spare / trs.length) + 'px'; });
      }
      t.style.height = h0;
    }
  }
  // A QUESTION STARTS NO HIGHER THAN THE BOOK STARTED IT. Spread evenly (`space-between`), a
  // page of questions shares its slack equally; the book does not -- PHY11L ch05 p021 leaves a
  // line and a half above 5.18 beside Fig. 5.15, so spread evenly 5.19 rose a line and its third
  // line ran across the figure's caption. Each question carries its printed top (`data-bt`, mm
  // below the group's top): the group flows from the top and a question set higher than that is
  // moved down to it -- spending only the slack the group has (its measured depth less its
  // content), top question first, so nothing is pushed past the group's foot.
  function pin(box){
    var qs = box.querySelectorAll(':scope > .grp[data-bt]');
    var last = box.lastElementChild;
    if (!qs.length || !last) return;
    var jc = box.style.justifyContent;
    box.style.justifyContent = 'flex-start';
    var slack = parseFloat(box.dataset.h) * MM - (last.offsetTop + last.offsetHeight);
    var moved = false;
    qs.forEach(function(q){
      var cur = q.offsetTop, d = Math.min(parseFloat(q.dataset.bt) * MM - cur, slack);
      if (d > 1) { q.style.marginTop = d + 'px'; slack -= d; moved = true; }
    });
    if (!moved) box.style.justifyContent = jc;
  }
  function run(){
    document.querySelectorAll('.blk.tbl').forEach(fitTable);
    // A TYPESET FORMULA IS AS WIDE AS THE BOOK PRINTED IT (`data-bw`, measured off the page):
    // KaTeX at 1.15em sets about a fifth wider than the book's type, so a formula with room to
    // spare -- PHY11L ch08 p008's `p = hρg = 3000 m × 1000 kg m^-3 × 10 m s^-2` -- printed
    // larger than the prose round it while its neighbours, held to their boxes, printed smaller.
    // Shrink only (a measured box may hold the number too), and never by more than a fifth.
    // ...and an UNNUMBERED formula -- its measured box is the formula alone -- is set to that
    // width both ways: held to its rows' measured depth, `p = hρg = ...` (KaTeX's struts stand
    // taller than the book's rows) printed at 87% of the book's width. Its depth may then run
    // 15% past the box (`fit`), the book's rows being shallower than KaTeX's, not its type.
    document.querySelectorAll('.blk.eqtex[data-bw]').forEach(function(el){
      var k = el.querySelector('.katex');
      if (!k) return;
      var target = parseFloat(el.dataset.bw) * MM, w = k.getBoundingClientRect().width;
      if (!(w > 0)) return;
      var fs = parseFloat(getComputedStyle(el).fontSize);
      if (!el.querySelector('.eqn')) {
        el.style.fontSize = Math.min(Math.max(fs * target / w, fs * 0.85), fs * 1.2) + 'px';
        el.dataset.wfit = '1';
        return;
      }
      if (w <= target * 1.03) return;
      el.style.fontSize = Math.max(fs * target / w, fs * 0.8) + 'px';
    });
    document.querySelectorAll('[data-h]').forEach(fit);
    // A SIDEWAYS LINE FITS ITS MEASURED LENGTH: PHY12L ch06 p017's margin URL, set in the
    // substitute face, ran up past its line over the running head's tab. Letters, then size.
    document.querySelectorAll('.rotln, .blk[style*="writing-mode:vertical"][style*="nowrap"]').forEach(function(el){
      var fs = parseFloat(getComputedStyle(el).fontSize), base = fs, ls = 0;
      while (el.scrollHeight > el.clientHeight + 1 && ls > -0.4) { ls -= 0.05; el.style.letterSpacing = ls + 'pt'; }
      while (el.scrollHeight > el.clientHeight + 1 && fs > base * 0.75) { fs -= base * 0.01; el.style.fontSize = fs + 'px'; }
    });
    document.querySelectorAll('.blk.grpbox[data-h]').forEach(pin);
    // A physics equation's box is its column's measure (render), so it shrinks only when the
    // formula is wider than the column.
    document.querySelectorAll('.blk.ln, .blk[style*="nowrap"], .blk.eqtex, .qln').forEach(unclip);
    // A TYPESET FORMULA FITS LEFT OF ITS NUMBER. The flex box's own overflow never counted the
    // number's 11mm: PHY11L ch03 p010's `a = Δv/Δt = ... î + Δv_y/Δt ĵ` ran under (3.31a).
    document.querySelectorAll('.blk.eqtex').forEach(function(el){
      var k = el.querySelector('.katex');
      if (!k) return;
      var cs = getComputedStyle(el);
      var avail = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 2;
      var fs = parseFloat(cs.fontSize), base = fs;
      while (k.getBoundingClientRect().width > avail && fs > base * 0.6) {
        fs -= base * 0.01; el.style.fontSize = fs + 'px';
      }
    });
    // An equation stands centred on the glyph box the book printed it in (`data-bh`): set
    // taller than its glyphs, it grows into the space above and below in equal shares.
    document.querySelectorAll('.blk.eqtex[data-bh]').forEach(function(el){
      var d = el.offsetHeight - parseFloat(el.dataset.bh) * MM;
      // ...never further up than the free space above it (`data-up`)
      if (d > 0) el.style.marginTop = (-Math.min(d / 2, parseFloat(el.dataset.up || 0) * MM)) + 'px';
      // ...and its INK never above that either: the tall brackets round 1/m in PHY11L ch11
      // p006's s = (1/m) dQ/dT reach past the formula's own box, over the line above it
      var k = el.querySelector('.katex');
      if (!k) return;
      var top = Infinity;
      k.querySelectorAll('span, svg').forEach(function(s){
        if (s.tagName === 'SPAN' && s.children.length) return;
        if (s.tagName === 'SPAN' && !(s.textContent || '').trim()) return;
        var q = s.getBoundingClientRect();
        if (q.width > 0 && q.height > 0) top = Math.min(top, q.top);
      });
      if (top === Infinity) return;
      var room = el.getBoundingClientRect().top - parseFloat(el.style.marginTop || 0)
                 - parseFloat(el.dataset.up || 0) * MM;
      if (top < room) el.style.marginTop = (parseFloat(el.style.marginTop || 0) + (room - top)) + 'px';
    });
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(run); else run();
})();
</script>"""


# LaTeX that plain text cannot set: fractions, words above/below a formula, labelled arrows.
# An enzyme over (and a condition under) a reaction arrow: the book draws the arrow as long
# as its label. As `\overset{Lipases}{\longrightarrow}` KaTeX set a fixed short arrow under a
# label at script size, and `Carboxypeptidase` under the protein arrow at full size (BIO11O
# ch16 p263). `\xrightarrow[under]{over}` stretches the arrow and sets both labels alike.
_ARG = r"\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}"
_ARROW = {"longrightarrow": "xrightarrow", "rightarrow": "xrightarrow",
          "longleftarrow": "xleftarrow", "leftarrow": "xleftarrow",
          "rightleftharpoons": "xrightleftharpoons"}


def _stretch_arrows(tex):
    arrow = r"\{\\(" + "|".join(_ARROW) + r")\}"
    tex = re.sub(r"\\overset" + _ARG + r"\{\\underset" + _ARG + arrow + r"\}",
                 lambda m: f"\\{_ARROW[m.group(3)]}[{m.group(2)}]{{{m.group(1)}}}", tex)
    tex = re.sub(r"\\underset" + _ARG + r"\{\\overset" + _ARG + arrow + r"\}",
                 lambda m: f"\\{_ARROW[m.group(3)]}[{m.group(1)}]{{{m.group(2)}}}", tex)
    tex = re.sub(r"\\overset" + _ARG + arrow,
                 lambda m: f"\\{_ARROW[m.group(2)]}{{{m.group(1)}}}", tex)
    return re.sub(r"\\underset" + _ARG + arrow,
                  lambda m: f"\\{_ARROW[m.group(2)]}[{m.group(1)}]{{}}", tex)


# ...and rows the book stacks: BIO12O ch11's palindrome prints `5′ —— GAATTC —— 3′` over
# `3′ —— CTTAAG —— 5′`, which flat text ran together on one line.
_TEX_NEEDED = re.compile(r"\\(?:frac|dfrac|overset|underset|stackrel|xrightarrow|xleftarrow|"
                         r"xrightleftharpoons|sqrt|longrightarrow|longleftarrow|quad|qquad|"
                         r"begin\{(?:array|aligned|gathered|matrix))\b")
def _physics_display(tex):
    """A physics display equation as KaTeX sets it like the book.

    Physics typesets EVERY display equation -- `_TEX_NEEDED` waits for a fraction or an arrow,
    and PHY11L-ch01's working (`l b = 163.62 cm² ± 1.6%` over `= 163.62 ± 2.6 cm²`, the
    six-line surface-area/volume block) has neither, so it fell back to the text layer and its
    lines ran together. Lines written with `\\\\` are aligned on their `=` as printed: the
    continuation lines start with `=` under the first line's `=`."""
    if "\\\\" not in tex or "\\begin{" in tex:
        return tex
    parts = [r.strip() for r in tex.split("\\\\")]
    # A FIRST ROW THAT IS A SENTENCE stands apart, the working rows aligned under it: PHY11L ch09
    # p006's `Gauge pressure is P - P_a = ρgh = P_g` over `P_g = 1.03 × 10^3 ...`, `= 103 × 10^5
    # Pa`, `≈ 103 atm`. Aligned with them on its `=`, its words widened the left column, every
    # row after it stood a sentence's width to the right, and the block was shrunk to fit.
    _lab = re.match(r"(\\text\{\([a-z]+\)\}\\quad\s*)?\\text\{\s*[A-Za-z]{2,}\s+[A-Za-z]{2,}", parts[0])
    if len(parts) >= 3 and _lab:
        # (its break carries its own gap, so the pitch fitting below leaves it alone: closed up
        # with the working rows, the sentence touched `P_g = 1.03 × ...` under it)
        # (an item's label at its head, `(b)`, hangs: the working rows stand under the sentence)
        hang = ("\\hphantom{" + _lab.group(1).strip() + "}") if _lab.group(1) else ""
        return ("\\begin{array}{l}\\displaystyle " + parts[0] + " \\\\[2pt] \\displaystyle " + hang
                + _physics_display(" \\\\ ".join(parts[1:])) + "\\end{array}")
    rows = []
    # ALIGNED ON THE FIRST RELATION, whichever it is: PHY11L ch08 p009's (8.15) opens `A \geq
    # W/σ_y = Mg/σ_y` and the book sets the `=` rows under the `≥`. Aligned on the later `=`,
    # the rows stood a formula's width to the right and the display was shrunk to fit.
    rel = re.compile(r"\\(?:geq|leq|ge|le|approx|propto|neq|simeq|equiv|sim)(?![A-Za-z])|[=<>≥≤≈]")

    def _first_rel(row):
        m_ = rel.search(row)
        return m_.start() if m_ else -1
    # A LEFT-HAND SIDE IN WORDS is not aligned on: PHY11L ch09 p013 sets `F = T = mg = ...`,
    # `Shear stress on the fluid = F/A = ...`, `Strain rate = v/l = ...`, `η = stress/strain
    # rate` each from the margin, and the `= ...` rows under the one they continue. Aligned on
    # the `=`, `Shear stress on the fluid` made the left column a sentence wide and the whole
    # working shrank to a footnote's size. Rows from the left; continuation rows indented.
    if any(0 < _first_rel(r) and re.search(r"\\text\{\s*[A-Za-z]{2,}\s+[A-Za-z]{2,}", r[:_first_rel(r)])
           for r in parts):
        # (each row in DISPLAY style: an array's cells are set inline, and the fractions of
        # `Strain rate = v/l = 0.085/(0.30 × 10^-3)` shrank to a footnote's size)
        return ("\\begin{array}{l}" + " \\\\ ".join(
            "\\displaystyle " + (("\\qquad " + r) if _first_rel(r) == 0 else r) for r in parts)
            + "\\end{array}")
    # A FIRST ROW WITH NO RELATION, continued by `= ...` rows, is set flush with them: PHY11L
    # ch10 p009's `So, 0.047 kg × s_Al × 77 °C` / `= (0.25 kg × ...` / `s_Al = 0.911 ...` all
    # start at the margin. Aligned, the first row filled the left column, every `=` row stood
    # past it, and the working shrank to fit.
    if _first_rel(parts[0]) < 0 and any(_first_rel(r) == 0 for r in parts[1:]):
        return ("\\begin{array}{l}" + " \\\\ ".join("\\displaystyle " + r for r in parts)
                + "\\end{array}")
    has_eq = any(_first_rel(r) >= 0 for r in parts)
    for k, row in enumerate(parts):
        i = _first_rel(row)
        # A ROW WITHOUT `=` AFTER THE FIRST CONTINUES THE FORMULA ABOVE: PHY11L ch08 p008's
        # `volume of the wire` finishes `= 1/2 × Young's modulus × strain² ×`. With no `&` it
        # stood in the left column, right-aligned against the `=`, out at the margin.
        if i < 0 and k and has_eq:
            rows.append("& \\quad " + row)
            continue
        rows.append(row if i < 0 else row[:i] + "&" + row[i:])
    return "\\begin{aligned}" + " \\\\ ".join(rows) + "\\end{aligned}"


# KaTeX 0.16.9 INSIDE the page, as the fonts and pictures are: linked from jsDelivr, a chapter
# with formulas typeset nothing offline (BIO11O ch09 audit). `vendor/katex` is the npm
# release's dist, woff2 faces only -- every browser that runs the fit script reads woff2.
_KATEX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "katex")


# AN EQUATION NUMBER as printed: `(7.24)`, `(12.15a)`, or in the old Class 12 books `[13.4(a)]`.
# Matched only as `(...)`, PHY12O ch13 p003's `[13.4(a)], [13.4(b)], [13.4(c)]` was one number,
# set as one string by the last of its three rows and over the layer's `[13.4(c)]`.
_EQNO_RE = r"\[\s*\d+\.\d+\s*(?:\([a-z]\)|[a-z])?\s*\]|\(\s*[\d.]+\s*[a-z]?\s*\)"


def _continuation_rows(tex):
    """An aligned row that CONTINUES the one above (opens on + or -) starts at the alignment
    column, not left of it. A2S typed PHY11L ch07 p005's third row `+ 2Gm^2(...) &= 0`, so the
    whole continuation stood left of the `=` column: the block came out twice its printed width
    and was shrunk to a footnote's size to fit."""
    m = re.search(r"\\begin\{aligned\}(.*)\\end\{aligned\}", tex or "", re.S)
    if not m:
        return tex
    # (each break keeps its own gap, `\\[2pt]`: re-joined without it, the gap printed as text)
    bits = re.split(r"(\\\\(?:\[[^\]]*\])?)", m.group(1))
    rows, seps = bits[0::2], bits[1::2]
    out = []
    for k, r in enumerate(rows):
        s = r.strip()
        if k and re.match(r"[+\-−]", s) and "&" in s:
            s = "& \\quad " + s.replace("&", "", 1)
        out.append(s if k else r)
    joined = out[0]
    for sep, s in zip(seps, out[1:]):
        joined += " " + sep + " " + s
    return tex[:m.start(1)] + joined + tex[m.end(1):]


def _katex_head():
    with open(os.path.join(_KATEX_DIR, "katex.min.css"), encoding="utf-8") as fh:
        css = fh.read()

    def face(m):
        with open(os.path.join(_KATEX_DIR, "fonts", m.group(1)), "rb") as fh:
            return (f'src:url(data:font/woff2;base64,{base64.b64encode(fh.read()).decode()}) '
                    f'format("woff2")')
    css = re.sub(r'src:url\(fonts/([\w-]+\.woff2)\) format\("woff2"\)[^;}]*', face, css)
    with open(os.path.join(_KATEX_DIR, "katex.min.js"), encoding="utf-8") as fh:
        js = fh.read().replace("</script", "<\\/script")
    return f"<style>{css}</style><script>{js}</script>"
# Typeset BEFORE the fit script measures: a typeset equation is taller than its flat text.
# Text inside `\text{}` keeps the page's Bookman; the formula's letters take KaTeX's math face.
_KATEX_RUN = """<script>
(function(){
  if (!window.katex) return;
  document.querySelectorAll('.tex[data-tex]').forEach(function(el){
    try { katex.render(el.dataset.tex, el, {throwOnError: true, displayMode: false}); }
    catch (e) { /* the flat text stays */ }
  });
})();
</script>"""


def render(doc, chapter_dir):
    uses_tex = [False]
    _INLINE_TEX[0] = False

    def _qnodes(ns):
        for x in ns:
            yield x
            yield from _qnodes(x.get("children") or [])
    q_measure = [max([b["bbox"][2] - b["bbox"][0] for x in _qnodes(doc.get("tree") or [])
                      if x.get("kind") == "question" for b in x.get("boxes") or []
                      if b.get("bbox")] or [0.0])]
    d = design_lib.design_for(doc["book_id"])
    # the ink of an exercise's `C.k` number: Class 12's new Physics prints it black (see `lead`)
    q_num_ink = ("#231f20" if str(doc.get("book_id") or "").startswith("PHY12L")
                 else getattr(d, "accent", None) or "#00aeef")
    pages = doc.get("pages") or []
    sp = next((p.get("sheet_pt") for p in pages if p.get("sheet_pt")), [612.0, 784.0])
    W_pt, H_pt = float(sp[0]), float(sp[1])
    W, H = W_pt * PT_MM, H_pt * PT_MM

    # Bucket every PLACEABLE fragment by the page file it printed on.
    #
    # ONE BOX, ONE FRAGMENT. Getting this wrong is what made the first version of this file
    # worse than the reflowed render, not better: a node with four boxes had its WHOLE body
    # drawn into each of them (the four nomenclature rules appeared four times over), and a
    # paragraph split across two pages was drawn complete on both. Absolute positioning does
    # not forgive duplication the way a flow does -- it stacks it in place.
    folio_to_file = {p.get("printed"): p.get("page_file")
                     for p in pages if p.get("printed") is not None}

    def _pf_for_folio(folio):
        """The page FILE for a printed folio.

        A box records whichever of the two it has. The nomenclature list's fourth rule carries
        `page: 5` and no `page_file`, so resolving only on `page_file` fell through to the
        node's own page and printed rule 4 on page 4, on top of that page's opening
        continuation. Both routes must be tried before a box is attributed.
        """
        return folio_to_file.get(folio)

    def fragments(n):
        """[(bbox, page_file, text, marks)] -- what this node printed, box by box."""
        boxes = [b for b in (n.get("boxes") or [])
                 if b.get("bbox") and len(b["bbox"]) == 4 and b.get("src") != "estimated"]
        if not boxes:
            return []
        body = n.get("body") or n.get("title") or n.get("caption") or ""
        if n.get("kind") == "section":
            body = " ".join(x for x in (n.get("number"), n.get("title")) if x)
        # `SUMMARY` / `EXERCISES` in the case the page prints (BIO12L sets plain capitals),
        # carried as `printed_title`; the title stays true case for the data.
        if (n.get("kind") in ("summary", "exercises") and n.get("printed_title")
                and body.strip().lower() == n["printed_title"].strip().lower()):
            body = n["printed_title"]
        marks = n.get("marks") or []
        # A heading's own italic (`5.8.1 The *Lac* operon`), at its offset after the number.
        if n.get("kind") == "section" and n.get("title_marks"):
            off = len(body) - len(n.get("title") or "")
            marks = [{**m, "from": m["from"] + off, "to": m["to"] + off}
                     for m in n["title_marks"]]

        # A LIST PRINTS ONE ITEM PER BOX. Four boxes and four items is not a coincidence --
        # the extractor measured each rule where the book set it.
        items = n.get("items") or []
        # Rule 4 of the nomenclature list prints on the NEXT page. Each item carries its own
        # measured box with its own `page_file`, so the item is bucketed by that -- not by
        # the node's first box, which put all four rules on page 4 and left page 5 empty.
        if n.get("kind") == "list" and len(items) == len(boxes):
            # The `N. ` lead is prepended to the item's text, so its marks move right by the
            # lead's length -- unshifted, rule 4 printed `*of Mangifera ind*ica` (BIO11L ch01).
            out = []
            for b, it in zip(boxes, items):
                lead = ("%s. " % it["number"]) if it.get("number") else ""
                out.append((b["bbox"], b.get("page_file") or _pf_for_folio(b.get("page")),
                            lead + (it.get("body") or ""),
                            [{**m, "from": m["from"] + len(lead), "to": m["to"] + len(lead)}
                             for m in it.get("marks") or []]))
            return out

        # MORE ITEMS THAN BOXES: each box takes the items that fill the lines it was measured
        # to hold. BIO11L ch01's nomenclature rules are 4 items in 2 boxes -- rules 1-3 in a
        # 116pt box on p004 (8 lines at 14.1pt), rule 4 on p005 -- and printing the whole list
        # at the first box ran all four together as one paragraph and left p005 short a rule.
        # An item's lines are estimated from its length at the box's measure; the last box
        # always takes what remains, so no item can be lost, and `_FIT_JS` absorbs a small miss.
        # ONE BOX, SEVERAL POINTS: every item still prints on its own line, as the book sets
        # it. BIO11L ch02 p017's three steps -- `(i) Fusion of protoplasms ...`, `(ii) Fusion of
        # two nuclei ...`, `(iii) Meiosis ...` -- were joined into one run-on paragraph because
        # the list had a single measured box. The items are correct in the tree; only the
        # render joined them.
        # BOXES THAT TOUCH ARE ONE: PHY11L ch05 p004's `No work is done if : (i) ... (ii) ...
        # (iii) ...` was measured as two boxes one under the other in one column (355-498 and
        # 498-677); split between them by estimate, (ii) and (iii) were squeezed into the second.
        if n.get("kind") == "list" and len(boxes) > 1:
            merged = []
            for b in boxes:
                p = merged[-1] if merged else None
                if (p and (p.get("page_file") or p.get("page")) == (b.get("page_file") or b.get("page"))
                        and abs(b["bbox"][1] - p["bbox"][3]) < 0.01
                        and min(p["bbox"][2], b["bbox"][2]) - max(p["bbox"][0], b["bbox"][0])
                        >= 0.8 * min(p["bbox"][2] - p["bbox"][0], b["bbox"][2] - b["bbox"][0])):
                    merged[-1] = dict(p, bbox=[min(p["bbox"][0], b["bbox"][0]), p["bbox"][1],
                                               max(p["bbox"][2], b["bbox"][2]), b["bbox"][3]])
                else:
                    merged.append(b)
            boxes = merged
        if n.get("kind") == "list" and len(items) > 1 and len(boxes) == 1:
            b = boxes[0]
            return [(b["bbox"], b.get("page_file") or _pf_for_folio(b.get("page")),
                     *_join_items(items))]
        # ...ordered or not: PHY11L ch13 p004's answer list (i)-(iv) runs from the foot of the
        # left column into the right one, and printed whole at its first box it ran off the page.
        # (as many items as boxes is one item a box: PHY11O ch07 p036's three summary points in
        # three boxes were all set in the first, and ran down over the other two)
        if (n.get("kind") == "list" and len(boxes) > 1
                and len(items) >= len(boxes)):
            pitch = float(n.get("line_pitch_pt") or 14.0)
            out, k = [], 0
            for bi, b in enumerate(boxes):
                bb = b["bbox"]
                cap_lines = (bb[3] - bb[1]) * H_pt / pitch + 0.6
                cpl = max(20.0, ((bb[2] - bb[0]) * W_pt - 24.0) / 5.0)
                take, used = [], 0.0
                while k < len(items):
                    # (the marker sits in the hang, and a line holds a few characters over the
                    # estimate: PHY11L ch02 p004's (a) and (b), 77 characters each, print on two
                    # lines apiece; counted at three, (b) went to the next column's box with
                    # (c) and (d), and the four lines ran down over the paragraph under them)
                    txt_ = re.sub(r"^\s*\(?[0-9a-zivx]{1,4}[.)]\s*", "", items[k].get("body") or "")
                    need = max(1, -int(-(len(txt_) / cpl - 0.1) // 1))
                    if take and bi < len(boxes) - 1 and used + need > cap_lines:
                        break
                    # ...and every box after this one keeps an item of its own
                    if take and len(items) - k <= len(boxes) - 1 - bi:
                        break
                    take.append(items[k]); used += need; k += 1
                if take:
                    out.append((bb, b.get("page_file") or _pf_for_folio(b.get("page")),
                                *_join_items(take)))
            return out

        # A PARAGRAPH BROKEN ACROSS PAGES prints its own characters in each box.
        rngs = [r for r in (n.get("char_ranges") or [])
                if r.get("to", 0) > r.get("from", 0)]
        if len(boxes) > 1 and len(rngs) == len(boxes):
            out = []
            for b, r in zip(boxes, rngs):
                a, z = r["from"], min(r["to"], len(body))
                frag = body[a:z]
                if not frag.strip():
                    continue
                fm = [{**m, "from": max(m["from"], a) - a, "to": min(m["to"], z) - a}
                      for m in marks if min(m["to"], z) > max(m["from"], a)]
                out.append((b["bbox"],
                            b.get("page_file") or r.get("page_file")
                            or _pf_for_folio(b.get("page")), frag, fm))
            return out

        # A QUESTION BUILT FROM A LIST'S ITEMS holds one box per printed line -- BIO12L ch02's
        # question 1 is `1. Fill in the blanks:` (0.18 of the page wide) and five full-width
        # parts. Set in its first box alone, every part wrapped a word a line and ran off the
        # sheet. It prints once, in the union of its boxes on its own page.
        pf0 = boxes[0].get("page_file") or _pf_for_folio(boxes[0].get("page"))
        if n.get("kind") == "question" and len(boxes) > 1:
            same = [b["bbox"] for b in boxes
                    if (b.get("page_file") or _pf_for_folio(b.get("page"))) == pf0]
            return [([min(x[0] for x in same), min(x[1] for x in same),
                      max(x[2] for x in same), max(x[3] for x in same)], pf0, body, marks)]

        # Anything else prints ONCE, at its first measured box. Drawing it at every box is
        # how the duplication happened; a box we cannot attribute text to is better left
        # empty than filled with a copy.
        return [(boxes[0]["bbox"],
                 boxes[0].get("page_file") or _pf_for_folio(boxes[0].get("page")),
                 body, marks)]

    def _caption_block(n, pf):
        """A figure's caption, set at its own measured box on this sheet -- or nothing."""
        cap = (n.get("caption") or "").strip()
        cb = n.get("caption_box") or {}
        bb = cb.get("bbox")
        if not cap or not bb or cb.get("src") == "estimated":
            return ""
        if (cb.get("page_file") or _pf_for_folio(cb.get("page"))) != pf:
            return ""
        get = lambda k: n.get(f"caption_{k}", n.get(k))          # noqa: E731
        style = (f'left:{bb[0] * W:.2f}mm;top:{bb[1] * H:.2f}mm;'
                 f'width:{max((bb[2] - bb[0]) * W, 4.0):.2f}mm')
        if get("print_size_pt"):
            style += f';font-size:{float(get("print_size_pt")):.2f}pt'
        if get("ink"):
            style += f';color:{get("ink")}'
        # Family and slant from the measured font, but NOT its weight: the most-printed run of a
        # caption is often the bold `Figure 1.1` label, which made the whole caption bold. The
        # label is bolded on its own below; the description is set regular, as the book does.
        style += re.sub(r";font-weight:\d+", "", _face(get("print_font"))) + ";font-weight:400"
        # The caption's own bold and italic as printed, at the book's own line breaks (a caption
        # set as a little table, like Figure 3.1's, keeps its rows). Without measured marks,
        # the `Figure n.m` label alone is bolded.
        cm = list(n.get("caption_marks") or [])
        m = re.match(r"^((?:Figure|FIGURE|Fig\.|TABLE|Table)\s*[\d.]+)", cap)
        if m and not any(mk.get("b") and mk["from"] == 0 for mk in cm):
            cm.append({"from": 0, "to": m.end(), "b": True})
        # AT THE BOOK'S OWN LINES, where measured: the turnover hangs under the text after the
        # label (Figure 6.2), or is centred (Figure 6.1), and full lines are justified -- set as
        # one block, every line began at the box edge (BIO12L ch06, every caption).
        if n.get("caption_line_geom"):
            return _line_blocks(n, cap, cm, n["caption_line_geom"], "cap", style)
        # (breaks inside the caption's own text only: PHY11O ch07 p024's Fig. 7.28 carried
        # breaks measured for another text, none fell inside it, and set `nowrap` with no line
        # break its three lines ran out as one across the other column)
        # (...and only a full set: Fig. 7.28 prints on three lines and carried one break, at 185
        # of its 233 characters -- its first "line" ran out across the other column)
        breaks = [b for b in (get("line_starts") or []) if 0 < b < len(cap)]
        n_cap = get("line_count")
        if breaks and n_cap and len(breaks) != int(n_cap) - 1:
            breaks = []
        # A ONE-LINE CAPTION STAYS ONE LINE, shrunk to its width by the fit if it must be:
        # PHY11L ch05 p013's `Fig. 5.10 Collision of mass m1, with a stationary mass m2.` fills
        # its measure in the book, wrapped `mass m2.` in the substitute face and set it over the
        # paragraph under it
        # (...if its words fit that line: PHY11O ch11 p010's Fig. 11.10 measured one line deep
        # for two lines of words, and held to one it ran across both columns)
        sz_c = float(get("print_size_pt") or 9.0)
        fits_c = len(cap) * sz_c * 0.47 <= 1.15 * (bb[2] - bb[0]) * W / PT_MM
        if breaks or (n_cap and int(n_cap) == 1 and fits_c):
            style += ";white-space:nowrap"
        return (f'<div class="blk cap" style="{style}">'
                f'{marked(cap, cm, breaks)}</div>')

    def _line_blocks(n, body, marks, geom, cls, style, ends=True):
        """One absolutely placed div per printed line (see `line_geom` in build_chapter_json)."""
        # The block's type (size, ink, face, spacing) without its box or its indent: each line
        # brings its own measured box, and the indent is already in the first line's x.
        # `min-width` too: a one-line block's width is a minimum, and left on each line it
        # stretched the unit rail's `Chapter 12` to the rail's full measure, justified.
        base = re.sub(r"(?:^|;)(?:left|top|width|min-width|text-indent|line-height|text-align):"
                      r"[^;]*", "", style).strip(";")
        # PIECES OF ONE PROSE ROW SPLIT ROUND DRAWN GLYPHS ARE ONE LINE. PHY11L ch06 p017's
        # Example 6.5 prints its unit vectors `î`, `ĵ`, `k̂` as drawings, so the layer cut the row
        # `+ 3ĵ – 5k̂ about the origin ...` into three pieces round them; each piece took its share
        # of the agent's text, vectors included, and `+3ĵ` was shrunk to fit a 9pt-wide box. A
        # prose row's pieces a short gap apart, with no figure in the gap, are set as one line.
        # (a LIST's rows too: PHY12L ch05 p010's Example 5.4 solution prints `Gauss's law of
        # electrostatics, ∫S B.∆s = µ0qm` and `where qm is the` as two pieces of one row; the
        # typeset integral is wider than its piece, which was shrunk to a footnote's size)
        if n.get("kind") in ("para", "box", "list") and cls == "p":
            try:
                figs_ = fig_boxes
            except NameError:
                figs_ = []
            merged = []
            for g in geom:
                p_ = merged[-1] if merged else None
                # (or OVERLAPPING: PHY11L ch08 p006's `Y`, `=` and `9.4 × 10⁹ N m–2.` are three
                # layer pieces whose boxes overlap, and set apart two were drawn over each other)
                # (never a QUESTION'S NUMBER: PHY12L ch05's exercises hang `5.7` at x 60 and set
                # the text from 96; joined, the first line started at the number's 80 and the
                # turnover lines stood off it)
                _lab = (body[p_["from"]:g["from"]].strip()
                        if p_ and isinstance(p_.get("from"), int) and isinstance(g.get("from"), int)
                        else "")
                if (p_ and "row" in g and g.get("row") == p_.get("row")
                        and not re.fullmatch(r"\d{1,2}(?:\.\d{1,2})?\.?|\(?[a-z]\)|\(?[ivx]{1,4}\)", _lab)
                        and not g.get("solo", True) and not p_.get("solo", True)
                        and g["bbox"][0] - p_["bbox"][2] < 0.06
                        and g["bbox"][2] > p_["bbox"][0]
                        and not any(f[0] < g["bbox"][0] and f[2] > p_["bbox"][2]
                                    and f[1] < g["bbox"][3] and f[3] > g["bbox"][1] for f in figs_)):
                    b0, b1 = p_["bbox"], g["bbox"]
                    merged[-1] = dict(p_, bbox=[min(b0[0], b1[0]), min(b0[1], b1[1]),
                                                max(b0[2], b1[2]), max(b0[3], b1[3])])
                    continue
                merged.append(dict(g))
            # a row left as one piece is a whole line again
            rows_ = collections.Counter(g.get("row") for g in merged if "row" in g)
            for g in merged:
                if "row" in g and rows_[g["row"]] == 1:
                    g["solo"] = True
            geom = merged
        out = []
        for k, g in enumerate(geom):
            a = g["from"]
            z = geom[k + 1]["from"] if k + 1 < len(geom) else len(body)
            seg = body[a:z].rstrip()
            lead_ws = len(seg) - len(seg.lstrip())
            seg, a = seg.lstrip(), a + lead_ws
            # The book hyphenated a word across the break; the body holds it whole.
            hyph = (g.get("hyphen") and seg and not seg.endswith("-")
                    and z < len(body) and body[z - 1].isalpha() and body[z].isalpha())
            sm = [{**m, "from": max(m["from"], a) - a, "to": min(m["to"], a + len(seg)) - a}
                  for m in marks if min(m["to"], a + len(seg)) > max(m["from"], a)]
            bb = g["bbox"]
            # Justified only where the book justified: a full-width line that is not the
            # paragraph's last. A piece of a multi-column row (a match table) is set ragged.
            last = (g.get("row") == geom[-1].get("row") if "row" in g else k == len(geom) - 1)
            # the last line before a page break is a full justified line: the sentence goes on
            last = (last and ends) or not g.get("solo", True)
            # ...and a line the book ENDED SHORT is not stretched: PHY11L ch08 p006's `= 0.5 m ×
            # 0.1 m`, a row of a derivation set inside the paragraph, ends well before the
            # column's edge and was spread across it as `=   0.5   m   ×   0.1   m`
            if bb[2] < max(x["bbox"][2] for x in geom) - 0.03:
                last = True
            # ...but a PIECE RUN ON by the next piece of its row, a few points on, is part of a
            # justified line, spread to its box: PHY12L ch03 p007's `typically of the order of`
            # is cut from `√(k_B T/M), where ...` by the radical, and set ragged it stopped short,
            # a gap before the root
            nx_ = geom[k + 1] if k + 1 < len(geom) else None
            if (not g.get("solo", True) and nx_ is not None and nx_.get("row") == g.get("row")
                    and 0 <= nx_["bbox"][0] - bb[2] < 0.025):
                last = False
            # ...and the TEXT BESIDE A LABEL -- the question number `8.3` or a part's `(a)` alone
            # before it on its row -- is that row's line, justified to the measure where the
            # book justified it: PHY12L ch08's exercises set `What physical quantity is the same
            # for X-rays of wavelength` ragged, short of the column's edge
            pv_ = geom[k - 1] if k else None
            if (not g.get("solo", True) and pv_ is not None and pv_.get("row") == g.get("row")
                    and (nx_ is None or nx_.get("row") != g.get("row"))
                    and isinstance(pv_.get("from"), int)
                    and re.fullmatch(r"\d{1,2}(?:\.\d{1,2})?\.?|\(?[a-z]\)|\(?[ivx]{1,4}\)",
                                     body[pv_["from"]:a].strip())
                    and bb[2] >= max(x["bbox"][2] for x in geom) - 0.03
                    and not (g.get("row") == geom[-1].get("row") if "row" in g else k == len(geom) - 1)):
                last = False
            # (a formula row the build set apart -- `align: center` -- is centred, as printed)
            if g.get("align") == "center":
                out.append(
                    f'<div class="blk {cls} ln" style="{base};left:{bb[0] * W:.2f}mm;'
                    f'top:{bb[1] * H:.2f}mm;width:{max((bb[2] - bb[0]) * W, 2.0):.2f}mm;'
                    f'line-height:{max((bb[3] - bb[1]) * H, 1.0):.2f}mm;text-align:center;'
                    f'text-align-last:center">{marked(seg, sm)}</div>')
                continue
            out.append(
                f'<div class="blk {cls} ln" style="{base};left:{bb[0] * W:.2f}mm;'
                f'top:{bb[1] * H:.2f}mm;width:{max((bb[2] - bb[0]) * W, 2.0):.2f}mm;'
                f'line-height:{max((bb[3] - bb[1]) * H, 1.0):.2f}mm;text-align:justify;'
                f'text-align-last:{"left" if last else "justify"}">'
                f'{marked(seg, sm)}{"-" if hyph else ""}</div>')
        return "".join(out)

    by_page, skipped = {}, 0
    for n in _walk(doc["tree"]):
        frags = fragments(n)
        if not frags:
            skipped += len([b for b in (n.get("boxes") or []) if b.get("bbox")])
            continue
        for bb, pf, text, marks in frags:
            if pf is None:
                pf = next((p["page_file"] for p in pages
                           if p.get("printed") == (n.get("pages") or [None])[0]), None)
            if pf is None:
                skipped += 1
                continue
            by_page.setdefault(pf, []).append((n, bb, text, marks))
        # A QUESTION'S PARTS CAN PRINT ON THE NEXT PAGE. BIO12L ch02's question 1 sets (a)-(e)
        # on p039 and (f)-(k) at the head of p040; each such part says where (`page_file`,
        # `region`). They are drawn there, unnumbered, and left off the question's own page.
        if n.get("kind") == "question":
            own = {pf for _bb, pf, _t, _m in frags}
            away = {}
            for sp in n.get("parts") or []:
                if sp.get("page_file") and sp["page_file"] not in own and sp.get("region"):
                    away.setdefault(sp["page_file"], []).append(sp)
            for pf2, sps in away.items():
                cont = {**n, "number": "", "body": "", "marks": [], "parts": sps,
                        "parts_inline": False, "parts_runon": 0, "_cont": True}
                # (never the question's own printed lines: they are its page's, and PHY12L ch05
                # p017's `line_starts` [65, 134] set 5.6's carried (a)/(b) on p018 as single
                # unbroken lines, shrunk to a third of their size)
                for _k in ("line_starts", "line_geom", "q_line_geom", "frag_line_geom",
                           "line_count", "print_lines", "_print_rows"):
                    cont.pop(_k, None)
                cont["page_file"] = pf2
                # ...at the exercise column's width: the measured region is only as wide as the
                # carried lines printed, and PHY11L ch03 p021's `(d) ... When does the equality
                # sign above apply?` wrapped once more there and ran into 3.7.
                reg = list(sps[0]["region"])
                if q_measure[0]:
                    # (...never past that PAGE's measure: PHY12L ch08 p014's carried 8.2 (a)-(c)
                    # already reached the column's edge, were widened to 0.95 by the recto's
                    # question width, and `(c) ... from the axis between` ran past the book's
                    # `from the axis` / `between the plates.`)
                    col_r = max([b["bbox"][2] for x in _qnodes(doc.get("tree") or [])
                                 if x.get("kind") == "question" for b in x.get("boxes") or []
                                 if b.get("bbox") and (b.get("page_file") or x.get("page_file")) == pf2]
                                or [0.95])
                    reg[2] = max(reg[2], min(reg[0] + q_measure[0], 0.95, max(col_r, reg[2])))
                by_page.setdefault(pf2, []).append((cont, reg, "", []))
    # ...clipped to end above the first question of that page, which has its own box.
    for pf, items in by_page.items():
        for k, (n, bb, text, marks) in enumerate(items):
            if not n.get("_cont"):
                continue
            below = [b[1] for m, b, _t, _mk in items
                     if m.get("kind") == "question" and not m.get("_cont") and b[1] > bb[1]]
            if below:
                items[k] = (n, [bb[0], bb[1], bb[2], min(below) - 0.004], text, marks)

    # SEVERAL NODES SHARING ONE BOX FLOW INSIDE IT. They are not sliced.
    #
    # The ten exercises are children of one `exercises` node and inherit its single measured
    # box, so absolute positioning stacked all ten at the same coordinates. Slicing that box
    # into ten shares by estimated text length was the first attempt and it was still wrong:
    # the estimate cannot know that question 7 carries three option rows and question 9 five
    # terms, so those questions ran past their slice and over the ones below -- the same
    # overlap, now harder to see.
    #
    # A measurement we do not have cannot be invented. What we DO know is the region the book
    # gave the whole group. So the group is positioned once, at that region, and its members
    # flow inside it in reading order -- which is what the book does within that region too.
    # Flow is the correct tool here precisely because the sub-positions were never measured.
    #
    # Questions now carry their OWN measured boxes (`_finalise_for_consumers`), which is right
    # for the data. But placed one by one, each was fitted to its own box and the ones with
    # sub-parts were shrunk to fit (BIO11L ch01 Q5, Q7, Q9 printed small, Q7 crowding Q8). The
    # exercises still print as one group: the questions of one Exercises block on one page flow
    # together inside the union of their measured boxes, which is the region the book gave them.
    q_parent = {}

    def _mark_q(ns, parent=None):
        for x in ns or []:
            if x.get("kind") == "question" and parent is not None:
                q_parent[id(x)] = id(parent)
            _mark_q(x.get("children"), x)
    _mark_q(doc["tree"])
    # AN EQUATION SET INSIDE A SENTENCE IS DRAWN INSIDE IT. A2 cuts a paragraph at an inline
    # formula: PHY11L ch03 p015's `... Since average acceleration is along Δv`, `(ā = Δv/Δt)`,
    # `, the average acceleration ā is perpendicular to Δr ...` share one printed line, and
    # placed as three blocks they printed over each other. On the page (the JSON keeps the
    # three nodes and their ids) a sentence, a one-line formula inside its column and the
    # sentence's lower-case or punctuation-led continuation are one block, the formula inline.
    def _inline_eq_runs(items):
        out, i = [], 0
        while i < len(items):
            if i + 2 < len(items):
                (a, ab, at, am), (e, eb, _et, _em), (b, bb_, bt, bm) = items[i:i + 3]
                tex = e.get("latex") or ""
                bt_s = (bt or "").lstrip()
                if (a.get("kind") == "para" and b.get("kind") == "para" and e.get("kind") == "para"
                        and tex and not a.get("latex") and not b.get("latex")
                        and "\\\\" not in tex and not e.get("eq_number")
                        and (bt_s[:1].islower() or bt_s[:1] in ",.;:)")
                        and eb[0] >= ab[0] - 0.01 and eb[2] <= ab[2] + 0.01
                        and (eb[2] - eb[0]) < 0.6 * (ab[2] - ab[0])
                        # INLINE, not display: the formula shares a printed line with the
                        # sentence's end or its continuation's start. `v_y = v_oy - gt` (ch03
                        # p014) sits on a line of its own, and merged, `so that when the stone
                        # hits the ground :` ran into the equation under it.
                        and (eb[1] < ab[3] - 0.003 or bb_[1] < eb[3] - 0.003)
                        and eb[1] <= ab[3] + 0.015 and bb_[1] <= eb[3] + 0.005
                        and abs(bb_[0] - ab[0]) < 0.02):
                    lead = (at or "").rstrip()
                    mid = " $" + tex + "$"
                    sep = "" if bt_s[:1] in ",.;:)" else " "
                    text = lead + mid + sep + bt_s
                    shift = len(lead) + len(mid) + len(sep) + (len(bt or "") - len(bt_s))
                    marks = list(am or []) + [dict(m, **{"from": m["from"] + shift - 2 * (len(bt or "") - len(bt_s)),
                                                         "to": m["to"] + shift - 2 * (len(bt or "") - len(bt_s))})
                                              for m in bm or []]
                    node = {k: v for k, v in a.items()
                            if k not in ("line_geom", "frag_line_geom", "line_starts", "line_count")}
                    node["body"] = text
                    box = [min(ab[0], bb_[0]), ab[1], max(ab[2], bb_[2]), max(ab[3], bb_[3])]
                    out.append((node, box, text, marks))
                    i += 3
                    continue
            out.append(items[i])
            i += 1
        return out
    by_page = {pf: _inline_eq_runs(items) for pf, items in by_page.items()}

    # A QUESTION WITH ITS PRINTED LINES MEASURED (`q_line_geom`, `build_chapter_json`) IS SET LINE
    # BY LINE, like a paragraph, not flowed in its group: PHY11L ch13 p276 prints Fig. 13.20
    # inside 13.11 and Fig. 13.21 inside 13.13, and flowed the questions ran under and over the
    # figures. Its number, stem and parts are one text (`_q_full_text`), the number in the book's
    # bold accent; out of the group, it is placed where each of its lines printed.
    def _as_lines(item):
        n, bb, text, marks = item
        g = n.get("q_line_geom")
        if n.get("kind") != "question" or not g:
            return item
        full, fm = _q_full_text(n, q_num_ink)
        bxs = [x["bbox"] for x in g if x.get("bbox")]
        box = [min(b[0] for b in bxs), min(b[1] for b in bxs),
               max(b[2] for b in bxs), max(b[3] for b in bxs)] if bxs else bb
        node = {k: v for k, v in n.items() if k not in ("parts", "number", "q_line_geom")}
        node.update(kind="para", body=full, marks=fm, line_geom=g, _from_question=True)
        return (node, box, full, fm)
    by_page = {pf: [_as_lines(it) for it in items] for pf, items in by_page.items()}

    grouped = {}
    for pf, items in by_page.items():
        keyed, order, unions = {}, [], {}
        # A FIGURE BETWEEN TWO QUESTIONS SPLITS THEIR GROUP. PHY11L ch02 p014 prints 2.15,
        # Fig. 2.12, 2.16, Fig. 2.13, then 2.17 and 2.18: flowed as one group spread down the
        # page, 2.17 rose over Fig. 2.13. Each run between figures is placed at its own region.
        # ...and so does a HEADING: `Additional Exercises` sits between 3.22 and 3.23 (PHY11O
        # ch03 p021, ch02 p022, ch05 p023), both children of Exercises, and the one group spread
        # 3.23's lines up over it.
        # ...and any block that is not a question: PHY11O ch11 p024 sets Table 11.x and the
        # paragraph `The measured molar specific heats ...` between 11.15 and 11.16, and one
        # group stacked 11.16 up over them.
        figs_here = [bb for n, bb, _t, _m in items
                     if n.get("kind") in ("figure", "section", "table", "para", "box", "list")
                     and id(n) not in q_parent]
        q_run, q_prev = {}, {}
        for n, bb, text, marks in items:
            if id(n) in q_parent:
                par = q_parent[id(n)]
                prev = q_prev.get(par)
                if prev is not None and any(f[1] >= prev[3] - 0.01 and f[3] <= bb[1] + 0.01
                                            for f in figs_here):
                    q_run[par] = q_run.get(par, 0) + 1
                q_prev[par] = bb
                k = ("questions", par, q_run.get(par, 0))
                u = unions.get(k)
                unions[k] = bb if u is None else [min(u[0], bb[0]), min(u[1], bb[1]),
                                                  max(u[2], bb[2]), max(u[3], bb[3])]
            else:
                k = tuple(round(v, 4) for v in bb)
            if k not in keyed:
                keyed[k] = []
                order.append(k)
            keyed[k].append((n, bb, text, marks))
        for k, u in unions.items():
            keyed[k] = [(n, u, text, marks) for n, _bb, text, marks in keyed[k]]
        grouped[pf] = [(k, keyed[k]) for k in order]

    sheets = []
    for p in pages:
        pf = p.get("page_file")
        items = by_page.get(pf, [])
        # Page art carries an `alt` too: the QR code says what it is; the header band, page
        # ground and decor are decoration, so theirs is empty (screen readers skip them).
        def _art(a):
            alt = "QR code" if "qr" in (a.get("kind") or "").lower() else ""
            return (f'<img class="art" src="{esc(a.get("url") or a["file"])}" alt="{alt}" '
                    f'style="left:{a["bbox"][0] * W:.2f}mm;top:{a["bbox"][1] * H:.2f}mm;'
                    f'width:{(a["bbox"][2] - a["bbox"][0]) * W:.2f}mm;'
                    f'height:{(a["bbox"][3] - a["bbox"][1]) * H:.2f}mm">')

        # A lettered figure is ITS PANELS: the text set between them is not in any picture.
        # Figure 1.2 (BIO12O ch01 p005) puts yeast (a) under the 1.1 paragraph and Amoeba (b) in
        # the margin beside it; tested against the figure's one overall box, that paragraph was
        # taken as printed inside the artwork and never drawn.
        fig_boxes = [q["bbox"] if q is not None else bb
                     for n_, bb, _t, _m in by_page.get(pf, []) if n_.get("kind") == "figure"
                     for q in ([q for q in n_.get("panels") or [] if q.get("bbox")] or [None])]
        # ...and every caption: a figure with panels lists only them, and Fig. 5.15's caption
        # (PHY11L ch05 p021), set beside 5.19's second line, was invisible to the wrap test
        fig_boxes += [n_["caption_box"]["bbox"] for n_, _bb, _t, _m in by_page.get(pf, [])
                      if n_.get("kind") == "figure" and (n_.get("caption_box") or {}).get("bbox")
                      and (n_["caption_box"].get("page_file") or n_.get("page_file")) == pf]
        fig_boxes = [list(b) for b in {tuple(b) for b in fig_boxes}]

        def _decor(dc):
            b = dc["bbox"]
            css = (f'left:{b[0] * W:.2f}mm;top:{b[1] * H:.2f}mm;'
                   f'width:{max((b[2] - b[0]) * W, 0.1):.2f}mm;'
                   f'height:{max((b[3] - b[1]) * H, 0.1):.2f}mm')
            # a MARKER GLYPH (the Example's ▶, the answer's closing ◀) in its ink, its box's size
            if dc.get("kind") == "glyph":
                hmm = max((b[3] - b[1]) * H, 1.0)
                return (f'<div class="furn decor" style="{css};color:{dc.get("color") or "#00aeef"};'
                        f'font-size:{hmm * 0.8:.2f}mm;line-height:{hmm:.2f}mm;text-align:center;'
                        f'overflow:visible;z-index:3">{esc(dc.get("glyph") or "")}</div>')
            if dc.get("gradient"):
                # the opener's cyan-to-white band, joined from its slivers (`_gradient_bands`)
                css += ';background:linear-gradient(to right,' + ",".join(
                    f'{c} {pos * 100:.1f}%' for pos, c in dc["gradient"]) + ')'
            elif dc.get("fill"):
                css += f';background:{dc["fill"]}'
            if dc.get("stroke") and dc.get("width"):
                css += f';border:{dc["width"]:.2f}pt solid {dc["stroke"]}'
            if dc.get("radius"):
                css += f';border-radius:{dc["radius"]:.1f}pt'
            if dc.get("opacity"):
                css += f';opacity:{dc["opacity"]}'
            # A TAB AT THE TRIM COVERS THE CROP UNDER IT. Figure 3.4 (b)'s rectangle reaches
            # into the corner where p045's folio tab bleeds off the edge (BIO12L ch03), so the
            # crop carried part of the tab and its `4`, and drawn over the tab it printed `4 45`.
            # Edge decor overlapping a figure on this page sits above figures, under the text.
            edge = b[0] <= 0.005 or b[1] <= 0.005 or b[2] >= 0.995 or b[3] >= 0.995
            if edge and any(min(b[2], f[2]) > max(b[0], f[0]) and min(b[3], f[3]) > max(b[1], f[1])
                            for f in fig_boxes):
                return f'<div class="furn decor" style="{css};z-index:2"></div>'
            return f'<div class="furn decor" style="{css}"></div>'

        # THE PAGE'S OWN DECORATION, IN THE BOOK'S PAINT ORDER. Measured panels, bands, boxes
        # and rules (`pages[].decor`) and the page's art share one layer ordered by `z`, the
        # PDF's own sequence: the Class 12 opener paints its green panel OVER the header
        # picture's lower half, which is why the book shows no leaf there.
        decor = p.get("decor")
        # A FORMULA'S OWN STROKES ARE NOT DECORATION. The book draws a radical's sign as a path,
        # kept as an unfilled `panel`; drawn as its bounding rectangle, it boxed the typeset
        # `√(2GM/R)` (PHY11L ch07 p014). KaTeX draws the radical, so an unfilled stroke inside a
        # box an equation is typeset in is left out.
        if decor:
            eq_bbs = [b["bbox"] for n in _walk(doc["tree"]) if n.get("latex")
                      for b in n.get("boxes") or []
                      if b.get("bbox") and (b.get("page_file") or n.get("page_file")) == pf]

            def _in_eq(bb):
                return any(bb[0] >= q[0] - 0.01 and bb[2] <= q[2] + 0.01
                           and bb[1] >= q[1] - 0.01 and bb[3] <= q[3] + 0.01 for q in eq_bbs)
            # ...nor its fraction bars: a bar is a thin FILLED rule in the PDF, kept as a `rule`,
            # and drawn over the typeset fraction it struck through `R = v0^2 sin 2θ0 / g`,
            # `T_f = ...` and `φ ≅ 23.4°` (PHY11L ch03 p008, p014).
            # (a bar by its CENTRE: PHY11L ch11 p235's (11.15) third row starts left of the box
            # measured for the equation, and `constant/(1 − γ)`'s bar, 0.505-0.574, kept and
            # struck through the typeset `(1 − γ)`)
            def _centre_in_eq(bb):
                cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
                return (bb[3] - bb[1] < 0.004
                        and any(q[0] - 0.01 <= cx <= q[2] + 0.01 and q[1] - 0.005 <= cy <= q[3] + 0.005
                                for q in eq_bbs))
            decor = [dc for dc in decor
                     if not (dc.get("bbox") and (
                         (dc.get("kind") == "rule"
                          and (_in_eq(dc["bbox"]) or _centre_in_eq(dc["bbox"])))
                         or (dc.get("kind") == "panel" and not dc.get("fill")
                             and _in_eq(dc["bbox"]))))]
            # ...nor a TABLE's own fills and rules where the table prints as its crop (physics):
            # the crop already holds them, and drawn again they covered it -- PHY11O ch09 p009's
            # Tables 9.3 and 9.4 printed as empty grey columns over their crops
            if doc.get("subject") == "physics":
                tb_bbs = [(n.get("image_bbox") or b["bbox"]) for n in _walk(doc["tree"])
                          if n.get("kind") == "table" and (n.get("image") or n.get("image_local"))
                          for b in (n.get("boxes") or [])[:1]
                          if b.get("bbox") and (b.get("page_file") or n.get("page_file")) == pf]
                # (...but the BAR A CAPTION IS SET ON stays: PHY12L ch05 p006's `TABLE 5.1 THE
                # DIPOLE ANALOGY` prints white on the grey bar heading the table, and the crop
                # starts under that bar so the live caption is not printed twice)
                cap_cs = [((cbx[0] + cbx[2]) / 2, (cbx[1] + cbx[3]) / 2)
                          for n in _walk(doc["tree"]) if n.get("kind") == "table"
                          for cbx in [((n.get("caption_box") or {}).get("bbox"))] if cbx
                          and ((n.get("caption_box") or {}).get("page_file") or n.get("page_file")) == pf]
                decor = [dc for dc in decor if not (dc.get("bbox") and any(
                    q[0] - 0.005 <= (dc["bbox"][0] + dc["bbox"][2]) / 2 <= q[2] + 0.005
                    and q[1] - 0.005 <= (dc["bbox"][1] + dc["bbox"][3]) / 2 <= q[3] + 0.005
                    for q in tb_bbs) and not (dc.get("kind") == "panel" and dc.get("fill") and any(
                        dc["bbox"][0] <= cx <= dc["bbox"][2] and dc["bbox"][1] <= cy <= dc["bbox"][3]
                        for cx, cy in cap_cs)))]
        # A FORMULA'S OWN PICTURE IS NOT ART: PHY11L ch10 p019 draws (10.19)'s `dQ/dt` as an
        # image; the formula is typeset in that box (KaTeX), and the picture printed under it --
        # two `dQ/dt`s, one over the other. Page art centred in a typeset equation's box goes.
        _eqb = ([b["bbox"] for n in _walk(doc["tree"]) if n.get("latex")
                 for b in n.get("boxes") or []
                 if b.get("bbox") and (b.get("page_file") or n.get("page_file")) == pf]
                if doc.get("subject") == "physics" else [])

        def _eq_art(a):
            ab = a.get("bbox")
            if not ab or not _eqb:
                return False
            cx, cy = (ab[0] + ab[2]) / 2, (ab[1] + ab[3]) / 2
            return any(q[0] - 0.005 <= cx <= q[2] + 0.005 and q[1] - 0.005 <= cy <= q[3] + 0.005
                       and (ab[2] - ab[0]) * (ab[3] - ab[1]) <= 1.5 * (q[2] - q[0]) * (q[3] - q[1])
                       for q in _eqb)
        arts = [a for a in (p.get("art") or []) if not _eq_art(a)]
        # AN UNDERLINED HEADING CARRIES ITS OWN UNDERLINE. The Notes page closing PHY12L ch09
        # rules `Notes` 2.5pt under its baseline; drawn at the book's place, the rule ran through
        # the substitute face's lower baseline. A thin dark rule along a title's or heading's foot,
        # as wide as it, is set as the heading's underline instead, under its own baseline.
        _ul_ids = set()
        if decor:
            _hds = [(id(n_), bb_) for n_, bb_, _t, _m in by_page.get(pf, [])
                    if n_.get("kind") in ("chapter_title", "section") and bb_]
            _keep = []
            for dc in decor:
                b_ = dc.get("bbox")
                hit_ = None
                if (b_ and (b_[3] - b_[1]) < 0.004 and (dc.get("fill") or "").lower()
                        in ("#231f20", "#000000", "#231f1f")):
                    hit_ = next((hid for hid, hb in _hds
                                 if abs(b_[0] - hb[0]) < 0.01 and abs(b_[2] - hb[2]) < 0.012
                                 and (hb[1] + hb[3]) / 2 < b_[1] < hb[3] + 0.01), None)
                if hit_ is not None:
                    _ul_ids.add(hit_)
                else:
                    _keep.append(dc)
            decor = _keep
        if decor is not None:
            layer = sorted([(dc.get("z") if dc.get("z") is not None else -1, 1, _decor(dc))
                            for dc in decor] +
                           [(a.get("z") if a.get("z") is not None else -1, 0, _art(a))
                            for a in arts], key=lambda t: (t[0], t[1]))
            art = "".join(h for _z, _k, h in layer)
        else:
            art = "".join(_art(a) for a in arts)

        def _rail(r):
            st = r.get("style") or {}
            if not r.get("items") or not st:
                return (f'<div class="blk rail" style="left:{r["bbox"][0] * W:.2f}mm;'
                        f'top:{r["bbox"][1] * H:.2f}mm;'
                        f'width:{max((r["bbox"][2] - r["bbox"][0]) * W, 28):.2f}mm">'
                        f'{esc(r["text"])}</div>')
            # As printed: each entry its own number, the title hung at the measured indent,
            # in the rail's measured face, size and colour.
            size = st.get("size") or 10.0
            # THE TITLE HANGS, EVEN WHEN THE INDENT COULD NOT BE MEASURED. `_rail_indent`
            # needs the entry's own line boxes, and an entry the opener splitter rebuilt
            # carries none, so every Physics entry fell to the inline path: number and title
            # run together on one line, which then wrapped inside the narrow rail and printed
            # over the entry below it. Measured on PHY11L ch01 p001 the number sits at x 78.2
            # and the title at x 103.7 -- 25.5pt, almost exactly the 2.55em this falls back to.
            ind = r.get("indent_pt") or (size * 2.55 if any(
                (it.get("num") or "").strip() for it in r["items"]) else None)

            def num(it):
                # PHY11 sets the number bold over a light title (`num_b`, extract_page_layout).
                t = esc(it.get("num") or "")
                return f"<b>{t}</b>" if t and r.get("num_b") else t
            if ind:
                rows = "".join(
                    f'<div class="ri" style="padding-left:{ind:.1f}pt;text-indent:-{ind:.1f}pt">'
                    f'<span class="rn" style="width:{ind:.1f}pt">{num(it)}</span>'
                    f'{esc(it["title"])}</div>' for it in r["items"])
            else:
                # No measured indent (Class 11 sets each entry as one line, `2.1 Kingdom
                # Monera`): number and title inline, one space apart, as printed.
                rows = "".join(
                    f'<div class="ri">{" ".join(x for x in (num(it), esc(it["title"])) if x)}'
                    f'</div>' for it in r["items"])
            # AS WIDE AS THE PANEL, not as wide as this entry's own words. Each entry's box
            # is the union of the lines it happens to have, so `1.1 Introduction` was sized to
            # `Introduction` -- and the longer titles, given a column narrower than the book's,
            # wrapped to a second line and printed over the entry below. The rail's measured
            # width is the column the book actually sets them in.
            _cw = ((getattr(d, "opener", None) or {}) or {}).get("contents") or {}
            _w = (r["bbox"][2] - r["bbox"][0]) * W + 2
            if _cw.get("width_pt"):
                _w = max(_w, _cw["width_pt"] * PT_MM - 3.0)
            return (f'<div class="blk railx" style="left:{r["bbox"][0] * W:.2f}mm;'
                    f'top:{r["bbox"][1] * H - size * 0.25 * PT_MM:.2f}mm;'
                    f'width:{_w:.2f}mm;font-size:{size}pt;'
                    f'line-height:{size * 1.4:.2f}pt;color:{st.get("color") or "#231f20"}'
                    # NOT the measured face. `style` is the entry's FIRST run -- the bold
                    # numeral -- so taking its font set the whole rail in Bookman-Demi. The
                    # book sets only the number in the demi face and the title in the body
                    # face, and the demi titles were wide enough to wrap a line further than
                    # the book does, which is what pushed 1.5 over 1.6.
                    f'">{rows}</div>')
        rail = "".join(_rail(r) for r in (p.get("contents_rail") or []))

        blocks = []
        for _box_key, members in grouped.get(pf, []):
          shared = len(members) > 1
          inner = []
          for n, bb, body, marks in members:
            kind = n.get("kind")
            # TEXT PRINTED INSIDE A FIGURE IS ALREADY IN ITS CROP. Figure 5.16's floral formula
            # (BIO11L ch05 p067) is a line of text under the diagram, inside the artwork box; the
            # crop shows it as printed, and setting it again as live text overprinted the two.
            # It stays in the JSON and the Markdown -- only the page does not draw it twice.
            # The crop is the artwork box plus its pad, so the test uses that region (0.008 of
            # the sheet); across every built chapter only that one formula line matches.
            crops = [[f[0] - 0.008, f[1] - 0.008, f[2] + 0.008, f[3] + 0.008] for f in fig_boxes]
            if kind == "para" and any(
                    min(bb[2], f[2]) > max(bb[0], f[0]) and min(bb[3], f[3]) > max(bb[1], f[1])
                    and (min(bb[2], f[2]) - max(bb[0], f[0])) * (min(bb[3], f[3]) - max(bb[1], f[1]))
                    >= 0.8 * (bb[2] - bb[0]) * (bb[3] - bb[1]) for f in crops):
                continue
            # A GRID TABLE'S BLOCK SETS ITS CAPTION FIRST, so the block spans the caption's box
            # too. Measured apart (BIO11O ch09 p143), the grid box alone started Table 9.2 at its
            # header row and 7mm in from the caption's edges: the caption then pushed the
            # narrowed, re-wrapped grid down over the paragraph under it.
            cbx = n.get("caption_box") or {}
            cb = cbx.get("bbox")
            if (kind == "table" and n.get("table_grid") and cb
                    and cbx.get("page_file") in (None, pf) and cb[1] < bb[1]
                    and cb[3] <= bb[1] + 0.01 and min(cb[2], bb[2]) > max(cb[0], bb[0])):
                bb = [min(bb[0], cb[0]), cb[1], max(bb[2], cb[2]), bb[3]]
            w_mm = max((bb[2] - bb[0]) * W, 4.0)
            style = f'left:{bb[0] * W:.2f}mm;top:{bb[1] * H:.2f}mm;width:{w_mm:.2f}mm'
            # SET THE TYPE TO THE LINES THE BOOK GAVE IT. The block's printed height is
            # `line_count x line_pitch_pt`, both measured off the page, so the fragment
            # occupies the rectangle it occupied in the book. That is the one thing a
            # reflowed render can never guarantee, because reflow depends on the reader's
            # font metrics rather than the book's.
            # (a pitch under the type is no line pitch: an inline fraction's rows measured as
            # lines gave PHY11O ch02 p005's paragraph 6pt for 10pt type, every line on the last)
            if n.get("line_pitch_pt"):
                lp_ = float(n["line_pitch_pt"])
                ps_ = float(n.get("print_size_pt") or 0)
                if ps_ and lp_ < ps_ * 1.05:
                    lp_ = ps_ * 1.2
                style += f';line-height:{lp_:.2f}pt'
            # THE TYPE MUST FIT THE BOX IT WAS MEASURED IN.
            #
            # A title given a flat 24pt inside a box measured for the book's own setting wraps
            # to three lines and spills downward over whatever is positioned beneath it --
            # which is how "CHAPTER 1 / THE LIVING WORLD" came to sit on top of the opening
            # paragraph, and "UNIT 1" on top of its own subtitle. Absolute positioning gives
            # a block no room to push its neighbours away; it simply overlaps them.
            #
            # The box height and the printed line count are both measured, so the size that
            # fits is arithmetic: one line gets the box's height divided by the leading.
            # This is the same reasoning as `fit_factor`, applied per block instead of per
            # page, and it means a heading can never overlap the text under it.
            box_h_pt = (bb[3] - bb[1]) * H_pt
            lines = int(n.get("line_count") or 0) or 1
            # A FRAGMENT OF A PARAGRAPH BROKEN ACROSS PAGES has its own number of lines.
            # `line_count` is the node's first box's -- BIO11L ch01's `... All` / `these,
            # based on ...` counted p007's 2 lines, so p008's 4-line half was fitted to a box
            # that runs only from the first line's top to the last glyph's foot, and its type
            # came out a size smaller than the page around it. The box spans (lines - 1)
            # pitches plus one line's glyphs, so the count follows from the measured pitch.
            pitch_pt = float(n.get("line_pitch_pt") or 0)
            if pitch_pt and body != (n.get("body") or "") and box_h_pt > pitch_pt:
                lines = max(1, round((box_h_pt - 0.75 * pitch_pt) / pitch_pt) + 1)
            fitted = (box_h_pt / lines) / 1.21 if box_h_pt > 0 else 0
            # THE PRINTED SIZE, WHEN THE TEXT LAYER MEASURED ONE, BEATS EVERY ESTIMATE.
            # The box-fitted size is a reconstruction from height; `print_size_pt` is what the
            # PDF says the book set. Fitting gave `Unit 1` a size that wrapped it.
            if n.get("print_size_pt"):
                style += f';font-size:{float(n["print_size_pt"]):.2f}pt'
            elif kind in ("chapter_title", "section", "summary", "exercises") and fitted >= 6:
                style += f';font-size:{min(fitted, 40.0):.2f}pt'
            elif n.get("size_pt"):
                style += f';font-size:{float(n["size_pt"]):.2f}pt'
            elif n.get("size_rel") and abs(float(n["size_rel"]) - 1.0) > 0.02:
                # 1.000em is not a size, it is noise that overrides the stylesheet with the
                # value the stylesheet already has.
                style += f';font-size:{float(n["size_rel"]):.3f}em'
            # THE PRINTED INK AND FACE, NOT A COLOUR CHOSEN BY KIND. The stylesheet painted
            # every title blue and every block Bookman; the unit opener prints near-black
            # AvantGarde. Measured ink wins; A2L's image-sampled colour is the fallback.
            if n.get("ink") or n.get("text_color"):
                style += f';color:{n.get("ink") or n["text_color"]}'
            style += _face(n.get("print_font"))
            # A face read off the FIRST run is not the block's face when the bold is a mark on
            # part of it: `Floral Formula:` is bold and the formula after it is not (BIO11L ch05
            # p069), but the whole line printed bold. The marks carry the bold; the block is set
            # regular when they cover less than nine-tenths of it.
            _bm = [m for m in (marks or []) if m.get("b")]
            if kind in ("para", "list", "question") and _bm and sum(
                    m["to"] - m["from"] for m in _bm) < 0.9 * len((body or "").strip()):
                style += ";font-weight:400"
            # Overprinted ("fake bold") type prints bold whatever its face's name says.
            if n.get("print_bold"):
                style += ";font-weight:700"
            # Small caps where the book set them -- a heading's title is true case now, and
            # its face is the node's `small_caps`, not capital letters in the text.
            if n.get("small_caps"):
                style += ";font-variant:small-caps"
            # A numbered heading's turnover lines hang under its first word (`hang_pt`,
            # measured): PHY12L ch02 p018's `3. The interior ... in` / `the static situation`
            if kind == "section" and n.get("hang_pt"):
                _h = float(n["hang_pt"]) * PT_MM
                style += f";padding-left:{_h:.2f}mm;text-indent:-{_h:.2f}mm;box-sizing:border-box"
            # A LINE THE BOOK SET AS ONE LINE STAYS ONE LINE. A substitute font is never quite
            # the book's width, and a one-line title that wraps prints its second line over
            # whatever is placed beneath it. Lines the book broke are broken at the same place.
            # Only for TITLES AND LABELS. A short justified paragraph also carries line starts,
            # but forcing its breaks would set it ragged-left; it flows in its measured box.
            breaks = n.get("line_starts") or []
            if kind in ("para", "list", "question") and len(body or "") > 60:
                breaks = []
            # Never on a table or figure: their `line_count` describes the caption line, and
            # inherited `nowrap` ran every table cell into its neighbour.
            # `line_count` must be MEASURED as 1 -- a node without one (an exercise question
            # cut from a larger block) is not a one-liner, and forbidding it to wrap ran
            # BIO11L ch03's exercises 2 and 4 off the right of the sheet.
            # A HEADING ONE LINE DEEP IS ONE LINE even unmeasured: `11.8 THE C4 PATHWAY` (BIO11L
            # ch11 p145) came with an agent box and no `line_count`, wrapped `PATHWAY` and set
            # it over the paragraph below.
            sz = float(n.get("print_size_pt") or 0) or 13.0
            fit_one = False
            # (counted as PRINTED: an inline formula's LaTeX is not its width -- PHY12L ch07
            # p008's `To find the current, we use the relation $\displaystyle i = rac{
            # \mathrm{d}q}{\mathrm{d}t}$` is 92 characters for 47 printed, judged two lines,
            # wrapped, and `i = dq/dt` fell under its sentence)
            n_vis = len(re.sub(r"\$([^$]*)\$", lambda m_: re.sub(
                r"\\[A-Za-z]+|[{}^_\\\s]", "", m_.group(1)), body or ""))
            one_line = n.get("line_count") == 1 or (
                kind == "section" and not n.get("line_count") and 0 < box_h_pt < 1.8 * sz)
            # ...and only if the text could be one line of that width: PHY11L ch03 p012's
            # `It can be easily verified ...` kept the box of its first line only, four lines of
            # text were set unwrapped, and the line ran across the gutter over (3.34b)'s column.
            # (a list item or box too: PHY11L ch07 p013's summary item 3(b), two lines in the book,
            # came as a fragment counted one line deep, was set unwrapped and ran off the page)
            # (at 1.1 lines' worth for a list or box: item 3(c), 130 characters on a 92-character
            # line, passed the paragraph's 1.6 and was shrunk to one line)
            if one_line and kind in ("para", "list", "box") and n_vis > (
                    1.6 if kind == "para" else 1.1) * w_mm / PT_MM / (sz * 0.5):
                one_line = False
            # ...and a paragraph one line deep whose words fit its width is one line, measured or
            # not: PHY11O ch13 p009's `Hence difference ΔV/V = 0.44 %.` is 18pt deep with its
            # stacked fraction, wrapped `ΔV/V = 0.44 %.` onto a second line and set it over the
            # sentence under it
            if (not one_line and kind == "para" and 0 < box_h_pt < 2.0 * sz
                    and n_vis * sz * 0.5 <= 1.1 * w_mm / PT_MM):
                one_line = True
                # (its measured breaks are the fraction's rows, not lines: `Δ` then `V/V`)
                breaks = []
                fit_one = True
            if (one_line or breaks) and kind not in ("table", "figure"):
                style += ";white-space:nowrap"
                if not n.get("align"):
                    style += ";text-align:left"
                # A one-line paragraph is never squeezed into a box the text layer measured
                # short: the floral formula's glyphs sit outside its extent (BIO11L ch05 p069),
                # and the fit shrank the whole line to fit 36mm. Its width is a minimum.
                # (...but one judged a line here keeps its width, so the fit can shrink it: PHY11L
                # ch05 p005's `Once again multiplying both sides by m/2 , we obtain`, a full
                # line, grew past its column at a min-width and ran into the other)
                if kind == "para" and not fit_one and len(body or "") <= 40:
                    style = style.replace(f"width:{w_mm:.2f}mm", f"min-width:{w_mm:.2f}mm", 1)
            # A FILL IS A TINT BEHIND THE TYPE, NEVER THE TYPE'S OWN INK.
            # `fill` is measured per node and on this corpus it is frequently #000000 -- the
            # ink, not a panel. Painting it as a background put seven black rectangles behind
            # black text, erasing the chapter title and both figure captions. Only a LIGHT
            # tint can be a background, so anything dark is ignored.
            fill = n.get("layout_fill") or n.get("fill")
            # ...AND NONE WHERE THE PAGE DRAWS THE PANEL ITSELF (physics): the decor paints the
            # book's tint exactly where it prints. PHY11L ch09 p004's `Example 9.2 ...` and its
            # `Answer` were read as one box, and its own fill painted the answer's lines blue
            # too, where the book sets the answer on white under the Example's panel.
            if doc.get("subject") == "physics" and fill and any(
                    dc.get("fill") and dc.get("kind") != "glyph" and dc.get("bbox")
                    and min(dc["bbox"][2], bb[2]) > max(dc["bbox"][0], bb[0])
                    and min(dc["bbox"][3], bb[3]) > max(dc["bbox"][1], bb[1])
                    for dc in (p.get("decor") or [])):
                fill = None
            if isinstance(fill, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", fill or ""):
                r_, g_, b_ = (int(fill[i:i + 2], 16) for i in (1, 3, 5))
                # ...AND NEVER A GROUND THE PAGE ALREADY PAINTS. `fill` is the largest filled
                # rect CONTAINING the element, which on a chapter opener is the hero panel --
                # already drawn full width as page decor. Painted again behind the block it
                # shows as a coloured rectangle around the type, exactly the size of the text
                # box: PHY12L ch01 p001 drew a #6dcff6 slab behind `Chapter One` and the title.
                # A tint only belongs to a block that is the ONLY thing standing on it.
                covered = False
                for dc in (p.get("decor") or []):
                    if (dc.get("fill") or "").lower() != fill.lower():
                        continue
                    db = dc.get("bbox") or []
                    nb = bb if isinstance(bb, (list, tuple)) and len(bb) == 4 else None
                    if len(db) == 4 and nb and db[0] <= nb[0] + 0.01 and db[2] >= nb[2] - 0.01 \
                            and db[1] <= nb[1] + 0.01 and db[3] >= nb[3] - 0.01:
                        covered = True
                        break
                if (r_ * 299 + g_ * 587 + b_ * 114) / 1000 >= 160 and not covered:
                    style += f';background:{fill}'
            # A paragraph's first-line indent, as measured on the page -- applied only to the
            # fragment that starts the paragraph, never to a page-break continuation.
            if n.get("first_indent_pt") and kind in ("para", "box") and (
                    not n.get("char_ranges") or body == (n.get("body") or "")[:len(body)]):
                style += f';text-indent:{float(n["first_indent_pt"]):.1f}pt'
            if (n.get("align") or "") in ("center", "right", "justify"):
                style += f';text-align:{n["align"]}'

            # A lettered figure is carried by its panels alone -- no combined image to fall back on.
            if kind == "figure" and (n.get("image") or n.get("image_local") or any(
                    q.get("image") or q.get("image_local") for q in n.get("panels") or [])):
                # A figure we drew ourselves and checked against the print (step FIGP) is shown
                # in place of its crop; it is drawn on the page's own geometry, so it sits in
                # the crop's box exactly (build_chapter_json._attach_drawn_figures).
                # ...but THE EXACT PAGE SHOWS THE BOOK'S OWN PICTURE when it has one. The redraws
                # differ from the print: PHY12L ch01 p010's Fig. 1.4 got blue halos round its
                # spheres and black ceilings for cyan, on white for the panel's grey, and p012's
                # Fig. 1.6 a rectangle of gradient for the triangle's. The drawing stays in the
                # JSON (`image_drawn`) and the Markdown; the page is the book's.
                src = n.get("image") or n.get("image_local") or n.get("image_drawn")
                h_mm = (bb[3] - bb[1]) * H
                panels = [q for q in n.get("panels") or []
                          if fig_src(q) and q.get("bbox")]
                if panels:
                    # Each panel at its OWN measured box, from its own file -- the page shows
                    # exactly what the book prints, and every picture is separately addressable.
                    num = f"Figure {n['number']}" if n.get("number") else "Figure"
                    for q in panels:
                        qb = q["bbox"]
                        blocks.append(
                            f'<figure class="blk fig" style="left:{qb[0] * W:.2f}mm;'
                            f'top:{qb[1] * H:.2f}mm;width:{(qb[2] - qb[0]) * W:.2f}mm;'
                            f'height:{(qb[3] - qb[1]) * H:.2f}mm">'
                            f'<img src="{esc(fig_src(q))}" '
                            f'alt="{esc(num + " " + q["label"])}"></figure>')
                else:
                    # At the CROP's rect when it is known: the crop is the box plus a pad, and
                    # fitted into the box it shrank (BIO12L ch05 p084 Griffith diagram, 0.8x).
                    ib = n.get("image_bbox")
                    fstyle = (f"{style};height:{h_mm:.2f}mm" if not ib or n.get("page_file") != pf
                              else f"left:{ib[0] * W:.2f}mm;top:{ib[1] * H:.2f}mm;"
                                   f"width:{(ib[2] - ib[0]) * W:.2f}mm;"
                                   f"height:{(ib[3] - ib[1]) * H:.2f}mm")
                    # A CROP REACHING A FEW POINTS INTO TEXT BESIDE IT is clipped at that text:
                    # PHY11L ch05 p006's Fig. 5.4 crop takes the `r` of the `Answer` heading
                    # beside it, and printed `Answe` + `r` over the plot's `F`.
                    fb_ = ib if ib and n.get("page_file") == pf else bb
                    cl, cr = 0.0, 0.0
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        if m_ is n or m_.get("kind") == "figure" or not (_t or "").strip():
                            continue
                        if min(b_[3], fb_[3]) - max(b_[1], fb_[1]) <= 0.3 * (b_[3] - b_[1]):
                            continue
                        if b_[0] < fb_[0] < b_[2] < fb_[0] + 0.02:
                            cl = max(cl, (b_[2] - fb_[0] + 0.002) * W)
                        if fb_[2] - 0.02 < b_[0] < fb_[2] < b_[2]:
                            cr = max(cr, (fb_[2] - b_[0] + 0.002) * W)
                    # ...and at the edges of the PANEL it stands in: PHY12L ch01's Figs. 1.4 and 1.6
                    # are cut wider than their Example's grey panel, and the crop carried strips of
                    # the panel's blue side bars, printed as blue lines down both sides
                    _fcx, _fcy = (fb_[0] + fb_[2]) / 2, (fb_[1] + fb_[3]) / 2
                    _pans = [dc["bbox"] for dc in (p.get("decor") or [])
                             if dc.get("kind") == "panel" and dc.get("fill") and dc.get("bbox")
                             and dc["bbox"][0] <= _fcx <= dc["bbox"][2]
                             and dc["bbox"][1] <= _fcy <= dc["bbox"][3]
                             and dc["bbox"][2] - dc["bbox"][0] < 0.9
                             and dc["bbox"][0] > fb_[0] - 0.05 and dc["bbox"][2] < fb_[2] + 0.05]
                    if _pans:
                        _pn = min(_pans, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
                        if _pn[0] > fb_[0]:
                            cl = max(cl, (_pn[0] - fb_[0]) * W)
                        if _pn[2] < fb_[2]:
                            cr = max(cr, (fb_[2] - _pn[2]) * W)
                    # ...and at its TOP or FOOT, its own caption included: the crop's pad took the
                    # top of PHY11L ch05 p019's printed `Fig. 5.12`, and the live caption drawn
                    # on it printed the label twice, one over the other
                    ct, cb_ = 0.0, 0.0
                    texts = []
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        if m_ is n or m_.get("kind") == "figure" or not (_t or "").strip():
                            continue
                        # (a paragraph set round the figure by its LINES: PHY12L ch04 p006's `The
                        # time taken ...` runs beside Fig. 4.6 and only its last line goes under
                        # it; its whole box crossed the figure's foot and cut `radius` off)
                        geo_ = [g["bbox"] for gs in ([m_.get("line_geom")]
                                                     + list(m_.get("frag_line_geom") or []))
                                for g in (gs or []) if isinstance(g, dict) and g.get("bbox")
                                and b_[1] - 0.005 <= g["bbox"][1] and g["bbox"][3] <= b_[3] + 0.005]
                        texts += geo_ or [b_]
                    capb = (n.get("caption_box") or {})
                    if capb.get("bbox") and (capb.get("page_file") or n.get("page_file")) == pf:
                        texts.append(capb["bbox"])
                    # ...a NARROW text at the foot (a caption under the middle of a wide crop) is
                    # cut out as a notch, not across the crop: Fig. 5.12's `x` (PHY11L ch05 p019)
                    # hangs under the axis's tip level with `Fig. 5.12`, and a full-width cut
                    # took it off with the caption's top
                    notch = None
                    fw_ = fb_[2] - fb_[0]
                    for b_ in texts:
                        if min(b_[2], fb_[2]) - max(b_[0], fb_[0]) <= 0.3 * (b_[2] - b_[0]):
                            continue
                        if b_[1] < fb_[3] < b_[3] and b_[1] > fb_[3] - 0.03:
                            d_ = (fb_[3] - b_[1] + 0.002) * H
                            if (b_[2] - b_[0]) < 0.6 * fw_ and fw_ > 0:
                                nx0 = max(0.0, (b_[0] - 0.004 - fb_[0]) / fw_)
                                nx1 = min(1.0, (b_[2] + 0.004 - fb_[0]) / fw_)
                                if notch is None or d_ > notch[2]:
                                    notch = (min(nx0, notch[0]) if notch else nx0,
                                             max(nx1, notch[1]) if notch else nx1, d_)
                            else:
                                cb_ = max(cb_, d_)
                        if b_[1] < fb_[1] < b_[3] and b_[3] < fb_[1] + 0.03:
                            ct = max(ct, (b_[3] - fb_[1] + 0.002) * H)
                    if notch and notch[2] <= cb_:
                        notch = None
                    if notch:
                        # the same insets, as a polygon with the notch cut up into its foot
                        x0_, x1_ = f"{cl:.2f}mm", f"calc(100% - {cr:.2f}mm)"
                        yb = f"calc(100% - {cb_:.2f}mm)"
                        yn = f"calc(100% - {notch[2]:.2f}mm)"
                        nx0, nx1 = f"{notch[0] * 100:.2f}%", f"{notch[1] * 100:.2f}%"
                        fstyle += (f";clip-path:polygon({x0_} {ct:.2f}mm,{x1_} {ct:.2f}mm,"
                                   f"{x1_} {yb},{nx1} {yb},{nx1} {yn},{nx0} {yn},"
                                   f"{nx0} {yb},{x0_} {yb})")
                    elif cl or cr or ct or cb_:
                        fstyle += f";clip-path:inset({ct:.2f}mm {cr:.2f}mm {cb_:.2f}mm {cl:.2f}mm)"
                    # a redrawn (transparent) figure on the ground the book prints it on
                    if src == n.get("image_drawn") and n.get("image_ground"):
                        fstyle += f";background:{n['image_ground']}"
                    blocks.append(
                        f'<figure class="blk fig" style="{fstyle}">'
                        f'<img src="{esc(src)}" alt="{esc(n.get("caption") or n.get("alt") or "")}">'
                        f'</figure>')
                # THE CAPTION IS PRINTED TEXT AND IS DRAWN AS TEXT, at its own measured box.
                # Only the artwork was being placed, so every figure lost its caption on the
                # page -- `Figure 1.1 Taxonomic categories ...` existed in the data and
                # nowhere on the sheet.
                blocks.append(_caption_block(n, pf))
                continue
            # A TABLE THE BOOK DRAWS is printed from its crop: rules, tints and outlined glyphs,
            # with no text layer to set a grid from (BIO12L ch05 Table 5.1, the genetic code).
            # The caption is live text at its own box; the crop is shown from under it.
            cb = (n.get("caption_box") or {}).get("bbox")
            ib = n.get("image_bbox") or bb
            # PHYSICS TABLES TOO: Table 1.1 is set over cyan header bars and grey cell fills in
            # two header rows; typeset from its grid it lost all three (PHY11L ch01 p002). The
            # crop is the book's table; the grid stays the data in the JSON and the Markdown.
            # ...WITH OR WITHOUT A CAPTION: the chapter-end summary tables print none, and
            # typeset from the grid they kept the page's grey column bands and fraction bars as
            # decoration, out of line with the grid (PHY11L ch03 p019; ch02 p010 came out orange).
            if kind == "table" and (n.get("grid_drawn") or doc.get("subject") == "physics") \
                    and (cb or doc.get("subject") == "physics") \
                    and (n.get("image") or n.get("image_local")):
                # (from under the caption only when the caption is ABOVE: PHY11L ch13 p263's Fig.
                # 13.6 is a boxed table captioned below, and started at the caption's foot the
                # crop took a negative height and printed nothing)
                # (above = its middle above the crop's: a crop that begins at or over its caption,
                # PHY11L ch14's Table 14.1, starts under it, or the caption prints twice)
                top = (max(cb[3], ib[1]) if cb and (cb[1] + cb[3]) / 2 < (ib[1] + ib[3]) / 2
                       else ib[1])
                # ...and from under the BAR the caption is set on (kept as page decor above):
                # cut at the caption's foot, Table 5.1's grey bar printed as a sliver under a
                # dark caption floating over the page
                _bar = None
                if cb:
                    _ccx, _ccy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
                    _bars = [dc for dc in (p.get("decor") or []) if dc.get("kind") == "panel"
                             and dc.get("fill") and dc.get("bbox")
                             and dc["bbox"][0] <= _ccx <= dc["bbox"][2]
                             and dc["bbox"][1] <= _ccy <= dc["bbox"][3]
                             and dc["bbox"][3] - dc["bbox"][1] < 0.06]
                    if _bars:
                        _bar = min(_bars, key=lambda dc: (dc["bbox"][2] - dc["bbox"][0])
                                   * (dc["bbox"][3] - dc["bbox"][1]))
                        if _bar["bbox"][3] < (ib[1] + ib[3]) / 2:
                            top = max(top, _bar["bbox"][3])
                blocks.append(
                    f'<div class="blk fig" style="left:{ib[0] * W:.2f}mm;top:{top * H:.2f}mm;'
                    f'width:{(ib[2] - ib[0]) * W:.2f}mm;height:{(ib[3] - top) * H:.2f}mm;'
                    f'overflow:hidden"><img src="{esc(fig_src(n))}" '
                    f'alt="{esc(n.get("caption") or "")}" style="position:absolute;left:0;'
                    f'top:{(ib[1] - top) * H:.2f}mm;width:100%;height:{(ib[3] - ib[1]) * H:.2f}mm;'
                    f'object-fit:fill"></div>')
                # (on a DARK bar with no measured ink, the caption is printed white, as the
                # book prints it)
                _cn, _dark = n, False
                if _bar:
                    _f = _bar["fill"].lstrip("#")
                    _dark = len(_f) == 6 and sum(int(_f[i:i + 2], 16) for i in (0, 2, 4)) < 3 * 128
                if _dark and not n.get("caption_ink"):
                    _cn = {**n, "caption_ink": "#ffffff"}
                _cap = _caption_block(_cn, pf)
                # (...in small capitals, as PHY12L sets `TABLE 5.1 THE DIPOLE ANALOGY` and
                # `TABLE 5.2` on the bar)
                if _dark and _cap:
                    _cap = _cap.replace('class="blk cap" style="',
                                        'class="blk cap" style="font-variant:small-caps;', 1)
                blocks.append(_cap)
                continue
            if kind == "table" and n.get("table_grid"):
                # THE GRID, NOT A RUN-ON SENTENCE. Flattening the cells into one block loses
                # every row and column relationship -- which in a taxonomy table IS the
                # content: it is what says Panthera belongs to Felidae.
                g = n["table_grid"]
                rows = g["cells"]
                head = rows[0] if rows else []
                # The table's box starts at its `TABLE n.m` caption, so the caption is set
                # first and the grid under it -- drawing only the grid put the grid where the
                # caption prints and left the caption out entirely.
                cap = (n.get("caption") or "").strip()
                ital = n.get("cell_italics") or []
                t = [f'<div class="blk tbl" data-boxh="{(bb[3] - bb[1]) * H:.2f}" '
                     f'style="{style}">']
                if cap:
                    # with its marks: `Table 11.1` is set in small caps
                    cm = n.get("caption_marks") or []
                    t.append(f'<div class="tcap">{marked(cap, cm) if cm else esc(cap)}</div>')
                # A table the book prints with no tint (exercise 10's Column I / Column II) is
                # set plain: no ruled grid, no peach ground the page does not have.
                tinted = bool(n.get("table_fill") or n.get("table_header_fill"))
                # THE GRID FILLS THE DEPTH THE BOOK GAVE IT. The stylesheet's rows came out at
                # their minimum height, so Table 2.1 (BIO11L ch02 p011) ended 50mm above where
                # the book's does and left a hole before the next paragraph. A table's height
                # is spread over its rows and never clips: content taller than this still grows.
                ts = []
                # A grid on a filled ground fills it too: the page draws that ground and its
                # column rules (decor) at the book's depth, and Table 17.1's (BIO11O ch17 p272)
                # rows stopped short of them, leaving an empty ruled band under the last row.
                filled = bool(n.get("fill")) and str(n["fill"]).lower() not in (
                    "#000000", "#231f20", "#ffffff")
                if tinted or filled:
                    grid_mm = (bb[3] - bb[1]) * H - (6.2 if cap else 0.0)
                    if grid_mm > 10:
                        ts.append(f"height:{grid_mm:.2f}mm")
                # THE CELLS IN THE SIZE THE BOOK PRINTED THEM. The stylesheet's 9pt set BIO11L
                # ch11 p145's `In | Out` table (10.5pt in the book) visibly small, and as a plain
                # grid at `width:auto` it huddled in the left of its own tinted box.
                # THE BOOK'S OWN TINT, NOT BIOLOGY'S. The fills above are the Class 11
                # Biology peach, hard-coded; Physics prints its tables on grey #d1d3d4 under a
                # cyan #00aeef header bar, both measured by `_sample_fills` and carried on the
                # node. Rendered with the constants, every physics table came out peach -- the
                # one thing about the page a reader checks first. The constants stay as the
                # default for a table whose fill was never measured.
                if tinted:
                    tf = n.get("table_fill") if is_tint(n.get("table_fill")) else None
                    hf = (n.get("table_header_fill")
                          if is_tint(n.get("table_header_fill")) else None)
                    if tf:
                        ts.append(f"--tfill:{tf}")
                        ts.append(f"--tline:{hf or tf}")
                    if hf:
                        ts.append(f"--thfill:{hf}")
                if n.get("print_size_pt"):
                    ts.append(f"font-size:{float(n['print_size_pt']):.2f}pt")
                if not tinted and n.get("fill") and str(n["fill"]).lower() not in (
                        "#000000", "#231f20", "#ffffff"):
                    ts.append("width:100%")
                tstyle = f' style="{";".join(ts)}"' if ts else ""
                import join_agent_special

                def cell_html(ri, ci, c):
                    # A cell in LaTeX (`$[\mathrm{M}^{-1}]$`) is typeset, as an equation is; its
                    # source stays inside the span as the fallback when KaTeX cannot load.
                    if re.search(r"\$[^$]+\$", c or ""):
                        out = []
                        for piece in re.split(r"(\$[^$]+\$)", c):
                            if len(piece) > 2 and piece[0] == piece[-1] == "$":
                                uses_tex[0] = True
                                out.append(f'<span class="tex" data-tex="{esc(_katex_safe(piece[1:-1]))}">'
                                           f'{esc(piece[1:-1])}</span>')
                            elif piece:
                                out.append(_cell(piece, ital))
                        return "".join(out)
                    # A cell with sup/sub marks (`I<sup>A</sup>`) is set from its marks.
                    mk = join_agent_special.cell_marks(g, ri, ci, ital)
                    return marked(c, mk) if mk else _cell(c, ital)
                t.append(f'<table class="grid{"" if tinted else " plain"}"{tstyle}><thead><tr>'
                         + "".join(f"<th>{cell_html(0, ci, c)}</th>" for ci, c in enumerate(head))
                         + "</tr></thead><tbody>")
                for ri, r in enumerate(rows[1:], 1):
                    # A row holding text in its first cell only is a note set ACROSS the table
                    # (Table 4.3's `Can you tell which of these columns ...`, BIO12L ch04 p016):
                    # squeezed into column A it ran three lines deep, past the grid's box.
                    if len(r) > 1 and (r[0] or "").strip() and not any(
                            (c or "").strip() for c in r[1:]):
                        centre = (' style="text-align:center"' if len(r[0].strip()) > 40
                                  else "")
                        t.append(f'<tr><td colspan="{len(r)}"{centre}>'
                                 f'{cell_html(ri, 0, r[0])}</td></tr>')
                        continue
                    # A short cell is one printed line in the book: `Magnesium (Mg)` wrapped in
                    # Table 9.1 (BIO11L ch09 p105) and pushed the grid over its own footnote.
                    t.append("<tr>" + "".join(f"<td{' class=\"nw\"' if len(c or '') <= 16 else ''}>"
                                              f"{cell_html(ri, ci, c)}</td>"
                                              for ci, c in enumerate(r)) + "</tr>")
                t.append("</tbody></table></div>")
                blocks.append("".join(t))
                continue
            if not (body or "").strip() and not n.get("_cont"):
                continue
            cls = {"section": "h", "chapter_title": "ct", "question": "q",
                   "figure": "cap", "table": "cap", "summary": "h",
                   "exercises": "h"}.get(kind, "p")
            # (its underline, measured as a rule under it -- see `_ul_ids`: 2.5pt under the
            # baseline and as heavy as the book's 1.2pt rule)
            if id(n) in _ul_ids:
                style += (";text-decoration:underline;text-underline-offset:2.5pt;"
                          "text-decoration-thickness:1.2pt")
            num = (n.get("number") or "").strip() if kind == "question" else ""
            lead = f'<span class="qn">{esc(num)}.</span> ' if num else ""
            if num and "." in num:
                # Physics prints `1.3` -- chapter.question, bold, in the book's accent, no stop.
                # (PHY12L prints them in its text's black: Bookman-Demi #231f20 in every chapter
                # measured, ch02-ch11 -- set in the accent, 11.1 and 11.2 printed thin and blue)
                lead = (f'<span class="qn" style="font-weight:700;color:{q_num_ink}">'
                        f'{esc(num)}</span> ')
            # A QUESTION'S SUB-PARTS ARE ITS CONTENT, not decoration.
            # Moving them into `parts` made the Markdown correct and silently emptied this
            # render: question 7 lost all three sequences to compare and question 9 lost all
            # five terms to define, leaving two questions that cannot be answered. Anything
            # that moves content must be followed into every consumer of that content.
            sps = [sp for sp in (n.get("parts") or []) if (sp.get("body") or "").strip()
                   and sp.get("page_file") in (None, pf)]

            # `(a)` hangs: a wrapped sub-part line aligns under its text, as the book sets it.
            def hang(p_):
                return re.sub(r"^(\(\s?(?:[a-z]|[ivx]{1,4})\s?\))\s*",
                              r'<span class="ql">\1</span>', p_)
            first = next((i for i, sp in enumerate(sps) if sp.get("columns")), None)
            grid = ""
            if first is not None:
                # MATCH THE FOLLOWING: two aligned columns, as the book sets question 14
                # (BIO11L ch04 p054) -- not `(a) Operculum (i) Ctenophora` run together.
                # A real <table>, not a CSS grid of <div>s: the Markdown carries the pairs as a
                # table, and the BIO11O ch03 audit (Q11) failed an HTML that only LOOKED like one.
                head = sps[first - 2:first] if first >= 2 and not any(
                    sp.get("columns") for sp in sps[first - 2:first]) else []
                hcells = [marked(sp.get("body", ""), sp.get("marks") or []) for sp in head]
                # ...or the heads as ONE part split into its `columns` (`header`, ch22 ex. 4).
                if sps[first].get("header"):
                    head = [sps[first]]
                    hm_ = sps[first].get("column_marks") or [[], []]
                    hcells = [marked(sps[first]["columns"][k], hm_[k]) for k in (0, 1)]
                # ...or ONE part `Column I Column II`, as the agent reads the header line
                # (BIO11L ch15-ch19): it printed as a loose line, not over its two columns.
                hm = (re.match(r"^\s*(Column\s+I)\s+(Column\s+II)\s*$",
                               sps[first - 1].get("body", ""), re.I)
                      if not head and first >= 1 and not sps[first - 1].get("columns")
                      else None)
                if hm:
                    head = [sps[first - 1]]
                    bold = any(mk.get("b") for mk in sps[first - 1].get("marks") or [])
                    hcells = ["<b>%s</b>" % esc(g) if bold else esc(g) for g in hm.groups()]
                rows = []
                for sp in sps[first:]:
                    if sp.get("columns") and not sp.get("header"):
                        cm = sp.get("column_marks") or [[], []]
                        rows.append("<tr>" + "".join(
                            f'<td class="mc">{hang(marked(sp["columns"][k], cm[k]))}</td>'
                            for k in (0, 1)) + "</tr>")
                thead = ("<thead><tr>" + "".join(f'<th class="mh">{c}</th>' for c in hcells)
                         + "</tr></thead>") if hcells else ""
                grid = (f'<table class="qsub qmatch">{thead}<tbody>{"".join(rows)}'
                        f'</tbody></table>')
                taken = {id(sp) for sp in head} | {id(sp) for sp in sps if sp.get("columns")}
                sps = [sp for sp in sps if id(sp) not in taken]
            # A `tail` is the question's own closing line after its parts (`Draw a diagram to
            # illustrate your answer.`, BIO11O ch10 exercise 7): never on the parts' line.
            tails = [sp for sp in sps if sp.get("tail")]
            parts = [_q_marked(sp.get("body", ""), sp.get("marks") or [],
                               None if (n.get("parts_runon") or n.get("parts_inline"))
                               else sp.get("line_starts"), first=hang) for sp in sps
                     if not sp.get("tail")]
            # One printed line when the book set the parts on one line (`parts_inline`).
            # (an EMPTY one-line wrapper is no part: PHY12L ch06 p023's 6.4 is set line by line
            # with its run-on parts in its text, and the empty `qsub` stopped its lines)
            subs = (f'<div class="qsub">{"&ensp; ".join(parts)}</div>'
                    if n.get("parts_inline") and parts
                    else "".join(f'<div class="qsub">{p_}</div>' for p_ in parts)) + grid
            # PARTS CARRIED TO THE NEXT PAGE sit at the book's pitch, no gap between them: PHY11L
            # ch09 p021's 9.2 (c)-(e) took the stylesheet's 1.27 leading and 0.6mm margins in a
            # region measured at 10.8pt rows, and `(e)` printed over `9.3 Fill in the blanks ...`
            # (...and at the region's own left edge: the region is measured from the parts' labels,
            # and the stylesheet's 7mm under-the-stem margin set PHY12L ch08 p014's carried 8.2
            # (a)-(c) that much right of the book's, where `(a)` stands under the column's text)
            if n.get("_cont") and n.get("line_pitch_pt"):
                _lh = float(n["line_pitch_pt"])
                subs = subs.replace('<div class="qsub">',
                                    f'<div class="qsub" style="margin-top:0;margin-left:0;line-height:{_lh:.2f}pt;'
                                    f'text-align:justify">')
            elif n.get("_cont"):
                subs = subs.replace('<div class="qsub">',
                                    '<div class="qsub" style="margin-left:0;text-align:justify">')
            # ...and run on in the question's own paragraph when the book ran them on after
            # the stem (`parts_runon`): PHY11L ch05 p021's 5.21-5.23 print `... area A. (a) If
            # the wind ... (b) What is ...` as one paragraph. Set one per line they took six
            # lines more than the book's, and 5.20 rose onto Fig. 5.15's caption.
            # The value is how many leading parts run on; the rest start lines of their own
            # (5.23's `(b) Compare ...`).
            if n.get("parts_runon") and not grid and parts:
                k_ = int(n["parts_runon"])
                body_sps = [sp for sp in sps if not sp.get("tail")]
                subs = " " + " ".join(marked(sp.get("body", ""), sp.get("marks") or [])
                                      for sp in body_sps[:k_])
                subs += "".join(f'<div class="qsub">{p_}</div>' for p_ in parts[k_:])
            subs += "".join(f'<div class="qsub qtail">'
                            f'{marked(sp.get("body", ""), sp.get("marks") or [])}</div>'
                            for sp in tails)
            if shared:
                # inside a shared container: static, so they stack in reading order -- each in
                # the size, pitch and ink the book printed it in, so the group takes the height
                # the book gave it instead of the stylesheet's default 10.5pt at 1.27.
                gs = ""
                if n.get("print_size_pt"):
                    gs += f'font-size:{float(n["print_size_pt"]):.2f}pt;'
                if n.get("line_pitch_pt"):
                    gs += f'line-height:{float(n["line_pitch_pt"]):.2f}pt;'
                if n.get("ink"):
                    gs += f'color:{n["ink"]};'
                gs += _face(n.get("print_font")).lstrip(";")
                # lines split from one labelled block are the book's consecutive lines
                if n.get("label_line"):
                    gs += ";margin:0"
                # A QUESTION SET BESIDE ITS FIGURE KEEPS ITS OWN MEASURE. The group is as wide as
                # its widest question, so PHY11L ch02's 2.10, 2.17 and 2.18 -- printed in a narrow
                # column with Fig. 2.10, 2.14, 2.15 to their right -- ran full width straight
                # through the figures. A question whose measured box stops short of a figure
                # beside it is held to that box (+1mm: the substitute face sets a touch wider).
                own = next((b_["bbox"] for b_ in n.get("boxes") or []
                            if b_.get("bbox") and (b_.get("page_file") or n.get("page_file")) == pf),
                           None)
                # A question's measured box can be its STEM alone: PHY11L ch05 p018's 5.1 box
                # stops at `... positive or negative:`, and its parts (a)-(e) run on below it,
                # (c)-(e) beside the V(x) graphs of Fig. 5.11. Measured to the stem, no figure
                # met it and the parts ran full width under the graph's labels. Its parts reach
                # down to the next member of the group, so that is where the question ends.
                own_ext, own0 = False, own
                if own and sps and not n.get("parts_runon"):
                    k_ = next((i for i, m_ in enumerate(members) if m_[0] is n), None)
                    # (each member's OWN box: `bb` is the group's region for them all)
                    nxt_ = [b_["bbox"][1] for m_ in (members[k_ + 1:] if k_ is not None else [])
                            for b_ in m_[0].get("boxes") or []
                            if b_.get("bbox") and (b_.get("page_file") or m_[0].get("page_file")) == pf
                            and b_["bbox"][1] > own[3] + 0.01][:1]
                    if nxt_:
                        own = [own[0], own[1], own[2], min(nxt_) - 0.003]
                        own_ext = True
                left0 = members[0][1][0]
                # (a figure's box can start well left of its art -- Fig. 2.15's begins at 0.37
                # under 2.18's text -- so "beside" is: it reaches 5% past the question's edge)
                # (on the measured box: a stem of one short line, extended down over its parts,
                # would hold every part to that line's width)
                if own0 and own0[2] - own0[0] < q_measure[0] - 0.05 and any(
                        f[2] > own0[2] + 0.05
                        and min(f[3], own0[3]) - max(f[1], own0[1]) >= 0.3 * min(f[3] - f[1], own0[3] - own0[1])
                        for f in fig_boxes):
                    gs += f";max-width:{(own0[2] - left0) * W + 1:.2f}mm"
                # ...and a question whose LAST lines wrap beside a figure that starts below its
                # first line keeps those lines out of the figure: PHY11L ch02 p013's 2.9 prints
                # full width, then `is either greater than or equal to ...` beside Fig. 2.10,
                # and set full width those lines ran across the figure's (a). A floated spacer
                # as deep as the gap, then one as wide as the figure, wrap the text round it.
                sandbag = ""
                if own:
                    right_g = max(members[0][1][2], min(left0 + q_measure[0], 0.95))
                    # ...and its FIRST lines beside a figure that began above it: PHY11L ch05
                    # p021's 5.19 wraps four lines beside Fig. 5.15 (art and caption, from above
                    # the question down to its third line) and only its last runs full width;
                    # set full width it took two lines fewer and 5.20 rose onto the caption.
                    if True:
                        hit = [f for f in fig_boxes
                               if f[0] > own[0] + 0.3 * (own[2] - own[0]) and f[0] < own[2] - 0.02
                               and f[1] <= own[1] + 0.01 and f[3] > own[1] - 0.005]
                        if hit:
                            # the figure with its caption: every figure box touching the first
                            fx0 = min(f[0] for f in hit)
                            fy1 = max([f[3] for f in fig_boxes
                                       if f[0] < own[2] and f[2] > fx0 and f[1] < own[3]
                                       and f[3] > own[1]] or [own[1]])
                            if fy1 > own[1] + 0.003:
                                sandbag = (f'<span style="float:right;width:{(right_g - fx0) * W + 1:.2f}mm;'
                                           f'height:{(min(fy1, own[3]) - own[1]) * H:.2f}mm"></span>')
                    # (tried after the case below: a caption starting inside the question
                    # belongs to a figure that may have begun above it -- PHY11L ch05 p021's
                    # Fig. 5.15 -- and wrapped beside the caption alone, 5.19 rose a line)
                    for f in (fig_boxes if not sandbag else []):
                        if (f[0] > own[0] + 0.3 * (own[2] - own[0]) and f[0] < own[2] - 0.02
                                and own[1] + 0.01 < f[1] < own[3] - 0.01):
                            sandbag = (f'<span style="float:right;width:0;'
                                       f'height:{(f[1] - own[1]) * H:.2f}mm"></span>'
                                       f'<span style="float:right;clear:right;'
                                       f'width:{(right_g - f[0]) * W + 1:.2f}mm;'
                                       f'height:{(min(f[3], own[3] + (0 if own_ext else 0.05)) - f[1]) * H:.2f}mm"></span>')
                            break
                # The text hangs where the book hung it (`hang_pt`, measured), first line and
                # turnovers alike. With the stylesheet's 6.5mm column plus a justified word space,
                # BIO11L ch13's first lines started 3mm right of their own turnover lines.
                if lead and n.get("hang_pt"):
                    h = float(n["hang_pt"]) * PT_MM
                    gs += f";padding-left:{h:.2f}mm;text-indent:-{h:.2f}mm"
                    # (a MINIMUM width, and a space after it: `4.10` and `4.11` are wider than the
                    # hang `4.9` was measured for, and at a fixed width they ran into their first
                    # word -- `4.10A body of mass ...`, PHY11L ch04's exercises)
                    lead = (f'<span class="qn" style="min-width:{h:.2f}mm;padding-right:0.25em;'
                            f'box-sizing:border-box;font-weight:700;color:{q_num_ink}">'
                            f'{esc(num)}</span>'
                            if "." in num else
                            f'<span class="qn" style="min-width:{h:.2f}mm;padding-right:0.25em;'
                            f'box-sizing:border-box">{esc(num)}.</span>')
                # `data-bt`: where the book started this question, mm below the group's top, for
                # `pin` in `_FIT_JS` -- a question in a group of questions only, with its own box
                # on this page inside the group's region and in its left half (a box from
                # another column would pin it far down)
                bt = ""
                g0 = members[0][1]
                if (kind == "question" and own0 and not n.get("_cont")
                        and all(m_[0].get("kind") == "question" for m_ in members)
                        and g0[1] - 0.005 <= own0[1] <= g0[3]
                        and own0[0] < g0[0] + 0.5 * (g0[2] - g0[0])):
                    bt = f' data-bt="{(own0[1] - g0[1]) * H:.2f}"'
                _lead = lead
                body_html = (_q_marked(body, marks,
                                       None if (n.get("parts_runon") or n.get("parts_inline"))
                                       else n.get("line_starts"),
                                       first=lambda h_: _lead + h_)
                             if kind == "question" else lead + marked(body, marks))
                inner.append(f'<div class="grp {cls}"{bt} style="{gs}">{sandbag}'
                             f'{body_html}'
                             f'{subs}</div>')
            else:
                # `data-h`: the height the book printed this block at, for `_FIT_JS`. Only on
                # prose that wraps -- a one-line title or label is held by `nowrap` instead.
                # The target is `line_count x pitch` when both are measured: that is the height
                # N lines occupy at that line-height. The box itself runs only from the first
                # line's top to the last glyph's foot -- about 4pt short -- and fitting to it
                # squeezed paragraphs that were already set on exactly the book's lines.
                fit = ""
                if cls in ("p", "q") and lines > 1 and not breaks and box_h_pt > 0:
                    pitch = float(n.get("line_pitch_pt") or 0)
                    want_pt = max(box_h_pt, lines * pitch) if pitch else box_h_pt * 1.06
                    # ...but never down into the next block in the column: PHY11L ch03 p006's
                    # `This is represented in Fig. 3.9(c) ...` measured a 14pt pitch (its hats
                    # î, ĵ open two lines up) over 7 lines, 98pt, where the book sets it in 89
                    # with (3.13) 3pt under it -- the last line printed on the equation
                    below_ = [b_[1] for m_, b_, _t, _m in by_page.get(pf, [])
                              if m_ is not n and b_[1] > bb[3] - 0.004
                              and min(b_[2], bb[2]) - max(b_[0], bb[0]) > 0.02]
                    if below_:
                        room_pt = (min(below_) - bb[1]) * H_pt - 1.0
                        want_pt = max(box_h_pt, min(want_pt, room_pt))
                    fit = f' data-h="{want_pt * PT_MM:.2f}"'
                # LINE BY LINE, AT THE BOOK'S OWN BREAKS, where every printed line was measured
                # and matched (`line_geom`). Nothing is laid out: each line is placed in the box
                # it printed in, so a paragraph set around a figure keeps its shape and no
                # paragraph can run into the block below it. Fallback: the flowed block below.
                # AN EQUATION THE BOOK TYPESETS -- a stacked fraction, words set under formulas,
                # an arrow with its enzyme over it -- is typeset from its LaTeX. Printed as the
                # flat text, `rate = δP/δt` broke over two lines and the carbonic anhydrase
                # equilibrium lost its layout (BIO11L ch09 p113). The flat text stays inside the
                # span as the fallback when KaTeX cannot load.
                tex = n.get("latex") or ""
                physics = doc.get("subject") == "physics"
                # NCERT sets chemistry and enzyme schemes upright (`E + S   ES ⟶ EP`); a formula
                # that names no face of its own is set in roman, and a fraction keeps its italics.
                # Physics sets its quantities in ITALIC (l b, T, g), so it keeps the math face.
                if (tex and not physics and "\\frac" not in tex
                        and not re.search(r"\\(?:text|mathrm|mathbf)", tex)):
                    tex = "\\mathrm{" + tex + "}"
                if tex and physics:
                    # (at the COLUMN's measure at least -- the formula is set across it: held to a
                    # narrow measured box, p009's calorimeter row broke twice, `0.14 kg×` alone)
                    tex = _wrap_long_rows(tex, max(0.34 * W, (bb[2] - bb[0]) * W))
                    tex = _physics_display(tex)
                    # AN ARRAY OF ROWS IS SPREAD OVER ITS MEASURED DEPTH: PHY11L ch14 p021's 14.13
                    # lists (a)-(d) as one array; KaTeX packed the four rows into half the box
                    # the book prints them in, and left the rest empty
                    _t = tex.strip()
                    if (_t.startswith("\\begin{array}") and _t.endswith("\\end{array}")
                            and "\\\\[" not in _t and _t.count("\\begin{array}") == 1):
                        _r = _t.count("\\\\") + 1
                        _sz = float(n.get("print_size_pt") or 10.0)
                        _gap = (bb[3] - bb[1]) * H_pt / max(_r, 1) - 1.25 * _sz
                        if _r >= 3 and _gap > 0.25 * _sz:
                            tex = _t.replace("\\\\", "\\\\[%.1fpt]" % min(_gap, 1.5 * _sz))
                # A PHYSICS EQUATION'S NUMBER IS SET APART, at the column's edge (below). A
                # transcription carrying it inline (`... \quad (12.13)`) printed it in the middle
                # of the formula, over its last terms (PHY11L ch12 p006).
                _eqn = (n.get("eq_number") or "").strip() if physics else ""
                _nums = re.findall(_EQNO_RE, _eqn) or ([_eqn] if _eqn else [])
                for _one in (_nums if tex else []):
                    _num = re.escape(re.sub(r"[()\s]", "", _one))
                    tex = re.sub(r"(?:\\q?quad|\\[,;: ]|~|\s)*(?:\\text\{\s*)?\(\s*" + _num
                                 + r"\s*\)(?:\s*\})?", "", tex)
                # At the book's size: a displayed fraction, and names under a formula set as text
                # (`carbon dioxide` under CO₂ prints at body size, not KaTeX's script size).
                # ...but a ONE-LINE physics equation sets its fractions in the line, as the book
                # does (`Q = (2mvₓ)(½ nAvₓΔt)`): forced to display style it stood three lines tall
                # in a one-line box, and the fit shrank the whole formula to a footnote's size.
                # (...and one with no fraction in a box under 21pt: PHY11O ch07 p032's `L = Σ lᵢ =
                # Σ l_iz + Σ l_i⊥`, 18pt with its subscripts, got display-size sums 27pt tall
                # that reached up over the prose line above)
                _box_pt = (bb[3] - bb[1]) * H_pt
                _style = ("\\textstyle " if physics and (
                              _box_pt < 16.0 or (_box_pt < 21.0 and "\\frac" not in (tex or "")
                                                 and "\\dfrac" not in (tex or "")))
                          else "\\displaystyle ")
                # A CHAIN THE BOOK STACKS IS STACKED. `Volume of a water molecule = ... = 3×10⁻²⁹
                # m³ = (4/3)π(Radius)³` prints as three lines (PHY11L ch12 p005); transcribed as one,
                # it ran across both columns. A box several lines deep holding a one-line
                # formula is broken at its top-level `=`, the lines aligned on the sign.
                if physics and tex and "\\\\" not in tex and "\\begin" not in tex:
                    # a line holding a fraction (or a big bracket round one) stands about twice
                    # as deep as a plain line: (11.9) `C_v = (ΔQ/ΔT)_v = (ΔU/ΔT)_v` is one line
                    # (PHY11L ch11 p007), and counted at 18pt a line it was broken in two
                    _line = 34.0 if re.search(r"\\(?:frac|dfrac|sqrt|int|sum|left)", tex) else 18.0
                    _rows = max(1, round((bb[3] - bb[1]) * H_pt / _line))
                    _cuts, _dep = [], 0
                    for _k, _c in enumerate(tex):
                        if _c in "{(": _dep += 1
                        elif _c in "})": _dep -= 1
                        elif _c == "=" and _dep == 0 and tex[_k - 1:_k] not in ("\\", "<", ">", "!"):
                            _cuts.append(_k)
                    if _rows > 1 and len(_cuts) >= 2:
                        _cuts = _cuts[1:]                       # the first `=` stays on line one
                        _take = [_cuts[round(i * len(_cuts) / _rows)] for i in range(_rows - 1)
                                 if round(i * len(_cuts) / _rows) < len(_cuts)]
                        _take = sorted(set(_take))
                        _parts, _a = [], 0
                        for _k in _take:
                            _parts.append(tex[_a:_k].strip()); _a = _k
                        _parts.append(tex[_a:].strip())
                        _first = _parts[0].split("=", 1)
                        tex = ("\\begin{aligned}" + _first[0] + "&=" + _first[1] + "".join(
                            "\\\\ &" + p_ for p_ in _parts[1:]) + "\\end{aligned}")
                tex = _style + _stretch_arrows(tex).replace(
                    "\\underset{", "\\underset{\\textstyle ")
                if kind == "para" and (_TEX_NEEDED.search(tex) or (physics and n.get("latex"))):
                    uses_tex[0] = True
                    # The book's equation number (`(7.20)`), set at the right of the box as printed.
                    eqn = (n.get("eq_number") or "").strip()
                    # ...once: a transcription that already carries it (`\quad (12.13)`) is not
                    # numbered twice.
                    if eqn and re.sub(r"[()\s]", "", eqn) in tex:
                        eqn = ""
                    # At the COLUMN's right edge, where the book sets it: an equation's own box
                    # can be narrow (PHY11L ch12 p006 `P = Q/(AΔt) = nmv²`, 0.504-0.670), and a
                    # number at the box's edge printed over the formula.
                    cx = (bb[0] + bb[2]) / 2
                    col = [b_ for m_, b_, _t, _m in by_page.get(pf, [])
                           if m_.get("kind") in ("para", "list") and not m_.get("latex")
                           and b_[0] <= cx <= b_[2] and (b_[2] - b_[0]) > 0.25
                           # an equation inside one column takes that column, never a page-wide
                           # block such as a footnote (PHY11L ch12 p007's `m = M/N_A` was centred
                           # across both columns, over the left column's text)
                           # (page-wide means WIDER than one column: PHY12L ch03 p006's single
                           # text column runs 0.31-0.90, crosses the middle, and (3.22) had no
                           # column at all -- squeezed into its glyphs' 16mm with its number)
                           and not ((bb[2] < 0.55 or bb[0] > 0.45)
                                    and b_[0] < 0.45 and b_[2] > 0.55
                                    and b_[2] - b_[0] > 0.65)]
                    # (the blocks NEAR it set the column: PHY12L ch01 p007's footnotes run wider
                    # than the text column, at the foot of the page, and (1.1) was pushed past the
                    # text's edge onto the Coulomb panel beside it)
                    _near = [b_ for b_ in col if min(abs(b_[1] - bb[3]), abs(bb[1] - b_[3]),
                                                     0 if b_[1] <= bb[3] and bb[1] <= b_[3] else 1) < 0.2]
                    # (...the NEAREST of them: PHY12L ch06 p017's (2.73) in Example 6.9's panel
                    # took the column of a paragraph 0.18 below, outside the panel and 18pt wider,
                    # and its number printed past the panel's text onto its blue bar)
                    if _near:
                        def _vd(b_):
                            return (0 if b_[1] <= bb[3] and bb[1] <= b_[3]
                                    else min(abs(b_[1] - bb[3]), abs(bb[1] - b_[3])))
                        _d0 = min(_vd(b_) for b_ in _near)
                        _near = [b_ for b_ in _near if _vd(b_) <= _d0 + 0.05]
                    col = _near or col
                    col_l = min([b_[0] for b_ in col] + [bb[0]])
                    col_r = max([b_[2] for b_ in col] + [bb[2]])
                    # ...but not over words set on its own line to its left: `Now,` and then
                    # `a × b = (ax î + ...)` (PHY11L ch06 p012), `For L = 30.0 cm, v = 330 m s-1,`
                    # and then the formula (ch14 p015) -- centred on the column it was drawn
                    # over them. Such a formula starts past them.
                    beside = [b_[2] for m_, b_, _t, _m in by_page.get(pf, [])
                              if m_ is not n and not m_.get("latex")
                              and m_.get("kind") in ("para", "list", "box", "question")
                              and b_[2] <= bb[0] + 0.01 and b_[0] >= col_l - 0.01
                              and min(b_[3], bb[3]) - max(b_[1], bb[1])
                              >= 0.5 * min(b_[3] - b_[1], bb[3] - bb[1])]
                    # ...or the last LINE of a paragraph whose box is the column's: PHY11O ch07
                    # p032's `Thus` ends `For computing the total angular momentum ...`, and
                    # `L = Σ lᵢ ...` centred on the column printed over it
                    # (...and a FIGURE or its caption set to its left on its rows: PHY12L ch06
                    # p009's (6.5) prints beside Fig. 6.10's caption, in the narrowed column, and
                    # centred on the full column it ran into the caption)
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        if m_ is n or m_.get("kind") != "figure":
                            continue
                        for fb_ in [b_] + ([(m_.get("caption_box") or {}).get("bbox")]
                                           if (m_.get("caption_box") or {}).get("bbox") else []):
                            if (fb_[2] <= bb[0] + 0.01 and fb_[2] > col_l
                                    and min(fb_[3], bb[3]) - max(fb_[1], bb[1])
                                    >= 0.3 * min(fb_[3] - fb_[1], bb[3] - bb[1])):
                                beside.append(fb_[2])
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        if m_ is n or m_.get("latex") or m_.get("kind") not in ("para", "list"):
                            continue
                        geo = [g for gs in ([m_.get("line_geom")] + list(m_.get("frag_line_geom") or []))
                               for g in (gs or []) if isinstance(g, dict) and g.get("bbox")]
                        for g in geo:
                            lb = g["bbox"]
                            if (b_[0] - 0.01 <= lb[0] and lb[3] <= b_[3] + 0.01 and lb[1] >= b_[1] - 0.01
                                    and lb[2] <= bb[0] + 0.01 and lb[0] >= col_l - 0.01
                                    and min(lb[3], bb[3]) - max(lb[1], bb[1])
                                    >= 0.5 * min(lb[3] - lb[1], bb[3] - bb[1])):
                                beside.append(lb[2])
                    if beside:
                        col_l = max(col_l, max(beside) + 0.006)
                    # ...and ends short of words set on its row to its RIGHT: PHY11O ch04 p019's
                    # `v = lim Δr/Δt` is followed on its line by `. It can be written in unit
                    # vector notation as :`, and centred on the column the limit ran over it
                    # (a FIGURE on its row too: PHY12L ch01 p027's (1.22) was set at the column's
                    # edge, on Fig. 1.20's `Force on -q` label beside the narrowed text)
                    after = [b_[0] for m_, b_, _t, _m in by_page.get(pf, [])
                             if m_ is not n and not m_.get("latex")
                             and m_.get("kind") in ("para", "list", "box", "question", "figure")
                             # (0.015: the measured box holds the formula's own number, set up to
                             # the figure's edge -- PHY12L ch04 p007's [4.7(a)] ends at 0.6471,
                             # Fig. 4.7 starts at 0.6371, and the tie lost to rounding)
                             and b_[0] >= bb[2] - 0.015 and b_[0] < col_r
                             and min(b_[3], bb[3]) - max(b_[1], bb[1])
                             >= 0.5 * min(b_[3] - b_[1], bb[3] - bb[1])]
                    # ...or a LINE PIECE set to its right, of a paragraph whose box holds the
                    # formula: PHY12L ch07 p008's `Using the relation, cos(ωt) = sin(ωt + π/2),
                    # we have` -- centred on the column, the formula ran over `, we have`
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        if m_ is n or m_.get("latex") or m_.get("kind") not in ("para", "list"):
                            continue
                        for gs in [m_.get("line_geom")] + list(m_.get("frag_line_geom") or []):
                            for g in gs or []:
                                lb = g.get("bbox") if isinstance(g, dict) else None
                                if (lb and lb[0] >= bb[2] - 0.01 and lb[0] < col_r
                                        and min(lb[3], bb[3]) - max(lb[1], bb[1])
                                        >= 0.5 * min(lb[3] - lb[1], bb[3] - bb[1])):
                                    after.append(lb[0])
                    # ...and a figure's CAPTION set beside it: PHY12L ch04 p007's Fig. 4.7 caption
                    # stands level with [4.7(a)], its art above; only the art box was tested, and
                    # the number printed over the caption
                    for m_, b_, _t, _m in by_page.get(pf, []):
                        cb_ = (m_.get("caption_box") or {}) if m_.get("kind") == "figure" else {}
                        c_ = cb_.get("bbox")
                        if (c_ and (cb_.get("page_file") or m_.get("page_file")) == pf
                                and c_[0] >= bb[2] - 0.015 and c_[0] < col_r
                                and min(c_[3], bb[3]) - max(c_[1], bb[1])
                                >= 0.5 * min(c_[3] - c_[1], bb[3] - bb[1])):
                            after.append(c_[0])
                    if after:
                        # (...and at the edge of the column's blocks that stop short of it: PHY12L
                        # ch03 p017's (3.58) took its measure from the full-width paragraph under
                        # the Kirchhoff panel, was held only at the panel's text, and its number
                        # printed on the panel)
                        ax_ = min(after)
                        _in = [b_[2] for b_ in col if b_[2] <= ax_ + 0.005] + [bb[2]]
                        col_r = min(col_r, max(_in), ax_ - 0.006)
                    # A PHYSICS EQUATION IS SET ACROSS ITS COLUMN. A2's box is an estimate,
                    # often far narrower than the printed formula: held to it, the formula was
                    # shrunk to a footnote's size, and let out of it, it ran over the prose
                    # beside it (PHY11L ch12 p005, p007). In the column's measure it is centred
                    # as the book centres it, and shrinks only when wider than the column.
                    # the formula's PRINTED width, measured off the page's glyphs, before the box
                    # widens to its column (for `data-bw`, below)
                    bw_mm = ((bb[2] - bb[0]) * W
                             if physics and n.get("layout_source") == "measured" else 0.0)
                    if physics and col:
                        # ...unless the book SETS IT LEFT: a measured formula whose printed box
                        # stands indented from the column's left and well left of its centre is
                        # set from its own left edge, as PHY11L ch13 p266's `x(t) = B cos (π/2 -
                        # 2π/T t)` is -- centred, it stood a third of the column to the right
                        _cw = col_r - col_l
                        # (at the column's own edge too: PHY12L ch01 p018's `t_p = ...` starts there)
                        _left = (bw_mm > 0 and not eqn and bb[0] >= col_l - 0.005
                                 and (bb[0] + bb[2]) / 2 < (col_l + col_r) / 2 - 0.08 * _cw)
                        # (a NUMBERED one at the paragraph's indent too: PHY12L ch02 p003's
                        # `W∞P = UP − U∞ = UP (2.3)` starts at x 79 of a column at 60 -- its
                        # measured box runs on to the number, so it never looked left of centre,
                        # and centred it stood a third of the column in)
                        _left = _left or (bw_mm > 0 and bool(eqn) and 0.01 <= bb[0] - col_l <= 0.06)
                        style = re.sub(r"(?:^|;)(?:left|min-width|width):[^;]*", "", style).strip(";")
                        style += (f";left:{col_l * W:.2f}mm;width:{(col_r - col_l) * W:.2f}mm"
                                  + (f";justify-content:flex-start;box-sizing:border-box;"
                                     f"padding-left:{(bb[0] - col_l) * W:.2f}mm" if _left
                                     else ";justify-content:safe center"))
                        bb = [col_l, bb[1], col_r, bb[3]]
                    # ...and the formula is centred in the room LEFT of its number: a two-line
                    # equation centred on the whole measure ran into its number (12.13).
                    if eqn and col_r - bb[2] < 0.02:
                        style += ";box-sizing:border-box;padding-right:11mm"
                    # one number per printed line: (12.15a) and (12.15b) beside their own lines
                    _ns = (re.findall(_EQNO_RE, eqn) or [eqn]) if eqn else []
                    # ONE NUMBER ON A DISPLAY OF SEVERAL ROWS prints beside its LAST row: PHY11L
                    # ch07 p008's (7.24) stands level with `= -G M_E m (1/r2 - 1/r1)`, and centred
                    # on the whole display it hung between the integral and that row. (Rows of
                    # the display itself -- a `cases` or matrix inside it keeps its rows to itself.)
                    _rows = re.sub(r"\\begin\{(cases|[pbvBV]?matrix|array|smallmatrix)\}.*?\\end\{\1\}",
                                   "", tex or "", flags=re.S).count("\\\\") + 1
                    _tops = ([(_rows - 0.5) * 100 / _rows] if len(_ns) == 1 and _rows > 1
                             else [(i_ + 0.5) * 100 / len(_ns) for i_ in range(len(_ns))])
                    # ...unless the page measured where it prints (`eq_number_at`): (8.15) stands
                    # by its FIRST row, (7.24) by its last
                    if len(_ns) == 1 and n.get("eq_number_at") is not None:
                        _tops = [float(n["eq_number_at"]) * 100]
                    _efs = re.search(r"font-size:([\d.]+)pt", style)
                    eqn_html = "".join(
                        f'<span class="eqn" style="position:absolute;'
                        f'left:{(col_r - bb[0]) * W:.2f}mm;top:{t_:.1f}%;'
                        # (upright, as the book sets its numbers: inheriting an italic formula's
                        # face, PHY12L ch01 p024's (1.14)-(1.16) printed slanted)
                        f'white-space:nowrap;font-style:normal;transform:translate(-100%,-50%)'
                        # (at the text's size in points, never the formula's: shrunk to fit its
                        # rows, PHY12L ch06 p017's (6.18) took its number down with it)
                        + (f';font-size:{float(_efs.group(1)):.2f}pt' if _efs else '') + '">'
                        f'{esc(x_)}</span>'
                        for t_, x_ in zip(_tops, _ns))
                    # ...held to the depth the book printed it in: a measured equation is one
                    # "line", so it never got the prose's `data-h` and nothing stopped KaTeX's
                    # taller setting running into the next line (PHY11L ch02 p006).
                    # ...but never less than its LINES need: a three-line derivation whose glyph
                    # box was measured one line deep (PHY11L ch03 p014, `y(t) = ...`, `Here, ...`,
                    # `v_ox = 15 m s^-1`) was shrunk to a third of the book's size.
                    tex = _continuation_rows(tex)
                    n_lines = tex.count("\\\\") + 1
                    # ...nor more than the room down to the next block in its column: held to its
                    # lines alone, PHY11L ch06 p010's (6.18 a/b) grew over `Here Px, Py and Pz ...`
                    below = [b_[1] for m_, b_, _t, _m in by_page.get(pf, [])
                             if m_ is not n and b_[1] > bb[1] + 0.004
                             and min(b_[2], bb[2]) - max(b_[0], bb[0]) > 0.02]
                    # ...and it is CENTRED on the book's glyph box, taking the free space above and
                    # below it in equal shares: KaTeX's line (struts, scripts) is taller than the
                    # glyphs it holds, so a one-line `-490 m = -(1/2)(9.8) t^2` held to its glyph
                    # box shrank to three-quarters, and grown downward only it sat low (ch03 p014).
                    # (a shaded or ruled panel's edge sits outside its text: PHY11L ch05 p002's
                    # Example 5.1 panel ends a few points below its last line, and the answer
                    # under it, let up into "free" space, was drawn touching the rule)
                    above = [b_[3] + (0.006 if (m_.get("fill") or m_.get("kind") == "box"
                                                or m_.get("boxed")) else 0.0)
                             for m_, b_, _t, _m in by_page.get(pf, [])
                             if m_ is not n and b_[1] < bb[1] - 0.002 and b_[3] < bb[3] - 0.004
                             and min(b_[2], bb[2]) - max(b_[0], bb[0]) > 0.02]
                    box_h = (bb[3] - bb[1]) * H
                    gap_up = max(0.0, (bb[1] - max(above)) * H) if above else 1.5
                    gap_dn = max(0.0, (min(below) - bb[3]) * H) if below else 1.5
                    # (the render sets prose ~2pt lower than the book, so the gap is kept clear by
                    # 0.7mm: grown to the full gap, ch03 p013's (3.37) rose into the line above)
                    grow = min(1.5, max(0.0, min(gap_up, gap_dn) - 0.7))
                    # ...and where the book's own boxes overlap (a glyph box starts above the
                    # prose line's foot: ch03 p013 `Since at this point ...` 376-388 over
                    # `vy = vo sin θo - g tm = 0` 385-400), it steps down by the overlap, as far as
                    # the room below allows -- KaTeX's glyphs stand taller than the book's
                    raw_up = (bb[1] - max(above)) * H if above else 0.0
                    if raw_up < 0:
                        _sh = min(-raw_up, max(0.0, gap_dn - 0.3))
                        if _sh > 0.05:
                            style = re.sub(r"(?:^|;)top:([\d.]+)mm",
                                           lambda m_: f";top:{float(m_.group(1)) + _sh:.2f}mm", style,
                                           count=1).lstrip(";")
                    # one line takes the free space above and below it together, up to 40% of its
                    # glyph box: `-490 m = -(1/2)(9.8) t^2` (ch03 p014) has 0.7mm either side,
                    # and held to its glyph box it printed at 70%
                    extra = 2 * grow
                    up = grow
                    if n_lines == 1:
                        extra = max(extra, min(gap_up + gap_dn - 0.4, box_h * 0.4))
                        up = max(up, min(max(0.0, gap_up - 0.2), extra / 2))
                    want_h = max(box_h + extra, 2.0)
                    # ...and none at all under a shaded panel: its measured box can be a line
                    # deep where its text runs four (Example 5.1, PHY11L ch05 p002), so the "free"
                    # space above the answer was the panel itself, and the answer touched its rule
                    if any(m_.get("fill") and b_[1] < bb[1] and bb[1] - b_[3] < 0.1
                           and min(b_[2], bb[2]) - max(b_[0], bb[0]) > 0.02
                           for m_, b_, _t, _m in by_page.get(pf, []) if m_ is not n):
                        up = 0.0
                    eqfit = f' data-h="{want_h:.2f}" data-bh="{box_h:.2f}" data-up="{up:.2f}"'
                    if bw_mm > 5:
                        eqfit += f' data-bw="{bw_mm:.2f}"'
                    # ...with its rows at the book's pitch: KaTeX's `aligned` adds a 3pt jot to a
                    # 1.2em row, ~15.6pt, where the book sets a derivation's rows 12-13pt apart --
                    # PHY11L ch03 p014's `y(t) = ... / Here, ... / v_ox = 15 m s^-1` shrank to 70%.
                    # (a row of plain symbols closes up further: no fraction or root needs the room)
                    # (AT THE BOOK'S OWN PITCH, computed: KaTeX's `aligned` row is 1.2em + a 3pt
                    # jot -- 15pt at the 10pt text -- and the gap closes or opens it to the depth
                    # the book measured over its rows. Fixed cuts tuned for formulas set at
                    # 1.15em packed PHY11L ch08 p008's `p = hρg = ...` rows a third too tight once
                    # formulas went to the text's size; PHY11O ch05 p010's 33pt rows still open.)
                    if n_lines > 1 and box_h > 0:
                        _fpt = 10.0
                        # EACH ROW AT ITS OWN NATURAL DEPTH, the book's spare depth shared between
                        # them: a plain row stands 1.2em + 3pt jot (15pt), a row with a displayed
                        # fraction or root ~26pt. Averaged over all rows, one tall row opened PHY11L
                        # ch09 p007's `= 1470 N` / `≈ 1.5 × 10^3 N` a row apart; refused any
                        # opening, p013's six-row viscosity working (four rows of fractions) was
                        # packed into 60% of the book's depth.
                        _rows_tex = re.split(r"\\\\(?:\[[^\]]*\])?", tex)
                        # (an `array`'s plain row stands 1.2em, no jot: 12pt, not `aligned`'s 15 --
                        # counted as 15, PHY12L ch01 p027's `Magnitude of torque = ...` / `= 2qaE
                        # sinθ` got a -0.5em gap and its rows printed one over the other)
                        _plain = 12.0 if "\\begin{array}" in tex else 15.0
                        # (a TEXT-size fraction, `\tfrac`, stands ~20pt: counted as plain, PHY12L ch01
                        # p018's a_p rows were opened apart and ran onto the prose below)
                        _nat = sum(26.0 if re.search(r"\\(?:d?frac|sqrt|int|sum|over)\b", r_)
                                   else 20.0 if "\\tfrac" in r_ else _plain
                                   for r_ in _rows_tex)
                        _g = ((box_h / PT_MM) - _nat) / max(len(_rows_tex) - 1, 1) / _fpt
                        _tall = re.search(r"\\(?:d?frac|sqrt|int|sum|over)\b", tex)
                        _g = min(2.0, max(_g, -0.3 if _tall else -0.5))
                        # KaTeX ADDS `\\[gap]` ONLY PAST A ROW'S OWN DEPTH (array.js: depth =
                        # max(depth, gap + strut depth)), and a displayed fraction already hangs
                        # ~0.7em below its line -- so after a fraction row an opening gap vanished
                        # and the next row touched it (p013's `strain rate` on `(9.8 × 10^-2 N)`).
                        # Each break carries the gap past its own row's depth.
                        if _g > 0.05:
                            _parts = re.split(r"(\\\\(?!\s*\[))", tex)
                            _built, _prev = [], ""
                            for _p in _parts:
                                if _p == "\\\\":
                                    _deep = re.search(r"\\(?:d?frac|sqrt|int|sum|over)\b", _prev)
                                    _built.append(f"\\\\[{_g + (0.7 if _deep else 0.0):.2f}em]")
                                else:
                                    _built.append(_p)
                                    _prev = _p
                            tex = "".join(_built)
                        if abs(_g) >= 0.05:
                            _gap = f"{_g:.2f}em"
                            tex = re.sub(r"\\\\(?!\s*\[)", lambda _m: "\\\\[" + _gap + "]", tex)
                    # ...at the book's text size: the size measured off an equation's glyphs is
                    # its tallest symbol's -- an integral sign made p006's derivation 14.9pt.
                    style = re.sub(r"font-size:([\d.]+)pt",
                                   lambda m_: f"font-size:{min(float(m_.group(1)), 10.5):.2f}pt", style)
                    # ...and never its smallest: a formula whose layer runs are all scripts and
                    # fraction parts measured 6.4pt (PHY11L ch03 p014's `R_m = v_0^2/g` (3.42b))
                    # and printed at two-thirds of the book's size; the fit only ever shrinks.
                    if re.search(r"font-size:[0-7]\.\d+pt|font-size:8\.[0-4]\d*pt", style):
                        style = re.sub(r"font-size:[\d.]+pt", "font-size:10.00pt", style)
                        style = re.sub(r"(?:^|;)line-height:[^;]*", "", style).strip(";")
                    # NO TINT OF ITS OWN: a formula in a shaded panel (PHY11L ch04 p018's summary
                    # `F = k dp/dt = kma`) took the panel's fill, and widened to its column's
                    # measure, painted a band out past the panel's edge. The panel paints itself.
                    style = re.sub(r"(?:^|;)background:[^;]*", "", style).strip(";")
                    # ...NOR A LABEL'S TYPE: PHY11L ch05 p002's answer derivation opens with the
                    # bold blue `Answer` label, took its weight and colour, and the whole working
                    # printed bold blue where the book sets it in black. A formula is set in the
                    # text's ink, upright weight; its bold vectors are its own (`\mathbf`).
                    if re.match(r"\s*(?:\\[a-z]+style\s*)?(?:\\begin\{aligned\}\s*)?\\text\{\s*Answer",
                                tex or ""):
                        style = re.sub(r"color:#[0-9a-fA-F]{6}", "color:#231f20", style)
                    style = style.replace("font-weight:700", "font-weight:400")
                    blocks.append(f'<div class="blk {cls} eqtex"{eqfit} style="{style}">'
                                  f'<span class="tex" data-tex="{esc(_katex_safe(tex))}">'
                                  f'{marked(body, marks)}</span>{eqn_html}</div>')
                    continue
                # A list in one box prints its items joined by newlines (`_join_items`), its body
                # by spaces -- same length, same offsets -- so the measured lines still apply.
                # Compared strictly, BIO12L ch07 p147's list was reflowed and ran over the Summary.
                geom = (n.get("line_geom")
                        if body.replace("\n", " ") == (n.get("body") or "").replace("\n", " ")
                        else None)
                # ...or ONE ITEM of a list printed an item to a box, at its own measured lines
                # (`line_geom` per item: PHY11L ch07 p013's Summary point 3 (a)-(c))
                if not geom and kind == "list":
                    geom = next((it["line_geom"] for it in n.get("items") or [] if it.get("line_geom")
                                 and (f"{it['number']}. " if it.get("number") else "")
                                 + (it.get("body") or "") == body), None)
                ends = True
                # a page-break fragment carries its own lines (`frag_line_geom`)
                if not geom and n.get("frag_line_geom"):
                    whole = n.get("body") or ""
                    for r, fg in zip(n.get("char_ranges") or [], n["frag_line_geom"]):
                        if fg and body == whole[r["from"]:min(r["to"], len(whole))]:
                            geom, ends = fg, r["to"] >= len(whole.rstrip())
                            break
                if geom and not subs and not lead and not n.get("marker"):
                    blocks.append(_line_blocks(n, body, marks, geom, cls, style, ends))
                    continue
                # ...and a BULLETED item at its measured lines too, the bullet at the box's left
                # edge on the first line: PHY12L ch11 p009's bullet items were flowed in the
                # substitute face, ran a line longer than the book, and the next item's first
                # line printed over the last
                if geom and not subs and not lead and n.get("marker") and kind == "list":
                    # a bullet on each item's FIRST line (items are joined by newlines; several
                    # items may share one box -- p009's last two)
                    starts_ = {0} | {m_.end() for m_ in re.finditer(r"\n\s*", body or "")}
                    firsts = [g for g in geom if isinstance(g.get("from"), int)
                              and any(abs(g["from"] - s_) <= 1 for s_ in starts_)]
                    for g in firsts:
                        g0 = g["bbox"]
                        # (one hang -- 18pt, p009's bullet to text -- left of the line when the
                        # box starts at the text: item 2's bullet row was filed with item 1)
                        bx_mm = min(bb[0] * W, g0[0] * W - 18 * PT_MM)
                        blocks.append(
                            f'<div class="blk {cls}" style="{re.sub(r"(?:^|;)(?:left|top|width|min-width|height):[^;]*", "", style)};'
                            f'left:{bx_mm:.2f}mm;top:{g0[1] * H:.2f}mm;'
                            f'line-height:{(g0[3] - g0[1]) * H:.2f}mm;white-space:nowrap">●</div>')
                    blocks.append(_line_blocks(n, body, marks, geom, cls, style, ends))
                    continue
                # A numbered list fragment carries its items one per line (`_join_items`).
                # Rows at the book's line pitch: the box's depth over its measured printed lines
                # (an item may wrap -- p009's three items print on four lines).
                n_rows = (body or "").count("\n") + 1
                n_lines = n.get("line_count") or 0
                pitch_mm = (box_h_pt * PT_MM / n_lines
                            if box_h_pt > 0 and n_lines >= n_rows else None)
                # ...never far past the book's own pitch: `line_count` is the WHOLE list's, so a
                # fragment in one of several boxes got its box's depth over too few lines --
                # PHY11L ch13 p004's (ii)-(iv) were set 17mm apart against the book's 13.7pt.
                if pitch_mm and n.get("line_pitch_pt"):
                    pitch_mm = min(pitch_mm, float(n["line_pitch_pt"]) * PT_MM * 1.1)
                    # ...nor far under it, for the same reason the other way: the second of two
                    # boxes (PHY11L ch04 p008's item 3, three lines) over the whole list's twelve
                    # set its rows 1.3mm apart, one on another. Its own depth tells its lines.
                    lp_ = float(n["line_pitch_pt"])
                    # A FRAGMENT counts its own rows, from its own box: PHY11L ch02 p004's (c)
                    # and (d) top the right column in five lines, and at the whole list's four
                    # lines the rows were set 13.2pt apart, too deep, and the fit shrank the type
                    # to a footnote's size to make them fit
                    if body.replace("\n", " ").strip() != (n.get("body") or "").replace("\n", " ").strip():
                        # (at a pitch no tighter than the type: PHY11O ch07 p036's summary list
                        # measured a pitch off its formulas' rows, and its lines ran together)
                        lp_ = max(lp_, float(n.get("print_size_pt") or 10.0) * 1.1)
                        rows_ = max(n_rows, round(box_h_pt / lp_), 1)
                        pitch_mm = max(box_h_pt * PT_MM / rows_, lp_ * PT_MM * 0.85)
                    if pitch_mm < lp_ * PT_MM * 0.85:
                        rows_ = max(n_rows, round(box_h_pt / lp_), 1)
                        pitch_mm = max(box_h_pt * PT_MM / rows_, lp_ * PT_MM * 0.85)
                # ...and with no measured pitch, never past 1.5 times the type: PHY11O ch14 p004's
                # answer (ii)-(iv), the right-column box of a list whose 6 lines were counted
                # across both, were set 19mm apart and ran down over Section 14.3.
                elif pitch_mm:
                    fs_ = re.search(r"font-size:([\d.]+)pt", style)
                    fsz_ = float(fs_.group(1)) if fs_ else 10.0
                    pitch_mm = min(pitch_mm, fsz_ * 1.5 * PT_MM)
                    # ...nor under the type for a fragment: PHY11O ch07 p036's summary points 11,
                    # 12 and 13 sit in three boxes, and each box's depth over the whole list's 11
                    # lines set its rows 6pt apart, every line on the one before. Its own rows,
                    # from its own depth at 1.2 times the type.
                    if body.replace("\n", " ").strip() != (n.get("body") or "").replace("\n", " ").strip():
                        lp_ = fsz_ * 1.2
                        rows_ = max(n_rows, round(box_h_pt / lp_), 1)
                        pitch_mm = max(box_h_pt * PT_MM / rows_, lp_ * PT_MM * 0.85)
                # A BULLETED LIST KEEPS ITS LINE PITCH AND OPENS UP BETWEEN ITEMS. Each `•` sits on
                # a baseline of its own, so `line_count` counts the bullets as lines (13 for
                # BIO11L ch12 p161's 9 printed lines): depth over that set the rows 3.8mm apart
                # against the book's 5.2mm and left the foot of the box empty. The book sets
                # lines at `line_pitch_pt` and a few points more between items.
                if n.get("marker") and n.get("line_pitch_pt") and box_h_pt > 0:
                    pitch_mm = float(n["line_pitch_pt"]) * PT_MM
                    style += (f";min-height:{box_h_pt * PT_MM:.2f}mm;display:flex;"
                              "flex-direction:column;justify-content:space-between")
                # ...and ONE item hangs too: BIO12L ch05 p095's list fragment is item (ii) alone
                # (item (i) printed on p094), and set as plain text its turnover lines ran out
                # to the margin instead of under `The`.
                hang = n.get("first_indent_pt")
                content = (_items_html(body, marks, pitch_mm, bullet=bool(n.get("marker")),
                                       hang_mm=float(hang) * PT_MM if hang else None)
                           if kind == "list" and ("\n" in (body or "") or n.get("marker") or re.match(
                               r"^(\d{1,2}\.\d{1,2}|\d{1,2}\.|\((?:[ivx]+|[a-z])\))\s", body or ""))
                           else marked(body, marks, breaks))
                # A FIGURE INSIDE THE BLOCK'S BOX, TO ITS RIGHT, IS WRAPPED ROUND: PHY11L ch05
                # p018's 5.1 parts (c)-(e) print beside the V(x) graph, and set full width they ran
                # under its labels. A spacer as deep as the gap above the figure, then one as wide
                # as the figure, as the questions do.
                bag = ""
                if kind in ("list", "para") and "nowrap" not in style:
                    hits_ = [f for f in fig_boxes
                             if bb[0] + 0.3 * (bb[2] - bb[0]) < f[0] < bb[2] - 0.02
                             and f[1] < bb[3] - 0.01 and f[3] > bb[1] + 0.01]
                    # ...the figure AND its caption under it, as one: the spacer stood only
                    # beside the artwork, and PHY12L ch12 p012's paragraph ran on full width
                    # under Figure 12.8's caption, over it (ch07 p005's Figure 7.4 the same)
                    if hits_:
                        u_ = list(hits_[0])
                        for f in hits_[1:]:
                            if min(f[2], u_[2]) - max(f[0], u_[0]) > 0:
                                u_ = [min(u_[0], f[0]), min(u_[1], f[1]),
                                      max(u_[2], f[2]), max(u_[3], f[3])]
                        hits_ = [u_]
                    for f in hits_:
                        if True:
                            gap_ = max(0.0, f[1] - bb[1])
                            bag = (f'<span style="float:right;width:0;height:{gap_ * H:.2f}mm"></span>'
                                   f'<span style="float:right;clear:right;'
                                   f'width:{(bb[2] - f[0]) * W + 1:.2f}mm;'
                                   f'height:{(min(f[3], bb[3]) - max(f[1], bb[1])) * H:.2f}mm"></span>')
                            break
                # TEXT SET SIDEWAYS (`rotated`, PHY12O's margin notes): vertical, first line on
                # the right, in its own tall box; `up` reads bottom to top. No fit, no wrap spacer.
                if n.get("rotated"):
                    style = re.sub(r";?(?:white-space|text-align|line-height):[^;]*", "", style)
                    # (vertical-lr: the text keeps the layer's line order, its LEFTMOST line first --
                    # ch02 p025 prints the URL on the left; -rl ran the lines out the other way)
                    style += (";writing-mode:vertical-lr;text-align:left;line-height:1.15;"
                              f"height:{(bb[3] - bb[1]) * H:.2f}mm")
                    # ONE SIDEWAYS LINE stays one: PHY12L's `EXAMPLE 5.1` tab, set in the
                    # substitute face a touch longer than its box, wrapped to `5.1` / `EXAMPLE`
                    if (n.get("line_count") or 1) <= 1 or (bb[2] - bb[0]) < 0.025:
                        style += ";white-space:nowrap"
                    if n["rotated"] == "up":
                        style += ";transform:rotate(180deg)"
                    fit, bag = "", ""
                    # ...A NOTE OF SEVERAL MEASURED LINES sets each where the book prints it, in its
                    # own ink and size (PHY12L ch02 p009: a black title over a two-line blue URL,
                    # run on as one black line before)
                    if n.get("rot_lines"):
                        style = re.sub(r";?(?:white-space|writing-mode|transform):[^;]*", "", style)
                        content = "".join(
                            f'<div class="rotln" style="position:absolute;'
                            f'left:{(l_["bbox"][0] - bb[0]) * W:.2f}mm;top:{(l_["bbox"][1] - bb[1]) * H:.2f}mm;'
                            f'width:{(l_["bbox"][2] - l_["bbox"][0]) * W:.2f}mm;'
                            f'height:{(l_["bbox"][3] - l_["bbox"][1]) * H:.2f}mm;'
                            f'writing-mode:vertical-rl;white-space:nowrap;line-height:1;text-align:left'
                            + (f';color:{l_["ink"]}' if l_.get("ink") else "")
                            + (f';font-size:{float(l_["size_pt"]):.2f}pt' if l_.get("size_pt") else "")
                            + (";transform:rotate(180deg)" if n["rotated"] == "up" else "")
                            + f'">{html_mod.escape(l_["text"])}</div>'
                            for l_ in n["rot_lines"])
                        lead, subs = "", ""
                blocks.append(f'<div class="blk {cls}"{fit} style="{style}">'
                              f'{bag}{lead}{content}{subs}</div>')
          if shared and inner:
            bb0 = members[0][1]
            # A PAGE OF QUESTIONS FILLS THE DEPTH THE BOOK GAVE IT. Flowed at the stylesheet's
            # spacing, BIO12L ch03 p050's twelve questions ended at y 0.59 where the book ends
            # them at 0.67, each one higher than printed. Spread over the measured region (a
            # MINIMUM height, so content that is taller still triggers the fit script's shrink).
            spread = ""
            right = bb0[2]
            if all(m[0].get("kind") == "question" for m in members):
                spread = (f";min-height:{(bb0[3] - bb0[1]) * H:.2f}mm;display:flex;"
                          f"flex-direction:column;justify-content:space-between")
                # SHORT QUESTIONS GET THE COLUMN'S WIDTH. A page of one-line questions has a box
                # only as wide as the longest of them, and the substitute face sets a touch wider
                # than Bookman: `What is the average cell cycle span for a mammalian cell?`
                # (BIO11L ch10 p129) wrapped `cell?` onto a line of its own and pushed 2-4 down.
                # The measure the book allows is the widest question it prints in this chapter
                # (its exercise column); a one-line question only gains room, and a justified
                # long one is never set wider than the book sets its own.
                right = max(bb0[2], min(bb0[0] + q_measure[0], 0.95))
            # A GROUP OF QUESTIONS MAY FILL THE ROOM DOWN TO WHAT THE BOOK PRINTS UNDER IT. Its
            # region is its members' measured boxes, and a question's box can be its stem alone:
            # PHY11L ch05 p018's group ends at 5.2's `Compute the`, while 5.2's (a)-(d) print
            # down to `and interpret your results.` With 5.1's parts wrapped round Fig. 5.11 as
            # printed, the fit shrank the whole group to a footnote's size to meet that box.
            # The fit's depth (`data-h`, not the spread's) runs to the next text block or figure
            # starting below the group across its width.
            fit_h = bb0[3] - bb0[1]
            if spread:
                below = [b_[1] for _k, ms_ in grouped.get(pf, []) if ms_ is not members
                         for _n, b_, _t, _m in ms_
                         if b_ and b_[1] > bb0[3] - 0.002 and b_[0] < right and b_[2] > bb0[0]]
                below += [f[1] for f in fig_boxes
                          if f[1] > bb0[3] - 0.002 and f[0] < right and f[2] > bb0[0]]
                if below:
                    fit_h = max(fit_h, min(below) - 0.004 - bb0[1])
            blocks.append(
                f'<div class="blk grpbox" data-h="{fit_h * H:.2f}" '
                f'style="left:{bb0[0] * W:.2f}mm;'
                f'top:{bb0[1] * H:.2f}mm;width:{max((right - bb0[0]) * W, 4.0):.2f}mm{spread}">'
                f'{"".join(inner)}</div>')

        # PAGE FURNITURE -- the header band, the running head, the folio and the imprint.
        #
        # These are deliberately NOT in the tree (they repeat on every page and are drawn from
        # the book's design, not written by NCERT as content), which is why they were absent
        # here: this renderer only placed tree nodes. But a page without its header band,
        # running head and folio does not look like the book, and this render exists for
        # exactly one reason -- to look like the book. They come from the design plus the page
        # record, which is where they have been all along.
        furn = ""
        kind_p = p.get("page_kind") or "ordinary"
        measured = decor is not None
        if kind_p == "ordinary":
            # A page whose decoration was measured draws it from `decor` (above); the design's
            # band, strip, tab and foot bar are Class 11 measurements and only stand in for a
            # page that could not be measured.
            band = None if measured else getattr(d, "header_band", None)
            strip = None if measured else getattr(d, "header_strip", None)
            if band:
                furn += (f'<div class="furn band" style="left:0;top:{band["y0_pt"] * PT_MM:.2f}mm;'
                         f'width:{W:.2f}mm;height:{(band["y1_pt"] - band["y0_pt"]) * PT_MM:.2f}mm;'
                         f'background:{band["fill"]}"></div>')
            if strip:
                furn += (f'<div class="furn band" style="left:0;'
                         f'top:{strip["y0_pt"] * PT_MM:.2f}mm;width:{W:.2f}mm;'
                         f'height:{(strip["y1_pt"] - strip["y0_pt"]) * PT_MM:.2f}mm;'
                         f'background:{strip["fill"]}"></div>')
            head = (p.get("header") or "").strip()
            hst = p.get("header_style")
            if head and hst and p.get("header_bbox"):
                # The running head in the book's own type and place: BIO12L sets it in
                # AvantGarde-Demi 8pt grey #6d6f71, Class 11 in Bookman small caps.
                hb = p["header_bbox"]
                side = (p.get("page_side") or "recto").lower()
                # (a head on two lines, PHY12L's `Magnetism and` / `Matter`, is set line by
                # line and centred on its tab, as printed)
                nl = head.count("\n") + 1
                align = "center" if nl > 1 else ("right" if side == "verso" else "left")
                furn += (f'<div class="furn rhead" style="left:{hb[0] * W:.2f}mm;'
                         f'top:{hb[1] * H:.2f}mm;width:{(hb[2] - hb[0]) * W:.2f}mm;'
                         f'font-size:{hst.get("size") or 9.5}pt;letter-spacing:0;'
                         f'line-height:{(hb[3] - hb[1]) * H / nl:.2f}mm;white-space:pre;'
                         # (in the case the book prints: PHY12's `Magnetism and Matter` is set
                         # in upper and lower case, not the Class 11 small capitals)
                         + ("font-variant:normal;" if hst.get("sc") is False
                            and re.search(r"[a-z]", head) else "") +
                         f'color:{hst.get("color") or "#231f20"}{_face(hst.get("font"))};'
                         f'text-align:{align}">'
                         f'{esc(head)}</div>')
            elif head:
                side = (p.get("page_side") or "recto").lower()
                top = (strip or {"y0_pt": 64}).get("y0_pt", 64) * PT_MM
                hb = p.get("header_bbox")
                if hb:
                    # The measured box, with the head at its outer end (see `header_bbox`).
                    furn += (f'<div class="furn rhead" style="left:{hb[0] * W:.2f}mm;'
                             f'top:{top:.2f}mm;width:{(hb[2] - hb[0]) * W:.2f}mm;'
                             f'text-align:{"right" if side == "verso" else "left"}">'
                             f'{esc(head)}</div>')
                else:
                    hx = 17.0 if side == "recto" else W * 0.34
                    furn += (f'<div class="furn rhead" style="left:{hx:.2f}mm;'
                             f'top:{top:.2f}mm">{esc(head)}</div>')
            fol = getattr(d, "folio", None)
            mf = p.get("folio")
            if measured and mf and p.get("printed") is not None:
                # The folio's figure at its measured box and type; its tab is in `decor`.
                fb, fst = mf["bbox"], mf.get("style") or {}
                furn += (f'<div class="furn folio" style="left:{fb[0] * W:.2f}mm;'
                         f'top:{fb[1] * H:.2f}mm;width:{(fb[2] - fb[0]) * W:.2f}mm;'
                         f'height:{(fb[3] - fb[1]) * H:.2f}mm;background:none;border-radius:0;'
                         f'font-size:{fst.get("size") or 13}pt;'
                         f'color:{fst.get("color") or "#231f20"}{_face(fst.get("font"))}">'
                         f'{p["printed"]}</div>')
            elif fol and p.get("printed") is not None and not measured:
                fx = (fol.get("x_recto_pt") if (p.get("page_side") or "recto").lower()
                      == "recto" else fol.get("x_verso_pt")) or 0
                furn += (f'<div class="furn folio" style="left:{fx * PT_MM:.2f}mm;'
                         f'top:{fol.get("y0_pt", 50) * PT_MM:.2f}mm;'
                         f'width:{fol.get("w_pt", 35) * PT_MM:.2f}mm;'
                         f'height:{fol.get("h_pt", 36) * PT_MM:.2f}mm;'
                         f'background:{fol.get("fill", "#fff")};'
                         f'color:{fol.get("ink", "#231f20")}">{p["printed"]}</div>')
        # THE OPENER'S TWO GRADIENT BARS. Class 11 Physics sets the chapter title between them
        # and they are the page's whole identity -- but they are painted into the page SCAN,
        # so `page_decor` (which reads the PDF's vector drawings) never saw them and the opener
        # came out as a bare centred title. Drawn here from the measured design instead. They
        # mirror: the upper solid at the inner edge fading outward, the lower the other way.
        _op = getattr(d, "opener", None) or {}
        _bars = (_op or {}).get("bars") if isinstance(_op, dict) else None
        if _bars and kind_p == "chapter_opener" and _bars.get("top_y_pt") is not None:
            bx0 = _bars.get("x0_pt", 0.0) * PT_MM
            bw = (_bars.get("x1_pt", 0.0) - _bars.get("x0_pt", 0.0)) * PT_MM
            bh = _bars.get("h_pt", 16.0) * PT_MM
            _ink = _bars.get("fill", "#00aeef")
            for _y, _dir in ((_bars["top_y_pt"], "right"), (_bars["bottom_y_pt"], "left")):
                _g = (f"linear-gradient(to {_dir}, {_ink} 0%, {_ink} 22%, #ffffff 100%)"
                      if _bars.get("gradient") else _ink)
                furn += (f'<div class="furn band" style="left:{bx0:.2f}mm;'
                         f'top:{_y * PT_MM:.2f}mm;width:{bw:.2f}mm;height:{bh:.2f}mm;'
                         f'background:{_g}"></div>')
        # THE GREEN FOOT BAR, on the opener as on every ordinary page. The design records it as
        # `footer_bar` (fill and top edge; it bleeds off the foot) and this looked only for
        # `footer_band` / `foot_band`, so no page ever drew it (BIO11L ch02: all 13 sheets).
        foot = (getattr(d, "footer_bar", None) or getattr(d, "footer_band", None)
                or getattr(d, "foot_band", None))
        if foot and kind_p in ("ordinary", "chapter_opener") and not measured:
            y0 = foot["y0_pt"] * PT_MM
            y1 = foot["y1_pt"] * PT_MM if foot.get("y1_pt") else H
            furn += (f'<div class="furn band" style="left:0;top:{y0:.2f}mm;width:{W:.2f}mm;'
                     f'height:{max(y1 - y0, 0.5):.2f}mm;background:{foot["fill"]}"></div>')
        imp = (p.get("footer") or doc.get("reprint") or "").strip()
        im_ = p.get("imprint") or {}
        if imp and im_.get("bbox"):
            # Where and in what type the book prints it (Class 12: Arial 8pt, black, y 0.971).
            st_ = im_.get("style") or {}
            ib = im_["bbox"]
            furn += (f'<div class="furn imprint" style="left:0;width:{W:.2f}mm;'
                     f'top:{ib[1] * H:.2f}mm;line-height:{max((ib[3] - ib[1]) * H, 1):.2f}mm;'
                     f'font-size:{st_.get("size") or 8}pt;color:{st_.get("color") or "#000"}'
                     f'{_face(st_.get("font"))}">{esc(imp)}</div>')
        elif imp:
            furn += (f'<div class="furn imprint" style="left:0;width:{W:.2f}mm;'
                     f'top:{H - 12:.2f}mm">{esc(imp)}</div>')
        sheets.append(
            f'<section class="sheet" id="x{pf}">{furn}{art}{rail}'
            f'{"".join(blocks)}</section>')

    # THE BOOK'S OWN TYPE METRICS. TeX Gyre Bonum is a Bookman clone and Adventor an
    # AvantGarde clone -- the faces NCERT sets in. Without them the page fell back to Georgia,
    # which sets wider: a paragraph the book prints on 2 lines took 3 and ran into the next.
    # Embedded, not linked, so the page stays one self-contained file.
    import render_from_tree
    css = render_from_tree.fonts() + f"""
*{{box-sizing:border-box}}
body{{margin:0;background:#8a8a8a;font-family:NcertBody,"TeX Gyre Bonum",Bookman,Georgia,serif;
     color:#231f20}}
.sheet{{position:relative;width:{W:.2f}mm;height:{H:.2f}mm;background:#fff;margin:6mm auto;
        overflow:hidden;box-shadow:0 1px 10px rgba(0,0,0,.45)}}
/* THE BOOK'S WORD SPACING. Bonum's glyphs match Bookman Light exactly (measured ratio 1.00), but
   its space is 3.36pt at 10.5pt and the book's justified lines set a median word gap of 2.64pt.
   Justification can only STRETCH a space, never shrink it, so at the font's own space every
   line held fewer words than the book's and paragraphs ran a line long. -0.7pt brings the
   natural space to the book's measured gap; justification then stretches from there. */
/* A typeset equation, centred in the box (and tint) the book gave it. */
.blk.eqtex{{display:flex;align-items:center;justify-content:safe center;text-align:center;
           line-height:1.2;white-space:nowrap}}
/* at the TEXT's size, as the book sets its formulas: at 1.15em a formula with room to spare
   (PHY11L ch08 p008 `p = hρg = ...`) printed larger than the prose round it */
/* (1.1em, not 1.0: KaTeX's italic has a smaller x-height than Bookman, and at the text's own
   size PHY12L ch06 p013's (6.7)-(6.12) printed visibly smaller than the prose round them) */
.blk.eqtex .katex{{font-size:1.1em}}
/* KaTeX spaces its own formula: the prose's tightened word and letter spacing, inherited,
   closed up `\\text{{Magnitude of the stress}}` (PHY11L ch08 p002, (8.1)) into one word. */
.katex{{word-spacing:normal;letter-spacing:normal}}
/* AN INLINE FORMULA IS NEVER BROKEN. KaTeX lets a line break after each `=`: PHY12L ch07 p003's
   footnote `... is given by <F(t)> = 1/T int F(t) dt` broke after its `=`, the fraction falling
   to a line of its own. The line breaks are the book's, measured; the formula stays whole. */
.tex .katex{{white-space:nowrap}}
/* a stacked inline formula at the text's size, not KaTeX's 1.21em: the book sets 1/T, dq/dt
   and pi/2 in its sentences at the size of the words round them */
.tex.dtex .katex{{font-size:1em}}
.blk{{position:absolute;margin:0;line-height:1.27;font-size:10.5pt;text-align:justify;
      hyphens:auto;word-spacing:-0.7pt}}
.art{{position:absolute;z-index:0}}
/* LIVE TEXT IS NEVER UNDER A PICTURE. The book wraps prose into a figure's space (BIO12L ch01
   p007: `... architecture -` ends inside Figure 1.5 (b)'s box); with figures above the text the
   crop hid the line's end. Crops clear any prose pixels (`cut_figures`), so text goes on top. */
.fig{{z-index:1}} .fig img{{width:100%;height:100%;object-fit:contain;display:block}}
.blk:not(.fig){{z-index:2}}
.h{{font-weight:700;color:#00adef;text-align:left}}
.ct{{font-weight:700;color:#0073bd;text-align:left;line-height:1.08}}
.cap{{font-size:9pt;color:#6d6e71;text-align:left}}
.rail{{font-style:italic;font-size:8.6pt;color:#00adef;text-align:left}}
.sc{{font-variant:small-caps}}
/* A superscript or subscript must not make its line taller. Browsers grow the line box to
   fit a raised `th`, which pushed the line holding `20<sup>th</sup>` down onto the line below
   it on the Ernst Mayr page. line-height:0 keeps every placed line at the book's own pitch. */
sup,sub{{line-height:0}}
/* Page furniture. These are NOT .blk, so they carry no positioning of their own -- without
   this rule their left/top are inert and the header bands join the normal flow instead of
   sitting at the top of the sheet. */
.furn{{position:absolute;margin:0}}
.furn.band{{z-index:0}}
.furn.decor{{z-index:0}}
.blk.railx{{text-align:left}} .railx .ri{{margin:0 0 .45em}}
.railx .rn{{display:inline-block;text-indent:0}}
/* (above the page's decoration: PHY12L ch09 p020's grey tab, lifted to z 2 over the figure
   it overlaps, covered the running head drawn before it) */
.furn.rhead{{z-index:3;font-variant:small-caps;letter-spacing:.3pt;font-size:9.5pt;
            color:#231f20;white-space:nowrap}}
.furn.folio{{z-index:3;display:flex;align-items:center;justify-content:center;
            font-weight:700;font-size:13pt;border-radius:2mm 2mm 0 0}}
.furn.imprint{{z-index:2;text-align:center;font-size:8pt;color:#333}}
/* THE RAIL'S NUMBER IS BOLD; ITS TITLE IS NOT. `style` is read off the entry's FIRST run,
   which is the bold numeral, so the whole entry inherited Bookman-Demi and every title in the
   contents printed bold -- wider than the book sets it, which is half of why they wrapped. */
.blk.railx{{font-weight:400}}
.blk.railx .rn{{font-weight:700;display:inline-block}}
/* A question's sub-parts: their own lines, indented past the number. */
.qn{{font-weight:400}}
.qsub{{margin:.6mm 0 0 7mm;text-align:left}}
/* The label hangs outside a group too: a question alone on its page (BIO12L ch02 q1) printed
   `(a)Humans` with no gap, because only `.grp.q` gave the label its column. */
.qsub{{padding-left:7.2mm;text-indent:-7.2mm}}
.qsub .ql{{display:inline-block;width:7.2mm;text-indent:0}}
/* One printed line, placed: it never wraps; the book's own breaks are the only breaks. */
.blk.ln{{white-space:nowrap;hyphens:manual}}
/* A FORMULA IN A PLACED LINE DOES NOT GROW THE LINE: the subscript of `v_p` (PHY12L ch11 p015,
   point 6) made its line box deeper than the measured row, the words sank onto the next line.
   A box of no height on the baseline, its top margin pulled in so it never raises the line
   top: the formula's ink still shows above and below. */
.blk.ln .tex{{display:inline-block;height:0;margin-top:-1em;vertical-align:baseline;
             overflow:visible}}
/* A numbered list row: the number hangs in the margin, the text keeps its own measure. */
.li{{position:relative;padding-left:6.5mm;margin:0 0 1.2mm}} .li .ln{{position:absolute;left:0;width:6.3mm;text-align:left}}
/* A group the book positioned as a whole: members flow inside, never stacked on top of
   each other. Used where the sub-positions were measured for the group but not per item. */
.blk.grpbox{{display:block}}
.grp{{position:static;margin:0 0 1.3mm;text-align:justify}}
.grp.h{{margin:2.4mm 0 1.2mm;text-align:center}}
/* Questions sit on the book's own line pitch with only a hairline between them. */
/* The book hangs the question number in its own column and wraps the text under the text,
   not under the number; the sub-parts sit under the text. */
.grp.q{{margin:0;text-align:justify;padding-left:6.5mm;text-indent:-6.5mm;word-spacing:0}}
.grp.q .qn{{display:inline-block;min-width:6.5mm;padding-right:0.25em;box-sizing:border-box;text-indent:0}}
.grp.q .qsub{{margin:0 0 0 1.4mm;padding-left:7.2mm;text-indent:-7.2mm;text-align:left}}
.grp.q .qsub .ql{{display:inline-block;width:7.2mm;text-indent:0}}
.grp.q .qsub.qtail,.qsub.qtail{{padding-left:0;text-indent:0}}
.frac{{display:inline-block;vertical-align:middle;text-align:center;line-height:1.1;
      text-indent:0}}
.frac>span{{display:block;padding:0 .15em}}
.frac>span:first-child{{border-bottom:.5pt solid currentColor}}
/* Match the following: column I as wide as its widest entry, column II beside it. Set AFTER
   the question rules above, which would otherwise pin every label to 7.2mm and run `(viii)`
   into `Osteichthyes`. */
.qsub.qmatch,.grp.q .qsub.qmatch{{border-collapse:collapse;width:auto;padding-left:0;
            text-indent:0}}
.qsub.qmatch th,.qsub.qmatch td{{padding:.9mm 0 0;vertical-align:top;text-align:left;
            font-weight:400}}
.qsub.qmatch th:first-child,.qsub.qmatch td:first-child{{padding-right:9mm}}
.qsub.qmatch .mc{{padding-left:8.4mm;text-indent:-8.4mm}}
.qsub.qmatch .mc .ql{{width:8.4mm}}
/* Column II's roman labels end flush, as printed: `(i)` and `(viii)` both stop at the text. */
.qsub.qmatch .mc:nth-child(even){{padding-left:12mm;text-indent:-12mm}}
.qsub.qmatch .mc:nth-child(even) .ql{{width:12mm;text-align:right;padding-right:1.8mm;
            box-sizing:border-box}}
.qsub.qmatch .mh{{font-weight:700;text-indent:0}}
/* The table: the book sets its cells smaller than the body, with light internal rules and
   the orange-toned ground it prints, not the dark borders a default table gets. */
/* Columns sized by their content, as the book sets them. `fixed` gave every column the same
   width and `anywhere` then broke words to fit it: Table 1.1 printed `Anacardiace/ae`,
   `Dicotyledona/e` and `Angiosperma/e`, which the book never does. */
table.grid{{border-collapse:collapse;font-size:9pt;line-height:1.2;width:100%;
           table-layout:auto;overflow-wrap:break-word;hyphens:manual}}
.tbl{{text-align:left}}
table.grid.plain th,table.grid.plain td{{border:none;background:none;padding:.4mm 3mm .4mm 0}}
table.grid.plain{{width:auto}} .tcap{{font-weight:700;font-size:9.5pt;text-align:center;margin:0 0 2.2mm}}
/* The caption prints on the page, above the tinted table -- not on the table's ground. */
.tbl .tcap{{background:#fff;margin:0;padding:0 0 2.2mm}}
table.grid th,table.grid td{{border:.4pt solid var(--tline,#f0c89a);padding:.5mm 1.2mm;
                            text-align:left;vertical-align:top}}
table.grid th{{font-weight:700;background:var(--thfill,#fdd9b0)}}
table.grid td.nw{{white-space:nowrap}}
table.grid td{{background:var(--tfill,#fef1e1)}}
.bar{{position:sticky;top:0;z-index:9;background:#111;color:#eee;font:12px ui-monospace,
      monospace;padding:7px 12px;display:flex;gap:10px;flex-wrap:wrap}}
.tag{{background:#2a2a2a;padding:2px 7px;border-radius:3px}}
.warn{{background:#7a2a2a}}
@media print{{body{{background:#fff}}.bar{{display:none}}
  .sheet{{margin:0;box-shadow:none;break-after:page;page-break-after:always}}
  .sheet:last-of-type{{break-after:auto}}
  @page{{size:{W_pt:.2f}pt {H_pt:.2f}pt;margin:0}}}}
"""
    placed = sum(len(v) for v in by_page.values())
    warn = (f'<span class="tag warn">{skipped} box(es) NOT placed — estimated geometry</span>'
            if skipped else f'<span class="tag">every box measured</span>')
    bar = (f'<div class="bar"><b>{esc(doc["book_id"])}-ch'
           f'{doc["chapter"]["number"]:02d}</b>'
           f'<span class="tag">EXACT render — one positioned block per measured box</span>'
           f'<span class="tag">{len(pages)} sheets</span>'
           f'<span class="tag">{placed} boxes placed</span>{warn}'
           f'<span class="tag">{W_pt:.1f}×{H_pt:.1f}pt</span></div>')
    title = (f'{doc["book_id"]} ch{doc["chapter"]["number"]:02d} — '
             f'{doc["chapter"].get("title") or "untitled"} (exact)')
    if _INLINE_TEX[0]:
        uses_tex[0] = True
    tex_head = _katex_head() if uses_tex[0] else ""
    tex_run = _KATEX_RUN if uses_tex[0] else ""
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)}</title>{tex_head}<style>{css}</style></head>'
            f'<body>{bar}{"".join(sheets)}{tex_run}{_FIT_JS}</body></html>')


def non_cdn_images(html):
    """Every `<img src>` that is not a CDN link -- should be none.

    The owner's rule (2026-10-29): a chapter's pictures are its CDN links, in every chapter --
    not `data:` bytes inside the page (tried after the BIO11O audits, then dropped) and not a
    local `figures/` path. `cdn_publish` puts the links on the JSON; the page uses them as is."""
    return sorted({s for s in re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', html)
                   if not re.match(r"https://", s)})


def external_assets(html):
    """Every script, stylesheet or CSS `url()` the page loads from outside itself."""
    return sorted(set(re.findall(r'<script\b[^>]*?\bsrc="([^"]+)"', html))
                  | set(re.findall(r'<link\b[^>]*?\bhref="([^"]+)"', html))
                  | {u for u in re.findall(r'url\(\s*[\'"]?([^\'")]+)', html)
                     if not u.startswith(("data:", "#"))})


def write(doc, chapter_dir):
    out = os.path.join(chapter_dir, "chapter-exact.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(render(doc, chapter_dir))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapters", nargs="*")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "*_ncert", "class_*", "*", "*",
                                            "chapter.json"))):
        try:
            with open(p, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            print(f"skipped {os.path.relpath(p, ROOT)}: {exc}")
            continue
        cid = f"{doc['book_id']}-ch{doc['chapter']['number']:02d}"
        if a.chapters and cid not in a.chapters:
            continue
        out = write(doc, os.path.dirname(p))
        print(f"{cid}: {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
