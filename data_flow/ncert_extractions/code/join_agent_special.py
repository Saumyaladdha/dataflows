#!/usr/bin/env python3
"""Put the A2S AGENT's transcriptions of TABLES, EQUATIONS and FIGURES onto the elements.

    from join_agent_special import apply_agent_special
    stats = apply_agent_special(layout, "BIO11L-ch01")

The third joiner, after `join_agent_text` (words) and `join_agent_layout` (arrangement). A2S is
asked for the things a page's running text does not contain: the cells of a table, the LaTeX of
an equation, the content of a figure.

WHY THE AGENT BEATS THE GEOMETRY HERE, MEASURED
-------------------------------------------------
A table's columns CAN be rebuilt from span positions -- `_cell_grid` in
`extract_page_layout.py` does it, clustering the x of every span. On BIO11L ch01's Table 1.1
that recovers a 6 x 7 grid, which is the right shape. But it recovers it IMPERFECTLY:

    geometry grid   'Monocotyledona'     'Phylum/'  +  'Division'  as two header rows
    A2S             'Monocotyledonae'    'Phylum/ Division'        as one header cell

The truncation is not a bug in the clustering; it is the text layer cutting a word at a column
boundary, and no amount of geometry recovers a character that is not there. The agent read the
page image and transcribed what is printed.

So A2S wins for a table, and the geometry grid stays as the FALLBACK for the pages A2S has not
covered -- which is most of them: 1,014 A2S outputs exist corpus-wide against ~3,300 pages.

WHAT A2S RETURNS, BY KIND
---------------------------
    table      caption, header[], rows[][], repeated_header
    equation   latex
    figure     the figure's own text content and labels

Each file is named `<chapter>-p<page>-b<block>.<run>.json`, so it is matched on the PAGE and the
BLOCK NUMBER -- the same `n` A2 assigned, which `join_agent_text` has already written onto the
element as `a2_block_n`. That makes the match exact rather than positional; nothing is matched
by guessing which table on the page was meant.
"""

import collections
import glob
import json
import os
import hindi_re as re
import unicodedata

_RUN_PRIORITY = {"adjudicated": 0, "retry3": 1, "retry2": 2, "retry1": 3, "runB": 4, "runA": 5}
_NAME_RE = re.compile(r"-p(\d+)-b(\d+)\.(\w+)\.json$")
# Words a layer line runs into a displayed equation (`where Z = ...`): not the sentence the
# equation sits in, so they do not stop the line being the equation's flat copy.
_LEAD_INS = {"where", "or", "and", "so", "thus", "hence", "then", "here", "with", "giving",
             "gives", "i", "e", "we", "get", "have", "obtain", "is", "that", "therefore"}


def a2s_files(chapter, steps_dir="steps"):
    """{(page, block): path} keeping the most-settled run for each block."""
    best = {}
    for path in glob.glob(os.path.join(steps_dir, "A2S", "out", f"{chapter}-p*-b*.json")):
        m = _NAME_RE.search(os.path.basename(path))
        if not m:
            continue
        key = (int(m.group(1)), int(m.group(2)))
        rank = _RUN_PRIORITY.get(m.group(3), 9)
        if key not in best or rank < best[key][0]:
            best[key] = (rank, path)
    return {k: v[1] for k, v in best.items()}


def _italic_words(els):
    """The italic fragments the page printed in these elements' runs, for re-applying to cells.

    A2S returns cells as plain strings, so every genus in a table came out upright --
    `(a) Chlamydomonas`, `Homo sapiens` -- although the book sets them in italic. The text layer
    knows which runs are italic; those fragments are matched back into the cells by text."""
    out = []
    for e in els:
        for r in e.get("runs") or []:
            t = re.sub(r"\s+", " ", r.get("t") or "").strip(" ,;:.")
            if r.get("i") and len(t) >= 3 and t not in out:
                out.append(t)
    return out


_SUB = str.maketrans("0123456789+-=()n", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₙ")
_SUP = str.maketrans("0123456789+-=()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")
_SYMBOLS = {r"\oplus": "⊕", r"\male": "♂", r"\female": "♀", r"\times": "×",
            r"\rightarrow": "→", r"\to": "→", r"\pm": "±", r"\%": "%", r"\frown": "",
            # BIO11L ch09: the enzyme-class reactions and the carbonic anhydrase equilibrium
            r"\longrightarrow": "→", r"\leftarrow": "←", r"\longleftarrow": "←",
            r"\rightleftharpoons": "⇌", r"\leftrightarrow": "↔", r"\displaystyle": "",
            r"\delta": "δ", r"\Delta": "Δ", r"\alpha": "α", r"\beta": "β", r"\gamma": "γ",
            r"\mu": "µ", r"\cdot": "·", r"\circ": "°", r"\ldots": "…", r"\cdots": "…"}
_SPACES = (r"\quad", r"\qquad", r"\,", r"\;", r"\:", r"\ ")


def _main_run(like):
    """The run whose colour MOST of the element's characters are printed in -- not its first:
    PHY11L ch06 p017's `or τ = 2î + 12ĵ + 10k̂` shared a layer block with the cyan end-of-
    example mark, took the mark's ink from the first run, and was typeset cyan."""
    runs = [r for r in (like.get("runs") or []) if r.get("t", "").strip()]
    if not runs:
        return {}
    weight = collections.Counter()
    for r in runs:
        weight[r.get("color")] += len(r["t"].strip())
    ink = weight.most_common(1)[0][0]
    return next(r for r in runs if r.get("color") == ink)


def latex_to_runs(latex, like):
    """Simple printed notation as text runs -- or None when the LaTeX is beyond that.

    Covers what NCERT sets inline: symbols, sub/superscripts whose characters have Unicode
    forms, `\\underline` / `\\overline` (as combining marks: G̲ superior ovary, G̅ inferior),
    `\\text` and `\\textbf`. A fraction, a root or a matrix returns None and the element keeps
    the text it had; printing half an equation is worse than printing the flat one.
    `\\overset{\\frown}{...}` -- the adhesion arc of a floral formula -- has no Unicode form and is
    dropped from the TEXT only; the node keeps the full LaTeX.
    """
    base = _main_run(like)
    runs, bold = [], [False]
    s, i = latex, 0

    def emit(t, b=None):
        if not t:
            return
        b = bold[0] if b is None else b
        if runs and runs[-1]["b"] == b:
            runs[-1]["t"] += t
        else:
            runs.append({"t": t, "b": b, "i": False, "sc": False, "script": None,
                         "color": base.get("color", "#231f20"), "size": base.get("size"),
                         "font": base.get("font")})

    def group(j):
        """(content, end) of the {...} group or single token starting at j."""
        while j < len(s) and s[j] == " ":
            j += 1
        if j < len(s) and s[j] == "{":
            depth, k = 0, j
            while k < len(s):
                depth += {"{": 1, "}": -1}.get(s[k], 0)
                if depth == 0:
                    return s[j + 1:k], k + 1
                k += 1
            raise ValueError("unbalanced")
        if j < len(s) and s[j] == "\\":
            m = re.match(r"\\[A-Za-z]+", s[j:])
            return m.group(0), j + len(m.group(0))
        return s[j:j + 1], j + 1

    def plain(t):
        if t.strip() in ("", r"\frown"):
            return ""
        out = latex_to_runs(t, like)
        if out is None:
            raise ValueError(t)
        return "".join(r["t"] for r in out)

    try:
        while i < len(s):
            c = s[i]
            if c in "_^":
                g, i = group(i + 1)
                t = plain(g)
                table = _SUB if c == "_" else _SUP
                if any(ch not in "0123456789+-=()n" for ch in t):
                    return None
                emit(t.translate(table))
                continue
            if c in "{}":
                i += 1
                continue
            if c != "\\":
                emit(c)
                i += 1
                continue
            sp_ = next((x for x in _SPACES if s.startswith(x, i)), None)
            if sp_:
                emit(" ")
                i += len(sp_)
                continue
            m = re.match(r"\\[A-Za-z]+", s[i:])
            if not m:
                return None
            cmd = m.group(0)
            i += len(cmd)
            if cmd in _SYMBOLS:
                emit(_SYMBOLS[cmd])
                # the space after a Greek letter's name only ends the name: `\delta P` is `δP`.
                # Arrows and floral symbols keep theirs (`A → B`, `⊕ ⚥ K₅`).
                if cmd in (r"\delta", r"\Delta", r"\alpha", r"\beta", r"\gamma", r"\mu") \
                        and s[i:i + 1] == " ":
                    i += 1
            elif cmd in (r"\text", r"\mathrm", r"\textbf", r"\mathbf"):
                g, i = group(i)
                emit(plain(g), b=cmd in (r"\textbf", r"\mathbf") or None)
            elif cmd in (r"\underline", r"\overline"):
                g, i = group(i)
                mark = "̲" if cmd == r"\underline" else "̅"
                emit("".join(ch + mark for ch in plain(g)))
            elif cmd == r"\overset":
                top, i = group(i)
                g, i = group(i)
                # A group drawn ON an atom is its side chain: the Lyases reaction (BIO11L ch09
                # p117) sets X and Y over C-C, read in line as `C(X)`. A bond stroke `|` or the
                # floral formula's adhesion arc carries no word and is dropped.
                t = plain(top).replace("|", "").strip()
                emit(plain(g) + ((t if t.startswith("(") and t.endswith(")") else f"({t})")
                                 if t else ""))
            elif cmd == r"\underset":
                below, i = group(i)
                g, i = group(i)
                # A name set under a formula: `CO₂` over `carbon dioxide` reads `CO₂ (carbon dioxide)`.
                t = plain(below).strip()
                emit(plain(g) + ((f" {t}" if t.startswith("(") and t.endswith(")") else f" ({t})")
                                 if t else ""))
            elif cmd in (r"\left", r"\right"):
                # Sized brackets print as their bracket: the logistic equation's
                # `rN\left(\frac{K - N}{K}\right)` reads `rN((K - N)/K)`. `\left.` prints nothing.
                while i < len(s) and s[i] == " ":
                    i += 1
                d = s[i:i + 1]
                if d == "\\":
                    m2 = re.match(r"\\[{}|]", s[i:])
                    if not m2:
                        return None
                    d = m2.group(0)[1:]
                    i += 1
                i += 1
                emit("" if d == "." else d)
            elif cmd == r"\frac":
                # A FRACTION IN LINE: `rate = δP/δt`. Flattened by the text layer it read `P rate =
                # δ t δ` (BIO11L ch09 p113) -- a slash keeps numerator and denominator whole.
                num, i = group(i)
                den, i = group(i)
                a, b = plain(num), plain(den)
                wrap = (lambda x: f"({x})" if re.search(r"[\s+\-]", x) else x)
                emit(f"{wrap(a)}/{wrap(b)}")
            elif cmd in (r"\xrightarrow", r"\xleftarrow", r"\xrightleftharpoons"):
                # An arrow with its condition set over (and under) it: the enzyme's name is
                # printed words and is kept, `⇌ (Carbonic anhydrase)`.
                labels = []
                while i < len(s) and s[i] == " ":
                    i += 1
                if i < len(s) and s[i] == "[":
                    k = s.index("]", i)
                    labels.append(plain(s[i + 1:k]))
                    i = k + 1
                g, i = group(i)
                labels.insert(0, plain(g))
                arrow = {r"\xrightarrow": "→", r"\xleftarrow": "←"}.get(cmd, "⇌")
                lab = ", ".join(x.strip() for x in labels if x.strip())
                emit(f" {arrow}" + (f" ({lab}) " if lab else " "))
            else:
                return None
    except ValueError:
        return None
    text = re.sub(r" {2,}", " ", "".join(r["t"] for r in runs)).strip()
    if not text:
        return None
    for r in runs:
        r["t"] = re.sub(r" {2,}", " ", r["t"])
    runs[0]["t"] = runs[0]["t"].lstrip()
    runs[-1]["t"] = runs[-1]["t"].rstrip()
    return [r for r in runs if r["t"]]


_CELL_SCRIPT = re.compile(r"([\^_])(?:\{([^{}]*)\}|([A-Za-z0-9+\-]))")


def cell_scripts(cell):
    """A2S cell text with `^`/`_` notation -> (plain text, sup/sub marks).

    A2S writes a superscript as `I^A` (BIO12L ch04 Table 4.2's blood-group alleles), and the
    cell went into the JSON, the Markdown and the page as the literal `I^A`. The cell keeps its
    printed letters, `IA`, and the script is a mark -- the same shape as a body's marks."""
    # A cell in LaTeX (`$[\mathrm{M}^{-1}\mathrm{L}^{3}]$`, PHY11L ch07's summary table) stays
    # LaTeX: its `^` and `_` are the formula's, and taking them out as marks left `M}-1`.
    if re.search(r"\$[^$]+\$", cell or ""):
        return cell, []
    out, marks, pos = [], [], 0
    for m in _CELL_SCRIPT.finditer(cell or ""):
        out.append(cell[pos:m.start()])
        at = sum(len(x) for x in out)
        t = m.group(2) if m.group(2) is not None else m.group(3)
        if t:
            out.append(t)
            marks.append({"from": at, "to": at + len(t),
                          ("sup" if m.group(1) == "^" else "sub"): True})
        pos = m.end()
    out.append((cell or "")[pos:])
    return "".join(out), marks


def cell_marks(grid, r, c, italics):
    """Marks for cell (r, c): its scripts, plus italic over the whole cell when the page printed
    its letters in italic (`cell_italics` holds the layer's fragments, `I A I A`, spaced and
    cased by the PDF's runs, so letters are compared). None for a cell without scripts -- its
    italics are set by fragment, as before."""
    got = next((x["marks"] for x in grid.get("cell_marks") or []
                if x.get("row") == r and x.get("col") == c), None)
    if not got:
        return None
    text = grid["cells"][r][c] or ""
    key = re.sub(r"[^a-z0-9]", "", text.lower())
    ital = bool(key) and any(key in re.sub(r"[^a-z0-9]", "", f.lower()) for f in italics or [])
    return ([{"from": 0, "to": len(text), "i": True}] if ital else []) + list(got)


def _table_from_cells(page, sp, box=None, claimed=()):
    """The page's text blocks that ARE this table, merged into one element -- or None.

    A table A2 saw has no text of its own in A2's output (A2S transcribes it), so nothing on the
    page carries its block number and nothing is of role `table`. Measured on BIO11L ch03 p036:
    exercise 10's Column I / Column II match table reached the render as a heading line plus a
    run-on paragraph -- `(a) Chlamydomonas (i) Moss (b) Cycas (ii) ...` -- while A2S held all
    four rows correctly. A block belongs to the table when every one of its words is a word of
    the transcribed cells; they are merged into the first, whose box grows to cover them all.
    """
    def words(s):
        return [w for w in re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).split() if w]
    cells = (sp.get("header") or []) + [c for r in (sp.get("rows") or []) for c in r]
    soup = set(words(" ".join(c for c in cells if c)))
    if not soup:
        return None
    els = page["elements_in_reading_order"]
    hits = [e for e in els
            if e["role"] in ("paragraph", "list", "side_note", "box")
            and len(words(e.get("text"))) >= 2 and set(words(e.get("text"))) <= soup]
    # ...and only blocks INSIDE the table A2 measured, none another read has filled. Every word of
    # `V = -G m1 m2 / r` is a word of PHY11L ch07's summary table (`G`, `m`, `r`), so the equation
    # half a page above it was taken as the table -- the equation vanished, and the table's rows
    # printed in its box. Where A2 gave no box, the old rule stands.
    hits = [e for e in hits if id(e) not in claimed
            and (box is None or not e.get("bbox_pt") or _cover(e["bbox_pt"], box) >= 0.5)]
    if not hits:
        return None
    first = hits[0]
    for k in ("bbox", "bbox_sheet", "bbox_pt"):
        if all(h.get(k) for h in hits):
            bs = [h[k] for h in hits]
            first[k] = [min(b[0] for b in bs), min(b[1] for b in bs),
                        max(b[2] for b in bs), max(b[3] for b in bs)]
    # The merged blocks are TABLE CELLS, not a caption: the table's text is its grid. Leaving the
    # joined text on the element made it the table's caption, and the whole table printed a
    # second time above itself in bold -- pushing the grid down onto exercise 11.
    first["cell_italics"] = _italic_words(hits)
    first["text"] = ""
    first["runs"] = []
    first.pop("line_boxes_pt", None)
    page["elements_in_reading_order"] = [e for e in els if not any(e is h for h in hits[1:])]
    return first


def _a2_block_box(chapter, page_no, block_n, steps_dir):
    """A2's measured box for block `block_n` on page `page_no`, in PDF points -- or None.
    A2 measures on its 200 dpi page image."""
    import glob as _glob
    # (the most settled read first, as the text join takes it -- sorted by name, `retry1` came
    # before `retry2`, and PHY11L ch08 p005's corrected box for b8 was never used: the strain
    # derivation was measured on the ΔL rows above it)
    paths = sorted(_glob.glob(os.path.join(steps_dir, "A2", "out",
                                           f"{chapter}-p{page_no:03d}.*.json")),
                   key=lambda p_: _RUN_PRIORITY.get(os.path.basename(p_).split(".")[-2], 9))
    for p in paths:
        try:
            with open(p, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        for b in data.get("blocks") or []:
            if b.get("n") == block_n and len(b.get("bbox") or []) == 4:
                return [v * 72.0 / 200.0 for v in b["bbox"]]
    return None


def _a2_has_block(chapter, page_no, block_n, steps_dir):
    """Whether the page's most settled A2 read still lists block `block_n` (True with no read)."""
    import join_agent_text
    p = join_agent_text.best_a2_path(chapter, page_no, steps_dir)
    if not p:
        return True
    try:
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return True
    return any(b.get("n") == block_n for b in data.get("blocks") or [])


def _a2_block_text(chapter, page_no, block_n, steps_dir):
    """A2's text for block `block_n` on page `page_no` (its most settled read), or ''."""
    import join_agent_text
    p = join_agent_text.best_a2_path(chapter, page_no, steps_dir)
    if not p:
        return ""
    try:
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return ""
    return next((b.get("text") or "" for b in data.get("blocks") or [] if b.get("n") == block_n), "")


_ROW_WORDS = re.compile("\\\\text\\{([^{}]*[\u0900-\u097f][^{}]*)\\}")


def _words_out_of_formula(latex, near):
    """(latex, words) without the words A2 reads as blocks of their own (`near`: the blocks before
    and after). PHY12LH ch10 p005 sets `और` and `तथा` on rows between two formulas; A2S took them
    into both, so each printed two and three times over; p011's (10.13) carried the whole sentence
    above it. A word on the formula's own row, after it, stays."""
    def lets(t):
        return re.sub(r"[\W_]", "", t or "")
    near = [lets(t) for t in near]
    m = re.fullmatch(r"\s*\\begin\{(aligned|gathered|align\*?|array)\}(\{[lcr]+\})?(.*)\\end\{\1\}\s*", latex, re.S)
    words, rows = [], None
    if m and "\\begin" not in m.group(3):
        rows = [r for r in re.split(r"\\\\(?:\[[^\]]*\])?", m.group(3)) if r.strip()]
        keep = []
        for r in rows:
            said = "".join(_ROW_WORDS.findall(r))
            rest = re.sub(r"[\s&,~]|\\[;,!: ]|\\q?quad", "", _ROW_WORDS.sub("", r))
            w = lets(said)
            if w and not rest and (w in near or len(said.split()) == 1):
                words.append(said.strip())
            elif len(w) >= 20 and rest and any(all(lets(x) in t for x in _ROW_WORDS.findall(r)) for t in near):
                pass                                  # the sentence above, with its own formula
            else:
                keep.append(r)
        if not keep:
            return latex, []
        if len(keep) == len(rows):
            rows = None
        elif len(keep) == 1:
            latex = re.sub(r"^(?:\s|&|\\q?quad)+", "", keep[0]).replace("&", "").strip()
        else:
            latex = "\\begin{aligned}%s\\end{aligned}" % " \\\\ ".join(keep)
    lead = re.match(r"\s*\\text\{\s*([^{}]*[\u0900-\u097f][^{}]*?)\s*\}\s*(?:\\q?quad|\\[;,: ]|~|\s)*", latex)
    if lead and near and lets(lead.group(1)) == near[0] and latex[lead.end():].strip():
        words.append(lead.group(1))
        latex = latex[lead.end():].strip()
    return latex, words


_GREEK_TEX = {c: g for g, names in (
    ("α", "alpha"), ("β", "beta"), ("γ", "gamma"), ("δ", "delta"), ("ε", "varepsilon epsilon"), ("θ", "theta"),
    ("λ", "lambda"), ("μ", "mu"), ("ν", "nu"), ("π", "pi"), ("ρ", "rho"), ("σ", "sigma"), ("τ", "tau"),
    ("φ", "phi varphi"), ("ω", "omega"), ("Φ", "Phi"), ("Δ", "Delta"), ("Ω", "Omega")) for c in names.split()}


def _own_rows(latex, later, texts):
    """A HINDI FORMULA'S OWN ROWS. A2's box for a formula reaches over the next row, and A2S read
    that too: PHY12LH ch08 p008's `λ = ...` came with `तथा 1/T = ...` and `(b) E₀ = B₀c ...`, the
    next equation's and the next paragraph's, and all three printed over each other. A row that a
    later equation (`later`: their LaTeX) or a neighbouring text block has is left to it."""
    import unicodedata

    def key(t):
        t = re.sub(r"\\([A-Za-z]+)", lambda m: _GREEK_TEX.get(m.group(1), m.group(0)), t or "")
        t = unicodedata.normalize("NFKC", _flatten_latex(re.sub(r"\\q?quad|\\sin\b", lambda m: "sin" if "sin" in m.group() else " ", t)))
        # (ch06 p006's `= 3π × 10⁻⁷ Wb` went as a copy of the next formula's `= -3π × 10⁻⁷ Wb`)
        t = re.sub(r"[-\u2212\u2013]", "minus", re.sub(r"\\[A-Za-z]+", "", t))
        return re.sub(r"[\W_]", "", t)
    m = re.fullmatch(r"\s*\\begin\{(aligned|gathered|align\*?|array)\}(\{[lcr]+\})?(.*)\\end\{\1\}\s*", latex or "", re.S)
    if not m or "\\begin" in m.group(3):
        return latex
    split = lambda t: [r for r in re.split(r"\\\\(?:\[[^\]]*\])?", t) if r.strip()]
    rows = split(m.group(3))
    theirs = {key(r) for t in later for r in split(re.sub(r"\\(?:begin|end)\{[a-z*]+\}(?:\{[lcr]+\})?", "", t or ""))}
    texts = [key(t) for t in texts]
    keep = [r for i, r in enumerate(rows) if not (len(key(r)) >= 4 and (
        # (a later formula's rows are read at this one's END: ch01 p026 has two formulas of the same
        # first row, `= 10\u207b\u2075 C / ...`, and the first lost it)
        key(r) in theirs and all(key(x) in theirs or len(key(x)) < 4 or any(
            t.startswith(key(x)) or t.endswith(key(x)) for t in texts) for x in rows[i:])
        or any(t.startswith(key(r)) or t.endswith(key(r)) for t in texts)))]
    if not keep or len(keep) == len(rows):
        return latex
    if len(keep) == 1:
        return re.sub(r"^(?:\s|&|\\q?quad)+", "", keep[0]).replace("&", "").strip()
    return "\\begin{%s}%s%s\\end{%s}" % (m.group(1), m.group(2) or "", " \\\\ ".join(keep), m.group(1))


def _strip_prose_lead(latex, prose):
    """`latex` without a leading `\\text{...}` that repeats `prose` (the block before it).

    A2S read PHY11L ch03 p018's summary equation with the line above it, `\\text{In component
    form, we have : } a = a_x i + ...` -- and that line is A2's own paragraph too, so it printed
    twice: once as prose and once, shrunk with the formula, over it."""
    import join_agent_text
    m = re.match(r"\s*\\text\{([^{}]*)\}\s*(?:\\\\\s*)?", latex or "")
    if not m or not join_agent_text._norm(m.group(1)):
        return latex
    lead, p = join_agent_text._norm(m.group(1)), join_agent_text._norm(prose)
    if p and (p == lead or p.endswith(lead)):
        return latex[m.end():]
    return latex


def _cover(a, b):
    """The share of element box `a` that lies inside A2's box `b`."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    return ix * iy / area


def _flatten_latex(tex):
    """`= (\\pm 0.01/9.89) \\times 100 \\% \\\\ = \\pm 0.1 \\%` -> `= (± 0.01/9.89) × 100 % = ± 0.1 %`."""
    t = tex or ""
    for a, b in (("\\pm", "±"), ("\\times", "×"), ("\\%", "%"), ("\\\\", " "), ("\\,", " "),
                 ("\\ ", " "), ("\\cdot", "·"), ("\\pi", "π"), ("&", "")):
        t = t.replace(a, b)
    t = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"\1/\2", t)
    t = re.sub(r"\\(?:text|mathrm|mathbf|left|right)\b", "", t)
    t = re.sub(r"\\begin\{[a-z*]+\}|\\end\{[a-z*]+\}", "", t)
    t = re.sub(r"[{}]", "", t)
    return re.sub(r"\s+", " ", t).strip()


_MATH_WORDS = {"sin", "cos", "tan", "cot", "sec", "log", "exp", "lim", "max", "min", "cosec"}


def _has_word(t):
    """A word of three letters that is not a function's name (`For`, yes; `cos`, no)."""
    return any(w.lower() not in _MATH_WORDS for w in re.findall(r"[A-Za-z]{3,}", t or ""))


def _end_above_equations(page, stats):
    """A paragraph whose words all fit above an equation inside its box ends above it.

    PHY11O ch10 p006's `(a) From Eq. (10.6), absolute pressure` is one printed line, but the
    layer block it took held the four lines of `P = Pa + ρgh ...` under it as well: its box ran
    84pt deep over the equation, and the render, reading the equation as overlapping the prose
    above, set the formula up into that line. Text short enough for the rows above the equation
    (at about two characters per point of width over the type size) is all above it."""
    pw, ph = page["page_width_pt"], page["page_height_pt"]
    sw, sh = page.get("sheet_pt") or (pw, ph)
    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
    order = page["elements_in_reading_order"]
    eqs = [q["bbox_pt"] for q in order if q.get("latex") and q.get("bbox_pt")]
    for e in order:
        eb = e.get("bbox_pt")
        if not eb or e.get("latex") or e.get("role") not in ("paragraph", "list"):
            continue
        size = float(e.get("size_pt") or e.get("print_size_pt") or 10.0)
        # (never under the type: PHY11O ch04 p019's `15. If an object ...` measured a 5pt pitch
        # off its inline-maths glyph rows, and its one-line formula seemed to run on under it)
        pitch = max(float(e.get("line_pitch_pt") or 0), size * 1.1)
        inside = [q for q in eqs if q[1] > eb[1] + 0.8 * size and q[3] <= eb[3] + 2
                  and min(q[2], eb[2]) - max(q[0], eb[0]) > 0.5 * (q[2] - q[0])]
        # ...or one that BEGINS BESIDE its first line and runs on under it: PHY11L ch03 p018's
        # `a = ax î + ay ĵ + az k̂` is set on the row of `In component form, we have :`, with
        # `where, ax = ...` under both, and the sentence's box ran 36pt deep over the formula
        beside = [q for q in eqs if eb[1] - 6 <= q[1] <= eb[1] + 0.8 * size
                  and q[3] > eb[1] + 1.6 * pitch and q[3] <= eb[3] + 2
                  and min(q[2], eb[2]) - max(q[0], eb[0]) > 0]
        if not inside and not beside:
            continue
        top = min(q[1] for q in inside) if inside else eb[1] + pitch
        # ...only when its words ARE above: PHY11L ch13 p007's layer block is `x(t) = A cos (2π
        # t/T + π/4)` and then `For T = 4 s,` UNDER it -- clipped to the top row, the sentence
        # was printed on the formula's row
        worded = [ln["bbox_pt"] for ln in e.get("line_boxes_pt") or []
                  if ln.get("bbox_pt") and _has_word(ln.get("text"))]
        if worded and min(w[1] for w in worded) > top - 2:
            continue
        rows = max(1, round((top - eb[1]) / pitch))
        per_row = (eb[2] - eb[0]) / (size * 0.5)
        if len((e.get("text") or "").strip()) > rows * per_row:
            continue
        y1 = top - 1.0
        e["bbox_pt"] = [eb[0], eb[1], eb[2], y1]
        e["bbox"] = [round(eb[0] / pw, 4), round(eb[1] / ph, 4), round(eb[2] / pw, 4), round(y1 / ph, 4)]
        e["bbox_sheet"] = [round((eb[0] + dx) / sw, 4), round((eb[1] + dy) / sh, 4),
                           round((eb[2] + dx) / sw, 4), round((y1 + dy) / sh, 4)]
        e["line_count"] = rows
        if e.get("line_boxes_pt"):
            e["line_boxes_pt"] = [ln for ln in e["line_boxes_pt"]
                                  if ln.get("bbox_pt") and ln["bbox_pt"][3] <= top + 1]
        stats["paragraphs_ended_above_equation"] = stats.get("paragraphs_ended_above_equation", 0) + 1
    # A ONE-LINE PARAGRAPH ENDS WHERE A FORMULA ON ITS ROW BEGINS: PHY11O ch04 p019's `15. If an
    # object is moving in a plane with constant acceleration` and its `a = |a| = √(ax² + ay²)`
    # share a row, the sentence's box ran the full measure under the formula, and its words,
    # justified out to it, printed over the formula.
    for e in order:
        eb = e.get("bbox_pt")
        if not eb or e.get("latex") or e.get("role") not in ("paragraph", "list"):
            continue
        size = float(e.get("size_pt") or e.get("print_size_pt") or 10.0)
        if eb[3] - eb[1] > 1.8 * size:
            continue
        right = [q for q in eqs if eb[0] + 40 < q[0] < eb[2] and q[3] - q[1] < 2.4 * size
                 and min(q[3], eb[3]) - max(q[1], eb[1]) >= 0.6 * min(q[3] - q[1], eb[3] - eb[1])]
        if right:
            x1 = min(q[0] for q in right) - 2.0
            e["bbox_pt"] = [eb[0], eb[1], x1, eb[3]]
            e["bbox"] = [round(eb[0] / pw, 4), round(eb[1] / ph, 4), round(x1 / pw, 4), round(eb[3] / ph, 4)]
            e["bbox_sheet"] = [round((eb[0] + dx) / sw, 4), round((eb[1] + dy) / sh, 4),
                               round((x1 + dx) / sw, 4), round((eb[3] + dy) / sh, 4)]
            stats["lines_ended_at_formula"] = stats.get("lines_ended_at_formula", 0) + 1


def _rows_read_twice(page, stats):
    """A display's first or last row that is also the last or first line of the text beside it.

    The text reader ends its block on `= 1.4924 × 10⁻¹⁰ J` and the equation reader, whose crop
    reaches a line either side, transcribes the same row again: PHY12LH ch13 p006 printed both
    rows twice, and the fraction between them was squeezed to half size to make room."""
    import join_agent_text
    sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")

    def plain(t):
        t = re.sub(r"\\(?:begin|end)\{[a-z*]+\}(?:\{[lrc ]+\})?", "", t or "")
        t = re.sub(r"\\(?:text|mathrm|mathbf|mathit|textstyle|displaystyle|left|right|[,;:!])", "", t)
        t = t.replace("\\times", "x").replace("×", "x").translate(sup)
        # (as a bag: `{}_2^4` and `{}^4_2` are one nuclide written in two orders)
        return "".join(sorted(c for c in t.lower() if c.isalnum()))
    order = page["elements_in_reading_order"]
    texts = [e for e in order if not e.get("latex") and e.get("text_source") == "a2-agent"
             and e.get("bbox_pt") and (e.get("text") or "").strip()]
    texts += [e for e in order if e.get("latex") and e.get("bbox_pt") and (e.get("text") or "").strip()]
    leads = page.pop("_eq_leads", None) or {}

    def bare(t):
        for w in join_agent_text._EQ_LEADS:
            t = re.sub(r"^\s*(?:\\text\{\s*)?" + re.escape(w) + r"\s*\}?\\?\s*", "", t)
        return plain(t)
    for q in order:
        tex = q.get("latex") or ""
        m = re.fullmatch(r"\s*\\begin\{(aligned|gathered|align\*?)\}(.*)\\end\{\1\}\s*", tex, re.S)
        if not m or not q.get("bbox_pt") or "\\begin" in m.group(2):
            continue
        rows = re.split(r"\\\\(?:\[[^\]]*\])?", m.group(2))
        rows = [r for r in rows if r.strip()]
        qb = q["bbox_pt"]
        near = [e for e in texts if e is not q and min(e["bbox_pt"][2], qb[2]) - max(e["bbox_pt"][0], qb[0]) > 0]
        up = max((e for e in near if e["bbox_pt"][1] < qb[1]), key=lambda e: e["bbox_pt"][3], default=None)
        dn = min((e for e in near if e["bbox_pt"][1] > qb[1]), key=lambda e: e["bbox_pt"][1], default=None)
        n0 = len(rows)
        if up is not None and len(rows) > 1:
            last = plain(up["text"].strip().split("\n")[-1])
            if len(last) >= 4 and plain(rows[0]) == last:
                rows = rows[1:]
        if dn is not None and len(rows) > 1:
            first = plain((dn.get("latex") or dn["text"]).strip().split("\n")[0])
            if len(first) >= 4 and first in (plain(rows[-1]), bare(rows[-1])):
                rows = rows[:-1]
        if len(rows) == n0:
            continue
        q["latex"] = (rows[0].replace("&", "").strip() if len(rows) == 1 else
                      "\\begin{%s}%s\\end{%s}" % (m.group(1), " \\\\ ".join(rows), m.group(1)))
        # (the plain text holds the same rows, one a line)
        body = (q.get("text") or "").split("\n")
        if len(body) == n0:
            cut = 1 if plain(body[0]) != plain(rows[0]) else 0
            q["text"] = "\n".join(body[cut:cut + len(rows)])
        stats["equation_rows_read_twice"] = stats.get("equation_rows_read_twice", 0) + n0 - len(rows)
    for q in order:
        w = leads.get(q.get("a2_block_n")) if q.get("latex") else None
        if w and re.ACTIVE:              # (a Hindi book's word keeps its own place, see the build)
            page.setdefault("_lead_words", []).append((q, w))
            continue
        if w and w not in q["latex"] and "\\begin" not in q["latex"]:
            q["latex"] = "\\text{" + w + " }" + q["latex"]
            q["text"] = w + " " + (q.get("text") or "")


def apply_agent_special(layout, chapter, steps_dir="steps"):
    """Merge A2S transcriptions into `layout`, in place. Returns counts."""
    stats = {"files": 0, "tables": 0, "equations": 0, "figures": 0, "unmatched": 0}
    # THE EXAMPLE MARKERS SURVIVE THE JOIN. The ◀ that closes an answer stands at the end of its
    # last line, and an equation box measured to that line takes the glyph in with its row:
    # PHY11L ch12 p011's `= 45 × 8.31 = 374 J.` lost its ◀. Kept aside here for
    # `build_chapter_json._with_markers`, which draws each one at its own box.
    for page in layout.get("pages") or []:
        page["_marker_els"] = [dict(e) for e in page.get("elements_in_reading_order") or []
                               if (e.get("text") or "").strip() in ("▶", "⊳")]
    files = a2s_files(chapter, steps_dir)
    stats["files"] = len(files)
    if not files:
        layout["special_join"] = stats
        return stats

    claimed = set()                       # elements an A2S read has already filled, this pass
    seen_eq = {}                          # (page, LaTeX) -> A2 box, every equation read applied
    for (page_no, block_n), path in sorted(files.items()):
        if page_no < 1 or page_no > len(layout["pages"]):
            stats["unmatched"] += 1
            continue
        page = layout["pages"][page_no - 1]
        try:
            with open(path, encoding="utf-8") as fh:
                sp = json.load(fh)
        except (OSError, json.JSONDecodeError):
            stats["unmatched"] += 1
            continue
        # A BLOCK THE SETTLED READ DROPPED IS GONE. PHY12L ch07 p003's retry2 folds the *
        # footnote's formula (runA's block 18) into the footnote line as inline maths; its A2S
        # read was still placed at runA's box and printed a second, small copy at the right.
        if not sp.get("box_pt") and not _a2_has_block(chapter, page_no, block_n, steps_dir):
            stats["dropped_block_reads_skipped"] = stats.get("dropped_block_reads_skipped", 0) + 1
            continue

        # An adjudicated read may carry `box_pt`, the block's true box in points, when A2's box
        # was misplaced (PHY11L ch02 p005 b23 sat on the equation above it); it stands in for A2's.
        kind = (sp.get("kind") or "").lower()
        # A PARAGRAPH TRANSCRIBED AS AN EQUATION was joined as the paragraph it is
        # (`join_agent_text.prose_from_latex`, PHY11O ch10 p008's `is the same. If area ...`);
        # placed again as an equation it printed a second, tiny copy over the first
        import book_design as _bd
        import join_agent_text as _jat
        if (kind == "equation" and not _bd.is_measured(chapter.split("-ch")[0])
                and (_jat.prose_from_latex(sp.get("latex"))
                     or _jat.labelled_rows_from_latex(sp.get("latex")))):
            stats["prose_equations_skipped"] = stats.get("prose_equations_skipped", 0) + 1
            continue
        # A READ OF PROSE IS NO EQUATION. A2S given a clipped crop under PHY11L ch08 p008's
        # (8.x) transcribed what it saw -- `2 \\ \text{wire} \\ \text{This work is stored in the
        # wire in the form o}` -- and said so ("CLIPPED ... mostly not an equation"); set as the
        # equation, the sentence printed twice, the copy over the paragraph's first line. An
        # equation read whose \text{} words (three or more) the page's own prose already holds
        # is skipped.
        if kind == "equation":
            # (one \text{} of FIVE words or more, word for word in the prose: `\text{Average
            # speed} = \frac{\text{Total path length}}{\text{Total time interval}}`, PHY11O ch03
            # p004's (3.2), is a formula in words, and its `total time interval` is also prose)
            _segs = [re.findall(r"[A-Za-z]{2,}", g)
                     for g in re.findall(r"\\text\{([^{}]*)\}", sp.get("latex") or "")]
            _segs = [g for g in _segs if len(g) >= 5]
            # (only a read that is MOSTLY words: PHY11L ch14 p016's `\nu_1 = \frac{v}{\lambda_1}
            # = \frac{v}{4L} \quad \text{(pipe closed at one end)}` is a formula with a remark,
            # and the remark's words are also prose on that page -- skipped, the formula was lost)
            _math = re.sub(r"\\text\{[^{}]*\}|\\[A-Za-z]+|[\s{}^_\\]", "", sp.get("latex") or "")
            if _segs and len(_math) < 8:
                _prose = re.sub(r"[^a-z ]+", " ", " ".join(
                    (e.get("text") or "") for e in page["elements_in_reading_order"]
                    if e.get("text_source") == "a2-agent").lower())
                _prose = re.sub(r"\s+", " ", _prose)
                if any(" ".join(w.lower() for w in g) in _prose for g in _segs):
                    stats["prose_equation_reads_skipped"] = stats.get(
                        "prose_equation_reads_skipped", 0) + 1
                    # ...with the place the figure join gathered for it (the layer's `wire`)
                    page["elements_in_reading_order"] = [
                        e for e in page["elements_in_reading_order"]
                        if not (e.get("a2_block_n") == block_n and e.get("a2_kind") == "equation"
                                and not e.get("latex") and len(e.get("text") or "") < 40)]
                    continue
        # ONE EQUATION, ONE READ. A2 can box a block on the equation above its own: PHY11L ch02
        # p005's b23 box sat on the lower half of `x = v-bar t = ...`, A2S faithfully read that
        # equation again, and the page printed it twice, one copy over the other. A second read
        # on a page with the same LaTeX as an earlier one is skipped and flagged for a re-read.
        if kind == "equation" and sp.get("latex"):
            key = (page_no, re.sub(r"\s+", "", sp["latex"]))
            # ...but the SAME equation may print twice on purpose -- PHY11L ch02 p007 sets
            # `y = y0 + v0 t + 1/2 a t^2` in both its first and second method -- so only a read
            # whose A2 box sits on the earlier one's (within 30pt) is a misplaced re-read.
            here = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            earlier = seen_eq.get(key)
            if earlier is not None and (here is None or earlier is None or (
                    min(here[2], earlier[2]) - max(here[0], earlier[0]) > 0
                    and max(here[1] - earlier[3], earlier[1] - here[3]) < 30)):
                stats["duplicate_equation_reads"] = stats.get("duplicate_equation_reads", 0) + 1
                stats.setdefault("duplicate_equation_blocks", []).append(f"p{page_no:03d}-b{block_n}")
                continue
            seen_eq[key] = here
        target = next((e for e in page["elements_in_reading_order"]
                       if e.get("a2_block_n") == block_n), None)
        # PROSE A2 DEFERRED FOR ITS INLINE MATHS. A2 sends a whole sentence to A2S when it
        # carries a barred or stacked symbol; A2S returns it as `box` (or `paragraph`) TEXT with
        # the maths as inline `$...$`. Nothing took that kind, and the prose had no other source
        # -- A2's own text is empty -- so `where v-bar_x^2 is the average of v_x^2. Now the gas` and
        # `where v is the speed and v-bar^2 denotes the mean of the squared speed. Thus` were lost
        # from PHY11L ch12 p006. The read fills its block's element, else the layer block under
        # A2's box, else a paragraph of its own at A2's box.
        if kind in ("box", "paragraph", "list") and (sp.get("text") or "").strip():
            box = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            order = page["elements_in_reading_order"]
            if box:
                pool = [e for e in order if id(e) not in claimed and e.get("bbox_pt")
                        and e.get("role") in ("paragraph", "list", "box")
                        and e.get("text_source") != "a2-agent" and not e.get("latex")]
                scored = sorted(((_cover(e["bbox_pt"], box), k) for k, e in enumerate(pool)),
                                reverse=True)
                # (only a block taken from under A2's box is reshaped to it: an element the text
                # join already measured keeps its lines -- clipped to A2's estimate, PHY11O ch08
                # p008's `We assume that the entire earth ...` kept one of its three)
                if target is None and scored and scored[0][0] >= 0.5:
                    target = pool[scored[0][1]]
                    if target is not None and target.get("bbox_pt"):
                        # ...and every other layer piece under A2's box is that sentence too: ch12
                        # p006's `where v is the speed and`, `v2`, `denotes the mean` and `of the
                        # squared speed. Thus` are four layer blocks, the read took the last, and
                        # its two lines of text were set in that one line's box
                        # (worded pieces only: the glyphs of `P = n m v_x^2` (12.12) on the row above
                        # are no part of the sentence, and with them the box rose over the equation)
                        rest = [pool[k] for c, k in scored if c >= 0.5 and pool[k] is not target
                                and re.search(r"[A-Za-z]{3,}", pool[k].get("text") or "")]
                        # ...and a worded piece on the target's own ROW, within A2's width: A2's
                        # box is an estimate, and PHY11L ch07 p007's `For h/R_E << 1, using
                        # binomial expression,` (the layer's `For 1` and `h << , using binomial
                        # expression, R`) sat under its lower edge -- the sentence was set in
                        # `For 1`'s 0.08-wide box and the other piece printed beside it again
                        _tb = target["bbox_pt"]
                        rest += [e for e in pool if e is not target and not any(e is r for r in rest)
                                 and re.search(r"[A-Za-z]{3,}", e.get("text") or "")
                                 and min(e["bbox_pt"][3], _tb[3]) - max(e["bbox_pt"][1], _tb[1])
                                 >= 0.5 * min(e["bbox_pt"][3] - e["bbox_pt"][1], _tb[3] - _tb[1])
                                 and e["bbox_pt"][0] >= box[0] - 10 and e["bbox_pt"][2] <= box[2] + 10]
                        # ...and a layer block deeper than the sentence holds more than it: ch12
                        # p006's layer gave `P = n m vx2 (12.12)` and `where vx2 is the average of`
                        # as one block, and the sentence's box covered the equation above it
                        tb = target["bbox_pt"]
                        deep = (tb[3] - tb[1]) > (box[3] - box[1]) + 6
                        if rest or deep:
                            bs = [tb] + [e["bbox_pt"] for e in rest]
                            eb = [min(b[0] for b in bs), min(b[1] for b in bs),
                                  max(b[2] for b in bs), max(b[3] for b in bs)]
                            # (merged or deep, never past A2's own rows)
                            _c = [max(eb[1], box[1] - 4), min(eb[3], box[3] + 4)]
                            # (unless that leaves less than a line: A2's rows are an estimate)
                            if _c[1] - _c[0] >= 6:
                                eb[1], eb[3] = _c
                            pw, ph = page["page_width_pt"], page["page_height_pt"]
                            sw, sh = page.get("sheet_pt") or (pw, ph)
                            dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                            target["bbox_pt"] = eb
                            target["bbox"] = [round(eb[0] / pw, 4), round(eb[1] / ph, 4),
                                              round(eb[2] / pw, 4), round(eb[3] / ph, 4)]
                            target["bbox_sheet"] = [round((eb[0] + dx) / sw, 4), round((eb[1] + dy) / sh, 4),
                                                    round((eb[2] + dx) / sw, 4), round((eb[3] + dy) / sh, 4)]
                            target["line_count"] = max(1, round(
                                (eb[3] - eb[1]) / float(target.get("line_pitch_pt") or 12.0)))
                            target.pop("line_boxes_pt", None)
                            for e in rest:
                                order.remove(e)
                            stats["prose_read_pieces_merged"] = stats.get("prose_read_pieces_merged", 0) + len(rest)
            # ...else the layer block NEAR A2's box that prints the read's words: A2's estimate
            # for PHY11O ch08 p009's `For h/R_E << 1, using binomial expression,` sat 60pt above
            # the line, the read was set at the estimate, squeezed over `can expand the RHS of
            # Eq. (8.14)`, and the layer's own copy (`h R << , using binomial expression,`)
            # printed under it as well
            if target is None and box:
                rw = set(re.findall(r"[a-z]{3,}", (sp.get("text") or "").lower()))
                near = []
                for e in order:
                    eb = e.get("bbox_pt")
                    if (id(e) in claimed or not eb or e.get("text_source") == "a2-agent"
                            or e.get("latex") or e.get("role") not in ("paragraph", "list", "box")):
                        continue
                    ew = re.findall(r"[a-z]{3,}", (e.get("text") or "").lower())
                    if len(ew) < 2 or sum(w in rw for w in ew) < 0.8 * len(ew):
                        continue
                    if min(eb[2], box[2]) - max(eb[0], box[0]) <= 0:
                        continue
                    dist = max(eb[1] - box[3], box[1] - eb[3], 0)
                    if dist <= 72:
                        near.append((dist, e))
                if near:
                    target = min(near, key=lambda t: t[0])[1]
            if target is None and box:
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page.get("sheet_pt") or (pw, ph)
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                like = next((e for e in order if e.get("role") == "paragraph"
                             and e.get("text_source") == "a2-agent"), {})
                target = {"role": "paragraph", "a2_block_n": block_n, "bbox_pt": list(box),
                          "bbox": [round(box[0] / pw, 4), round(box[1] / ph, 4),
                                   round(box[2] / pw, 4), round(box[3] / ph, 4)],
                          "bbox_sheet": [round((box[0] + dx) / sw, 4),
                                         round((box[1] + dy) / sh, 4),
                                         round((box[2] + dx) / sw, 4),
                                         round((box[3] + dy) / sh, 4)],
                          "layout_source": "a2-agent", "size_rel": 1.0,
                          "column": like.get("column", "side")}
                for k_ in ("font", "size_pt", "color", "print_font", "print_size_pt",
                           "line_pitch_pt"):
                    if like.get(k_) is not None:
                        target[k_] = like[k_]
                # in reading order after the last block above it in its own column
                above = [i for i, e in enumerate(order) if e.get("bbox_pt")
                         and min(e["bbox_pt"][2], box[2]) - max(e["bbox_pt"][0], box[0]) > 0
                         and e["bbox_pt"][3] <= box[1] + 4]
                order.insert((max(above, key=lambda i: order[i]["bbox_pt"][3]) + 1)
                             if above else len(order), target)
            if target is not None:
                claimed.add(id(target))
                import join_agent_text as _jt
                text, forced = _jt.strip_script_markup(re.sub(r"[ \t]+", " ", sp["text"].strip()))
                target["text"] = text
                target["runs"] = [{"t": text, "b": False, "i": False, "sc": False,
                                   "script": None}]
                if forced:      # `R_{E}` written out in an adjudicated read
                    _jt._force_scripts(target, forced)
                target["text_source"] = "a2s-agent"
                target["special_source"] = "a2s-agent"
                target.pop("line_boxes_pt", None)
                stats["prose_reads"] = stats.get("prose_reads", 0) + 1
            else:
                stats["unmatched"] += 1
            continue
        if target is None:
            # The block may not have survived as its own element -- a table's caption is merged
            # with its rows, a figure's label is absorbed into the artwork. Fall back to the
            # element of the right KIND on that page, which is unambiguous when there is one.
            want = {"table": "table", "equation": "paragraph", "figure": "figure"}.get(kind)
            cands = [e for e in page["elements_in_reading_order"] if e["role"] == want]
            # ...and with TWO tables on the page, the one under A2's own box. BIO11L ch09 p109
            # prints Tables 9.4 and 9.5; the second is cut as a picture, so one `table` element
            # stood on the page and BOTH reads fell back to it -- 9.5's `Protein | Functions`
            # rows overwrote 9.4's `Component | % of the total cellular mass`. A read takes the
            # element its measured box covers (a table typed as a picture included), never one
            # another read has filled; the single-candidate rule stands when A2 gave no box.
            box = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            if box:
                pool = [e for e in page["elements_in_reading_order"]
                        if id(e) not in claimed and e.get("bbox_pt")
                        and (e["role"] == want or (kind == "table" and e["role"] == "figure"))]
                # AN EQUATION NEVER TAKES A2's PROSE. PHY11L ch01 p006's 9.89 g equation covered
                # the sentence `Similarly, the relative error in 9.89 g is` best and replaced it;
                # its own line was the layer's `= (± 0.01/9.89) ...`. (Unmeasured books only.)
                import book_design
                if kind == "equation" and not book_design.is_measured(chapter.split("-ch")[0]):
                    pool = [e for e in pool if e.get("text_source") != "a2-agent"]
                    # ...nor a gathered copy that still holds prose (`the relative error in
                    # 9.89 g = ...`): the equation's own line has no words of four letters
                    bare = [e for e in pool
                            if len(re.findall(r"[A-Za-z]{4,}", e.get("text") or "")) < 2]
                    if any(_cover(e["bbox_pt"], box) >= 0.3 for e in bare):
                        pool = bare
                scored = sorted(((_cover(e["bbox_pt"], box), k) for k, e in enumerate(pool)),
                                reverse=True)
                target = pool[scored[0][1]] if scored and scored[0][0] >= 0.3 else None
            else:
                cands = [e for e in cands if id(e) not in claimed]
                target = cands[0] if len(cands) == 1 else None
        if target is None and kind == "table":
            target = _table_from_cells(page, sp, (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir)),
                                       claimed)
        # A TABLE WITH NOTHING ON THE PAGE TO HOLD IT stands at A2's own box. PHY11L ch07's
        # summary table (p014) has no text-layer block of its own; dropped, the chapter lost it.
        if target is None and kind == "table" and (sp.get("header") or sp.get("rows")):
            box = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            if box:
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page["sheet_pt"]
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                # ...or rather at the PANEL the page draws for it, where there is one: A2's box
                # ended at y 0.899 and the frame at 0.918, and the cut picture lost its last row
                # (`... (vector)`). A drawn panel holding most of the estimate is the table.
                area_b = max((box[2] - box[0]) * (box[3] - box[1]), 1e-6)
                best = None
                for dc in page.get("decor") or []:
                    q = dc.get("bbox")
                    if dc.get("kind") != "panel" or not q:
                        continue
                    q = [q[0] * sw - dx, q[1] * sh - dy, q[2] * sw - dx, q[3] * sh - dy]
                    ix = min(box[2], q[2]) - max(box[0], q[0])
                    iy = min(box[3], q[3]) - max(box[1], q[1])
                    aq = (q[2] - q[0]) * (q[3] - q[1])
                    if ix > 0 and iy > 0 and ix * iy >= 0.8 * area_b and aq <= 1.6 * area_b:
                        if best is None or aq > (best[2] - best[0]) * (best[3] - best[1]):
                            best = q
                if best:
                    box = best
                target = {"role": "table", "text": "", "runs": [], "a2_block_n": block_n,
                          "bbox_pt": list(box),
                          "bbox": [round(box[0] / pw, 4), round(box[1] / ph, 4),
                                   round(box[2] / pw, 4), round(box[3] / ph, 4)],
                          "bbox_sheet": [round((box[0] + dx) / sw, 4), round((box[1] + dy) / sh, 4),
                                         round((box[2] + dx) / sw, 4), round((box[3] + dy) / sh, 4)],
                          "layout_source": "a2-agent", "column": "full", "size_rel": 1.0,
                          "text_source": "a2s-agent"}
                order = page["elements_in_reading_order"]
                at = next((i for i, e in enumerate(order) if e.get("bbox_pt")
                           and e["role"] in ("paragraph", "list", "section_heading")
                           and e["bbox_pt"][1] > box[1]), len(order))
                order.insert(at, target)
        # AN EQUATION WITH NO TEXT ON THE PAGE stands at A2's box, in the gap between its column's
        # text above and below: PHY11L ch09 p007's `P = F_1/A_1 = 1.5 × 10^3 N / π(5 × 10^-2)^2 m
        # = 1.9 × 10^5 Pa` is drawn as artwork (no text-layer line), had nothing to land on, and
        # the page printed an empty gap where the book prints it.
        # AN EQUATION'S ELEMENT IS AT ITS OWN BOX, never a row of ANOTHER equation: PHY11O ch05
        # p012's `tan θ = 5/6 or θ = tan^-1(5/6) = 40°` (block 6, under `which gives that`) was
        # handed the layer's `T1 sin θ = 50 N` -- the second row of block 4 -- and was typeset
        # over it, above its sentence. Such a target is left (as layer text inside block 4's
        # box, a copy dropped later) and the equation takes a box at A2's own place.
        if target is not None and kind == "equation" and target.get("bbox_pt"):
            ab_ = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            tb_ = target["bbox_pt"]
            if ab_ and min(ab_[3], tb_[3]) - max(ab_[1], tb_[1]) < -4:
                import join_agent_text as _jat
                _p = _jat.best_a2_path(chapter, page_no, steps_dir)
                others = []
                try:
                    with open(_p, encoding="utf-8") as fh:
                        others = [b for b in json.load(fh).get("blocks") or []
                                  if b.get("kind") == "equation" and b.get("n") != block_n
                                  and len(b.get("bbox") or []) == 4]
                except (OSError, TypeError, json.JSONDecodeError):
                    pass
                cy_ = (tb_[1] + tb_[3]) / 2
                if any(ob[1] - 2 <= cy_ <= ob[3] + 2 for ob in
                       ([v * 72.0 / 200.0 for v in b["bbox"]] for b in others)):
                    target.pop("a2_block_n", None)
                    target["text_source"] = "pdf-text-layer"
                    target = None
                    stats["equation_targets_moved"] = stats.get("equation_targets_moved", 0) + 1
                else:
                    # ...nor the LAST LINE OF THE SENTENCE above it: PHY11O ch07 p016's `L = l_1
                    # + ... = Σ l_i` is drawn as artwork, and its target was the layer's `is given
                    # by` -- the second line of `The angular momentum of the ith particle is given
                    # by`, 16pt below the formula -- so the formula was typeset over that sentence
                    # and the sentence lost its line. Such a line goes back to its sentence.
                    _tt = re.sub(r"\s+", " ", (target.get("text") or "")).strip()
                    order = page["elements_in_reading_order"]
                    up_ = None
                    if (_tt and not re.search(r"[=+×\\^_]", _tt)
                            and len(re.findall(r"[A-Za-z]{2,}", _tt)) >= 2):
                        for o in order:
                            ob = o.get("bbox_pt")
                            if (o is target or not ob or o.get("latex")
                                    or o.get("role") not in ("paragraph", "list")
                                    or not (-1 <= tb_[1] - ob[3] <= 6)
                                    or min(ob[2], tb_[2]) - max(ob[0], tb_[0]) <= 0):
                                continue
                            _ot = re.sub(r"\s+", " ", o.get("text") or "").strip()
                            if _ot.endswith(_tt) and _ot != _tt:
                                up_ = o
                                break
                    if up_ is not None:
                        ub = up_["bbox_pt"]
                        nb = [min(ub[0], tb_[0]), ub[1], max(ub[2], tb_[2]), max(ub[3], tb_[3])]
                        pw, ph = page["page_width_pt"], page["page_height_pt"]
                        sw, sh = page.get("sheet_pt") or (pw, ph)
                        dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                        up_["bbox_pt"] = nb
                        up_["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4),
                                       round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                        up_["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                             round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
                        for k_ in ("line_boxes_pt", "lines"):
                            if up_.get(k_) is not None and target.get(k_):
                                up_[k_] = list(up_[k_]) + list(target[k_])
                        up_["line_count"] = int(up_.get("line_count") or 1) + int(target.get("line_count") or 1)
                        order.remove(target)
                        target = None
                        stats["equation_targets_moved"] = stats.get("equation_targets_moved", 0) + 1
        if target is None and kind == "equation" and (sp.get("latex") or "").strip():
            box = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            if box and page.get("page_width_pt"):
                order = page["elements_in_reading_order"]
                cy = (box[1] + box[3]) / 2
                col = [o["bbox_pt"] for o in order if o.get("bbox_pt") and (o.get("text") or "").strip()
                       and o.get("role") in ("paragraph", "list", "section_heading", "figure_caption")
                       and min(o["bbox_pt"][2], box[2]) - max(o["bbox_pt"][0], box[0]) > 0]
                top = max([b_[3] for b_ in col if b_[3] <= cy] or [box[1] - 1])
                bot = min([b_[1] for b_ in col if b_[1] >= cy] or [box[3] + 1])
                box = [box[0], max(box[1], top + 1.0), box[2], min(box[3], bot - 1.0)]
                if box[3] - box[1] >= 6:
                    pw, ph = page["page_width_pt"], page["page_height_pt"]
                    sw, sh = page.get("sheet_pt") or (pw, ph)
                    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                    target = {"role": "paragraph", "text": "", "runs": [], "a2_block_n": block_n,
                              "bbox_pt": list(box),
                              "bbox": [round(box[0] / pw, 4), round(box[1] / ph, 4),
                                       round(box[2] / pw, 4), round(box[3] / ph, 4)],
                              "bbox_sheet": [round((box[0] + dx) / sw, 4), round((box[1] + dy) / sh, 4),
                                             round((box[2] + dx) / sw, 4), round((box[3] + dy) / sh, 4)],
                              "layout_source": "a2-agent", "column": "body", "size_rel": 1.0,
                              "text_source": "a2s-agent"}
                    at = next((i for i, o in enumerate(order) if o.get("bbox_pt")
                               and o["role"] in ("paragraph", "list", "section_heading")
                               and o["bbox_pt"][1] > box[1]), len(order))
                    order.insert(at, target)
                    stats["equations_without_text"] = stats.get("equations_without_text", 0) + 1
        if target is None:
            stats["unmatched"] += 1
            continue
        claimed.add(id(target))
        # AN EQUATION SITS IN ITS OWN BOX. A gathered copy carrying prose (`the relative error in
        # 9.89 g = ...`, PHY11L ch01 p006) spans the sentence above it, and the typeset equation
        # was drawn over that sentence. It takes A2's measured equation box. (Unmeasured books.)
        import book_design
        if (kind == "equation" and not book_design.is_measured(chapter.split("-ch")[0])
                and len(re.findall(r"[A-Za-z]{4,}", target.get("text") or "")) >= 2):
            eb = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            # A2's box is an estimate: it started 5pt inside the sentence above it. The equation
            # begins under any A2 prose line it overlaps from above.
            for o in page["elements_in_reading_order"] if eb else []:
                ob = o.get("bbox_pt")
                # (only a sliver of overlap: a paragraph box covering most of the equation's has
                # taken the equation's own line -- PHY11L ch05 p007's `V(h) = mgh` was pushed a
                # whole row down onto `If h is taken as a variable ...`)
                if (o is not target and ob and o.get("text_source") == "a2-agent"
                        and min(ob[2], eb[2]) - max(ob[0], eb[0]) > 0
                        and ob[1] < eb[1] < ob[3] < eb[3]
                        and ob[3] - eb[1] < 0.5 * (eb[3] - eb[1])):
                    h = eb[3] - eb[1]
                    eb = [eb[0], ob[3] + 1.0, eb[2], ob[3] + 1.0 + h]
            if eb and page.get("page_width_pt"):
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page.get("sheet_pt") or (pw, ph)
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                target["bbox_pt"] = list(eb)
                target["bbox"] = [round(eb[0] / pw, 4), round(eb[1] / ph, 4),
                                  round(eb[2] / pw, 4), round(eb[3] / ph, 4)]
                target["bbox_sheet"] = [round((eb[0] + dx) / sw, 4), round((eb[1] + dy) / sh, 4),
                                        round((eb[2] + dx) / sw, 4), round((eb[3] + dy) / sh, 4)]
                target.pop("line_boxes_pt", None)

        if kind == "table":
            header = sp.get("header") or []
            rows = sp.get("rows") or []
            # A TABLE MEASURED SHORT OF ITS ROWS takes A2's box: PHY11L ch06 p025's Table 6.1
            # sets a drawing in every row, the layer's grid stopped after row (1) at y 340 where
            # A2 saw the table run to y 623, and the crop -- the table as printed -- showed one row.
            ab = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            tb = target.get("bbox_pt")
            # (A2's box may start BELOW the measured one, which opens on the caption: PHY11L ch08
            # p007's Table 8.4 was measured as its title and header band, A2's box starts at the
            # header -- 20pt lower -- and the table kept one band, its rows loose as text)
            if (ab and tb and (ab[3] - ab[1]) > 1.4 * (tb[3] - tb[1])
                    and ab[1] <= max(tb[1] + 6, tb[3] - 2) and ab[3] > tb[3]
                    and min(ab[2], tb[2]) - max(ab[0], tb[0]) > 0.6 * (tb[2] - tb[0])):
                below = [o["bbox_pt"][1] for o in page["elements_in_reading_order"]
                         if o is not target and o.get("bbox_pt") and o.get("role") in (
                             "paragraph", "section_heading", "list")
                         and o["bbox_pt"][1] > tb[3] and o["bbox_pt"][1] < ab[3]
                         and min(o["bbox_pt"][2], ab[2]) - max(o["bbox_pt"][0], ab[0]) > 0
                         and len(re.findall(r"[A-Za-z]{4,}", o.get("text") or "")) >= 4
                         # (prose A2 itself read: the layer's pieces inside A2's table box are
                         # the table's rows -- row (2)'s `(2) Thin circular Diameter M R2/2 ...`
                         # stopped Table 6.1 after row (1))
                         and o.get("text_source") == "a2-agent"]
                y1 = min([ab[3]] + [v - 2 for v in below])
                nb = [min(tb[0], ab[0]), tb[1], max(tb[2], ab[2]), max(tb[3], y1)]
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page.get("sheet_pt") or (pw, ph)
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                target["bbox_pt"] = nb
                target["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                target["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                        round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
                stats["tables_grown_to_a2"] = stats.get("tables_grown_to_a2", 0) + 1                # ...and the rows' own pieces inside it are the table's, not text or figures of
                # their own: rows (2)-(8) and their drawings printed again over the crop
                inner = [o for o in page["elements_in_reading_order"]
                         if o is not target and o.get("bbox_pt")
                         and o.get("role") in ("paragraph", "list", "figure", "table")
                         and o.get("text_source") != "a2-agent"
                         and nb[0] - 2 <= (o["bbox_pt"][0] + o["bbox_pt"][2]) / 2 <= nb[2] + 2
                         and nb[1] - 2 <= (o["bbox_pt"][1] + o["bbox_pt"][3]) / 2 <= nb[3] + 2]
                if inner:
                    page["elements_in_reading_order"] = [
                        o for o in page["elements_in_reading_order"] if not any(o is x for x in inner)]
                    stats["table_pieces_absorbed"] = stats.get("table_pieces_absorbed", 0) + len(inner)
            if header or rows:
                target["role"] = "table"
                # The AGENT's grid replaces the geometry one. The geometry grid is kept beside
                # it so a reviewer can see both, and so a later check can flag a disagreement
                # instead of silently preferring one.
                if target.get("table_grid"):
                    target["table_grid_measured"] = target["table_grid"]
                    # THE CAPTION'S SECOND LINE IS NOT A ROW. The measured region starts at the
                    # caption, so `in Non-living and Living Matter*` (Table 9.1) and `Constituents
                    # of Living Tissues` (9.2, BIO11L ch09 p105) were the measured grid's first row
                    # -- and went with it when A2S's grid replaced it. A leading measured row none
                    # of whose words A2S has in any cell continues the caption.
                    soup = set(re.findall(r"[a-z0-9]+", " ".join(
                        c for r in ([sp.get("header") or []] + (sp.get("rows") or []))
                        for c in r if c).lower()))
                    tail = []
                    for row in (target["table_grid"].get("cells") or [])[:2]:
                        t = re.sub(r"\s+", " ", " ".join(c for c in row if c)).strip()
                        ws = re.findall(r"[a-z0-9]+", t.lower())
                        if not ws or any(w in soup for w in ws):
                            break
                        tail.append(t)
                    if tail and (target.get("text") or "").strip():
                        extra = " " + " ".join(tail)
                        target["text"] = target["text"].rstrip() + extra
                        if target.get("runs"):
                            target["runs"] = list(target["runs"]) + [
                                dict(target["runs"][-1], t=extra)]
                cells, scripts = [], []
                for ri, row in enumerate(([header] if header else []) + rows):
                    plain_row = []
                    for ci, cell in enumerate(row):
                        text, mk = cell_scripts(cell)
                        plain_row.append(text)
                        if mk:
                            scripts.append({"row": ri, "col": ci, "marks": mk})
                    cells.append(plain_row)
                target["table_grid"] = {
                    "rows": len(rows) + (1 if header else 0),
                    "cols": max([len(header)] + [len(r) for r in rows] or [0]),
                    "cells": cells,
                    "repeated_header": sp.get("repeated_header", False),
                    "source": "a2s-agent",
                }
                if scripts:
                    target["table_grid"]["cell_marks"] = scripts
                if sp.get("caption"):
                    target["table_caption"] = sp["caption"]
                if "cell_italics" not in target:
                    target["cell_italics"] = _italic_words([target])
                target["special_source"] = "a2s-agent"
                stats["tables"] += 1
        elif kind == "equation" and sp.get("latex"):
            sp = dict(sp, latex=_strip_prose_lead(
                sp["latex"], _a2_block_text(chapter, page_no, block_n - 1, steps_dir)))
            if re.ACTIVE:
                _later = []
                for _k in range(1, 5):
                    try:
                        with open(files[(page_no, block_n + _k)], encoding="utf-8") as fh:
                            _later.append(json.load(fh).get("latex") or "")
                    except (KeyError, OSError, json.JSONDecodeError):
                        pass
                _was = sp["latex"]
                sp = dict(sp, latex=_own_rows(_was, _later, [
                    _a2_block_text(chapter, page_no, block_n + d, steps_dir) for d in (-2, -1, 1, 2, 3)]))
                # (the formula just above, read again as this one's first row: ch06 p011's `dε = Bv dr अतः,`)
                for _k in (1, 2):
                    try:
                        with open(files[(page_no, block_n - _k)], encoding="utf-8") as fh:
                            _prev = json.load(fh).get("latex") or ""
                    except (KeyError, OSError, json.JSONDecodeError):
                        continue
                    _rows = re.split(r"\\\\(?:\[[^\]]*\])?", re.sub(
                        r"\\(?:begin|end)\{aligned\}", "", sp["latex"]))
                    if (len(_rows) > 1 and "\\\\" not in _prev
                            and _own_rows("\\begin{aligned}%s\\\\ x_{zz}+y_{zz}\\end{aligned}" % _rows[0], [_prev], [])
                            == "x_{zz}+y_{zz}"):
                        sp = dict(sp, latex=re.sub(r"^(?:\s|&)+", "", _rows[1]).replace("&", "").strip() if len(_rows) == 2
                                  else "\\begin{aligned}%s\\end{aligned}" % " \\\\ ".join(_rows[1:]))
                if sp["latex"] != _was:
                    stats["formula_rows_given_back"] = stats.get("formula_rows_given_back", 0) + 1
                _tex, _ws = _words_out_of_formula(sp["latex"], [
                    _a2_block_text(chapter, page_no, block_n + d, steps_dir) for d in (-1, 1)])
                sp = dict(sp, latex=_tex)
                for _w in _ws:
                    page.setdefault("_lead_words", []).append((target, _w))
                # (a word ending the formula's row that A2 also opened the next block with: ch08
                # p008's `... t) है` and then `है (a) तरंग की ...`)
                _tl = re.search(r"\\text\{\s*([\u0900-\u097f]+)\s*\}\s*$", _tex)
                _nx = next((e for e in page["elements_in_reading_order"]
                            if e.get("a2_block_n") == block_n + 1 and not e.get("latex")), None)
                if _tl and _nx and re.match(re.escape(_tl.group(1)) + r"\s", _nx.get("text") or ""):
                    _cut = re.match(re.escape(_tl.group(1)) + r"\s+", _nx["text"]).end()
                    _nx["text"] = _nx["text"][_cut:]
                    for _r in list(_nx.get("runs") or []):
                        _d = min(_cut, len(_r.get("t") or ""))
                        _r["t"], _cut = (_r.get("t") or "")[_d:], _cut - _d
                        if not _cut:
                            break
                    _nx["runs"] = [_r for _r in _nx.get("runs") or [] if _r.get("t")]
            # AN ITEM'S LABEL IN THE LAYER'S COPY is the formula's head: PHY11L ch09 p006's
            # layer block opens `(b) Pg = 1.03 × ...`; A2S left the label out (an item label,
            # not the equation), and part (b) printed with none.
            _lab = re.match(r"\s*(\((?:[a-h]|i{1,3}|iv|vi{0,3})\))\s", target.get("text") or "")
            if (_lab and not re.match(r"\s*\\text\{\s*\(", sp["latex"])
                    and _lab.group(1) not in (sp["latex"] or "")):
                sp = dict(sp, latex="\\text{" + _lab.group(1) + "}\\quad " + sp["latex"])
                stats["equation_labels_kept"] = stats.get("equation_labels_kept", 0) + 1
            # A FORMULA DRAWN AS ARTWORK, its number its only text: PHY11L ch09 p012's (9.16)
            # `η = (F/A)/(v/l) = Fl/(vA)` is a picture, and the layer's one line there is
            # `(9.16)`. Landed on that line, the formula took the number's 10pt box and printed
            # in small type where the number stands. It takes A2's box with the number's.
            if (re.fullmatch(r"\s*[(\[]\s*\d+\.\d+\s*[a-z]?\s*[)\]]\s*", target.get("text") or "")
                    and target.get("bbox_pt") and page.get("page_width_pt")):
                ab = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
                tb = target["bbox_pt"]
                if ab and min(ab[3], tb[3]) - max(ab[1], tb[1]) > -12:
                    nb = [min(ab[0], tb[0]), min(ab[1], tb[1]), max(ab[2], tb[2]), max(ab[3], tb[3])]
                    pw, ph = page["page_width_pt"], page["page_height_pt"]
                    sw, sh = page.get("sheet_pt") or (pw, ph)
                    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                    target["bbox_pt"] = nb
                    target["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4),
                                      round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                    target["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                            round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
                    target.pop("line_boxes_pt", None)
                    target["_eq_art"] = True
                    stats["equations_drawn_as_art"] = stats.get("equations_drawn_as_art", 0) + 1
            target["latex"] = sp["latex"]
            target.setdefault("_layer_text", target.get("text") or "")
            # (A LAYER LINE OPENING ON SPACES starts where its first glyph does, not at the
            # column's edge: PHY11O ch14 p020's summary formulas `                a (t) = ...` were
            # boxed from 0.200, A2's own box from 0.29, and printed flush against the margin)
            _ab = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            _tb = target.get("bbox_pt")
            if (_ab and _tb and _ab[0] - _tb[0] > 15
                    and (chapter.startswith("PHY11O")
                         or any(re.match(r"\s{3,}", (lb.get("text") or ""))
                                for lb in target.get("line_boxes_pt") or []))
                    and _ab[0] < _tb[2] - 20):
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page.get("sheet_pt") or (pw, ph)
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                nb = [_ab[0] - 2, _tb[1], _tb[2], _tb[3]]
                target["bbox_pt"] = nb
                target["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                target["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                        round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
            target["_eq_a2_box"] = (sp.get("box_pt") or _a2_block_box(chapter, page_no, block_n, steps_dir))
            # The number the book prints beside it (`(7.20)`), which A2S reads apart.
            if (sp.get("number") or "").strip():
                target["eq_number"] = sp["number"].strip()
            target["special_source"] = "a2s-agent"
            shown = latex_to_runs(sp["latex"], target)
            if shown:
                # Nothing downstream typesets LaTeX, so the element prints its TEXT -- which for
                # an equation is the text layer's flattening of it. Measured on BIO11L ch05: the
                # floral formula of Figure 5.16 printed as `⊕  K2+2 C4 A2+4 G(2)`, the bisexual
                # sign gone, every subscript on the line and the superior-ovary underline lost.
                target["text"] = "".join(r["t"] for r in shown)
                target["runs"] = shown
                target["text_source"] = "a2s-agent"
            elif not book_design.is_measured(chapter.split("-ch")[0]):
                # Multi-line LaTeX (`\\`) gives no runs, and the node kept whatever text it had
                # -- `the relative error in 9.89 g` for the 9.89 g equation (PHY11L ch01 p006).
                # Its text is the equation, flattened.
                flat = _flatten_latex(sp["latex"])
                target["text"] = flat
                target["runs"] = [dict(_main_run(target), t=flat)]
                target["text_source"] = "a2s-agent"
            stats["equations"] += 1
        elif kind == "figure":
            for k in ("caption", "labels", "description"):
                if sp.get(k):
                    target[f"figure_{k}"] = sp[k]
            target["special_source"] = "a2s-agent"
            stats["figures"] += 1

    # AN EQUATION'S LOOSE LETTERS, LEFT ON THE PAGE. Once each transcription has its element, a
    # text-layer block of one- or two-letter tokens inside a box A2 read as an equation, holding
    # no transcription itself, is a piece of that equation's flattening -- the `R` of R_E under
    # PHY11L ch07 p014's escape speed printed alone, its tinted box over the formula.
    import join_agent_text as _jat

    def _ink_box(e):
        # where its letters are: a leftover keeps its block's full measure, the `R` included
        lb = [ln["bbox_pt"] for ln in e.get("line_boxes_pt") or [] if ln.get("bbox_pt")]
        if not lb:
            return e["bbox_pt"]
        return [min(b[0] for b in lb), min(b[1] for b in lb), max(b[2] for b in lb), max(b[3] for b in lb)]

    for pi, page in enumerate(layout["pages"], 1):
        path = _jat.best_a2_path(chapter, pi, steps_dir)
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                a2 = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        eqs = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in a2.get("blocks") or []
               if (b.get("kind") or "").lower() == "equation" and len(b.get("bbox") or []) == 4]
        if not eqs:
            continue
        order = page["elements_in_reading_order"]
        # (typed `box` as well, and a run of subscript digits counts: PHY11L ch06 p005's (6.3b)
    # left `112233` and `1 2 3` -- its subscripts -- as two boxes printed under the formula)
        loose = [e for e in order
                 if e.get("text_source") == "pdf-text-layer" and not e.get("latex")
                 and e.get("role") in ("paragraph", "list", "box", "side_note") and e.get("bbox_pt")
                 and (e.get("text") or "").strip()
                 and all(len(w) <= 2 or (w.isdigit() and len(w) <= 8) for w in e["text"].split())
                 and any(_cover(_ink_box(e), q) >= 0.5 for q in eqs)]
        if loose:
            page["elements_in_reading_order"] = [e for e in order if not any(e is x for x in loose)]
            stats["equation_letters_dropped"] = stats.get("equation_letters_dropped", 0) + len(loose)

    _measure_equation_boxes(layout, chapter, stats)
    # now the equations carry their text, the lines a paragraph took from one go back to it
    import book_design
    if not book_design.is_measured(chapter.split("-ch")[0]):
        import join_agent_text
        for page in layout["pages"]:
            join_agent_text._move_foot_lines(page, stats)
            _end_above_equations(page, stats)
            _lead_words_into_equations(page, stats)
            _paragraph_to_its_leftover(page, stats)
            _drop_scraps_in_prose(page, stats)
            _table_head_into_table(page, stats)
            if re.ACTIVE:
                _rows_read_twice(page, stats)
    for page in layout["pages"]:
        for e in page["elements_in_reading_order"]:
            e.pop("_layer_text", None)
    layout["special_join"] = stats
    return stats


_LEAD_WORD = re.compile(r"(?:Or|or|i\.\s?e\.|Thus|Hence|Then|So|where|and|Since|Now)[,.:]?")


def _table_head_into_table(page, stats):
    """A TABLE'S HEAD ROW LEFT ABOVE ITS BOX IS THE TABLE'S. PHY11O ch11 p024's 11.15 table starts
    `Gas | Molar specific heat (Cv)` over its unit line `(cal mol⁻¹ K⁻¹)`; A2's box began at the unit
    line, the head's layer pieces were left above it, joined 11.15 as two parts, and the crop showed
    the table without its head. A layer piece just above a table, inside its width, whose every
    word is in the table's grid, joins the table's box."""
    order = page["elements_in_reading_order"]

    def words(s):
        return set(w.lower() for w in re.findall(r"[A-Za-z]{2,}", s or ""))
    gone = []
    for t in order:
        tb = t.get("bbox_pt")
        grid = t.get("table_grid") or {}
        if t.get("role") != "table" or not tb or not grid.get("cells"):
            continue
        soup = set()
        for row in grid["cells"]:
            for c in row:
                soup |= words(c)
        for e in order:
            b = e.get("bbox_pt")
            if (e is t or not b or e.get("latex") or e.get("role") not in ("paragraph", "list")
                    or e.get("text_source") == "a2-agent" and e.get("a2_block_n") is not None
                    or any(e is g for g in gone)):
                continue
            w = words(e.get("text"))
            if not w or not w <= soup:
                continue
            if not (tb[1] - 30 <= b[3] <= tb[1] + 4 and b[0] >= tb[0] - 10 and b[2] <= tb[2] + 10):
                continue
            nb = [min(tb[0], b[0]), min(tb[1], b[1]), max(tb[2], b[2]), tb[3]]
            pw, ph = page["page_width_pt"], page["page_height_pt"]
            sw, sh = page.get("sheet_pt") or (pw, ph)
            dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
            t["bbox_pt"] = tb = nb
            t["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
            t["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                               round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
            gone.append(e)
    if gone:
        page["elements_in_reading_order"] = [x for x in order if not any(x is g for g in gone)]
        stats["table_heads_joined"] = stats.get("table_heads_joined", 0) + len(gone)


def _drop_scraps_in_prose(page, stats):
    """A FRACTION'S LOOSE PIECES INSIDE A PARAGRAPH ARE THE PARAGRAPH'S. PHY11O ch10 p007 sets
    `F₂ = PA₂ = F₁A₂/A₁. By` and `a factor of A₂/A₁` with stacked fractions; the layer left their
    pieces -- `F A`, `. By`, `1`, `2` -- as text of their own inside the paragraph, and the page
    printed them as stray marks over its lines. The agent's text already holds them. A layer scrap
    with no word of three letters, standing inside an agent paragraph's box, goes."""
    order = page["elements_in_reading_order"]
    paras = [e["bbox_pt"] for e in order if e.get("text_source") == "a2-agent" and not e.get("latex")
             and e.get("role") in ("paragraph", "list") and e.get("bbox_pt")
             and len(e.get("text") or "") > 20]
    gone = []
    for e in order:
        t = (e.get("text") or "").strip()
        b = e.get("bbox_pt")
        if (e.get("text_source") != "pdf-text-layer" or e.get("a2_block_n") is not None or not b
                or e.get("latex") or not t or len(t) > 12 or re.search(r"[A-Za-z]{3,}", t)
                or not re.search(r"[A-Za-z0-9]", t)):
            continue
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if any(p[0] - 2 <= cx <= p[2] + 2 and p[1] - 6 <= cy <= p[3] + 2 for p in paras):
            gone.append(e)
            continue
        # (...and one JUST PAST a paragraph's right edge on its row -- PHY11O ch13 p009's `= 0.44
        # %.` after `Hence difference ΔV/V`, the stacked fraction between them: the paragraph's
        # line reaches over it)
        for q in order:
            p = q.get("bbox_pt")
            if (q.get("text_source") == "a2-agent" and not q.get("latex") and p
                    and q.get("role") in ("paragraph", "list") and p[1] - 6 <= cy <= p[3] + 6
                    and 0 <= b[0] - p[2] <= 40 and re.sub(r"\s", "", t)[:4] in re.sub(r"\s", "", q.get("text") or "")):
                nb = [p[0], min(p[1], b[1]), max(p[2], b[2]), max(p[3], b[3])]
                pw, ph = page["page_width_pt"], page["page_height_pt"]
                sw, sh = page.get("sheet_pt") or (pw, ph)
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                q["bbox_pt"] = nb
                q["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                q["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                   round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
                q.pop("line_boxes_pt", None)
                gone.append(e)
                break
    if gone:
        page["elements_in_reading_order"] = [x for x in order if not any(x is g for g in gone)]
        stats["scraps_in_prose_dropped"] = stats.get("scraps_in_prose_dropped", 0) + len(gone)


def _paragraph_to_its_leftover(page, stats):
    """A PARAGRAPH SET INSIDE ANOTHER'S BOX, ITS OWN LINE LEFT OVER, MOVES TO THAT LINE.

    PHY11O ch08 p009's `For h/R_E << 1, using binomial expression,` sets a stacked h/R_E in its
    line, so the layer cut it into pieces; the agent's block was matched to `For h << R_E ,we
    can` -- a piece of the paragraph above's last line -- and printed shrunk into that line,
    while its own line (`h << , using binomial expression, R`) printed as loose layer text over
    (8.15). The paragraph takes the leftover's box when every longer word of the leftover is in
    its text and its own box lies inside another paragraph's."""
    order = page["elements_in_reading_order"]

    def inside(a, b):
        ix = min(a[2], b[2]) - max(a[0], b[0])
        iy = min(a[3], b[3]) - max(a[1], b[1])
        ar = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
        return ix > 0 and iy > 0 and ix * iy >= 0.8 * ar

    def longw(s):
        return [w for w in re.findall(r"[A-Za-z]{3,}", s or "")]

    paras = [e for e in order if e.get("text_source") == "a2-agent" and not e.get("latex")
             and e.get("role") == "paragraph" and e.get("bbox_pt")]
    left = [e for e in order if e.get("text_source") == "pdf-text-layer"
            and e.get("a2_block_n") is None and e.get("bbox_pt") and not e.get("latex")
            and e.get("role") == "paragraph"
            and not any(inside(e["bbox_pt"], q["bbox_pt"]) for q in paras)]
    gone = []
    for e in paras:
        host = next((q for q in paras if q is not e and inside(e["bbox_pt"], q["bbox_pt"])), None)
        if host is None:
            continue
        ew = set(w.lower() for w in longw(e.get("text")))
        for L in left:
            lw = [w.lower() for w in longw(L.get("text"))]
            if any(L is g for g in gone) or len(lw) < 2 or not all(w in ew for w in lw):
                continue
            for k in ("bbox_pt", "bbox", "bbox_sheet", "line_boxes_pt", "line_count", "lines",
                      "line_pitch_pt"):
                if L.get(k) is not None:
                    e[k] = L[k]
            # ...across the measure of the paragraph it was set in (the leftover starts at
            # `h <<`, its `For` and the stacked fraction's pieces elsewhere): one line, as printed,
            # its depth the leftover's (a fraction's numerator and denominator are not lines)
            for k in ("bbox_pt", "bbox", "bbox_sheet"):
                if e.get(k) and host.get(k):
                    e[k] = [host[k][0], e[k][1], host[k][2], e[k][3]]
            e["line_count"] = 1
            e.pop("line_boxes_pt", None)
            e.pop("lines", None)
            gone.append(L)
            stats["paragraphs_to_leftover"] = stats.get("paragraphs_to_leftover", 0) + 1
            break
    if gone:
        page["elements_in_reading_order"] = [x for x in order if not any(x is g for g in gone)]


def _lead_words_into_equations(page, stats):
    """A LEAD WORD ON AN EQUATION'S ROW IS THE EQUATION'S. The book sets `Or,  |Δv| = v|Δr|/R` --
    the word at the column's edge, the formula after it on one row (PHY11O ch04's centripetal
    acceleration, `Or,  r = r0 + v0 t + ...`, ch02's `i.e.  a = a_mean ± Δa_mean`). A2 reads the
    word as a paragraph of its own and A2S the formula without it: the word printed on a line of
    its own and the formula stood apart, higher, at the right. A one-word paragraph beside an
    equation, on its row and left of it, goes into the equation as `\\text{Or,}\\qquad ...`."""
    order = page["elements_in_reading_order"]
    eqs = [e for e in order if e.get("latex") and e.get("bbox_pt")]
    # ...and a lead word GATHERED INTO the equation's own text (it stood inside A2's box): PHY11O
    # ch08 p003's `or  v_p/v_A = r_A/r_p` -- the layer's `or` became one of the formula's pieces,
    # A2S read the formula alone, and the `or` was lost
    for e in eqs:
        m_ = re.search(r"(?:^|\s)(Or,?|or,?)(?=\s|$)", e.get("_layer_text") or "")
        # (never when the formula already says it, in any face: PHY11O ch05 p014's `tan θmax =
        # µs \mathit{or} θmax = tan⁻¹ µs` has its `or` mid-row, and it was prefixed a second one)
        if m_ and not re.search(r"(?<![A-Za-z\\])[Oo]r(?![A-Za-z])", e["latex"]):
            e["latex"] = "\\text{" + m_.group(1) + "}\\qquad " + e["latex"]
            stats["lead_words_into_equations"] = stats.get("lead_words_into_equations", 0) + 1
    gone = []
    for e in eqs:
        eb = e["bbox_pt"]
        for w in order:
            wb = w.get("bbox_pt")
            t = (w.get("text") or "").strip()
            if (w is e or w.get("latex") or not wb or any(w is g for g in gone)
                    or w.get("role") not in ("paragraph", "side_note")
                    or not _LEAD_WORD.fullmatch(t)):
                continue
            cy = (wb[1] + wb[3]) / 2
            # (the word STARTS left of the formula: its box may run on over trailing spaces --
            # ch04 p016's `Or,` ends at 421, its formula starts at 415)
            if not (eb[1] - 2 <= cy <= eb[3] + 2 and wb[0] < eb[0] - 4 and wb[2] <= eb[0] + 12
                    and eb[0] - wb[2] < 160):
                continue
            if e["latex"].lstrip().startswith("\\text{" + t):
                gone.append(w)
                continue
            e["latex"] = "\\text{" + t + "}\\qquad " + e["latex"]
            e["bbox_pt"] = [min(eb[0], wb[0]), eb[1], eb[2], eb[3]]
            for k in ("bbox", "bbox_sheet"):
                if e.get(k) and w.get(k):
                    e[k] = [min(e[k][0], w[k][0])] + list(e[k][1:])
            gone.append(w)
            stats["lead_words_into_equations"] = stats.get("lead_words_into_equations", 0) + 1
            break
    if gone:
        page["elements_in_reading_order"] = [x for x in order if not any(x is g for g in gone)]


def _measure_equation_boxes(layout, chapter, stats):
    """Each typeset equation of a text-layer book stands where its glyphs print.

    A2's equation box is read off a page image and is an estimate: PHY11L ch12 p007 gave the
    two-line (12.15a)/(12.15b) one line's depth and started (12.17) on the prose line above,
    so the typeset formulas ran into the text around them. The Physics PDF carries every glyph
    of every equation in its text layer, so the box is MEASURED: the union of the PDF spans
    inside A2's box (with a margin for its error) that are not part of a measured prose line.
    Unmeasured books only -- a scanned page has no glyphs to measure."""
    import book_design
    if book_design.is_measured(chapter.split("-ch")[0]) or not layout.get("source_pdf"):
        for page in layout["pages"]:
            for e in page["elements_in_reading_order"]:
                e.pop("_eq_a2_box", None)
                e.pop("_eq_on_copy", None)
                e.pop("_eq_art", None)
        return
    import pymupdf
    doc = pymupdf.open(layout["source_pdf"])
    words = re.compile(r"[A-Za-z]{4,}")
    for pi, page in enumerate(layout["pages"]):
        order = page["elements_in_reading_order"]
        eqs = [e for e in order if e.get("_eq_a2_box")]
        if not eqs or pi >= doc.page_count:
            for e in order:
                e.pop("_eq_a2_box", None)
                e.pop("_eq_on_copy", None)
                e.pop("_eq_art", None)
            continue
        _dict = doc[pi].get_text("dict")["blocks"]
        # (horizontal lines only: PHY12O ch13 p005's sideways `Example 13.1` tab runs down the
        # margin beside the example's formula, was measured as its glyphs, and the equation's
        # box reached down over the paragraph under it, which lost its first two rows)
        # (each span's box without its LEADING and TRAILING SPACES: PHY11O ch14 p020's summary
        # formula rows `                        a (t) = ...` are spans opening on two dozen spaces,
        # and measured whole the formula was boxed from the panel's edge and set flush against it)
        def _trim(s):
            t, b = s["text"], list(s["bbox"])
            n, lead, trail = len(t), len(t) - len(t.lstrip()), len(t) - len(t.rstrip())
            if n and (lead or trail) and n > lead + trail:
                w = (b[2] - b[0]) / n
                b = [b[0] + lead * w, b[1], b[2] - trail * w, b[3]]
            return tuple(b)
        for b in _dict:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    if s["text"].strip():
                        s["bbox"] = _trim(s)
        # (never the page's IMPRINT or folio: PHY12O ch12 p006's (12.2) sits just above `2022-23`
        # and `419`; measured with them, the formula was set on the imprint's line, tiny)
        _foot = re.compile(r"^\s*(?:\d{4}-\d{2}|\d{1,4})\s*$")
        spans = [s["bbox"] for b in _dict for ln in b.get("lines", [])
                 if abs((ln.get("dir") or (1, 0))[1]) < 0.1
                 and not (_foot.match("".join(s_["text"] for s_ in ln["spans"]))
                          and ln["bbox"][1] > 0.9 * doc[pi].rect.height)
                 for s in ln["spans"] if s["text"].strip()]
        span_text = {tuple(s["bbox"]): s["text"] for b in _dict for ln in b.get("lines", [])
                     for s in ln["spans"] if s["text"].strip()}
        # GLYPHS DRAWN AS OUTLINES ARE THE FORMULA'S TOO. PHY12L ch02 p005's Example 2.1 sets
        # `V = 1/(4πε0) Q/r = 9 × 10^9 Nm^2 C^-2 × (4 × 10^-7 C)/(0.09 m)` as filled paths in
        # the text's ink, the layer holding only `(a)` and the rows under it; measured on those,
        # the box stopped at x 240 of 284 and above the row, the formula was squeezed small into
        # it and its last fraction bar printed beside it as a stray rule. Small ink-dark fills
        # (a glyph) and thin strokes (a fraction bar) count -- only inside A2's own box, below.
        drawn = []
        for d_ in doc[pi].get_drawings():
            r_, c_ = d_["rect"], d_.get("fill") or d_.get("color")
            if not c_ or max(c_[:3]) > 0.45:
                continue
            w_, h_ = r_.width, r_.height
            if ((d_.get("fill") and 0.3 < w_ <= 20 and 0.3 < h_ <= 20)
                    or (d_.get("type") == "s" and h_ < 1.5 and 3 < w_ < 150)):
                drawn.append([r_.x0, r_.y0, r_.x1, r_.y1])
        # rows of PROSE as the PDF prints them (two words of four letters on the line)
        wordy_rows = [ln["bbox"] for b in _dict for ln in b.get("lines", [])
                      if len(words.findall("".join(s["text"] for s in ln["spans"]))) >= 2]
        # A2'S BOX ON THE WRONG LINE. A2 put PHY11L ch06 p008's `MA = F1 + F2 + ... + Fn (6.10)`
        # on the prose line `by F2 = m2a2 and so on` two lines above it, the search below found
        # that line's glyphs, and the typeset (6.10) was drawn over the sentence. The layer's own
        # copy of the equation -- no prose words, ending in the number A2S read -- is where it
        # prints: an equation whose box misses that copy in its column takes the copy's box.
        for e in eqs:
            no = (e.get("eq_number") or "").replace(" ", "")
            a = e["_eq_a2_box"]
            if not no:
                continue
            for o in order:
                ob, ot = o.get("bbox_pt"), (o.get("text") or "").replace(" ", "")
                # (the number ALONE is no copy: PHY11L ch06 p005's `(6.4d)` stands by itself on
                # the layer, and taken as (6.4d)'s copy the equation was measured as its label)
                if (o is e or not ob or o.get("latex") or o.get("text_source") != "pdf-text-layer"
                        or not ot.endswith(no) or len(ot) <= len(no) + 2
                        or len(words.findall(o.get("text") or "")) >= 2):
                    continue
                h = max(ob[3] - ob[1], 1e-6)
                if (min(ob[2], a[2]) - max(ob[0], a[0]) > 0.5 * (ob[2] - ob[0])
                        and min(ob[3], a[3]) - max(ob[1], a[1]) < 0.5 * h
                        and max(ob[1] - a[3], a[1] - ob[3]) <= 48):
                    # (the copy is the LAST ROW of a formula whose first row A2's box holds:
                    # PHY12O ch03 p021's (3.62) prints `V_AC ≡ V(A) – V(C) = ...` over `= (ε1 +
                    # ε2) – I(r1 + r2) (3.62)`; moved onto the numbered row alone, both rows
                    # were set in its 17pt and printed tiny -- the box takes both rows)
                    eb = e.get("bbox_pt")
                    if (eb and a[1] <= (eb[1] + eb[3]) / 2 <= a[3]
                            and len(words.findall(e.get("_layer_text") or "")) < 2
                            and 0 <= ob[1] - eb[3] <= 10):
                        e["_eq_a2_box"] = [min(eb[0], ob[0]), eb[1], max(eb[2], ob[2]), ob[3]]
                    else:
                        e["_eq_a2_box"] = list(ob)
                    e["_eq_on_copy"] = True
                    stats["equations_moved_to_copy"] = stats.get("equations_moved_to_copy", 0) + 1
                    break
        # ...and an UNNUMBERED equation by its numbers: A2 put PHY12O ch01 p011's `ε0 = 8.854 ×
        # 10^-12 C^2 N^-1 m^-2` 20pt high, over (1.2)'s denominator; measured there, it took the
        # `0` of (1.2)'s `ε0` and printed over (1.2), while the layer's own copy of the line,
        # `ε = 8.854 × 10–12 C2 N–1m–20`, stayed under it as broken text. A layer line, no prose,
        # within 30pt, holding the formula's numbers in order (one of three digits or more, and
        # one more), is where it prints -- if A2's box holds no such line already.
        def _nums(t):
            # (the significant ones: a lone digit is a script -- `ε0`, `C2` -- on one side only)
            return [x for x in re.findall(r"\d+(?:\.\d+)?", unicodedata.normalize("NFKC", t or ""))
                    if len(x) >= 2]

        def _has_seq(big, small):
            # (a layer number may run on into its flattened power: `10^{4}` prints `104`)
            it = iter(big)
            return all(any(y == x or y.startswith(x) and "." not in x for y in it) for x in small)
        for e in eqs:
            if e.get("eq_number") or e.get("_eq_on_copy"):
                continue
            ln_ = _nums(re.sub(r"\\[A-Za-z]+", " ", e.get("latex") or ""))
            # (PHY12O ch01 p022's `E_A = E_1A + E_2A = 7.2 × 10^4 N C^-1`, A2's box a line low,
            # was measured onto the page's imprint and printed over `2022-23`)
            if len(ln_) < 2 or not any(len(x.replace(".", "")) >= 3 or "." in x for x in ln_):
                continue
            a = e["_eq_a2_box"]
            best = None
            for o in order:
                ob = o.get("bbox_pt")
                if (o is e or not ob or o.get("latex") or o.get("text_source") != "pdf-text-layer"
                        or len(words.findall(o.get("text") or "")) >= 2
                        or not _has_seq(_nums(o.get("text")), ln_)
                        or min(ob[2], a[2]) - max(ob[0], a[0]) <= 0.5 * (ob[2] - ob[0])):
                    continue
                inside = (ob[1] + ob[3]) / 2
                if a[1] <= inside <= a[3]:
                    best = None
                    break
                d_ = max(ob[1] - a[3], a[1] - ob[3])
                if d_ <= 30 and (best is None or d_ < best[0]):
                    best = (d_, list(ob))
            if best:
                e["_eq_a2_box"] = best[1]
                e["_eq_on_copy"] = True
                stats["equations_moved_to_copy"] = stats.get("equations_moved_to_copy", 0) + 1
        # A2 READ ONE EQUATION TWICE: PHY11L ch06 p015's two-line (6.24b)/(6.24c) came as block 9
        # and its first line again as block 8, which was typeset a second time beside it. An
        # equation whose LaTeX lies whole inside another's just beside it is that one's (a
        # derivation restating `F = ma` further down is not: the two must touch within 30pt).
        def _flat(t):
            return re.sub(r"\s+|\\[,;!]", "", t or "")
        # (...or the SAME LaTeX twice: A2 cut PHY12O ch13 p012's (13.20) into two blocks, each
        # read whole -- the copy without the number goes, and of two alike the later)
        def _bigger(o, e, fe):
            fo = _flat(o.get("latex"))
            if len(fo) > len(fe):
                return fe in fo
            return (fo == fe and (bool(o.get("eq_number")), -eqs.index(o))
                    > (bool(e.get("eq_number")), -eqs.index(e)))
        # (...nor one with A SENTENCE BETWEEN them: PHY11O ch08 p018 prints `V = -Gm1m2/r +
        # constant`, `The constant can be given any value ... With this choice`, then `V =
        # -Gm1m2/r` -- 26pt apart, the second inside the first, and it was dropped)
        def _prose_between(o, a):
            b = o["_eq_a2_box"]
            lo, hi = min(a[3], b[3]), max(a[1], b[1])
            return any(x.get("text_source") == "a2-agent" and not x.get("latex") and x.get("bbox_pt")
                       and lo - 1 <= (x["bbox_pt"][1] + x["bbox_pt"][3]) / 2 <= hi + 1
                       and min(x["bbox_pt"][2], a[2]) - max(x["bbox_pt"][0], a[0]) > 0
                       and len(re.findall(r"[A-Za-z]{3,}", x.get("text") or "")) >= 3
                       for x in order)
        for e in list(eqs):
            fe, a = _flat(e.get("latex")), e["_eq_a2_box"]
            if len(fe) >= 10 and any(o is not e and _bigger(o, e, fe)
                                     and max(o["_eq_a2_box"][1] - a[3], a[1] - o["_eq_a2_box"][3]) < 30
                                     and not _prose_between(o, a)
                                     for o in eqs):
                eqs.remove(e)
                order.remove(e)
                stats["equations_read_twice"] = stats.get("equations_read_twice", 0) + 1
        a2_pre = [e["_eq_a2_box"] for e in eqs]

        def _in_a2_eq(lb):
            # a layer line A2 never read as prose, lying in an equation's A2 box, is that
            # equation's: `Here, xo = yo = 0, voy = 0, ...` is line 2 of PHY11L ch03 p014's
            # three-line `y(t) = ...` read, and as "prose" (it has `Here`) it held the measured
            # box to line 1 -- the derivation printed a third of the book's size.
            h = max(lb[3] - lb[1], 1e-6)
            return any(min(lb[3], a[3] + 8) - max(lb[1], a[1] - 8) >= 0.6 * h
                       and min(lb[2], a[2] + 40) - max(lb[0], a[0] - 40) >= 0.5 * (lb[2] - lb[0])
                       for a in a2_pre)
        eqno_rows = [ln["bbox_pt"] for e in order for ln in e.get("line_boxes_pt") or []
                     if ln.get("bbox_pt") and re.fullmatch(r"\s*\(\s*\d+\.\d+\s*[a-z]?\s*\)\s*",
                                                           ln.get("text") or "")]

        def _on_eqno_row(lb):
            h = max(lb[3] - lb[1], 1e-6)
            return any(min(lb[3], q[3]) - max(lb[1], q[1]) >= 0.5 * h and q[0] > lb[0]
                       for q in eqno_rows)

        def _wordy(t):
            # prose: a word of four letters, or three short ones -- `If we fix µ and T in Eq.
            # (12.3), we get` (PHY11L ch12 p004) has no word over three letters, was taken for
            # an equation's line, and (12.6) under it was drawn a line high over it
            t = t or ""
            return bool(words.search(t)) or len(re.findall(r"\b[A-Za-z]{2,3}\b", t)) >= 3

        def _agent_line(lt, at):
            # most of the line's tokens are in the agent's words (a symbol or number may not be)
            lt_ = re.findall(r"[A-Za-z]{2,}|\d{2,}", lt or "")
            at_ = set(re.findall(r"[A-Za-z]{2,}|\d{2,}", at or ""))
            # (a line with no word is not the agent's prose -- `i`, `j`, `x` of PHY11L ch03
            # p018's `a = ax î + ay ĵ + az k̂` sat in the layer block of `In component form, we
            # have :` and, kept as its lines, left the formula one glyph to be measured by --
            # but an item's label `(a)` is: its equation must not run up over it)
            if not lt_:
                return bool(re.fullmatch(r"\s*\(?\s*[a-z0-9ivx]{1,4}\s*[.)]\s*", lt or ""))
            # A FORMULA ROW (an `=`, hardly a word) is the agent's only if the agent wrote that
            # row: PHY11L ch08 p010's `hρg = 30 × 107 N m-2 .` shares its numbers with the
            # sentence above (`... a typical rock is 30 × 107 N m-2`), passed on tokens, and the
            # three-row derivation was measured one row deep and set over `which is more ...`
            if "=" in (lt or "") and len(re.findall(r"[A-Za-z]{3,}", lt or "")) < 2:
                def _fl(s):
                    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))
                return _fl(lt) in _fl(at)
            return sum(t in at_ for t in lt_) >= 0.6 * len(lt_)
        # the measured lines of the page's prose: their glyphs are not the equation's
        prose = [ln["bbox_pt"] for e in order if not e.get("latex") and e.get("role") in (
                    "paragraph", "list", "section_heading", "figure_caption", "side_note", "box")
                 # ONE word is enough: `We have, y0 = 45 m, ...` and `Solving, we get t2 = 3 s`
                 # (PHY11L ch02 p007) have one word of four letters each; an equation's own
                 # line has none
                 # (or a block A2 read AS prose, however short: `Now,` (PHY11L ch06 p012) was
                 # no prose, and `a × b = ...` beside it took its glyphs and was drawn over it)
                 and (_wordy(e.get("text")) or (e.get("text_source") == "a2-agent"
                                                and re.search(r"[A-Za-z]{2,}", e.get("text") or "")))
                 # (a block with no measured lines is one line, its box: PHY11L ch12 p004's
                 # `If we fix µ and T in Eq. (12.3), we get` had none, was no prose, and the
                 # (12.6) under it took its glyphs and was drawn a line high)
                 for ln in (e.get("line_boxes_pt")
                            or ([{"bbox_pt": e["bbox_pt"], "text": e.get("text")}]
                                if e.get("bbox_pt") else []))
                 if ln.get("bbox_pt")
                 # (a layer line of plain WORDS, no `=`, stays prose even unpaired: PHY12L ch02
                 # p028's `which gives` between (2.66) and (2.67) was taken into (2.66)'s box and
                 # lost from the page and the Markdown)
                 if not ((e.get("text_source") == "pdf-text-layer"
                          and not (_wordy(ln.get("text")) and "=" not in (ln.get("text") or "")
                                   and not re.search(r"\(\s*\d+\.\d+\s*[a-z]?\s*\)", ln.get("text") or ""))
                          # ...or a line with no word, whatever block the layer put it in:
                          # PHY11L ch04 p006's `F = k m a (4.4)` came as line 2 of `i.e the
                          # Second Law can also be written as`, and (4.4) was measured alone
                          # (a wordless line with an operator: a bare `(a)` label is prose's --
                          # taken, PHY11L ch09 p006's (a)-(c) answer ran its equation up a line)
                          or (not _wordy(ln.get("text"))
                              and re.search(r"[=+×÷∫∑√<>≈−–]", ln.get("text") or "")
                              # (...but not the agent's own short sentence: PHY11L ch13 p007's
                              # `For T = 4 s,` has its `=`, and measured as the formula's it
                              # stretched x(t) = A cos (2π t/T + π/4) over it)
                              # (two letters will do: PHY11O ch05 p017's `µs = 0 in Eq. (5.21),`)
                              and not (e.get("text_source") == "a2-agent"
                                       and (_has_word(ln.get("text"))
                                            or re.search(r"[A-Za-z]{2,}", ln.get("text") or ""))
                                       and _agent_line(ln.get("text"), e.get("text"))))
                          # ...or a line whose words the agent's block does not hold: PHY11L
                          # ch12 p004's `PV = constant (12.6)` is line 1 of the layer block
                          # under it, `i.e., keeping temperature constant ...`
                          or (e.get("text_source") == "a2-agent"
                              and not _agent_line(ln.get("text"), e.get("text")))
                          # ...or a line with an `=`, in an equation's box, that the agent never
                          # wrote: PHY11L ch08 p006's `G = shearing stress (σs)/shearing strain`
                          # has every word in `The ratio of shearing stress to the corresponding
                          # shearing strain ...`, stayed that paragraph's, and its formula was
                          # measured a row low -- on `G = (F/A)/(Δx/L)`, set over it
                          or (e.get("text_source") == "a2-agent" and "=" in (ln.get("text") or "")
                              and re.sub(r"\s+", "", unicodedata.normalize("NFKC", ln.get("text") or ""))
                              not in re.sub(r"\s+", "", unicodedata.normalize("NFKC", e.get("text") or "")))
                          # ...or a line that IS an equation -- `=` and a printed number at its
                          # end -- whatever words it shares: ch09 p008's `Av = constant (9.11)`
                          # reads like `Av gives the volume flux ... remains constant`
                          or re.search(r"=.*\(\s*\d+\.\d+\s*[a-z]?\s*\)\s*$", ln.get("text") or "")
                          # (the number often a line of its own on the same row)
                          or ("=" in (ln.get("text") or "") and _on_eqno_row(ln["bbox_pt"])))
                         and _in_a2_eq(ln["bbox_pt"]))]
        # ...and a line of an EQUATION's layer block that says what the equation does not: the
        # layer read `vy = vo sin θo - g t (3.38)` with `Equation (3.37) gives the x-, and
        # y-coordinates` under it as one block (PHY11L ch03 p013), and the (3.38) box ran a line
        # deep over that prose.
        for e in order:
            if not e.get("latex"):
                continue
            own = set(w.lower() for w in words.findall((e.get("latex") or "") + " " + (e.get("text") or "")))
            for ln in e.get("line_boxes_pt") or []:
                lw = [w.lower() for w in words.findall(ln.get("text") or "")]
                if ln.get("bbox_pt") and len(lw) >= 2 and sum(w not in own for w in lw) >= 0.7 * len(lw):
                    prose.append(ln["bbox_pt"])

        # ...but a layer line whose only words are the equation's OWN is the equation's: PHY11L
        # ch06 p005 prints `Then` at the left of (6.4d)'s denominator row (`\text{Then}` in its
        # LaTeX); as a word it made the row prose, (6.4d) was measured one row deep -- its
        # numerator -- and set at a third of its size, the next sentence drawn over its foot.
        eq_words = []
        for e in eqs:
            ew = set(w.lower() for w in words.findall(" ".join(
                re.findall(r"\\text\{([^}]*)\}", e.get("latex") or ""))))
            if ew:
                eq_words.append((e["_eq_a2_box"], ew))
        if eq_words:
            def _eq_own_line(lb, lt):
                lw = [w.lower() for w in words.findall(lt or "")]
                h = max(lb[3] - lb[1], 1e-6)
                return bool(lw) and any(
                    all(w in ew for w in lw)
                    and min(lb[3], a[3] + 8) - max(lb[1], a[1] - 8) >= 0.6 * h
                    and min(lb[2], a[2] + 40) - max(lb[0], a[0] - 40) >= 0.5 * (lb[2] - lb[0])
                    for a, ew in eq_words)
            for e in order:
                if e.get("latex"):
                    continue
                for ln in e.get("line_boxes_pt") or []:
                    # (never a line of the agent's own prose: PHY11O ch13 p014's `Taking, d =
                    # 2 × 10-10 m,` is in an equation's \text AND read by A2 as a paragraph;
                    # taken, the equation was measured down over that paragraph)
                    if e.get("text_source") == "a2-agent" and _agent_line(ln.get("text"), e.get("text")):
                        continue
                    if ln.get("bbox_pt") and ln["bbox_pt"] in prose and _eq_own_line(
                            ln["bbox_pt"], ln.get("text")):
                        prose.remove(ln["bbox_pt"])

        # ...and a wordless layer line that is the END of the agent's sentence just above it:
        # PHY11L ch06 p005 wraps `For the particles of equal mass m = m1 = m2` / `= m3,`; the
        # second line has no word and lies in A2's (high) box of the equation under it, so the
        # equation took it and was typeset a line high, over the sentence's end
        agent_bl = [x for x in order if x.get("text_source") == "a2-agent" and not x.get("latex")
                    and x.get("bbox_pt") and (x.get("text") or "").strip()]
        for e in order:
            # (an equation's own layer block too: PHY12O ch01 p011's `F = 9 × 10⁹ N` was put on
            # the layer block whose first row is that sentence's end -- a row its LaTeX lacks)
            if e.get("latex"):
                _lf = re.sub(r"\\[A-Za-z]+|[{}\s^_\\]", "", e.get("latex") or "")
            elif e.get("text_source") != "pdf-text-layer":
                continue
            for ln in e.get("line_boxes_pt") or ([{"bbox_pt": e["bbox_pt"], "text": e.get("text")}]
                                                  if e.get("bbox_pt") and not e.get("latex") else []):
                if e.get("latex") and re.sub(r"\s+", "", unicodedata.normalize(
                        "NFKC", ln.get("text") or "")) in _lf:
                    continue
                # (scripts folded: A2 writes PHY12O ch01 p011's `for q₁ = q₂ = 1 C, r = 1 m`
                # with subscript digits, the layer `q1 = q2 = 1 C, r = 1 m`; unmatched, the row
                # went into `F = 9 × 10⁹ N`'s box and the sentence lost its last line)
                lb = ln.get("bbox_pt")
                lt = re.sub(r"\s+", "", unicodedata.normalize("NFKC", ln.get("text") or ""))
                if not lb or len(lt) < 3 or lb in prose:
                    continue
                if any(re.sub(r"\s+", "", unicodedata.normalize("NFKC", x["text"])).endswith(lt)
                       and (-4 <= lb[1] - x["bbox_pt"][3] <= 20
                            # (or inside the sentence's own box, its last row)
                            or x["bbox_pt"][1] <= lb[1] and lb[3] <= x["bbox_pt"][3] + 2)
                       and min(lb[2], x["bbox_pt"][2]) - max(lb[0], x["bbox_pt"][0]) > 0
                       for x in agent_bl):
                    prose.append(lb)

        # the prose lines that carry two words of four letters (a sentence, not a formula's row)
        prose_words = [ln["bbox_pt"] for e in order if not e.get("latex")
                       for ln in (e.get("line_boxes_pt") or [])
                       if ln.get("bbox_pt") and len(words.findall(ln.get("text") or "")) >= 2
                       and any(ln["bbox_pt"] == q for q in prose)]

        def in_prose(sb):
            # A prose line's scripts hang past its box: `y0` above PHY11L ch02 p007's
            # `0 = 45 + (1/2)(-10) t2^2` and `t2` under it have their CENTRES just outside their
            # lines, so they were the equation's glyphs and its box spanned all three lines --
            # the typeset equation was drawn over `We have, ...`. A glyph a prose line
            # overlaps for 30% of its height is that line's.
            cx, h = (sb[0] + sb[2]) / 2, max(sb[3] - sb[1], 1e-6)
            if any(p[0] - 1 <= cx <= p[2] + 1
                   and min(sb[3], p[3]) - max(sb[1], p[1]) >= 0.3 * h for p in prose):
                return True
            # ...and a glyph BETWEEN two prose pieces on one row is that sentence's inline maths:
            # PHY11L ch12 p007's `( We can also write v̄² as < v² >.)` prints `v̄²` between its
            # words, and taken for the formula under it, `vrms = 516 m s-1` rose over the line
            # (a fraction's numerator rides high: `22` of PHY11L ch04 p014's `a = 22/23 m s-2`
            # overlaps its line by a quarter of its height)
            row = [p for p in prose if min(sb[3], p[3]) - max(sb[1], p[1]) >= 0.2 * h]
            return (any(p[2] <= cx + 1 and cx - p[2] < 12 for p in row)
                    and any(p[0] >= cx - 1 and p[0] - cx < 12 for p in row))
        pw, ph = page["page_width_pt"], page["page_height_pt"]
        sw, sh = page.get("sheet_pt") or (pw, ph)
        dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
        # each glyph belongs to ONE equation: the one whose A2 box it is nearest (two stacked
        # equations' regions overlap -- (12.18)/(12.19), ch12 p007 -- and both took both lines)
        regs, a2s = [], [e.pop("_eq_a2_box") for e in eqs]
        on_copy = [bool(e.pop("_eq_on_copy", False)) for e in eqs]
        for a, oc in zip(a2s, on_copy):
            # A BOX TAKEN FROM THE LAYER'S COPY IS MEASURED, NOT ESTIMATED: it is where the
            # equation prints, so it reaches only 2pt past it. With A2's margins, PHY11L ch06
            # p005's (6.3b) -- moved down onto its copy -- took the denominator of (6.3a) above
            # it (A2 had (6.3a) 15pt high, a tie), and was typeset from there, over (6.3a).
            if oc:
                regs.append([a[0] - 2, a[1] - 2, a[2] + 2, a[3] + 2])
                continue
            # 40pt across: A2 put PHY11L ch04 p006's `F = k m a (4.4)` at x 424 where it prints
            # from 356, and with 20 only `(4.4)` was found (the column clamp below still holds)
            # (12pt up and down: A2 put PHY11L ch07 p006's `G = 6.67×10-11 N m2/kg2` 12pt
            # above its print, nothing was found, and the equation stood on the prose above)
            reg = [a[0] - 40, a[1] - 16, a[2] + 40, a[3] + 16]
            # ...and stays in its own column: the margin must not reach across the gutter
            # (the page's middle is not the gutter: PHY11L ch03 p013's columns are 73-301 and
            # 321-546 on a 657pt page, so a left equation held to x 328 took the right column's
            # `Or,` at 321-336 and its number (3.38) was drawn over `Since at this point ...`)
            # (by the box's middle: A2's box for PHY11L ch06 p015's (6.24b) ended at x 340, past
            # the page's middle + 10, so it was held to nothing and took the right column's `p⊥=`)
            # (...but only a box that ENDS near the middle: a summary box set across the page,
            # PHY11L ch03 p018, holds `a = ax î + ...` out to x 393, and clamped at 346 by
            # its centre the formula lost its right half to the equation above)
            if a[2] < pw / 2 + 10 or ((a[0] + a[2]) / 2 < pw / 2 - 40 and a[2] < pw / 2 + 25):
                reg[2] = min(reg[2], max(min(a[2], pw / 2 + 10) + 8, pw / 2 - 20))
            elif a[0] > pw / 2 - 10:
                reg[0] = max(reg[0], min(a[0] - 8, pw / 2 + 20))
            regs.append(reg)

        def owner(c):
            hits = [i for i, r in enumerate(regs) if r[0] <= c[0] <= r[2] and r[1] <= c[1] <= r[3]]
            if not hits:
                return None
            def dist(i):
                a = a2s[i]
                return (max(a[1] - c[1], 0, c[1] - a[3])
                        + max(a[0] - c[0], 0, c[0] - a[2]))
            return min(hits, key=dist)
        split_rows = []
        for i, e in enumerate(eqs):
            a = a2s[i]
            # A FORMULA DRAWN AS ARTWORK, its number the only text: keeps the box it was given
            # (A2's, joined with the number's) -- measured, it was the number alone
            if e.get("_eq_art"):
                e.pop("_eq_art", None)
                continue
            # ...and a glyph OUTSIDE A2's box on a prose row is that prose's inline maths:
            # PHY11O ch06 p009's `the result from (i), namely v0² = 5gL,` is line 2 of a block
            # measured one line deep, and the (6.x) under it took `v0² = 5gL` and was drawn a
            # line high, over the sentence
            def on_prose_row(s):
                cy, h = (s[1] + s[3]) / 2, max(s[3] - s[1], 1e-6)
                return ((cy < a[1] or cy > a[3])
                        and any((r[3] < a[1] + 2 or r[1] > a[3] - 2)
                                and min(s[3], r[3]) - max(s[1], r[1]) >= 0.5 * h
                                # (120pt across: PHY11L ch04 p014's `m s-2` superscript sits
                                # 87pt right of `These equations give a = 22`, its row's words)
                                and min(s[2], r[2] + 120) - max(s[0], r[0] - 120) > 0
                                for r in wordy_rows))
            got = [s for s in spans
                   if owner(((s[0] + s[2]) / 2, (s[1] + s[3]) / 2)) == i
                   and not in_prose(s) and not on_prose_row(s)]
            # (drawn glyphs only beside glyphs of its text, inside A2's box: a figure's arrowheads
            # within the 40pt margin are not the formula's)
            if got and not e.get("_eq_art"):
                got += [s for s in drawn
                        if a[0] - 2 <= s[0] and s[2] <= a[2] + 2 and a[1] - 2 <= s[1] and s[3] <= a[3] + 2
                        and owner(((s[0] + s[2]) / 2, (s[1] + s[3]) / 2)) == i
                        and not in_prose(s) and not on_prose_row(s)]
            # A PROSE LINE INSIDE THE SPAN SPLITS IT: PHY11L ch05 p007's `1/2 m v2 = m g h` took
            # `2gh` of `v2 = 2gh` two rows up, across `This equation can be written as`, and was
            # drawn from there over that line. The glyphs on the side of A2's box stay.
            for _ in range(3):
                if not got:
                    break
                gy0, gy1 = min(s[1] for s in got), max(s[3] for s in got)
                gx0, gx1 = min(s[0] for s in got), max(s[2] for s in got)
                # (glyphs wholly clear of the line on both sides: the hats of PHY11L ch03 p018's
                # `a = ax î + ay ĵ + az k̂`, set on the row of `In component form, we have :`,
                # rise 4pt over that line's top, and as glyphs "above" it they cut the row off)
                cut = next((p for p in prose if p[1] >= gy0 - 1 and p[3] <= gy1 + 1
                            and min(p[2], gx1) - max(p[0], gx0) > 0
                            and any(s[3] <= p[1] + 1 for s in got)
                            and any(s[1] >= p[3] - 1 for s in got)), None)
                if cut is None:
                    break
                ac = (a[1] + a[3]) / 2
                mid = (cut[1] + cut[3]) / 2
                up = [s for s in got if (s[1] + s[3]) / 2 < mid]
                dn = [s for s in got if (s[1] + s[3]) / 2 >= mid]
                got = up if ac < (cut[1] + cut[3]) / 2 else dn
            if not got:
                continue
            x0, y0 = min(s[0] for s in got), min(s[1] for s in got)
            x1, y1 = max(s[2] for s in got), max(s[3] for s in got)
            if y1 - y0 < 5 or x1 - x0 < 10 or max(y0 - a[3], a[1] - y1) > 16:
                continue
            # A ROW WITH NO TEXT IS STILL A ROW. PHY11L ch09 p007's `F1 = (A1/A2) F2 = ...` is
            # drawn, not set: the layer has only `= 1470 N` and `≈ 1.5 × 10³ N` under it, the box
            # was measured two rows deep for three, and the formula ran down over the sentence
            # below. With fewer measured rows than the LaTeX's, the box reaches up to A2's top
            # (never into prose).
            lx_ = e.get("latex") or ""
            if "\\begin" not in lx_ and a[1] < y0 - 6:
                ys = sorted((s[1] + s[3]) / 2 for s in got)
                rows_m = 1 + sum(1 for p_, q_ in zip(ys, ys[1:]) if q_ - p_ > 5)
                if lx_.count("\\\\") + 1 > rows_m:
                    above = [p[3] for p in prose if p[3] <= y0 + 1 and p[3] > a[1]
                             and min(p[2], x1) - max(p[0], x0) > 0]
                    y0 = max([a[1]] + [v + 1 for v in above])
                    x0, x1 = min(x0, a[0]), max(x1, a[2])
            # ...and DOWN to A2's foot, the same case the other way: PHY11L ch10 p015's `H = ... =
            # ...` has its second row (`= (K1K2/(K1+K2)) A(T1-T0)/L = ...`) drawn as art; measured
            # one row deep, the two rows were crushed into it and the second row's fraction bars
            # printed under it as stray rules (never into prose)
            # A FORMULA PARTLY DRAWN AS A PICTURE takes the picture's box: PHY11L ch10 p019's
            # (10.19) sets `dQ/dt` as an image, the layer holding only `– (10.19)`; measured on
            # those, the box was one text row and the picture printed under the typeset formula
            for o in order:
                ob = o.get("bbox_pt")
                if (o is e or not ob or (o.get("text") or "").strip()
                        or o.get("role") not in ("figure", "page_furniture")):
                    continue
                aw, ah = ob[2] - ob[0], ob[3] - ob[1]
                if (0 < ah < 3 * max(y1 - y0, 8) and aw < 0.5 * page["page_width_pt"]
                        and min(ob[2], x1) - max(ob[0], x0) >= 0.5 * aw
                        and min(ob[3], y1) - max(ob[1], y0) >= 0.4 * ah):
                    x0, y0, x1, y1 = min(x0, ob[0]), min(y0, ob[1]), max(x1, ob[2]), max(y1, ob[3])
                    e["_eq_art_box"] = list(ob)
            if "\\begin" not in lx_ and a[3] > y1 + 6:
                ys = sorted((s[1] + s[3]) / 2 for s in got)
                rows_m = 1 + sum(1 for p_, q_ in zip(ys, ys[1:]) if q_ - p_ > 5)
                # (or, the rows measured, A2's box running on 12pt+ past them over NOTHING the
                # layer printed: the drawn row's own glyphs -- `(`, `=` -- were measured with
                # the first row, and only its pictured fractions lay below)
                _empty = (a[3] > y1 + 12 and lx_.count("\\\\") >= 1 and not any(
                    min(ob_[2], x1) - max(ob_[0], x0) > 0 and y1 + 1 < ob_[1] < a[3]
                    for ob_ in (o_.get("bbox_pt") for o_ in order
                                if o_ is not e and (o_.get("text") or "").strip())
                    if ob_))
                if lx_.count("\\\\") + 1 > rows_m or _empty:
                    below_ = [p[1] for p in prose if p[1] >= y1 - 1 and p[1] < a[3]
                              and min(p[2], x1) - max(p[0], x0) > 0]
                    y1 = min([a[3]] + [v - 1 for v in below_])
                    x0, x1 = min(x0, a[0]), max(x1, a[2])
            # A ROW WHOSE LEFT SIDE IS DRAWN: PHY11L ch14 p010's (14.23) sets `v = [1.01 x 10^5 N
            # m^-2 / 1.29 kg m^-3]^1/2` as vector art and only `= 280 m s-1 (14.23)` as text; the
            # box was that tail, the formula was squeezed into it with its number run on, and its
            # bracket rose over the line above. Measured text that OPENS on `=` under LaTeX with
            # a left-hand side reaches left to A2's box, and to its depth (never into prose).
            lead = min(got, key=lambda s: s[0])
            lhs = re.split(r"(?<![<>!])=", lx_, maxsplit=1)[0].strip() if "=" in lx_ else ""
            if (lhs and re.match(r"\s*[=≈]", span_text.get(tuple(lead), "") or "")
                    and a[0] < x0 - 20):
                x0 = a[0]
                above = [p[3] for p in prose if p[3] <= y0 + 1 and p[3] > a[1]
                         and min(p[2], x1) - max(p[0], x0) > 0]
                below_ = [p[1] for p in prose if p[1] >= y1 - 1 and p[1] < a[3]
                          and min(p[2], x1) - max(p[0], x0) > 0]
                y0 = min(y0, max([a[1]] + [v + 1 for v in above]))
                y1 = max(y1, min([a[3]] + [v - 1 for v in below_]))
            e["bbox_pt"] = [x0, y0, x1, y1]
            e["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
            e["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                               round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
            e.pop("line_boxes_pt", None)
            e["layout_source"] = "measured"
            stats["equations_measured"] = stats.get("equations_measured", 0) + 1
            # AN ITEM'S LABEL AT THE FORMULA'S HEAD is the formula's: PHY11L ch09 p006's part (b)
            # prints `(b)` left of `Gauge pressure is P - P_a = ...`; A2S read the row without it
            # (an item label, not the equation's), the layer's `(b)` lay inside the measured box
            # and was dropped as the formula's scrap, and part (b) printed with no label.
            if y1 > y0 and not re.match(r"\s*\\text\{\s*\(", e.get("latex") or ""):
                for o in list(order):
                    ob, ot = o.get("bbox_pt"), (o.get("text") or "").strip()
                    if (o is e or not ob or o.get("latex") or o.get("text_source") != "pdf-text-layer"
                            or not re.fullmatch(r"\((?:[a-h]|i{1,3}|iv|v|vi{0,3})\)", ot)):
                        continue
                    cy = (ob[1] + ob[3]) / 2
                    if (x0 - 4 <= ob[0] <= x0 + 0.15 * (x1 - x0) and ob[2] < x0 + 0.25 * (x1 - x0)
                            and y0 - 3 <= cy <= y0 + 0.4 * (y1 - y0)):
                        e["latex"] = "\\text{" + ot + "}\\quad " + e["latex"]
                        e["text"] = ot + " " + (e.get("text") or "")
                        order.remove(o)
                        stats["equation_labels_kept"] = stats.get("equation_labels_kept", 0) + 1
                        break
            # WHERE THE NUMBER PRINTS, as a share of the box's depth. NCERT sets one number
            # beside a display's first row (PHY11L ch08 p009's (8.15)) or its last (PHY11L ch07
            # p008's (7.24)); the page says which. Its own line, right of the formula's middle.
            _no = re.sub(r"\s+", "", e.get("eq_number") or "")
            if _no and y1 > y0:
                for _b in _dict:
                    for _ln in _b.get("lines", []):
                        _t = re.sub(r"\s+", "", "".join(s["text"] for s in _ln["spans"]))
                        _lb = _ln["bbox"]
                        if (_t.endswith(_no) and len(_t) <= len(_no) + 2
                                and y0 - 4 <= (_lb[1] + _lb[3]) / 2 <= y1 + 4
                                and _lb[0] > (x0 + x1) / 2):
                            e["eq_number_at"] = round(min(1.0, max(0.0, ((_lb[1] + _lb[3]) / 2 - y0)
                                                                    / (y1 - y0))), 3)
                            break
                    if "eq_number_at" in e:
                        break
            # ...and SEVERAL NUMBERS EACH ON A ROW OF ITS OWN, under its formula row: PHY11O ch15
            # p011 prints `y (x, t) = a sin (kx - ωt) + a sin (kx - ωt + φ)`, `(15.29)` under it at
            # the right, `= a[2 sin [...] cos φ/2]`, `(15.30)` under that. Held beside the rows,
            # the numbers took their width and the formula printed at 6pt.
            _nos = re.findall(r"\(\s*\d+\.\d+\s*[a-z]?\s*\)", e.get("eq_number") or "")
            if len(_nos) > 1 and y1 > y0:
                _lines = [(_ln["bbox"], re.sub(r"\s+", "", "".join(s["text"] for s in _ln["spans"])))
                          for _b in _dict for _ln in _b.get("lines", [])]
                _at, _own = [], True
                for _n in _nos:
                    _n = re.sub(r"\s+", "", _n)
                    _hit = next((lb for lb, t in _lines if t.endswith(_n) and len(t) <= len(_n) + 2
                                 and y0 - 4 <= (lb[1] + lb[3]) / 2 <= y1 + 4
                                 and lb[0] > (x0 + x1) / 2), None)
                    if _hit is None:
                        _at = []
                        break
                    _at.append(round(min(1.0, max(0.0, ((_hit[1] + _hit[3]) / 2 - y0) / (y1 - y0))), 3))
                    # its row is its own when no glyph of the formula, left of it, shares the row
                    _h = _hit[3] - _hit[1]
                    if any(lb is not _hit and lb[2] <= _hit[0] + 1 and lb[0] >= x0 - 4
                           and min(lb[3], _hit[3]) - max(lb[1], _hit[1]) > 0.3 * _h
                           for lb, t in _lines if t and not re.fullmatch(r"\(?\d+\.\d+[a-z]?\)?", t)):
                        _own = False
                if _at and _at == sorted(_at):
                    e["eq_numbers_at"] = _at
                    if _own:
                        e["eq_numbers_own_row"] = True
            # A FIRST ROW SET BESIDE PROSE. PHY11L ch03 p018 prints `In component form, we have
            # : a = ax î + ay ĵ + az k̂` as one line and `where, ax = dvx/dt, ...` under it from
            # the margin: one box for both rows starts at the margin, and the formula's first
            # row was drawn over the sentence. A two-row formula whose first row shares a prose
            # line's row, right of it, is set as two: that row beside the prose, the rest under.
            lx = e.get("latex") or ""
            brk = lx.find("\\\\")
            # (a real sentence: `y (x, t) = a sin (kx - wt) + ...` counts as prose by its three
            # short words, PHY11O ch15 p011, and its formula was split across it)
            # (in the formula's own column: PHY11O ch15 p011's (15.29) took a left-column line
            # on its row for its sentence)
            row = next((p for p in prose_words if x0 - 30 <= p[0] <= x0 + 2 and p[2] > x0 + 20
                        and p[3] < y1 - 8
                        and min(p[3], y1) - max(p[1], y0) > 0.5 * (p[3] - p[1])
                        and p[1] <= y0 + 8), None)
            if row is not None and brk > 0 and "\\begin" not in lx and lx.count("\\\\") == 1:
                r1 = [s for s in got if (s[1] + s[3]) / 2 < row[3] + 1 and s[0] >= row[2] - 2]
                r2 = [s for s in got if (s[1] + s[3]) / 2 >= row[3] + 1]
                # (the whole first row right of the prose: PHY11O ch15 p011's `y (x, t) = a sin
                # ... (15.29)` starts at the margin under its sentence, and split there it lost
                # its left half to the second row)
                left = [s for s in got if (s[1] + s[3]) / 2 < row[3] + 1 and s[0] < row[2] - 2]
                if r1 and r2 and not left:
                    def _box(ss):
                        b = [min(s[0] for s in ss), min(s[1] for s in ss),
                             max(s[2] for s in ss), max(s[3] for s in ss)]
                        return b, [round(b[0] / pw, 4), round(b[1] / ph, 4), round(b[2] / pw, 4),
                                   round(b[3] / ph, 4)], [round((b[0] + dx) / sw, 4),
                                                          round((b[1] + dy) / sh, 4),
                                                          round((b[2] + dx) / sw, 4),
                                                          round((b[3] + dy) / sh, 4)]
                    e2 = dict(e)
                    e["latex"], e2["latex"] = lx[:brk].strip(), lx[brk + 2:].strip()
                    e2.pop("eq_number", None)
                    e2["text"] = e2["latex"]
                    e2["runs"] = [{"t": e2["latex"], "b": False, "i": False, "sc": False,
                                   "script": None}]
                    e["bbox_pt"], e["bbox"], e["bbox_sheet"] = _box(r1)
                    e2["bbox_pt"], e2["bbox"], e2["bbox_sheet"] = _box(r2)
                    order.insert(order.index(e) + 1, e2)
                    split_rows.append(e2)
                    stats["equations_split_beside_prose"] = stats.get(
                        "equations_split_beside_prose", 0) + 1
        # THE LAYER'S COPY OF A TYPESET EQUATION GOES. PHY11L ch02 p005's `v2 = v02 + 2ax (2.8)`
        # stayed a text-layer paragraph beside its typeset (2.8) and printed under it: a layer
        # line with no word of four letters that an equation's measured box lies across (most of
        # the line's height, the equation inside its width) is that equation's flattening.
        eqs = eqs + split_rows
        eq_boxes = [e["bbox_pt"] for e in eqs if e.get("layout_source") == "measured"]
        # ...and a copy that DOES carry words: `Fb cos θ = Fa (by equilibrium)` (PHY11L ch09
        # p003), `G = shearing stress (σs)/shearing strain` (ch08 p006) printed twice, typeset
        # and flat, one over the other. A layer line lying across an equation whose tokens are
        # nearly all the equation's own is its flattening, whatever its words.
        def _toks(t):
            # `F_b` / `Fₐ` (the equation) and `Fb` / `Fa` (the layer) are one token
            import unicodedata
            t = unicodedata.normalize("NFKC", t or "")
            t = re.sub(r"\\[A-Za-z]+", " ", t)
            t = re.sub(r"[_{}^]", "", t)
            return [w.lower() for w in re.findall(r"[A-Za-z]{2,}|\d+", t)]

        def _copy_of(o):
            ob = o["bbox_pt"]
            ot = _toks(o.get("text"))
            for e in eqs:
                q = e.get("bbox_pt")
                if not q:
                    continue
                if min(q[3], ob[3]) - max(q[1], ob[1]) < 0.6 * (ob[3] - ob[1]):
                    continue
                if min(q[2], ob[2]) - max(q[0], ob[0]) < 0.5 * min(q[2] - q[0], ob[2] - ob[0]):
                    continue
                # (never a line with numbers the formula does not print: PHY11L ch07 p011's
                # `= 6.48 × 1023 kg.`, the result A2S left out, went as (M_m)'s "copy")
                held_ = re.sub(r"[\s{}^_]", "", (e.get("latex") or "") + (e.get("text") or "")
                               + (e.get("eq_number") or ""))
                if any(n_ not in held_ for n_ in re.findall(r"\d+\.\d+|\d{3,}", o.get("text") or "")):
                    continue
                if not words.findall(o.get("text") or "") and q[0] >= ob[0] - 2 and q[2] <= ob[2] + 2:
                    return True
                # (its number is its own, and a lead-in word the layer ran into it is not a
                # sentence: PHY12L ch07 p011's `where Z = R2 + (XC − XL )2 (7.26)` scored 4 of 7
                # and printed under the typeset (7.26))
                et = set(_toks((e.get("text") or "") + " " + (e.get("latex") or "") + " "
                               + (e.get("eq_number") or "")))
                ot_ = [t for t in ot if t not in _LEAD_INS] or ot
                if ot and sum(t in et for t in ot_) >= 0.7 * len(ot_):
                    return True
            return False
        # (a layer copy typed `box` too: PHY11L ch06 p005's `X = m x( 1 + x2 + x3 ) = ...`)
        drop = [o for o in order
                if o.get("text_source") == "pdf-text-layer" and not o.get("latex")
                and o.get("role") in ("paragraph", "list", "box", "side_note") and o.get("bbox_pt")
                and _copy_of(o)]
        # ...LINE BY LINE where the layer block mixes an equation with other lines: PHY11L ch10
        # p019 holds `loge (T2 - T1) = -Kt + c (10.22)` (no A2S read -- its only source) above
        # `or T2 = T1 + C' e^-Kt; where C' = e^c (10.23)` (typeset); ch08 p006 holds `called the
        # modulus of rigidity.` (already A2's prose) above `G = shearing stress ...` (typeset).
        # A line lying on an equation, or whose words an overlapping agent block already has,
        # goes; the rest stays, its box and text cut to what is left.
        agent = [e for e in order if e.get("text_source") == "a2-agent" and e.get("bbox_pt")]
        eqb = [e["bbox_pt"] for e in eqs if e.get("bbox_pt")]

        def _on(lb, boxes, frac=0.6):
            h = max(lb[3] - lb[1], 1e-6)
            return any(min(lb[3], q[3]) - max(lb[1], q[1]) >= frac * h
                       and min(lb[2], q[2]) - max(lb[0], q[0]) > 0.3 * (lb[2] - lb[0])
                       for q in boxes)
        for o in order:
            if (o in drop or o.get("text_source") != "pdf-text-layer" or o.get("latex")
                    or o.get("role") not in ("paragraph", "list") or not o.get("bbox_pt")):
                continue
            lines = [ln for ln in o.get("line_boxes_pt") or [] if ln.get("bbox_pt")]
            if len(lines) < 2 or not _on(o["bbox_pt"], eqb, 0.0001):
                continue
            keep = []
            for ln in lines:
                lb = ln["bbox_pt"]
                if _on(lb, eqb):
                    continue
                lt = _toks(ln.get("text"))
                host = [a for a in agent if _on(lb, [a["bbox_pt"]], 0.3)]
                if lt and host and sum(t in set(_toks(" ".join(a.get("text") or "" for a in host)))
                                       for t in lt) >= 0.8 * len(lt):
                    continue
                keep.append(ln)
            if len(keep) == len(lines):
                continue
            if not keep:
                drop.append(o)
                continue
            text = " ".join((ln.get("text") or "").strip() for ln in keep).strip()
            x0 = min(ln["bbox_pt"][0] for ln in keep); y0 = min(ln["bbox_pt"][1] for ln in keep)
            x1 = max(ln["bbox_pt"][2] for ln in keep); y1 = max(ln["bbox_pt"][3] for ln in keep)
            # (in the style of the run that holds the kept words, not the block's first run:
            # PHY12L ch02 p028's `which gives` kept the italic `Q` of (2.65) and printed italic)
            _rs = o.get("runs") or [{}]
            like = next((r for r in _rs if text and text in (r.get("t") or "")), None) or next(
                (r for r in _rs if (r.get("t") or "").strip() and not r.get("script")
                 and (r.get("t") or "").strip() in text and len((r.get("t") or "").strip()) > 3),
                _rs[0])
            o["text"] = text
            o["runs"] = [dict({k: v for k, v in like.items() if k != "t"}, t=text)]
            o["line_boxes_pt"] = keep
            o["line_count"] = len(keep)
            o["bbox_pt"] = [x0, y0, x1, y1]
            o["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
            o["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                               round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
            stats["equation_layer_lines_cut"] = (stats.get("equation_layer_lines_cut", 0)
                                                 + len(lines) - len(keep))
        # A PROSE BOX DOES NOT HOLD AN EQUATION'S LINE. The layer groups a display line with the
        # paragraph under it, so `Here Px, Py and Pz are ...` (PHY11L ch06 p010) was measured
        # from `Px = c1, Py = c2 and Pz = c3 (6.18 b)` down and set over it -- the agent's words
        # never held the formula, only the box did. Such a paragraph's measured lines lying on
        # an equation leave its box (its text is untouched).
        # (over a COPY of the page's list: a shed line rebuilt as text is inserted before its
        # block, and walking the live list met that block again and again -- PHY11L ch08's build
        # never finished, once its re-read equations sat on lines a paragraph still held)
        for o in list(order):
            if (o.get("text_source") != "a2-agent" or o.get("latex") or not o.get("bbox_pt")
                    or o.get("role") not in ("paragraph", "list", "box")):
                continue
            lines = [ln for ln in o.get("line_boxes_pt") or [] if ln.get("bbox_pt")]
            if len(lines) < 2:
                continue
            # ...and a bare part label set on an equation's row: PHY11L ch09 p006's `(b)` heads
            # the `Gauge pressure is ...` derivation A2 typed whole, and as the last line of the
            # `(a) From Eq. (9.6) ...` block it stretched that block down over two equations
            def _label_on_eq_row(lb, t):
                h = max(lb[3] - lb[1], 1e-6)
                # (an equation's own NUMBER too: `(12.6)` stood alone on `PV = constant`'s row,
                # in the layer block of `i.e., keeping temperature constant ...`, ch12 p004)
                return (re.fullmatch(r"\s*\(\s*(?:[a-z]{1,3}|\d+\.\d+\s*[a-z]?)\s*\)\s*", t or "")
                        is not None
                        and any(min(lb[3], q[3]) - max(lb[1], q[1]) >= 0.5 * h for q in eqb))
            # (and a line of no word -- a formula's own denominator, PHY11L ch07 p006's `r` of
            # (7.9)'s Gm(M_r)/r², taken into `We assume that the entire earth ...` -- that
            # touches an equation at all: the paragraph flowed from inside the formula)
            on_eq = [ln for ln in lines if _on(ln["bbox_pt"], eqb)
                     or _label_on_eq_row(ln["bbox_pt"], ln.get("text"))
                     or (not re.search(r"[A-Za-z]{3,}", ln.get("text") or "")
                         and _on(ln["bbox_pt"], eqb, 0.25))]
            if not on_eq or len(on_eq) == len(lines):
                continue
            keep = [ln for ln in lines if ln not in on_eq]
            # A LINE THE FORMULA DOES NOT HOLD stays text. A2S excluded PHY11L ch07 p011's
            # `= 6.48 × 10²³ kg.` (just under its box) and the line, the head of the `(ii) Once
            # again ...` layer block, left that block's box here -- printed nowhere. A shed line
            # whose numbers no equation on its row carries is rebuilt from the PDF where it lies.
            for ln in on_eq:
                nums = re.findall(r"\d+(?:\.\d+)?", re.sub(r"\s", "", ln.get("text") or ""))
                if len([n_ for n_ in nums if len(n_) >= 3]) < 1:
                    continue
                lb = ln["bbox_pt"]
                held = " ".join((q.get("latex") or "") + " " + (q.get("text") or "") + " "
                                + (q.get("eq_number") or "") for q in eqs
                                if q.get("bbox_pt") and min(q["bbox_pt"][3], lb[3])
                                - max(q["bbox_pt"][1], lb[1]) > 0)
                held = re.sub(r"[\s{}^_]", "", held)
                if all(n_ in held for n_ in nums if len(n_) >= 3):
                    continue
                import extract_page_layout as _epl
                pl = [l_ for b_ in _dict for l_ in b_.get("lines", [])
                      if lb[0] - 2 <= (l_["bbox"][0] + l_["bbox"][2]) / 2 <= lb[2] + 2
                      and lb[1] - 2 <= (l_["bbox"][1] + l_["bbox"][3]) / 2 <= lb[3] + 2]
                if not pl:
                    continue
                runs_, text_, _d = _epl.runs_for_lines(pl)
                if not text_.strip():
                    continue
                el_ = {"role": "paragraph", "text": text_.strip(), "runs": runs_,
                       "text_source": "pdf-text-layer", "column": o.get("column", "body"),
                       "size_rel": 1.0, "bbox_pt": list(lb),
                       "bbox": [round(lb[0] / pw, 4), round(lb[1] / ph, 4),
                                round(lb[2] / pw, 4), round(lb[3] / ph, 4)],
                       "bbox_sheet": [round((lb[0] + dx) / sw, 4), round((lb[1] + dy) / sh, 4),
                                      round((lb[2] + dx) / sw, 4), round((lb[3] + dy) / sh, 4)],
                       "line_count": 1, "line_boxes_pt": [ln]}
                order.insert(order.index(o), el_)
                # ...and the formula's measured box gives that row back (its glyphs were
                # measured into it, and the two printed over each other)
                for q in eqs:
                    qb = q.get("bbox_pt")
                    if not qb or min(qb[3], lb[3]) - max(qb[1], lb[1]) <= 0:
                        continue
                    if (lb[1] + lb[3]) / 2 > (qb[1] + qb[3]) / 2 and lb[1] - 1 > qb[1] + 8:
                        qb = [qb[0], qb[1], qb[2], lb[1] - 1]
                    elif (lb[1] + lb[3]) / 2 <= (qb[1] + qb[3]) / 2 and lb[3] + 1 < qb[3] - 8:
                        qb = [qb[0], lb[3] + 1, qb[2], qb[3]]
                    else:
                        continue
                    q["bbox_pt"] = qb
                    q["bbox"] = [round(qb[0] / pw, 4), round(qb[1] / ph, 4),
                                 round(qb[2] / pw, 4), round(qb[3] / ph, 4)]
                    q["bbox_sheet"] = [round((qb[0] + dx) / sw, 4), round((qb[1] + dy) / sh, 4),
                                       round((qb[2] + dx) / sw, 4), round((qb[3] + dy) / sh, 4)]
                stats["equation_lines_kept_as_text"] = stats.get("equation_lines_kept_as_text", 0) + 1
            # only lines at the head or the foot of the block: an equation set INSIDE a
            # paragraph's run is the inline-maths case, handled where the page is drawn
            idx = [lines.index(ln) for ln in on_eq]
            if not all(k < len(on_eq) or k >= len(lines) - len(on_eq) for k in idx):
                continue
            x0 = min(ln["bbox_pt"][0] for ln in keep); y0 = min(ln["bbox_pt"][1] for ln in keep)
            x1 = max(ln["bbox_pt"][2] for ln in keep); y1 = max(ln["bbox_pt"][3] for ln in keep)
            x0, x1 = min(x0, o["bbox_pt"][0]), max(x1, o["bbox_pt"][2])
            o["line_boxes_pt"] = keep
            o["line_count"] = len(keep)
            o["bbox_pt"] = [x0, y0, x1, y1]
            o["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
            o["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                               round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
            stats["prose_boxes_off_equations"] = stats.get("prose_boxes_off_equations", 0) + 1
        # ONE ROW SHARED WITH AN EQUATION: the prose beside it keeps only its own side. The layer
        # gives `Z = R2 + XC − XL 2  is called the impedance of the circuit.` as one line (PHY12O
        # ch07 p030); the equation took its box from A2S and the words kept the whole row, so
        # `is called the impedance ...` was spread across the line, over the formula.
        for o in order:
            ob = o.get("bbox_pt")
            if (o in drop or o.get("latex") or not ob or o.get("role") not in ("paragraph", "box", "list")
                    or ob[3] - ob[1] > 18 or not (o.get("text") or "").strip()):
                continue
            w = ob[2] - ob[0]
            for q in eqb:
                if min(q[3], ob[3]) - max(q[1], ob[1]) < 0.6 * (ob[3] - ob[1]):
                    continue
                if q[0] - ob[0] < 0.25 * w and ob[0] - 4 <= q[0] and q[2] < ob[2] - 40:
                    x0, x1 = q[2] + 3, ob[2]
                elif ob[2] - q[2] < 0.25 * w and q[2] <= ob[2] + 4 and q[0] > ob[0] + 40:
                    x0, x1 = ob[0], q[0] - 3
                else:
                    continue
                # (only where the words fit the side left over -- never a sentence squeezed)
                size = ob[3] - ob[1]
                if len(o.get("text") or "") * 0.42 * size > (x1 - x0) * 1.15:
                    continue
                o["bbox_pt"] = [x0, ob[1], x1, ob[3]]
                o["bbox"] = [round(x0 / pw, 4), round(ob[1] / ph, 4), round(x1 / pw, 4),
                             round(ob[3] / ph, 4)]
                o["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((ob[1] + dy) / sh, 4),
                                   round((x1 + dx) / sw, 4), round((ob[3] + dy) / sh, 4)]
                o.pop("line_boxes_pt", None)
                stats["prose_beside_equation_row"] = stats.get("prose_beside_equation_row", 0) + 1
                break
        # A BLOCK'S LAST WORDS, LEFT OVER. PHY11L ch07 p011's `(ii) Once again Kepler's third
        # law comes to our` / `aid,` -- A2's block took the first line, the layer's `aid,` (set
        # at the column's edge) stayed apart and printed the word a second time. A leftover of a
        # few words that the agent block just above it ENDS with is that block's last line.
        for o in order:
            ob = o.get("bbox_pt")
            t = re.sub(r"\s+", " ", o.get("text") or "").strip()
            if (o in drop or not ob or o.get("text_source") != "pdf-text-layer" or o.get("latex")
                    or o.get("a2_block_n") is not None or not t or len(t.split()) > 3
                    or not re.search(r"[A-Za-z]{2,}", t)):
                continue
            host = next((h for h in order if h is not o and h.get("text_source") in ("a2-agent", "a2s-agent")
                         and h.get("bbox_pt") and not h.get("latex")
                         and 0 <= ob[1] - h["bbox_pt"][3] <= 8
                         and min(h["bbox_pt"][2], ob[2]) - max(h["bbox_pt"][0], ob[0]) > -30
                         and re.sub(r"\s+", " ", h.get("text") or "").strip().endswith(t)), None)
            if host is None:
                continue
            hb = host["bbox_pt"]
            nb = [min(hb[0], ob[0]), hb[1], max(hb[2], ob[2]), max(hb[3], ob[3])]
            host["bbox_pt"] = nb
            host["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
            host["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                  round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
            host["line_count"] = (host.get("line_count") or 1) + 1
            if host.get("line_boxes_pt") is not None:
                host["line_boxes_pt"] = list(host["line_boxes_pt"]) + list(o.get("line_boxes_pt") or [])
            drop.append(o)
            stats["block_tails_rejoined"] = stats.get("block_tails_rejoined", 0) + 1
        # AN EQUATION'S BOX GIVES BACK A TEXT LINE AT ITS EDGE. Measured from every glyph in
        # A2's box, (M_m)'s derivation on PHY11L ch07 p011 took in the row of `= 6.48 × 1023 kg.`
        # under it, which stays text (A2S left it out): the formula was set over that line.
        for o in order:
            ob = o.get("bbox_pt")
            if (o in drop or not ob or o.get("latex") or o.get("role") not in ("paragraph", "list", "box")
                    or not (o.get("text") or "").strip()):
                continue
            for q in [e for e in order if e.get("latex") and e.get("bbox_pt") and e is not o]:
                qb = q["bbox_pt"]
                if min(qb[2], ob[2]) - max(qb[0], ob[0]) <= 0 or min(qb[3], ob[3]) - max(qb[1], ob[1]) <= 0:
                    continue
                # (only a line the formula does NOT print: PHY11O ch10 p006's own rows `= 1.01 ×
                # 105 Pa`, `≈ 103 atm` -- the formula's layer copy -- cut (a)'s box to one row)
                _held = re.sub(r"[\s{}^_]", "", (q.get("latex") or "") + (q.get("eq_number") or ""))
                _nums = re.findall(r"\d+\.\d+|\d{3,}", re.sub(r"\s", "", o.get("text") or ""))
                if not _nums or all(n_ in _held for n_ in _nums):
                    continue
                if ob[1] > qb[1] + 0.6 * (qb[3] - qb[1]) and ob[1] - 1 > qb[1] + 8:
                    nb = [qb[0], qb[1], qb[2], ob[1] - 1]
                elif ob[3] < qb[1] + 0.4 * (qb[3] - qb[1]) and ob[3] + 1 < qb[3] - 8:
                    nb = [qb[0], ob[3] + 1, qb[2], qb[3]]
                else:
                    continue
                q["bbox_pt"] = nb
                q["bbox"] = [round(nb[0] / pw, 4), round(nb[1] / ph, 4), round(nb[2] / pw, 4), round(nb[3] / ph, 4)]
                q["bbox_sheet"] = [round((nb[0] + dx) / sw, 4), round((nb[1] + dy) / sh, 4),
                                   round((nb[2] + dx) / sw, 4), round((nb[3] + dy) / sh, 4)]
                stats["equation_boxes_off_text"] = stats.get("equation_boxes_off_text", 0) + 1
        # ...AND A LOOSE WORD OF ONE: PHY11L ch08 p008's `wire` -- the end of a fraction's
        # `(volume of the wire)` -- stood alone on the first line of the paragraph under it. A
        # one-word layer leftover beside an equation whose LaTeX prints that word goes.
        for o in order:
            ob = o.get("bbox_pt")
            t = (o.get("text") or "").strip()
            if (o in drop or not ob or o.get("text_source") != "pdf-text-layer" or o.get("latex")
                    or o.get("a2_block_n") is not None or not re.fullmatch(r"[A-Za-z]{3,}", t)):
                continue
            for q in order:
                qb = q.get("bbox_pt")
                if (q.get("latex") and qb and t.lower() in (q.get("latex") or "").lower()
                        and ob[0] < qb[2] + 12 and ob[2] > qb[0] - 12
                        and ob[1] < qb[3] + 12 and ob[3] > qb[1] - 12):
                    drop.append(o)
                    stats["equation_words_dropped"] = stats.get("equation_words_dropped", 0) + 1
                    break
        # AN EQUATION'S LOOSE GLYPHS. The layer gives a formula's stray letters as blocks of
        # their own -- PHY11L ch07 p011's `E` under (7.34), `T`, `R`, `E` round T_M²/T_E², the
        # `=` of a derivation -- and each printed as a lone letter beside the typeset formula.
        # A layer leftover of one or two characters on or within 12pt of an equation goes.
        for o in order:
            ob = o.get("bbox_pt")
            t = re.sub(r"\s+", "", o.get("text") or "")
            if (o in drop or not ob or o.get("text_source") != "pdf-text-layer" or o.get("latex")
                    or o.get("a2_block_n") is not None or not 0 < len(t) <= 2
                    or re.search(r"[◄►⊳⊲▶◀■□▲▼]", t)
                    or o.get("role") not in ("paragraph", "side_note", "list", "box")):
                continue
            if any(ob[0] < q[2] + 12 and ob[2] > q[0] - 12 and ob[1] < q[3] + 12 and ob[3] > q[1] - 12
                   for q in eqb):
                drop.append(o)
                stats["equation_glyphs_dropped"] = stats.get("equation_glyphs_dropped", 0) + 1
                continue
            # ...or of INLINE maths inside a paragraph whose words already hold it: PHY11L ch07
            # p007's stacked `g = GM_E/R_E²` left its `g` as a block of its own, printed under
            # `can expand`
            oa = max((ob[2] - ob[0]) * (ob[3] - ob[1]), 1e-6)
            for h in order:
                hb = h.get("bbox_pt")
                if (h is o or not hb or h.get("latex") or h.get("text_source") not in ("a2-agent", "a2s-agent")
                        or t.lower() not in (h.get("text") or "").lower().replace(" ", "")):
                    continue
                ix = min(ob[2], hb[2]) - max(ob[0], hb[0])
                iy = min(ob[3], hb[3]) - max(ob[1], hb[1])
                if ix > 0 and iy > 0 and ix * iy >= 0.5 * oa:
                    drop.append(o)
                    stats["inline_glyphs_dropped"] = stats.get("inline_glyphs_dropped", 0) + 1
                    break
        if drop:
            page["elements_in_reading_order"] = [o for o in order if not any(o is x for x in drop)]
            stats["equation_layer_copies_dropped"] = (stats.get("equation_layer_copies_dropped", 0)
                                                      + len(drop))
