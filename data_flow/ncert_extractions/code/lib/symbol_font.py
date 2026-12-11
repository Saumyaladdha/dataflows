"""NCERT's Symbol-font characters, read back as the characters the book prints.

The Physics PDFs set Greek and math signs in Adobe's `Symbol` face, whose text layer stores the
LATIN key the glyph sits on: `D` for Δ, `W` for Ω, `p` for π, `m` for μ, `¢` for ′, `®` for →.
PyMuPDF reports those codes as they are, and A2 is told to copy the layer's characters, so
PHY12L ch01 shipped `1 mC (micro coulomb)`, `DW = DS/r2` and `k = 1/4pe0` -- `0.4 mC` in
Exercise 1.2 is a value a thousand times wrong, not a typo. Only a run whose FONT is Symbol is
decoded; the same `D` in Bookman is a D.
"""

import difflib
import re

# Adobe Symbol encoding: the Latin key -> the glyph printed. Characters a Symbol run already holds
# as Unicode (π, ε, λ, σ ...; PyMuPDF maps some) and neutral signs (= + ( ) 0) are not keys.
_SYMBOL = {
    "a": "α", "b": "β", "c": "χ", "d": "δ", "e": "ε", "f": "φ", "g": "γ", "h": "η",
    "i": "ι", "j": "ϕ", "k": "κ", "l": "λ", "m": "μ", "n": "ν", "o": "ο", "p": "π",
    "q": "θ", "r": "ρ", "s": "σ", "t": "τ", "u": "υ", "v": "ϖ", "w": "ω", "x": "ξ",
    "y": "ψ", "z": "ζ",
    "A": "Α", "B": "Β", "C": "Χ", "D": "Δ", "E": "Ε", "F": "Φ", "G": "Γ", "H": "Η",
    "I": "Ι", "J": "ϑ", "K": "Κ", "L": "Λ", "M": "Μ", "N": "Ν", "O": "Ο", "P": "Π",
    "Q": "Θ", "R": "Ρ", "S": "Σ", "T": "Τ", "U": "Υ", "V": "ς", "W": "Ω", "X": "Ξ",
    "Y": "Ψ", "Z": "Ζ",
    "¢": "′", "²": "″", "®": "→", "¬": "←", "­": "↑", "¯": "↓", "«": "↔",
    "Ð": "∠", "·": "•", "^": "⊥", "£": "≤", "³": "≥", "¹": "≠", "»": "≈", "º": "≡",
    "¥": "∞", "´": "×", "¸": "÷", "Ö": "√", "¶": "∂", "Ñ": "∇", "Î": "∈", "¾": "─",
}


def is_symbol_font(font):
    return str(font or "").split("+")[-1].split(",")[0].split("-")[0] == "Symbol"


def _symbol_run(run):
    """A run that is really Symbol-set: the face says so AND it reads as symbols, never as
    words. Symbol runs in the book are a glyph or two (`D`, `DW`, `pe`); a merge upstream can
    leave a prose run labelled with a neighbour's face, and `Net flux through the cube`
    (PHY12L ch01 p031) decoded to `Νετ φλυξ ...`. Three Latin letters in a row are prose."""
    return is_symbol_font(run.get("font")) and not re.search(r"[A-Za-z]{3}", run.get("t") or "")


def decode(text):
    """A Symbol run's text as printed."""
    return "".join(_SYMBOL.get(ch, ch) for ch in text or "")


def decode_runs(runs):
    """Decode every Symbol run in place; return how many characters changed."""
    n = 0
    for r in runs or []:
        if _symbol_run(r):
            t = r.get("t") or ""
            d = decode(t)
            n += sum(a != b for a, b in zip(t, d))
            r["t"] = d
    return n


def fix_copied_text(text, runs):
    """`text` (an agent's copy of a block) with the Symbol letters it copied from `runs` decoded.

    The agent's text and the layer's differ (it restores scripts, drops hyphens, rejoins
    lines), so the two are ALIGNED and only a character the agent kept identical to a Symbol
    run's Latin key is replaced. A `D` the agent wrote anywhere else stays a D."""
    layer, glyph = [], []
    for r in runs or []:
        t = r.get("t") or ""
        sym = _symbol_run(r)
        for ch in t:
            layer.append(ch)
            glyph.append(_SYMBOL.get(ch) if sym else None)
    if not text or not any(glyph):
        return text, 0
    out = list(text)
    sm = difflib.SequenceMatcher(None, "".join(layer), text, autojunk=False)
    n = 0
    for a, b, size in sm.get_matching_blocks():
        # A one- or two-character "match" is difflib pairing stray letters, not the same text.
        if size < 3:
            continue
        for k in range(size):
            g = glyph[a + k]
            if g and out[b + k] == layer[a + k]:
                out[b + k] = g
                n += 1
    return "".join(out), n
