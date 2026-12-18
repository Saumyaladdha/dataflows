#!/usr/bin/env python3
"""The Hindi books' text layer, read as Unicode.

NCERT's Hindi PDFs are typeset in Walkman-Chanakya 905, a font that draws Devanagari on the
Latin code points: the layer of the first line of Class 12 Physics says `oS|qr vkos'k` where the
page prints `वैद्युत आवेश`. Every measurement this pipeline makes joins the page's printed rows
to the words an agent read off the page image, so a layer in the font's own code matches nothing
and every chapter would fall back to estimated lines.

This module converts it in ONE place. Importing it wraps `pymupdf.Page.get_text`: on a page that
uses a Chanakya font the text comes back as Unicode in logical order, with the same boxes; on any
other page (every English book) the call goes straight through. Nothing else in the pipeline has
to know the font exists.

    import legacy_hindi                      # wraps get_text, once
    legacy_hindi.to_unicode("oS|qr vkos'k")  # -> 'वैद्युत आवेश'

Three things make it more than a letter table:
  * a matra is stored where it is DRAWN: `f` (ि) before its consonant, `Z` (reph) after the
    syllable it opens. Unicode wants both in spoken order.
  * a letter with a hook is two glyphs with its vowel sign between them: `osQ` is के, `iqQ` फु.
  * a letter's stem and its upright are two glyphs: `[` + `k` is ख, not ख् + ा.
"""

import re

import pymupdf

FONT = re.compile(r"chanakya", re.I)

# THE TWO SCRIPTS' SIZES. The book sets Hindi at 13pt beside Latin at 10.5pt (12 beside 9.5-10
# in notes and captions): one size of text, two numbers. Every rule that compares type sizes
# reads the Hindi in the Latin's scale, and the page's Devanagari face is scaled back up by
# SIZE_ADJUST: 1 / 0.8077 (the scale) / 1.201 (Noto's width over Chanakya's) = 103%, less a
# hair, because a justified line can be opened to the measure but not closed.
SIZE_SCALE = 10.5 / 13.0
SIZE_ADJUST = 102

H = "्"          # halant
# One glyph -> what it stands for. A trailing halant is a letter without its upright (the `k`
# glyph that follows completes it). Read off the font and checked against the printed pages.
GLYPH = {
    "d": "क", "D": "क्", "[": "ख्", "x": "ग", "X": "ग्", "?": "घ्", "p": "च", "P": "च्",
    "N": "छ", "t": "ज", "T": "ज्", ">": "झ", "V": "ट", "B": "ठ", "M": "ड", "<": "ढ",
    ".": "ण्", "r": "त", "R": "त्", "F": "थ्", "n": "द", "/": "ध", "è": "ध्", "u": "न",
    "U": "न्", "i": "प", "I": "प्", "c": "ब", "C": "ब्", "H": "भ्", "e": "म", "E": "म्",
    ";": "य", "¸": "”", "j": "र", "y": "ल", "Y": "ल्", "o": "व", "O": "व्", "'": "श्",
    '"': "ष्", "l": "स", "L": "स्", "g": "ह", "Þ": "ह्", "{": "क्ष्", "K": "ज्ञ", "=": "त्र्",
    "J": "श्र", "Ü": "श्", "Ý": "फ्", "Ú": "फ्र", "”": "ज़्",
    "|": "द्य", "}": "द्व", "¼": "द्ध", "í": "द्द", "æ": "द्र", "ç": "प्र", "Ø": "क्र",
    "Ñ": "कृ", "Ù": "त्त्", "É": "ह्न", "á": "ह्य", "ß": "ह्र", "Ï": "स्र",
    "ê": "ट्", "ð": "ट",
    # vowels and signs
    "v": "अ", "b": "इ", "m": "उ", "Å": "ऊ", "½": "ऋ", "Í": "ऋ", ",": "ए",
    "k": "ा", "h": "ी", "q": "ु", "w": "ू", "`": "ृ", "s": "े", "S": "ै", 
    "a": "ं", "¡": "ँ", "%": ":", "_": ";", "~": H, "+": "़", "z": "्र", "ª": "्र",
    "#": "रु", ":": "रू",
    # stops
    "A": "।", "]": ",", "&": "-", "-": ".", "µ": "—", "^": "‘", "*": "’", "¶": "“",
    "¹": "[", "º": "]", "@": "/", "\\": "?", "$": "+",
}
I_MATRA, REPH = "\ue001", "\ue002"     # placeholders, moved into place below
GLYPH.update({"f": I_MATRA, "Z": REPH, "£": I_MATRA + "\ue003", "¯": I_MATRA + "\ue004",
              "±": REPH + "ं", "W": "ॅ"})

CONS = "[\u0915-\u0939\u0958-\u095f]"
CLUSTER = f"(?:{CONS}़?{H})*{CONS}़?(?:{H}र)?"
MATRA = "[ा-ौॢॣॅॆॊ]"
SIGN = "[ँंः]"
# `o` + signs + `Q` = क, `i` + signs + `Q` = फ (the hook is drawn last)
_HOOK = re.compile(r"([oi])([+sSqwaz`W¡Zh±~]*)Q")


def _order(s):
    """Drawn order -> spoken order, on a string already mapped glyph by glyph."""
    # Signs typed out of their turn (drawn over or under the letter, so the page looks right)
    s = s.replace(H + "़", "़" + H)
    s = s.replace(H + "ा", "")                       # stem + upright = the whole letter
    s = re.sub(f"{H}([ंँ])({CLUSTER})", H + r"\2\1", s)           # `fLaçx` स्प्रिंग
    s = re.sub(f"((?:{MATRA}|{SIGN})+)({H}र)", r"\2\1", s)        # `/qzo` ध्रुव
    s = s.replace(H + "र" + H + "र", H + "र")
    s = re.sub(f"([अ-औ]){H}र({CONS})", r"\1\2" + H + "र", s)     # `gkbªMkstu` हाइड्रोजन
    s = re.sub(f"({CONS}़?{H}){REPH}", "र" + H + r"\1", s)         # `gV~ZT+k` हर्ट्ज़
    s = re.sub(f"({SIGN})({MATRA}+)", r"\2\1", s)
    s = re.sub(f"({MATRA})\\1+", r"\1", s)
    # ि (with the anusvara or the reph its glyph carries) goes after the cluster it precedes
    def after(m):
        extra, body = m.group(1), m.group(2)
        out = body + "ि" + ("ं" if extra == "\ue004" else "")
        return ("र" + H + out) if extra == "\ue003" else out
    s = re.sub(f"{I_MATRA}([\ue003\ue004]?)({CLUSTER})", after, s)
    # reph: before the cluster whose syllable it closes
    s = re.sub(f"({CLUSTER})((?:{MATRA}|{SIGN})*){REPH}", "र" + H + r"\1\2", s)
    s = re.sub(f"इ{REPH}+", "ई", s)               # `bZ` is ई, drawn as इ with the reph's hook
    # vowels built from अ / ए and the signs drawn over them
    for a, b in (("ाे", "ो"), ("ाै", "ौ"), ("ाॅ", "ॉ"), ("ेा", "ो"), ("ैा", "ौ")):
        s = s.replace(a, b)
    for a, b in (("अो", "ओ"), ("अौ", "औ"), ("अॉ", "ऑ"), ("अा", "आ"), ("एे", "ऐ"), ("अॅ", "ऍ"),
                 ("आे", "ओ"), ("आै", "औ"), ("आॅ", "ऑ")):
        s = s.replace(a, b)
    s = re.sub(f"({SIGN})({MATRA})", r"\2\1", s)     # the sign closes the syllable
    s = re.sub(f"({MATRA})़", r"़\1", s)
    s = s.replace("ंं", "ं")
    s = re.sub(f"ि{H}({CONS}़?)", H + r"\1ि", s)      # `¶+¶YaV` फ़्लिंट: the sign stood inside the cluster
    return (s.replace(I_MATRA, "ि").replace(REPH, "र" + H)
             .replace("\ue003", "").replace("\ue004", "ं"))


def to_unicode(raw):
    """One run of Chanakya text -> Unicode Devanagari."""
    # `Ok`, `I+k`: व and प drawn as stem and upright, which the hook may follow (`I+kQ` is फ़)
    raw = re.sub(r"I([+-]?)k", lambda m: "i" + ("+" if m.group(1) else ""), raw.replace("Ok", "o"))
    raw = raw.replace("mQ", "Å")                      # उ with the hook is ऊ
    s = _HOOK.sub(lambda m: ("d" if m.group(1) == "o" else "\ue010") + m.group(2), raw)
    return _order("".join("फ" if c == "\ue010" else GLYPH.get(c, c) for c in s))


# ------------------------------------------------------------------ the page ---------------
_real_get_text = pymupdf.Page.get_text
_DOC_HAS = {}


def is_legacy(page):
    """Does this PAGE use the legacy font?"""
    key = (page.parent.name, page.number)
    if key not in _DOC_HAS or not page.parent.name:
        _DOC_HAS[key] = any(FONT.search(f[3] or "") for f in page.get_fonts(full=False))
    return _DOC_HAS[key]


# a run that ends on one of these, or a run that opens on one of those, is a letter cut in two:
# the nukta of `VsyhI` `+` `kQksu` (टेलीफ़ोन) is shifted under its letter in a run of its own
_OPEN_END = re.compile(r"[f£¯D\[X?PT.RFè'\"UICHEYOL{=ÜÝ”Ùßêoi]$")
_CUT_START = re.compile(r"^[kQ+zªsSqwaW`Zh±¡~]")


def _rejoin(spans):
    """Hand the rest of a cut word back to the run it began in."""
    prev = None
    for sp in spans:
        if not FONT.search(sp.get("font") or ""):
            prev = None
            continue
        if prev is not None and prev["text"] and sp["text"] and (
                _CUT_START.match(sp["text"]) or _OPEN_END.search(prev["text"])
                and not sp["text"][0].isspace()):
            m = re.match(r"\S*", sp["text"])
            prev["text"] += m.group()
            sp["text"] = sp["text"][m.end():]
        if sp["text"]:
            prev = sp


def _spans(line):
    """Convert a line's spans in place."""
    _rejoin(line.get("spans", []))
    for sp in line.get("spans", []):
        if not FONT.search(sp.get("font") or ""):
            continue
        sp["text"] = to_unicode(sp["text"])
        sp["size"] = sp["size"] * SIZE_SCALE
        # (MuPDF cuts the name at 31 letters: `Walkman-Chanakya905BoldI`)
        sp["font"] = re.sub(r"(Normal?|Bold)I[a-z]*$", r"\1Italic", sp["font"])
    # `फ़ि्` | `लंट`: the sign that stood inside a cluster cut between two runs (ch09 p011)
    leg = [s for s in line.get("spans", []) if s["text"] and FONT.search(s.get("font") or "")]
    for a, b in zip(leg, leg[1:]):
        m = re.match(f"({CONS}़?)([ंँ]?)", b["text"])
        if a["text"].endswith("ि" + H) and m:
            a["text"] = a["text"][:-2] + H + m.group(1) + "ि" + m.group(2)
            b["text"] = b["text"][m.end():]
    return line


def _raw_spans(line):
    """The same for `rawdict`, whose spans hold one entry per glyph: each syllable's letters
    share the box its glyphs cover."""
    for sp in line.get("spans", []):
        if not FONT.search(sp.get("font") or ""):
            continue
        out = []
        for group in _syllables(sp.get("chars", [])):
            text = to_unicode("".join(c["c"] for c in group))
            box = [min(c["bbox"][0] for c in group), min(c["bbox"][1] for c in group),
                   max(c["bbox"][2] for c in group), max(c["bbox"][3] for c in group)]
            n = max(len(text), 1)
            w = (box[2] - box[0]) / n
            for i, ch in enumerate(text):
                c = dict(group[0])
                c["c"], c["bbox"] = ch, (box[0] + i * w, box[1], box[0] + (i + 1) * w, box[3])
                c["origin"] = (box[0] + i * w, group[0]["origin"][1])
                out.append(c)
        sp["chars"] = out
        sp["size"] = sp["size"] * SIZE_SCALE
        sp["font"] = re.sub(r"(Normal?|Bold)I[a-z]*$", r"\1Italic", sp["font"])
    return line


def _join(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


_NUCLIDE = re.compile(r"\s*\d{1,3}\s*[A-Z][a-z]?(?![a-z])")


def _rehome(blocks):
    """A piece of a printed row filed in ANOTHER paragraph's block goes back to its row.

    Every nuclide is set as a run of its own, and the Hindi PDFs place some of them paragraphs
    away in the stream: chapter 13 p004's `80 Hg एवं` (of `¹⁹⁸₈₀Hg एवं`) comes inside the block
    of the paragraph ABOVE. That block then held a row its text does not have, and the whole
    paragraph lost its printed line ends. Only a piece that stands clear below or above the rest
    of its block, and touches a row of another block, is moved."""
    text = [b for b in blocks if b.get("lines")]
    for a in text:
        for ln in list(a["lines"]):
            rest = [x["bbox"] for x in a["lines"] if x is not ln]
            x0, y0, x1, y1 = ln["bbox"]
            h = y1 - y0
            nuc = bool(_NUCLIDE.match("".join(
                s["text"] if "text" in s else "".join(c["c"] for c in s["chars"]) for s in ln["spans"])))
            if rest:
                if min(max(r[1] - y1, y0 - r[3]) for r in rest) < 0.8 * h:
                    continue
            elif not nuc:
                continue                # (a block of its own moves only as a nuclide's tail)
            best = None
            for b in text:
                if b is a:
                    continue
                for i, m in enumerate(b["lines"]):
                    mb = m["bbox"]
                    if min(y1, mb[3]) - max(y0, mb[1]) < 0.5 * min(h, mb[3] - mb[1]):
                        continue
                    gap = max(x0 - mb[2], mb[0] - x1)
                    # (a mass number is set over its atomic number, so the two pieces overlap)
                    if (-16 if nuc else -3) <= gap <= 14 and (best is None or gap < best[0]):
                        best = (gap, b, i + (1 if x0 >= (mb[0] + mb[2]) / 2 else 0))
            if best:
                a["lines"].remove(ln)
                best[1]["lines"].insert(best[2], ln)
                if a["lines"]:
                    a["bbox"] = _join([x["bbox"] for x in a["lines"]])
                else:
                    blocks.remove(a)
                best[1]["bbox"] = _join([x["bbox"] for x in best[1]["lines"]])


_STARTS = set("dDx[X?pPNtT>VBM<rRFn/èuUiIcCHe;EjyYoO'\"lLg{K=JÜÝÚ”|}¼íæçØÑÙÉáßÏêvbmÅ½Í_,"
              "#:A]&-µ^*¶¸¹º@\\$ 0123456789()!f£¯Þ")


def _syllables(chars):
    """Glyphs grouped so that no reordering crosses a group's edge."""
    groups, hold = [], False
    for c in chars:
        g = c["c"]
        opens = g in _STARTS and not hold
        if hold and groups and g == " ":
            opens = True
        if opens or not groups:
            groups.append([c])
        else:
            groups[-1].append(c)
        # a ि, or a letter still waiting for its other half, keeps the group open
        hold = g in "f£¯" or (g in GLYPH and GLYPH[g].endswith(H))
    return groups


def _ligature(blocks):
    """`^` IN THE PLAIN `Chanakya` FACE IS ट्ट. The books borrow that one glyph (`पट्टिका`,
    `संघट्ट`); read in Walkman's code it was an opening quote, `पि‘का`, and no row of the
    paragraph matched its text."""
    for b in blocks:
        for ln in b.get("lines", []):
            for sp in ln.get("spans", []):
                if re.fullmatch(r"Chanakya(?:Bold)?", sp.get("font") or ""):
                    if "text" in sp:
                        sp["text"] = sp["text"].replace("^", "êð")
                    for c in sp.get("chars", []):
                        c["c"] = c["c"].replace("^", "êð")
    return blocks


def _words(page, clip, flags):
    kw = {"clip": clip} if clip is not None else {}
    if flags is not None:
        kw["flags"] = flags
    out = []
    for bi, b in enumerate(_ligature(_real_get_text(page, "rawdict", **kw)["blocks"])):
        for li, ln in enumerate(b.get("lines", [])):
            word, box, wi, parts = "", None, 0, []

            def flush():
                nonlocal word, box, wi, parts
                if parts:
                    text = "".join(to_unicode(t) if legacy else t for legacy, t in parts)
                    out.append((box[0], box[1], box[2], box[3], text, bi, li, wi))
                    wi += 1
                word, box, parts = "", None, []
            for sp in ln.get("spans", []):
                legacy = bool(FONT.search(sp.get("font") or ""))
                for c in sp.get("chars", []):
                    if c["c"].isspace():
                        flush()
                        continue
                    bb = c["bbox"]
                    box = (list(bb) if box is None else
                           [min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3])])
                    if parts and parts[-1][0] == legacy:
                        parts[-1][1] += c["c"]
                    else:
                        parts.append([legacy, c["c"]])
            flush()
    return out


def get_text(page, option="text", *args, **kw):
    if not is_legacy(page):
        return _real_get_text(page, option, *args, **kw)
    clip = kw.get("clip", args[0] if args else None)
    flags = kw.get("flags")
    if option == "words":
        return _words(page, clip, flags)
    if option in ("dict", "rawdict"):
        data = _real_get_text(page, option, *args, **kw)
        _ligature(data["blocks"])
        conv = _spans if option == "dict" else _raw_spans
        for b in data["blocks"]:
            for ln in b.get("lines", []):
                conv(ln)
        if clip is None:
            _rehome(data["blocks"])
        return data
    if option in ("text", "blocks"):
        kw2 = {k: v for k, v in kw.items() if k in ("clip", "flags")}
        if clip is not None:
            kw2["clip"] = clip
        blocks = []
        for bi, b in enumerate(_ligature(_real_get_text(page, "dict", **kw2)["blocks"])):
            rows = ["".join(s["text"] for s in _spans(ln)["spans"]) for ln in b.get("lines", [])]
            if rows:
                blocks.append((*b["bbox"], "\n".join(rows) + "\n", bi, 0))
        return blocks if option == "blocks" else "".join(b[4] for b in blocks)
    return _real_get_text(page, option, *args, **kw)


if not getattr(pymupdf.Page.get_text, "_legacy_hindi", False):
    get_text._legacy_hindi = True
    pymupdf.Page.get_text = get_text


if __name__ == "__main__":
    import sys
    doc = pymupdf.open(sys.argv[1])
    for p in (int(a) for a in sys.argv[2:]):
        print(doc[p - 1].get_text())
