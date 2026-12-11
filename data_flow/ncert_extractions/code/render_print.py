#!/usr/bin/env python3
"""chapter-exact.html for a book whose PDF carries an exact text layer, set from the print itself.

WHY. The tree renderer (`render_exact.render`) rebuilds every page from chapter.json: prose in
measured boxes, equations typeset by KaTeX, tables from their grids, decor from book_design. On
CHE11L-ch01 (2026-11-06/07) that kept producing pages that were not the book: displays crushed
or running into the next column, a 5-column definitions table set as scattered fragments,
exercise parts at guessed indents, the Objectives heading and the panels' green grounds missing.
Each was "fixed" and the next page had a new one. The book's InDesign PDF already holds every
glyph's exact position, size and face, and every rule, fill and gradient -- so this renderer
does not rebuild the page, it sets what the page prints:

  * the GROUND: the page rendered with its text removed and its watermark stripped (`grounds`,
    written by the build as page art and published to the CDN like every figure) -- rules,
    fraction bars, tints, gradients, outlined headings, decor and pictures exactly as printed;
  * the TEXT: live, selectable SVG text, one element per printed run, every glyph at its own
    printed x (`x="..."` per character), on its own baseline, in its own size, weight, slant and
    colour. Symbol/MathC glyphs are decoded to the characters they print.

Nothing can overlap that the book does not overlap, and nothing is placed by a guess. The
structured content (chapter.json, chapter.md) is unchanged and still comes from the tree.

Used for books whose design sets `print_render` (CHE11 from 2026-11-07).

HINDI BOOKS (BIO11H, 2026-12-10). Their Hindi is set in Walkman-Chanakya, a pre-Unicode face no
web font can stand in for (lib/chanakya). When the design's `ground_fonts` names it (or the
design sets `ground_text`), the Chanakya runs stay as PRINTED INK: the ground is the page as
printed with only the live Latin glyphs (Bookman `Na+`, `ECG`) taken out (`_mark_live`, `_text_ground`), at
`GROUND_DPI_TEXT` so body text stays sharp when zoomed. Over each printed Chanakya run lies one
transparent element of its Unicode Devanagari (`_hindi_runs`), fitted to the run's printed
width, so selection, copy and search give real Hindi. Latin runs are set live as everywhere.
Every other book is untouched: all of this is gated on `_HINDI`.
"""
import html as _html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

PT_MM = 25.4 / 72.0
GROUND_DPI = 200
# a ground that holds BODY TEXT (the Hindi books' Chanakya runs): 200 dpi blurred 10pt Hindi
# when zoomed; a design may set its own `ground_dpi`
GROUND_DPI_TEXT = 400
GROUND_KIND = "print_ground"
# the transparent Unicode Hindi laid over the printed Chanakya ink (never seen; it gives the
# selection box its height and the copy its text)
HINDI_FACE = ("'Nirmala UI',Mangal,'Noto Sans Devanagari','Kohinoor Devanagari',"
              "'Devanagari Sangam MN',sans-serif")

# Adobe Symbol code -> Unicode, the whole upper half plus the lower-half keys that differ from
# ASCII (lib/symbol_font holds the Latin->Greek keys). A Symbol glyph arrives either as its code
# (`=`), as Unicode PyMuPDF already mapped (`×`), or as the private-use U+F0xx form of its code.
_SYM_LOW = {0x22: "∀", 0x24: "∃", 0x27: "∋", 0x2A: "∗", 0x2D: "−", 0x40: "≅", 0x5C: "∴",
            0x5E: "⊥", 0x60: "‾", 0x7E: "∼"}
_SYM_HIGH = dict(zip(range(0xA1, 0xFF), (
    "ϒ′≤⁄∞ƒ♣♦♥♠↔←↑→↓°±″≥×∝∂•÷≠≡≈…⏐⎯↵ℵℑℜ℘⊗⊕∅∩∪⊃⊇⊄⊂⊆∈∉∠∇®©™∏√⋅¬∧∨⇔⇐⇑⇒⇓◊〈®©™∑⎛⎜⎝⎡⎢⎣⎧⎨⎩⎪"
    " 〉∫⌠⎮⌡⎞⎟⎠⎤⎥⎦⎫⎬⎭")))
# MathType's MathC: only the codes this corpus prints (CHE11L-ch01 p027 `A + B2 -> AB2`).
_MATHC = {0x64: "→", 0x6C: "⇌", 0x6E: "↔"}
# MATH AND DINGBAT FACES' OWN CODES, read off the print glyph by glyph (2026-11-12, user: "its
# H power ⊖ and not 0"). They arrived as U+F0xx, and as non-Symbol fonts they were set as the
# bare code: MathB's ⊖ printed `0` (`ΔvapH0`, 207 times across CHE11), Webdings' ⊖ `y`.
# (WP-MathA's code 0x20 is a real space -- the ⇌ beside it is drawn art: checked by ink.) Every such glyph in CHE11 ch01-ch09.
_FONT_PRIV = {("MathB", 0x30): "⊖", ("MathB", 0x56): "⊖", ("MathB", 0x78): "|",
              ("MathB", 0x79): "‖", ("MathB", 0xC4): "≃", ("EuclidMathOne", 0xC7): "⇌",
              ("Wingdings", 0xE0): "→", ("Wingdings3", 0x67): "→",
              ("Webdings", 0x79): "⊖"}
# BUILT-UP DELIMITER PIECES. MathType builds a tall `(` from ⎛ ⎜ ⎝ glyphs scaled and stacked to
# the fraction's height; no substitute font has the book's piece metrics, and set as text the
# `(1 m / 100 cm)^3` bracket stood off its fraction and over the line above (p014). They stay in
# the page's ground, exactly as printed, and are not set as text.
_PIECES = set("⎛⎜⎝⎞⎟⎠⎡⎢⎣⎤⎥⎦⎧⎨⎩⎪⎫⎬⎭⌠⎮⌡⎯⏐⎺")
# ADOBE SYMBOL'S OWN PRIVATE CODES (U+F8E5-F8FE) for the same pieces and the arrow and radical
# extenders. They reached the HTML undecoded and printed as boxes: the stretched arrow of
# `H2O(l) --vaporisation--> H2O(g)` (CHE11L-ch05 p013), ch08's reaction arrows, ch06's tall
# square brackets (2026-11-12, user report). Decoded, they are pieces and stay in the ground.
_ADOBE_PRIV = {0xF8E5: "⎺", 0xF8E6: "⏐", 0xF8E7: "⎯",
               0xF8EB: "⎛", 0xF8EC: "⎜", 0xF8ED: "⎝", 0xF8EE: "⎡", 0xF8EF: "⎢", 0xF8F0: "⎣",
               0xF8F1: "⎧", 0xF8F2: "⎨", 0xF8F3: "⎩", 0xF8F4: "⎪", 0xF8F5: "⎮",
               0xF8F6: "⎞", 0xF8F7: "⎟", 0xF8F8: "⎠", 0xF8F9: "⎤", 0xF8FA: "⎥", 0xF8FB: "⎦",
               0xF8FC: "⎫", 0xF8FD: "⎬", 0xF8FE: "⎭"}
# BOOKMAN OLD STYLE'S GREEK, by glyph: the embedded subsets name glyph 308 `uniF103` and 311
# `uniF106` (or leave them unmapped, U+FFFD) -- `alpha (α) particles` (ch02 p006) and the MO
# energy order `σ1s < σ*1s < σ2s` (ch04 p030-031), printed as `�` in the HTML. The only two
# such glyphs in CHE11 ch01-ch09.
_BOOKMAN_GID = {308: "α", 311: "σ"}
# A MATH FACE'S GLYPH THAT POPPLER/PYMUPDF NAMES WRONGLY, by the Unicode it was given: MathA's
# Λ comes through as U+2706 (a ZapfDingbats name), and `molar conductivity (Λm)` printed a
# telephone sign in the Objectives (CHE12L ch02 p001; user 2026-11-17).
_FONT_UNI = {("MathA", 0x2706): "Λ"}
# THE 2022-23 GHOSTSCRIPT PDFs (CHE11O) re-embed the same math/dingbat faces as nameless
# TrueType subsets (`TT602T00`, `TT73Bt00`, ...), so `_FONT_PRIV`'s family names never match and
# the codes fell through to Symbol's table: `A + B ⇌ C + D` printed `A + B l C + D` (ch06 p027).
# Every such glyph in CHE11O ch03-ch07, read off a 300-dpi crop of the print one by one
# (2026-11-17); the characters are the ones the 2024-25 book's named faces give. The subset
# names are per PDF, so the table holds for this book only (`_set_book`).
_BOOK_GLYPHS = {"CHE11O": {
    ("TT602T00", 0x64): "→", ("TT602T00", 0x6C): "⇌", ("TT4C2T00", 0xE0): "→",
    ("TT2DAT00", 0xC7): "⇌", ("TT699t00", 0x01): "⇌", ("TT73Bt00", 0x01): "⇌",
    ("TT4C0T00", 0x79): "⊖", ("TT697T00", 0x30): "⊖", ("TT6ADT00", 0x56): "⊖",
    ("TT6ADt00", 0x01): "⊖", ("TT7FAT00", 0x30): "⊖", ("TT7FAT00", 0x56): "⊖",
    ("TT7FAt00", 0x01): "⊖", ("TT697T00", 0xC4): "≃", ("TT610t00", 0x01): "∑",
    # ch01 p027 `A + B2 → AB2`, ch02 p043 `He+(g) → He2+(g) + e–` (300-dpi crops)
    ("TT698T00", 0x64): "→", ("TT67ET00", 0x67): "→",
}}
_BOOK_PRIV = {}
# A GLYPH SET EXACTLY AS PRINTED: kept in the ground like a bracket piece, never set as text
# (a harpoon head, a bond stroke in a structure, a hydrate dot no substitute face matches).
_KEEP = ""
_PIECES.add(_KEEP)
# ...AND CHE11O ch08-ch14, PER CHAPTER (the subset names repeat across the 2022-23 PDFs with
# other glyphs behind them), by the font and the character PyMuPDF hands over -- U+FFFD when the
# subset leaves the glyph unnamed, else a Latin stand-in. The HTML drew a black diamond for each
# unnamed one: the long harpoons of `BeO + C + Cl2 --600-800K--> BeCl2 + CO` (ch10 p010) and
# `CaCO3 --heat--> CaO + CO2` (p012) are shafts (`⎯`) with `⇀`/`↽` heads, `2H2O→2NaOH` (ch10
# p007) lost its arrow and `(E⊖)` (ch08 p016) its `)`; the stand-ins printed `E0`/`H V` for E⊖
# and ΔH⊖, `⇋` for the printed ⇌, `i` for the hydrate dot of `Na2CO3·10H2O`, `x`/`y` for the
# single, double and triple bond strokes of ch12/ch13's structures (user 2026-11-20). Every
# such glyph read off 250-600-dpi crops of the print one by one; ch01-ch07 have none.
_CHAPTER_GLYPHS = {
    "CHE11O-ch08": {("TT203T00", "0"): "⊖", ("TT29AT00", "�"): ")"},
    "CHE11O-ch09": {("TT203t00", "V"): "⊖", ("TT33Ft00", "⇋"): "⇌"},
    "CHE11O-ch10": {("TT203T00", "0"): "⊖", ("TT2E7T00", "�"): "→", ("TT33Ft00", "i"): _KEEP,
                    ("TT33Ft00", "�"): "⎯", ("TT33Ft00", "⇀"): _KEEP,
                    ("TT33Ft00", "↽"): _KEEP},
    "CHE11O-ch11": {("TT201T00", "V"): "⊖", ("TT203T00", "V"): "⊖", ("TT203t00", "V"): "⊖",
                    ("TT33FT00", "⇋"): "⇌"},
    "CHE11O-ch12": {("TT203T00", ""): _KEEP, ("TT203T00", ""): _KEEP},
    "CHE11O-ch13": {("TT201t00", "V"): "⊖", ("TT201T00", "y"): _KEEP, ("TT203t00", "x"): _KEEP,
                    ("TT338t00", "⇋"): "⇌", ("TT33Ft00", "⇋"): "⇌"},
    "CHE11O-ch14": {("TT338t00", "⇋"): "⇌", ("TT33Ft00", "⇋"): "⇌"},
}
_CH_GLYPHS = {}


def chapter_glyphs(book_id, number):
    """(font, char) -> printed char for one chapter (`_CHAPTER_GLYPHS`)."""
    return _CHAPTER_GLYPHS.get(f"{(book_id or '').split('-')[0]}-ch{int(number or 0):02d}", {})


def text_glyphs(book_id, number):
    """The same table for a TEXT read of the layer: only the real characters (pieces and
    as-printed glyphs are not text)."""
    return {k: v for k, v in chapter_glyphs(book_id, number).items() if v not in _PIECES}


def _named(traces):
    """The text trace with each glyph this chapter's `_CHAPTER_GLYPHS` knows renamed."""
    if not _CH_GLYPHS:
        return traces
    for tr in traces:
        base = str(tr["font"]).split("+")[-1]
        if any(c[0] > 0 and (base, chr(c[0])) in _CH_GLYPHS for c in tr["chars"]):
            tr["chars"] = [((ord(_CH_GLYPHS[(base, chr(c[0]))]),) + tuple(c[1:]))
                           if c[0] > 0 and (base, chr(c[0])) in _CH_GLYPHS else c
                           for c in tr["chars"]]
    return traces
# CHE12O (2020-21, 3-Heights optimiser): nameless TT maths subsets hand PyMuPDF a LATIN glyph --
# ASCII, or U+FFFD replaced by the rawdict char -- never a U+F0xx code, so `_BOOK_PRIV` (keyed by
# private-use codes) cannot see them. Every pair read off 250-dpi crops of the print (2026-11-17):
# `V`/`0`/`y` are the standard-state ⊖ (E⊖, ∆G⊖, ∆fH⊖ = –46.1, ⊖C≡N), `l`/`Ö` are ⇌
# (`NH3 + H2O ⇌ NH4+`, `N2 + 3H2 ⇌ 2NH3`), TT305 `L` is Λ (`Λm`), TT4C3 `Ã` the round bullet.
_BOOK_LATIN = {"CHE12O": {
    **{(f, c): "⊖" for f in ("TT1D0T00", "TT2E2T00", "TT3BDT00", "TT4C0T00", "TT601T00",
                             "TT601t00", "TT604T00", "TT604t00", "TT611T00", "TT611t00")
       for c in "V0y"},
    **{(f, c): "⇌" for f in ("TT601T00", "TT604T00", "TT607T00") for c in "lÖ"},
    ("TT305T00", "L"): "Λ", ("TT4C3T00", "Ã"): "•",
}}
_LATIN_PRIV = {}
# Symbol's vertical extender codes (⏐ ⎜ ⎢ ⎪ ⎟ ⎥) as Latin-1: set singly they are bars (`_decode`).
# Each maps to where its stroke stands in the glyph (em from the origin): E7 sits left, FA right
# (measured on the print, CHE12L ch02 p5/p8); the rest from Adobe Symbol's metrics. The `|` set in
# its place is moved so its stroke (Cambria Math: 0.158 em in) stands where the print's does --
# set at the origin, `Ni(s) | Ni2+` read `Ni(s)| Ni2+` (user 2026-11-17).
_BAR_CODES = {0xBD: 0.308, 0xE7: 0.062, 0xEA: 0.044, 0xEF: 0.247, 0xF7: 0.296, 0xFA: 0.336}
_BAR_STEM = 0.158
# THE LONG REACTION ARROW is Symbol `¾®`: the arrow extender (code BE, decoded `─`) then `→`.
# Set as text the `─` came from a fallback face, short and too high, and the arrow printed as
# `– →` (CHE12L ch02 Eq 2.4, p10, p22-p27; user 2026-11-17). It is drawn as a bar instead, at
# Cambria Math's arrow-shaft height (0.253-0.318 em, the face `→` is set in), from the
# extender's own origin into the arrow's shaft (which starts 0.056 em in) so the two join.
_SHAFT = (0.253, 0.318, 0.07)


def _has_ink(page, bbox):
    """Whether the printed page shows dark ink inside `bbox` (watermark stripped by the caller's
    open; a few dark pixels from a rule are ignored)."""
    import fitz
    try:
        pix = page.get_pixmap(dpi=144, clip=fitz.Rect(bbox))
    except Exception:
        return True
    s, n = pix.samples, pix.n
    dark = sum(1 for i in range(0, len(s), n) if max(s[i:i + 3]) < 110)
    return dark >= 20


def _is_piece_run(tr):
    cs = [_decode(chr(c[0]), tr["font"]) for c in tr["chars"] if c[0] > 0 and chr(c[0]).strip()]
    return bool(cs) and all(c in _PIECES for c in cs)


def _decode(ch, font):
    """The character a glyph prints. A glyph PyMuPDF already mapped to real Unicode (`×` U+00D7,
    `→`, `∴`) is kept -- decoding it again as a Symbol code would print `×` as `⋅` (code D7).
    Only private-use codes (U+F0xx = Symbol/MathC code xx) and Symbol's Latin keys are read."""
    base = str(font or "").split("+")[-1]
    if (base, ch) in _LATIN_PRIV:
        return _LATIN_PRIV[(base, ch)]
    o = ord(ch)
    for (fam, code), char in _FONT_UNI.items():
        if code == o and base.startswith(fam):
            return char
    if o in _ADOBE_PRIV:
        return _ADOBE_PRIV[o]
    symbolic = base.startswith("Symbol") or base.startswith("MathC")
    if 0xF000 <= o <= 0xF0FF:
        o -= 0xF000
        if (base, o) in _BOOK_PRIV:
            return _BOOK_PRIV[(base, o)]
        for (fam, code), char in _FONT_PRIV.items():
            if code == o and base.startswith(fam) and not (fam == "Wingdings" and "3" in base):
                return char
        if base.startswith("MathC"):
            return _MATHC.get(o, chr(o) if 0x20 <= o < 0x7F else ch)
        if o >= 0xA1:
            return _SYM_HIGH.get(o, ch)
        if o in _SYM_LOW:
            return _SYM_LOW[o]
        ch = chr(o)
    # Symbol code B7 is the BULLET; the layer stores it as `·` U+00B7, and CHE12's Objectives
    # printed as specks beside the book's round bullets (CHE12L-ch06 p001)
    if _SHADOW and base.startswith("Symbol") and ch == "·":
        return "•"
    # ...and Symbol's other Latin-1 codes are the glyphs they print: `R¢` was R′ and `RNR¢R¢¢`
    # RNR′R″ (CHE12L-ch09 Summary), `®` every reaction arrow (ch02: 85). `×` (U+00D7) is
    # already real Unicode and `^` may be a caret, so neither is read as a code.
    if (_LATIN1_SYM and base.startswith("Symbol") and not ch.isascii()
            and ch != "×"):
        from lib.symbol_font import _SYMBOL
        if ch in _SYMBOL:
            return _SYMBOL[ch]
        # A VERTICAL EXTENDER SET ON ITS OWN is the book's `|`: cell notation is typeset with
        # Symbol's `ç` (E7, ⎜) and `ú` (FA, ⎥) -- `Pt(s) | H2(g, 1 bar) | H+(aq, 1 M) || Cu2+`,
        # `E_Ag+|Ag` (CHE12L ch02 p4/p5/p8/p9, every one checked). They printed as `ç`/`ú`, then
        # as nothing when read as pieces (the ground had them cut out); user 2026-11-17. Tall
        # stacked brackets arrive as U+F0xx / U+F8xx and never reach this branch.
        if o in _BAR_CODES:
            return "|"
        # Any other Latin-1 code is the Adobe Symbol glyph at that code: `µ` (B5) is ∝ -- the
        # HTML printed `p1 µ x1` and `ΔTb µ m` for the book's ∝ (CHE12L ch01 Eq 1.20/1.29,
        # ch02, ch03; user 2026-11-17).
        if 0xA1 <= o < 0xFF and o in _SYM_HIGH:
            return _SYM_HIGH[o]
    if symbolic and base.startswith("Symbol") and ch.isascii() and ch.isalpha():
        from lib.symbol_font import _SYMBOL
        return _SYMBOL.get(ch, ch)
    return ch


def _hex(col):
    if col is None:
        return "#000000"
    if isinstance(col, int):
        return f"#{col:06x}"
    c = list(col)[:3] if len(col) >= 3 else [col[0]] * 3
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * 255))) for v in c)


def _face(font):
    """(family, weight, style) for a PDF font name."""
    f = str(font or "").split("+")[-1]
    weight = 700 if re.search(r"Bold|Demi|Heavy|Black", f) else 400
    style = "italic" if re.search(r"Ital|Oblique", f) else "normal"
    if re.search(r"Arial|Helvetica", f):
        fam = "Arial,Helvetica,sans-serif"
    elif re.search(r"AvantGarde|Century ?Gothic|Futura", f):
        fam = "NcertSans,'Century Gothic',sans-serif"
    elif re.search(r"^Symbol|^MathC|MT ?Extra", f):
        fam = "'Cambria Math','Segoe UI Symbol',NcertBody,serif"
    elif re.search(r"^TimesNewRoman|^Times-|^Times$|^TimesNewRomanPS", f):
        # The book sets some equation letters in Times (CHE12L ch01 Eq 1.31-1.33 `w2/M2`,
        # `w1/1000`). Drawn in NcertBody (Bookman/TeX Gyre Bonum), the italic `w` came out as
        # Bonum's swash `ɰ`-like w, nothing like the print (user 2026-11-17).
        fam = "'Times New Roman',Times,'Liberation Serif','Nimbus Roman',serif"
    else:
        fam = "NcertBody,'TeX Gyre Bonum','Bookman Old Style',Bookman,serif"
    return fam, weight, style


def open_pdf(doc):
    import fitz
    import pdf_watermark
    src = doc.get("source_pdf") or ""
    src = src if os.path.isabs(src) else os.path.join(ROOT, src)
    pdf = fitz.open(src)
    pdf_watermark.strip(pdf)
    return pdf


def page_index(p):
    """The PDF page a doc page record came from."""
    if isinstance(p.get("pdf_page"), int):
        return p["pdf_page"]
    return int(str(p.get("page_file"))) - 1


# ------------------------------------------------------------------------------- grounds ---

# any whitespace between the operators: CHE12O writes one operator per line (`0 0 m\nW\nn`),
# and the space-only pattern missed it -- ch04 p024's hidden Summary copy came back as a
# shadow line through the box's last line (2026-11-18)
_EMPTY_CLIP = re.compile(rb"(?<![\d.\-])0 0 m(\s+)W(\*?)(\s+)n")


def _keep_empty_clips(pdf, page):
    """Rewrite a one-point clip (`0 0 m W n`) as an empty rectangle, in memory only.

    The PageMaker/Bullzip pages HIDE art behind such a clip: CHE12L-ch03 p024 draws its Summary
    panel twice, the second copy 17pt higher under `0 0 m W n`, so it prints nothing. The text
    redaction rewrites the content stream and drops that degenerate clip, and the hidden panel's
    shadowed edge came back in the ground, straight through the box's last line (user
    2026-11-17). `0 0 0 0 re W n` clips to the same nothing and survives the rewrite."""
    for x in page.get_contents():
        s = pdf.xref_stream(x)
        t = _EMPTY_CLIP.sub(rb"0 0 0 0 re\1W\2\3n", s)
        if t != s:
            pdf.update_stream(x, t)


def grounds(doc, cdir, pdf=None):
    """Write each page's ground (text removed, watermark stripped) as page art; return count.

    Called by the build before publishing. The file name carries no hash: `cdn_publish` keys its
    map by file name and re-uploads a changed file under a new name itself."""
    import fitz
    pdf = pdf or open_pdf(doc)
    n = 0
    os.makedirs(os.path.join(cdir, "figures"), exist_ok=True)
    _set_book(doc)
    dpi = _GROUND_DPI
    for p in doc.get("pages") or []:
        try:
            pi = page_index(p)
            page = pdf[pi]
        except (ValueError, IndexError, TypeError):
            continue
        pieces = []
        exact = set()       # display-face glyph boxes: copied as printed, white fills included
        # ARROW-SHAFT PIECES (`⎯`, box -> (baseline, size)). Their box is a full line tall, and the
        # small condition label over / under a long arrow (`1130K` / `Pt catalyst`, CHE12L ch03
        # p012) lies inside it: the box was copied from the print, label ink and all, and the
        # live label drawn over that copy read double and blurred (user 2026-11-17). Only the
        # shaft's own band is copied -- printed at 0.22-0.28 em above the baseline (ch03, ch04,
        # ch09, ch10, measured) -- with about a pixel of margin (0.19-0.31 em); a wider band took in bits of the labels.
        shafts = {}
        full = page.get_pixmap(dpi=dpi, alpha=False)            # the page as printed
        if _HINDI:
            full = _sliver_art(page, full, dpi)
        _keep_empty_clips(pdf, page)
        page_text = _named(page.get_texttrace())
        for tr in page_text:
            if _HINDI:
                break                         # a text ground: only the live glyphs go (below)
            if _ground_font(tr["font"]):
                # A DISPLAY FACE stays as printed ink (`ground_fonts`, CHE12): its glyphs are put
                # back after the redaction; the live text over it is transparent.
                boxes = [tuple(c[3]) for c in tr["chars"] if c[0] > 0]
                pieces.extend(boxes)
                exact.update(boxes)
            if _is_piece_run(tr):
                # kept in the ground (see `_PIECES`) -- and put back after the redaction, since a
                # neighbouring run's box overlaps it and takes it out (ch06 p020's [CH4(g)])
                pieces.extend(tuple(c[3]) for c in tr["chars"] if c[0] > 0)
                shafts.update({tuple(c[3]): (c[2][1], tr["size"]) for c in tr["chars"]
                               if c[0] > 0 and _decode(chr(c[0]), tr["font"]) == "⎯"})
                continue
            # A RUN THAT MIXES PIECES WITH OTHER GLYPHS (`= −2.18 × ⎛⎜⎝ ... ⎞⎟⎠`, CHE11L-ch02
            # eq. 2.13-2.21: MathType sets the bracket pieces in the same Symbol run as `=`, `−`,
            # `×`). Removing the run took the brackets out of the ground, and the live text then
            # drew them in a substitute face as thin stretched strokes cutting the fraction. The
            # run goes, and its pieces are put back from the page as printed (below).
            for c in tr["chars"]:
                if c[0] > 0 and _decode(chr(c[0]), tr["font"]) in _PIECES:
                    pieces.append(tuple(c[3]))
                    if _decode(chr(c[0]), tr["font"]) == "⎯":
                        shafts[tuple(c[3])] = (c[2][1], tr["size"])
            r = fitz.Rect(tr["bbox"])
            if r.is_valid and not r.is_empty:
                page.add_redact_annot(r, fill=False)
        if _HINDI:
            held, live = _mark_live(page, page_text)
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                              graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                              text=fitz.PDF_REDACT_TEXT_REMOVE)
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        if _HINDI:
            after = page.get_texttrace()
            # ...and the page with NO text (every remaining run's box), for the live glyphs' cores
            for tr in after:
                r = fitz.Rect(tr["bbox"])
                if r.is_valid and not r.is_empty:
                    page.add_redact_annot(r, fill=False)
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                                  graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                                  text=fitz.PDF_REDACT_TEXT_REMOVE)
            pix = _text_ground(full, pix, page.get_pixmap(dpi=dpi, alpha=False), held, live,
                               after, dpi)
        elif pieces:
            # each bracket piece copied from the printed page into the ground. The glyph's
            # curve runs past the box the PDF gives it, so the window is widened -- and every
            # other glyph's own box inside it is left out (`−` beside `⎛`: the live text sets it)
            import numpy as np
            g = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).copy()
            f = np.frombuffer(full.samples, dtype=np.uint8).reshape(full.height, full.width, 3)
            k = dpi / 72.0
            others =[tuple(c[3]) for tr in page_text for c in tr["chars"]
                      if c[0] > 0 and _decode(chr(c[0]), tr["font"]) not in _PIECES]
            for x0, y0, x1, y1 in pieces:
                wx0, wy0, wx1, wy1 = x0 - 1.5, y0 - 1.0, x1 + 2.0, y1 + 1.0
                if (x0, y0, x1, y1) in shafts:
                    base_y, sz = shafts[(x0, y0, x1, y1)]
                    y0, y1 = base_y - 0.31 * sz, base_y - 0.19 * sz
                    wy0, wy1 = y0, y1
                X0, Y0 = max(0, int(wx0 * k)), max(0, int(wy0 * k))
                X1, Y1 = min(g.shape[1], int(wx1 * k) + 1), min(g.shape[0], int(wy1 * k) + 1)
                if X1 <= X0 or Y1 <= Y0:
                    continue
                keep = np.ones((Y1 - Y0, X1 - X0), dtype=bool)
                for ox0, oy0, ox1, oy1 in others:
                    if ox1 < wx0 or ox0 > wx1 or oy1 < wy0 or oy0 > wy1:
                        continue
                    a0, b0 = max(X0, int(ox0 * k)), max(Y0, int(oy0 * k))
                    a1, b1 = min(X1, int(ox1 * k) + 1), min(Y1, int(oy1 * k) + 1)
                    if a1 > a0 and b1 > b0:
                        keep[b0 - Y0:b1 - Y0, a0 - X0:a1 - X0] = False
                # the piece's own box is always the piece's
                p0, q0 = max(X0, int(x0 * k)), max(Y0, int(y0 * k))
                p1, q1 = min(X1, int(x1 * k) + 1), min(Y1, int(y1 * k) + 1)
                keep[q0 - Y0:q1 - Y0, p0 - X0:p1 - X0] = True
                win = g[Y0:Y1, X0:X1]
                src = f[Y0:Y1, X0:X1]
                if (x0, y0, x1, y1) in exact:
                    # a display face (`ground_fonts`): its WHITE fill over a dark copy is the
                    # letter (CHE12's `Solutions` title, the `1` numeral); min() kept the
                    # ground's tint there and left only outlines
                    win[keep] = src[keep]
                else:
                    win[keep] = np.minimum(win[keep], src[keep])      # ink only adds
            pix = fitz.Pixmap(fitz.csRGB, g.shape[1], g.shape[0], g.tobytes(), 0)
        rel = f"figures/p{p.get('page_file')}_ground.png"
        path = os.path.join(cdir, rel)
        _save_small(pix, path)
        art = [a for a in (p.get("art") or []) if a.get("kind") != GROUND_KIND]
        art.append({"kind": GROUND_KIND, "file": rel, "bbox": [0.0, 0.0, 1.0, 1.0],
                    "dpi": dpi, "note": "the printed page without its text or watermark;"
                    " chapter-exact.html sets the live text over it"})
        p["art"] = art
        n += 1
    return n


def _mark_live(page, traces):
    """A TEXT GROUND (`_HINDI`): mark for redaction only the glyphs the HTML sets as live text.

    The usual ground removes every run by its box and copies the ground-font glyphs back box
    by box. On a Hindi page that is nearly all Chanakya (1,100-2,600 glyphs a page, BIO11H-ch15)
    a box copy cuts off the ink a Devanagari glyph prints outside its box, and a Latin glyph's
    ink outside its own box stays (the comma tail of `HCO3,` under the next line's `अ`, p002).
    So each live glyph (Latin, not a piece, not invisible, not a ground face) is redacted by a
    0.1pt square at its box centre, which removes exactly that glyph (ch15, all 12 pages: every
    Latin glyph gone, every Chanakya glyph kept); `_text_ground` takes only its ink from that
    render. Returns (ground-face glyph boxes, live glyph boxes)."""
    import fitz
    held, live = [], []
    for tr in traces:
        held.extend(_held_glyphs([tr]))               # ground-face and `_hindi_ink` glyphs
        if _ground_font(tr["font"]):
            continue
        if tr.get("type") == 3 or (tr.get("opacity") or 1) <= 0.01:
            continue                                  # prints nothing and is not set live
        if _is_piece_run(tr):
            continue                                  # stays printed (`_PIECES`)
        for c in tr["chars"]:
            if c[0] <= 0 or not chr(c[0]).strip() or _decode(chr(c[0]), tr["font"]) in _PIECES:
                continue
            if _hindi_ink(c, tr["font"]):
                continue                              # stays printed (`_hindi_ink`)
            x0, y0, x1, y1 = c[3]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            page.add_redact_annot(fitz.Rect(cx - 0.05, cy - 0.05, cx + 0.05, cy + 0.05),
                                  fill=False)
            live.append((x0, y0, x1, y1))
    return held, live


def _held_glyphs(traces):
    """[(code, origin, box)] of the inked ground-face glyphs (and `_hindi_ink` glyphs), in the
    trace's order."""
    return [(c[0], (c[2][0], c[2][1]), tuple(c[3])) for tr in traces
            for c in tr["chars"] if c[0] > 0 and chr(c[0]).strip()
            and (_ground_font(tr["font"]) or _hindi_ink(c, tr["font"]))]


# SYMBOL, DINGBAT AND EXTENSION FACES ON A HINDI PAGE stay as printed ink. Set live, their
# glyphs came out wrong: BIO11H-ch16 p006's Hygiene arrow in the Fig 16.5 caption (U+FFFD in
# the layer) was erased from the ground and redrawn as nothing; ch14 p010's MathType equation
# `CO2 + H2O ⇌ H2CO3 ⇌ HCO3− + H+` lost its stacked half-arrows (Symbol `→`/`←` heads set
# apart from the shafts left in the ground) and set its `+` raised (2026-12-10). A Greek
# LETTER in Symbol (`α`, `β`, ch19 p008) is text and stays live.
_INK_FACES = ("Symbol", "MT-Extra", "MTExtra", "MT Extra", "MathA", "MathB", "MathC", "Euclid",
              "Wingdings", "Webdings", "ZapfDingbats", "Dingbats", "Hygiene")


def _hindi_ink(c, font):
    """Whether a trace glyph `c` stays printed in a Hindi page's ground (`_INK_FACES`, or a
    glyph the layer cannot name, U+FFFD) instead of being set live. False off `_HINDI`."""
    if not _HINDI or c[0] <= 0:
        return False
    base = str(font or "").split("+")[-1]
    if "Chanakya" in base:
        return False
    ch = _decode(chr(c[0]), font)
    if ch == "�":
        return not ("Bookman" in base and c[1] in _BOOKMAN_GID)
    return base.startswith(_INK_FACES) and ch.strip() != "" and not ch.isalpha()


# a live glyph's ink is looked for this far around its box (pt); its core box is trusted to
# hold no ground-face ink (a Latin box only ever touches a Chanakya SPACE on ch15)
_LIVE_RING, _LIVE_CORE = 1.5, 0.2


def _text_ground(full, bare, empty, held, live, after, dpi):
    """The page AS PRINTED (`full`) with only the live glyphs' ink taken out.

    `bare` is the render after `_mark_live`'s redaction: its Latin ink is gone and its Chanakya
    kept, but MuPDF's rewrite can MOVE the Chanakya that follows a removed glyph in the same
    text object -- on ch15 p012 `(AVN) तथा आलिंद ...` the Hindi after `AVN` came back 4.3pt to
    the right (p004, p007 likewise); `empty` is the page with no text at all. So:
      * inside a live glyph's own box (+`_LIVE_CORE`, where no Chanakya ink lies) -> `empty`;
      * in the ring round it (`_LIVE_RING`: a comma's tail, a serif) -> `bare` where LIGHTER
        than the print (ink taken away, never added), except where a moved glyph now lies;
      * a moved glyph's printed place in that ring -> `bare` at the place it moved to (the
        same glyph, Latin-free). Everywhere else the print is untouched."""
    import fitz
    import numpy as np
    f = np.frombuffer(full.samples, dtype=np.uint8).reshape(full.height, full.width, 3).copy()
    b = np.frombuffer(bare.samples, dtype=np.uint8).reshape(bare.height, bare.width, 3)
    e = np.frombuffer(empty.samples, dtype=np.uint8).reshape(empty.height, empty.width, 3)
    H, W = f.shape[0], f.shape[1]
    k = dpi / 72.0

    def win(box, m):
        x0, y0, x1, y1 = box
        X0, Y0 = max(0, int((x0 - m) * k)), max(0, int((y0 - m) * k))
        X1, Y1 = min(W, int((x1 + m) * k) + 1), min(H, int((y1 + m) * k) + 1)
        return (X0, Y0, X1, Y1) if X1 > X0 and Y1 > Y0 else None

    ring = np.zeros((H, W), dtype=bool)
    core = np.zeros((H, W), dtype=bool)
    for box in live:
        for mask, m in ((ring, _LIVE_RING), (core, _LIVE_CORE)):
            w = win(box, m)
            if w:
                mask[w[1]:w[3], w[0]:w[2]] = True
    if not ring.any():
        return full
    # the ground-face glyphs the redaction moved: (printed box, shift in px) -- None when the
    # trace order changed and a glyph cannot be paired with its new place
    now = _held_glyphs(after)
    same = len(now) == len(held) and all(p[0] == q[0] for p, q in zip(held, now))
    moved = []
    for i, (code, org, box) in enumerate(held):
        if same:
            dx, dy = now[i][1][0] - org[0], now[i][1][1] - org[1]
            if abs(dx) >= 0.05 or abs(dy) >= 0.05:
                moved.append((box, (int(round(dx * k)), int(round(dy * k)))))
        elif not any(q[0] == code and abs(q[1][0] - org[0]) < 0.05
                     and abs(q[1][1] - org[1]) < 0.05 for q in now):
            moved.append((box, None))
    landed = np.zeros((H, W), dtype=bool)       # where a moved glyph lies in `bare`
    for box, sh in moved:
        w = win(box, 0.6)
        if w and sh is not None:
            X0, Y0, X1, Y1 = w
            landed[max(0, Y0 + sh[1]):max(0, Y1 + sh[1]), max(0, X0 + sh[0]):max(0, X1 + sh[0])] = True
        elif w:
            landed[w[1]:w[3], w[0]:w[2]] = True
    use = ring & ~core & ~landed
    f[use] = np.maximum(f[use], b[use])
    for box, sh in moved:
        w = win(box, 0.6)
        if not w or sh is None:
            continue
        X0, Y0, X1, Y1 = w
        if not (0 <= X0 + sh[0] and X1 + sh[0] <= W and 0 <= Y0 + sh[1] and Y1 + sh[1] <= H):
            continue
        m = ring[Y0:Y1, X0:X1] & ~core[Y0:Y1, X0:X1]
        f[Y0:Y1, X0:X1][m] = b[Y0 + sh[1]:Y1 + sh[1], X0 + sh[0]:X1 + sh[0]][m]
    f[core] = e[core]
    return fitz.Pixmap(fitz.csRGB, W, H, f.tobytes(), 0)


def _sliver_art(page, full, dpi):
    """A Hindi text ground (`_HINDI`, 400 dpi): STRIP-BUILT ART as at the books' art resolution.

    Illustrator gradients and tubes in these PDFs are hundreds of fills under 1pt wide side by
    side (BIO11H-ch19 p004 Fig 19.3: 2,000+). How they show depends on the raster: at 150-200
    dpi (any viewer at page size, the English twin's 200-dpi ground, `compare_render`) the
    larynx is a striped beige and the trachea tube opaque with its outline; at the text
    ground's 400 dpi the strips blend into a smooth saturated peach and the tube went pale and
    see-through (user QA 2026-12-10). So each drawing cluster holding 50+ such strips is taken
    from a `GROUND_DPI` render scaled up, except within 1.5pt of any text (its labels stay at
    full resolution). Every other pixel is the print at `dpi`."""
    import fitz
    import numpy as np
    from PIL import Image
    if dpi <= GROUND_DPI:
        return full
    try:
        drs = page.get_drawings()
        clusters = page.cluster_drawings(drawings=drs)
    except Exception:                                       # noqa: BLE001
        return full
    regions = []
    for r in clusters:
        rr = fitz.Rect(r) + (-1, -1, 1, 1)
        n = sum(1 for d in drs if "f" in (d.get("type") or "")
                and min(d["rect"].width, d["rect"].height) < 1.0 and d["rect"] in rr)
        if n >= 50:
            regions.append(fitz.Rect(r) + (-1, -1, 1, 1))
    if not regions:
        return full
    lo = page.get_pixmap(dpi=GROUND_DPI, alpha=False)
    lo = Image.frombytes("RGB", (lo.width, lo.height), lo.samples)
    f = np.frombuffer(full.samples, dtype=np.uint8).reshape(full.height, full.width, 3).copy()
    H, W = f.shape[0], f.shape[1]
    k, kl = dpi / 72.0, GROUND_DPI / 72.0
    s = dpi / GROUND_DPI
    keep = np.zeros((H, W), dtype=bool)                     # text: stays at `dpi`
    for tr in page.get_texttrace():
        x0, y0, x1, y1 = tr["bbox"]
        a0, b0 = max(0, int((x0 - 1.5) * k)), max(0, int((y0 - 1.5) * k))
        a1, b1 = min(W, int((x1 + 1.5) * k) + 1), min(H, int((y1 + 1.5) * k) + 1)
        if a1 > a0 and b1 > b0:
            keep[b0:b1, a0:a1] = True
    for r in regions:
        l0, m0 = max(0, int(r.x0 * kl)), max(0, int(r.y0 * kl))
        l1, m1 = min(lo.width, int(r.x1 * kl) + 1), min(lo.height, int(r.y1 * kl) + 1)
        X0, Y0 = int(round(l0 * s)), int(round(m0 * s))
        X1, Y1 = min(W, int(round(l1 * s))), min(H, int(round(m1 * s)))
        if l1 <= l0 or m1 <= m0 or X1 <= X0 or Y1 <= Y0:
            continue
        up = np.asarray(lo.crop((l0, m0, l1, m1)).resize(
            (int(round((l1 - l0) * s)), int(round((m1 - m0) * s))), Image.BICUBIC))
        up = up[:Y1 - Y0, :X1 - X0]
        m = ~keep[Y0:Y0 + up.shape[0], X0:X0 + up.shape[1]]
        f[Y0:Y0 + up.shape[0], X0:X0 + up.shape[1]][m] = up[m]
    return fitz.Pixmap(fitz.csRGB, W, H, f.tobytes(), 0)


def _save_small(pix, path):
    """PNG, palette-quantised when that keeps it faithful (flat tints and rules), else full."""
    from PIL import Image
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    q = im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    # a page with a photograph keeps full colour: the palette posterises it
    diff = sum(abs(a - b) for a, b in zip(im.resize((64, 80)).tobytes(),
                                         q.convert("RGB").resize((64, 80)).tobytes()))
    # ...and NO pixel may move far. A ground that is all pale tints keeps its few dark strokes
    # (bracket pieces, arrow shafts put back from the print) only as a handful of pixels; median
    # cut gave them no dark palette entry and they came out pale green -- the long `-Δ->` arrows
    # of CHE11O-ch09 p013 printed as faint broken dashes (user 2026-11-19). The mean above
    # cannot see that, so the worst pixel is checked at full size.
    if diff / (64 * 80 * 3) < 2.0:
        import numpy as np
        a = np.asarray(im, dtype=np.int16)
        b = np.asarray(q.convert("RGB"), dtype=np.int16)
        if int(np.abs(a - b).max(axis=2).max()) > 48:
            diff = float("inf")
    (q if diff / (64 * 80 * 3) < 2.0 else im).save(path, optimize=True)


# -------------------------------------------------------------------------------- text ---

_GLYPHS = {}


def _glyph_maps(page):
    """{font base name: {gid: character}} from the fonts EMBEDDED in the page.

    The text layer stores what was typed, not what printed: InDesign's All Caps sets
    `chemistry` (the running head) and `Nature of Matter` (topic headings) in CAPITAL glyphs
    while the layer keeps the lower-case letters, and the page rendered from the layer printed
    them small (CHE11L-ch01, 2026-11-07). The embedded font program's own cmap says which
    character each glyph is."""
    import io
    out = {}
    doc = page.parent
    for f in page.get_fonts(full=True):
        xref, ext, base = f[0], f[1], str(f[3] or "").split("+")[-1]
        key = (id(doc), xref)
        if key not in _GLYPHS:
            gm = {}
            try:
                buf = doc.extract_font(xref)[3]
                if buf and ext in ("ttf", "otf"):
                    from fontTools.ttLib import TTFont
                    tt = TTFont(io.BytesIO(buf), lazy=True)
                    order = tt.getGlyphOrder()
                    rev = {}
                    for cp, name in (tt.getBestCmap() or {}).items():
                        rev.setdefault(name, chr(cp))
                    gm = {i: rev[n] for i, n in enumerate(order) if n in rev}
                    # a subset with no usable cmap still names its glyphs
                    if not gm:
                        from fontTools import agl
                        for i, n in enumerate(order):
                            u = agl.toUnicode(n.split(".")[0])
                            if len(u) == 1:
                                gm[i] = u
            except Exception:                                       # noqa: BLE001
                gm = {}
            _GLYPHS[key] = gm
        for gid, ch in _GLYPHS[key].items():
            out.setdefault(base, {}).setdefault(gid, ch)
    return out


_DOC_GLYPHS = {}


def _doc_glyph_maps(doc):
    """{font base name: {gid: character}} merged over EVERY page of the PDF.

    A page whose embedded subset has no usable cmap gets no map of its own, and its text layer
    can name a capital glyph by its lower-case letter: CHE11L-ch08 p021 keeps `r esonance e
    ffect` and `s olution` for Resonance Effect / Solution (Bookman-Demi gids 53, 40, 54), set in
    the HTML as lower case with a gap the capital filled (user report, 2026-11-12). The same
    font's subset on p010/p028 maps those gids to `S` / `R` -- InDesign keeps the original glyph
    ids, so the chapter-wide map is that font's own."""
    key = id(doc)
    if key not in _DOC_GLYPHS:
        merged = {}
        for pg in doc:
            for base, gm in _glyph_maps(pg).items():
                tgt = merged.setdefault(base, {})
                for gid, ch in gm.items():
                    tgt.setdefault(gid, ch)
        _DOC_GLYPHS[key] = merged
    return _DOC_GLYPHS[key]


def _runs(page):
    """[(font, size, colour, opacity, dir, [(char, x, y, bbox)])] for every visible printed run."""
    out = []
    gmaps = _glyph_maps(page)
    dmaps = _doc_glyph_maps(page.parent)
    traces = _named(page.get_texttrace())
    # FAUX-BOLD COPIES (CHE12, `lib/shadow_text`): all five copies of a script heading are
    # drawn, as printed, but only the first is selectable text. PyMuPDF hands the five copies
    # over as ONE trace (`ExpressingExpressing...`), so the test is per glyph.
    seen = {} if _SHADOW else None
    # A GLYPH THE TRACE CANNOT NAME. The text trace hands a Symbol `a` (α) with no ToUnicode
    # entry over as U+FFFD, and the page printed `�amino acid` (CHE12L-ch10 p010, ch04 p005);
    # the page's own text read (`rawdict`) names it. CHE12 only.
    raw_at = {}
    if _SHADOW and any(c[0] == 0xFFFD for tr in traces for c in tr["chars"]):
        for blk in page.get_text("rawdict")["blocks"]:
            for ln in blk.get("lines", []):
                for sp in ln["spans"]:
                    for rc in sp["chars"]:
                        raw_at[(round(rc["origin"][0], 1), round(rc["origin"][1], 1))] = rc["c"]
    # TEXT A LATER FILL PAINTS OVER prints nothing: every 2022-23 opener (CHE11O) carries the
    # running head `29STRUCTURE OF ATOM` under a white box drawn after it, and the HTML showed a
    # head the book does not print (2026-11-17). CHE11O only (`_BOOK_PRIV` is set for it).
    covers = []
    # CHE12O (2020-21) hides its opener heads the same way, but there a later white fill does NOT
    # always hide: ch06 p10's `On coupling (combing) reaction ...` and the body-page heads
    # (ch07 p8 `177 The p-Block`, ch09 p20 `263`) sit under one and still print. So there the
    # print decides: covered text is dropped only when its box holds no dark ink (opener heads
    # ch06/07/09 p1: 0 dark px; every printed case 100+; 2026-11-17).
    ink_test = bool(_LATIN_PRIV) and not _BOOK_PRIV
    if _BOOK_PRIV or ink_test:
        for d in page.get_drawings():
            # WHITE only: tinted fills drawn over text are blended in this PDF and the text
            # still prints through them (ch02 p004 `q = ne`, ch04 p024 `sp2-s`)
            if (d.get("fill") is not None and min(d["fill"]) > 0.98
                    and (d.get("fill_opacity") or 1) > 0.99 and "f" in (d.get("type") or "")):
                covers.append((d.get("seqno") or 0, d["rect"]))
    hidden = _hidden(page) if _HINDI else ()
    for ti, tr in enumerate(traces):
        if tr.get("type") == 3 or (tr.get("opacity") or 1) <= 0.01:
            continue                                      # invisible text prints nothing
        if covers:
            tb = tr["bbox"]
            if any(sq > (tr.get("seqno") or 0) and r.x0 <= tb[0] + 0.5 and r.y0 <= tb[1] + 0.5
                   and r.x1 >= tb[2] - 0.5 and r.y1 >= tb[3] - 0.5 for sq, r in covers):
                if not ink_test or not _has_ink(page, tb):
                    continue                              # painted over in the print
        if _is_piece_run(tr):
            continue                                      # in the ground (`_PIECES`)
        if _HINDI and _ground_font(tr["font"]):
            continue                                      # Chanakya: `_hindi_runs` below
        base = str(tr["font"]).split("+")[-1]
        gm = gmaps.get(base) or dmaps.get(base) or {}
        chars = []
        for k, c in enumerate(tr["chars"]):
            ch = chr(c[0]) if c[0] > 0 else ""
            if not ch:
                continue
            if hidden and (round(c[2][0], 1), round(c[2][1], 1)) in hidden:
                continue                                  # under later art (`_hidden`)
            if _HINDI and _hindi_ink(c, tr["font"]):
                continue                                  # printed in the ground (`_hindi_ink`)
            if "Bookman" in str(tr["font"]) and c[1] in _BOOKMAN_GID and (
                    c[0] in (0xF103, 0xF106, 0xFFFD)):
                ch = _BOOKMAN_GID[c[1]]
            if ch == "�" and raw_at:
                r_ = raw_at.get((round(c[2][0], 1), round(c[2][1], 1)))
                if r_ and r_ != "�":
                    ch = r_
            if ch == "�" and c[1] == 0:
                # GLYPH 0 is `.notdef`: it prints nothing. CHE11O ch04 p008's Fig. 4.2 labels
                # (`r = 99 pm`, `198 pm`, `r = 180 pm`, `360 pm`) set their spaces with it, and
                # the HTML drew a black diamond over each label (user 2026-11-19). The only six
                # such glyphs in the 48 print-rendered chemistry chapters; a space keeps the copy.
                ch = " "
            if _decode(ch, tr["font"]) in _PIECES:
                continue                          # a bracket piece: printed in the ground
            # the glyph's own letter when only its CASE differs (All Caps, small caps)
            g = gm.get(c[1])
            if g and g != ch and g.lower() == ch.lower():
                ch = g
            x, y, bb = c[2][0], c[2][1], c[3]
            if (_SHADOW and len(ch) == 1 and ord(ch) in _BAR_CODES and base.startswith("Symbol")
                    and _decode(ch, tr["font"]) == "|"):
                dx = (_BAR_CODES[ord(ch)] - _BAR_STEM) * tr["size"]
                x, bb = x + dx, (bb[0] + dx, bb[1], bb[2] + dx, bb[3])
            # A LIGATURE is one glyph for two letters: `fi` (gid 192) carries `f`, and the `i`
            # follows with no glyph of its own (gid -1) -- printed at the ligature's own x it
            # overstruck the f and left a gap (`def nitions`). The pair shares the glyph's width.
            if c[1] == -1 and chars and chars[-1][0].strip():
                pch, px, py, pbb = chars[-1]
                w = max(pbb[2] - pbb[0], 0.0)
                chars[-1] = (pch, px, py, (pbb[0], pbb[1], pbb[0] + 0.5 * w, pbb[3]))
                x, y, bb = pbb[0] + 0.5 * w, py, (pbb[0] + 0.5 * w, pbb[1], pbb[2], pbb[3])
            chars.append((_decode(ch, tr["font"]), x, y, bb))
        if chars and seen is not None:
            from lib import shadow_text
            # a display face's white-over-dark copy sits 1.5-3pt off (the opener title)
            main, copies = shadow_text.split_copies(
                chars, tr["font"], tr["size"], seen,
                tol=shadow_text.LINE_TOL if _ground_font(tr["font"]) else shadow_text.TOL)
            for part, is_copy in ((main, False), (copies, True)):
                if part:
                    out.append((tr["font"], tr["size"], tr.get("color"), tr.get("opacity") or 1,
                                tr.get("dir") or (1, 0), part, is_copy))
        elif chars and _HINDI:
            chars, faux = _merge_overprint(chars)
            # a run set under a SLANTED text matrix prints italic (`Rh` in the bold-italic
            # heading `15.1.3.2 Rh समूह`, p004; lib/hindi_layer._sheared_origins)
            slant = any(abs(c[2][0] - x) < 0.5 and abs(c[2][1] - y) < 0.5
                        for c in tr["chars"] for x, y in _sheared(page))
            for sz, part in _script_punct(page, tr, chars):
                out.append((tr["font"] + ("-FauxBold" if faux else "")
                            + ("-Oblique" if slant else ""),
                            sz, tr.get("color"), tr.get("opacity") or 1,
                            tr.get("dir") or (1, 0), part, False))
        elif chars:
            out.append((tr["font"], tr["size"], tr.get("color"), tr.get("opacity") or 1,
                        tr.get("dir") or (1, 0), chars, False))
    if _HINDI:
        out.extend(_hindi_runs(page))
    return out


def _sheared(page):
    try:
        from lib import hindi_layer
        return hindi_layer._sheared_origins(page) or []
    except Exception:                                       # noqa: BLE001
        return []


_BASELINES = {}
_SCRIPT_PUNCT = set(",;.: ")


def _baselines(page):
    """({baseline y: glyphs on it}, {baseline y: Counter(size of its Latin runs)},
    {baseline y: [glyph x0, x1]}) for the page's horizontal text (`_script_punct`)."""
    import collections
    key = (id(page.parent), page.parent.name, page.number)
    if key not in _BASELINES:
        ys, sizes = collections.Counter(), collections.defaultdict(collections.Counter)
        xs = collections.defaultdict(list)
        try:
            for tr in page.get_texttrace():
                d = tr.get("dir") or (1, 0)
                if abs(d[1]) > 1e-3 or d[0] <= 0:
                    continue
                for c in tr["chars"]:
                    if c[0] > 0 and chr(c[0]).strip():
                        y = round(c[2][1], 2)
                        ys[y] += 1
                        xs[y].append((c[3][0], c[3][2]))
                        if not _ground_font(tr["font"]):
                            sizes[y][round(tr["size"], 2)] += 1
        except Exception:                                   # noqa: BLE001
            pass
        _BASELINES[key] = (ys, sizes, xs)
    return _BASELINES[key]


def _script_punct(page, tr, chars):
    """[(size, chars)]: a live Latin run with its SCRIPT PUNCTUATION put back on the line.

    The Hindi books set the comma and space after a superscript or subscript inside the
    script itself: BIO11H-ch15 p002 `जैसे Na+, Ca++, Mg++,HCO3,Cl– इत्यादि` raises `+, ` and
    `++, ` 3.1pt and sets `,Cl` from 4.1pt below the line, so the HTML drew its commas raised
    and lowered (user 2026-12-10). A comma, semicolon, full stop, colon or space whose
    baseline is off its run's own baseline (or, in a run set wholly off the line, off the
    line's baseline) by a fifth of the size or more goes onto that baseline, at the line's
    Latin size when its run is reduced; the `+`, `++`, `3` and `–` stay where printed."""
    import collections
    size = tr["size"]
    d = tr.get("dir") or (1, 0)
    if (abs(d[1]) > 1e-3 or d[0] <= 0 or not any(c[0] in _SCRIPT_PUNCT for c in chars)
            or not any(c[0].strip() for c in chars)):        # (a bare space run sets nothing)
        return [(size, chars)]
    own = collections.Counter(round(c[2], 2) for c in chars
                              if c[0].strip() and c[0] not in _SCRIPT_PUNCT)
    ys, sizes, xs = _baselines(page)
    rx0 = min(c[3][0] for c in chars)
    rx1 = max(c[3][2] for c in chars)
    tol = 0.2 * size
    moved, keep = [], []
    for c in chars:
        y = c[2]
        tgt = None
        if c[0] in _SCRIPT_PUNCT:
            base = own.most_common(1)[0][0] if own else None
            if base is not None and abs(base - y) >= tol and abs(base - y) <= 0.6 * size:
                tgt = base                               # off its own run's baseline
            elif base is None or abs(base - y) < tol:
                near = [(n, yy) for yy, n in ys.items() if abs(yy - y) <= 0.6 * size]
                line = max(near)[1] if near else None
                # ...and the run is part of that line: a glyph on it ends or starts at its edge
                if line is not None and abs(line - y) >= tol and (
                        base is None or abs(base - line) >= tol) and any(
                        abs(a - rx1) <= size or abs(b - rx0) <= size for a, b in xs[line]):
                    tgt = line                           # the whole run is off the line
        if tgt is None:
            keep.append(c)
            continue
        dy = tgt - y
        bb = c[3]
        moved.append((c[0], c[1], tgt, (bb[0], bb[1] + dy, bb[2], bb[3] + dy)))
    if not moved:
        return [(size, chars)]
    out = []
    body = collections.Counter()
    for c in moved:
        body.update(sizes.get(round(c[2], 2)) or {})
    bsize = body.most_common(1)[0][0] if body else size
    if bsize > size + 0.1:
        if keep:
            out.append((size, keep))
        out.append((bsize, moved))
    else:
        out.append((size, sorted(keep + moved, key=lambda c: c[1])))
    return out


_HIDDEN = {}


def _hidden(page):
    """{(x, y) origin} of the glyphs the print HIDES under later art (`_HINDI` books).

    The Hindi opener (BIO11H-ch15 p001) keeps its running head `शरीर द्रव तथा परिसंचरण` and
    folio `193` in the text layer under the opener picture, drawn after them; set as text the
    folio printed in bold over the picture, where the book shows none. A glyph is a candidate
    when a fill drawn LATER (`get_bboxlog`, whose index is the trace's `seqno`) covers its box;
    it is hidden when taking it out of a copy of the page changes no pixel of its box."""
    import fitz
    key = (id(page.parent), page.parent.name, page.number)
    if key in _HIDDEN:
        return _HIDDEN[key]
    out = set()
    try:
        log = page.get_bboxlog()
        traces = page.get_texttrace()
        fills = [(i, fitz.Rect(b)) for i, (kind, b) in enumerate(log)
                 if kind in ("fill-image", "fill-path", "fill-shade")]
        cand = []
        for tr in traces:
            sq = tr.get("seqno") or 0
            later = [r for i, r in fills if i > sq]
            if not later:
                continue
            for c in tr["chars"]:
                if c[0] <= 0 or not chr(c[0]).strip():
                    continue
                b = fitz.Rect(c[3])
                if any(r.x0 <= b.x0 + 0.5 and r.y0 <= b.y0 + 0.5 and r.x1 >= b.x1 - 0.5
                       and r.y1 >= b.y1 - 0.5 for r in later):
                    cand.append(((round(c[2][0], 1), round(c[2][1], 1)), b))
        if cand:
            one = fitz.open()
            one.insert_pdf(page.parent, from_page=page.number, to_page=page.number)
            pg = one[0]
            clip = fitz.Rect(cand[0][1])
            for _, b in cand:
                clip |= b
            dpi = 144
            before = pg.get_pixmap(dpi=dpi, clip=clip, alpha=False)
            for _, b in cand:
                cx, cy = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2
                pg.add_redact_annot(fitz.Rect(cx - 0.05, cy - 0.05, cx + 0.05, cy + 0.05),
                                    fill=False)
            pg.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                                graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                                text=fitz.PDF_REDACT_TEXT_REMOVE)
            after = pg.get_pixmap(dpi=dpi, clip=clip, alpha=False)
            k = dpi / 72.0
            n = before.n
            for o, b in cand:
                X0, Y0 = int((b.x0 - clip.x0) * k), int((b.y0 - clip.y0) * k)
                X1, Y1 = int((b.x1 - clip.x0) * k) + 1, int((b.y1 - clip.y0) * k) + 1
                X1, Y1 = min(X1, before.width), min(Y1, before.height)
                same = True
                for y in range(max(0, Y0), Y1):
                    i0 = (y * before.width + max(0, X0)) * n
                    i1 = (y * before.width + X1) * n
                    if any(abs(p - q) > 40 for p, q in zip(before.samples[i0:i1],
                                                            after.samples[i0:i1])):
                        same = False
                        break
                if same:
                    out.add(o)
    except Exception:                                       # noqa: BLE001
        out = set()
    _HIDDEN[key] = out
    return out


def _merge_overprint(chars):
    """A run printed as OVERLAID COPIES (faux bold) as one bold run (`_HINDI` books only).

    BIO11H-ch15 p008 sets its folio `200` five times in plain Bookman, each copy 0.15pt off
    (the other folios are Bookman-Demi); set as text, `200200200200200` printed light and low.
    A glyph repeated within 0.5pt of the same character is a copy: the copy nearest the group's
    centre is kept, and the run is flagged bold. Returns (chars, was_overprinted)."""
    groups = []
    for c in chars:
        if c[0].strip():
            for g in groups:
                if g[0][0] == c[0] and abs(g[0][1] - c[1]) <= 0.5 and abs(g[0][2] - c[2]) <= 0.5:
                    g.append(c)
                    break
            else:
                groups.append([c])
        else:
            groups.append([c])
    if all(len(g) == 1 for g in groups):
        return chars, False
    out = []
    for g in groups:
        mx = sum(c[1] for c in g) / len(g)
        my = sum(c[2] for c in g) / len(g)
        out.append(min(g, key=lambda c: (c[1] - mx) ** 2 + (c[2] - my) ** 2))
    return sorted(out, key=lambda c: c[1]), True


def _hindi_runs(page):
    """The page's printed Chanakya runs as Unicode Devanagari, in `_runs`' tuple form.

    One run per printed span (a line's piece in one face): its text is the span converted by
    lib/hindi_layer (runs of a line rebalanced first, so a sign split off into the next run
    comes back to its letter), its box from the span's own inked glyphs in the ORIGINAL layer
    (edge spaces left out). The converted text has no per-glyph positions -- the Chanakya keys
    are not the Unicode letters one for one -- so each WORD is placed at its own printed extent
    (the original keys' positions; a word space runs to the next word) and its characters are
    spread evenly inside it. Fitting a whole line to one box let a word drift by up to a word
    mid-line (the substitute face's widths are not Chanakya's). When a run's converted words do
    not pair one for one with its printed words, the run is spread evenly as a whole.
    `_hindi_text` sets each run as one element with a fitted piece per word."""
    import copy
    import math
    from lib import chanakya, hindi_layer
    raw = hindi_layer._orig(page, "rawdict")
    conv = hindi_layer.convert_dict(copy.deepcopy(raw), raw=True)
    hidden = _hidden(page)
    out = []
    for rb, cb in zip(raw.get("blocks", []), conv.get("blocks", [])):
        for rl, cl in zip(rb.get("lines", []), cb.get("lines", [])):
            d = tuple(rl.get("dir") or (1, 0))
            n = math.hypot(d[0], d[1]) or 1.0
            ux, uy = d[0] / n, d[1] / n
            for rs, cs in zip(rl.get("spans", []), cl.get("spans", [])):
                if not chanakya.is_chanakya(rs.get("font")):
                    continue
                if rs.get("alpha", 255) == 0:
                    continue                              # invisible text prints nothing
                text = "".join(c["c"] for c in cs.get("chars", [])).strip()
                inked = [c for c in rs.get("chars", []) if c["c"].strip()]
                if not text or not inked:
                    continue
                if hidden and all((round(c["origin"][0], 1), round(c["origin"][1], 1)) in hidden
                                  for c in inked):
                    continue                              # under later art (`_hidden`)
                ox, oy = inked[0]["origin"]
                # extent ALONG the line (a turned run measures down/up the page)
                ends = [(px - ox) * ux + (py - oy) * uy for c in inked
                        for px in (c["bbox"][0], c["bbox"][2]) for py in (c["bbox"][1], c["bbox"][3])]
                a0, a1 = min(ends), max(ends)
                if abs(uy) < 1e-3 and ux > 0:
                    a0 = min(c["bbox"][0] for c in inked) - ox
                    a1 = max(c["bbox"][2] for c in inked) - ox
                y0 = min(c["bbox"][1] for c in inked)
                y1 = max(c["bbox"][3] for c in inked)
                chars = (_word_chars(text, rs.get("chars", []), oy)
                         if abs(uy) < 1e-3 and ux > 0 else None)
                w = (a1 - a0) / len(text)
                for i, ch in enumerate(text if chars is None else ""):
                    if i == 0:
                        chars = []
                    s0, s1 = a0 + i * w, a0 + (i + 1) * w
                    x, y = ox + s0 * ux, oy + s0 * uy
                    chars.append((ch, x, y, (x, y0, ox + s1 * ux, y1) if abs(uy) < 1e-3
                                  else (min(x, ox + s1 * ux), min(y, oy + s1 * uy),
                                        max(x, ox + s1 * ux), max(y, oy + s1 * uy))))
                col = rs.get("color")
                op = (rs.get("alpha", 255) or 255) / 255.0
                out.append((_hindi_font(page, rs), rs.get("size") or 10.0, col, op, d, chars,
                            False))
    return out


def _hindi_font(page, span):
    """The span's font name with its PRINTED weight and slant spelled out, for `_face`.

    PyMuPDF cuts a span's font name to 24 characters: `Walkman-Chanakya905NormalItalic` reads
    `Walkman-Chanakya905Norma` and `...905BoldItalic` reads `...905BoldI`, so the name lost the
    italic and the overlay of `इरिथ्रोब्लास्टोसिस फिटैलिस` and `क्या आप जानते हैं ऐसा क्यों होता
    है?` (BIO11H-ch15 p004) was upright. The span flags keep it (italic 2, bold 16), and a run
    set under a slanted text matrix prints italic too (lib/hindi_layer._sheared_origins)."""
    f = str(span.get("font") or "")
    fl = span.get("flags", 0) or 0
    o = span.get("origin")
    slant = bool(o) and any(abs(o[0] - x) < 0.5 and abs(o[1] - y) < 0.5
                            for x, y in _sheared(page))
    if (fl & 16) and not re.search(r"Bold|Demi|Heavy|Black", f):
        f += "-Bold"
    if ((fl & 2) or slant) and not re.search(r"Ital|Oblique", f):
        f += "-Italic"
    return f


def _word_chars(text, keys, oy):
    """(char, x, y, bbox) for a horizontal Chanakya run, word by word at the printed words'
    extents (`keys`: the run's original glyphs in order, its spaces splitting the words); None
    when the converted and printed words do not pair."""
    words = text.split()
    printed, cur = [], []
    for c in keys:
        if c["c"].strip():
            cur.append(c)
        elif cur:
            printed.append(cur)
            cur = []
    if cur:
        printed.append(cur)
    if len(printed) != len(words) or not words:
        return None
    inked = [c for pw in printed for c in pw]
    y0 = min(c["bbox"][1] for c in inked)
    y1 = max(c["bbox"][3] for c in inked)
    out = []
    for i, (wd, pw) in enumerate(zip(words, printed)):
        x0, x1 = pw[0]["bbox"][0], max(c["bbox"][2] for c in pw)
        step = (x1 - x0) / len(wd)
        for j, ch in enumerate(wd):
            out.append((ch, x0 + j * step, oy, (x0 + j * step, y0, x0 + (j + 1) * step, y1)))
        if i + 1 < len(words):
            nx = printed[i + 1][0]["bbox"][0]
            out.append((" ", x1, oy, (x1, y0, max(nx, x1), y1)))
    return out


_SHADOW = False
_GROUND_FONTS = ()
# Symbol's raw Latin-1 codes (`µ` B5 = ∝, `®` = →, `¢` = ′, `ç`/`ú` = |) are decoded only for the
# Reprint 2026-27 Bullzip print, which has no ToUnicode for them. The 2020-21 CHE12O PDFs map
# every Symbol glyph to real Unicode (`∝` x8, `→` x502, `′`, `•`; none of ®/¢/¾/ç/ú/·), and their
# Symbol `µ` IS the micro sign (`µg mL` ch02 p3, `1µg` ch04 p27, magneton `µB` ch01 p29, `µ =`
# ch08 p14) -- decoding it as B5 would print `∝g`. Checked 2026-11-17.
_LATIN1_SYM = False


def _set_book(doc):
    """Book switches read from the design: faux-bold copies and display faces (CHE12)."""
    global _SHADOW, _GROUND_FONTS, _BOOK_PRIV, _LATIN1_SYM, _LATIN_PRIV, _CH_GLYPHS
    global _HINDI, _GROUND_DPI
    from lib import shadow_text
    import book_design
    bid = doc.get("book_id") or ""
    _SHADOW = shadow_text.enabled(bid)
    _LATIN1_SYM = _SHADOW and bid.startswith("CHE12L")
    _BOOK_PRIV = _BOOK_GLYPHS.get(bid, {})
    _CH_GLYPHS = chapter_glyphs(bid, (doc.get("chapter") or {}).get("number"))
    _LATIN_PRIV = _BOOK_LATIN.get(bid.split("-")[0], {})
    try:
        design = book_design.design_for(bid)
    except Exception:
        design = None
    try:
        _GROUND_FONTS = tuple(getattr(design, "ground_fonts", ()) or ())
    except Exception:
        _GROUND_FONTS = ()
    # HINDI (a ground font that is BODY text): Walkman-Chanakya in `ground_fonts`, or the
    # design's own `ground_text` switch; the text ground's resolution from `ground_dpi`
    from lib import chanakya
    _HINDI = (any(chanakya.is_chanakya(f) for f in _GROUND_FONTS)
              or bool(getattr(design, "ground_text", False)))
    _GROUND_DPI = (int(getattr(design, "ground_dpi", 0) or 0)
                   or (GROUND_DPI_TEXT if _HINDI else GROUND_DPI))


_HINDI = False
_GROUND_DPI = GROUND_DPI
# stroke width (em) that brings regular NcertBody to the ink of the print's synthetic
# `Bookman,Bold` (`_svg_text`): 0.02 em inked 0.93-0.97x, 0.03 em 1.02-1.06x
_FAUX_BOLD_STROKE = 0.025
# ...and for an overprinted Symbol glyph drawn in Cambria Math (`_svg_text`)
_OVERPRINT_STROKE = 0.06


def _ground_font(font):
    """A DISPLAY FACE no substitute can stand in for (CHE12's BallroomTango script heads, the
    Crazy1 title, the 110pt Garamond numeral): set as plain serif, `Example 1.3` printed as
    `Exaple 13` in a heavy sans and the white-on-dark title went hollow (CHE12L-ch01,
    2026-11-12). Its ink stays in the ground; the text over it is transparent but selectable."""
    f = str(font).split("+")[-1]
    if _HINDI and "Chanakya" in f:
        return True         # every Walkman-Chanakya905 cut: Norma(l), Bold, BoldI(talic), Italic
    return bool(_GROUND_FONTS) and f.startswith(_GROUND_FONTS)


def _segments(chars, size):
    """Split a run where the print jumps (a tab, a column gap): each piece keeps its glyphs."""
    segs, cur, prev = [], [], None
    for ch, x, y, bb in chars:
        jump = prev is not None and (x - prev[3][2] > 1.2 * size or abs(y - prev[2]) > 0.3 * size)
        if ch == "\t" or jump:
            if cur:
                segs.append(cur)
            cur = []
            if ch == "\t":
                prev = None
                continue
        # A WORD GAP WITH NO SPACE IN IT. CHE11L-ch04's PDF (kech104, its maps rebuilt) sets the
        # words of a line apart by position alone, with no space glyph: the page looked right
        # but its text read `forexample`, `agroupofatomsisfoundtoexist...` when selected, copied
        # or searched. A gap of a fifth of the size between two inked glyphs gets an (invisible)
        # space at the end of the first. A PDF that prints its spaces has no such gap.
        if (cur and ch.strip() and cur[-1][0].strip()
                and x - cur[-1][3][2] > 0.2 * size):
            pb = cur[-1][3]
            cur.append((" ", pb[2], cur[-1][2], (pb[2], pb[1], pb[2], pb[3])))
        cur.append((ch, x, y, bb))
        prev = (ch, x, y, bb)
    if cur:
        segs.append(cur)
    # no piece that is only spaces; edge spaces carry no ink
    out = []
    for s in segs:
        while s and not s[0][0].strip():
            s = s[1:]
        while s and not s[-1][0].strip():
            s = s[:-1]
        if s:
            out.append(s)
    return out


def _turned_segments(chars, size, d):
    """`_segments` for a run set along direction `d` (a sideways caption or side strip).

    `_segments` reads positions as left-to-right text: on Fig. 3.1's sideways caption (CHE11L /
    CHE11O ch03 p004, 2026-11-17) every glyph moves along y, so each counted as a jump and the
    caption was cut into 1-2 letter pieces, each fitted by a horizontal measure -- it printed as
    `Fig. 3.1 Mendelé ev Pern dc Tabl publ hed earl r`. Here positions are measured ALONG the
    run: a piece breaks only at a gap of 1.2 x size, and returns with its length along `d`.
    Returns [(chars, length)]."""
    import math
    n = math.hypot(d[0], d[1]) or 1.0
    ux, uy = d[0] / n, d[1] / n
    if not chars:
        return []
    ox, oy = chars[0][1], chars[0][2]
    along = lambda x, y: (x - ox) * ux + (y - oy) * uy

    def span(c):
        b = c[3]
        vals = [along(px, py) for px in (b[0], b[2]) for py in (b[1], b[3])]
        return min(vals), max(vals)

    across = lambda x, y: -(x - ox) * uy + (y - oy) * ux
    segs, cur, end, row, prev_a = [], [], None, None, None
    for c in chars:
        a0 = along(c[1], c[2])
        r0 = across(c[1], c[2])
        # a NEW LINE of the same run breaks too: Fig. 3.3's three-line sideways caption is one
        # run (CHE11O ch03 p010), and fitted as one piece it printed as a hair-thin single line
        newline = row is not None and (abs(r0 - row) > 0.5 * size
                                       or (end is not None and a0 < end - 2.0 * size))
        # ...and a jump between ORIGINS: a turned glyph's box overstates its run along the line,
        # so `Ts` + `Og` (two boxes of Fig. 3.3's p-block, one run, 18.6pt apart at 9.3pt) read
        # as one piece and were pulled together
        jump = prev_a is not None and a0 - prev_a > 1.6 * size
        row, prev_a = r0, a0
        # (a word space in a turned caption is ~0.3 x size; `s` -> `O` above is 1.18 x size,
        # so the turned-run gap limit is 0.8 x size, not the 1.2 of `_segments`)
        if c[0] == "\t" or newline or jump or (end is not None and a0 - end > 0.8 * size):
            if cur:
                segs.append(cur)
            cur, end = [], None
            if c[0] == "\t":
                continue
        if cur and c[0].strip() and cur[-1][0].strip() and end is not None and a0 - end > 0.2 * size:
            cur.append((" ",) + tuple(cur[-1][1:]))
        cur.append(c)
        end = max(end if end is not None else a0, span(c)[1])
    if cur:
        segs.append(cur)
    out = []
    for s in segs:
        while s and not s[0][0].strip():
            s = s[1:]
        while s and not s[-1][0].strip():
            s = s[:-1]
        if s:
            first = along(s[0][1], s[0][2])
            out.append((s, max(span(c)[1] for c in s if c[0].strip()) - first))
    return out


def _svg_text(page):
    import math
    parts = []
    ext = {}            # `_HINDI`: part index -> (x0, x1, y, size) of a left-to-right run
    for font, size, col, op, d, chars, shadow in _runs(page):
        if _HINDI and _ground_font(font):
            if abs(d[1]) < 1e-3 and d[0] > 0:
                ext[len(parts)] = (chars[0][1], chars[-1][3][2], chars[0][2], size)
            parts.append(_hindi_text(font, size, d, chars))
            continue
        fam, wt, st = _face(font)
        # SYNTHETIC BOLD BOOKMAN (`_HINDI` books). `Bookman,Bold` is plain Bookman emboldened
        # by the setter, much lighter than Bookman-Demi; set at weight 700 like Demi, the folios
        # 194/196 and the bold/italic `Rh` of BIO11H-ch15 p002/p004 inked 1.22-1.31x the print
        # (Demi measures 1.00). The regular face with a thin stroke of its own colour, drawn
        # under the fill, inks 0.98-1.03x (200 dpi, 2026-12-10).
        # An OVERPRINTED glyph in a face with no bold cut (`_merge_overprint`'s `-FauxBold`,
        # Symbol -> Cambria Math) gets a stroke too: ch19 p008's `α`, printed five times over,
        # drew regular at weight 700; 0.06 em inks 0.97x the print (0.025 em: 0.71x; 300 dpi,
        # 2026-12-10).
        faux = ""
        over = "-FauxBold" in str(font) and fam.startswith("'Cambria Math'")
        if _HINDI and wt == 700 and (
                re.match(r"Bookman,Bold", str(font).split("+")[-1]) or over):
            wt = 400
            sw = (_OVERPRINT_STROKE if over else _FAUX_BOLD_STROKE) * size
            faux = (f' stroke="{_hex(col)}" stroke-width="{sw:.3f}"'
                    ' stroke-linejoin="round" paint-order="stroke" data-weight="bold"'
                    + (f' stroke-opacity="{op:.2f}"' if op < 0.999 else ""))
        attrs = ((' aria-hidden="true" style="user-select:none"' if shadow else "")[1:]
                 + (" " if shadow else "")
                 + ('fill-opacity="0" ' if _ground_font(font) else "")
                 + f'font-size="{size:.2f}" fill="{_hex(col)}"'
                 + (f' fill-opacity="{op:.2f}"' if op < 0.999 and not _ground_font(font) else "")
                 + f' font-family="{_html.escape(fam, quote=True)}"'
                 + (f' font-weight="{wt}"' if wt != 400 else "")
                 + (f' font-style="{st}"' if st != "normal" else "")
                 + faux)
        horiz = abs(d[1]) < 1e-3 and d[0] > 0
        if horiz and _SHADOW and str(font).split("+")[-1].startswith("Symbol"):
            lo, hi, tail = _SHAFT
            for c in chars:
                if c[0] == "─":
                    x0, x1 = c[1], max(c[3][2], c[1]) + tail * size
                    parts.append(f'<rect x="{x0:.2f}" y="{c[2] - hi * size:.2f}" '
                                 f'width="{x1 - x0:.2f}" height="{(hi - lo) * size:.2f}" '
                                 f'fill="{_hex(col)}"/>')
            chars = [c for c in chars if c[0] != "─"]
        if horiz:
            for seg in _segments(chars, size):
                txt = "".join(c[0] for c in seg)
                xs = " ".join(f"{c[1]:.2f}" for c in seg)
                if _HINDI and not shadow:
                    ext[len(parts)] = (seg[0][1], max(c[3][2] for c in seg), seg[0][2], size)
                parts.append(f'<text x="{xs}" y="{seg[0][2]:.2f}" {attrs}>'
                             f'{_html.escape(txt, quote=False)}</text>')
        else:
            for seg, length in _turned_segments(chars, size, d):
                txt = "".join(c[0] for c in seg)
                # turned text (side strips): from its first glyph, along its own direction
                ang = math.degrees(math.atan2(d[1], d[0]))
                x0, y0 = seg[0][1], seg[0][2]
                nd = math.hypot(d[0], d[1]) or 1.0
                ux, uy = d[0] / nd, d[1] / nd
                if abs(ux) > 0.05 and abs(uy) > 0.05:
                    # A SLANTED LABEL (neither across nor down the page): every glyph at its own
                    # printed origin, measured along the run. Its box is axis-aligned, so on a
                    # 45-degree run it overstates the run's length, and the fitted text was
                    # stretched a fifth too long -- CHE11O ch04 Fig. 4.2's `198 pm`, `r = 180 pm`
                    # and `360 pm` ran onto the dimension lines (user 2026-11-19).
                    xs = " ".join(f"{x0 + (c[1] - x0) * ux + (c[2] - y0) * uy:.2f}" for c in seg)
                    parts.append(f'<text x="{xs}" y="{y0:.2f}" transform="rotate({ang:.2f} '
                                 f'{x0:.2f} {y0:.2f})" {attrs}>'
                                 f'{_html.escape(txt, quote=False)}</text>')
                    continue
                fit = (f' textLength="{length:.2f}" lengthAdjust="spacingAndGlyphs"'
                       if len(seg) > 1 and length > 1 else "")
                parts.append(f'<text x="{x0:.2f}" y="{y0:.2f}" transform="rotate({ang:.2f} '
                             f'{x0:.2f} {y0:.2f})"{fit} {attrs}>'
                             f'{_html.escape(txt, quote=False)}</text>')
    if _HINDI:
        parts = _word_gaps(page, parts, ext)
    return "".join(parts)


def _hindi_text(font, size, d, chars):
    """One printed Chanakya run as ONE transparent, selectable element of its Unicode text (the
    ink is the ground's: `_text_ground`). A horizontal run is set word by word: one fitted
    `<tspan>` per word at the word's printed x (`_hindi_runs`), its space running to the next
    word, so a selection or a find lands on the printed word and the run copies as one text."""
    import math
    txt = "".join(c[0] for c in chars)
    x0, y0 = chars[0][1], chars[0][2]
    nd = math.hypot(d[0], d[1]) or 1.0
    ux, uy = d[0] / nd, d[1] / nd
    if abs(uy) < 1e-3:
        length = chars[-1][3][2] - x0
    else:
        b = chars[-1][3]
        length = max((px - x0) * ux + (py - y0) * uy for px in (b[0], b[2]) for py in (b[1], b[3]))
    _, wt, st = _face(font)              # weight + slant from the flags (`_hindi_font`)
    head = (f' fill-opacity="0" font-size="{size:.2f}" fill="#000000"'
            f' font-family="{_html.escape(HINDI_FACE, quote=True)}"'
            + (f' font-weight="{wt}"' if wt != 400 else "")
            + (f' font-style="{st}"' if st != "normal" else ""))
    if abs(uy) < 1e-3 and ux > 0 and " " in txt:
        words, cur = [], []
        for c in chars:
            if c[0] == " " and cur and cur[-1][0] != " ":
                cur.append(c)
                words.append(cur)
                cur = []
            elif c[0] != " ":
                cur.append(c)
        if cur:
            words.append(cur)
        spans = []
        for i, w in enumerate(words):
            wx = w[0][1]
            end = words[i + 1][0][1] if i + 1 < len(words) else w[-1][3][2]
            wl = end - wx
            fit = (f' textLength="{wl:.2f}" lengthAdjust="spacingAndGlyphs"' if wl > 0.5 else "")
            spans.append(f'<tspan x="{wx:.2f}"{fit}>'
                         f'{_html.escape("".join(c[0] for c in w), quote=False)}</tspan>')
        return f'<text lang="hi" x="{x0:.2f}" y="{y0:.2f}"{head}>' + "".join(spans) + "</text>"
    turn = ""
    if not (abs(uy) < 1e-3 and ux > 0):
        turn = (f' transform="rotate({math.degrees(math.atan2(uy, ux)):.2f} '
                f'{x0:.2f} {y0:.2f})"')
    fit = (f' textLength="{length:.2f}" lengthAdjust="spacingAndGlyphs"' if length > 0.5 else "")
    return (f'<text lang="hi" x="{x0:.2f}" y="{y0:.2f}"{turn}{fit}{head}>'
            f'{_html.escape(txt, quote=False)}</text>')


_POS = re.compile(r'<(?:text|rect)\b[^>]*?\sx="(-?[\d.]+)[^"]*"\s+y="(-?[\d.]+)"'
                  r'(?:[^>]*?font-size="([\d.]+)")?')


def _reading_order(page, parts, keys=False):
    """The page's elements in READING order (Hindi pages): line by line as the layer's lines
    run, left to right within a line. A Hindi page's runs come from two sources (Latin from
    the text trace, Hindi from the converted layer), and in source order a sentence like
    `में अनेक खनिज आयन जैसे Na+, Ca++` was selected and copied as its Hindi, then its Latin."""
    lines = []
    for blk in page.get_text("dict").get("blocks", []):
        for ln in blk.get("lines", []):
            lines.append(tuple(ln["bbox"]))
    keyed = []
    for i, s in enumerate(parts):
        m = _POS.match(s)
        if not m:
            keyed.append(((len(lines) + 1, 0.0, 0.0), i, s))
            continue
        x, y, fs = float(m.group(1)), float(m.group(2)), float(m.group(3) or 10.0)
        px, py = x + 0.5, y - 0.3 * fs
        k = next((j for j, (a, b, c, e) in enumerate(lines)
                  if a - 0.5 <= px <= c + 0.5 and b - 0.5 <= py <= e + 0.5), None)
        keyed.append(((k, x, 0.0) if k is not None else (len(lines), y, x), i, s))
    keyed.sort(key=lambda t: (t[0], t[1]))
    if keys:
        return keyed
    return [s for _, _, s in keyed]


_TSPAN_LAST = re.compile(r'<tspan x="(-?[\d.]+)"(?: textLength="([\d.]+)")?([^>]*)>([^<]*)</tspan>'
                         r'</text>$')
_TEXT_FIT = re.compile(r'^(<text\b[^>]*?\sx="(-?[\d.]+)"[^>]*?) textLength="([\d.]+)"')


def _word_gaps(page, parts, ext):
    """`_reading_order`, with the WORD GAP between two runs kept as a space (Hindi pages).

    The overlay is one element per printed run, and a run carries no edge space, so where the
    print changes face mid-sentence (bold, Latin, a new PDF span) or wraps a line, the page's
    text read the two words as one: p007 `जिसे नोडल ऊतक कहते` copied as `जिसेनोडल ऊतककहते`,
    `बंडल (AV` as `बंडल(AV` (BIO11H-ch15, 2026-12-10). A run followed on its line by a run
    that starts a word gap later (a fifth of the smaller size, at least 1.5pt), or followed
    by the next line (unless it ends in a hyphen), ends in a space: inside its last fitted
    word, which then runs to the next run (or a quarter size on); `xml:space` keeps it."""
    keyed = _reading_order(page, parts, keys=True)
    out = [s for _, _, s in keyed]
    for n in range(len(keyed) - 1):
        (ka, ia, sa), (kb, ib, _sb) = keyed[n], keyed[n + 1]
        if ia not in ext or not sa.endswith("</text>"):
            continue
        ax0, ax1, ay, asz = ext[ia]
        txt = _html.unescape(re.sub(r"<[^>]+>", "", sa))
        if not txt or not txt[-1].strip():
            continue
        same = (ib in ext and ka[0] is not None and ka[0] == kb[0] and ext[ib][0] >= ax1 - 1.0
                and abs(ext[ib][2] - ay) < 0.6 * max(asz, ext[ib][3]))
        if same:
            bx0, bsz = ext[ib][0], ext[ib][3]
            if bx0 - ax1 <= max(1.5, 0.2 * min(asz, bsz)):
                continue                                  # no gap: one word goes on
            end = bx0
        else:
            if txt[-1] in "-‐":
                continue                                  # a word broken at the line end
            end = ax1 + 0.25 * asz
        s = sa
        m = _TSPAN_LAST.search(s)
        if m:
            wx = float(m.group(1))
            fit = f' textLength="{end - wx:.2f}" lengthAdjust="spacingAndGlyphs"'
            rest = m.group(3).replace(' lengthAdjust="spacingAndGlyphs"', "")
            s = (s[:m.start()] + f'<tspan x="{m.group(1)}"{fit}{rest}>{m.group(4)} </tspan></text>')
        else:
            f = _TEXT_FIT.match(s)
            if f and s.startswith('<text lang="hi"'):
                s = (f.group(1) + f' textLength="{end - float(f.group(2)):.2f}"'
                     + s[f.end():])
            s = s[:-len("</text>")] + " </text>"
        g = s.index(">")
        out[n] = s[:g] + ' xml:space="preserve"' + s[g:]
    return out


# --------------------------------------------------------------------------- pictures ---
# DRAGGABLE PICTURES (user, 2026-11-07: "if I'm selecting a pic and try to drag it, why am I
# not able to do that if it's CDN links?"). On a print-rendered sheet every picture is part of
# the ground, which ignores the mouse, so there is nothing to grab. Each picture's own CDN crop
# lies over its printed place, invisible: the sheet looks exactly as before, and drag,
# "Copy image" and "Open image in new tab" give that one picture. Fig. 1.4-style panels go
# one by one; a QR code too. Tables are NOT overlaid -- their live text must stay selectable --
# and neither are ornaments or a node with no measured picture box (`image_bbox`).
PICTURE_KINDS = ("figure",)
PAGE_ART_PICTURES = ("qr code", "opener art")


def _pictures(doc):
    """{page_file: [(bbox, url, alt)]} -- every picture with a CDN crop and a measured box."""
    def walk(o):
        if isinstance(o, dict):
            yield o
            o = list(o.get("children") or [])
        for v in o if isinstance(o, list) else []:
            yield from walk(v)

    out = {}

    def add(pf, bb, url, alt):
        # a local crop (`figures/...`, before the CDN publish) is draggable too: a build made
        # without the CDN step left CHE12L ch01-06 with no picture to grab (user, 2026-11-13)
        if not (pf and url and (str(url).startswith("http") or str(url).startswith("figures/"))
                and bb and len(bb) == 4):
            return
        have = out.setdefault(pf, [])
        for ob, ou, _ in have:              # the same picture under two records once only
            ix = max(0.0, min(ob[2], bb[2]) - max(ob[0], bb[0]))
            iy = max(0.0, min(ob[3], bb[3]) - max(ob[1], bb[1]))
            if ix * iy > 0.8 * (bb[2] - bb[0]) * (bb[3] - bb[1]):
                return
        have.append((bb, url, alt))

    for n in walk(doc.get("tree") or []):
        # A DRAWN STRUCTURE held as text (`structure_pictures`): its own crop lies over it.
        if n.get("drawn_structure") and n.get("image_bbox"):
            add(n.get("image_page_file") or n.get("page_file"), n["image_bbox"],
                n.get("image") or n.get("image_local"), (n.get("body") or "")[:120])
            continue
        if n.get("kind") not in PICTURE_KINDS:
            continue
        alt = (n.get("caption") or "").strip()
        pf = n.get("page_file")
        panels = [q for q in n.get("panels") or [] if (q.get("image") or q.get("image_local"))
                  and q.get("bbox")]
        if panels:
            for q in panels:
                add(pf, q["bbox"], q.get("image") or q.get("image_local"),
                    " ".join(x for x in (alt, q.get("label") or "") if x))
        elif n.get("image_bbox"):
            add(pf, n["image_bbox"], n.get("image") or n.get("image_local"), alt)
    for p in doc.get("pages") or []:
        for a in p.get("art") or []:
            if a.get("kind") in PAGE_ART_PICTURES:
                add(p.get("page_file"), a.get("bbox"), a.get("url") or a.get("file"),
                    a.get("kind"))
    return out


def _picture_imgs(pics):
    return "".join(
        f'<img class="pic" src="{_html.escape(u, quote=True)}" alt="{_html.escape(t, quote=True)}"'
        f' title="{_html.escape(t, quote=True)}" loading="lazy" draggable="true" style="'
        f'left:{bb[0] * 100:.3f}%;top:{bb[1] * 100:.3f}%;width:{(bb[2] - bb[0]) * 100:.3f}%;'
        f'height:{(bb[3] - bb[1]) * 100:.3f}%">' for bb, u, t in pics)


# ------------------------------------------------------------------------------- render ---

def render(doc, chapter_dir):
    import render_from_tree
    _set_book(doc)
    pdf = open_pdf(doc)
    sheets, sizes = [], set()
    pics = _pictures(doc)
    for p in doc.get("pages") or []:
        try:
            page = pdf[page_index(p)]
        except (ValueError, IndexError, TypeError):
            continue
        Wp, Hp = page.rect.width, page.rect.height
        turn = int(p.get("turn") or 0) % 360
        if turn in (90, 270):
            # A PAGE THE BOOK TURNS (lib/page_turn): the PDF shows CHE11O ch03's Fig. 3.1 / 3.3
            # pages landscape, the figure upright and the head down the right edge; set on the
            # portrait sheet they printed sideways (user 2026-11-19). The sheet is the turned
            # size and the printed page inside it is turned, ground, type and pictures together.
            sizes.add((round(Hp, 2), round(Wp, 2)))
            name = f"s{round(Hp)}x{round(Wp)}"
            ground = next((a for a in p.get("art") or [] if a.get("kind") == GROUND_KIND), None)
            src = (ground or {}).get("url") or (ground or {}).get("file")
            bg = (f'<img class="ground" alt="" src="{_html.escape(src, quote=True)}">' if src else "")
            svg = (f'<svg class="type" viewBox="0 0 {Wp:.2f} {Hp:.2f}" '
                   f'xmlns="http://www.w3.org/2000/svg">{_svg_text(page)}</svg>')
            move = (f"translateX({Hp * PT_MM:.2f}mm) rotate(90deg)" if turn == 90
                    else f"translateY({Wp * PT_MM:.2f}mm) rotate(-90deg)")
            sheets.append(f'<section class="sheet turned" id="x{p.get("page_file")}" '
                          f'style="width:{Hp * PT_MM:.2f}mm;height:{Wp * PT_MM:.2f}mm;page:{name}">'
                          f'<div class="leaf" style="width:{Wp * PT_MM:.2f}mm;'
                          f'height:{Hp * PT_MM:.2f}mm;transform:{move}">'
                          f'{bg}{svg}{_picture_imgs(pics.get(p.get("page_file")) or [])}'
                          f'</div></section>')
            continue
        sizes.add((round(Wp, 2), round(Hp, 2)))
        name = f"s{round(Wp)}x{round(Hp)}"
        ground = next((a for a in p.get("art") or [] if a.get("kind") == GROUND_KIND), None)
        src = (ground or {}).get("url") or (ground or {}).get("file")
        bg = (f'<img class="ground" alt="" src="{_html.escape(src, quote=True)}">' if src else "")
        svg = (f'<svg class="type" viewBox="0 0 {Wp:.2f} {Hp:.2f}" '
               f'xmlns="http://www.w3.org/2000/svg">{_svg_text(page)}</svg>')
        sheets.append(f'<section class="sheet" id="x{p.get("page_file")}" '
                      f'style="width:{Wp * PT_MM:.2f}mm;height:{Hp * PT_MM:.2f}mm;page:{name}">'
                      f'{bg}{svg}{_picture_imgs(pics.get(p.get("page_file")) or [])}</section>')
    pages_css = "".join(f"@page {('s%dx%d' % (round(w), round(h)))}{{size:{w:.2f}pt {h:.2f}pt;margin:0}}"
                        for w, h in sorted(sizes))
    title = _html.escape((doc.get("chapter") or {}).get("title") or doc.get("book_id") or "")
    css = render_from_tree.fonts() + f"""
*{{box-sizing:border-box}}
body{{margin:0;background:#8a8a8a}}
.sheet{{position:relative;background:#fff;margin:6mm auto;overflow:hidden;
        box-shadow:0 1px 10px rgba(0,0,0,.45)}}
.sheet .ground{{position:absolute;left:0;top:0;width:100%;height:100%;display:block;
               user-select:none;pointer-events:none}}
.sheet .type{{position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible}}
.sheet .leaf{{position:absolute;left:0;top:0;transform-origin:0 0}}
.sheet .type text{{white-space:pre;font-kerning:none}}
.sheet .pic{{position:absolute;display:block;opacity:0;cursor:grab;
            -webkit-user-drag:element}}
{pages_css}
@media print{{
  body{{background:#fff}}
  .sheet{{margin:0;box-shadow:none;break-after:page;page-break-after:always}}
  .sheet:last-of-type{{break-after:auto}}
  .sheet .pic{{display:none}}}}
"""
    return (f'<!doctype html><html lang="{"hi" if _HINDI else "en"}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title}</title><style>{css}</style></head><body>'
            + "".join(sheets) + "</body></html>")
