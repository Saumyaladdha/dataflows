#!/usr/bin/env python3
"""Put the A2 AGENT's page text onto the PDF's measured layout.

    from join_agent_text import apply_agent_text
    stats = apply_agent_text(layout, "BIO11L-ch03")

WHY THIS EXISTS -- THE DIVISION OF LABOUR, MEASURED
----------------------------------------------------
Two sources describe the same page and each is authoritative about different things.

`extract_page_layout.py` reads the PDF's text layer. For GEOMETRY it is exact and an agent
cannot compete: the bbox of every block to a tenth of a point, the font name, the colour, the
type size, the printed line pitch, which side of the spread the page is. For RUNNING PROSE it
is also excellent -- compared block for block against the agent's own reads on 23 pages of
BIO11L ch01 and ch03, the agent found zero words the text layer had missed.

But for NOTATION it is quietly wrong, and that is the whole problem:

    'C6H12O6 (Glucose)'    the subscripts of C(6)H(12)O(6) flattened to inline digits
    '(CH )'                the subscript digits dropped from the string ENTIRELY
    'CH OH'                the same
    'OCH2' 'HOCH2' 'HO'    a structural formula shattered into unordered fragments

and across the whole of BIO11L ch09 -- Biomolecules, a chapter of H2O and CO2 -- PyMuPDF
reported 9 superscript runs and ZERO subscript runs, because it does not flag subscripts at
all. The project had already measured the same defect in physics and written step A2N for it:
NCERT's `2.0 x 10^11 Pa` comes out of the text layer as `2.0 x 1011 Pa`. That is not a
typographic blemish, it is a materially wrong NUMBER stored as verified NCERT text, which D4
then quotes to a student as evidence.

So: the text layer owns the LAYOUT, the agent owns the WORDS. This module is the join.

HOW THE JOIN IS MADE, AND WHY NOT BY POSITION
----------------------------------------------
A2 blocks carry no coordinates -- the agent is asked for the page's content, in reading order,
not for pixel boxes. Both sides are therefore ordered sequences of blocks over the same page,
which makes this a sequence ALIGNMENT, not a lookup. `difflib` aligns them on normalised text
so a block the agent merged or split still lands against the right neighbours, and anything
that does not align is left carrying its text-layer text and counted, rather than being
silently matched to the nearest thing.

Every element records where its text came from (`text_source`), so no page can claim agent
provenance it does not have.
"""

import collections
import difflib
import glob
import json
import os
import hindi_re as re
import book_design as _bd12
import unicodedata

# Most settled run wins, matching build_html_layout_data.py's own ordering.
_RUN_PRIORITY = {"adjudicated": 0, "retry3": 1, "retry2": 2, "retry1": 3, "runB": 4, "runA": 5}

# The roles that carry a page's readable text. Furniture is excluded deliberately: the folio and
# the running head are measured off the page and must not be replaced by a block the agent
# happened to emit, and A2's brief tells it to drop the running header/footer anyway.
_TEXT_ROLES = ("paragraph", "list", "section_heading", "figure_caption",
               "chapter_title", "side_note", "contents_entry")

_A2_KIND_TO_ROLE = {
    "heading": "section_heading",
    "paragraph": "paragraph",
    "list": "list",
    "caption": "figure_caption",
    # The kind the A2 brief actually asks for (rule 3). Unmapped, a caption the text layer had
    # guessed was a list stayed a list: Figure 4.3's caption (BIO11L ch04 p039) reached the
    # Markdown as a bullet point and its figure never got its number.
    "figure_caption": "figure_caption",
    "table": "table",
    # An exercise, as the brief's `question` kind: an item of the Exercises list (the build
    # splits it into its question), never the bold-numbered heading the layer took it for.
    "question": "list",
}


_SCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")


# Greek as the Symbol font encodes it: the text layer of a Symbol-set `λ` reads `l`, `ω` `w`.
_SYMBOL_LATIN = str.maketrans("αβγδεζηθικλμνξπρστυφχψωΔΦΩΛΘΣΠ", "abgdezhqiklmnxprstufcywDFWLQSP")


def _norm(s):
    # A raised or lowered number is its digits, apart from what it hangs on: the agent writes
    # `10⁶ base pairs`, the layer prints `10` then `6 base pairs` as the next block's opening,
    # and the block went unclaimed -- its sentence printed twice (BIO12L ch05 p105).
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉]+",
               lambda m: " " + m.group().translate(_SCRIPT_DIGITS) + " ", s or "")
    # ...and a raised or lowered LETTER is that letter: the agent's `Cₚ` lost its `ₚ` and
    # `where Cₚ is the molar specific heat at constant pressure` never matched the layer's
    # `where Cp is ...` (PHY11O ch13 p012) -- the sentence was dropped from the chapter
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def best_a2_path(chapter, page_num, steps_dir="steps"):
    """The most-settled A2 output for this page, or None."""
    cands = glob.glob(os.path.join(steps_dir, "A2", "out",
                                   f"{chapter}-p{page_num:03d}.*.json"))
    if not cands:
        return None
    def rank(p):
        label = os.path.basename(p).split(".")[-2]
        return _RUN_PRIORITY.get(label, 9)
    return sorted(cands, key=rank)[0]


def _best_a2s_read(chapter, page_num, block_n, steps_dir="steps"):
    """The most-settled A2S read for one block, as a dict, or None."""
    cands = glob.glob(os.path.join(steps_dir, "A2S", "out",
                                   f"{chapter}-p{page_num:03d}-b{block_n}.*.json"))
    if not cands:
        return None
    p = sorted(cands, key=lambda p: _RUN_PRIORITY.get(os.path.basename(p).split(".")[-2], 9))[0]
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def prose_from_latex(latex):
    """A PARAGRAPH TRANSCRIBED AS AN EQUATION, as text with inline maths -- or None.

    A2 can defer a paragraph thick with subscripts as an `equation`: PHY11O ch10 p008's `is the
    same. If area of cross-sections at these points are A_P, A_R and A_Q ...` (ten printed lines,
    A2 block 7), which A2S set as `\\text{is the same. If area ...} A_{\\mathrm{P}}, ...` and
    noted was prose. Placed as an equation, the paragraph printed twice: the layer's lines at
    their place, and the formula squeezed tiny into the same box. A read whose words are mostly
    `\\text{...}` (two thirds of its characters, eight words or more, one row) is that prose:
    its text is the words, its symbols inline `$...$`."""
    t = (latex or "").strip()
    if not t or "\\\\" in t or "\\begin" in t:
        return None
    pieces, k, plain = [], 0, 0
    while k < len(t):
        m = re.compile(r"\\text\{").search(t, k)
        if not m:
            pieces.append(("m", t[k:]))
            break
        pieces.append(("m", t[k:m.start()]))
        d, j = 1, m.end()
        while j < len(t) and d:
            d += {"{": 1, "}": -1}.get(t[j], 0)
            j += 1
        if d:
            return None
        pieces.append(("t", t[m.end():j - 1]))
        plain += j - 1 - m.end()
        k = j
    words = re.findall(r"[A-Za-z]{2,}", " ".join(s for kind, s in pieces if kind == "t"))
    # (never a FORMULA IN WORDS: `Average speed = \frac{\text{Total path length}}{...}` (PHY11O
    # ch03 (3.2)), `Force F1 on Q due to charge q at A = \dfrac{...}` -- an `=`, a fraction, a
    # root or a sum in the symbols, or a \text inside another command, keeps it an equation)
    # (...unless it OPENS ON A SENTENCE of three words or more: PHY11O ch05 p015's `These
    # equations give a = 22/23 m s^-2 = 0.96 m s^-2 and T = 27.1 N.` wraps over two lines in the
    # book; set as one equation it was shrunk to a line's width)
    _lead_words = (len(re.findall(r"[A-Za-z]{2,}", pieces[1][1])) if len(pieces) > 1
                   and pieces[0][0] == "m" and not pieces[0][1].strip() and pieces[1][0] == "t" else 0)
    # (...and ENDS AS ONE, on a full stop: `Magnitude of the stress = F/A`, `Specific heat
    # capacity of water (s_w) = 4.18 x 10^3 J kg^-1 K^-1` are displayed formulas in words)
    _last_t = next((s for kind, s in reversed(pieces) if kind == "t" and s.strip()), "")
    if not (_last_t.rstrip().endswith(".")
            and (pieces[-1][0] == "t" or not pieces[-1][1].strip())):
        _lead_words = 0
    for kind, s in pieces:
        if kind == "m" and (s.count("{") != s.count("}") or "\\text" in s or (
                _lead_words < 3 and re.search(r"=|\\(?:d?t?frac|sqrt|int|sum)", s))):
            return None
    # (the words against the SYMBOLS, both without spaces, commands or braces)
    plain = sum(len(re.sub(r"\s", "", s)) for kind, s in pieces if kind == "t")
    sym = sum(len(re.sub(r"\\[A-Za-z]+|[\s{}^_]", "", s)) for kind, s in pieces if kind == "m")
    if (len(words) < 8 or plain < 2 * sym) and not (
            _lead_words >= 3 and len(words) >= 4 and plain >= 0.8 * sym):
        return None
    out = ""
    for kind, s in pieces:
        if kind == "t":
            out += s
        elif s.strip():
            core = s.strip()
            # (a fraction in the sentence stays stacked, as printed)
            if re.search(r"\\d?frac", core) and not core.startswith("\\displaystyle"):
                core = "\\displaystyle " + core
            lead, trail = s[:len(s) - len(s.lstrip())], s[len(s.rstrip()):]
            out += (" " if lead and not out.endswith(" ") else "") + "$" + core + "$" + (" " if trail else "")
    # (no command left in the words: PHY11L ch07 p003's `\textparenleft` would print raw)
    if "\\" in re.sub(r"\$[^$]*\$", "", out):
        return None
    return re.sub(r"[ \t]+", " ", out).strip()


def _inline_row(tex):
    """One formula row as text: its `\\text{...}` words plain, its symbols inline `$...$`."""
    out, k, t = "", 0, tex.strip()
    while k < len(t):
        m = re.compile(r"\\text\{").search(t, k)
        seg = t[k:m.start()] if m else t[k:]
        if seg.strip():
            out += ("" if not out or out.endswith(" ") or not seg[:1].isspace() else " ") \
                + "$" + seg.strip() + "$" + (" " if seg[-1:].isspace() else "")
        if not m:
            break
        d, j = 1, m.end()
        while j < len(t) and d:
            d += {"{": 1, "}": -1}.get(t[j], 0)
            j += 1
        if d:
            return None
        out += t[m.end():j - 1]
        k = j
    return re.sub(r"[ \t]+", " ", out).strip()


def labelled_rows_from_latex(latex):
    """A LIST OF LABELLED FORMULAE TRANSCRIBED AS ONE ARRAY, as text lines -- or None.

    PHY11O ch03 p022's exercise prints `(a) x(t2) = x(t1) + v(t1)(t2 - t1) + (1/2) a (t2 - t1)^2`
    ... `(f) x(t2) - x(t1) = area under the v-t curve bounded by the t-axis and the dotted line
    shown.` -- six text lines, the last running on to a second. A2S set them as one
    `\\begin{array}{ll} \\text{(a)} & ... \\\\ ...`: held to its box the array shrank, its rows
    touched, and (f) could not wrap. Each row whose first cell is a part label `(a)`, `(ii)`
    becomes a line `(a) ...`, its words text and its symbols inline maths."""
    m = re.fullmatch(r"\s*\\begin\{array\}\{[lcr]+\}(.*)\\end\{array\}\s*\.?\s*", latex or "", re.S)
    if not m:
        return None
    rows = [r for r in re.split(r"\\\\(?:\[[^\]]*\])?", m.group(1)) if r.strip()]
    if len(rows) < 2:
        return None
    lines = []
    for r in rows:
        lm = re.match(r"\s*\\text\{\s*(\([a-z]{1,4}\))\s*\}\s*&(.*)", r, re.S)
        if not lm:
            return None
        body = _inline_row(lm.group(2).replace("&", " "))
        if not body:
            return None
        lines.append(lm.group(1) + " " + body)
    return "\n".join(lines)


def _split_box_titles(blocks, page_texts=None):
    """A BOXED FEATURE'S TITLE IS ITS OWN LINE. A2 reads `Seeing is Believing\\nCan one see
    atoms rushing about. ...` (PHY11O ch13 p014) -- the centred bold blue title and the box's
    text -- as one `box` block; the title ran into the first paragraph, which no longer matched
    its printed lines, flowed in the box's first line's ink (black) and broke on other words.
    The same in ch13's `Atomic Hypothesis in Ancient India and Greece`, `John Dalton (1766 –
    1844)`, `Maxwell Distribution Function`, ch02's `How will you measure the length of a line?`.
    A box whose first line is a short title (twelve words at most, not a sentence, not an
    Example or Answer label) over a long text is a heading and the box's text."""
    out = []
    # (never a title ANOTHER block on the page repeats: PHY12O ch01 p011's biography box opens
    # `Charles Augustin de Coulomb (1736 – 1806)`, and the rail beside it prints the same name
    # sideways -- cut off, the title was claimed by the rail and printed as its second line)
    others = collections.Counter(re.sub(r"[^a-z0-9]", "", (b.get("text") or "").lower())
                                 for b in blocks)
    for b in blocks:
        t = b.get("text") or ""
        title, sep, rest = t.partition("\n")
        if others.get(re.sub(r"[^a-z0-9]", "", title.lower())):
            out.append(b)
            continue
        if ((b.get("kind") or "").lower() == "box" and sep and len(rest.strip()) >= 80
                and 1 <= len(title.split()) <= 12 and not title.rstrip().endswith((".", ":", ",", "\u0964"))
                and not re.match(r"\s*(?:Example|Answer|Solution)\b", title)
                # (only where the layer prints the title AS A LINE OF ITS OWN: PHY11O ch01
                # p012's `Conservation laws in physics` comes in its box's text block, and a
                # heading cut from it was paired with a piece of the box's middle)
                and (page_texts is None or _norm(title) in page_texts)):
            out.append({"n": (b.get("n") or 0) + 1000, "kind": "heading", "text": title.strip(),
                        "bold_terms": [title.strip()], "italic_terms": [], "box_title": True})
            out.append(dict(b, text=rest.strip()))
            continue
        out.append(b)
    return out


def _prose_equations(blocks, chapter, page_num, steps_dir):
    """Equation blocks whose transcription is prose (`prose_from_latex`) become paragraphs."""
    out = []
    for b in blocks:
        if (b.get("kind") or "").lower() == "equation" and b.get("needs_special") and b.get("n") is not None:
            sp = _best_a2s_read(chapter, page_num, b["n"], steps_dir)
            rows_ = (labelled_rows_from_latex((sp or {}).get("latex"))
                     if (sp or {}).get("kind") == "equation" else None)
            if rows_:
                # (a LIST, one part a line: as a paragraph its lines were matched against the
                # layer's broken formula rows, and `(b)` was run onto `(a)`'s line)
                out.append(dict(b, kind="list", text=rows_, needs_special=False,
                                prose_equation=True))
                continue
            prose = prose_from_latex((sp or {}).get("latex")) if (sp or {}).get("kind") == "equation" else None
            if prose:
                b = dict(b, kind="paragraph", text=prose, needs_special=False, prose_equation=True)
                # ...and its OPENING WORDS ARE NOT THE PARAGRAPH BEFORE'S: A2 ended block 6 with
                # `... at P, R and Q is the same.` and A2S opened block 7 on `is the same.` -- the
                # book prints it once, opening block 7's first line; kept twice, block 6's last
                # line held words the book's line does not, and was squeezed to fit them
                prev = out[-1] if out else None
                if prev is not None and (prev.get("kind") or "").lower() == "paragraph":
                    pw, bw = (prev.get("text") or "").split(), prose.split()
                    for k in range(min(8, len(pw) - 1, len(bw)), 1, -1):
                        if [w.lower() for w in pw[-k:]] == [w.lower() for w in bw[:k]]:
                            out[-1] = dict(prev, text=" ".join(pw[:-k]))
                            break
        out.append(b)
    return out


def _opening_score(p, q):
    """How alike two normalised keys are where they BEGIN, cut to the shorter (`_align`).

    The texts must start together: cut to 25 letters, `the fundamental frequency corresponds
    ...` and the layer's later line `fundamental frequency : 3 v` (PHY11O ch15 p015) share 21
    of them, and the paragraph was paired with its own fourth line."""
    k = min(len(p), len(q))
    if k >= 12:
        p, q = p[:k], q[:k]
    sm = difflib.SequenceMatcher(None, p, q, autojunk=False)
    first = next((blk for blk in sm.get_matching_blocks() if blk.size >= 3), None)
    if first is None or abs(first.a - first.b) > 2 or min(first.a, first.b) > 3:
        return 0.0
    return sm.ratio()


def _align(agent_texts, pdf_texts):
    """[(agent_index | None, pdf_index | None)] aligning two block sequences.

    Alignment, not lookup: the agent legitimately merges a paragraph that the PDF splits across
    a column break, and splits one the PDF runs together. Matching by index would then shift
    every block after the first disagreement onto the wrong neighbour -- which is the failure
    that makes a join like this worse than no join at all.
    """
    a = [_norm(t)[:60] for t in agent_texts]
    b = [_norm(t)[:60] for t in pdf_texts]
    # A QUESTION IS KEYED BY ITS OWN FIRST LINE when its sub-parts follow on lines of their own.
    # `1. Define the following:` is 24 letters, so the 60-letter key ran on into `(a) Exocrine
    # gland ...`, while the layer set the stem and the sub-parts as separate blocks: no question
    # on BIO11L ch19 p251 matched, and the layer's sub-part rows printed over the agent's
    # questions. Only a block opening on a printed question number, and only when its full key
    # matches nothing.
    keys = set(b)
    for i, t in enumerate(agent_texts):
        if a[i] not in keys and "\n" in (t or "") and re.match(r"\s*\d+\.\s", t or ""):
            first = _norm(t.split("\n", 1)[0])[:60]
            if first in keys:
                a[i] = first
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                pairs.append((i1 + k, j1 + k))
        elif tag == "replace":
            # A replace is usually the SAME block worded slightly differently (the agent fixed
            # notation). Pair them up in order within the replaced span, and only where the
            # two are recognisably the same text -- the best in-order pairing, not position by
            # position: PHY11O ch14 p010's `F₁ = -k x (...` / `F₂ = -k x (...` against the
            # layer's `F1 = -k x (... on` / `the left side, ...` / `F2 = ...` paired F₂ with F₁'s
            # second line, and F₂ was printed on F₁'s line over the text beside it.
            # (scored on their OPENINGS, cut to the shorter: whole, `2.4 KINEMATIC EQUATIONS FOR
            # UNIFORMLY ACCELERATED MOTION` resembled the layer's second line `FOR UNIFORMLY
            # ...` more than its first `2.4 KINEMATIC EQUATIONS`, and the heading split in two)
            n, m = i2 - i1, j2 - j1
            r = [[_opening_score(a[i1 + x], b[j1 + y]) for y in range(m)] for x in range(n)]
            best = [[0.0] * (m + 1) for _ in range(n + 1)]
            for x in range(n - 1, -1, -1):
                for y in range(m - 1, -1, -1):
                    take = (r[x][y] + best[x + 1][y + 1]) if r[x][y] >= 0.65 else -1.0
                    best[x][y] = max(take, best[x + 1][y], best[x][y + 1])
            x = y = 0
            while x < n or y < m:
                if x < n and y < m and r[x][y] >= 0.65 and best[x][y] == r[x][y] + best[x + 1][y + 1]:
                    pairs.append((i1 + x, j1 + y))
                    x, y = x + 1, y + 1
                elif x < n and (y >= m or best[x][y] == best[x + 1][y]):
                    pairs.append((i1 + x, None))
                    x += 1
                else:
                    pairs.append((None, j1 + y))
                    y += 1
        elif tag == "delete":
            pairs += [(i, None) for i in range(i1, i2)]
        elif tag == "insert":
            pairs += [(None, j) for j in range(j1, j2)]
    return _pair_out_of_order(pairs, agent_texts, pdf_texts)


def _pair_out_of_order(pairs, agent_texts, pdf_texts, min_ratio=0.6):
    """Pair blocks the in-order alignment left unmatched, by CONTENT, whatever their order.

    The two sides do not always list a page in the same order. Measured on BIO11L ch01 p009:
    the text layer returns the Summary paragraph BEFORE its `Summary` heading (the heading is
    centred, the paragraph sorts first by column), while A2 reads heading-then-paragraph. The
    alignment matched the two headings and left the paragraph AND the exercises unmatched --
    so both kept text-layer text, and the exercises lost the `Species -> Order -> Phylum`
    arrows that A2 had read (the book draws them; the text layer has nothing there).

    An agent block left over is paired with the left-over layer element its opening text most
    resembles, best match first, and only above `min_ratio`. Each pair takes the agent block's
    position in the list, so `_claim_followers` still sees the agent's own reading order.
    """
    lone_a = [ai for ai, bj in pairs if bj is None and ai is not None]
    lone_b = [bj for ai, bj in pairs if ai is None and bj is not None]
    if not lone_a or not lone_b:
        return pairs
    cands = []
    for ai in lone_a:
        a = _norm(agent_texts[ai])[:200]
        for bj in lone_b:
            b = _norm(pdf_texts[bj])[:200]
            if a and b:
                r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
                # ...or a layer piece that IS the block's opening line: PHY11O ch15 p015's
                # `The fundamental frequency corresponds to n = 0,` ends the left column and the
                # paragraph runs on in the right; whole against whole they share a fifth.
                if r < min_ratio and len(b) >= 25:
                    r = max(r, _opening_score(a, b) - 0.1)
                if r >= min_ratio:
                    cands.append((r, ai, bj))
    match, used_b = {}, set()
    for r, ai, bj in sorted(cands, reverse=True):
        if ai not in match and bj not in used_b:
            match[ai] = bj
            used_b.add(bj)
    out = []
    for ai, bj in pairs:
        if ai is not None and bj is None and ai in match:
            out.append((ai, match[ai]))
        elif ai is None and bj in used_b:
            continue
        else:
            out.append((ai, bj))
    return out


def apply_agent_text(layout, chapter, steps_dir="steps"):
    """Replace measured-layout text with the A2 agent's text, in place.

    Returns {"pages": n, "pages_with_agent": n, "blocks_replaced": n, "blocks_unmatched": n,
             "pages_missing": [page numbers]} -- the numbers a report should print rather than
    a claim that the chapter "uses agent text".
    """
    stats = {"pages": 0, "pages_with_agent": 0, "blocks_replaced": 0,
             "blocks_unmatched_agent": 0, "blocks_kept_pdf": 0, "pages_missing": []}
    import book_design
    # column continuations are a physics rule; measured (biology) books keep their join
    new_rules = not book_design.is_measured(chapter.split("-ch")[0])
    for pi, page in enumerate(layout["pages"], 1):
        stats["pages"] += 1
        path = best_a2_path(chapter, pi, steps_dir)
        # A MARKER IS NO TEXT: the Example arrow `⊳` (a Wingdings3 glyph, split off its
        # neighbours) beside PHY11L ch12 p005's Example 12.2 was absorbed into the right
        # column's list, whose box then reached up over the Answer above it.
        els = [e for e in page["elements_in_reading_order"] if e["role"] in _TEXT_ROLES
               and re.search(r"[A-Za-z0-9]", e.get("text") or "")]
        # the page's whole layer text, for `_restore_symbol_words`: a read paired with a block of
        # one line sees the Symbol words of the lines absorbed under it (PHY12L ch01 p031's
        # `± π/2`, `φ = E.ΔS`, two lines below the `(a) Since ...` it was paired with)
        _PAGE_LAYER[0] = " ".join(e.get("text") or "" for e in page["elements_in_reading_order"])
        for e in page["elements_in_reading_order"]:
            if e["role"] in _TEXT_ROLES and not any(e is x for x in els):
                e["text_source"] = "pdf-text-layer"
        if not path:
            stats["pages_missing"].append(page.get("printed_page_number") or pi)
            page["text_source"] = "pdf-text-layer (NO AGENT READ)"
            for e in els:
                e["text_source"] = "pdf-text-layer"
            stats["blocks_kept_pdf"] += len(els)
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                a2 = json.load(fh)
        except (OSError, json.JSONDecodeError):
            page["text_source"] = "pdf-text-layer (agent file unreadable)"
            continue
        a2["blocks"] = _split_example_answer(a2.get("blocks") or [])
        # (Hindi books) A LONE `या` BEFORE A FORMULA IS THE FORMULA'S FIRST WORD: the layer holds
        # both as one row, so the word's own block found no place and ended the paragraph above.
        if re.ACTIVE:
            keep = []
            for k_, b_ in enumerate(a2["blocks"]):
                nx = a2["blocks"][k_ + 1] if k_ + 1 < len(a2["blocks"]) else {}
                if ((b_.get("text") or "").strip().rstrip(",") in _EQ_LEADS
                        and nx.get("kind") == "equation"):
                    page.setdefault("_eq_leads", {})[nx.get("n")] = b_["text"].strip()
                    continue
                keep.append(b_)
            a2["blocks"] = keep
        # (a paragraph A2 deferred as an equation is a paragraph: `prose_from_latex`)
        if new_rules:
            a2["blocks"] = _prose_equations(a2["blocks"], chapter, pi, steps_dir)
            a2["blocks"] = _split_box_titles(
                a2["blocks"], {_norm(e.get("text")) for e in page["elements_in_reading_order"]
                               if (e.get("text") or "").strip()})
        # A NUCLIDE'S NUMBERS STACK BEFORE ITS SYMBOL. A2 writes `¹⁹⁷₇₉Au` in Unicode scripts,
        # which print one after the other -- `197 79Au` -- where the book stacks mass number
        # over atomic number (PHY12O ch13 p004's `¹⁹⁸₈₀Hg and ¹⁹⁷₇₉Au, are called isotones`).
        # Set as inline maths, `{}^{197}_{79}\mathrm{Au}`, they stack. (Not inside maths already.)
        if False and _bd12.phy12_fixes(chapter):     # (done at render: render_exact.marked)
            _sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
            _sub = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
            _nuc = re.compile(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3})([₀₁₂₃₄₅₆₇₈₉]{1,3})([A-Z][a-z]?)(?![a-z])")

            def _stack(t):
                parts = re.split(r"(\$[^$]*\$)", t)
                return "".join(p if p.startswith("$") else _nuc.sub(
                    lambda m: "${}^{%s}_{%s}\\mathrm{%s}$" % (m.group(1).translate(_sup),
                                                              m.group(2).translate(_sub), m.group(3)), p)
                    for p in parts)
            for b in a2.get("blocks") or []:
                if b.get("text") and _nuc.search(b["text"]):
                    b["text"] = _stack(b["text"])
        blocks = [b for b in (a2.get("blocks") or []) if (b.get("text") or "").strip()]
        # A PAGE THE AGENT FOUND EMPTY keeps none of the layer's text it listed as furniture.
        # The blank notes page closing BIO11L ch19 prints only `NOTE`; it survived as a
        # `Note` chapter title inside the Exercises, in all three files.
        if not blocks and els:
            gone = {_norm(t) for t in a2.get("running_header_footer_removed") or [] if _norm(t)}
            drop = [e for e in els if _norm(e.get("text")) in gone]
            if drop:
                page["elements_in_reading_order"] = [
                    e for e in page["elements_in_reading_order"] if not any(e is d for d in drop)]
                els = [e for e in els if not any(e is d for d in drop)]
        stats["pages_with_agent"] += 1
        page["text_source"] = "a2-agent"
        page["a2_run"] = os.path.basename(path)

        # AN IMAGE-ONLY PAGE HAS NOTHING TO JOIN TO, SO THE AGENT'S BLOCKS BECOME THE PAGE.
        #
        # 12% of this corpus is pure scan -- `inputs/.../Class_12th/Biology/Chapter_1.pdf` is
        # A4 with zero extractable text on all 23 pages. The extractor therefore produces no
        # text elements, `els` is empty, and the alignment below has nothing to align: measured,
        # that chapter built with "23/23 pages read by a2-page-reader, 0 blocks replaced" and
        # came out as 26 figures and not one word. The agent had read every page; the join
        # discarded all of it.
        #
        # Where there is no text layer the agent IS the page, so its blocks are promoted to
        # elements directly. They carry no measured bbox -- there is nothing to measure -- so
        # they are laid out in reading order and marked `bbox_estimated`, which is honest and
        # is what A2L exists to improve on when it runs over these pages.
        if not els and blocks:
            top, step = 0.12, max(0.008, 0.76 / max(len(blocks), 1))
            for i, blk in enumerate(blocks):
                text = re.sub(r"\s+", " ", blk.get("text") or "").strip()
                if not text:
                    continue
                kind = (blk.get("kind") or "paragraph").lower()
                role = _A2_KIND_TO_ROLE.get(kind, "paragraph")
                y0 = top + i * step
                page["elements_in_reading_order"].append({
                    "role": role,
                    "text": text,
                    "runs": [{"t": text, "b": False, "i": False, "sc": False,
                              "script": None, "color": "#231f20",
                              "size": page.get("body_text_size_pt"), "font": None}],
                    "bbox": [0.10, round(y0, 4), 0.90, round(min(y0 + step, 0.97), 4)],
                    "bbox_sheet": [0.10, round(y0, 4), 0.90, round(min(y0 + step, 0.97), 4)],
                    "bbox_pt": [0.0, 0.0, 0.0, 0.0],
                    "bbox_estimated": True,
                    # WHERE THIS GEOMETRY CAME FROM, carried all the way into chapter.json.
                    # These boxes are INVENTED: 0.10-0.90 wide, evenly subdivided down the
                    # page. They are a reading-order guess and nothing more. An external
                    # review of Class 12 ch01 found all 127 of them sharing one x-range and
                    # could not tell them from measured boxes, because this key did not
                    # survive into the tree. A consumer that cannot see the difference will
                    # trust a guess as a measurement.
                    "layout_source": "estimated",
                    "column": "full",
                    "size_rel": 1.0,
                    "text_source": "a2-agent",
                    "a2_block_n": blk.get("n"),
                    **({"continues_from_previous": True}
                       if blk.get("continues_from_previous") else {}),
                })
                stats["blocks_replaced"] += 1
            page["built_from_agent_only"] = True
            continue

        if _split_leading_tails(blocks, els, page):
            els = [e for e in page["elements_in_reading_order"] if e["role"] in _TEXT_ROLES
                   and re.search(r"[A-Za-z0-9]", e.get("text") or "")]
        if new_rules and _split_at_equations(a2.get("blocks") or [], page):
            els = [e for e in page["elements_in_reading_order"] if e["role"] in _TEXT_ROLES
                   and re.search(r"[A-Za-z0-9]", e.get("text") or "")]
        pairs = _align([b.get("text", "") for b in blocks], [e.get("text", "") for e in els])
        # A BOX'S TITLE (`_split_box_titles`) pairs only with the line that prints it: PHY11O
        # ch01 p012's `Conservation laws in physics` is filed as the column's running head, out
        # of the alignment, and the title was paired with the box's second paragraph -- set at its
        # place in heading type, the paragraph squeezed round it. Unpaired, the heading takes the
        # furniture line that prints it (below).
        if any(b.get("box_title") for b in blocks):
            fixed = []
            for ai, bj in pairs:
                if (ai is not None and bj is not None and blocks[ai].get("box_title")
                        and _norm(els[bj].get("text")) != _norm(blocks[ai].get("text"))):
                    fixed += [(ai, None), (None, bj)]
                else:
                    fixed.append((ai, bj))
            pairs = fixed
        # ABSORBED FIRST: `_claim_followers` needs to know which layer elements a host has
        # swallowed, because the agent blocks it must rescue are the ones whose text lives in
        # those elements and nowhere else.
        absorbed = _claim_absorbed(pairs, blocks, els)
        if new_rules:
            # An equation's own line is never absorbed into prose: A2S's LaTeX lands on it
            # (PHY11L ch01 p006 lost both relative-error equations into the sentence above).
            eq_boxes = _special_boxes(a2.get("blocks") or [])  # equations carry no text
            # (a line an INLINE equation ends is still prose: PHY12O ch07 p016's `ω0, Xc = XL,
            # and the impedance is minimum (Z = √(R²+0²) = R). This` has the formula in its last
            # quarter; kept out of the paragraph, it printed under its first line, over it)
            absorbed = {bj: [j for j in js if not _in_equation(els[j].get("bbox_pt"), eq_boxes, 0.5)]
                        for bj, js in absorbed.items()}
            # ...nor a CAPTION'S LAST LINE: PHY12L ch01 p014's `charge –Q.` ends FIGURE 1.8's
            # caption, a side note set right under it; its one word was in Example 1.6's text,
            # the paragraph took it, and its box ran from the page's head to the foot margin
            caps = [e["bbox_pt"] for e in els if e.get("role") == "figure_caption" and e.get("bbox_pt")]

            def _caption_tail(j):
                b = els[j].get("bbox_pt")
                if not b or els[j].get("role") not in ("side_note", "paragraph"):
                    return False
                if len(re.findall(r"[A-Za-z]{2,}", els[j].get("text") or "")) > 6:
                    return False
                chain = [c for c in caps]
                for e in els:            # the caption's own further lines
                    eb = e.get("bbox_pt")
                    if e is not els[j] and eb and e.get("role") == "side_note" and any(
                            0 <= eb[1] - c[3] <= 4 and min(eb[2], c[2]) - max(eb[0], c[0]) > 0 for c in chain):
                        chain.append(eb)
                return any(0 <= b[1] - c[3] <= 4 and min(b[2], c[2]) - max(b[0], c[0]) > 0 for c in chain)
            absorbed = {bj: [j for j in js if not _caption_tail(j)] for bj, js in absorbed.items()}
            # ...nor a piece INSIDE A TABLE A2 deferred: PHY12L ch01 p040's `positive charge`
            # (the last line of a Remarks cell) shared words with Points to Ponder's first item,
            # the list took it, and its box reached up over the summary table
            tbl_boxes = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in a2.get("blocks") or []
                         if b.get("needs_special") and (b.get("kind") or "") in ("table", "figure")
                         and len(b.get("bbox") or []) == 4]
            absorbed = {bj: [j for j in js if not _in_equation(els[j].get("bbox_pt"), tbl_boxes, 0.5)]
                        for bj, js in absorbed.items()}
        # ...and the rescue runs on whatever absorption settled on, so a question block whose
        # text lives only inside an absorbed element is still claimed rather than dropped.
        followers = _claim_followers(pairs, blocks, els, absorbed)
        claimed = {ai for tail in followers.values() for ai in tail}
        matched_pdf, inserts, dropped, heads_before, hosts = set(), [], [], [], []
        # A HEADING ON THE FIRST LINE OF THE NEXT LAYER BLOCK. The layer reads `EXERCISES` and
        # `7.1 Answer the following : (a) ...` as one block (PHY11L ch07 p015); A2 reads the
        # heading apart, the alignment pairs the block with `7.1` and the heading was dropped
        # as unmatched -- so the chapter had no Exercises section and every exercise fell into
        # the Summary. The heading takes the block's first printed line; the block keeps the rest.
        matched_at = {ai: bj for ai, bj in pairs if ai is not None and bj is not None}
        # ...or the layer took the heading for page furniture: PHY11L ch13 p016 prints
        # `Exercises` at the head of the page, where the running head sits, and the layer filed
        # it with the folio -- the chapter had no Exercises section. A furniture element saying
        # exactly what A2's unmatched heading says is that heading.
        for ai, bj in pairs:
            if bj is not None or ai is None:
                continue
            hb = blocks[ai]
            if (hb.get("kind") or "").lower() != "heading" or not _norm(hb.get("text")):
                continue
            # only a heading that opens a section: a numbered one, or Summary / Exercises /
            # Points to Ponder -- not an example's `Answer` label (ch13 p004), which as a
            # section swallowed everything after it
            import chapter_tree as _ct
            _h = (hb.get("text") or "").strip()
            if not (re.match(r"\d+(\.\d+)+\s", _h)
                    or re.sub(r"[^a-z]", "", _h.lower()) in _ct._UNNUMBERED):
                continue
            furn = next((e for e in page["elements_in_reading_order"]
                         if e.get("role") in ("running_header", "page_furniture", "page_header")
                         and _norm(e.get("text")) == _norm(hb.get("text"))), None)
            if furn is not None:
                _take_agent_block(furn, hb)
                furn["role"] = "section_heading"
                stats["headings_from_furniture"] = stats.get("headings_from_furniture", 0) + 1
        for ai, bj in pairs:
            if bj is not None or ai is None or ai + 1 not in matched_at:
                continue
            hb = blocks[ai]
            if (hb.get("kind") or "").lower() != "heading":
                continue
            host = els[matched_at[ai + 1]]
            lines = host.get("line_boxes_pt") or []
            if len(lines) < 2 or not _norm(hb.get("text")) or _norm(lines[0].get("text")) != _norm(hb.get("text")):
                continue
            head = dict(host)
            head.pop("continues_from_previous", None)
            _take_agent_block(head, hb)
            head["role"] = "section_heading"
            first = [ln for ln in lines if abs(ln["bbox_pt"][3] - lines[0]["bbox_pt"][3]) < 1.0]
            _set_part_geometry(head, host, first, page)
            _set_part_geometry(host, dict(host), lines[len(first):], page)
            host["text"] = re.sub(r"^\s*" + re.escape((lines[0].get("text") or "").strip())
                                  + r"[\s:.]*", "", host.get("text") or "", count=1)
            heads_before.append((head, host))
            stats["headings_split_from_layer"] = stats.get("headings_split_from_layer", 0) + 1
        for ai, bj in pairs:
            if ai is None or bj is None:
                if ai is not None and ai not in claimed:
                    stats["blocks_unmatched_agent"] += 1
                continue
            el, blk = els[bj], blocks[ai]
            if not (blk.get("text") or "").strip():
                continue
            tail = [blocks[k] for k in followers.get(bj, [])]
            src = dict(el)
            _take_agent_block(el, blk)
            matched_pdf.add(bj)
            hosts.append((bj, src, blk))
            stats["blocks_replaced"] += 1
            # A HEADING THE AGENT'S BLOCK OPENS WITH STAYS A HEADING. A2 reads the boxed Summary
            # as one block, `SUMMARY` included; absorbed, the centred heading also failed the
            # indent test below, so BIO12L ch04's summary had no Summary section and its six
            # paragraphs were one. The heading keeps its own element; its words leave the text.
            for j in list(absorbed.get(bj) or []):
                head = (els[j].get("text") or "").strip()
                # A real heading has a word: a bare `(i)` the layer typed a heading is the
                # list item's marker (BIO12L ch01 `(i) Autogamy`), never kept apart.
                if els[j].get("role") == "section_heading" and re.search(
                        r"[A-Za-z]{4,}", head) and re.match(
                        r"\s*" + re.escape(head) + r"\b", el.get("text") or "", re.I):
                    el["text"] = re.sub(r"^\s*" + re.escape(head) + r"\b[\s:.]*", "",
                                        el["text"], count=1, flags=re.I)
                    absorbed[bj].remove(j)
                    matched_pdf.add(j)
                    heads_before.append((els[j], el))
                    _take_runs(el, src)
            # A PARAGRAPH THAT CROSSES INTO THE OTHER COLUMN is two printed pieces, like one that
            # crosses a page. Absorbed, the element took the union of both columns' boxes and was
            # drawn full-width over the page (PHY11L ch01 p003 `As discussed above ... digits
            # plus` | `the first uncertain digit ...`, p005, p008). The piece in the other column
            # keeps its own box and takes the agent's words from its own first words on, marked
            # as continuing -- the build joins the two into one node with a box per piece.
            conts = []
            for j in list(absorbed.get(bj) or []) if new_rules else []:
                cut = _column_continuation_cut(src, els[j], el.get("text") or "")
                if cut is None:
                    # ...THE OTHER WAY ROUND: the absorbed piece is the paragraph's HEAD and the
                    # matched block its continuation. PHY11O ch06 p016's `where F12 is the force
                    # exerted on the first particle` closes the left column and `by the second
                    # particle. F21 is likewise ...` opens the right; A2's block was paired with
                    # the right piece, the left was absorbed, and the union box covered the page.
                    rev = _column_continuation_cut(els[j], src, el.get("text") or "")
                    mb_, hb_ = els[j].get("bbox_pt"), src.get("bbox_pt")
                    if rev is not None and mb_ and hb_ and (mb_[0] < hb_[0] or mb_[1] > hb_[1]):
                        head_text = el["text"][:rev].rstrip()
                        el["text"] = el["text"][rev:].strip()
                        _take_runs(el, src)
                        _take_agent_block(els[j], dict(blk, text=head_text))
                        absorbed[bj].remove(j)
                        matched_pdf.add(j)
                        els[j]["col_key"] = els[j].get("col_key") or f"{pi}-{j}h"
                        el["continues_from_previous"] = True
                        el["col_cont_of"] = els[j]["col_key"]
                        stats["column_heads_split"] = stats.get("column_heads_split", 0) + 1
                        # ...with the other pieces of the head's column: PHY11L ch12 p004's
                        # `1 moles of gas 1, µ` / `2 moles of gas 2,` (the layer's cuts at µ1, µ2)
                        # were unioned into the right column's piece and drew it over the page
                        for j2 in list(absorbed.get(bj) or []):
                            b2 = els[j2].get("bbox_pt")
                            if b2 and min(b2[2], mb_[2]) - max(b2[0], mb_[0]) > 0.3 * min(
                                    b2[2] - b2[0], mb_[2] - mb_[0]):
                                _set_union_geometry(els[j], [dict(els[j]), els[j2]], page)
                                absorbed[bj].remove(j2)
                                matched_pdf.add(j2)
                                dropped.append(els[j2])
                    continue
                conts.append(j)
                absorbed[bj].remove(j)
                tail_text = el["text"][cut:].strip()
                el["text"] = el["text"][:cut].rstrip()
                _take_runs(el, src)
                _take_agent_block(els[j], dict(blk, text=tail_text, continues_from_previous=True))
                els[j]["continues_from_previous"] = True
                # Tied to its OWN host: "the paragraph before it" joined p005's right-column
                # `decimal place. The final result ...` to the paragraph overleaf instead.
                el["col_key"] = el.get("col_key") or f"{pi}-{bj}"
                els[j]["col_cont_of"] = el["col_key"]
                matched_pdf.add(j)
                stats["column_continuations"] = stats.get("column_continuations", 0) + 1
            # ...AND EVERY OTHER PIECE IN THAT COLUMN GOES WITH THE CONTINUATION, never into the
            # host's box. PHY11O ch01 p008's right column opens with two layer pieces (`electric
            # force between two protons, for example, is` and `36 times the gravitational force
            # ...`, split at the superscript of 10^36): the first was cut off as the continuation,
            # the second was looked for in the host's REMAINING words, not found, and its box was
            # unioned with the left column's -- the paragraph was drawn across both columns.
            for j in list(absorbed.get(bj) or []) if conts else []:
                mb, hb = els[j].get("bbox_pt"), src.get("bbox_pt")
                if not mb or not hb or min(hb[2], mb[2]) - max(hb[0], mb[0]) > 0.3 * min(
                        hb[2] - hb[0], mb[2] - mb[0]):
                    continue                              # same column as the host
                home = next((c for c in conts if els[c].get("bbox_pt") and min(
                    els[c]["bbox_pt"][2], mb[2]) - max(els[c]["bbox_pt"][0], mb[0]) > 0.5 * min(
                    els[c]["bbox_pt"][2] - els[c]["bbox_pt"][0], mb[2] - mb[0])), None)
                if home is None:
                    continue
                _set_union_geometry(els[home], [dict(els[home]), els[j]], page)
                absorbed[bj].remove(j)
                matched_pdf.add(j)
                dropped.append(els[j])
                stats["column_continuation_pieces"] = stats.get("column_continuation_pieces", 0) + 1
            if absorbed.get(bj):
                # SEVERAL LAYER BLOCKS, ONE AGENT BLOCK -- the agent's text already holds them,
                # so they leave the page and the element takes their measured boxes.
                members = [els[j] for j in absorbed[bj]]
                _set_union_geometry(el, [src] + members, page)
                # ...and their FORMATTING comes with them. The runs were taken from the first
                # layer block only, so `Marchantia` -- italic in exercise 4's own layer block,
                # absorbed into A2's block of exercises 1-4 -- printed upright (BIO11L ch03 p013).
                # A space between blocks: run together, the last word of one and the first of the
                # next made one "word", and a script glued to it was never placed (`normal` +
                # `14NH` + sub `4` on BIO12L ch05 p089 looked for `normal14NH`).
                runs = []
                for j in sorted([bj] + absorbed[bj]):
                    rs = (src if j == bj else els[j]).get("runs") or []
                    if runs and rs:
                        runs.append(dict(runs[-1], t=" ", b=False, i=False, sc=False, script=None))
                    runs += rs
                _take_runs(el, {**src, "runs": runs})
                matched_pdf.update(absorbed[bj])
                dropped += members
                paras = _split_absorbed_paragraphs(
                    el, [src if j == bj else els[j] for j in sorted([bj] + absorbed[bj])], page)
                if paras:
                    inserts.append((el, paras))
                    stats["paragraphs_kept_apart"] = (stats.get("paragraphs_kept_apart", 0)
                                                      + len(paras))
                stats["blocks_absorbed"] = stats.get("blocks_absorbed", 0) + len(members)
            if not tail:
                continue
            # ONE LAYER BLOCK, SEVERAL AGENT PARAGRAPHS -- split it on its measured lines.
            starts = _split_points(src, [blk] + tail)
            if starts is None:
                # The split cannot be placed on measured lines, so it is not guessed: the agent's
                # paragraphs stay together in the one measured box, every word kept.
                el["text"] = "\n".join([el["text"]] + [
                    re.sub(r"[ \t]+", " ", (b.get("text") or "").strip()) for b in tail])
                for b in tail:
                    _add_agent_terms(el, b)
                _take_runs(el, src)
                stats["blocks_joined_unsplit"] = stats.get("blocks_joined_unsplit", 0) + len(tail)
                continue
            lines = src["line_boxes_pt"]
            bounds = starts + [len(lines)]
            _set_part_geometry(el, src, lines[bounds[0]:bounds[1]], page)
            parts = []
            for k, b in enumerate(tail, 1):
                sub = dict(src)
                sub.pop("continues_from_previous", None)
                _take_agent_block(sub, b)
                _set_part_geometry(sub, src, lines[bounds[k]:bounds[k + 1]], page)
                parts.append(sub)
            inserts.append((el, parts))
            stats["blocks_split_from_layer"] = stats.get("blocks_split_from_layer", 0) + len(parts)
            stats["blocks_replaced"] += len(parts)
        # A COLUMN'S CONTINUATION THE ALIGNMENT NEVER REACHED. PHY11O ch05 p009's list `1. ...
        # 2. ... 3. Action and reaction forces act on different bodies ...` runs from the foot of
        # the left column to the head of the right, but the Newton box (full width, under both)
        # sits between them in the layer's order, so the right column's piece (`comes before
        # reaction i.e action is the cause ...`) was never absorbed: the list kept its words in
        # one left-column box and printed them down over the box. An unmatched layer piece in
        # another column whose opening words a matched agent block holds past its start is that
        # block's continuation, as if absorbed.
        for j, e in enumerate(els) if new_rules else []:
            if (j in matched_pdf or e.get("role") not in _TEXT_ROLES or not e.get("bbox_pt")
                    or len(re.findall(r"[A-Za-z]{3,}", e.get("text") or "")) < 6):
                continue
            for bj, src, blk in hosts:
                el0 = els[bj]
                if any(el0 is d for d in dropped) or not (el0.get("text") or "").strip():
                    continue
                # (never a HEADING's, nor a note set sideways: neither runs on into a column --
                # PHY12O ch01 p011's rail `CHARLES AUGUSTIN DE COULOMB (1736 –1806)` took the
                # biography beside it, 28 lines, as its continuation; the biography kept only
                # its title and A2's box text was dropped)
                if ((blk.get("kind") or "").lower() == "heading" or el0.get("rotated")
                        or el0.get("role") in ("side_note", "section_heading")):
                    continue
                # (or a piece split off it: the list's items 2-3 became their own element when
                # its left-column lines were divided, and the host's own text no longer held
                # `comes before reaction ...` -- PHY11O ch05 p009 again)
                parts_ = [el0] + [x for x in page["elements_in_reading_order"]
                                  if x is not el0 and x.get("a2_block_n") == el0.get("a2_block_n")
                                  and x.get("a2_block_n") is not None
                                  and x.get("text_source") == "a2-agent"]
                cut, el = None, el0
                # (a FIGURE between them in their column is the same as a box: PHY11L ch13
                # p003's paragraph gives two lines, then Figs. 13.2(a) and (b) with their
                # captions, then `in the context of position only ... different times.` --
                # left unpaired, its words printed squeezed into the two-line box over the
                # figure)
                def _between(a, b):
                    a, b = a.get("bbox_pt"), b.get("bbox_pt")
                    if not a or not b:
                        return False
                    lo, hi = min(a[3], b[3]), max(a[1], b[1])
                    return any(x.get("role") in ("figure", "figure_caption", "table")
                               and x.get("bbox_pt") and lo - 2 <= x["bbox_pt"][1]
                               and x["bbox_pt"][3] <= hi + 2
                               and min(x["bbox_pt"][2], b[2]) - max(x["bbox_pt"][0], b[0]) > 0
                               for x in page["elements_in_reading_order"])
                for cand in reversed(parts_):
                    cut = _column_continuation_cut(cand if cand is not el0 else src, e,
                                                   cand.get("text") or "",
                                                   between=_between(cand, e))
                    if cut is not None:
                        el = cand
                        break
                if cut is None:
                    continue
                tail_text = el["text"][cut:].strip()
                if len(tail_text) > 1.5 * len(e.get("text") or "") + 80:
                    continue                    # the host goes on well past this piece
                el["text"] = el["text"][:cut].rstrip()
                _take_runs(el, dict(el))
                _take_agent_block(e, dict(blk, text=tail_text, continues_from_previous=True))
                e["continues_from_previous"] = True
                # (a piece split off the host keeps a key of its OWN: given the host's `{pi}-{bj}`,
                # PHY11L ch13 p003's text below the figure followed the left column's host, before
                # the two lines above the figure it continues)
                el["col_key"] = el.get("col_key") or (f"{pi}-{bj}" if el is el0
                                                      else f"{pi}-{bj}-{j}c")
                e["col_cont_of"] = el["col_key"]
                matched_pdf.add(j)
                stats["column_continuations_rescued"] = stats.get("column_continuations_rescued", 0) + 1
                break
        if new_rules:
            _rescue_inline_math_pairs(blocks, els, pairs, claimed, matched_pdf, dropped, stats,
                                      a2.get("blocks") or [], page=page)
            _rescue_line_runs(blocks, els, matched_pdf, dropped, stats, page,
                              a2.get("blocks") or [])
            _absorb_line_scraps(els, matched_pdf, dropped, stats,
                                _special_boxes(a2.get("blocks") or []))
        for j, e in enumerate(els):
            if j not in matched_pdf:
                e["text_source"] = "pdf-text-layer"
                stats["blocks_kept_pdf"] += 1
        for el, parts in inserts:
            order = page["elements_in_reading_order"]
            at = next(i for i, e in enumerate(order) if e is el)
            order[at + 1:at + 1] = parts
        # ...and a heading kept out of an agent block is read before it.
        for head, el in heads_before:
            order = [e for e in page["elements_in_reading_order"] if e is not head]
            at = next(i for i, e in enumerate(order) if e is el)
            page["elements_in_reading_order"] = order[:at] + [head] + order[at:]
        if dropped:
            page["elements_in_reading_order"] = [
                e for e in page["elements_in_reading_order"]
                if not any(e is d for d in dropped)]
        # AN EQUATION'S OWN LINE, LEFT OVER. A2 gives an equation no text, so when its line was
        # part of a larger layer block (BIO12L ch13 p220: `log S = log C + Z log A` heading the
        # `where S= ...` block), the equation was rebuilt from the spans in A2's box while the
        # split left the same line behind as a layer paragraph -- printed twice, once across the
        # figure beside it. A layer leftover saying exactly what an equation on its line says
        # is that equation.
        order = page["elements_in_reading_order"]
        eqs = [e for e in order if e.get("a2_kind") == "equation" and e.get("bbox_pt")]
        twins = [e for e in order if e.get("text_source") == "pdf-text-layer"
                 and e.get("a2_block_n") is None and e.get("bbox_pt") and (e.get("text") or "").strip()
                 and any(_norm(e["text"]) == _norm(q.get("text"))
                         and min(e["bbox_pt"][3], q["bbox_pt"][3])
                         - max(e["bbox_pt"][1], q["bbox_pt"][1])
                         > 0.5 * (e["bbox_pt"][3] - e["bbox_pt"][1]) for q in eqs)]
        # ...AND A LEFTOVER NEED NOT SAY IT EXACTLY TO BE THE SAME TEXT TWICE.
        #
        # The rule above wants the leftover's words to equal the equation's. The layer does not
        # cut that cleanly: measured on PHY11L ch01 p006 it kept `ve error in 1.02 g is = (±
        # 0.01/1.02) × 100 % = ± 1% t` -- the tail of one printed line, the agent's whole line,
        # and the head of the next, starting mid-word -- sitting directly on top of the agent's
        # own `= (± 0.01/1.02) × 100 % = ± 1%`. Both were drawn, so the page printed that line
        # twice, overlapping, in the middle of a column. Two more did the same on the 9.89 g
        # line below it.
        #
        # So a leftover is also a twin when it OVERLAPS an agent-backed element on both axes and
        # four fifths of its words are already in that element's text. Containment is what keeps
        # this safe: a layer block holding something the agent genuinely missed shares few words
        # with its neighbour and is kept, and a block of three words or fewer is never judged.
        def _covered(a, b):
            aw = _norm(a).split()
            if len(aw) < 4:
                return False
            bw = set(_norm(b).split())
            return sum(1 for w in aw if w in bw) >= 0.8 * len(aw)

        def _on_top(a, b):
            ax0, ay0, ax1, ay1 = a
            bx0, by0, bx1, by1 = b
            vy = min(ay1, by1) - max(ay0, by0)
            vx = min(ax1, bx1) - max(ax0, bx0)
            # ANY vertical overlap counts towards the union. A ragged leftover straddles the
            # agent's lines, overlapping each by only a line or two, so demanding half its own
            # height of every block excluded the very lines it was duplicating. It still has to
            # share most of the column with them, and the 80% word test below is what actually
            # decides -- this only gathers the candidates.
            return vy > 0 and vx > 0.3 * max(1e-6, ax1 - ax0)

        agentful = [e for e in order if e.get("a2_block_n") is not None
                    and e.get("bbox_pt") and (e.get("text") or "").strip()]
        # Against the UNION of everything it sits on, not one block at a time. The layer's
        # leftover runs ACROSS the agent's lines -- the tail of one, the whole of the next, the
        # head of a third -- so it is never 80% of any single one of them, and judged one at a
        # time it survived and kept printing over them.
        extra = []
        for e in order:
            # (never a CAPTION: PHY12L ch12 p008's `FIGURE 12.5 Emission lines in the spectrum of
            # hydrogen.` matched the words of the prose round it and was dropped -- the figure lost
            # its caption; merged 2026-11-24)
            if e.get("role") == "figure_caption":
                continue
            if (e.get("text_source") != "pdf-text-layer" or e.get("a2_block_n") is not None
                    or not e.get("bbox_pt") or not (e.get("text") or "").strip()
                    or any(e is t for t in twins)):
                continue
            on = [q for q in agentful if _on_top(e["bbox_pt"], q["bbox_pt"])]
            if on and _covered(e["text"], " ".join(q.get("text") or "" for q in on)):
                extra.append(e)
        # (Class 11 only, the book it was measured on: in Class 12 Physics it dropped Figure
        # 12.5's caption and a line of ch03 p017's Kirchhoff paragraph, whose box then grew over
        # `V = ε + Ir` (3.60); merged 2026-11-24)
        if str(chapter).startswith("PHY11"):
            twins = twins + extra
        if twins:
            page["elements_in_reading_order"] = [e for e in order
                                                 if not any(e is t for t in twins)]
            stats["equation_twins_dropped"] = stats.get("equation_twins_dropped", 0) + len(twins)
        # AN EQUATION'S LOOSE SUBSCRIPTS. The layer gives a displayed formula's small letters as
        # their own lines (`g d g` / `E E E` under PHY11L ch07 p014's g(d) equation); split off
        # as a leftover block they were joined to the next list item, which then printed
        # `gdgEEE 5. The gravitational force ...` with its box over the equation. A leftover
        # holding only one- or two-letter tokens, inside a box A2 read as an equation, goes.
        eq_boxes = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in (a2.get("blocks") or [])
                    if (b.get("kind") or "").lower() == "equation" and len(b.get("bbox") or []) == 4]
        def _inside_eq(bp):
            area = max(1e-6, (bp[2] - bp[0]) * (bp[3] - bp[1]))
            for q in eq_boxes:
                ix = max(0.0, min(bp[2], q[2]) - max(bp[0], q[0]))
                iy = max(0.0, min(bp[3], q[3]) - max(bp[1], q[1]))
                if ix * iy / area >= 0.5:
                    return True
            return False
        order = page["elements_in_reading_order"]
        # Only a piece cut off the head of a block (`_split_leading_tails`): the equation's own
        # layer block is short tokens too, and is what the transcription joins to.
        scraps = [e for e in order if e.get("text_source") == "pdf-text-layer" and e.get("_lead_piece")
                  and e["role"] in _TEXT_ROLES and e.get("bbox_pt") and (e.get("text") or "").strip()
                  and all(len(w) <= 2 for w in (e.get("text") or "").split())
                  and _inside_eq(e["bbox_pt"])]
        if scraps:
            page["elements_in_reading_order"] = [e for e in order
                                                 if not any(e is s for s in scraps)]
            stats["equation_scraps_dropped"] = stats.get("equation_scraps_dropped", 0) + len(scraps)
        if new_rules:
            _pull_scraps_into_continuation(page, stats)
            _move_foot_lines(page, stats)
    layout["text_join"] = stats
    return stats


def _pull_scraps_into_continuation(page, stats):
    """Layer scraps stacked right above a paragraph's column continuation are its first lines.

    PHY11O ch15 p015's paragraph ends the left column with `The fundamental frequency corresponds
    to n = 0,` and runs on in the right with `and is given by v/4L. The higher frequencies` /
    `are odd harmonics, ...` / `fundamental frequency : 3 v/4L, 5 v/4L, etc.` / `Fig. 15.14 shows
    ...`. The inline fractions break those three lines into six layer blocks no alignment pairs,
    so the continuation was cut at `Fig. 15.14`: the left column's one line took four lines of
    text, and the scraps printed again in the right with `4L` under them and a line missing.
    Scraps in the continuation's column, each within a line of the next down to it, whose first
    words the host's text holds, join the continuation, and the host's text is cut there."""
    order = page["elements_in_reading_order"]
    keys = {e.get("col_key"): e for e in order if e.get("col_key")}
    for e in list(order):
        host = keys.get(e.get("col_cont_of"))
        eb = e.get("bbox_pt")
        if host is None or host is e or e.get("text_source") != "a2-agent" or not eb:
            continue
        cands = [s for s in order
                 if s is not e and s is not host and s.get("text_source") == "pdf-text-layer"
                 and s["role"] in _TEXT_ROLES and s.get("bbox_pt") and (s.get("text") or "").strip()
                 and s["bbox_pt"][0] >= eb[0] - 3 and s["bbox_pt"][2] <= eb[2] + 3
                 and s["bbox_pt"][3] <= eb[1] + 4]
        chain, top = [], eb[1]
        for s in sorted(cands, key=lambda s: -s["bbox_pt"][3]):
            if top - s["bbox_pt"][3] > 12:
                break
            chain.append(s)
            top = min(top, s["bbox_pt"][1])
        if not chain:
            continue
        first = min(chain, key=lambda s: (round(s["bbox_pt"][1]), s["bbox_pt"][0]))
        probe = " ".join((first.get("text") or "").split()[:4])
        if len(re.sub(r"[^A-Za-z]", "", probe)) < 8:
            continue
        at, _ = _find_flex(host.get("text") or "", probe, 1, boundary=True)
        if at <= 0:
            continue
        tail = host["text"][at:].strip()
        # (the scraps are the text cut off, not a paragraph more: their letters fit in it)
        n_s = sum(len(re.sub(r"[^A-Za-z]", "", s.get("text") or "")) for s in chain)
        if not tail or n_s > 1.3 * len(re.sub(r"[^A-Za-z]", "", tail)) + 10:
            continue
        host["text"] = host["text"][:at].rstrip()
        _take_runs(host, dict(host))
        src = dict(e, runs=[r for s in chain for r in (s.get("runs") or [])] + list(e.get("runs") or []))
        _set_union_geometry(e, [dict(e)] + chain, page)
        e["text"] = tail + " " + (e.get("text") or "")
        _take_runs(e, src)
        # (printed rows, a fraction's stacked parts on the row they stand in)
        rows_ = []
        for lb in sorted((ln["bbox_pt"] for ln in e.get("line_boxes_pt") or []), key=lambda b: b[1]):
            if rows_ and min(rows_[-1][1], lb[3]) - max(rows_[-1][0], lb[1]) > 2.0:
                rows_[-1] = [min(rows_[-1][0], lb[1]), max(rows_[-1][1], lb[3])]
            else:
                rows_.append([lb[1], lb[3]])
        if rows_:
            e["line_count"] = len(rows_)
        page["elements_in_reading_order"] = order = [x for x in order
                                                     if not any(x is s for s in chain)]
        stats["continuation_scraps_pulled"] = stats.get("continuation_scraps_pulled", 0) + len(chain)


_EQ_LEADS = ("या", "अथवा", "और", "एवं", "तथा", "अत:", "अतः", "जहाँ", "चूँकि", "इसलिए", "∴", "परंतु", "लेकिन")


def _move_foot_lines(page, stats):
    """A block's last measured lines that print the NEXT block's words are the next block's.

    The layer runs the head of a list into the paragraph above it: PHY11L ch10 p009 gave
    `Answer In solving this example ...` with `Mass of water (m2) = 0.25 kg` and `Mass of
    calorimeter (m3) = 0.14 kg` under it, so the paragraph's box covered them, the list of
    five was pressed into three lines' room and ran over `Specific heat capacity of ...`.
    A foot line whose letters are in the next agent block of its column and not in its own
    block's text moves, box and all, to that block."""
    def letters(t):
        return re.sub(r"[^a-z]", "", (t or "").lower())
    order = page["elements_in_reading_order"]
    agent = [e for e in order if e.get("text_source") == "a2-agent" and e.get("bbox_pt")
             and e.get("role") in ("paragraph", "list") and not e.get("latex")]
    pw, ph = page["page_width_pt"], page["page_height_pt"]
    sw, sh = page.get("sheet_pt") or (pw, ph)
    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)

    def reset(e, lines):
        x0 = min(ln["bbox_pt"][0] for ln in lines); y0 = min(ln["bbox_pt"][1] for ln in lines)
        x1 = max(ln["bbox_pt"][2] for ln in lines); y1 = max(ln["bbox_pt"][3] for ln in lines)
        e["line_boxes_pt"] = sorted(lines, key=lambda ln: ln["bbox_pt"][3])
        e["line_count"] = len(lines)
        e["bbox_pt"] = [x0, y0, x1, y1]
        e["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
        e["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                           round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
    for a in agent:
        lines = sorted([ln for ln in a.get("line_boxes_pt") or [] if ln.get("bbox_pt")],
                       key=lambda ln: ln["bbox_pt"][3])
        if len(lines) < 2:
            continue
        ab = a["bbox_pt"]
        # the next agent block below in the same column
        below = [b for b in agent if b is not a and b["bbox_pt"][1] >= ab[1] + 2
                 and min(b["bbox_pt"][2], ab[2]) - max(b["bbox_pt"][0], ab[0])
                 > 0.5 * min(b["bbox_pt"][2] - b["bbox_pt"][0], ab[2] - ab[0])]
        if not below:
            continue
        b = min(below, key=lambda x: x["bbox_pt"][1])
        own, nxt = letters(a.get("text")), letters(b.get("text"))
        moved = []
        for ln in reversed(lines[1:]):
            lt = letters(ln.get("text"))
            if len(lt) >= 8 and lt in nxt and lt not in own:
                moved.append(ln)
            else:
                break
        if not moved:
            continue
        keep = [ln for ln in lines if not any(ln is m for m in moved)]
        reset(a, keep)
        reset(b, [ln for ln in b.get("line_boxes_pt") or [] if ln.get("bbox_pt")] + moved)
        stats["foot_lines_moved"] = stats.get("foot_lines_moved", 0) + len(moved)
    # ...and a block's FIRST line that ENDS A ROW of the block above: PHY12O ch13 p006's `8 O
    # nucleus to be 15.99053 u.` finishes `from this, we get the experimental mass of 16` (a
    # nuclide's lowered 8 cut the row), but the layer filed it at the head of the next paragraph,
    # whose box then opened on that row and printed over it.
    for a in agent:
        lines = sorted([ln for ln in a.get("line_boxes_pt") or [] if ln.get("bbox_pt")],
                       key=lambda ln: ln["bbox_pt"][3])
        if len(lines) < 2:
            continue
        ln = lines[0]
        lb, lt = ln["bbox_pt"], letters(ln.get("text"))
        if len(lt) < 8 or lt in letters(a.get("text")):
            continue
        up = next((b for b in agent if b is not a and lt in letters(b.get("text"))
                   and any(min(lb[3], q[3]) - max(lb[1], q[1]) >= 0.5 * min(lb[3] - lb[1], q[3] - q[1])
                           and -8 <= lb[0] - q[2] <= 12
                           for q in (x["bbox_pt"] for x in b.get("line_boxes_pt") or []
                                     if x.get("bbox_pt") and x is not ln))), None)
        if up is None:
            continue
        n_a, n_up = a.get("line_count"), up.get("line_count")
        reset(a, lines[1:])
        reset(up, [x for x in up.get("line_boxes_pt") or [] if x.get("bbox_pt")] + [ln])
        # (the line is a row's end: the block above keeps its row count, this one loses a row)
        a["line_count"] = max(1, (n_a or len(lines)) - 1)
        up["line_count"] = n_up or up["line_count"]
        stats["head_row_ends_moved"] = stats.get("head_row_ends_moved", 0) + 1
    # (Hindi books) ...and a block's first line that is wholly the block ABOVE's: PHY12LH ch13
    # p006 runs `8 इलेक्ट्रॉनों का द्रव्यमान = 8 × 0.00055 u` into the layer block of the paragraph
    # under it, so the rows above had room for two of their three and printed at half size.
    for a in (sorted(agent, key=lambda e: e["bbox_pt"][1]) if re.ACTIVE else []):
        while True:
            lines = sorted([ln for ln in a.get("line_boxes_pt") or [] if ln.get("bbox_pt")],
                           key=lambda ln: ln["bbox_pt"][3])
            if len(lines) < 2:
                break
            ln = lines[0]
            lb, lt = ln["bbox_pt"], letters(ln.get("text"))
            if len(lt) < 6 or lt in letters(a.get("text")):
                break
            up = [b for b in agent if b is not a and b["bbox_pt"][1] < lb[1]
                  and lt in letters(b.get("text"))
                  and min(b["bbox_pt"][2], lb[2]) - max(b["bbox_pt"][0], lb[0]) > 0]
            if not up:
                break
            up = max(up, key=lambda b: b["bbox_pt"][3])
            n_a = a.get("line_count") or len(lines)
            reset(a, lines[1:])
            # (its count too: a row the layer cut at a nuclide is two pieces of one row)
            a["line_count"] = max(1, n_a - 1)
            reset(up, [x for x in up.get("line_boxes_pt") or [] if x.get("bbox_pt")] + [ln])
            stats["head_lines_moved_up"] = stats.get("head_lines_moved_up", 0) + 1
    # ...and a block's FIRST lines that print an equation's words go to that equation: A2S read
    # `Specific heat capacity of water (sw) = 4.18 × 10^3 J kg-1 K-1` whole (ch10 p009), and its
    # first half headed the paragraph under it, which then printed over the formula
    eqs = [e for e in order if e.get("latex") and e.get("bbox_pt") and (e.get("text") or "").strip()]
    for a in agent:
        lines = sorted([ln for ln in a.get("line_boxes_pt") or [] if ln.get("bbox_pt")],
                       key=lambda ln: ln["bbox_pt"][3])
        if len(lines) < 2 or not eqs:
            continue
        own = letters(a.get("text"))
        ln = lines[0]
        lt = letters(ln.get("text"))
        if len(lt) < 8 or lt in own:
            continue
        lb = ln["bbox_pt"]
        tgt = next((q for q in eqs if lt in letters(q.get("text"))
                    and -2 <= q["bbox_pt"][1] - lb[3] <= 16
                    and min(q["bbox_pt"][2], lb[2]) - max(q["bbox_pt"][0], lb[0]) > 0), None)
        if tgt is None:
            continue
        reset(a, lines[1:])
        qb = tgt["bbox_pt"]
        x0, y0, x1, y1 = min(qb[0], lb[0]), min(qb[1], lb[1]), max(qb[2], lb[2]), max(qb[3], lb[3])
        tgt["bbox_pt"] = [x0, y0, x1, y1]
        tgt["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
        tgt["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                             round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
        stats["head_lines_to_equations"] = stats.get("head_lines_to_equations", 0) + 1


def _split_leading_tails(blocks, els, page):
    """Cut a layer block where an agent block STARTS on one of its lines. True if any was cut.

    The layer can run the end of one printed block into the start of the next, and the
    alignment then pairs the mixed block with only one of the two:
      * BIO12L ch05 p096: `also act as initiator codon. (vi) UAA, UAG, UGA ... If following is
        the sequence ...` -- the genetic-code list's last two lines, then the italic prompt (the
        margin folio ended the list's own blocks). Paired with the prompt, the list never got
        those lines: `initiator` lost its bold and the list its last lines' box.
      * p082: `over the other in double helix ... (Figure 5.3). Compare the structure of purines
        ...` -- list item (v)'s end, then the italic prompt. The list absorbed it whole and the
        prompt was dropped from every output.
    A block is cut at a measured line (after its first) that opens with an agent block's first
    words; each piece keeps its own lines, runs and box, and the alignment pairs them apart.
    """
    starts = [_norm(b.get("text"))[:25] for b in blocks
              if (b.get("kind") or "paragraph").lower() in ("paragraph", "list", "box", "question")]
    starts = [s for s in starts if len(s) >= 15]
    # ...and a HEADING the layer ran onto the foot of the block above: PHY11L ch03 p013 gave
    # `Tf is known as the time of flight ... parabolic path. Maximum height of a projectile`
    # as one block, so A2's heading paired with the paragraph under it and that paragraph
    # (`The maximum height hm reached by the projectile ...`) was lost. A line that IS a
    # heading's whole text (12+ letters) is cut off.
    heads = {_norm(b.get("text")) for b in blocks if (b.get("kind") or "").lower() == "heading"}
    heads = {h for h in heads if len(h) >= 12}
    cut_any = False
    for el in list(els):
        lines = sorted(el.get("line_boxes_pt") or [], key=lambda ln: ln["bbox_pt"][3])
        if len(lines) < 2 or not el.get("text"):
            continue
        norms = [_norm(ln.get("text")) for ln in lines]
        cuts = []                                     # (line index, char offset)
        for k in range(1, len(lines)):
            joined = " ".join(norms[k:k + 3])
            probe = next((s for s in starts if joined.startswith(s)), None)
            # ...or, on the block's LAST line, the start of an agent block's opening: PHY12L
            # ch13 p006's `= 8 × 2.01593 u = 16.12744 u. The atomic mass of 16` ends where the
            # nuclide's `8 O found ...` opens the next layer block, so the line held only 21 of
            # the 25 letters looked for, and the paragraph's own line was drawn under the next
            if not probe and k == len(lines) - 1 and len(joined) >= 15:
                probe = next((s for s in starts if s.startswith(joined)), None)
            if not probe and norms[k] not in heads:
                continue
            words = (lines[k].get("text") or "").split()[:4]
            at, _ = _find_flex(el["text"], " ".join(words), cuts[-1][1] + 1 if cuts else 1,
                               boundary=True)
            if at > 0:
                cuts.append((k, at))
        if not cuts:
            continue
        src = dict(el)
        bounds = [(0, 0)] + cuts + [(len(lines), len(src["text"]))]
        pieces = []
        for (k0, a0), (k1, a1) in zip(bounds, bounds[1:]):
            part = el if not pieces else dict(src)
            part["text"] = src["text"][a0:a1].strip()
            part["runs"] = _slice_runs(src.get("runs") or [], a0, a1)
            if pieces:
                part.pop("continues_from_previous", None)
            _set_part_geometry(part, src, lines[k0:k1], page)
            pieces.append(part)
        order = page["elements_in_reading_order"]
        at_el = next(i for i, e in enumerate(order) if e is el)
        order[at_el + 1:at_el + 1] = pieces[1:]
        el["_lead_piece"] = True                      # what ran into the next block; see scraps
        cut_any = True
    return cut_any


def _claim_absorbed(pairs, blocks, els):
    """{layer index: [layer indices]} -- layer blocks the alignment left unmatched whose text is
    already INSIDE the agent block matched to their neighbour.

    The mirror of `_claim_followers`. A2 can read as one block what the layer returns as several:
    measured on BIO11L ch03 p014, A2 returned exercises 5-9 as one list block while the layer had
    eight (each question, and each line of question 8's sub-parts). The alignment gave the agent
    block to question 5 and left the other seven on their layer text, so questions 6-9 printed
    twice -- and the duplicates then defeated the exercise split. A layer block is claimed only when
    its opening words are found in the agent block's text, scanning outward from the matched one
    in both directions and stopping at the first block that is not.
    """
    matched = {bj: ai for ai, bj in pairs if ai is not None and bj is not None}
    unmatched = {bj for ai, bj in pairs if ai is None and bj is not None}
    out = {}
    for bj, ai in matched.items():
        agent = _norm(blocks[ai].get("text"))
        if len(agent) <= len(_norm(els[bj].get("text"))):
            continue
        # Compared without spaces: the agent's `T₄` normalises to `t 4`, the layer's `T4` to
        # `t4`, and Q9's match rows (BIO11L ch19 p251) went unclaimed and printed twice.
        flat = agent.replace(" ", "")
        agent_words = " " + " ".join(re.findall(r"[a-z]{3,}", agent)) + " "
        # ...and with its Greek as the Symbol font's Latin: the layer gives `±λ` as `±l`, so
        # PHY12L ch10 p009's caption line `zero, ±l, ± 2l, ± 3l.` was never found in A2's
        # `zero, ±λ, ± 2λ, ± 3λ` and printed under it a second time
        flat_sym = _norm((blocks[ai].get("text") or "").translate(_SYMBOL_LATIN)).replace(" ", "")
        agent_raw = blocks[ai].get("text") or ""
        agent_lines = [sorted(_norm(ln).replace(" ", "")) for ln in agent_raw.split("\n")]
        claim = []
        for step in (1, -1):
            j = bj + step
            blanks = []
            while j in unmatched and j not in claim:
                # A SIDEWAYS LABEL is never a block's text, even saying the block's words: PHY12L
                # ch05 p009's `EXAMPLE 5.4` tab was taken into `Example 5.4 (a) Magnetic field
                # ...`, whose box then reached out over the margin and lost its printed lines.
                if els[j].get("rotated"):
                    j += step
                    continue
                # ...nor is a CAPTION a prose block's text: PHY11O ch09 p011's bare `Fig. 9.9`
                # label was claimed by the paragraph that mentions `Fig. 9.9(b)`, which was then
                # cut there as if continuing in the other column, and set in the caption's place
                if (els[j].get("role") == "figure_caption"
                        and (blocks[ai].get("kind") or "").lower() not in ("figure_caption", "caption")):
                    break
                probe = _norm(els[j].get("text"))[:25]
                # A ONE- OR TWO-LETTER SCRAP is found in any text: PHY11O ch08 p009's caption
                # `Fig. 8.8 (b) ...` (y 0.84) took `g` and `E` -- scraps of (8.14) at the head of
                # the page -- and its box ran the page's height. Only a scrap beside the block.
                # (beside the block as claimed so far: PHY12O ch13 p026's `m ( 2`, the first mass
                # row of a question already grown six lines past its host line)
                jb_ = els[j].get("bbox_pt")
                near_ = [els[k].get("bbox_pt") for k in [bj] + claim if els[k].get("bbox_pt")]
                if (probe and len(probe.replace(" ", "")) <= 2 and jb_ and near_
                        and min(max(jb_[1] - hb_[3], hb_[1] - jb_[3], jb_[0] - hb_[2], hb_[0] - jb_[2])
                                for hb_ in near_) > 20):
                    break
                # A blank's own line (`_______.`, BIO11L ch16 p216) has no words to probe; it
                # joins the block only if a worded block past it does, so the scan goes on.
                # (So does a scrap of inline maths with no word in it: PHY11O ch08 p008's
                # `4π M = RE ρ 3` between `We assume that the entire earth is of uniform` and
                # `density and hence its mass is` stopped the scan, and the paragraph's other
                # four lines printed again as layer text under the agent's.)
                if not probe:
                    blanks.append(j)
                    j += step
                    continue
                # A LINE THE LAYER SCRAMBLED AROUND AN INLINE FRACTION opens on the fraction's
                # pieces: PHY12O ch07 p030's `i = v . The current is in phase with R` is A2's
                # `iₘ = vₘ/R. The current is in phase with`. Its opening letters are not the
                # agent's, the scan stopped on it, and the summary's items 1-2 kept one line's box
                # with their other lines printed again as layer text. Its WORDS, all of them in
                # the agent's order with nothing between, are the block's.
                words = re.findall(r"[a-z]{3,}", _norm(els[j].get("text")))
                # (...and no VALUE the agent's text does not hold: PHY11L ch10 p023's table row
                # `Normal melting point 1.797 × 105 Pa 0.287 × 105 Pa of sulphur` has the words
                # of exercise 10.5(a), was taken into it, and the table lost the row)
                foreign_vals = [v for v in re.findall(r"\d+\.\d+", els[j].get("text") or "")
                                if v not in agent_raw]
                if (probe.replace(" ", "") not in flat and len(words) >= 4 and not foreign_vals
                        and " " + " ".join(words) + " " in agent_words):
                    claim += blanks + [j]
                    blanks = []
                    j += step
                    continue
                if (probe.replace(" ", "") not in flat
                        and len(probe.replace(" ", "")) >= 8
                        and probe.replace(" ", "") in flat_sym):
                    claim += blanks + [j]
                    blanks = []
                    j += step
                    continue
                # A LINE OF NUCLIDES: the layer lists each symbol's stacked mass and atomic
                # numbers out of order, so PHY12O ch13 p026's `(i) 11H+ H13 →12 H+ H12` is A2's
                # `(i) ¹₁H+³₁H →²₁H+²₁H` with its characters shuffled. The scan stopped on it and
                # the question's last six lines printed again, overlapping, as layer text. A
                # whole line holding exactly one agent line's characters is that line.
                # (...or, a script lost, a line whose MEASURED VALUES are the agent's in order:
                # p013's `23490 Th = 234.04363 u 1H= 1.00783 u` dropped ¹₁H's lower 1, but
                # `234.04363` and `1.00783` are not numbers two blocks share by chance)
                whole = _norm(els[j].get("text")).replace(" ", "")
                vals = re.findall(r"\d+\.\d{3,}", els[j].get("text") or "")
                at_ = 0
                for v_ in vals:
                    at_ = agent_raw.find(v_, at_)
                    if at_ < 0:
                        break
                    at_ += len(v_)
                if (len(whole) >= 8 and sorted(whole) in agent_lines) or (len(vals) >= 2 and at_ >= 0):
                    claim += blanks + [j]
                    blanks = []
                    j += step
                    continue
                if probe.replace(" ", "") not in flat:
                    # (...but never past a question's or item's own number: `15.11`, `2.11`
                    # start the next item -- stepping past them took PHY11O ch15 p026's 15.11
                    # into 15.10)
                    if (len(probe) <= 16 and not re.search(r"[a-z]{3,}", probe)
                            and not re.match(r"\d+ \d+\b|[a-z]$|[ivx]{1,4}$", probe)):
                        blanks.append(j)
                        j += step
                        continue
                    break
                claim += blanks + [j]
                blanks = []
                j += step
        if claim:
            out[bj] = sorted(claim)
            unmatched -= set(claim)
    # ...and a piece OUT OF REACH of the scan: PHY11L ch04 p003's `Galileo thus, arrived ...`
    # runs on under the boxed `Ideas on Motion in Ancient Indian Science`, and the layer lists
    # the box's text between the two pieces, so the scan stopped at it and `no net force acting
    # on the body ...` went to the wrong paragraph. A left-over piece whose opening words one
    # matched block alone holds is that block's.
    for j in sorted(unmatched):
        probe = _norm(els[j].get("text"))[:30].replace(" ", "")
        if len(probe) < 20:
            continue
        jb = els[j].get("bbox_pt")
        # (in the host's own column: PHY11O ch05 p009's boxed list in the right column took a
        # left-column paragraph whose words it repeats, and its box covered both columns)
        owners = [bj for bj, ai in matched.items()
                  if probe in _norm(blocks[ai].get("text")).replace(" ", "")
                  and probe not in _norm(els[bj].get("text")).replace(" ", "")
                  and jb and els[bj].get("bbox_pt")
                  and min(jb[2], els[bj]["bbox_pt"][2]) - max(jb[0], els[bj]["bbox_pt"][0])
                  >= 0.6 * min(jb[2] - jb[0], els[bj]["bbox_pt"][2] - els[bj]["bbox_pt"][0])
                  # (and FAR from it -- the case the scan cannot reach: a piece just under its
                  # host, PHY11O ch10 p007's `is the mechanical advantage ...`, claimed here
                  # got a box over the host's own lines)
                  and max(jb[1] - els[bj]["bbox_pt"][3], els[bj]["bbox_pt"][1] - jb[3]) > 40]
        # ...with OTHER TEXT set between: Galileo's paragraph resumes under the boxed feature,
        # whereas PHY11O ch10 p007's lines are one paragraph the layer cut at every fraction --
        # its pieces between hold the host's own words, and the "distant" line was its next
        def _foreign_between(bj):
            hb_, ai_ = els[bj]["bbox_pt"], matched[bj]
            own = set(re.findall(r"[a-z]{3,}", _norm(blocks[ai_].get("text"))))
            lo, hi = (hb_[3], jb[1]) if jb[1] > hb_[3] else (jb[3], hb_[1])
            for k, o in enumerate(els):
                ob = o.get("bbox_pt")
                if k in (j, bj) or not ob or ob[1] < lo - 2 or ob[3] > hi + 2:
                    continue
                if min(ob[2], jb[2]) - max(ob[0], jb[0]) <= 0:
                    continue
                ws = re.findall(r"[a-z]{3,}", _norm(o.get("text")))
                if len(ws) >= 3 and sum(w in own for w in ws) < 0.6 * len(ws):
                    return True
            return False
        owners = [bj for bj in owners if _foreign_between(bj)]
        if len(owners) == 1:
            els[j]["_distant"] = True
            out.setdefault(owners[0], []).append(j)
            out[owners[0]].sort()
    return out


def _split_absorbed_paragraphs(el, group, page):
    """[parts] -- the paragraphs of a boxed passage A2 read as ONE block, split back apart.

    A2 reads a boxed Summary as a single block; the layer returns its paragraphs as blocks of
    their own, each opening on a paragraph indent. `_claim_absorbed` merged them, so BIO12L
    ch02's three-paragraph summary came out as one 40-line paragraph. Each later layer block
    must open on an INDENT (8-30pt in from the passage's left edge) -- a block that is merely
    the next column beside a figure starts on the edge or a figure's width away, and stays
    joined -- and its opening words must be found in the agent's text in order. Otherwise the
    passage stays whole. `el` keeps the first paragraph; the rest are returned.
    """
    if el.get("role") != "paragraph" or len(group) < 2:
        return None
    lines = [ln for g in group for ln in (g.get("line_boxes_pt") or [])]
    if not lines or any(not g.get("line_boxes_pt") for g in group):
        return None
    left = min(ln["bbox_pt"][0] for ln in lines)
    for g in group[1:]:
        first = min(g["line_boxes_pt"], key=lambda ln: ln["bbox_pt"][1])
        if not 8.0 <= first["bbox_pt"][0] - left <= 30.0:
            return None
        # ...and a paragraph's indent is its FIRST line's only: the line under it is back on the
        # edge. A hanging list indents every line after an item's marker, so PHY12L ch05 p009's
        # Solution (a)-(g) -- layer blocks of indented lines -- was cut into "paragraphs" that
        # each began mid-item, and every item's last character printed at the next one's head.
        rest = sorted(g["line_boxes_pt"], key=lambda ln: ln["bbox_pt"][1])[1:]
        if rest and abs(rest[0]["bbox_pt"][0] - first["bbox_pt"][0]) < 3.0:
            return None
    text, cuts = el["text"], [0]
    for g in group[1:]:
        words = (g.get("text") or "").split()[:5]
        if len(words) < 3:
            return None
        at, _ = _find_flex(text, " ".join(words), cuts[-1] + 1, boundary=True)
        if at <= cuts[-1]:
            return None
        cuts.append(at)
    cuts.append(len(text))
    whole = dict(el)
    parts = []
    for k, g in enumerate(group):
        tgt = el if k == 0 else dict(whole)
        if k:
            tgt.pop("continues_from_previous", None)
        tgt["text"] = text[cuts[k]:cuts[k + 1]].strip()
        _take_runs(tgt, {**g, "runs": g.get("runs") or []})
        _set_part_geometry(tgt, whole, sorted(g["line_boxes_pt"],
                                               key=lambda ln: ln["bbox_pt"][3]), page)
        if k:
            parts.append(tgt)
    return parts


def _special_boxes(blocks):
    """A2's deferred equations (`needs_special`), their pixel boxes (200 dpi) as points."""
    return [[v * 72.0 / 200.0 for v in b["bbox"]] for b in blocks
            if b.get("needs_special") and (b.get("kind") or "") == "equation"
            and len(b.get("bbox") or []) == 4]


def _in_equation(bb, boxes, across=0.0):
    """Most of `bb`'s height inside an equation box it overlaps across (by more than `across`
    of its width)."""
    if not bb:
        return False
    h = max(bb[3] - bb[1], 1e-6)
    return any(min(bb[2], s[2]) - max(bb[0], s[0]) > across * (bb[2] - bb[0])
               and min(bb[3], s[3]) - max(bb[1], s[1]) >= 0.6 * h for s in boxes)


def _split_at_equations(blocks, page):
    """Cut a layer block at the equations A2 deferred (`needs_special`), before alignment.

    PHY11L ch01 p006 prints `= (± 0.01/1.02) × 100 %`, `Similarly, the relative error in 9.89 g
    is` and `= (± 0.01/9.89) × 100 %` as ONE layer block. A2 read the sentence and deferred both
    equations, so the sentence took the whole block: the 1.02 g equation had no line left to
    land on and the 9.89 g one landed on the sentence, replacing it. The block's lines that lie
    in an equation's box become elements of their own -- the place A2S's LaTeX lands -- and the
    rest stays prose. Returns True when the page changed."""
    special = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in blocks
               if b.get("needs_special") and len(b.get("bbox") or []) == 4]
    if not special:
        return False

    def in_eq(lb):
        # most of the line's height inside the box: `Similarly, ... 9.89 g is` sits with its
        # centre exactly on the 9.89 g equation's top edge
        cx, h = (lb[0] + lb[2]) / 2, max(lb[3] - lb[1], 1e-6)
        return any(s[0] - 4 <= cx <= s[2] + 4
                   and (min(lb[3], s[3]) - max(lb[1], s[1])) >= 0.6 * h for s in special)

    def _wd(t):
        return re.findall(r"[a-z]{3,}", _norm((t or "").translate(_SYMBOL_LATIN)))
    agent_wds = " " + " | ".join(" ".join(_wd(b.get("text"))) for b in blocks if b.get("text")) + " "
    changed, out = False, []
    for e in page["elements_in_reading_order"]:
        lines = sorted(e.get("line_boxes_pt") or [], key=lambda ln: ln["bbox_pt"][1])
        # (never a line of PROSE: A2's box is an estimate, and PHY12L ch02 p028's (2.65) box
        # sat on `parallel combination of n capacitors [Fig. 2.28 (b)]` -- cut off as the
        # equation's line, the sentence lost it and the formula printed over the words)
        flags = [in_eq(ln["bbox_pt"]) for ln in lines]
        # (prose that A2 READ: its words run in order in an agent block. PHY11O ch11 p013's
        # `specific heat capacity of ice, sice` is the first row of the givens A2 deferred as an
        # equation -- prose by count, it kept `Mass of the ice, m = 3 kg` above it from being
        # cut free, and that line printed twice)
        # (a word broken at a line's end is no word of A2's: drop the pieces either side)
        def _read(k):
            t = (lines[k].get("text") or "").strip()
            w = _wd(t)
            if t.endswith("-") and w:
                w = w[:-1]
            if k and (lines[k - 1].get("text") or "").strip().endswith("-") and w:
                w = w[1:]
            return not w or (" " + " ".join(w) + " ") in agent_wds
        # (a short lead-in A2 read in its sentence is prose too, if no relation sits in it:
        # PHY12O ch03 p021's `Eq. (3.57) and hence,` lay 8 of its 10pt inside A2's (3.60) box
        # -- cut out as the equation's row, it printed again under its own sentence)
        prose_ = [(len(re.findall(r"[A-Za-z]{4,}", ln.get("text") or "")) >= 2
                   or (len(_wd(ln.get("text"))) >= 2
                       and not re.search(r"[=≡≈<>≤≥∝→]", ln.get("text") or "")))
                  and _read(k) for k, ln in enumerate(lines)]
        # ...and a box lying MOSTLY on a block's prose is A2's misplaced estimate for the whole
        # block: it is not split at all (cutting only its wordless lines split PHY11L ch02
        # p005's `Fig. 2.4` label off its caption, which A2's box happened to cover). A box on
        # formula lines and one sentence -- PHY11O ch10 p006's `(b) Gauge pressure is ...` over
        # its working -- is split, the sentence kept out of it.
        n_in = sum(flags)
        n_prose = sum(1 for f, p_ in zip(flags, prose_) if f and p_)
        if n_in and n_prose * 2 >= n_in:
            flags = [False] * len(lines)
        else:
            flags = [f and not p_ for f, p_ in zip(flags, prose_)]
        # (nor a CAPTION: set in a narrow column, PHY11L ch06 p026's `Fig.6.29 Specifying the
        # angular position of a rigid body.` has lines of one word -- `angular`, `body.` -- no
        # "prose" by count, and cut at A2's equation box beside it they printed over the text)
        if (e.get("role") not in _TEXT_ROLES or e.get("role") == "figure_caption"
                or len(lines) < 2 or all(flags) or not any(flags)):
            out.append(e)
            continue
        groups = []
        for ln, f in zip(lines, flags):
            if groups and groups[-1][0] == f:
                groups[-1][1].append(ln)
            else:
                groups.append((f, [ln]))
        text, pieces, at = e.get("text") or "", [], 0
        for f, g in groups:
            piece = " ".join((ln.get("text") or "").strip() for ln in g).strip()
            # (by its words, whatever the spaces: a line's `volume of  22.4` is `volume of 22.4`
            # in the block's text, the find failed and PHY11L ch12 p011's `Heat required = ...`
            # stayed in the Answer's block -- the equation took only its last two lines and
            # printed squeezed into half its depth)
            m_ = (re.compile(r"\s+".join(re.escape(w) for w in piece.split())).search(text, at)
                  if piece else None)
            if not m_:
                pieces = None
                break
            pieces.append((f, g, m_.start(), m_.end(), text[m_.start():m_.end()]))
            at = m_.end()
        if not pieces:
            out.append(e)
            continue
        for f, g, a, z, piece in pieces:
            part = {**e, "text": piece, "runs": _slice_runs(e.get("runs"), a, z) or [],
                    "split_at_equation": f}
            _set_union_geometry(part, [{"bbox_pt": ln["bbox_pt"]} for ln in g], page)
            part["line_count"] = len(g)
            part["line_boxes_pt"] = list(g)
            out.append(part)
        changed = True
    page["elements_in_reading_order"] = out
    return changed


def _words(text):
    # (a MODIFIER LETTER is the layer's accent, never part of a word: PHY11O ch06 p002's vector
    # hats come as `ˆ` (U+02C6) glued to the next word -- `displacementˆ`, `theˆ` -- and Example
    # 6.1's lines no longer matched its words; they printed a second time beside the box)
    return re.findall(r"\w+", re.sub(r"[ʰ-˿]", " ", (text or "").lower()))


def _rescue_inline_math_pairs(blocks, els, pairs, claimed, matched_pdf, dropped, stats,
                              all_blocks=(), page=None):
    """Pair what the alignment missed around INLINE MATHS (physics, after `_align`).

    A sentence carrying `T = t/n` or `2π√(L/g)` reaches the layer with the fraction scattered,
    so the alignment left A2's `or 2.0000 as required. Similarly, in T = t/n ...` (PHY11L ch01
    p005) and `of significant figures. The value of π ...` (p006) unpaired, and their layer twins
    printed instead -- across both columns, glued to scraps like `= 2π , have a lare (infinite)
    number g`. (1) An unpaired agent block takes the unpaired layer block holding most of its
    words. (2) A short unpaired layer block whose words are nearly all in an agent block set
    right beside it is that block's scrap, and leaves the page."""
    done = {ai for ai, bj in pairs if ai is not None and bj is not None} | set(claimed)
    free = [j for j in range(len(els)) if j not in matched_pdf
            and not any(els[j] is d for d in dropped)]
    for ai, blk in enumerate(blocks):
        if ai in done or (blk.get("kind") or "").lower() not in ("paragraph", "list", "box"):
            continue
        aw = set(_words(blk.get("text")))
        if len(aw) < 4:
            continue
        best = max(((len(aw & set(_words(els[j].get("text")))) / len(aw), j) for j in free),
                   default=(0, None))
        if best[0] >= 0.6:
            _take_agent_block(els[best[1]], blk)
            matched_pdf.add(best[1])
            free.remove(best[1])
            stats["inline_math_rescued"] = stats.get("inline_math_rescued", 0) + 1
    # A layer block where A2 deferred an EQUATION (`needs_special`, pixel box at 200 dpi) is that
    # equation's own line, the place A2S's LaTeX lands: dropped as a scrap, p006's `= (±0.01/1.02)
    # × 100 %` had nowhere to go and the 9.89 g equation took over the sentence above it.
    # (`blocks` holds only blocks with text; a deferred equation has none, so `all_blocks`)
    special = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in all_blocks
               if b.get("needs_special") and len(b.get("bbox") or []) == 4]

    def in_special(bb):
        return bb and any(min(bb[2], s[2]) - max(bb[0], s[0]) > 0
                          and min(bb[3], s[3]) - max(bb[1], s[1]) > 0 for s in special)
    for j in list(free):
        e = els[j]
        ew = _words(e.get("text"))
        if (not 2 <= len(ew) <= 14 or e.get("role") == "section_heading"
                or in_special(e.get("bbox_pt"))):
            continue
        eb = e.get("bbox_pt")
        for k in matched_pdf:
            o = els[k]
            ob = o.get("bbox_pt")
            if not eb or not ob or o.get("text_source") != "a2-agent":
                continue
            # within a few lines (p004's scrap sits 34pt under its paragraph, past the line of
            # inline maths the layer printed between them); INSIDE the paragraph's own box a
            # broken word (`lar e` for `large`) is allowed for
            near = (min(eb[2], ob[2]) - max(eb[0], ob[0]) > 0
                    and max(eb[1] - ob[3], ob[1] - eb[3]) < 40)
            inside = (eb[0] >= ob[0] - 2 and eb[2] <= ob[2] + 2
                      and eb[1] >= ob[1] - 2 and eb[3] <= ob[3] + 2)
            ow = set(_words(o.get("text")))
            if near and sum(w in ow for w in ew) >= (0.6 if inside else 0.8) * len(ew):
                # ...and a scrap BELOW the paragraph is its lines: the paragraph's box takes it
                # in, unless something else is set between them. PHY11L ch13 p007's Answer (a)
                # prints five lines, three of them broken by inline fractions into scraps; they
                # left the page and the box kept the first two lines only, so the whole answer
                # was set in two lines' depth at a fraction of the type size.
                if not inside:
                    lo, hi = sorted([(ob[1], ob[3]), (eb[1], eb[3])])
                    between = any(
                        x is not e and x is not o and x.get("bbox_pt")
                        and not any(x is d for d in dropped)
                        and min(x["bbox_pt"][2], eb[2]) - max(x["bbox_pt"][0], eb[0]) > 0
                        and x["bbox_pt"][1] >= lo[1] - 1 and x["bbox_pt"][3] <= hi[0] + 1
                        for x in els)
                    if not between and page is not None:
                        _set_union_geometry(o, [dict(o), e], page)
                # ...and a scrap INSIDE it that is a printed row the paragraph's lines do not
                # hold keeps that row: PHY12L ch02 p017's `= 6 × 10–6` is Example 2.6's line of
                # its own, and dropped with its line the row matched `C m` alone -- `= 6 × 10⁻⁶`
                # ran on at the end of the line above
                else:
                    ol = o.get("line_boxes_pt") or []

                    def _held(lb):
                        return any(min(lb[2], q["bbox_pt"][2]) - max(lb[0], q["bbox_pt"][0]) > 0
                                   and min(lb[3], q["bbox_pt"][3]) - max(lb[1], q["bbox_pt"][1])
                                   >= 0.5 * (lb[3] - lb[1]) for q in ol if q.get("bbox_pt"))
                    new = [ln for ln in e.get("line_boxes_pt") or []
                           if ln.get("bbox_pt") and (ln.get("text") or "").strip()
                           and not _held(ln["bbox_pt"])]
                    if ol and new:
                        o["line_boxes_pt"] = sorted(ol + new, key=lambda ln: ln["bbox_pt"][3])
                dropped.append(e)
                matched_pdf.add(j)
                stats["inline_math_scraps"] = stats.get("inline_math_scraps", 0) + 1
                break


def _long_words(text):
    return [w for w in _words(text) if len(w) >= 3 and re.alpha(w)]


def _absorb_line_scraps(els, matched_pdf, dropped, stats, eq_boxes=()):
    """A few layer tokens left over BESIDE an agent paragraph's line are that line's (physics).

    An inline fraction breaks the layer's line: PHY11L ch01 p005's `... Similarly, in T = t/n,
    n is` left `t T = , n is` as a block of its own at the line's end. Unpaired, it stayed a
    paragraph, the build stitched it in front of the agent's (`t T = , n is n or 2.0000 as
    required ...`) and the two boxes printed over each other. A leftover of at most six tokens,
    all of them in the agent's text, set on one of its lines and touching it across, joins
    its box and leaves the page."""
    def toks(t):
        # (the agent's `P₂V₂ᵞ` is the layer's `P2V2`: compared raw, PHY11O ch12 p010's `γ or
        # P2V2` had a `2` the sentence did not, and printed a second time beside it)
        import unicodedata
        return re.findall(r"[A-Za-z]+|\d+", unicodedata.normalize("NFKC", t or ""))
    hosts = [e for j, e in enumerate(els) if j in matched_pdf and e.get("bbox_pt")
             and e.get("role") in ("paragraph", "list")
             and not any(e is d for d in dropped)]
    for j, e in enumerate(els):
        if (j in matched_pdf or e.get("role") not in ("paragraph", "list") or not e.get("bbox_pt")
                or any(e is d for d in dropped)):
            continue
        st = toks(e.get("text"))
        # never an equation's own layer block: the transcription joins to it
        if not st or len(st) > 6 or _in_equation(
                e["bbox_pt"], [[q[0] - 40, q[1] - 8, q[2] + 40, q[3] + 8] for q in eq_boxes]):
            continue
        sb = e["bbox_pt"]
        for h in hosts:
            ht = set(toks(h.get("text")))
            if not all(t in ht for t in st):
                continue
            # ...beside a PROSE line: PHY11L ch12 p006's `PV = constant` stood beside `(12.6)`,
            # a line of the paragraph under it, and was taken from its equation
            near = [ln["bbox_pt"] for ln in h.get("line_boxes_pt") or [] if ln.get("bbox_pt")
                    and re.search(r"[A-Za-z]{4,}", ln.get("text") or "")
                    and min(ln["bbox_pt"][3], sb[3]) - max(ln["bbox_pt"][1], sb[1])
                    >= 0.4 * min(sb[3] - sb[1], ln["bbox_pt"][3] - ln["bbox_pt"][1])
                    and max(sb[0] - ln["bbox_pt"][2], ln["bbox_pt"][0] - sb[2]) < 15]
            if not near:
                continue
            hb = h["bbox_pt"]
            h["bbox_pt"] = [min(hb[0], sb[0]), min(hb[1], sb[1]), max(hb[2], sb[2]), max(hb[3], sb[3])]
            for k_ in ("bbox", "bbox_sheet"):
                if h.get(k_) and e.get(k_):
                    a_, b_ = h[k_], e[k_]
                    h[k_] = [min(a_[0], b_[0]), min(a_[1], b_[1]), max(a_[2], b_[2]), max(a_[3], b_[3])]
            matched_pdf.add(j)
            dropped.append(e)
            stats["line_scraps_absorbed"] = stats.get("line_scraps_absorbed", 0) + 1
            break


def _rescue_line_runs(blocks, els, matched_pdf, dropped, stats, page, all_blocks=()):
    """An agent block still unpaired takes the RUN OF LAYER LINES that prints it (physics).

    Inline hats and scripts break the layer's paragraphs into one block per printed line:
    PHY11L ch06 p012 came through as `Note that the magnitude of ˆi × ˆj is sin900`, `or 1,
    since ˆi and ˆj both have unit`, ... -- each line far too short to resemble A2's whole
    paragraph, so nothing paired, A2's text was lost and the layer's lines were later dropped
    as leftovers: the page printed without `From this follow the results`, most of the
    `Note that ...` paragraph, `Note if î, ĵ, k̂ occur cyclically ...` and Example 6.4.

    The run is consecutive free lines (in reading order, in one column) whose words are nearly
    all the block's words, around the line that matches best; it must cover at least half the
    block's words. The first line hosts the block, at the run's union box; the rest leave the
    page. A line the layer filed as a running head at the top of the column (`From this follow
    the results`, set where a page's first line sits) is a candidate too."""
    order = page["elements_in_reading_order"]
    taken_n = {e.get("a2_block_n") for e in order if e.get("text_source") == "a2-agent"}
    idx = {id(e): j for j, e in enumerate(els)}
    # Only body lines: a caption's or heading's line is never a paragraph's (p011's run reached
    # down into Figure 6.15's caption and cut it to its last line).
    cands = [e for e in order
             if not any(e is d for d in dropped)
             and ((id(e) in idx and idx[id(e)] not in matched_pdf
                   and e.get("role") in ("paragraph", "list", "side_note")
                   and e.get("a2_block_n") is None)
                  or (e.get("role") == "running_header" and (e.get("text") or "").strip()))
             and e.get("bbox_pt") and (e.get("text") or "").strip()]
    # ...nor a line INSIDE A TABLE A2 deferred (as for absorption): PHY11O ch02 p010's column
    # heads `Clock 1  Clock 2` share `clock` with Example 2.6's `... the standard clock, ...`,
    # joined it, and the paragraph lost its book line ends while the table lost its header
    tbl_boxes = [[v * 72.0 / 200.0 for v in b["bbox"]] for b in all_blocks
                 if b.get("needs_special") and (b.get("kind") or "") == "table"
                 and len(b.get("bbox") or []) == 4]
    if tbl_boxes:
        cands = [e for e in cands if not _in_equation(e["bbox_pt"], tbl_boxes, 0.5)]
    # ...and a block already printed is not printed twice: a follower joined onto its
    # neighbour's element (p011's list `(i) magnitude of c ...`, joined under `A vector product
    # of two vectors a and b is a vector c such that`) carries no `a2_block_n` of its own.
    placed = " ".join(_norm(e.get("text")) for e in order if e.get("text_source") == "a2-agent")
    for blk in blocks:
        kind = (blk.get("kind") or "").lower()
        if blk.get("n") in taken_n or kind not in ("paragraph", "list", "box", "heading",
                                                   "question"):
            continue
        if _norm(blk.get("text"))[:60] and _norm(blk.get("text"))[:60] in placed:
            continue
        bw = set(_long_words(blk.get("text")))
        if not bw:
            continue

        def inside(e):
            ew = _long_words(e.get("text"))
            return (sum(w in bw for w in ew) / len(ew)) if ew else 0.0
        seeds = [(inside(e), len(_long_words(e.get("text"))), k) for k, e in enumerate(cands)]
        seeds = [s for s in seeds if s[0] >= 0.8 and (s[1] >= 2 or len(bw) == 1)]
        if not seeds:
            continue
        _, _, k0 = max(seeds)
        sb = cands[k0]["bbox_pt"]

        def same_col(e):
            b = e["bbox_pt"]
            return min(b[2], sb[2]) - max(b[0], sb[0]) > 0.3 * min(b[2] - b[0], sb[2] - sb[0])
        run = [k0]
        for step in (-1, 1):
            k, prev = k0 + step, cands[k0]["bbox_pt"]
            # consecutive lines: no more than a blank line between them
            while (0 <= k < len(cands) and same_col(cands[k]) and inside(cands[k]) >= 0.7
                   and max(cands[k]["bbox_pt"][1] - prev[3], prev[1] - cands[k]["bbox_pt"][3])
                   < 18):
                prev = cands[k]["bbox_pt"]
                run.append(k)
                k += step
        run.sort()
        members = [cands[k] for k in run]
        got = {w for e in members for w in _long_words(e.get("text"))} & bw
        # ...or the run IS the block's opening (25+ letters): PHY11L ch07 p007's `This is clearly
        # less than the value of g on the` is all the layer kept of a paragraph whose formula
        # (`g = GM_E/(R_E + h)^2 ...`) A2 typed, too few of its words -- and it was lost
        lead_ = _norm(" ".join(m.get("text") or "" for m in members))
        if len(got) < 0.5 * len(bw) and not (len(lead_) >= 25
                                             and _norm(blk.get("text")).startswith(lead_[:25])):
            continue
        host = members[0]
        if host.get("role") == "running_header":
            host["role"] = _A2_KIND_TO_ROLE.get(kind, "paragraph")
        runs = []
        for m in members:
            rs = m.get("runs") or []
            if runs and rs:
                runs.append(dict(runs[-1], t=" ", b=False, i=False, sc=False, script=None))
            runs += rs
        _take_agent_block(host, blk)
        _set_union_geometry(host, members, page)
        _take_runs(host, {**host, "runs": runs})
        for m in members:
            if id(m) in idx:
                matched_pdf.add(idx[id(m)])
        dropped += members[1:]
        cands = [e for k, e in enumerate(cands) if k not in run]
        stats["line_runs_rescued"] = stats.get("line_runs_rescued", 0) + 1
    # AN AGENT BLOCK'S BOX TAKES THE LINES BESIDE IT THAT PRINT ITS OWN WORDS. A follower joined
    # onto its neighbour (p011's list under `... is a vector c such that`) keeps the neighbour's
    # one-line box, and the list's other lines stayed on the page as layer text -- printed twice.
    # A free line directly above or below an agent element, in its column, whose words are
    # nearly all that element's words, is part of it.
    cands = [e for e in cands if e.get("role") != "running_header"]
    # A FREE BLOCK OF OTHER BLOCKS' ROW ENDS. PHY12O ch13 p006's layer set `8 O nucleus to be
    # 15.99053 u.` (the end of one paragraph's last row) and `8 O nucleus is less than the total`
    # (the end of the next one's first row) as one block -- each cut off its row by a nuclide's
    # lowered number. Whole, it went to the lower paragraph, whose box then opened a row early
    # over the upper one's last line. A block whose every line ends a row of a different agent
    # block that holds that line's words is shared out line by line.
    hosts_ = [e for e in order if e.get("text_source") == "a2-agent" and e.get("bbox_pt")
              and e.get("role") in ("paragraph", "list", "box", "side_note")
              and not any(e is d for d in dropped)]

    def _row_owner(ln):
        b, ew = ln.get("bbox_pt"), _long_words(ln.get("text"))
        if not b or not ew:
            return None
        for h in hosts_:
            hw = set(_long_words(h.get("text")))
            if sum(w in hw for w in ew) < 0.85 * len(ew):
                continue
            for hl in h.get("line_boxes_pt") or []:
                lb = hl.get("bbox_pt")
                if (lb and min(b[3], lb[3]) - max(b[1], lb[1]) >= 0.5 * min(b[3] - b[1], lb[3] - lb[1])
                        and -8 <= b[0] - lb[2] <= 12):
                    return h
        return None
    for e in list(cands):
        lines = [ln for ln in e.get("line_boxes_pt") or [] if ln.get("bbox_pt")]
        if len(lines) < 2:
            continue
        owners = [_row_owner(ln) for ln in lines]
        if any(o is None for o in owners) or len({id(o) for o in owners}) < 2:
            continue
        for o, ln in zip(owners, lines):
            _set_union_geometry(o, [o, {"bbox_pt": ln["bbox_pt"], "line_boxes_pt": [ln],
                                        "line_count": 1}], page)
        if id(e) in idx:
            matched_pdf.add(idx[id(e)])
        dropped.append(e)
        cands.remove(e)
        stats["row_ends_shared"] = stats.get("row_ends_shared", 0) + 1
    for host in [e for e in order if e.get("text_source") == "a2-agent" and e.get("bbox_pt")
                 and e.get("role") in ("paragraph", "list", "box", "side_note")
                 and not any(e is d for d in dropped)]:
        hw = set(_long_words(host.get("text")))
        if len(hw) < 4:
            continue
        hb = host["bbox_pt"]
        members = [host]
        hlines = [ln["bbox_pt"] for ln in host.get("line_boxes_pt") or [] if ln.get("bbox_pt")]

        # ...or the END OF ONE OF ITS ROWS: PHY12O ch13 p006's `8 O nucleus` is the rest of
        # `Therefore the expected mass of 16` (the nuclide's lowered 8 put it on a line of its
        # own). Right of that block's narrow column, it went to the wide paragraph under it,
        # whose box then opened a row early and printed over the line.
        def row_end(b):
            return any(min(b[3], lb[3]) - max(b[1], lb[1]) >= 0.5 * min(b[3] - b[1], lb[3] - lb[1])
                       and -8 <= b[0] - lb[2] <= 12 for lb in hlines)

        # ...never ACROSS another agent block: PHY12O ch01 p031's `= 2 q a E sinθ` (the last row
        # of the torque's formula) holds `sinθ`, a word of `The magnitude of p × E is also p E
        # sinθ ...`, and was taken over `Its direction is normal to the plane ...` between them
        def across(b):
            lo, hi = (b[3], host["bbox_pt"][1]) if b[3] <= host["bbox_pt"][1] else (host["bbox_pt"][3], b[1])
            return any(o is not host and o.get("text_source") == "a2-agent" and o.get("bbox_pt")
                       and o["bbox_pt"][1] >= lo - 2 and o["bbox_pt"][3] <= hi + 2
                       and min(o["bbox_pt"][2], b[2]) - max(o["bbox_pt"][0], b[0]) > 0
                       for o in order)
        grew = True
        while grew:
            grew = False
            for e in list(cands):
                b, ew = e["bbox_pt"], _long_words(e.get("text"))
                # (never a line with VALUES the host does not print: PHY11L ch10 p023's table row
                # `Normal melting point 1.797 × 105 Pa ... of sulphur` shares exercise 10.5(a)'s
                # words, was joined to it, and the table printed without its last row)
                if any(v not in (host.get("text") or "")
                       for v in re.findall(r"\d+\.\d+", e.get("text") or "")):
                    continue
                if (not ew or sum(w in hw for w in ew) < 0.85 * len(ew)
                        or (min(b[2], hb[2]) - max(b[0], hb[0]) < 0.5 * min(b[2] - b[0], hb[2] - hb[0])
                            and not row_end(b))
                        or max(b[1] - hb[3], hb[1] - b[3]) >= 30
                        or across(b)):
                    continue
                members.append(e)
                cands.remove(e)
                hb = [min(hb[0], b[0]), min(hb[1], b[1]), max(hb[2], b[2]), max(hb[3], b[3])]
                grew = True
        if len(members) > 1:
            _set_union_geometry(host, members, page)
            for m in members[1:]:
                if id(m) in idx:
                    matched_pdf.add(idx[id(m)])
            dropped += members[1:]
            stats["lines_joined_to_agent"] = stats.get("lines_joined_to_agent", 0) + len(members) - 1


def _column_continuation_cut(host, member, agent_text, between=False):
    """Where in the agent's text `member` -- an absorbed layer block in ANOTHER column -- begins,
    or None. Another column: the two boxes barely overlap across. The cut is found by the
    member's own opening words (layer text), so the agent's words are divided exactly where the
    printed column breaks."""
    hb, mb = host.get("bbox_pt"), member.get("bbox_pt")
    if not hb or not mb:
        return None
    # (words set sideways in the margin are no column of it: PHY12LH ch06 p017's `प्रत्यावर्ती धारा
    # जनित्र का प्रभावी सजीव चित्रण` took the paragraph's last sentences)
    if re.ACTIVE and bool(host.get("rotated")) != bool(member.get("rotated")):
        return None
    overlap = min(hb[2], mb[2]) - max(hb[0], mb[0])
    # (...or the same column far below, with something set between: PHY11L ch04 p003's
    # paragraph resumes 250pt down, under a boxed feature; one union box would cover the box)
    # (only for a piece claimed from afar, `_claim_absorbed`'s last pass: applied to every piece,
    # 40pt or 100pt, it cut PHY11O ch02 p008's two-column list and exercise 5.1's parts from
    # their own lines, and they printed twice)
    far = (member.get("_distant") or between) and (mb[1] - hb[3] > 40 or hb[1] - mb[3] > 40)
    if overlap > 0.3 * min(hb[2] - hb[0], mb[2] - mb[0]) and not far:
        return None
    # (two pieces ON ONE BASELINE are one printed line, not two columns -- a column runs on from
    # one column's FOOT to the next one's head: PHY11O ch15's 15.4 prints `Use the formula
    # v = √(γP/ρ) to explain why the speed of sound in air` as one line, the layer cut it at the
    # root, and taken as the right column's piece, `to explain ... (c) increases with humidity.`
    # went into that one line's box)
    if not far and abs(mb[1] - hb[1]) < 8 and abs(hb[3] - mb[3]) < 2:
        return None
    words = re.findall(r"[A-Za-z0-9]+", member.get("text") or "")[:6]
    if len(words) >= 3:
        pat = r"\b" + r"\W+".join(re.escape(w) for w in words)
        m = re.search(pat, agent_text)
        if m and m.start() >= 20:
            # (from the item's opening bracket: matched on its words, PHY11L ch02 p004's `(c)
            # An object ...` was cut after the `(`, and item (b) ended `acceleration. (`)
            pos = m.start()
            while pos > 0 and agent_text[pos - 1] in "([{":
                pos -= 1
            # (...and from its BULLET: PHY11O ch02 p013's fifth rule `• The trailing zero(s)
            # ...` opens the right column; cut at its words, the left column's piece ended in a
            # bare `•`, printed as an empty item `• •` under `see the next observation.`)
            b_ = re.search(r"[•·▪●]\s*$", agent_text[:pos])
            if b_ and b_.start() >= 20:
                pos = b_.start()
            return pos
    # A PIECE THAT OPENS ON NUMBERS AND SYMBOLS: PHY11O ch02 p007's right column begins
    # `± 1 × 10–15, i.e. 1 part in 1015. This implies ...` where A2 wrote `10⁻¹⁵`, so the
    # opening tokens never matched and the piece was unioned into the left column's paragraph,
    # drawn across the page. Anchor on its first real words, then step back over as many
    # tokens as the piece prints before them.
    mt = (member.get("text") or "").split()
    k0 = next((k for k, t in enumerate(mt) if re.fullmatch(r"[A-Za-z]{3,}[.,;:]?", t)), None)
    if k0 is None:
        return None
    alpha = [re.sub(r"\W", "", t) for t in mt[k0:] if re.fullmatch(r"[A-Za-z]{2,}[.,;:]?", t)][:4]
    if len(alpha) < 3:
        return None
    m = re.search(r"\b" + r"\W+(?:\S+\W+){0,2}?".join(re.escape(w) for w in alpha), agent_text)
    if not m:
        return None
    pos = m.start()
    for _ in range(k0):
        back = agent_text.rfind(" ", 0, pos - 1)
        if back < 0:
            return None
        pos = back + 1
    return pos if pos >= 20 else None


def _set_union_geometry(el, members, page):
    """The box of several measured layer blocks merged into one element: their union."""
    boxes = [m["bbox_pt"] for m in members]
    # a scrap from the OTHER column is not the block's extent: PHY11O ch08 p008's right-column
    # paragraph took the `E` of the left column's `M_E = (4π/3) R_E³ ρ` (x 277), and its box,
    # 300pt wide from there, was drawn over the left column's prose
    mid = page["page_width_pt"] / 2
    big = [b for b in boxes if b[2] - b[0] >= 20]
    if big and (all((b[0] + b[2]) / 2 > mid for b in big) or all((b[0] + b[2]) / 2 < mid for b in big)):
        right = (big[0][0] + big[0][2]) / 2 > mid
        boxes = [b for b in boxes if b[2] - b[0] >= 20 or ((b[0] + b[2]) / 2 > mid) == right]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    pw, ph = page["page_width_pt"], page["page_height_pt"]
    sw, sh = page["sheet_pt"]
    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
    el["bbox_pt"] = [x0, y0, x1, y1]
    el["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
    el["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                        round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
    el["line_count"] = sum(m.get("line_count") or 0 for m in members) or el.get("line_count")
    # THE LINES GO IN PRINTED READING ORDER, WHICH IN A TWO-COLUMN BOOK IS NOT TOP-TO-BOTTOM.
    #
    # Sorted by y alone, a paragraph running from the foot of the left column into the head of
    # the right comes back with the two columns INTERLEAVED -- the right column's first line
    # (high on the page) sorts above the left column's last. `_line_geom` then cannot match the
    # agent's text against the rows, returns nothing, and the paragraph falls back to being
    # placed as one block at its union bbox, whose top is the RIGHT column's top. Measured on
    # PHY11L ch01 p003: "As discussed above, every measurement involves errors..." was painted
    # from y 303 down the LEFT column, straight over "Note that when mole is used...".
    #
    # Ordering column by column (each column top to bottom) is the order the book prints and the
    # order the agent transcribed, so the rows line up with the text and every line is placed at
    # its own measured box. A one-column page has a single column here and is unaffected.
    mid = page["page_width_pt"] / 2.0
    def _col(ln):
        b = ln["bbox_pt"]
        return 0 if (b[0] + b[2]) / 2.0 < mid else 1
    all_lines = [ln for m in members for ln in (m.get("line_boxes_pt") or [])]
    # (only a block REALLY set in two columns: no line of it crosses the page's middle. Class 12
    # Physics is one column, and a row cut by an inline formula -- PHY12L ch07 p013's `Z =` and
    # `= R` either side of the middle -- was split into "columns", its pieces sorted apart and
    # printed over the line; merged 2026-11-24 from the Class 11 two-column fix)
    # (...and has a full COLUMN LINE on each side -- a quarter of the page wide or more: the short
    # pieces of PHY12L ch09 p022's `tan θi = h'/-v = ...` lie either side of the middle too)
    def _long(c):
        return any(_col(ln) == c and ln["bbox_pt"][2] - ln["bbox_pt"][0] >= 0.25 * page["page_width_pt"]
                   for ln in all_lines)
    two_col = (len({_col(ln) for ln in all_lines}) > 1 and _long(0) and _long(1) and not any(
        ln["bbox_pt"][0] < mid - 10 and ln["bbox_pt"][2] > mid + 10 for ln in all_lines))
    if two_col:
        el["line_boxes_pt"] = sorted(all_lines, key=lambda ln: (_col(ln), ln["bbox_pt"][3],
                                                                ln["bbox_pt"][0]))
    else:
        el["line_boxes_pt"] = sorted(all_lines, key=lambda ln: ln["bbox_pt"][3])
    # ...and SAY SO, because `_print_rows` re-sorts by y and would undo this. It also groups
    # lines into printed rows by vertical overlap, which across a column break would fuse the
    # left column's line with whatever the right column prints level with it. Only a block that
    # really does straddle the columns is marked.
    if two_col:
        el["multi_column_block"] = True
    # PRINTED ROWS, not layer lines: the layer cuts a row at every inline fraction into the
    # fraction's numerator, denominator and the words beside it, each its own "line". Summed,
    # PHY12O ch07 p030's Summary items 1-2 (8 printed rows) counted 20 lines, and the renderer
    # set them at 20 to the box -- crushed into its top half, over one another.
    rows = []
    for ln in sorted((ln["bbox_pt"] for ln in el["line_boxes_pt"]), key=lambda b: b[1]):
        h = ln[3] - ln[1]
        if rows and min(rows[-1][1], ln[3]) - max(rows[-1][0], ln[1]) >= 0.4 * min(
                h, rows[-1][1] - rows[-1][0]):
            rows[-1] = [min(rows[-1][0], ln[1]), max(rows[-1][1], ln[3])]
        else:
            rows.append([ln[1], ln[3]])
    if rows and all(m.get("line_boxes_pt") for m in members) and len(rows) < el["line_count"]:
        el["line_count"] = len(rows)


def _claim_followers(pairs, blocks, els, absorbed=None):
    """{layer index: [agent indices]} -- agent blocks the alignment left unmatched that sit
    INSIDE the layer block their predecessor matched.

    PyMuPDF can hand back several printed paragraphs as one block while A2 reads them apart.
    The alignment pairs the first paragraph with the block and leaves the rest unmatched, and an
    unmatched agent block used to be dropped -- losing text that was in both sources. A block is
    claimed only when its opening words are found in the layer block's own text, so a block the
    agent saw and the layer did not is still reported unmatched.
    """
    followers, host, nxt = {}, None, None
    for ai, bj in pairs:
        if ai is not None and bj is not None:
            host, nxt = bj, ai + 1
            followers[bj] = []
            continue
        if ai is None or host is None or ai != nxt:
            host = None
            continue
        probe = _norm(blocks[ai].get("text"))[:25]
        # (compared without spaces: the agent's `W₁` normalises to `w 1`, the layer's `W1` to
        # `w1`, and PHY11O ch07 p022's `Note W₁ and W act vertically down ...` was dropped)
        # (...and with Greek as the Symbol font's Latin on both sides: the layer decodes PHY12L
        # ch03 p023's `when r increases` to `when ρ increases`, A2 kept `r`, and the summary's
        # `An example of (a) ...` and item 11 were never claimed -- lost from every output)
        if probe and (probe.replace(" ", "") in _norm(els[host].get("text")).replace(" ", "")
                      or _norm((blocks[ai].get("text") or "").translate(_SYMBOL_LATIN))[:25].replace(" ", "")
                      in _norm((els[host].get("text") or "").translate(_SYMBOL_LATIN)).replace(" ", "")):
            followers[host].append(ai)
            nxt = ai + 1
        else:
            host = None
    # A FIGURE BETWEEN THE TWO PARAGRAPHS breaks the chain above. On BIO12L ch03 p004 the layer
    # holds `In barrier methods ...` and `Another effective and popular method ... (IUDs)` as one
    # block, while A2 reads them as blocks 6 and 9 with Figure 3.2 and its caption (7, 8) in
    # between. The caption matched its own element, so the IUD paragraph -- the page's last,
    # running on to p005 -- was dropped from every output. A paragraph still unclaimed goes to the
    # nearest EARLIER matched layer block whose text holds its opening words.
    taken = {a for tail in followers.values() for a in tail}
    matched = [(ai, bj) for ai, bj in pairs if ai is not None and bj is not None]
    #
    # AND THE HOST MAY HAVE SWALLOWED THE ELEMENT THE BLOCK'S TEXT IS IN.
    #
    # Measured on PHY11L ch01 p011, which prints exercises 1.3-1.13. The text layer returns them
    # as four ragged blocks that do not line up with the questions at all, so the alignment
    # matched 1.3, 1.8 and 1.11 and left the other eight unmatched. Two things then lost them:
    # an unmatched LAYER element between two unmatched agent blocks resets `host` above, which
    # dropped 1.6 and 1.7; and 1.8's element ABSORBED the layer elements holding 1.9 and 1.10,
    # so the agent's text for 1.8 replaced them and 1.9 and 1.10 were dropped with nowhere left
    # to match. Six of eleven exercises left the chapter -- question 1.9 disappeared entirely
    # and the top half of the printed page came out blank.
    #
    # A block is still claimed only when its opening words are found in the host's own text OR
    # in an element absorbed into that host, so a block the agent saw and the layer never had is
    # still reported unmatched. `question` is admitted here because an exercise IS a question
    # block; excluding the kind is what left the rescue unable to help the one page that needed
    # it most.
    pools = {}
    for _a, _h in matched:
        pool = _norm(els[_h].get("text"))
        for _k in (absorbed or {}).get(_h, []):
            pool += " " + _norm(els[_k].get("text"))
        pools[_h] = pool
    for ai, bj in pairs:
        if ai is None or bj is not None or ai in taken:
            continue
        if (blocks[ai].get("kind") or "paragraph").lower() not in (
                "paragraph", "list", "box", "question"):
            continue
        probe = _norm(blocks[ai].get("text"))[:25]
        # (a probe of a few letters is found anywhere: PHY12O ch07 p030's `and` -- the word
        # between two displayed equations of the Summary -- was claimed by the page's opening
        # paragraph, which then gave it its last printed line `and utility poles ...`)
        if len(probe.replace(" ", "")) < 10:
            continue
        hosts = [h for a, h in matched if a < ai and probe
                 and probe.replace(" ", "") in _norm(els[h].get("text")).replace(" ", "")]
        if hosts:
            followers.setdefault(hosts[-1], []).append(ai)
            followers[hosts[-1]].sort()
            taken.add(ai)
    return {bj: tail for bj, tail in followers.items() if tail}


def _split_points(src, parts):
    """The index of the measured line each part starts on, or None if any start is not found."""
    lines = src.get("line_boxes_pt") or []
    if len(lines) < len(parts):
        return None
    # ONE PRINTED ROW, read left to right. The layer can list a row's pieces out of order:
    # PHY11L ch07 p017 gives `A rocket is fired ...` and then its bold number `7.17` as two
    # lines on one baseline, so `7.17 A rocket` was never found and four exercises were lost.
    # A part starts at the first line of its row; a row's lines are consecutive in the list.
    rows = []
    for k, ln in enumerate(lines):
        if rows and abs(ln["bbox_pt"][3] - lines[rows[-1][0]]["bbox_pt"][3]) < 1.0:
            rows[-1].append(k)
        else:
            rows.append([k])
    norms = [_norm(" ".join(lines[k]["text"] for k in sorted(r, key=lambda k: lines[k]["bbox_pt"][0])))
             for r in rows]
    norms_l = [_norm(" ".join(lines[k]["text"] for k in sorted(r, key=lambda k: lines[k]["bbox_pt"][0]))
                     .translate(_SYMBOL_LATIN)) for r in rows]
    starts = [0]
    for blk in parts[1:]:
        probe = _norm(blk.get("text"))[:25]
        at = next(i for i, r in enumerate(rows) if starts[-1] in r)
        # (without spaces: the agent's `W₁` is `w 1`, the layer's `W1` is `w1` -- PHY11O ch07
        # p022's `Note W₁ and W act ...` found no line, and the two paragraphs kept one box)
        flat = probe.replace(" ", "")
        # (...and with Greek as the Symbol font's Latin on both sides: PHY12L ch03 p023's
        # `An example of (a) is when r increases` is `... when ρ increases` in the layer)
        flat_l = _norm((blk.get("text") or "").translate(_SYMBOL_LATIN))[:25].replace(" ", "")
        hit = next((i for i in range(at + 1, len(rows))
                    if flat and ("".join(norms[i:i + 3]).replace(" ", "").startswith(flat)
                                 or "".join(norms_l[i:i + 3]).replace(" ", "").startswith(flat_l))),
                   None)
        if hit is None:
            return None
        starts.append(rows[hit][0])
    return starts


def _set_part_geometry(el, src, lines, page):
    """Give one part of a split block the box of its own measured lines.

    The x-extent stays the block's, which is measured; the y-extent is the part's own lines.
    `bbox_sheet` uses the chapter offset exactly as `extract_page_layout._apply_chapter_offset`.
    """
    x0, x1 = src["bbox_pt"][0], src["bbox_pt"][2]
    # ...unless EVERY line of the part starts in from the block's edge: a sub-item set under its
    # item -- PHY11L ch07 p013's Summary `(a) All planets ...` / `(b) The radius vector ...`
    # (x 0.179) cut from the block that opens `3. Kepler's laws ...` (x 0.156) -- kept the
    # item number's margin and printed level with `3.`
    lx = min(ln["bbox_pt"][0] for ln in lines)
    if lx >= x0 + 4:
        x0 = lx
    y0 = min(ln["bbox_pt"][1] for ln in lines)
    y1 = max(ln["bbox_pt"][3] for ln in lines)
    pw, ph = page["page_width_pt"], page["page_height_pt"]
    sw, sh = page["sheet_pt"]
    dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
    el["bbox_pt"] = [x0, y0, x1, y1]
    el["bbox"] = [round(x0 / pw, 4), round(y0 / ph, 4), round(x1 / pw, 4), round(y1 / ph, 4)]
    el["bbox_sheet"] = [round((x0 + dx) / sw, 4), round((y0 + dy) / sh, 4),
                        round((x1 + dx) / sw, 4), round((y1 + dy) / sh, 4)]
    el["line_count"] = len({round(ln["bbox_pt"][3], 1) for ln in lines})
    el["line_boxes_pt"] = lines


_PAGE_LAYER = [""]
_SYM_BACK = str.maketrans("ρΔΣΦΩΘΛΠΨΓΞαβγδεζηθικλμνξπστυφχψω′→∠",
                          "rDSFWQLPYGXabgdezhqiklmnxpstufcyw¢®Ð")


def _restore_symbol_words(text, layer):
    """A2's word that is the layer's Symbol-font word read as Latin, put back as printed.

    The page read copies the text layer's Symbol slots as letters -- PHY12L ch01 p029's `charge
    density r`, `volume element DV is rDV`, `let DV®0` for ρ, ΔV, ρΔV, ΔV→0 -- and the layer
    (decoded in `extract_page_layout._decode_symbol_spans`) holds them as printed. A word of
    A2's that differs from a word of the layer's only by that encoding takes the layer's."""
    if not layer or not re.search(r"[ρΔΣΦΩΘΛΠΨΓΞα-ω′→∠]", layer):
        return text
    swap = {}
    for w in re.findall(r"\S+", layer):
        if re.search(r"[ρΔΣΦΩΘΛΠΨΓΞα-ω′→∠]", w):
            k = w.translate(_SYM_BACK)
            if k != w and re.search(r"[A-Za-z¢®Ð]", k):
                swap[k] = w
    # (never a word the layer itself prints in Latin: a page with both `f` and `φ` keeps `f`)
    latin = set(re.findall(r"\S+", layer))
    swap = {k: v for k, v in swap.items() if k not in latin}
    if not swap:
        return text
    return re.sub(r"\S+", lambda m: swap.get(m.group(0), m.group(0)), text)


def _fix_loose_hats(text):
    """A unit vector the layer split -- the hat `ˆ` (U+02C6) loose before its letter, its
    subscript cut off beside it -- as the book prints it, a hatted bold letter.

    PHY12L ch01's reads copy the layer: `where 21 ˆr is a unit vector` (r̂₂₁, p038), `1P ˆr`
    (r̂₁P, p016), `F21 is along ˆr 21,` (p008), `ˆr¢` / `ˆ′r` (r̂′, p029), `DS ˆn`, `ˆp`, `200 ˆi`.
    Only the loose hat is touched; a word without one is left as it is."""
    if "ˆ" not in (text or ""):
        return text

    def hat(letter, sub="", prime=False):
        s = r"\hat{\mathbf{%s}}" % letter
        if prime:
            s += "'"
        if sub:
            s += "_{%s}" % sub
        return "$" + s + "$"
    # subscript BEFORE the hat: `21 ˆr`, `1P ˆr`
    text = re.sub(r"(?<![\w.])(\d[0-9A-Z]?|[0-9][A-Z]) ˆ([a-z])(?![a-z])",
                  lambda m: hat(m.group(2), m.group(1)), text)
    # subscript AFTER: `ˆr 21,`
    text = re.sub(r"ˆ([a-z]) (\d{1,2})(?=[\s,.;:)])", lambda m: hat(m.group(1), m.group(2)), text)
    # primed: `ˆr¢`, `ˆr′`, `ˆ′r`
    text = re.sub(r"ˆ([a-z])[¢′]|ˆ[¢′]([a-z])",
                  lambda m: hat(m.group(1) or m.group(2), prime=True), text)
    # `ˆ = r` -- the hat set before the sign, its letter after (p014's `r̂ = r/r`)
    text = re.sub(r"ˆ\s*=\s*([a-z])\b", lambda m: hat(m.group(1)) + " =", text)
    # plain: `ˆn`, `ˆp`, `ˆi`
    text = re.sub(r"ˆ\s?([a-z])(?![a-z])", lambda m: hat(m.group(1)), text)
    return text


def _take_agent_block(el, blk):
    """Put one A2 block's text onto one measured element, in place."""
    text = (blk.get("text") or "").strip()
    # (what A2 read it as -- a `box` is a panel, never the paragraph the next page continues)
    if blk.get("kind") and not el.get("a2_kind"):
        el["a2_kind"] = str(blk["kind"]).lower()
    # DO NOT FLATTEN THE AGENT'S NEWLINES.
    #
    # A2 returns a numbered list as ONE block whose items are separated by `\n` --
    # `1. Why are living organisms classified?\n2. Why are the classification systems
    # changing...`. Collapsing all whitespace threw that structure away, and the
    # exercises then had to be re-split by guessing sentence boundaries, which gets 7
    # of 10 right because question 9 contains `(i) Phylum (ii) Class ...` sub-parts.
    # The agent already knew where the questions start; the join was deleting the
    # answer and then trying to reconstruct it.
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text).strip()
    # A QUESTION NUMBER ALONE ON ITS LINE opens the part under it, as the book prints them:
    # PHY12L ch09 p030 reads `9.14\n(a) A giant refracting telescope ...` (and 9.17 alike) for
    # the printed `9.14 (a) A giant ...`; on its own line the number was no question head, the
    # page held eight boxes for six questions, and every exercise flowed over the others
    text = re.sub(r"(?m)^(\d{1,2}\.\d{1,2}) ?\n(?=\(\s?(?:[a-z]|[ivx]{1,4})\s?\))", r"\1 ", text)
    # ...or the text under it: PHY12L ch11 p016 reads every exercise `11.2\nThe work function
    # ...` and its Points to Ponder `1.\nFree electrons ...` -- only the first number opened a
    # question, and the page's 11.3-11.11 and points 2-6 ran on as one block
    text = re.sub(r"(?m)^(\d{1,2}\.\d{1,2}|\d{1,2}\.) ?\n(?=[A-Z‘“(])", r"\1 ", text)
    # ...and a BULLET alone on its line opens its item: PHY12L ch11 p009's items are the Symbol
    # font's bullet (0xB7, which comes through as `·`), and A2 wrote `·\nAccording to ...` --
    # printed as a small dot with the item's lines not hung under its text
    text = re.sub(r"(?m)^[·•]\s*\n(?=\S)", "• ", text)
    # A SCRIPT WRITTEN OUT: `L_{z}` / `i^{th}` in an adjudicated read. Unicode has no
    # subscript z, so PHY11L ch06 p031's `L = Lz + L⊥` was adjudicated as `L_z`, and the page
    # printed the underscore. The markup leaves the text; the characters become a script run.
    text, forced = strip_script_markup(text)
    text = _restore_symbol_words(text, (el.get("text") or "") + " " + _PAGE_LAYER[0])
    text = _fix_loose_hats(text)
    el["text"] = text
    # kept as (text before it, its characters, script): later passes trim and split the text and
    # rebuild the runs (`_take_runs`), so offsets do not survive -- each is found again there
    if forced:
        el["_forced_ctx"] = [(text[max(0, a - 12):a], text[a:z], s) for a, z, s in forced]
    else:
        el.pop("_forced_ctx", None)
    el.pop("agent_terms", None)
    _add_agent_terms(el, blk)
    _take_runs(el, dict(el))
    el["text_source"] = "a2-agent"
    el["a2_block_n"] = blk.get("n")
    if blk.get("prose_equation") and (blk.get("kind") or "") == "list":
        el["no_rows"] = True
    # A2 is the ONLY thing that knows a paragraph runs on from the previous page --
    # it reads the two pages in sequence and says so. Without carrying the flag, a
    # paragraph broken by a page break stays two half-paragraphs, neither quotable:
    # measured on BIO11L ch01, "If you look around you will see..." ends page 3 mid
    # sentence and "types of organisms present on earth..." opens page 4.
    if blk.get("continues_from_previous"):
        el["continues_from_previous"] = True
    kind = _A2_KIND_TO_ROLE.get((blk.get("kind") or "").lower())
    # The agent's KIND is a judgement about what the block is, which is the thing an
    # agent is for; the text layer's role is inferred from size and position. Where the
    # agent says `heading` and the heuristic said `paragraph`, the agent is right.
    if kind and kind != el["role"] and el["role"] in ("paragraph", "list"):
        el["role"] = kind
    # ...and where the agent says `list`, a layer `section_heading` is a bold item marker, not
    # a heading: PHY11L sets each exercise number in bold (`7.2 Choose the correct alternative`),
    # and as headings the exercises became sections, set on one line and cut off the page.
    elif kind == "list" and el["role"] == "section_heading":
        el["role"] = kind
    # A caption set in a narrow column extracts as `side_note`, and a side_note becomes a `box`
    # node: Figure 5.12's caption on BIO11L ch05 p011 did. The agent saw a caption.
    elif kind == "figure_caption" and el["role"] == "side_note":
        el["role"] = kind
    # ...and where the agent says `paragraph` of a piece cut from a layer element that began
    # with a heading, the piece inherited the heading's role: PHY11O ch15 p019 extracted
    # `15.8.1 Source Moving ; Observer Stationary Let us choose ...` as one heading, the split
    # gave the 19-line paragraph `section_heading`, and it became an untitled section the
    # render never drew. A paragraph of 15+ words with no section number is no heading (the
    # piece is still 2 lines here; the layer's next block joins it later).
    elif (kind == "paragraph" and el["role"] == "section_heading"
          and len((text or "").split()) >= 15
          and not re.match(r"\s*\d+(\.\d+)+\s", text or "")):
        el["role"] = kind


def _add_agent_terms(el, blk):
    """Remember the bold and italic terms A2 read off the page image for this block."""
    terms = el.setdefault("agent_terms", {"b": [], "i": []})
    for key, field in (("b", "bold_terms"), ("i", "italic_terms")):
        terms[key] += [t for t in (blk.get(field) or []) if isinstance(t, str) and t.strip()]


# Separators the text layer folds into an emphasised run: `Examples ... insects – Apis` sets
# the dash in the italic face with the genus, so the run is `– Apis`. They are not emphasis.
# Nor is a comma: `Mucor (Figure 2.5a), Rhizopus` sets `, Rhizopus` as one italic run (BIO11L
# ch02 p017), which reached the Markdown as `(Figure 2.5a)*, Rhizopus*`.
_LEAD_JUNK = " \t\n–—-•·,;"


def _find_flex(text, frag, start, boundary):
    """Where `frag` occurs in `text` at or after `start`, whitespace matched loosely.

    The layer's run is one line's worth of characters with its line breaks collapsed;
    the agent's text keeps the book's `\\n`. `Ascidia, Salpa, Doliolum;` is one italic
    run in the layer and `Ascidia, Salpa,\\nDoliolum;` in the agent's text, so an exact
    search missed it and three genus names lost their italics (BIO11L ch04 p010).
    `boundary` demands the match not begin or end inside a word.
    """
    # A line broken after a slash or hyphen (`yellow/` | `green`, BIO12L ch04 p012) is one word
    # in the agent's text, so the space after such a word is optional.
    words = frag.split()
    pat = "".join(re.escape(w) + ((r"\s*" if w[-1] in "/-" else r"\s+") if k < len(words) - 1
                                  else "") for k, w in enumerate(words))
    if boundary:
        pat = r"(?<![A-Za-z0-9])" + pat + r"(?![A-Za-z0-9])"
    m = re.compile(pat).search(text, start)
    return (m.start(), m.end()) if m else (-1, -1)


_SUP_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_SUB_DIGITS = "₀₁₂₃₄₅₆₇₈₉"
# letters with a Unicode subscript form, as A2 writes them (`iₘ`, `vₘ`)
_SCRIPT_LETTERS = dict(zip("aeoxhklmnpstiruvj", "ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥⱼ"))


class _Shift:
    """A regex match on a slice, reporting offsets in the whole string."""

    def __init__(self, m, by):
        self._m, self._by = m, by

    def start(self, g=0):
        return self._m.start(g) + self._by

    def end(self, g=0):
        return self._m.end(g) + self._by


def strip_script_markup(text):
    """`L_{z}`, `i^{th}` -> (`Lz ith`, [(a, z, 'sub'|'sup'), ...]) -- the written-out scripts of
    an adjudicated read, as plain text and the character ranges to set as scripts.
    Inline `$...$` LaTeX is left as written: rewritten, PHY11L ch12 p006's `$\\overline{v_x^2}$`
    and `$\\overline{v^{2}}$` became `$\\overline{vx^2}$` and `$\\overline{v2}$`, typeset as v-x
    squared and v-two."""
    # A NUCLIDE written `^198_80 Hg` (PHY12L ch13: A2 says so in its notes) is mass number over
    # atomic number, STACKED against the symbol: as inline maths (before the maths is set aside),
    # or as two scripts in a row p003's `198/80 Hg` printed ^198 then _80 side by side
    text = re.sub(r"\^(\d{1,3})_(\d{1,3}) ?([A-Z][a-z]?)(?![a-z])",
                  r"${}^{\1}_{\2}\\mathrm{\3}$", text or "")
    maths = re.findall(r"\$[^$\n]+\$", text or "")
    if maths:
        k_ = iter(range(len(maths)))
        held = re.sub(r"\$[^$\n]+\$",
                      lambda m_: chr(0xE010 + next(k_) % 2) * len(m_.group(0)), text)
        out, forced = strip_script_markup(held)
        it = iter(maths)
        return re.sub("+|+", lambda m_: next(it, m_.group(0)), out), forced
    forced = []
    # A NUCLIDE written `^56_26 Fe` (PHY12L ch13's exercises: A2 says so in its note) is mass
    # number over atomic number, set against the symbol: `^{56}_{26}Fe`. Left as typed, the page
    # printed `^56_26 Fe` and its sub-script half alone (`^56_₂₆ Fe`).
    # (one not followed by a symbol: its scripts as markup)
    text = re.sub(r"\^(\d{1,3})_(\d{1,3}) ?(?=[A-Z])", r"^{\1}_{\2}", text)
    # ...and a ONE-CHARACTER subscript written bare, `E_b` (PHY12L ch13 p006's `E_b is related
    # to the mass defect`), `m_A`: a letter's subscript, printed with its underscore otherwise
    text = re.sub(r"(?<=[A-Za-zΑ-ω])_([A-Za-z0-9])(?![A-Za-z0-9{])", r"_{\1}", text)
    # ...and a POWER written bare, `10^–8 m`, `10^-13`, `10^2`: PHY12L ch08 p012's X-ray and
    # gamma-ray ranges printed `10^–8 m (10 nm) down to 10^–13 m` with their carets
    text = re.sub(r"(?<=[0-9A-Za-z)])\^([–−-]?\d{1,3})(?!\d)", r"^{\1}", text)
    if not re.search(r"[_^]\{[^{}]{1,12}\}", text or ""):
        return text, forced
    out_, pos_ = [], 0
    for m in re.finditer(r"([_^])\{([^{}]{1,12})\}", text):
        out_.append(text[pos_:m.start()])
        at = sum(len(s) for s in out_)
        forced.append((at, at + len(m.group(2)), "sub" if m.group(1) == "_" else "sup"))
        out_.append(m.group(2))
        pos_ = m.end()
    out_.append(text[pos_:])
    return "".join(out_), forced


def _apply_forced(el):
    """Re-place `_forced_ctx` scripts on `el`'s current text and runs (see `_take_agent_block`)."""
    text = el.get("text") or ""
    if "".join(r.get("t", "") for r in el.get("runs") or []) != text:
        return
    ranges, pos = [], 0
    for ctx, s, kind in el.get("_forced_ctx") or []:
        at = -1
        for c in (ctx, ctx[-4:]):
            # (the context may overlap the script found before it: `m_{i}r_{i}^{2}`)
            k = text.find(c + s, max(0, pos - len(c)))
            if k >= 0 and k + len(c) >= pos:
                at = k + len(c)
                break
        if at < 0:
            continue
        ranges.append((at, at + len(s), kind))
        pos = at + len(s)
    if ranges:
        _force_scripts(el, ranges)


def _force_scripts(el, ranges):
    """Set `script` on the characters [a, z) of `el["text"]` for each (a, z, script), splitting
    runs at those offsets (`_take_agent_block`'s written-out `_{..}` / `^{..}`)."""
    cuts = sorted({c for a, z, _s in ranges for c in (a, z)})
    out, pos = [], 0
    for r in el.get("runs") or []:
        t = r.get("t", "")
        inner = [c - pos for c in cuts if pos < c < pos + len(t)]
        for a, z in zip([0] + inner, inner + [len(t)]):
            if z > a:
                out.append(dict(r, t=t[a:z], _at=pos + a))
        pos += len(t)
    for r in out:
        at = r.pop("_at")
        for a, z, s in ranges:
            if a <= at < z:
                r["script"] = s
    el["runs"] = out


def _take_runs(el, src):
    """Rebuild `el["runs"]` over `el["text"]`, carrying `src`'s formatted runs into it.

    THE AGENT'S TEXT WINS; THE LAYER'S FORMATTING IS RE-LOCATED INTO IT.

    The naive version took the agent's string and gave it the FIRST run's flags. On
    the Genus paragraph the first run is the bold term `Genus`, so the whole
    479-character paragraph came back bold -- 1 mark where the book prints 7, and
    `terms` empty because no single word was bold any more.

    The layer is wrong about the CHARACTERS of a formula and right about WHICH WORDS
    are bold or italic, so the formatted substrings are carried over by searching for
    them in the agent's text. A substring that cannot be found is dropped rather than
    guessed at: a mark in the wrong place is worse than a missing one, because it
    renders as emphasis the book does not print.
    """
    text = el["text"]
    src_runs = src.get("runs") or [{}]
    base = src_runs[0]
    # THE PLAIN TEXT'S FACE IS THE ONE THE PLAIN TEXT WAS PRINTED IN, NOT THE FIRST RUN'S.
    # Every rebuilt run used to take `base`'s font, and on a paragraph that opens with a bold
    # term `base` is that term: the Genus paragraph's 474 plain characters all came back
    # `Bookman-Demi`, `print_font` (most-printed face) became the bold face, and the exact
    # render set the whole paragraph bold -- 25 paragraphs across BIO11L ch01-ch10. The flags
    # were right; only the face was wrong. Plain runs take the face of the source's unflagged
    # text (by characters); a formatted run keeps the face of the run it was found in.
    face = collections.Counter()
    for r in src_runs:
        if not any(r.get(k) for k in ("b", "i", "sc", "script")):
            face[(r.get("font"), r.get("size"), r.get("color"))] += len((r.get("t") or "").strip())
    plain = dict(zip(("font", "size", "color"),
                     face.most_common(1)[0][0] if face else
                     (base.get("font"), base.get("size"), base.get("color"))))
    spans = []
    for k, r in enumerate(src_runs):
        frag = re.sub(r"\s+", " ", r.get("t", "")).strip()
        flags = {k: True for k in ("b", "i", "sc") if r.get(k)}
        if r.get("script"):
            flags["script"] = r["script"]
        else:
            frag = frag.lstrip(_LEAD_JUNK)
            # ...and an Example's MARKER GLYPH: PHY11L ch13 sets the Wingdings ▶ as `u` in the
            # label's bold run, `u Example 13.1`, which A2's text never holds -- the run was not
            # placed, and as the layer's own bold term it barred A2's `Example 13.1` too, so
            # every label in the chapter printed plain
            frag = re.sub(r"^[u▶⊳]\s+(?=Example\b)", "", frag)
        # Up to 800 characters, not 120: an italic activity prompt runs several lines as one
        # run -- `Take out some seeds of orange ... Can they be called clones?` (BIO12L ch01
        # p023, 260 characters) -- and the cap dropped it, so the prompt printed upright. A long
        # run is matched whitespace-flexibly and simply not placed if the agent's text differs.
        if frag and flags and len(frag) <= 800:
            flags["_face"] = (r.get("font"), r.get("size"), r.get("color"))
            # The two words printed just before it, for placing a short fragment (below).
            before = "".join(q.get("t", "") for q in src_runs[:k])
            ctx = before.split()[-2:] if before[-1:].isspace() else []
            # ...or the word it is GLUED to. `about 14th day` sets `th` as a superscript run
            # straight after `14`, with no space, so there were no words before it to place it
            # by -- and the boundary search below put it on the `th` ending `Both`, a line
            # earlier (BIO12L ch02 p010). `14` + `th` lands on the right one.
            glued = before.split()[-1] if before.strip() and not before[-1:].isspace() else None
            # ...and what is glued AFTER it. `(Hb<sup>S</sup>Hb<sup>S</sup>)` prints the next
            # `Hb` straight after the first `S`, so "no letter follows" refused the right `S`
            # and the mark went to the second (BIO12L ch04 p024: `HbSHb<sup>S</sup>`).
            after = "".join(q.get("t", "") for q in src_runs[k + 1:])
            # (A run that ends in its own space -- the layer's `1 ` of `F1 plants` -- has nothing
            # glued after it.)
            glued_after = (after.split()[0][:3] if after.strip() and not after[:1].isspace()
                           and not r.get("t", "")[-1:].isspace() else None)
            spans.append((frag, flags, ctx, (glued, glued_after)))
    found, cursor = [], 0      # (start, end, flags) of each formatted range in `text`
    for frag, flags, ctx, (glued, glued_after) in spans:
        # (Hindi books) A RAISED OR LOWERED NUMBER THE AGENT WROTE AS ONE is already printed
        # right. `¹⁹⁷₇₉Au ... इसमें 197 न्यूक्लियॉन` carries one raised `197` in the layer; looked
        # for as plain digits it was found in the sentence after, and the count printed raised.
        if re.ACTIVE and flags.get("script") and frag.isdigit():
            up = "".join(_SUP_DIGITS[int(c)] for c in frag)
            dn = "".join(_SUB_DIGITS[int(c)] for c in frag)
            at_ = min((p for p in (text.find(up, cursor), text.find(dn, cursor)) if p >= 0),
                      default=-1)
            if at_ >= 0:
                cursor = at_ + len(frag)
                continue
            if up in text or dn in text or re.search(r"\\(?:mathrm|text)|[_^]\{?" + frag, text):
                continue
        # (a SCRIPT glued to its base is placed on that base whatever its length: PHY11L ch09
        # p012's subscript `water` of `(η/ηwater)`, searched for freely, lowered the `water` of
        # `like water, alcohol` six lines earlier)
        if glued and (len(frag) <= 3 or flags.get("script")):
            tail = (r"(?=" + re.escape(glued_after) + ")" if glued_after and re.alpha(glued_after[:1])
                    else r"(?![A-Za-z])")
            # The word it is glued to may END the formatted run placed just before it --
            # `quiescent stage (G` italic, then `0` (BIO11L ch10 p003) -- so the search starts
            # far enough back to see that word again -- but the fragment itself lands at or after
            # the cursor, never on one already placed (`G1 ... G1` became `G11`, BIO11L ch10).
            # The glued word is matched with the agent's spacing round symbols: the layer prints
            # `4.6 ×10` + `6`, the agent `4.6 × 106` (BIO12L ch05 p090). And a word opening on
            # a LETTER may follow a digit -- `15NH4Cl` prints `15` (sup), `NH`, `4` (sub): the
            # `4` is glued to `NH`, which the isotope number touches.
            # A digit also matches its raised or lowered form: the layer's `10` + `9` is `10⁹`
            # in the agent's text (BIO12L ch05 p105), and ` bp` after it lost its italic.
            gpat = "".join((f"[{c}{_SUP_DIGITS[int(c)]}{_SUB_DIGITS[int(c)]}]" if c.isdigit()
                            else re.escape(c)) + (r"\s*" if (re.alnum(c) != re.alnum(nx)) else "")
                           for c, nx in zip(glued, glued[1:] + glued[-1]))
            lead = r"(?<![A-Za-z])" if re.alpha(glued[:1]) else r"(?<![A-Za-z0-9])"
            m = next((x for x in re.finditer(
                lead + gpat + r"\s*(" + re.escape(frag) + r")" + tail,
                text) if x.start(1) >= cursor
                and x.start() >= max(0, cursor - len(glued) - 1)), None)
            if m:
                found.append((m.start(1), m.end(1), flags))
                cursor = m.end(1)
                continue
            # A GLUED FRAGMENT NOT FOUND ON ITS WORD IS NOT PLACED. The searches below take any
            # free-standing letter: the `A` of `Hb<sup>A</sup>` landed on `A daughter` in the
            # paragraph before (BIO12L ch04 p023/p024), and where the agent wrote the allele as
            # `Iᴬ` the layer's `I` + `A` landed on `both A and B types of sugars` (p011) --
            # superscripts the book does not print. A missing mark is better than a wrong one.
            continue
        # A SHORT FRAGMENT IS PLACED BY THE WORDS BEFORE IT. `chlorophyll a, c` italicises the
        # letters `a` and `c`; a forward search for a free-standing `a` found the article in
        # `may reach a height` a line earlier (BIO11L ch03 p004), so the article was italic and
        # chlorophyll's `a` plain. Searching for `chlorophyll a` lands on the right `a`; if the
        # agent's text differs there, the plain search below still runs.
        # A NUMBER may sit against a letter -- the isotope `¹⁵N` (BIO12L ch05 p089) -- but never
        # inside a longer number. A letter fragment keeps the rule that it ends its word.
        numeric = frag.isdigit()
        after_frag = r"(?!\d)" if numeric else r"(?![A-Za-z])"
        # ...unless the layer itself prints letters straight after it: the red `B` inserted in
        # `RAM HAS BRE DCA P` (BIO12L ch05 p097) is its own run, glued to `RE`.
        if not numeric and glued_after and re.alpha(glued_after[:1]):
            after_frag = r"(?=" + re.escape(glued_after) + ")"
            # (Hindi books: the agent writes the lowered letter itself, `mₑ` for the layer's
            # `m` + `e`, and the `m` lost its italic)
            if re.ACTIVE:
                after_frag = r"(?=" + re.escape(glued_after) + r"|[₀-ₜᵢ-ᵪⱼ⁰-⁹²³¹])"
        # The context words may END the run placed just before (`RAM HAS` bold, then the red
        # `B`, BIO12L ch05 p097), so the search looks back over them; the fragment itself still
        # lands at or after the cursor.
        back = max(0, cursor - len(" ".join(ctx)) - 4) if ctx else cursor

        def _ctx_hit(pat):
            return next((x for x in re.finditer(pat, text[back:])
                         if x.start(1) + back >= cursor), None)
        if len(frag) <= 3 and ctx:
            m = _ctx_hit(r"\s+".join(re.escape(w) for w in ctx) + r"\s*("
                         + re.escape(frag) + r")" + after_frag)
            if m:
                m = _Shift(m, back)
                found.append((m.start(1), m.end(1), flags))
                cursor = m.end(1)
                continue
        # A SHORT FRAGMENT MUST NOT MATCH INSIDE A LONGER WORD.
        #
        # "ERNST MAYR ... was known as the Darwin of the 20th century" carries ONE
        # superscript run: the "th" of "20th". Scanning forward for "th" finds the
        # "th" of "the" first -- 76 characters earlier -- and the render came out as
        # "<sup>th</sup>e Harvard University", raising two letters of an ordinary
        # word. The run is real and its flags are right; only the position was wrong.
        #
        # So a fragment of three characters or fewer must land on a word boundary:
        # "th" may match "20th" (followed by a space) and never "the" (followed by a
        # letter). Longer fragments are distinctive enough not to need this.
        # A LONGER FRAGMENT IS ALSO PLACED BY THE WORDS BEFORE IT, when the layer has them. The
        # first copy after the cursor is not always the printed one: BIO12L ch05 p095 bolds
        # `In capping`, and `called as capping` a line earlier took the mark. A copy with no
        # sign of the printed context (not even its preceding word) is not marked at all: the
        # layer's block there ran in another block's runs, and `the process of splicing`
        # (plain in the book) came out bold.
        if len(frag) > 3 and ctx and not flags.get("sc"):
            m = _ctx_hit(r"\s+".join(re.escape(w) for w in ctx) + r"\s*("
                         + r"\s+".join(map(re.escape, frag.split())) + r")")
            if m:
                m = _Shift(m, back)
                found.append((m.start(1), m.end(1), flags))
                cursor = m.end(1)
                continue
            want = re.sub(r"[^a-z0-9]", "", ctx[-1].lower())

            def _ctx_ok(at):
                # one side may be a line-broken half (`pro-` / `process`)
                # the last token holding a letter or digit: a dash is not a word (`Aquarium
                # – Betta`, BIO11L ch04 p048, lost Betta's italic)
                pw = re.sub(r"[^a-z0-9]", "", next(
                    (w for w in reversed(text[:at].split()) if re.search(r"[A-Za-z0-9]", w)),
                    "").lower())
                if not want or pw == want:
                    return True
                return min(len(pw), len(want)) >= 3 and (
                    pw.startswith(want) or want.startswith(pw)
                    or pw.endswith(want) or want.endswith(pw))
            at, end = _find_flex(text, frag, cursor, boundary=False)
            while at >= 0 and not _ctx_ok(at):
                at, end = _find_flex(text, frag, at + 1, boundary=False)
            if at < 0:
                continue
            found.append((at, end, flags))
            cursor = end
            continue
        # A ONE-LETTER SCRIPT IS NEVER THE LAST LETTER OF A WORD. PHY12L ch07 p020's summary
        # item 2 prints `(1/2)i²ₘR`, the `m` run on the next layer line; A2 wrote it `iₘ²R`, the
        # search found no `m` there and lowered the `m` of `form` -- `for_m as`. A letter A2
        # already prints as a script (`ₘ`), or one ending a word of two letters or more, is
        # not taken.
        if flags.get("script") and len(frag) == 1 and re.alpha(frag):
            if _SCRIPT_LETTERS.get(frag, "\0") in text:
                continue
            at, probe = -1, cursor
            while True:
                at, end = _find_flex(text, frag, probe, boundary=False)
                if at < 0 or not ((end < len(text) and re.alpha(text[end]))
                                  or re.alpha(text[max(0, at - 2):at])):
                    break
                probe = at + 1
            if at >= 0:
                found.append((at, end, flags))
                cursor = end
            continue
        at, probe = -1, cursor
        while True:
            at, end = _find_flex(text, frag, probe, boundary=False)
            if at < 0:
                break
            if len(frag) > 3:
                break
            if numeric:
                # (nor the whole part of a DECIMAL: PHY12L ch13 p006's raised `16` of a nuclide
                # landed on `16.12744 u`)
                if not (end < len(text) and text[end].isdigit()) and not (
                        at > 0 and text[at - 1].isdigit()) and not (
                        flags.get("script") and re.match(r"[.,]\d", text[end:end + 2])):
                    break
            elif not (end < len(text) and re.alpha(text[end])) and not (
                    len(frag) == 1 and at > 0 and re.alpha(text[at - 1])):
                # (a ONE-LETTER fragment is a word of its own: PHY12L ch11 p015's italic `h` of
                # `λ = h/p` landed on the `h` ending `wavelength`, printed `wavelengt`+italic h)
                break
            probe = at + 1
        if flags.get("sc"):
            # SMALL CAPS: THE LAYER KNOWS THE CASE, THE PICTURE DOES NOT. NCERT sets `1.1
            # Diversity in the Living World` with its lower-case letters as small capitals; the
            # agent reads the image and writes `DIVERSITY IN THE LIVING WORLD`, the layer's run
            # says `Diversity in the Living World` and flags it small caps. The exact search
            # missed on case, so the heading reached chapter.json and the Markdown in capitals
            # and the render set it as plain capitals. Matched case-blind, the layer's casing
            # is copied letter for letter (same length, so no offset moves) and the mark kept.
            # A digit matches its script forms too: the layer's `The C4 Pathway` is the agent's
            # `11.8 THE C₄ PATHWAY` (BIO11L ch11 p145), which stayed in plain capitals.
            def pat(w):
                return "".join(f"[{c}{_SUB_DIGITS[int(c)]}{'⁰¹²³⁴⁵⁶⁷⁸⁹'[int(c)]}]"
                               if c.isdigit() and c.isascii() else re.escape(c) for c in w)
            # (a SHORT fragment only as a whole word: PHY12L ch01 p031's `El` -- E with its
            # subscript L, taken for small caps -- matched inside `separately` and re-cased it
            # `separatEly`)
            _bd = len(frag) <= 3
            m = re.compile(("(?<![A-Za-z])" if _bd else "") + r"\s+".join(pat(w) for w in frag.split())
                           + ("(?![A-Za-z])" if _bd else ""), re.I).search(text, cursor)
            # ...and an EARLIER case-blind match beats a later exact one: the Unit 2 biography
            # opens `KATHERINE ESAU was born` (small caps) and names `Katherine Esau` again in
            # plain text near its end. The exact search took the late one, the cursor jumped
            # past both italic book titles in between, and they lost their italic.
            if m and (at < 0 or m.start() < at):
                letters = iter(ch for ch in frag if not ch.isspace())
                # letter for letter; a digit consumes its partner but keeps the agent's `₄`
                seg = "".join(ch if ch.isspace() else (lambda lc: lc if re.alpha(ch) else ch)(
                    next(letters, ch)) for ch in text[m.start():m.end()])
                text = text[:m.start()] + seg + text[m.end():]
                el["text"] = text
                at, end = m.start(), m.end()
        if at < 0:
            continue
        found.append((at, end, flags))
        cursor = end
    # THE AGENT'S OWN TERMS FILL WHAT THE LAYER COULD NOT PLACE.
    #
    # The layer's runs cover only the measured element the agent block was paired with. A2
    # read `(i) open type ...\n(ii) closed type ...` as one list block, but only line (i)'s
    # element came across, so `closed type` had no bold run and printed plain (BIO11L ch04
    # p002). A2 lists the bold and italic terms it saw in `bold_terms` / `italic_terms`, so a
    # term the layer left unmarked is placed from there -- on a word boundary, never over a
    # range already formatted, first unformatted occurrence only (a term recurs in prose
    # unemphasised, and A2 lists a term once however often the book bolds it).
    # A term the LAYER carried in that style is not filled: the layer knew where the book
    # printed it, and if its run could not be placed there, the first plain occurrence is a
    # guess -- BIO11L ch05 bolded `opposite and whorled` for the `whorled,` of `as in Alstonia`.
    layer_terms = {k: {re.sub(r"\W+", " ", f).strip().lower() for f, fl, _c, _g in spans
                       if fl.get(k)} for k in ("b", "i")}
    for key, terms in (el.get("agent_terms") or {}).items():
        for term in sorted(set(terms), key=len, reverse=True):
            term = term.strip()
            if any(f.get(key) and text[a:e].strip() == term for a, e, f in found):
                continue
            # ...nor a term INSIDE a run the layer carried in that style: the header run
            # `Column I Column II` holds both terms, and the fill bolded them in the plain
            # stem `Match Column I with Column II` above it (BIO11L ch15, ch17).
            tkey = re.sub(r"\W+", " ", term).strip().lower()
            if any(f" {tkey} " in f" {lt} " for lt in layer_terms.get(key, ())):
                continue
            probe = 0
            while True:
                at, end = _find_flex(text, term, probe, boundary=True)
                if at < 0:
                    break
                if not any(at < e and a < end for a, e, _ in found):
                    found.append((at, end, {key: True}))
                    break
                probe = at + 1
    found.sort(key=lambda x: x[0])
    runs, cursor = [], 0
    for at, end, flags in found:
        if at > cursor:
            runs.append({"t": text[cursor:at]})
        runs.append({"t": text[at:end], **flags})
        cursor = end
    if cursor < len(text):
        runs.append({"t": text[cursor:]})
    for r in runs:
        r.setdefault("b", False); r.setdefault("i", False)
        r.setdefault("sc", False); r.setdefault("script", None)
        font, size, color = r.pop("_face", None) or (plain["font"], plain["size"], plain["color"])
        r["color"] = color or "#231f20"
        r["size"] = size; r["font"] = font
    el["runs"] = runs or [{"t": text, "b": False, "i": False, "sc": False,
                           "script": None, "color": plain["color"] or "#231f20",
                           "size": plain["size"], "font": plain["font"]}]
    if el.get("_forced_ctx"):
        _apply_forced(el)


# ---------------------------------------------------------------------------------------------
# A2's FIGURE boxes: one printed figure, one element, its labels inside it
# ---------------------------------------------------------------------------------------------

#: A2 renders the page at this resolution, so its `bbox` is in these pixels.
_A2_DPI = 200
#: Only short text is a label -- the same bar `extract_page_layout._absorb_figure_labels` uses.
_LABEL_MAX = 42
_NOT_LABEL = ("figure_caption", "section_heading", "page_number", "running_header",
              "reprint_line", "page_furniture", "contents_entry")


def _inside(box, area, frac):
    ix = max(0.0, min(box[2], area[2]) - max(box[0], area[0]))
    iy = max(0.0, min(box[3], area[3]) - max(box[1], area[1]))
    a = max(1e-6, (box[2] - box[0]) * (box[3] - box[1]))
    return ix * iy / a >= frac


def _centre_in(box, area):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return area[0] <= cx <= area[2] and area[1] <= cy <= area[3]


_PANEL_LETTER = re.compile(r"^\(\s*([a-z])\s*\)$")


def _letters_of(labels):
    """The panel letters among a fragment's absorbed labels: `['(a)', 'Hypha']` -> ['a']."""
    out = []
    for t in labels or []:
        for tok in re.findall(r"\(\s*[a-z]\s*\)", t or ""):
            m = _PANEL_LETTER.match(tok)
            if m and m.group(1) not in out:
                out.append(m.group(1))
    return out


def _box_gap(a, b):
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return (dx * dx + dy * dy) ** 0.5


_PAGE_READS = {}


def _blank_image(pg, xref, box=None):
    """Whether embedded image `xref` does NOT print as itself: its pixels and the page rendered
    over its box (downscaled to 24x24 grey) differ on average by more than 60 of 255
    (measured: hidden 85, printed portraits 15-23).
    PHY12L ch10 p012 carries a 791x677 picture beside the Young panel that the page clips away
    -- the book shows the panel and white there -- and its crop printed the biography twice."""
    if not xref or box is None:
        return False
    try:
        import pymupdf
        src = pymupdf.Pixmap(pg.parent, xref)
        if src.alpha:
            src = pymupdf.Pixmap(src, 0)
        g1 = pymupdf.Pixmap(pymupdf.csGRAY, src) if src.n != 1 else src
        rend = pg.get_pixmap(dpi=72, clip=pymupdf.Rect(*box), colorspace=pymupdf.csGRAY, alpha=False)

        def grid(px):
            w, h, sm = px.width, px.height, px.samples
            n = 24
            return [sm[min(h - 1, int((y + 0.5) * h / n)) * px.stride + min(w - 1, int((x + 0.5) * w / n))]
                    for y in range(n) for x in range(n)]
        a, b = grid(g1), grid(rend)
        # (either way round: a Separation-Black or Adobe CMYK picture comes back inverted)
        d1 = sum(abs(p_ - q_) for p_, q_ in zip(a, b)) / len(a)
        d2 = sum(abs(255 - p_ - q_) for p_, q_ in zip(a, b)) / len(a)
        return min(d1, d2) > 60
    except Exception:
        return False


def _painted_over(pg, box, share=0.5):
    """Whether an image drawn at `box` (points) is mostly covered by OPAQUE fills the page paints
    after it (the bbox log's paint order) -- hidden, not printed."""
    try:
        log = pg.get_bboxlog()
        opaque = {d.get("seqno") for d in pg.get_drawings()
                  if d.get("fill") is not None and (d.get("fill_opacity") or 1.0) >= 0.99}
    except Exception:
        return False
    area = max((box[2] - box[0]) * (box[3] - box[1]), 1e-6)
    at = next((k for k, (kind, r) in enumerate(log) if kind == "fill-image"
               and abs(r[0] - box[0]) < 2 and abs(r[1] - box[1]) < 2
               and abs(r[2] - box[2]) < 2 and abs(r[3] - box[3]) < 2), None)
    if at is None:
        return False
    cov = 0.0
    for k, (kind, r) in enumerate(log[at + 1:], start=at + 1):
        if kind == "fill-path" and k in opaque and (r[2] - r[0]) * (r[3] - r[1]) < 0.5 * pg.rect.width * pg.rect.height:
            cov += (max(0.0, min(box[2], r[2]) - max(box[0], r[0]))
                    * max(0.0, min(box[3], r[3]) - max(box[1], r[1])))
    return cov >= share * area


def _page_read(pg, what):
    """A page's words, text dict or image list, read ONCE per page and kept.

    The figure pass asked PyMuPDF for them again for every figure and panel, and each request
    rebuilds the page's text page: on BIO12L ch01 that was 81 rebuilds at ~1.15s on the dense
    pages -- 95s of a 157s pass. Keyed by the file's normalised path and page number."""
    import os
    key = (os.path.normcase(os.path.abspath(pg.parent.name)), pg.number, what)
    if key not in _PAGE_READS:
        _PAGE_READS[key] = (pg.get_text("words") if what == "words"
                            else pg.get_text("dict") if what == "dict"
                            else pg.get_image_info(xrefs=True) if what == "images_x"
                            else pg.get_image_info())
    return _PAGE_READS[key]


def _cluster_boxes(boxes, gap=8.0, min_pt=12.0):
    """Measured ink boxes grouped into the separate drawings they make up (touching = one).

    Grid occupancy, not pairwise: Figure 2.6 alone is 61,000 paths. Same routine the extractor
    clusters figure fragments with. Clusters smaller than `min_pt` either way are dropped."""
    if not boxes:
        return []
    from extract_page_layout import merge_image_blocks
    w = max(b[2] for b in boxes) + gap
    h = max(b[3] for b in boxes) + gap
    return [list(b) for b, _n in merge_image_blocks(boxes, w, h, gap_pt=gap, min_pt=min_pt)
            if (b[2] - b[0]) >= min_pt and (b[3] - b[1]) >= min_pt]


def _named_panels_from_pdf(pdf_page, area, pw, ph):
    """[{label, key, bbox_pt}] for a figure of separate drawings each NAMED beneath, or [].

    Figure 2.1 (BIO11L ch02 p012) prints four bacteria -- Cocci, Bacilli, Spirilla, Vibrio --
    each its own drawing with its name under it, and no `(a)` `(b)` letters, so the lettered
    search found nothing and the four shipped as one crop and one CDN link. Here the drawings
    are clustered from the page's own vector paths and images, and a cluster is a panel when
    the lowest short text line centred under it names it. Part labels set higher with leader
    lines (`Spore`, `Flagellum`) join the panel they sit on.

    A labelled single diagram must stay whole, so this refuses unless: at least two clusters,
    every cluster named, the names distinct, short, and printed near one baseline (a diagram's
    part labels are scattered), and no two panels overlap. `key` (a, b, c ...) names the crop
    file; `label` is the printed name.
    """
    import pymupdf
    import book_design
    from extract_page_layout import visible_drawings

    def usable(b):
        frac = (b[0] / pw, b[1] / ph, b[2] / pw, b[3] / ph)
        if book_design.is_watermark(frac) or (b[2] - b[0]) >= 0.9 * pw:
            return None
        if not _centre_in(b, area):
            return None
        return [max(b[0], area[0]), max(b[1], area[1]), min(b[2], area[2]), min(b[3], area[3])]

    ink = [c for info in _page_read(pdf_page, "images") for c in [usable(list(info["bbox"]))] if c]
    for d in visible_drawings(pdf_page):
        r = d["rect"]
        c = usable([r.x0, r.y0, r.x1, r.y1])
        if c:
            ink.append(c)
    clusters = [c for c in _cluster_boxes(ink, gap=5.0)
                if c[2] - c[0] >= 15 and c[3] - c[1] >= 15]
    if len(clusters) < 2:
        return []
    lines = []
    for blk in pdf_page.get_text("dict", clip=pymupdf.Rect(*area))["blocks"]:
        for ln in blk.get("lines", []):
            t = re.sub(r"\s+", " ", "".join(sp["text"] for sp in ln["spans"])).strip()
            if t and _centre_in(list(ln["bbox"]), area):
                lines.append((t, list(ln["bbox"])))
    names = {}
    for i, c in enumerate(clusters):
        mid = (c[1] + c[3]) / 2
        under = [(b[3], t, b) for t, b in lines
                 if c[0] - 10 <= (b[0] + b[2]) / 2 <= c[2] + 10 and (b[1] + b[3]) / 2 >= mid]
        if not under:
            return []
        _y, t, b = max(under)
        if len(t.split()) > 3 or len(t) > 30 or t.endswith("."):
            return []
        names[i] = (t, b)
    texts = [t for t, _b in names.values()]
    bases = [b[3] for _t, b in names.values()]
    if len(set(texts)) != len(texts) or max(bases) - min(bases) > 20:
        return []
    boxes = {i: list(c) for i, c in enumerate(clusters)}
    for i, (_t, b) in names.items():
        boxes[i] = _union(boxes[i], b)
    named = {id(b) for _t, b in names.values()}
    for t, b in lines:
        if id(b) in named:
            continue
        j = min(boxes, key=lambda i: _box_gap(boxes[i], b))
        boxes[j] = _union(boxes[j], b)
    # Reading order: rows by vertical overlap, left to right within a row -- Spirilla's flagella
    # reach higher than its neighbours, and rounding tops into bands sorted it first.
    rows = []
    for i in sorted(boxes, key=lambda i: boxes[i][1]):
        y0, y1 = boxes[i][1], boxes[i][3]
        row = next((r for r in rows if min(y1, r["y1"]) - max(y0, r["y0"]) > 0), None)
        if row is None:
            rows.append({"y0": y0, "y1": y1, "ids": [i]})
        else:
            row["ids"].append(i)
            row["y0"], row["y1"] = min(row["y0"], y0), max(row["y1"], y1)
    order = [i for r in rows for i in sorted(r["ids"], key=lambda i: boxes[i][0])]
    panels = [{"label": names[i][0], "key": "abcdefghijklmnop"[k],
               "bbox_pt": [round(v, 1) for v in boxes[i]]} for k, i in enumerate(order)]
    for k, a in enumerate(panels):
        for b in panels[k + 1:]:
            ix = min(a["bbox_pt"][2], b["bbox_pt"][2]) - max(a["bbox_pt"][0], b["bbox_pt"][0])
            iy = min(a["bbox_pt"][3], b["bbox_pt"][3]) - max(a["bbox_pt"][1], b["bbox_pt"][1])
            if ix > 3 and iy > 3:
                return []
    return panels


def _union(a, b):
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _panels_from_pdf(pdf_page, box, pw, ph):
    """The lettered panels of the figure at `box`, measured off the PDF page itself.

    Pieces are the page's image blocks and visible vector paths inside the box, each clipped to
    it -- never the watermark (an image AND a mask path the size of a third of the page, which
    otherwise fused every panel of Figure 3.2 into one) and never a full-page ground.
    """
    import pymupdf
    import book_design
    from extract_page_layout import visible_drawings
    pad = 2.0
    area = [box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad]
    letters = []
    # The bottom row's letters are printed UNDER its pictures and can fall just past the measured
    # box: Figure 1.9's `(c)` (BIO12L ch01 p012) sits 4pt below it, so (b) took the Commelina
    # plant as well as the sunflower. Letters are looked for 14pt below the box.
    below = [area[0], area[1], area[2], area[3] + 14]
    # The page's words read once (`_page_read`), kept where they touch the search box -- the
    # same set a clipped read gave, so the one-word-line test below is unchanged.
    words = [w for w in _page_read(pdf_page, "words")
             if w[2] > below[0] and w[0] < below[2] and w[3] > below[1] and w[1] < below[3]]
    # A panel letter stands ALONE on its line. Figure 1.8's box (BIO12L ch01 p010) takes in its
    # caption, `(a) Parts of the ovule ... (b) 2, 4, and 8-nucleate ... (c) A diagrammatic`,
    # whose letters then competed with the ones printed under the pictures.
    per_line = collections.Counter((w[5], w[6]) for w in words)
    for w in words:
        m = _PANEL_LETTER.match(w[4].strip())
        if m and _centre_in(list(w[:4]), below) and per_line[(w[5], w[6])] == 1:
            letters.append((m.group(1), list(w[:4])))
    if len({l for l, _ in letters}) < 2:
        return _named_panels_from_pdf(pdf_page, area, pw, ph)

    def usable(b):
        frac = (b[0] / pw, b[1] / ph, b[2] / pw, b[3] / ph)
        if book_design.is_watermark(frac) or (b[2] - b[0]) >= 0.9 * pw:
            return None
        c = [max(b[0], area[0]), max(b[1], area[1]), min(b[2], area[2]), min(b[3], area[3])]
        if c[2] - c[0] <= 0 or c[3] - c[1] <= 0 or not _centre_in(b, area):
            return None
        return c

    pieces = [c for info in _page_read(pdf_page, "images") for c in [usable(list(info["bbox"]))] if c]
    for d in visible_drawings(pdf_page):
        r = d["rect"]
        c = usable([r.x0, r.y0, r.x1, r.y1])
        if c:
            pieces.append(c)
    # THE PANEL'S OWN TEXT LABELS ARE PART OF IT. `Sheath` beside the bacteriophage and `Main
    # axis` beside the moss are printed words, joined to their drawing by leader lines; without
    # them a panel crop cut each word in half at the drawing's edge. A label lying between two
    # panels then makes them overlap, and the figure stays whole -- the safe outcome.
    # Lines are read WHOLE, not clipped to the box, and a label lies mostly inside it: clipped,
    # the prose line `(ii) Geitonogamy - Transfer of pollen ...` beside Figure 1.9 (BIO12L ch01
    # p012) shrank to the `(ii)` inside the box's edge, passed as a label, and joined panel (c),
    # which then overlapped (b) and the split was refused.
    for blk in _page_read(pdf_page, "dict")["blocks"]:
        for ln in blk.get("lines", []):
            t = "".join(sp["text"] for sp in ln["spans"]).strip()
            b = list(ln["bbox"])
            if t and not _PANEL_LETTER.match(t) and _centre_in(b, area) and _inside(b, area, 0.6):
                pieces.append(b)
    # ONE EMBEDDED PICTURE PER PRINTED LETTER: each picture is its own panel. Clustering fused
    # Figure 2.4's (b) Euglena and (c) slime mould (BIO11L ch02 p015), whose image rectangles
    # overlap by 2pt of transparent margin, so three groups met four letters and the figure
    # shipped as one crop. The other pieces (labels, leader lines) still cluster and join the
    # nearest letter; a split that makes two panels overlap is still refused.
    images = [c for info in _page_read(pdf_page, "images") for c in [usable(list(info["bbox"]))] if c]
    n_letters = len({l for l, _ in letters})
    if len(images) == n_letters:
        rest = [b for b in pieces if b not in images]
        groups = [(g, []) for g in images] + [(g, []) for g in _cluster_boxes(rest, gap=3.0, min_pt=6.0)]
        panels = _find_panels(groups, letters)
        if panels:
            return panels
    # 6pt, not 12: a panel letter DRAWN as paths is ~9pt -- Figure 3.3's `(a)` (BIO11L ch03
    # p009) is three filled shapes, and at 12pt it was dropped as noise, so the Selaginella
    # panel was cut without its letter.
    groups = [(g, []) for g in _cluster_boxes(pieces, gap=3.0, min_pt=6.0)]
    return _find_panels(groups, letters)


def _find_panels(groups, letter_boxes):
    """[{label, bbox_pt}] -- one entry per lettered panel the book prints, or [].

    ONE FIGURE, SEVERAL PICTURES. Figure 2.5 prints (a) Mucor, (b) Aspergillus, (c) Agaricus
    as three pictures under one caption (BIO11L ch02 p017). The figure stays ONE node -- the
    caption names all three -- but each picture is its own panel with its own crop, so a
    product can show or cite `Figure 2.5 (b)` alone, and each gets its own CDN link.

    A panel is what the BOOK labels: the printed letters `(a)`, `(b)` ... decide how many there
    are. NCERT sets each letter UNDER its picture, so a letter first claims the piece it sits
    just beneath; nearest-edge alone gave Figure 2.5's `(b)` to panel (c), whose top is 1pt
    from it. Every other piece then joins the letter it is nearest to. Nothing is returned --
    the figure stays one picture -- unless at least two letters are printed, each claimed a
    piece, and no two panels overlap. A guessed split is worse than none.
    """
    letters = {}
    for letter, box in letter_boxes:
        letters.setdefault(letter, box)
    if len(letters) < 2 or len(groups) < len(letters):
        return []

    # "Just beneath" means within 40pt: Figure 3.3's `(d)` (BIO11L ch03 p009) lies 224pt under
    # the Equisetum and, scored as "beneath" it, took (b)'s picture before (b) could.
    def under(g, lb):
        cx = (lb[0] + lb[2]) / 2
        if g[0] - 10 <= cx <= g[2] + 10 and g[3] - 6 <= lb[1] <= g[3] + 40:
            return abs(lb[1] - g[3])
        return 1000 + _box_gap(g, lb)

    owner = {}
    cands = sorted((under(g, lb), i, l) for i, (g, _ls) in enumerate(groups)
                   for l, lb in letters.items())
    claimed = set()
    for score, i, l in cands:
        if l in claimed or i in owner:
            continue
        owner[i] = l
        claimed.add(l)
    if len(claimed) < len(letters):
        return []
    # ONE LETTER DRAWN INTO THE ARTWORK. Figure 3.3 (BIO11L ch03 p009) prints `(b)` `(c)` `(d)`
    # as text but its `(a)` is part of the Selaginella drawing, so four pictures met three
    # letters. When exactly one letter of the run a..last is absent and exactly one picture-
    # sized piece is left unclaimed, that piece is the absent panel; anything less certain
    # still leaves the figure whole.
    def area(b):
        return (b[2] - b[0]) * (b[3] - b[1])
    absent = [chr(c) for c in range(ord("a"), ord(max(letters)) + 1) if chr(c) not in letters]
    smallest = min(area(groups[i][0]) for i in owner)
    big = [i for i, (g, _ls) in enumerate(groups) if i not in owner and area(g) >= 0.25 * smallest]
    if len(absent) == 1 and len(big) == 1:
        owner[big[0]] = absent[0]
        letters[absent[0]] = groups[big[0]][0]
    # A leftover piece joins the PICTURE it lies against, or a letter if one is nearer.
    # Nearest-letter alone gave Figure 3.2's `Antheridial branch` (BIO11L ch03 p006), printed
    # on panel (d)'s moss, to the `(b)` 26pt above it; (b) then reached into (d) and the
    # overlap refusal kept the whole figure as one picture.
    seeds = dict(owner)
    for i, (g, _ls) in enumerate(groups):
        if i not in owner:
            near = [(_box_gap(g, groups[j][0]), seeds[j]) for j in seeds]
            near += [(_box_gap(g, letters[l]), l) for l in letters]
            owner[i] = min(near)[1]
    panels = []
    for l in sorted(letters):
        bs = [groups[i][0] for i in owner if owner[i] == l] + [letters[l]]
        panels.append({"label": f"({l})",
                       "bbox_pt": [round(min(b[0] for b in bs), 1), round(min(b[1] for b in bs), 1),
                                   round(max(b[2] for b in bs), 1), round(max(b[3] for b in bs), 1)]})
    # A THIN OVERLAP IS A SHARED MARGIN, NOT A SHARED PICTURE. Figure 4.22's chameleon image
    # runs to x 179 and the crocodile's starts at 173 (BIO11L ch04 p049): 6pt of transparent
    # margin, and refusing every overlap > 3pt shipped all four reptiles as ONE crop (also Figure
    # 4.20, 8pt). Side-by-side or stacked panels whose overlap is under a fifth of the narrower
    # one part at its middle, as `cut_figures` parts overlapping crops; a real overlap still
    # leaves the figure whole.
    for _ in range(2):
        for i, a in enumerate(panels):
            for b in panels[i + 1:]:
                A, B = a["bbox_pt"], b["bbox_pt"]
                ix = min(A[2], B[2]) - max(A[0], B[0])
                iy = min(A[3], B[3]) - max(A[1], B[1])
                if ix <= 3 or iy <= 3:
                    continue
                left, right = (A, B) if A[0] <= B[0] else (B, A)
                top, bot = (A, B) if A[1] <= B[1] else (B, A)
                if (right[0] > left[0] and right[2] > left[2]
                        and ix < 0.2 * min(A[2] - A[0], B[2] - B[0])):
                    mid = round((right[0] + left[2]) / 2, 1)
                    left[2], right[0] = mid, mid
                elif (bot[1] > top[1] and bot[3] > top[3]
                        and iy < 0.2 * min(A[3] - A[1], B[3] - B[1])):
                    mid = round((bot[1] + top[3]) / 2, 1)
                    top[3], bot[1] = mid, mid
    for i, a in enumerate(panels):
        for b in panels[i + 1:]:
            ix = min(a["bbox_pt"][2], b["bbox_pt"][2]) - max(a["bbox_pt"][0], b["bbox_pt"][0])
            iy = min(a["bbox_pt"][3], b["bbox_pt"][3]) - max(a["bbox_pt"][1], b["bbox_pt"][1])
            if ix > 3 and iy > 3:
                return []
    return panels


_CAPTION_MARK = re.compile(r"\(\s*([a-z]|[ivx]+)\s*\)")


def _caption_panel_rows(caption):
    """The panels a caption names, one row per letter: `(a) Green algae (i) Volvox (ii)
    Ulothrix (b) ...` -> [["a-i", "a-ii"], ["b-i", ...], ...]; a letter with no numerals is
    one panel, ["a"]. [] unless the letters run a, b, c ... from (a)."""
    rows = []
    for tok in _CAPTION_MARK.findall(caption or ""):
        if re.fullmatch(r"[ivx]+", tok) and rows:
            rows[-1][1].append(tok)
        elif re.fullmatch(r"[a-h]", tok):
            rows.append((tok, []))
    if [l for l, _ in rows] != [chr(ord("a") + k) for k in range(len(rows))]:
        return []
    return [[f"{l}-{r}" for r in subs] or [l] for l, subs in rows]


def _raster_ink_components(pix, dilate):
    """(labels, [(ink, [x0, y0, x1, y1])] per component) of a picture's ink, in pixels."""
    import numpy as np
    from scipy import ndimage
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    ink = a[:, :, :3].min(axis=2) < 215
    lab, n = ndimage.label(ndimage.binary_dilation(ink, iterations=dilate))
    sums = ndimage.sum(ink, lab, range(1, n + 1))
    return lab, [(float(sums[i]), [o[1].start, o[0].start, o[1].stop, o[0].stop])
                 for i, o in enumerate(ndimage.find_objects(lab))]


def _rgb_pixmap(doc, xref):
    import pymupdf
    pix = pymupdf.Pixmap(doc, xref)
    if pix.n - pix.alpha != 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    return pix


def _panels_from_raster(pdf_page, box, pw, ph, caption):
    """The panels of a figure printed as ONE scanned picture, split on its white space.

    Figure 3.1 (BIO11L ch03 p003) is a single 886x1189 image holding seven drawings, its
    `(a-i)` ... `(c-ii)` letters painted into the pixels: the text layer has nothing to split
    on. The caption says what the book prints -- (a) i, ii; (b) i, ii, iii; (c) i, ii -- so the
    picture's ink is split into separate drawings, and the split is taken ONLY when the drawings
    fall into exactly those rows: the same number of rows, the same count in each, read top to
    bottom and left to right. Anything else leaves the figure whole.

    Each panel records its drawing's pixel pieces (`raster`), because neighbouring drawings'
    boxes can overlap (Fucus's label reaches between Polysiphonia's branches): `cut_figures`
    cuts each from the picture itself, keeping only its own pieces.
    """
    import book_design
    rows_want = _caption_panel_rows(caption)
    if sum(len(r) for r in rows_want) < 2:
        return []
    area = (box[2] - box[0]) * (box[3] - box[1])
    pics = []
    for info in _page_read(pdf_page, "images_x"):
        b = list(info["bbox"])
        if book_design.is_watermark((b[0] / pw, b[1] / ph, b[2] / pw, b[3] / ph)) \
                or (b[2] - b[0]) >= 0.9 * pw or not _inside(b, box, 0.9):
            continue
        if (b[2] - b[0]) * (b[3] - b[1]) >= 0.6 * area:
            pics.append(info)
    if len(pics) != 1 or not pics[0].get("xref"):
        return []
    info = pics[0]
    t = info.get("transform") or (1, 0, 0, 1, 0, 0)
    if abs(t[1]) > 1e-6 or abs(t[2]) > 1e-6 or t[0] <= 0 or t[3] <= 0:
        return []                       # rotated or flipped: pixel and page axes differ
    pix = _rgb_pixmap(pdf_page.parent, info["xref"])
    bx = info["bbox"]
    sx, sy = (bx[2] - bx[0]) / pix.width, (bx[3] - bx[1]) / pix.height
    import numpy as np
    from scipy import ndimage
    for dilate in (6, 10, 14, 20, 28):
        lab, comps = _raster_ink_components(pix, dilate)
        total = sum(c[0] for c in comps) or 1
        big_ids = [i for i, c in enumerate(comps) if c[0] >= 0.02 * total]
        if len(big_ids) != sum(len(r) for r in rows_want):
            continue
        big = [comps[i][1] for i in big_ids]
        parts = {k: [b] for k, b in enumerate(big)}
        # A loose piece (a painted letter, a label) joins the drawing whose INK is nearest, not
        # whose box is: Figure 3.1's `(b-iii)` sits under Dictyota's stipe but inside the box
        # of Polysiphonia's spreading branches, and went to (c-ii) by box distance.
        dist = [ndimage.distance_transform_edt(lab != i + 1) for i in big_ids]
        for i, (ink, b) in enumerate(comps):
            if i not in big_ids:
                here = lab == i + 1
                parts[min(range(len(big)), key=lambda k: float(dist[k][here].min()))].append(b)
        boxes = {k: [min(p[0] for p in ps), min(p[1] for p in ps),
                     max(p[2] for p in ps), max(p[3] for p in ps)] for k, ps in parts.items()}
        order = sorted(boxes, key=lambda k: (boxes[k][1] + boxes[k][3]) / 2)
        rows, last = [], None
        for k in order:
            cy = (boxes[k][1] + boxes[k][3]) / 2
            if last is None or cy - last > 0.1 * pix.height:
                rows.append([])
            rows[-1].append(k)
            last = cy
        if [len(r) for r in rows] != [len(r) for r in rows_want]:
            continue
        panels = []
        for got, want in zip(rows, rows_want):
            for k, key in zip(sorted(got, key=lambda k: boxes[k][0]), want):
                x0, y0, x1, y1 = boxes[k]
                panels.append({"label": f"({key})", "key": key,
                               "bbox_pt": [round(bx[0] + x0 * sx, 1), round(bx[1] + y0 * sy, 1),
                                           round(bx[0] + x1 * sx, 1), round(bx[1] + y1 * sy, 1)],
                               "raster": {"xref": info["xref"], "dilate": dilate,
                                          "box_px": boxes[k], "parts_px": parts[k]}})
        return panels
    return []


def raster_panel_image(doc, raster):
    """One raster panel as an RGBA picture: its own drawing's pixels, everything else clear."""
    import numpy as np
    from PIL import Image
    pix = _rgb_pixmap(doc, raster["xref"])
    lab, comps = _raster_ink_components(pix, raster["dilate"])
    mine = [i + 1 for i, (_ink, b) in enumerate(comps) if b in raster["parts_px"]]
    rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    alpha = np.where(np.isin(lab, mine), 255, 0).astype(np.uint8)
    x0, y0, x1, y1 = raster["box_px"]
    return Image.fromarray(np.dstack([rgb, alpha])[y0:y1, x0:x1], "RGBA")


def _vector_ink(pdf_page, area, pw, ph):
    """Boxes of the PDF's own vector drawings standing inside `area` -- measured ink."""
    from extract_page_layout import path_rects
    out = []
    # The page's shared read (see `extract_page_layout.visible_drawings`): a second walk of
    # BIO12L ch01 p014's 1.83 million paths cost four more minutes.
    for r in path_rects(pdf_page):
        if r.width > 0.9 * pw or r.height > 0.9 * ph:
            continue
        b = [r.x0, r.y0, r.x1, r.y1]
        if not (_centre_in(b, area) and _inside(b, area, 0.6 if r.width * r.height > 1 else 0.0)):
            continue
        # a LINE counts by its length: PHY11L ch05 p019's rule at y 77 runs 97-523, its middle
        # falls just inside Fig. 5.12's area, and taken as the figure's ink it stretched the box
        # over exercise 5.4 -- the crop printed the question again over itself
        if r.width * r.height <= 1:
            # (by what it reaches OUT: Fig. 5.15's ground line, PHY11L ch05 p021, pokes a few
            # points past A2's box and is the figure's; that rule ran 200pt out)
            if r.width >= r.height:
                inside = min(r.x1, area[2]) - max(r.x0, area[0])
                if r.width - inside > 100:
                    continue
            else:
                inside = min(r.y1, area[3]) - max(r.y0, area[1])
                if r.height - inside > 100:
                    continue
        out.append(b)
    return out


def _element_from_spans(pdf_page, area, page):
    """A text element built from the PDF spans inside `area`, or None."""
    if pdf_page is None:
        return None
    # WHOLE LINES, NEVER PROSE, NEVER ANOTHER EQUATION'S. Clipped to A2's box, PHY12L ch02
    # p028's (2.65) took `arallel combination of n capacitors` -- the prose line its estimated
    # box sat on, cut at the box's edge -- while its own line, 15pt lower, printed as layer text
    # over it. A2's box is an estimate: with no formula line inside it, the nearest formula line
    # within 36pt (its centre in the box's width) is the one -- PHY12L ch02 p026 put (2.52)'s box 26pt
    # low, on the sentence under it.
    used = page.setdefault("_eq_lines_used", [])
    cands = []
    for b in pdf_page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            t = "".join(sp["text"] for sp in ln["spans"]).strip()
            lb = list(ln["bbox"])
            cx = (lb[0] + lb[2]) / 2
            # (...nor a line of plain WORDS: PHY11O ch07 p016's `L = l_1 + ... = Σ l_i` is
            # artwork, and the nearest line, 34pt down, was `is given by` -- the end of the
            # sentence under it; the formula was set there, over that sentence)
            if (not t or len(re.findall(r"[A-Za-z]{4,}", t)) >= 2
                    or re.fullmatch(r"[A-Za-z]+(?:[ ,]+[A-Za-z]+){2,}[.,:;]?", t)
                    or not area[0] - 4 <= cx <= area[2] + 4
                    or any(abs(u[1] - lb[1]) < 1 and abs(u[0] - lb[0]) < 1 for u in used)):
                continue
            cands.append({"bbox_pt": lb, "text": t,
                          "size": ln["spans"][0]["size"], "font": ln["spans"][0]["font"],
                          "color": "#%06x" % int(ln["spans"][0].get("color") or 0x231f20)})
    lines = [c for c in cands if _centre_in(c["bbox_pt"], area)]
    if not lines:
        acy = (area[1] + area[3]) / 2
        near = sorted(cands, key=lambda c: abs((c["bbox_pt"][1] + c["bbox_pt"][3]) / 2 - acy))
        if near and abs((near[0]["bbox_pt"][1] + near[0]["bbox_pt"][3]) / 2 - acy) <= 36:
            # ...with the rest of ITS row (a formula's scripts and number are lines of their own)
            row = near[0]["bbox_pt"]
            lines = [c for c in cands if min(c["bbox_pt"][3], row[3]) - max(c["bbox_pt"][1], row[1])
                     > 0.4 * min(c["bbox_pt"][3] - c["bbox_pt"][1], row[3] - row[1])]
    if not lines:
        return None
    # ...each with the rest of its row: `Q1 = C1V, Q2 = C2V` beside its `(2.61)` (p028)
    rows_ = [ln["bbox_pt"] for ln in lines]
    lines += [c for c in cands if not any(c is l for l in lines) and any(
        min(c["bbox_pt"][3], r[3]) - max(c["bbox_pt"][1], r[1])
        > 0.4 * min(c["bbox_pt"][3] - c["bbox_pt"][1], r[3] - r[1]) for r in rows_)]
    lines.sort(key=lambda ln: (round(ln["bbox_pt"][3]), ln["bbox_pt"][0]))
    used += [ln["bbox_pt"] for ln in lines]
    text = " ".join(ln["text"] for ln in lines)
    # (in the INK the page prints the formula in: hard-set to black, PHY11O ch10's Points to
    # Ponder formulas `P = Pa + ρgh`, `P - Pa = Pg` printed black in a panel set in cyan)
    _ink = collections.Counter(ln.get("color") or "#231f20" for ln in lines).most_common(1)[0][0]
    if _ink == "#000000":
        _ink = "#231f20"
    el = {"role": "paragraph", "text": text, "column": "body", "size_rel": 1.0,
          "runs": [{"t": text, "b": False, "i": False, "sc": False, "script": None,
                    "color": _ink, "size": lines[0]["size"], "font": lines[0]["font"]}],
          "rebuilt_from": "pdf-spans"}
    _set_union_geometry(el, [{"bbox_pt": ln["bbox_pt"]} for ln in lines], page)
    el["line_count"] = len({round(ln["bbox_pt"][3]) for ln in lines})
    el["line_boxes_pt"] = [{"bbox_pt": ln["bbox_pt"], "text": ln["text"]} for ln in lines]
    return el


def _release_from_figures(els, eq, page):
    """Pull any figure's box back off `eq`, and drop `eq`'s text from its absorbed labels."""
    eb = eq["bbox_pt"]
    key = _norm(eq["text"])
    for f in els:
        if f is eq or f["role"] != "figure" or not _inside(eb, f["bbox_pt"], 0.3):
            continue
        fb = list(f["bbox_pt"])
        if (eb[1] + eb[3]) / 2 > (fb[1] + fb[3]) / 2:
            fb[3] = min(fb[3], eb[1] - 2)          # formula under the diagram
        else:
            fb[1] = max(fb[1], eb[3] + 2)
        if fb[3] - fb[1] > 24:
            _set_union_geometry(f, [{"bbox_pt": fb}], page)
            f.pop("line_count", None)
            f.pop("line_boxes_pt", None)
        f["absorbed_labels"] = [t for t in f.get("absorbed_labels") or [] if _norm(t) != key]


def _slice_runs(runs, a, b):
    """The runs covering characters [a, b) of their concatenated text."""
    out, pos = [], 0
    for r in runs or []:
        t = r.get("t") or ""
        lo, hi = max(a, pos), min(b, pos + len(t))
        if lo < hi:
            out.append(dict(r, t=t[lo - pos:hi - pos]))
        pos += len(t)
    return out


_NUM_LABEL = re.compile(r"^\(?\d{1,2}(?:\.\d{1,2})*[.)]?$")


def repair_cross_column_blocks(layout):
    """Split a PDF block whose lines stand in two different columns, and give each stray line
    back to the block it belongs to.

    PyMuPDF groups lines into blocks by proximity, and on a page with a narrow rail beside the
    measure a line of the rail can join a block of the body. Measured on BIO11L ch05:

      * p002 -- the portrait's name line `Katherine Esau` (x 119-199) sat INSIDE the
        biography's last paragraph (x 258-552), so the caption was lost and the paragraph's box
        was widened across the photograph;
      * p013 -- the last line of the floral-symbols paragraph (x 72-344) joined Figure 5.16's
        caption (x 356-518), so the caption's box ran across the paragraph and the caption's
        own second line, `floral formula`, was left behind as a stray box.

    Lines whose horizontal spans do not overlap are not one block. The block keeps the group
    holding most of its text; each other group becomes its own element, which then joins a
    block directly above or below it in ITS column, or stands alone. Text and runs are cut by
    character offset, so formatting stays on the words it belongs to.
    """
    stats = {"blocks_split": 0, "lines_moved": 0, "rejoined": 0}
    for page in layout["pages"]:
        els = page["elements_in_reading_order"]
        new = []
        for e in els:
            lines = e.get("line_boxes_pt") or []
            # (never a note set sideways: its lines stand side by side by design -- PHY12O ch02
            # p025's three vertical lines were cut apart here and printed one over another)
            if e["role"] not in _TEXT_ROLES or len(lines) < 2 or e.get("rotated"):
                continue
            # One group = lines that overlap horizontally OR share a baseline. The second clause
            # matters: a heading's number and title (`5.1.1` | `Regions of the Root`), a
            # caption's bold label and its text, an exercise's `9.` and its question are
            # separate line records side by side, and splitting them made 25 stray boxes.
            # A bare number beside its line is held by ROW, not baseline: BIO11L ch10 p010's `4.`
            # ends at y 698.7 and `What is G0 (quiescent phase)...` at 701.3 -- the subscript
            # drops the line's bottom 2.6pt -- so the number was cut off, glued onto question 3,
            # and questions 4-16 lost their run.
            def together(a, b, ta="", tb=""):
                if (min(a[2], b[2]) - max(a[0], b[0]) > 0) or abs(a[3] - b[3]) <= 2.5:
                    return True
                if _NUM_LABEL.match(ta) or _NUM_LABEL.match(tb):
                    return min(a[3], b[3]) - max(a[1], b[1]) >= 0.5 * min(a[3] - a[1], b[3] - b[1])
                return False
            groups = []
            for ln in lines:
                hit = [g for g in groups if any(together(ln["bbox_pt"], o["bbox_pt"],
                                                         (ln.get("text") or "").strip(),
                                                         (o.get("text") or "").strip())
                                                for o in g)]
                merged = [ln] + [x for g in hit for x in g]
                groups = [g for g in groups if not any(g is h for h in hit)] + [merged]
            if len(groups) < 2:
                continue
            groups.sort(key=lambda g: -sum(len(ln.get("text") or "") for ln in g))
            text = e.get("text") or ""
            cut = []
            for g in groups[1:]:
                piece = " ".join((ln.get("text") or "").strip() for ln in g)
                at = text.find(piece)
                # A CUT MUST FALL ON A WORD BOUNDARY, at both ends.
                #
                # `find` is happy to match inside a word, and once the element carries the
                # AGENT's text rather than the layer's, the layer's own line often starts
                # mid-word. Measured on PHY11L ch01 p006: the layer's line `ve error in 1.02 g
                # is` matched inside the agent's `...the relati|ve error in 1.02 g is...`, so
                # the paragraph was cut there and the piece re-placed as its own block -- the
                # line printed twice, overlapping, with `relati` left behind. A cut that lands
                # inside a word is not a column boundary; the block is left whole instead.
                # (...at the NEXT occurrence that does, before giving up: PHY12L ch07 p003's
                # footnote piece `T` of `1/T` was first found inside `The`, the block was left
                # whole, and the footnote lost its bold cyan `*`; merged 2026-11-24)
                def _bad(k):
                    if k > 0 and re.alnum(text[k - 1]) and re.alnum(piece[:1]):
                        return True
                    _e = k + len(piece)
                    return _e < len(text) and re.alnum(text[_e:_e + 1]) and re.alnum(piece[-1:])
                # (a piece of a WORD or more only: a formula scrap of one or two characters --
                # that `T` -- is placed as before, and the next standalone `T` was the wrong one)
                if len(piece.strip()) >= 3:
                    while piece and at >= 0 and _bad(at):
                        at = text.find(piece, at + 1)
                if not piece or at < 0:
                    cut = None
                    break
                cut.append((at, at + len(piece), g, piece))
            if not cut:
                continue
            for at, end, g, piece in sorted(cut, key=lambda c: -c[0]):
                stray = {"role": "side_note", "text": piece, "column": e.get("column"),
                         "size_rel": e.get("size_rel", 1.0),
                         "runs": _slice_runs(e.get("runs"), at, end) or [],
                         "split_from_block": True}
                _set_union_geometry(stray, [{"bbox_pt": ln["bbox_pt"]} for ln in g], page)
                stray["line_count"] = len(g)
                stray["line_boxes_pt"] = list(g)
                new.append(stray)
                e["runs"] = _slice_runs(e.get("runs"), 0, at) + _slice_runs(
                    e.get("runs"), end, len(text))
                text = (text[:at].rstrip() + " " + text[end:].lstrip()).strip()
                stats["lines_moved"] += len(g)
            e["text"] = text
            main = groups[0]
            _set_union_geometry(e, [{"bbox_pt": ln["bbox_pt"]} for ln in main], page)
            e["line_count"] = len({round(ln["bbox_pt"][3]) for ln in main})
            e["line_boxes_pt"] = sorted(main, key=lambda ln: ln["bbox_pt"][3])
            stats["blocks_split"] += 1
        # Each stray joins a neighbour in its own column: a block it continues (just below it)
        # or one it heads (just above it).
        for st in new:
            sb = st["bbox_pt"]
            best = None
            for o in els + [x for x in new if x is not st]:
                if o is st or o["role"] not in _TEXT_ROLES or o.get("_merged"):
                    continue
                ob = o["bbox_pt"]
                w = min(sb[2], ob[2]) - max(sb[0], ob[0])
                if w < 0.5 * (sb[2] - sb[0]):
                    continue
                gap = max(sb[1] - ob[3], ob[1] - sb[3])
                if -2 <= gap < 8 and (best is None or gap < best[0]):
                    best = (gap, o)
            if best is None:
                els.append(st)
                continue
            o = best[1]
            first, second = (o, st) if sb[1] >= o["bbox_pt"][1] else (st, o)
            joint = [dict((first.get("runs") or [{}])[-1], t=" ")] if first.get("runs") else []
            o["runs"] = (first.get("runs") or []) + joint + (second.get("runs") or [])
            o["text"] = ((first.get("text") or "") + " " + (second.get("text") or "")).strip()
            lines = (o.get("line_boxes_pt") or []) + st["line_boxes_pt"]
            _set_union_geometry(o, [{"bbox_pt": ln["bbox_pt"]} for ln in lines], page)
            o["line_count"] = len({round(ln["bbox_pt"][3]) for ln in lines})
            o["line_boxes_pt"] = sorted(lines, key=lambda ln: ln["bbox_pt"][3])
            st["_merged"] = True
            stats["rejoined"] += 1
        for st in new:
            st.pop("_merged", None)
    return stats


def _is_sliver(box):
    """An image strip in the bleed, a few points wide, is page edge art and never a figure.
    Measured on BIO11L ch05 p003: an image at x -9..1pt, clipped to a 1pt strip down the left
    edge, came out as a figure that `BOX_OUT_OF_PAGE` failed."""
    return box[2] - box[0] < 4.0 or box[3] - box[1] < 4.0


def _panels_from_hints(pdf_page, hints, pw, ph):
    """Panels where A2 boxed each one (see `_merge_panel_runs`): A2 decides MEMBERSHIP, the PDF
    the geometry. Each panel is the union of the measured ink -- pictures, drawn paths, label
    lines -- whose centre lies in its A2 box, cut to that box. A picture with a transparent
    margin (Figure 1.14 (b) is placed 226 -> 595pt, past the page edge) is cut to its panel.
    Lettered (a), (b) ... in A2's reading order; [] if any panel is empty or two overlap."""
    import pymupdf
    import book_design
    from extract_page_layout import visible_drawings

    def ok(b):
        return not (book_design.is_watermark((b[0] / pw, b[1] / ph, b[2] / pw, b[3] / ph))
                    or (b[2] - b[0]) >= 0.9 * pw)
    ink = [list(i["bbox"]) for i in _page_read(pdf_page, "images") if ok(list(i["bbox"]))]
    ink += [[d["rect"].x0, d["rect"].y0, d["rect"].x1, d["rect"].y1]
            for d in visible_drawings(pdf_page) if ok([d["rect"].x0, d["rect"].y0,
                                                       d["rect"].x1, d["rect"].y1])]
    ink += [list(ln["bbox"]) for blk in _page_read(pdf_page, "dict")["blocks"]
            for ln in blk.get("lines", []) if "".join(s["text"] for s in ln["spans"]).strip()]
    panels = []
    for k, h in enumerate(hints):
        area = [max(0, h[0] - 4), max(0, h[1] - 4), min(pw, h[2] + 4), min(ph, h[3] + 4)]
        bs = [[max(b[0], area[0]), max(b[1], area[1]), min(b[2], area[2]), min(b[3], area[3])]
              for b in ink if _centre_in(b, area)]
        bs = [b for b in bs if b[2] > b[0] and b[3] > b[1]]
        if not bs:
            return []
        panels.append({"label": f"({chr(ord('a') + k)})",
                       "bbox_pt": [round(min(b[0] for b in bs), 1), round(min(b[1] for b in bs), 1),
                                   round(max(b[2] for b in bs), 1), round(max(b[3] for b in bs), 1)]})
    for i, a in enumerate(panels):
        for b in panels[i + 1:]:
            ix = min(a["bbox_pt"][2], b["bbox_pt"][2]) - max(a["bbox_pt"][0], b["bbox_pt"][0])
            iy = min(a["bbox_pt"][3], b["bbox_pt"][3]) - max(a["bbox_pt"][1], b["bbox_pt"][1])
            if ix > 3 and iy > 3:
                return []
    return panels


def _ink_beside_caption(pg, fb, cb):
    """The lowest bottom (pt) of a figure's own ink set BESIDE its narrow caption -- inside the
    figure's width, clear of the caption's sides, level with the caption's line: drawn label
    glyphs (Fig. 2.15's outlined `-q` / `+q`, PHY12LH ch02 p056) or text-layer labels. None when
    there is none, and the caption alone stands in the figure's foot."""
    from extract_page_layout import visible_drawings
    boxes = [[d["rect"].x0, d["rect"].y0, d["rect"].x1, d["rect"].y1] for d in visible_drawings(pg)
             if not d.get("coarse") and d["rect"].width < 60 and d["rect"].height < 60]
    for blk in pg.get_text("dict")["blocks"]:
        for ln in blk.get("lines", []):
            if "".join(s["text"] for s in ln["spans"]).strip():
                boxes.append(list(ln["bbox"]))
    low = None
    for b in boxes:
        if not (fb[0] - 1 <= b[0] and b[2] <= fb[2] + 1 and b[1] >= fb[1]):
            continue
        if not (b[2] < cb[0] - 2 or b[0] > cb[2] + 2):      # (beside the caption, not on it)
            continue
        if b[3] <= cb[1] - 1 or b[1] >= cb[3]:              # (level with the caption's line)
            continue
        low = b[3] if low is None else max(low, b[3])
    return low


def _grow_to_drawn(box, small, others, captions, page_size=None):
    """`box` grown over small drawn shapes within 6pt of it, repeatedly (see the call in
    `apply_agent_figures`). A shape inside another box in `others` is never taken, and the box
    never grows onto a caption it did not already touch: Figure 1.5's labels (BIO12L ch01 p007)
    widened its box onto the end of Figure 1.4's caption, and the captions of the two figures
    were then paired the wrong way round."""
    fb = list(box)
    touching = [c for c in captions if _box_gap(c, fb) <= 0]
    # Never page furniture: a folio tab or band bleeds to the trim, and growing over BIO12L
    # ch02 p010's tab put `35` into Figure 2.10's crop (the render printed `35 35`).
    pw_, ph_ = page_size if page_size else (1e9, 1e9)
    small = [r for r in small if r[0] > 2 and r[1] > 2 and r[2] < pw_ - 2 and r[3] < ph_ - 2]
    grown = True
    while grown:
        grown = False
        for r in small:
            if r[0] >= fb[0] and r[2] <= fb[2] and r[1] >= fb[1] and r[3] <= fb[3]:
                continue
            if _box_gap(r, fb) > 6 or any(_box_gap(r, o) <= 0 for o in others):
                continue
            nb = [min(fb[0], r[0]), min(fb[1], r[1]), max(fb[2], r[2]), max(fb[3], r[3])]
            # ...except its OWN caption, printed under it, when the shape stands clear of it to
            # one side: Fig. 5.12's axis label `x` (PHY11L ch05 p019) hangs under the arrow's
            # tip, level with `Fig. 5.12`, and was left out of the crop. (The render notches the
            # caption out of the crop, `render_exact`.)
            if any(_box_gap(nb, c) <= 0 for c in captions if c not in touching
                   and not (c[1] >= fb[3] - 1 and fb[0] <= (c[0] + c[2]) / 2 <= fb[2]
                            and (r[0] >= c[2] + 2 or r[2] <= c[0] - 2))):
                continue
            fb, grown = nb, True
    return fb


def _merge_panel_runs(blocks):
    """A2 blocks with each run of PANEL boxes of one figure made one figure box.

    A2 normally boxes a whole figure; on BIO12L ch01 p019 and p021 it boxed Figure 1.14 (a) and
    (b), and Figure 1.15 (a) and (b), separately -- two figure blocks, then the one caption. Each
    became a figure of its own, the caption paired with one of them, and the other shipped as
    an unnumbered figure whose crop overlapped its sibling's, so labels printed twice. A run of
    figure blocks is one figure only when the block right after it is a caption naming exactly
    as many lettered panels as the run has boxes; across every A2 read on disk only those two
    pages match. The merged box is split back into its panels by `_panels_from_pdf`.
    """
    out, i = [], 0
    while i < len(blocks):
        j = i
        while (blocks[i].get("kind") == "figure" and j + 1 < len(blocks)
               and blocks[j + 1].get("kind") == "figure"):
            j += 1
        nxt = blocks[j + 1] if j + 1 < len(blocks) else {}
        text = (nxt.get("text") or "").strip()
        letters = set(re.findall(r"\(([a-h])\)", text))
        run = blocks[i:j + 1]
        if (j > i and re.match(r"(Figure|FIGURE|Fig\.)\s*\d+\.\d+", text)
                and len(letters) == len(run) and all(len(b.get("bbox") or []) == 4 for b in run)):
            bs = [b["bbox"] for b in run]
            out.append({**run[0], "bbox": [min(b[0] for b in bs), min(b[1] for b in bs),
                                           max(b[2] for b in bs), max(b[3] for b in bs)],
                        "merged_blocks": [b.get("n") for b in run], "panel_boxes": bs})
        else:
            out.extend(run)
        i = j + 1
    return out


def apply_agent_figures(layout, chapter, steps_dir="steps", pdf_path=None):
    """Make each figure A2 measured ONE element, with its printed labels absorbed into it.

    The extractor finds figures by clustering image blocks and drawing paths, and that goes
    wrong three ways on a diagram-heavy chapter -- measured on BIO11L ch05:

      * a figure SPLITS. Figure 5.12's five placentation diagrams came out as six figures and
        Figure 5.17's six panels as seven; only one of each could pair with the caption, and
        the rest reached the tree as unnumbered figures.
      * a vector figure is MISSED. Figure 5.1 is drawn, not embedded, so no element existed
        and its eleven labels (`Flower`, `Node`, `Primary root` ...) became paragraphs; the
        labels of Figure 5.15 and the panel letters `(a)`..`(f)` sat just outside their
        fragments and became twenty `box` nodes.
      * a figure is INVENTED. Hidden images under the Gynoecium paragraph on p011 clustered
        into a "figure" the page does not print, with the prose drawn over it.

    A2 read the page image and drew one box round each whole figure, labels included. That box
    is an ESTIMATE off a picture, so it only decides MEMBERSHIP: which fragments are one figure
    and which short text is its labels. The element's box stays the union of PDF-measured
    pieces -- fragments, label lines and, for a vector figure, the drawing paths -- so no
    agent-estimated coordinate becomes geometry (LESSONS 0.1).

    It runs BEFORE the text join. Run after it, the join had already claimed Figure 5.12's panel
    letters `(a)`..`(e)` as followers of its caption (the caption says `(a) Marginal ...`), and
    the merged caption box spanned the whole right column. Text A2 kept as a block of its own
    is never absorbed: the agent decided that was running text, and a loose figure box must not
    delete it.

    Each figure and equation element is also stamped with A2's block number, which is what
    `join_agent_special` matches A2S on; without it a page with two figures matched none.
    """
    stats = {"figures_merged": 0, "fragments_absorbed": 0, "labels_absorbed": 0,
             "vector_figures_built": 0, "equations_gathered": 0, "figures_dropped": 0}
    pdf = None
    pdf_path = pdf_path or layout.get("source_pdf")
    for pi, page in enumerate(layout["pages"], 1):
        path = best_a2_path(chapter, pi, steps_dir)
        if not path:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                a2 = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        k = 72.0 / _A2_DPI
        merged = _merge_panel_runs(a2.get("blocks") or [])
        specials = [(b.get("kind"), b.get("n"), [v * k for v in b["bbox"]])
                    for b in merged
                    if b.get("kind") in ("figure", "equation")
                    and len(b.get("bbox") or []) == 4]
        hints = {b.get("n"): [[v * k for v in bb] for bb in b["panel_boxes"]]
                 for b in merged if b.get("panel_boxes")}
        kept_text = {_norm(b.get("text")) for b in (a2.get("blocks") or [])
                     if (b.get("text") or "").strip()}
        pw, ph = page["page_width_pt"], page["page_height_pt"]
        els = page["elements_in_reading_order"]
        gone = set()

        def pdf_page(_pi=pi):
            nonlocal pdf
            if pdf is None and pdf_path:
                import pymupdf
                pdf = pymupdf.open(pdf_path)
            return pdf[_pi - 1] if pdf is not None else None

        kept_all = " ".join(kept_text)
        import extract_page_layout as _epl
        cap_cont = _epl.caption_continuations(els)

        def short_text(i, area):
            e = els[i]
            t = (e.get("text") or "").strip()
            if not (i not in gone and i not in cap_cont
                    and e["role"] not in _NOT_LABEL and e["role"] != "figure"
                    and e.get("a2_block_n") is None and t
                    and _norm(t) not in kept_text and _centre_in(e["bbox_pt"], area)):
                return False
            # A LONGER BLOCK WHOLLY INSIDE A2'S FIGURE BOX, WORDS A2 NEVER READ AS TEXT, IS THE
            # FIGURE'S. Figure 4.9's column heads (`Possibility I ... One long orange and short
            # green chromosome ...`, BIO12L ch04 p016) are one 150-character layer block, so the
            # length limit kept them as a paragraph printed over the artwork. A block holding any
            # prose A2 transcribed is never taken.
            return len(t) <= _LABEL_MAX or (_inside(e["bbox_pt"], area, 0.95)
                                            and _norm(t) not in kept_all)

        for kind, n, raw in specials:
            area = [raw[0] - 4, raw[1] - 4, raw[2] + 4, raw[3] + 4]
            if kind == "equation":
                parts = [i for i in range(len(els)) if short_text(i, area)]
                # A STACKED FRACTION'S GLYPHS ARE BIG, NOT HEADINGS. `rate = δP/δt` (BIO11L ch09
                # p113) sets `P`, `t` and `δ` large, so the extractor typed them section headings
                # and `short_text` skipped them: they became three empty sections and a loose
                # `rate = δ`. A fragment of <= 3 characters inside the equation's box is a part.
                parts += [i for i, e in enumerate(els)
                          if i not in parts and i not in gone and e["role"] == "section_heading"
                          and e.get("a2_block_n") is None
                          and 0 < len((e.get("text") or "").strip()) <= 3
                          and _centre_in(e["bbox_pt"], area)]
                parts.sort(key=lambda i: (els[i]["bbox_pt"][1], els[i]["bbox_pt"][0]))
                # A MARKER IS NO PART OF A FORMULA: PHY11L ch07 p005's (b) equations are drawn,
                # not set, and the only layer text in A2's box was the example's closing `◄` --
                # the formulas were typeset into its 8pt box, tiny, over the paragraph below.
                parts = [i for i in parts if re.search(r"[A-Za-z0-9]", els[i].get("text") or "")]
                if not parts:
                    # `_absorb_figure_labels` reaches 14pt round a figure, so a formula set
                    # under its diagram is taken as a label -- Figure 5.16's floral formula on
                    # BIO11L ch05 p013 was, and its A2S transcription then had nowhere to land.
                    # Rebuild it from the PDF's own spans and pull the figure back off it.
                    eq = _element_from_spans(pdf_page(), area, page)
                    # ...nor is a span far smaller than the formula A2 boxed (the same marker,
                    # found again among the PDF's spans)
                    if eq is not None and eq.get("bbox_pt") and (
                            (eq["bbox_pt"][2] - eq["bbox_pt"][0]) < 0.25 * (raw[2] - raw[0])
                            and (eq["bbox_pt"][3] - eq["bbox_pt"][1]) < 0.25 * (raw[3] - raw[1])):
                        eq = None
                    if eq is None:
                        # A FORMULA DRAWN AS PATHS has no text at all: the Lyases reaction
                        # (BIO11L ch09 p117) is vector art, so nothing was found and A2S's
                        # transcription had nowhere to land -- JSON and MD lost it and the page
                        # showed an empty tint box. An element at A2's measured box takes it.
                        eq = {"role": "paragraph", "text": "", "runs": [], "column": "body",
                              "size_rel": 1.0, "rebuilt_from": "a2-box"}
                        _set_union_geometry(eq, [{"bbox_pt": list(raw)}], page)
                    els.append(eq)
                    _release_from_figures(els, eq, page)
                    parts = [len(els) - 1]
                eq = els[parts[0]]
                _set_union_geometry(eq, [els[i] for i in parts], page)
                eq["text"] = " ".join((els[i].get("text") or "").strip() for i in parts)
                # The RUNS too: the node's body is built from them, so joining only the text
                # kept the first line and dropped the rest -- BIO11L ch09 p114 printed
                # `Glucose → 2 Pyruvic acid` without the `C6H12O6 + O2 → ...` line under it.
                if len(parts) > 1 and all(els[i].get("runs") for i in parts):
                    runs = []
                    for i in parts:
                        if runs:
                            runs.append(dict(runs[-1], t=" "))
                        runs += els[i]["runs"]
                    eq["runs"] = runs
                eq["role"] = "paragraph"
                eq["a2_block_n"] = n
                eq["a2_kind"] = "equation"
                gone.update(parts[1:])
                stats["equations_gathered"] += 1
                continue
            members = [i for i, e in enumerate(els) if i not in gone and e["role"] == "figure"
                       and not _is_sliver(e["bbox_pt"]) and _inside(e["bbox_pt"], area, 0.5)]
            labels = [i for i in range(len(els)) if short_text(i, area)]
            # THE PDF'S OWN PICTURES INSIDE A2'S BOX ARE PART OF THE FIGURE. The extractor's
            # fragment for Figure 4.20 (BIO11L ch04 p012) stopped at the seahorse's middle, so
            # the union of fragments cropped half a seahorse and half a fish. The embedded
            # images are measured, so taking them keeps the box a measurement (LESSONS 0.1).
            # NEVER THE WATERMARK: it is an image too, a third of the page, and lies inside a
            # big figure's box -- taking it stretched Figure 3.2 (BIO11L ch03 p006) up over the
            # prose above it, so the crop printed two lines of body text.
            import book_design
            pg = pdf_page()
            images = []
            if pg is not None:
                for info in _page_read(pg, "images"):
                    b = list(info["bbox"])
                    if (b[2] - b[0]) < 0.9 * pw and (b[3] - b[1]) < 0.9 * ph \
                            and not book_design.is_watermark((b[0] / pw, b[1] / ph,
                                                              b[2] / pw, b[3] / ph)) \
                            and _inside(b, area, 0.8):
                        images.append(b)
            # With the pictures measured, a fragment only HALF inside A2's box is not artwork to
            # take geometry from: Figure 4.20's reached x 457pt, across the gutter into the
            # prose. It is still absorbed (it is this figure's debris, not another figure), it
            # just does not widen the box. When EVERY fragment is loose the figure is rebuilt
            # from the pictures -- that fragment had swallowed the heading `4.2.11.3 Class --
            # Osteichthyes` as a "label", which is where its width came from.
            loose = []
            if images:
                loose = [i for i in members if not _inside(els[i]["bbox_pt"], area, 0.8)]
                members = [i for i in members if i not in loose]
            # ...and with no pictures, a fragment reaching into ANOTHER figure A2 boxed is two
            # figures clustered as one: PHY11L ch06 p022's fragment ran from Fig. 6.26 across the
            # gutter into Fig. 6.27, Fig. 6.26 took it whole, and its crop printed the right
            # column's `Answer` a second time over the live heading. Its own ink is taken back
            # from A2's box below (`loose`).
            elif pg is not None:
                # (...or into an EQUATION A2 boxed: PHY11O ch07 p035's Fig. 7.38 clustered with the
                # radical signs of `v_sphere = √(2gh/(1+2/5)) = √(10gh/7)` across the gutter, its
                # crop printed the empty roots there, and the formula was set after the figure)
                other_figs = [[r[0] - 4, r[1] - 4, r[2] + 4, r[3] + 4]
                              for k_, n_, r in specials if k_ in ("figure", "equation") and n_ != n]
                loose = [i for i in members if not _inside(els[i]["bbox_pt"], area, 0.8)
                         and any(min(els[i]["bbox_pt"][2], o[2]) - max(els[i]["bbox_pt"][0], o[0]) > 4
                                 and min(els[i]["bbox_pt"][3], o[3]) - max(els[i]["bbox_pt"][1], o[1]) > 4
                                 for o in other_figs)]
                members = [i for i in members if i not in loose]
            pieces = [els[i]["bbox_pt"] for i in members + labels] + images
            # PRINTED WORDS IN A2'S BOX THAT NO TEXT BLOCK HOLDS ARE THIS FIGURE'S LABELS. The
            # extractor can file a label under another cluster: `Central dogma` (BIO12L ch05
            # p082) went into a page-wide cluster's absorbed labels, so no element was left to
            # take, and the rebuilt figure's crop cut the label in half.
            if pg is not None:
                import pymupdf
                held = [e["bbox_pt"] for j, e in enumerate(els) if j not in gone and j not in labels
                        and e["role"] != "figure" and (e.get("text") or "").strip()
                        and e.get("bbox_pt")]
                pieces += [list(w[:4]) for w in pg.get_text("words", clip=pymupdf.Rect(*raw))
                           if _inside(list(w[:4]), raw, 0.9)
                           and not any(_centre_in(list(w[:4]), t) for t in held)]
            if loose and pg is not None:
                # A loose fragment's DRAWN artwork goes with it unless taken back here: Figure
                # 1.14 (a) (BIO12L ch01 p019) is vector paths, the fragment holding it ran off the
                # page, and the figure rebuilt from images alone lost the whole of panel (a).
                pieces += [b for b in _vector_ink(pg, area, pw, ph)
                           if not book_design.is_watermark((b[0] / pw, b[1] / ph,
                                                            b[2] / pw, b[3] / ph))
                           # nor page furniture: a tab or band bleeds to the trim
                           and b[0] > 2 and b[1] > 2 and b[2] < pw - 2 and b[3] < ph - 2]
            gone.update(loose)
            loose_labels = [t for i in loose for t in (els[i].get("absorbed_labels") or [])]
            if members:
                fig = els[members[0]]
            elif loose and images:
                fig = {"role": "figure", "runs": [], "text": "", "column": "body",
                       "size_rel": 1.0, "figure_box_src": "a2-membership+pdf-images"}
                els.append(fig)
                # The loose fragment's labels go with it; their printed words, measured off the
                # page inside A2's box, keep `(a)` `(b)` under the pictures inside the crop.
                import pymupdf
                # A word inside a text block still on the page is that block's -- the caption
                # under Figure 4.20 also prints `(a)` and `(b)`.
                want = {w for t in loose_labels for w in t.split()}
                texts = [e["bbox_pt"] for j, e in enumerate(els) if j not in gone
                         and e["role"] in _TEXT_ROLES and e.get("bbox_pt")]
                pieces += [list(w[:4]) for w in pg.get_text("words", clip=pymupdf.Rect(*area))
                           if w[4] in want and _centre_in(list(w[:4]), area)
                           and not any(_centre_in(list(w[:4]), t) for t in texts)]
            else:
                # A FIGURE WITH NO FRAGMENT AND NO LABEL IS STILL A FIGURE. Figure 4.1(a)'s
                # starfish (BIO11L ch04 p002) is drawn, unlabelled, and the extractor made no
                # element for it; returning here on "no members, no labels" left its caption to
                # pair with the crab below it, and every caption on the page slid one down.
                ink = _vector_ink(pg, area, pw, ph) if pg is not None else []
                if not ink and not pieces:
                    continue            # nothing measured to build a box from
                pieces += ink
                fig = {"role": "figure", "runs": [], "text": "", "column": "body",
                       "size_rel": 1.0, "figure_box_src": "a2-membership+vector-ink"}
                els.append(fig)
                stats["vector_figures_built"] += 1
            _set_union_geometry(fig, [{"bbox_pt": b} for b in pieces], page)
            # THE FIGURE'S OWN INK INSIDE A2'S BOX: the PDF's paths, never one crossing a printed
            # text LINE (prose, a caption and its tint), never page furniture (watermark, a shape
            # touching the trim) or another figure's ink. Read lazily -- a dense page is 160,000
            # paths -- and only for a figure the measurement left short of A2's box.
            _ink = []

            def own_ink():
                if not _ink:
                    lines = [ln["bbox"] for blk in _page_read(pg, "dict")["blocks"]
                             for ln in blk.get("lines", [])
                             if "".join(s["text"] for s in ln["spans"]).strip()]
                    others = [e["bbox_pt"] for j, e in enumerate(els)
                              if e["role"] == "figure" and e is not fig and j not in gone
                              and j not in members]

                    import numpy as np
                    cand = [b for b in _vector_ink(pg, area, pw, ph)
                            if b[0] > 2 and b[1] > 2 and b[2] < pw - 2 and b[3] < ph - 2
                            and not book_design.is_watermark(
                                (b[0] / pw, b[1] / ph, b[2] / pw, b[3] / ph))]
                    if cand:
                        # Vectorised: a dense page holds 160,000 paths against ~60 text lines.
                        B = np.asarray(cand, float)
                        keep = np.ones(len(B), bool)
                        for o in lines:
                            keep &= ~((np.minimum(B[:, 2], o[2]) - np.maximum(B[:, 0], o[0]) > 0.5)
                                      & (np.minimum(B[:, 3], o[3]) - np.maximum(B[:, 1], o[1]) > 0.5))
                        cx, cy = (B[:, 0] + B[:, 2]) / 2, (B[:, 1] + B[:, 3]) / 2
                        for o in others:
                            keep &= ~((o[0] <= cx) & (cx <= o[2]) & (o[1] <= cy) & (cy <= o[3]))
                        cand = B[keep].tolist()
                    _ink.append(cand)
                return _ink[0]
            # A FIGURE MEASURED AT A FRACTION OF A2'S BOX IS RE-MEASURED FROM ITS INK. Both Figure
            # 4.13s of BIO12L ch04 are vector drawings with OUTLINED labels (no text layer), set
            # inside a paragraph that wraps round them; the paragraph's block box covers the
            # drawing, so the extractor's prose veto threw most of each cluster away -- the
            # honey-bee chart kept its right third (p021), the pedigree key its last two symbols
            # (p022). When the measured box covers under 60% of A2's, the figure is its own ink
            # inside A2's box, and the measured box is held inside A2's.
            fb = fig["bbox_pt"]
            a2_area = (raw[2] - raw[0]) * (raw[3] - raw[1])
            cover = (max(0.0, min(fb[2], raw[2]) - max(fb[0], raw[0]))
                     * max(0.0, min(fb[3], raw[3]) - max(fb[1], raw[1])))
            if pg is not None and a2_area > 0 and cover < 0.6 * a2_area and own_ink():
                held = [max(fb[0], area[0]), max(fb[1], area[1]),
                        min(fb[2], area[2]), min(fb[3], area[3])]
                keep = ([held] if held[2] > held[0] and held[3] > held[1] else []) + own_ink()
                _set_union_geometry(fig, [{"bbox_pt": b} for b in keep], page)
                stats["undersized_regrown"] = stats.get("undersized_regrown", 0) + 1
            # A FIGURE NEVER TAKES THE PAGE'S HEADER BAND. PHY12O ch12 p018's Fig. 12.10 cluster ran
            # from the sheet's top edge (the grey `Atoms` header box) down to the orbit drawing;
            # A2's box starts at y 113. The crop printed the header box empty and the live header
            # text was lost under it. A figure reaching 40pt+ above A2's top, from the page's
            # head, is cut at A2's top; the band above is header art, its words the header.
            if (_bd12.phy12_fixes(chapter) and pg is not None
                    and fig["bbox_pt"][1] < 0.06 * ph and raw[1] - fig["bbox_pt"][1] > 40):
                fb = list(fig["bbox_pt"])
                cut = raw[1] - 4
                hb_ = [fb[0], fb[1], fb[2], cut - 2]
                els.append({"role": "page_furniture", "furniture": "header art",
                            "furniture_reason": "figure-head-band",
                            "bbox_pt": [round(v, 1) for v in hb_],
                            "bbox": [round(hb_[0] / pw, 4), round(hb_[1] / ph, 4),
                                     round(hb_[2] / pw, 4), round(hb_[3] / ph, 4)]})
                for blk_ in pg.get_text("dict")["blocks"]:
                    for ln_ in blk_.get("lines", []):
                        t_ = "".join(s_["text"] for s_ in ln_["spans"]).strip()
                        if not t_ or not _centre_in(list(ln_["bbox"]), hb_):
                            continue
                        s0 = ln_["spans"][0]
                        rh = {"role": "running_header", "text": t_, "column": "body", "size_rel": 1.0,
                              "rebuilt_from": "pdf-spans",
                              "runs": [{"t": t_, "b": False, "i": False, "sc": False, "script": None,
                                        "size": s0["size"], "font": s0["font"],
                                        "color": "#%06x" % int(s0.get("color") or 0x231f20)}]}
                        _set_union_geometry(rh, [{"bbox_pt": list(ln_["bbox"])}], page)
                        rh["line_count"] = 1
                        els.append(rh)
                _set_union_geometry(fig, [{"bbox_pt": [fb[0], cut, fb[2], fb[3]]}], page)
                stats["figures_cut_below_header"] = stats.get("figures_cut_below_header", 0) + 1
            # THE HEAD ZONE'S INK. The figure finder skips every drawing lying wholly in the head
            # zone (top 13%), so a figure starting there loses its top: Figure 2.9 (BIO12L ch02
            # p009, a coarse page read as a 4pt grid) its top rule and LH peak; Figure 4.1's
            # outlined column heads `Character  Dominant trait  Recessive trait` (ch04 p004) and
            # Figure 4.3's parental tier (p006), both path by path. When the box stops more than
            # 10pt below A2's top it is extended up to the ink inside A2's box -- the coarse grid
            # on a coarse page, the figure's own paths otherwise -- never past A2's top, so the
            # header band above is not taken.
            if pg is not None:
                from extract_page_layout import visible_drawings as _vd
                fb = fig["bbox_pt"]
                if fb[1] - area[1] > 10:
                    coarse = [[r.x0, r.y0, r.x1, r.y1] for d in _vd(pg) if d.get("coarse")
                              for r in (d["rect"],)]
                    top = [b[1] for b in (coarse or own_ink())
                           if area[0] <= (b[0] + b[2]) / 2 <= area[2]
                           and area[1] <= (b[1] + b[3]) / 2 < fb[1]]
                    if top:
                        _set_union_geometry(
                            fig, [{"bbox_pt": [fb[0], max(area[1], min(top)), fb[2], fb[3]]}],
                            page)
                        stats["tops_extended"] = stats.get("tops_extended", 0) + 1
                # ...and SIDEWAYS, the same way: PHY12L ch04 p002's Figure 4.1 was measured from
                # panel (b) on (x 293), A2's box starts at 237, and panel (a) -- compass needles
                # round a dot, all vector ink -- was left out of the crop. The box takes the
                # figure's own ink inside A2's box on its rows, never past A2's sides.
                fb = fig["bbox_pt"]
                if fb[0] - area[0] > 10 or area[2] - fb[2] > 10:
                    side = [b for b in own_ink()
                            if area[0] <= b[0] and b[2] <= area[2]
                            and min(b[3], fb[3]) - max(b[1], fb[1]) > 0
                            and (b[2] <= fb[0] or b[0] >= fb[2])]
                    if len(side) >= 3:
                        nb = [min([fb[0]] + [b[0] for b in side]), fb[1],
                              max([fb[2]] + [b[2] for b in side]), fb[3]]
                        _set_union_geometry(fig, [{"bbox_pt": nb}], page)
                        stats["sides_extended"] = stats.get("sides_extended", 0) + 1
                # ...and DOWN, when the figure's own lines run out of its box: PHY12O ch03
                # p036's Fig. 3.30 was measured to its diamond (y 311); the wires from A and C
                # run on to the battery loop at 349-363, inside A2's box (to 371), and the crop
                # printed the network with no cell. Only ink a line CROSSING the lower edge ties
                # to the figure is taken, and never past A2's bottom.
                fb = fig["bbox_pt"]
                if area[3] - fb[3] > 10:
                    ink_ = [b for b in own_ink()
                            if area[0] <= (b[0] + b[2]) / 2 <= area[2] and b[3] <= area[3] + 4]
                    cross = [b for b in ink_ if b[1] < fb[3] - 2 and b[3] > fb[3] + 5
                             and fb[0] - 2 <= b[0] and b[2] <= fb[2] + 2]
                    if cross:
                        low = max(b[3] for b in cross)
                        below = [b for b in ink_ if fb[3] < (b[1] + b[3]) / 2 <= low + 16]
                        if below:
                            nb = [min([fb[0]] + [b[0] for b in below]), fb[1],
                                  max([fb[2]] + [b[2] for b in below]),
                                  max([fb[3]] + [b[3] for b in below])]
                            _set_union_geometry(fig, [{"bbox_pt": nb}], page)
                            stats["bottoms_extended"] = stats.get("bottoms_extended", 0) + 1
            # A FIGURE STOPS AT ITS PANEL'S SIDE BAR. PHY12L ch02 p009's Figure 2.8 sits in the
            # Example 2.3 panel; its measured box ran on across the panel's blue bar to the
            # margin's PHYSICS logo, and the crop printed the logo and the start of the margin
            # note a second time. A tall filled bar that A2's box stays clear of, beside the
            # figure, is where the figure ends.
            if pg is not None:
                from extract_page_layout import visible_drawings as _vd2
                fb0 = list(fig["bbox_pt"])
                fb = list(fb0)
                cuts = []
                _drw = _vd2(pg)
                for d in _drw:
                    r = d["rect"]
                    if not d.get("fill") or not (4 <= r.width < 30 and r.height >= 100):
                        continue
                    if min(r.y1, fb[3]) - max(r.y0, fb[1]) < 0.5 * (fb[3] - fb[1]):
                        continue
                    if raw[2] - 2 <= r.x0 < fb[2]:
                        fb[2] = r.x0 - 1
                        cuts.append((r.x1 + 1, fb0[2] + 60))
                    elif fb[0] < r.x1 <= raw[0] + 2:
                        fb[0] = r.x1 + 1
                        cuts.append((fb0[0] - 60, r.x0 - 1))
                if fb != fb0 and fb[2] > fb[0]:
                    _set_union_geometry(fig, [{"bbox_pt": fb}], page)
                    stats["figures_held_to_panel"] = stats.get("figures_held_to_panel", 0) + 1
                    # ...and the ink cut off past the bar is a picture of its own: there it was
                    # the margin's PHYSICS logo, which A2 never listed and which printed only
                    # inside Figure 2.8's crop (60pt past the box: the logo ran on to x 510, the
                    # fragment that took it stopped at 469)
                    for cx0, cx1 in cuts:
                        ink = [[d["rect"].x0, d["rect"].y0, d["rect"].x1, d["rect"].y1] for d in _drw
                               if cx0 <= (d["rect"].x0 + d["rect"].x1) / 2 <= cx1
                               and fb0[1] - 2 <= (d["rect"].y0 + d["rect"].y1) / 2 <= fb0[3] + 2
                               and d["rect"].width < 120 and d["rect"].height < 120]
                        if len(ink) >= 3:
                            art = {"role": "figure", "text": "", "runs": [], "column": "body",
                                   "size_rel": 1.0, "figure_box_src": "cut-off-at-panel-bar"}
                            _set_union_geometry(art, [{"bbox_pt": b} for b in ink], page)
                            els.append(art)
                            stats["panel_cut_art"] = stats.get("panel_cut_art", 0) + 1
            fig.pop("line_count", None)
            fig.pop("line_boxes_pt", None)
            # A label that A2 kept as a block of its own is running text, not a label -- the
            # same rule `short_text` applies to candidates, applied to what the extractor had
            # already absorbed before this pass ran.
            fig["absorbed_labels"] = [t for t in (fig.get("absorbed_labels") or []) + loose_labels + [
                " ".join(els[i].get("absorbed_labels") or []) for i in members[1:]] + [
                (els[i].get("text") or "").strip() for i in labels]
                if t and _norm(t) not in kept_text]
            fig.setdefault("figure_box_src", "a2-membership")
            fig["a2_block_n"] = n
            if hints.get(n):
                fig["panel_hints"] = hints[n]
            gone.update(members[1:])
            gone.update(labels)
            stats["figures_merged"] += 1 if len(members) > 1 else 0
            stats["fragments_absorbed"] += max(0, len(members) - 1)
            stats["labels_absorbed"] += len(labels)

        # A figure A2 did not see, that is a bleed sliver or lies under the page's prose, is not
        # artwork the page prints.
        fig_areas = [raw for kind, _, raw in specials if kind == "figure"]
        # (...or a shorter layer piece whose words A2 read as TEXT: PHY11L ch06 p012's Example
        # 6.4 box is two pieces, `Example 6.4 Find the scalar and vector` and `products of two
        # vectors. a = and b =`, both under the bar; the drawn hats of its unit vectors clustered
        # into a "figure" over them, and its crop printed white bars over the example)
        # (by its WORDS: the layer drops what is drawn -- `products of two vectors. a = and b =`
        # has no vectors -- so the piece is A2's text when every word of it is in one A2 block)
        kept_words = [set(re.findall(r"[a-z]{2,}", t)) for t in kept_text]

        def _a2_read(t):
            w = re.findall(r"[a-z]{2,}", _norm(t))
            return len(w) >= 3 and any(set(w) <= kw for kw in kept_words)
        # (by its printed LINES where the layer keeps them, not its box: a biography set round its
        # portrait -- PHY11O ch09 p003's Robert Hooke -- has the portrait inside its box and no
        # line over it, and the portrait was dropped as "under prose")
        prose = []
        for e in els:
            if not (e["role"] in _TEXT_ROLES
                    and (len((e.get("text") or "").strip()) > _LABEL_MAX
                         or (len((e.get("text") or "").strip()) >= 12 and _a2_read(e.get("text"))))):
                continue
            _lb = ([list(b) for b, t in (e.get("_lines") or []) if (t or "").strip()]
                   or [list(x["bbox_pt"]) for x in (e.get("line_boxes_pt") or [])
                       if x.get("bbox_pt") and (x.get("text") or "").strip()])
            prose += _lb if len(_lb) >= 2 else [e["bbox_pt"]]

        def _under_prose(b):
            area_ = max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)
            cov = sum(max(0.0, min(b[2], t[2]) - max(b[0], t[0]))
                      * max(0.0, min(b[3], t[3]) - max(b[1], t[1])) for t in prose)
            return any(_inside(b, t, 0.3) for t in prose) or cov >= 0.4 * area_
        # A PHOTOGRAPH NO FIGURE HOLDS is a picture of its own: PHY12L ch07 p003's portrait of
        # Westinghouse is an embedded image that formed no cluster and that A2 never listed --
        # its panel printed an empty frame. A photo-sized image, clear of the text and of every
        # figure, is kept at its own box.
        if pdf_page() is not None:
            import book_design as _bd_ph
            _figs_now = [e["bbox_pt"] for j, e in enumerate(els) if j not in gone
                         and e["role"] == "figure" and e.get("bbox_pt")]
            for info in _page_read(pdf_page(), "images_x"):
                c = [max(info["bbox"][0], 0.0), max(info["bbox"][1], 0.0),
                     min(info["bbox"][2], pw), min(info["bbox"][3], ph)]
                iw, ih = c[2] - c[0], c[3] - c[1]
                if not (0.08 * pw <= iw < 0.5 * pw and 0.08 * ph <= ih < 0.5 * ph):
                    continue
                if _bd_ph.is_watermark((c[0] / pw, c[1] / ph, c[2] / pw, c[3] / ph)):
                    continue
                if _under_prose(c) or any(
                        max(0.0, min(c[2], f[2]) - max(c[0], f[0]))
                        * max(0.0, min(c[3], f[3]) - max(c[1], f[1])) > 0.3 * iw * ih
                        for f in _figs_now):
                    continue
                # ...and never one the page PAINTS OVER: PHY12L ch10 p012 keeps a copy of Figure
                # 10.13's picture under the Young panel, whose blue fill is drawn after it -- the
                # book shows the panel, and the crop of that place printed the biography's last
                # lines a second time over the live text
                if _painted_over(pdf_page(), c) or _blank_image(pdf_page(), info.get("xref"), c):
                    continue
                ph_ = {"role": "figure", "text": "", "runs": [], "column": "body",
                       "size_rel": 1.0, "figure_box_src": "photo-in-dropped-cluster"}
                _set_union_geometry(ph_, [{"bbox_pt": c}], page)
                els.append(ph_)
                _figs_now.append(c)
                stats["photos_unlisted"] = stats.get("photos_unlisted", 0) + 1
        for i, e in enumerate(els):
            if i in gone or e["role"] != "figure" or e.get("a2_block_n") is not None:
                continue
            # (the ink cut off a figure at its panel's bar is printed art, measured: kept)
            if e.get("figure_box_src") in ("cut-off-at-panel-bar", "photo-in-dropped-cluster"):
                continue
            b = e["bbox_pt"]
            # 0.5, not "any overlap": p011's invented figure reaches 26% into Figure 5.12's box.
            unseen = not any(_inside(b, a, 0.5) for a in fig_areas)
            # A CLUSTER THAT SWALLOWED A BIOGRAPHY IS ITS PORTRAIT. PHY12O ch10 p005's rail runs
            # from the header band through Huygens' portrait and his biography (x 350-514, y
            # 0-551); A2 boxed no figure there, the cluster stood, and its crop was drawn over the
            # biography -- the text cut out of it as a hole, the rail printed a blank panel. An
            # unlisted cluster holding an A2 text block is cut to the photographs inside it.
            if unseen and _bd12.phy12_fixes(chapter) and pdf_page() is not None:
                held_txt = [t for t in els if t is not e and t.get("role") in _TEXT_ROLES
                            and t.get("bbox_pt") and len(re.findall(r"[A-Za-z]{3,}", t.get("text") or "")) >= 20
                            and _inside(t["bbox_pt"], b, 0.6)]
                # (...and the biography's words absorbed into the cluster as its "labels")
                if not held_txt and len(re.findall(r"[A-Za-z]{3,}", " ".join(e.get("absorbed_labels") or []))) >= 20:
                    held_txt = [{"bbox_pt": [0, 0, 0, 0]}]
                if held_txt:
                    photos = []
                    for info in pdf_page().get_image_info():
                        c = [max(info["bbox"][0], 0.0), max(info["bbox"][1], 0.0),
                             min(info["bbox"][2], pw), min(info["bbox"][3], ph)]
                        iw, ih = c[2] - c[0], c[3] - c[1]
                        if (0.08 * pw <= iw < 0.6 * pw and 0.08 * ph <= ih < 0.6 * ph
                                and _inside(c, b, 0.8)
                                and not any(_inside(c, t["bbox_pt"], 0.3) for t in held_txt)):
                            photos.append(c)
                    if photos:
                        # (...and what it held ABOVE the portrait is the page's header band --
                        # the rail's grey `Wave Optics` box, drawn by nothing else on that page:
                        # kept as header art, cut and printed in place)
                        top = min(c[1] for c in photos)
                        if top - b[1] >= 30:
                            hb_ = [b[0], b[1], b[2], top - 4]
                            els.append({"role": "page_furniture", "furniture": "header art",
                                        "furniture_reason": "cluster-head-above-portrait",
                                        "bbox_pt": [round(v, 1) for v in hb_],
                                        "bbox": [round(hb_[0] / pw, 4), round(hb_[1] / ph, 4),
                                                 round(hb_[2] / pw, 4), round(hb_[3] / ph, 4)]})
                            # (...and its words -- `Wave Optics` -- the running header, which
                            # the cluster had taken as a label and the crop is cut without)
                            for blk_ in pdf_page().get_text("dict")["blocks"]:
                                for ln_ in blk_.get("lines", []):
                                    t_ = "".join(s_["text"] for s_ in ln_["spans"]).strip()
                                    if not t_ or not _centre_in(list(ln_["bbox"]), hb_):
                                        continue
                                    s0 = ln_["spans"][0]
                                    rh = {"role": "running_header", "text": t_, "column": "body",
                                          "size_rel": 1.0, "rebuilt_from": "pdf-spans",
                                          "runs": [{"t": t_, "b": False, "i": False, "sc": False,
                                                    "script": None, "size": s0["size"], "font": s0["font"],
                                                    "color": "#%06x" % int(s0.get("color") or 0x231f20)}]}
                                    _set_union_geometry(rh, [{"bbox_pt": list(ln_["bbox"])}], page)
                                    rh["line_count"] = 1
                                    els.append(rh)
                        _set_union_geometry(e, [{"bbox_pt": c} for c in photos], page)
                        e["figure_box_src"] = "portrait-of-biography"
                        stats["portraits_cut_from_clusters"] = stats.get("portraits_cut_from_clusters", 0) + 1
                        continue
            # AN ORNAMENT IS NOT A FIGURE. The summary and exercises pages of BIO12L ch01 (p023,
            # p024) carry a narrow decorative strip beside the text, 0.085 of the page wide; A2
            # read both pages and boxed no figure, yet each shipped as an unnumbered figure.
            ornament = (unseen and (b[2] - b[0]) < 0.12 * pw
                        and not (e.get("absorbed_labels") or []))
            # ...nor a cluster that A2's own figure CORRECTS: PHY12O ch07 p003's extractor figure
            # ran from the equations at y 363 down through Figure 7.3 -- equations and a margin
            # tab absorbed as its labels -- and, kept beside A2's tight box for the figure, it
            # took the caption and hid `To express ac power ...` inside its crop
            def _ov(p, q):
                return (max(0.0, min(p[2], q[2]) - max(p[0], q[0]))
                        * max(0.0, min(p[3], q[3]) - max(p[1], q[1])))
            superseded = unseen and any(
                _ov(b, a) >= 0.3 * max((a[2] - a[0]) * (a[3] - a[1]), 1e-6) for a in fig_areas)
            if _is_sliver(b) or ornament or (unseen and _under_prose(b)) or superseded:
                e["role"] = "page_furniture"
                e["furniture_reason"] = ("sliver" if _is_sliver(b) else "ornament" if ornament
                                         else "not-a-printed-figure")
                if ornament and not _is_sliver(b):
                    e["furniture"] = "ornament"      # still printed: cut and drawn as page art
                stats["figures_dropped"] += 1
                # ...AND AN ORNAMENT INSIDE A DROPPED CLUSTER IS STILL PRINTED. BIO12L ch06 p017's
                # leaf strip (an image 0.084 of the page wide) clustered with the Summary box's
                # frame into one 0.71-wide "figure"; A2 boxed no figure there, the cluster was
                # dropped as not-a-printed-figure, and the strip went with it. A narrow embedded
                # image mostly inside the dropped box is kept, at its own (page-clipped) rect.
                if not ornament and not _is_sliver(b) and pdf_page() is not None:
                    for xref, *_ in pdf_page().get_images(full=True):
                        for r in pdf_page().get_image_rects(xref):
                            c = [max(r.x0, 0.0), max(r.y0, 0.0), min(r.x1, pw), min(r.y1, ph)]
                            iw, ih = c[2] - c[0], c[3] - c[1]
                            # ...and a PHOTOGRAPH in it, clear of the text, is a picture of its
                            # own: PHY12L ch04 p002's portrait of Oersted clustered with its
                            # biography panel's fill, the cluster was dropped, and the panel
                            # printed empty above the biography
                            if (iw >= 0.08 * pw and ih >= 0.08 * ph and iw < 0.5 * pw
                                    and ih < 0.5 * ph and not _under_prose(c)
                                    and (max(0.0, min(c[2], b[2]) - max(c[0], b[0]))
                                         * max(0.0, min(c[3], b[3]) - max(c[1], b[1])))
                                    >= 0.8 * iw * ih):
                                ph_ = {"role": "figure", "text": "", "runs": [], "column": "body",
                                       "size_rel": 1.0, "figure_box_src": "photo-in-dropped-cluster"}
                                _set_union_geometry(ph_, [{"bbox_pt": c}], page)
                                els.append(ph_)
                                continue
                            if not (0 < iw < 0.12 * pw and ih > 3 * iw):
                                continue
                            ov = (max(0.0, min(c[2], b[2]) - max(c[0], b[0]))
                                  * max(0.0, min(c[3], b[3]) - max(c[1], b[1])))
                            if ov < 0.5 * iw * ih:
                                continue
                            orn = {"role": "page_furniture", "furniture": "ornament",
                                   "furniture_reason": "ornament",
                                   "bbox_pt": [round(v, 1) for v in c],
                                   "bbox": [round(c[0] / pw, 4), round(c[1] / ph, 4),
                                            round(c[2] / pw, 4), round(c[3] / ph, 4)]}
                            els.append(orn)
        # THE MARGIN BADGE IS PRINTED ART. The old Class 12 physics book stands a `PHYSICS` logo
        # over each margin web link: a rounded tint square (~26pt) with the word drawn on it as
        # glyph outlines. The tint went into the page's decor, the outlines were no figure (A2
        # boxed none, the extractor made no cluster), and the render printed a bare blue square
        # (PHY12O ch02 p025, ch03 p025, ch04 p009). A rounded fill 15-45pt square, clear of every
        # figure, with three or more dark glyph-sized fills on it, is kept as an ornament.
        if _bd12.phy12_fixes(chapter) and pdf_page() is not None:
            from extract_page_layout import visible_drawings as _vdb
            _dr = _vdb(pdf_page())
            for d in _dr:
                r, f_ = d["rect"], d.get("fill")
                if (not f_ or not (15 <= r.width <= 45 and 15 <= r.height <= 45)
                        or max(f_[:3]) < 0.5 or max(f_[:3]) - min(f_[:3]) < 0.2):
                    continue
                c = [r.x0, r.y0, r.x1, r.y1]
                if any(_box_gap(c, a) <= 0 for a in fig_areas):
                    continue
                glyphs = [[g["rect"].x0, g["rect"].y0, g["rect"].x1, g["rect"].y1] for g in _dr
                          if g.get("fill") and max(g["fill"][:3]) < 0.3
                          and g["rect"].width < 12 and g["rect"].height < 16
                          and _box_gap([g["rect"].x0, g["rect"].y0, g["rect"].x1, g["rect"].y1], c) <= 0]
                if len(glyphs) < 3:
                    continue
                ub = [min([c[0]] + [g[0] for g in glyphs]), min([c[1]] + [g[1] for g in glyphs]),
                      max([c[2]] + [g[2] for g in glyphs]), max([c[3]] + [g[3] for g in glyphs])]
                # (the word runs past its square -- `P` and `S` of ch03 p025's `PHYSICS` stand
                # outside it -- and a swoosh of the same tint rises over it: both are the badge's)
                _gy = (min(g[1] for g in glyphs), max(g[3] for g in glyphs))
                grown = True
                while grown:
                    grown = False
                    for g in _dr:
                        gb = [g["rect"].x0, g["rect"].y0, g["rect"].x1, g["rect"].y1]
                        if gb[0] >= ub[0] and gb[2] <= ub[2] and gb[1] >= ub[1] and gb[3] <= ub[3]:
                            continue
                        gf = g.get("fill")
                        word = (gf and max(gf[:3]) < 0.3 and g["rect"].width < 12
                                and g["rect"].height < 16 and _box_gap(gb, ub) <= 3
                                and min(gb[3], _gy[1]) - max(gb[1], _gy[0]) > 0.5 * (gb[3] - gb[1]))
                        tint = (gf and all(abs(a - b) < 0.02 for a, b in zip(gf[:3], f_[:3]))
                                and g["rect"].width <= 45 and g["rect"].height <= 60
                                and _box_gap(gb, ub) <= 0)
                        if word or tint:
                            ub = [min(ub[0], gb[0]), min(ub[1], gb[1]),
                                  max(ub[2], gb[2]), max(ub[3], gb[3])]
                            grown = True
                if any(e.get("furniture") == "ornament" and e.get("bbox_pt")
                       and _box_gap(e["bbox_pt"], ub) <= 0 for e in els):
                    continue
                els.append({"role": "page_furniture", "furniture": "ornament",
                            "furniture_reason": "margin-badge", "z": 999,   # over its tint
                            "bbox_pt": [round(v, 1) for v in ub],
                            "bbox": [round(ub[0] / pw, 4), round(ub[1] / ph, 4),
                                     round(ub[2] / pw, 4), round(ub[3] / ph, 4)]})
                stats["margin_badges"] = stats.get("margin_badges", 0) + 1
        # A TABLE THE BOOK DRAWS. Table 5.1 of BIO12L ch05 (the genetic code, p096) is vector
        # art -- rules, tints and OUTLINED glyphs, no text layer -- so the extractor measured
        # the caption alone: the crop held one line and the render squeezed A2S's 17-row grid
        # into it. A table whose box covers under 40% of A2's, with no layer text under its
        # caption inside A2's box, takes the drawn ink inside A2's box and the ink that
        # touches it (A2's box is an estimate and stopped 23pt above the last row), never
        # crossing a text line, the watermark or the trim. It is flagged `grid_drawn`; the
        # caption keeps its own measured box.
        for b in merged:
            if b.get("kind") != "table" or len(b.get("bbox") or []) != 4 or pdf_page() is None:
                continue
            raw = [v * k for v in b["bbox"]]
            area = [raw[0] - 4, raw[1] - 4, raw[2] + 4, raw[3] + 4]
            import book_design as _bd_caption
            caption_above_ok = not _bd_caption.is_measured(chapter.split("-ch")[0])
            # ...or a CAPTION-SIZED table just above A2's box: A2 boxes the grid, not its title,
            # so Table 1.2's caption (PHY11L ch01 p003) ended 5pt above the box and the drawn
            # table under it was never grown.
            tbl = next((e for i, e in enumerate(els) if i not in gone and e["role"] == "table"
                        and (_centre_in(e["bbox_pt"], area)
                             or (caption_above_ok
                                 and 0 <= area[1] - e["bbox_pt"][3] <= 16
                                 and min(e["bbox_pt"][2], area[2]) - max(e["bbox_pt"][0], area[0]) > 0))),
                       None)
            if tbl is None or tbl.get("grid_drawn"):
                continue
            tb = tbl["bbox_pt"]
            a2_area = (raw[2] - raw[0]) * (raw[3] - raw[1])
            if a2_area <= 0 or (tb[2] - tb[0]) * (tb[3] - tb[1]) >= 0.4 * a2_area:
                continue
            pg = pdf_page()
            tlines = [list(ln["bbox"]) for blk in _page_read(pg, "dict")["blocks"]
                      for ln in blk.get("lines", [])
                      if "".join(s["text"] for s in ln["spans"]).strip()]
            if any(_centre_in(ln, area) and ln[1] > tb[3] + 2 for ln in tlines):
                continue                                  # a text grid: the layer measures it
            import book_design
            from extract_page_layout import path_rects
            cand = [[r.x0, r.y0, r.x1, r.y1] for r in path_rects(pg)
                    if r.width < 0.9 * pw and r.height < 0.9 * ph]
            cand = [c for c in cand if c[0] > 2 and c[1] > 2 and c[2] < pw - 2 and c[3] < ph - 2
                    and not book_design.is_watermark((c[0] / pw, c[1] / ph, c[2] / pw, c[3] / ph))
                    and area[0] - 20 <= (c[0] + c[2]) / 2 <= area[2] + 20
                    and not any(min(c[2], ln[2]) - max(c[0], ln[0]) > 0.5
                                and min(c[3], ln[3]) - max(c[1], ln[1]) > 0.5 for ln in tlines)]
            box = None
            for c in cand:
                if _centre_in(c, area) and c[1] >= tb[1]:
                    box = list(c) if box is None else [min(box[0], c[0]), min(box[1], c[1]),
                                                       max(box[2], c[2]), max(box[3], c[3])]
            if box is None:
                continue
            grown = True
            while grown:
                grown = False
                for c in cand:
                    if (c[0] < box[0] or c[1] < box[1] or c[2] > box[2] or c[3] > box[3]) and \
                            c[0] <= box[2] + 4 and c[2] >= box[0] - 4 and \
                            c[1] <= box[3] + 4 and c[3] >= box[1] - 4 and c[1] >= tb[1]:
                        box = [min(box[0], c[0]), min(box[1], c[1]),
                               max(box[2], c[2]), max(box[3], c[3])]
                        grown = True
            pages_sheet = tbl.get("bbox_sheet") or tbl["bbox"]
            tbl["caption_bbox_sheet"] = list(pages_sheet)
            _set_union_geometry(tbl, [{"bbox_pt": tb}, {"bbox_pt": box}], page)
            tbl["grid_drawn"] = True
            tbl["a2_block_n"] = b.get("n")
            stats["tables_drawn"] = stats.get("tables_drawn", 0) + 1
        page["elements_in_reading_order"] = [e for i, e in enumerate(els) if i not in gone]
        # A FIGURE TAKES ITS DRAWN LABELS. Figure 1.5's `Vacuoles`, `Nucleus`, `Asymmetric
        # spindle` ... (BIO12L ch01 p007) are outlined glyphs, not text, joined to the cells by
        # leader lines and set left of A2's box -- so the box, the crops and the panels all cut
        # them off at `les`, `cus`. Small drawn shapes touching a figure (within 6pt) join it,
        # repeatedly, so a leader line brings its label letter by letter; growth never enters
        # another figure. Text is never a drawn shape, so no prose can be taken.
        pg = pdf_page()
        from extract_page_layout import visible_drawings
        figs_here = [e for e in page["elements_in_reading_order"] if e["role"] == "figure"]
        if pg is not None and figs_here:
            small = [list(d["rect"]) for d in visible_drawings(pg)
                     if not d.get("coarse") and d["rect"].width < 60 and d["rect"].height < 60
                     and max(d["rect"].width, d["rect"].height) > 0]   # a leader line is 0 high
            caps_all = [c["bbox_pt"] for c in page["elements_in_reading_order"]
                        if c["role"] == "figure_caption" and c.get("bbox_pt")]
            # THE FOLIO TAB IS NOT A LABEL. Its pieces need not bleed to the trim: on BIO12L ch03
            # p045 Figure 3.4 (b) grew over a piece ending at x 498pt, so the crop covered the
            # orange `45` tab and the render printed it cut in half. A shape touching the printed
            # page number's box (padded) is never taken.
            folios = [[o["bbox_pt"][0] - 8, o["bbox_pt"][1] - 8,
                       o["bbox_pt"][2] + 8, o["bbox_pt"][3] + 8]
                      for o in page["elements_in_reading_order"]
                      if o["role"] == "page_number" and o.get("bbox_pt")]
            # ...NOR A SHAPE IN PROSE: PHY11L ch05 p019's Fig. 5.12 grew over small shapes set in
            # 5.4's text (an overbar, a rule), its box ran left over the whole question, and the
            # crop printed 5.4 a second time over the live text
            # (its LINES, not its box: question 5.19's box is a rectangle out to its full-width
            # last line, and held off it Fig. 5.15 lost the ground line its bob stands on)
            prose_boxes = [ln["bbox_pt"] for o in page["elements_in_reading_order"]
                           if o["role"] in ("paragraph", "list", "section_heading")
                           and len(re.findall(r"[A-Za-z]{3,}", o.get("text") or "")) >= 6
                           for ln in (o.get("line_boxes_pt") or [])
                           if ln.get("bbox_pt") and re.search(r"[A-Za-z]{3,}", ln.get("text") or "")]
            for e in figs_here:
                others = [o["bbox_pt"] for o in figs_here if o is not e] + folios + [
                    b for b in prose_boxes if _box_gap(b, e["bbox_pt"]) > 0]
                fb = _grow_to_drawn(e["bbox_pt"], small, others, caps_all, (pw, ph))
                if fb != e["bbox_pt"]:
                    _set_union_geometry(e, [{"bbox_pt": fb}], page)
                    e.pop("line_count", None)
                    e.pop("line_boxes_pt", None)
                    stats["figures_grown_to_drawn_labels"] = (
                        stats.get("figures_grown_to_drawn_labels", 0) + 1)
            # A FIGURE SET ON ITS OWN PANEL TAKES THE PANEL. Figure 6.8 (BIO12L ch06 p011) is
            # drawn on a cream rounded frame; the box was measured from the graphs inside it, so
            # the crop cut the frame on all four sides. A filled shape that holds the figure,
            # is at most twice its area, and holds no prose, caption or other figure is the
            # figure's own ground: the box grows to it (and to an outline on the same rect).
            words = [t["bbox_pt"] for t in page["elements_in_reading_order"]
                     if t.get("bbox_pt") and (t["role"] == "figure_caption" or (
                         t["role"] in _TEXT_ROLES
                         and len((t.get("text") or "").strip()) > _LABEL_MAX))]
            shapes = [d for d in visible_drawings(pg) if not d.get("coarse")]
            for e in figs_here:
                fb = e["bbox_pt"]
                area = (fb[2] - fb[0]) * (fb[3] - fb[1])
                best = None
                for d in shapes:
                    r = d["rect"]
                    pr = [r.x0, r.y0, r.x1, r.y1]
                    if not d.get("fill") or r.width >= 0.9 * pw or r.height >= 0.9 * ph:
                        continue
                    if not (pr[0] <= fb[0] + 2 and pr[1] <= fb[1] + 2
                            and pr[2] >= fb[2] - 2 and pr[3] >= fb[3] - 2):
                        continue
                    if r.width * r.height > 2.0 * area or pr == list(fb):
                        continue
                    if any(_centre_in(w, pr) and not _centre_in(w, fb) for w in words):
                        continue
                    if any(_box_gap(o["bbox_pt"], pr) < 0 for o in figs_here if o is not e):
                        continue
                    if best is None or r.width * r.height < best[4]:
                        best = pr + [r.width * r.height]
                if best:
                    nb = [min(fb[0], best[0]), min(fb[1], best[1]),
                          max(fb[2], best[2]), max(fb[3], best[3])]
                    # its keyline: an unfilled stroke on (about) the same rectangle
                    for d in shapes:
                        r = d["rect"]
                        if (not d.get("fill") and abs(r.x0 - best[0]) < 4 and abs(r.y0 - best[1]) < 4
                                and abs(r.x1 - best[2]) < 4 and abs(r.y1 - best[3]) < 4):
                            nb = [min(nb[0], r.x0), min(nb[1], r.y0),
                                  max(nb[2], r.x1), max(nb[3], r.y1)]
                    nb = [nb[0] - 0.5, nb[1] - 0.5, nb[2] + 0.5, nb[3] + 0.5]
                    _set_union_geometry(e, [{"bbox_pt": nb}], page)
                    e.pop("line_count", None)
                    e.pop("line_boxes_pt", None)
                    stats["figures_grown_to_panel"] = stats.get("figures_grown_to_panel", 0) + 1
        # A FIGURE STOPS AT ITS CAPTION. A2 boxes a figure with its caption (Figure 1.8, BIO12L
        # ch01 p010), so the box took in the caption's first line, the crop -- a render of the
        # box -- printed the caption in its pixels, and the live caption drawn under it overlapped
        # that copy. A figure box reaching into a caption is cut back to the caption's edge.
        caps_here = [c["bbox_pt"] for c in page["elements_in_reading_order"]
                     if c["role"] == "figure_caption" and c.get("bbox_pt")]
        pg_cap = pdf_page() if (re.ACTIVE and caps_here) else None
        for e in page["elements_in_reading_order"]:
            if e["role"] != "figure":
                continue
            fb = list(e["bbox_pt"])
            for cb in caps_here:
                ix = min(fb[2], cb[2]) - max(fb[0], cb[0])
                iy = min(fb[3], cb[3]) - max(fb[1], cb[1])
                # Only a caption the figure SITS ON: one it overlaps across most of the
                # caption's width. Figure 1.5's drawn labels reach past the end of Figure 1.4's
                # caption (BIO12L ch01 p007); cutting there took panel (a) off the figure.
                if ix <= 0 or iy <= 0 or ix < 0.5 * (cb[2] - cb[0]):
                    continue
                cuts = {3: cb[1] - 1 if cb[1] > fb[1] + 0.5 * (fb[3] - fb[1]) else None,
                        1: cb[3] + 1 if cb[3] < fb[1] + 0.5 * (fb[3] - fb[1]) else None,
                        2: cb[0] - 1 if cb[0] > fb[0] + 0.5 * (fb[2] - fb[0]) else None}
                k = next((k for k in (3, 1, 2) if cuts[k] is not None), None)
                if k is None:
                    # A CAPTION AT THE MIDDLE, between two figures. The extractor unioned Figure
                    # 12.4 (a), its caption and pyramid (b) into one box (BIO12L ch12 p212), with
                    # the caption at the box's middle, so neither half-test fired; the (a) crop
                    # printed caption (a) under the live one and (b) a second time. When another
                    # figure lies past the caption on ONE side, that side is not this figure's.
                    others = [o["bbox_pt"] for o in page["elements_in_reading_order"]
                              if o is not e and o["role"] == "figure" and o.get("bbox_pt")
                              and min(fb[2], o["bbox_pt"][2]) > max(fb[0], o["bbox_pt"][0])]
                    below = any(cb[3] - 2 <= o[1] < fb[3] for o in others)
                    above = any(fb[1] < o[3] <= cb[1] + 2 for o in others)
                    if below != above:
                        k = 3 if below else 1
                        cuts[k] = cb[1] - 1 if below else cb[3] + 1
                if k is not None:
                    # (...but a NARROW caption set in the figure's foot keeps the foot's own labels
                    # beside it: PHY12LH ch02 p056's Fig. 2.15 draws `-q` and `+q` under D and C,
                    # level with `चित्र 2.15`; cut at the caption's top, the crop took them off at
                    # `q`. The foot runs to the labels' bottom, short of the caption's, and the
                    # render cuts the caption out of the crop as a notch. Hindi books only.)
                    if (k == 3 and pg_cap is not None
                            and (cb[2] - cb[0]) < 0.6 * (fb[2] - fb[0])):
                        low = _ink_beside_caption(pg_cap, fb, cb)
                        if low is not None:
                            cuts[3] = max(cb[1] - 1, min(low + 1, cb[3] - 0.5))
                            stats["figure_feet_kept_by_caption"] = stats.get("figure_feet_kept_by_caption", 0) + 1
                    fb[k] = cuts[k]
            if fb != e["bbox_pt"] and fb[2] > fb[0] and fb[3] > fb[1]:
                _set_union_geometry(e, [{"bbox_pt": fb}], page)
                e.pop("line_count", None)
                e.pop("line_boxes_pt", None)
                stats["figures_cut_at_caption"] = stats.get("figures_cut_at_caption", 0) + 1
        # PANELS, measured from the PDF inside each figure's final box (see `_find_panels`).
        # Done last and from the page itself, because by now the extractor and the merge above
        # have unioned a figure's pictures into one box and its letters into one label list.
        for e in page["elements_in_reading_order"]:
            if e["role"] != "figure":
                continue
            pg = pdf_page()
            panels = _panels_from_pdf(pg, e["bbox_pt"], pw, ph) if pg is not None else []
            if not panels and pg is not None:
                # No letters in the text layer: maybe ONE scanned picture whose letters are
                # pixels. Its caption -- the one printed nearest under it -- says the panels.
                fb = e["bbox_pt"]
                caps = [c for c in page["elements_in_reading_order"]
                        if c["role"] == "figure_caption" and c.get("bbox_pt")
                        and fb[3] - 6 <= c["bbox_pt"][1] <= fb[3] + 40
                        and min(fb[2], c["bbox_pt"][2]) > max(fb[0], c["bbox_pt"][0])]
                if caps:
                    cap = min(caps, key=lambda c: c["bbox_pt"][1])
                    panels = _panels_from_raster(pg, fb, pw, ph, cap.get("text") or "")
            if not panels and pg is not None and e.get("panel_hints"):
                panels = _panels_from_hints(pg, e["panel_hints"], pw, ph)
            # A SPLIT MUST GIVE EVERY PANEL THE CAPTION NAMES. A split into fewer pictures than
            # the caption letters has put two of them in one panel and labelled it as one.
            fb = e["bbox_pt"]
            caps = [c for c in page["elements_in_reading_order"]
                    if c["role"] == "figure_caption" and c.get("bbox_pt")
                    and fb[3] - 6 <= c["bbox_pt"][1] <= fb[3] + 60
                    and min(fb[2], c["bbox_pt"][2]) > max(fb[0], c["bbox_pt"][0])]
            named = set(re.findall(r"\(([a-h])\)", min(caps, key=lambda c: c["bbox_pt"][1])
                                   .get("text") or "")) if caps else set()
            got = {re.sub(r"[^a-z]", "", q.get("key") or q.get("label") or "")[:1] for q in panels}
            if panels and len(named) > len(panels) and not named <= got:
                panels = []
            # Each panel takes its own drawn labels, as a figure does (`_grow_to_drawn`): a
            # figure kept clear of a neighbour's caption can still leave its labels outside, and
            # Figure 1.5 (b)'s crop would cut `Vacuoles` to `les`.
            if panels and pg is not None:
                smallp = [list(d["rect"]) for d in visible_drawings(pg)
                          if not d.get("coarse") and d["rect"].width < 60 and d["rect"].height < 60
                          and max(d["rect"].width, d["rect"].height) > 0]
                capsp = [c["bbox_pt"] for c in page["elements_in_reading_order"]
                         if c["role"] == "figure_caption" and c.get("bbox_pt")]
                figo = [o["bbox_pt"] for o in page["elements_in_reading_order"]
                        if o["role"] == "figure" and o is not e]
                for p in panels:
                    if p.get("raster"):
                        continue
                    sib = [q["bbox_pt"] for q in panels if q is not p]
                    p["bbox_pt"] = [round(v, 1) for v in
                                    _grow_to_drawn(p["bbox_pt"], smallp, sib + figo, capsp,
                                                   (pw, ph))]
            for p in panels:
                tmp = {}
                _set_union_geometry(tmp, [{"bbox_pt": p["bbox_pt"]}], page)
                p["bbox_sheet"] = tmp["bbox_sheet"]
            if panels:
                e["panels"] = panels
                stats["panels"] = stats.get("panels", 0) + len(panels)
            else:
                e.pop("panels", None)
    return stats


def _split_example_answer(blocks):
    """An `Example N.N` box and its `Answer` read as ONE block are two: the question is set in
    the tinted box, in the box's ink, and the answer under it in black. PHY11L ch13 p003's
    block 7 held `Example 13.1 On an average ...` and, on its next line, `Answer The beat
    frequency ...`; joined as one paragraph, the whole answer printed blue inside the example's
    tint. Split at the line that opens `Answer`; both halves keep the block's number and their
    own bold terms."""
    out = []
    for b in blocks:
        t = b.get("text") or ""
        # (a Hindi Example of lettered parts, `उदाहरण 10.1 / (a) ... / (b) ... / हल / (a) ...`, is
        # set part by part; as one block only its `हल` found a place, and the parts above it stayed
        # the layer's loose lines: PHY12LH ch10 p008)
        if (re.ACTIVE and (b.get("kind") or "").lower() == "box" and re.match(r"\s*उदाहरण\s+\d", t)
                and re.search(r"\n\s*\(a\)", t) and re.search(r"\n\s*\(b\)", t)):
            for x in t.split("\n"):
                if x.strip():
                    out.append(dict(b, kind="box" if not out or out[-1].get("n") != b.get("n") else "paragraph",
                                    text=x.strip(), bold_terms=[q for q in b.get("bold_terms") or [] if q in x]))
            continue
        # (...and the part of it on the next page, `(c) ... / (d) ... / हल / (a) ...`: ch05 p005, p010)
        # (...and `हल / (a)`, the heading with only its first part's label, the part's formula
        # read as an equation: ch02 p005, p016 -- unsplit, `हल (a)` printed in a box for `हल`)
        if (re.ACTIVE and (b.get("kind") or "").lower() == "box" and re.search(r"\n\s*\([a-h]\)(?:\s|$)", t)
                and (re.search(r"(?:^|\n)\s*हल\s*\n", t) or not re.match(r"\s*\([a-h]\)\s", t))):
            for x in t.split("\n"):
                if x.strip():
                    out.append(dict(b, kind="paragraph", text=x.strip(),
                                    bold_terms=[q for q in b.get("bold_terms") or [] if q in x]))
            continue
        m = re.search(r"\n\s*(?=Answer\b)", t)
        if (m and re.match(r"\s*Example\s+\d+(?:\.\d+)?\b", t)
                and (b.get("kind") or "").lower() in ("box", "paragraph")):
            q, a = t[:m.start()].rstrip(), t[m.end():]
            bt = b.get("bold_terms") or []
            out.append(dict(b, kind="box", text=q,
                            bold_terms=[x for x in bt if x in q and not x.startswith("Answer")]))
            out.append(dict(b, kind="paragraph", text=a, _answer_of_box=True,
                            bold_terms=[x for x in bt if x.startswith("Answer")
                                        or (x in a and x not in q)]))
            continue
        out.append(b)
    return out
