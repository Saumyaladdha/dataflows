"""Walkman-Chanakya (the NCERT Hindi books' legacy font) -> Unicode Devanagari.

WHY. The official Hindi NCERT PDFs (PageMaker 7.0 -> Ghostscript, e.g. Class 11 Jeev Vigyan
ch15, 2026-12-10) set every Hindi word in `Walkman-Chanakya905*`, a pre-Unicode font: its codes
are ASCII/Latin-1 keys, so the text layer of the chapter title reads `'kjhj nzo rFkk ifjlapj.k`
for "शरीर द्रव तथा परिसंचरण". Every step reads that layer (page reader input and check, layout,
print render, word check), so it is converted here, once, by `lib/hindi_layer`.

HOW. The layout is the KrutiDev family's, plus Chanakya's own keys, each one confirmed against
the page images of ch15 (all 12 pages): `Q` is a hook that turns a preceding व into क and प
into फ (`osQ` के, `iQ` फ, `IiqQ` फ्फु), `Ø` क्र, `Ñ` कृ, `â` हृ, `á` ह्य, `¼` द्ध, `è` ध्,
`Ù` त्त्, `=` त्र्, `±` reph + anusvara, `\\` ?, `_` ;, `]` comma, `-` full stop, `&` hyphen,
`A` danda. The key order is the glyph order on the page, so after mapping:
  * a half form followed by ा is the full letter (`Fk` थ);
  * ि typed before its consonant cluster moves after it (a trailing ्र is part of the cluster);
  * ्र typed after a vowel sign moves back onto the consonant (`Vsª` ट्रे);
  * anusvara typed before a vowel sign moves after it, never across ि (`gaS` हैं, `kafd` ांकि);
  * reph typed after its cluster and signs moves before the cluster (`inkFkZ` पदार्थ).
Characters outside the map (digits, brackets, Latin) pass through unchanged.
"""
import re

FONT_KEY = "Chanakya"          # a span is Chanakya-encoded when its font name contains this

# multi-character keys first (longest match wins)
_SEQ = [
    ("vkWS", "औ"), ("vkS", "औ"), ("vks", "ओ"), ("vkW", "ऑ"), ("vWk", "ऑ"), ("vk", "आ"),
    (",s", "ऐ"), ("b±", "ईं"), ("bZ", "ई"),
    ("±", "a\uE001"),            # reph + anusvara: the anusvara stays, the reph moves
]

_MAP = {
    "v": "अ", "b": "इ", "m": "उ", "Å": "ऊ", ",": "ए",
    "d": "क", "D": "क्", "[": "ख्", "x": "ग", "X": "ग्", "?": "घ्",
    "p": "च", "P": "च्", "N": "छ", "t": "ज", "T": "ज्", ">": "झ",
    "V": "ट", "B": "ठ", "M": "ड", "<": "ढ", ".": "ण्",
    "r": "त", "R": "त्", "F": "थ्", "n": "द", "/": "ध", "è": "ध्",
    "u": "न", "U": "न्", "i": "प", "I": "प्", "Ý": "फ्",
    "c": "ब", "C": "ब्", "H": "भ्", "e": "म", "E": "म्",
    ";": "य", "j": "र", "y": "ल", "Y": "ल्", "o": "व", "O": "व्",
    "'": "श्", "Ü": "श्", '"': "ष्", "l": "स", "L": "स्", "g": "ह",
    # conjunct glyphs
    "{": "क्ष्", "=": "त्र्", "K": "ज्ञ", "J": "श्र", "Ø": "क्र", "Ñ": "कृ",
    "Ù": "त्त्", "|": "द्य", "}": "द्व", "¼": "द्ध", "á": "ह्य", "â": "हृ",
    "#": "रु", ":": "रू",
    # BIO11H ch16/17/19: स्राव, ह्रास, विभिन्न, जिह्वा, ह्यूमेरस, चिंहित, एपिनेफ्रीन
    "Í": "ऋ", "Ï": "स्र", "ß": "ह्र", "Â": "न्न", "à": "ह्व", "Þ": "ह्", "É": "ह", "Ú": "फ्र",
    # BIO11H ch01/04/05: उद्देश्य, the dash after उदाहरण, `*एकाइनोडर्म` (Chanakya901), डा॰
    "í": "द्द", "µ": "–", "·": "*", "ñ": "॰",
    "’": "ष्ठ", "$": "+",          # पृष्ठ, प्रकोष्ठ; `nks $ ck;ksl` दो + बायोस (ch04)
    "£": "\uE005",              # ि + reph on the next cluster: `o£xdh` वर्गिकी (ch01 p005)
    # vowel signs and marks
    "k": "ा", "f": "ि", "h": "ी", "q": "ु", "w": "ू", "`": "ृ", "s": "े", "S": "ै",
    "W": "ॉ", "a": "ं", "¡": "ँ", "~": "्", "z": "्र", "ª": "्र", "+": "़",
    "Z": "\uE001",               # reph (र्), moved before its cluster below
    # punctuation
    "A": "।", "]": ",", "-": ".", "&": "-", "@": "/", "^": "‘", "*": "’", "\\": "?", "_": ";",
}

# Keys that print ON the glyph before them (signs, hooks, reph). A run that STARTS with one
# belongs to the previous run's last letter; a run that ENDS with `f` (ि) belongs to the next.
LEADING_SIGNS = set("khqw`sSa¡Z±~zªW+Q")
TRAILING_PRE = set("f")

_C = "[\u0915-\u0939\u0958-\u095F]"                                   # consonant
_CL = f"(?:{_C}\u093C?\u094D)*{_C}\u093C?(?:\u094D\u0930)?"           # cluster (+ ्र)
_M = "[\u093E-\u094C\u0962\u0963\u0901\u0902]"                         # signs incl. anusvara
_NASAL_BEFORE_SIGN = re.compile("([\u0901\u0902])([\u093E\u0940-\u094C])")


def convert(s):
    """One run (or line) of Chanakya-encoded text -> Unicode Devanagari."""
    if not s:
        return s
    # a ि typed BEFORE the reph/े of the letter before it, and a thin space after them: the
    # equation label `dkckfZs ud` (BIO11H ch14 p010; the twin label reads `dkckZsfud`) came out
    # `कार्बािे नक`. `f` always opens its own consonant, so the signs go before it.
    s = re.sub(r"f([ZsS]+) ?(?=\S)", r"\1f", s)
    s = re.sub(r"I(i[qwsSa`¡]*)Q", r"Ý\1Q", s)          # फ्फ in फुफ्फुस: `IiqQ`
    s = re.sub(r"I(\+?)k(?=[qwsSa`¡+z~Z]*Q)", r"i\1", s)  # half प + ा + hook = फ: `fI+kQy` फ़िल (ch03)
    s = re.sub(r"o([qwsSa`¡+z~Z]*)Q", "\uE002\\1", s)      # व + hook = क
    s = re.sub(r"i([qwsSa`¡+z~Z]*)Q", "\uE003\\1", s)      # प + hook = फ
    # a visarga never follows a bracket: `(Gout)%` is the printed colon (BIO11H ch17 p227)
    s = re.sub(r"(?<=[)\]])%", "", s)
    s = re.sub(r"(?<=\S)%", "ः", s)                      # visarga after a letter
    s = s.replace("%", ":")                               # a free-standing colon
    s = re.sub(r":(?=&)", "\uE004", s)                  # `djsa:&` करें :- (ch16 p216)
    # `:` is रू inside a word (`:i` रूप, `'kq:` शुरू) but a printed colon after a bracket or
    # standing alone (`(CAD) :`, ch15 p202/p203)
    s = re.sub(r"(?<=\))\s*:|(?:(?<=\s)|^):(?=\s|$)", lambda m: m.group(0).replace(":", ""), s)
    for k, v in _SEQ:
        s = s.replace(k, v)
    s = "".join("क" if ch == "\uE002" else "फ" if ch == "\uE003" else _MAP.get(ch, ch)
                for ch in s)
    # a reph typed between a half form and its ा (`'Zk` र्श, प्रदर्शित) or between ा and े/ै
    # (`dkZs` र्को, सार्कोमियर) moves out so the pair still composes (BIO11H ch16/17)
    s = s.replace("\u094D\uE001\u093E", "\u094D\u093E\uE001")
    s = re.sub("\u093E\uE001([\u0947\u0948])", "\u093E\\1\uE001", s)
    s = s.replace("\u0948\u0947", "\u0948").replace("\u0949\u093E", "\u0949")  # `gSs` है, `jWk` रॉ
    s = s.replace("\u094D\u093E", "")                     # half form + ा = full letter
    for _ in range(2):                                    # `ा ं े` -> `ा े ं`
        s = _NASAL_BEFORE_SIGN.sub("\\2\\1", s)
    s = s.replace("\u093E\u0947", "\u094B").replace("\u093E\u0948", "\u094C")
    s = s.replace("ए\u0947", "ऐ")                          # `,as` ऐं (ch16 p212)
    s = s.replace("अा", "आ").replace("आे", "ओ").replace("आै", "औ")
    s = s.replace("\u093E\u0949", "\u0949")                # ा + ॉ glyph = ॉ
    s = s.replace("\u094D\u093E", "")
    s = re.sub("([\u093E-\u094C\u0901\u0902])\\1", "\\1", s)  # a sign struck twice prints once
    s = re.sub(f"\u093F([\u0901\u0902])({_CL})", "\\2\u093F\\1", s)  # `faMoh` डिंवी (ch03 p004)
    s = re.sub(f"\u093F({_CL})", "\\1\u093F", s)           # ि after its cluster
    s = s.replace("\u093F\u0940", "\u0940")            # a ि hidden under ी: कॉन्ड्रीक्थीज (ch04 p017)
    s = re.sub(f"\uE005({_CL})", "र्\\1\u093F", s)       # `£x` र्गि (after the ि move)
    s = re.sub(f"({_C}\u093C?)({_M}+)\u094D\u0930", "\\1\u094D\u0930\\2", s)
    s = _NASAL_BEFORE_SIGN.sub("\\2\\1", s)
    # a nukta typed after the signs belongs on the consonant: `tksMksa+` जोड़ों (BIO11H ch17 p229)
    s = re.sub(f"({_C})({_M}+)\u093C", "\\1\u093C\\2", s)
    s = re.sub(f"\u094D\uE001({_C})", "\u094D\\1\uE001", s)  # `ik'Zo` पार्श्व: reph after a half form (ch04)
    s = re.sub(f"({_CL})({_M}*)\uE001", "र्\\1\\2", s)     # reph before its cluster
    return visarga_colons(s.replace("\uE001", "र्").replace("\uE004", ":"))


# THE COLON IS SET WITH THE VISARGA GLYPH. Chanakya has no colon of its own, so `हैं:`, `बताएं:`,
# `जाता है:` come out `हैंः`, `बताएंः`, `जाता हैः` (BIO11H ch14-ch19). A visarga never follows a
# vowel sign, a vowel letter or the anusvara/candrabindu at a word's end -- the real ones follow a
# consonant (अतः, पुनः, क्रमशः) or sit inside a word (अंतःस्रावी, निःश्वसन, दुःख) -- so that `ः`,
# before a space, punctuation or the end, is the printed colon. Used by `convert` and, for the
# page readers' text (which copies the glyph), by `build_chapter_json._hi_visarga_colons`.
_VISARGA_COLON = re.compile("(?<=[\u0901\u0902\u093E-\u094C\u0906-\u0914])\u0903"
                            "(?=[\\s,.;:!?)\\]।॥\\-–—’”'\"]|$)")


def visarga_colons(s):
    """`ः` that can only be a colon (after a vowel sign/letter or anusvara, at a word end) -> `:`.
    Same length, so offsets into the text stay valid."""
    return _VISARGA_COLON.sub(":", s) if s and "\u0903" in s else s


def is_chanakya(font_name):
    return FONT_KEY in (font_name or "")


def rebalance(texts):
    """Shift keys across the boundaries of consecutive Chanakya runs of one line so that no
    run starts with a sign or ends with ि (the typesetter split है as normal `g` + bold `S`
    on ch15 p194). Returns new texts; lengths change, joined text does not."""
    t = list(texts)
    for i in range(len(t) - 1):
        a, b = t[i], t[i + 1]
        while a and a[-1] in TRAILING_PRE and b.strip():
            a, b = a[:-1], a[-1] + b
        while b and b[0] in LEADING_SIGNS and a.strip():
            a, b = a + b[0], b[1:]
        t[i], t[i + 1] = a, b
    return t
