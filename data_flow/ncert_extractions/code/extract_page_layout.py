#!/usr/bin/env python3
"""Reads one NCERT chapter PDF's TEXT LAYER and writes the exact printed layout: every block,
its position on the page, and the formatted runs inside it.

    python3 scripts/extract_ncert_layout.py BIO11L-ch01

Writes `ncert/layout/<BOOK>-ch<NN>.json` -- one record per page, elements in reading order,
each carrying `bbox` as FRACTIONS of the page, a `column`, a `role`, and `runs` that preserve
bold / italic / small-caps / superscript / subscript / colour exactly as printed.

This is the deterministic twin of step A2L. A2L has an agent MEASURE a page image; this reads
the same facts out of the PDF itself, which is exact, free, and repeatable. 96% of the NCERT
pages in `inputs/ncert/` carry a text layer (measured 2026-10-22), so this is the primary path
and A2L is the fallback for the 7 chapter files that are pure scans.

THREE THINGS THAT ARE WRONG IF YOU DO THE OBVIOUS, each measured on a real page:

1. `flags & 16` IS NOT BOLD IN THESE BOOKS. NCERT's bold face is `Bookman-Demi`, and PyMuPDF
   reports flag-bold False for it. On BIO11L ch01 p003 the defined term `biodiversity` is set in
   Bookman-Demi; trusting the flag renders it as ordinary body text and the one word the
   paragraph exists to define stops looking defined. Weight is read from the font NAME.

2. NCERT FAKES SMALL CAPS WITH TWO TYPE SIZES. The heading `1.1 DIVERSITY IN THE LIVING WORLD`
   is stored as `D`(13.0pt) `IVERSITY`(9.1pt) `IN`(9.1) `THE`(9.1) `L`(13.0) `IVING`(9.1) ...
   Concatenating the spans gives real capitals at two sizes, which renders as ransom-note text.
   `_smallcaps` detects the alternation and rebuilds the words -- large letters are capitals,
   small letters are lowercase -- so the run carries `Diversity in the Living World` plus
   `sc: true`, and CSS `font-variant: small-caps` reproduces the printed line.

3. A SPAN IS NOT A RUN. Justified text breaks one sentence across many spans with identical
   formatting; emitting one run per span produces hundreds of needless runs and lets a word
   split across two of them. Runs are merged on (bold, italic, smallcaps, script, colour).

4. PYMUPDF DOES NOT RETURN A BLOCK'S LINES IN VISUAL ORDER. On BIO11L ch3 p001 the chapter
   title block comes back as line 0 `PLANT KINGDOM` (y 292.8) then line 1 `CHAPTER  3`
   (y 253.9), so joining them in the order given stored the chapter title as
   `Plant Kingdom Chapter 3` -- the two lines of the opener printed backwards, in the one
   element a reader looks at first. Lines are sorted by baseline before they are joined.

5. THE PAGE FURNITURE IS NOT A PARAGRAPH. The head of a Class 11 page extracts as ONE block
   reading `24 Biology` (the folio and the running head are set on the same line at opposite
   ends of the measure), and the Class 12 folio is a separate block reading `42` sitting in
   the outer margin two-thirds of the way down. Left alone, the first became a body paragraph
   and the second a one-word paragraph in the middle of the chapter. They are split out into
   `page_number` and `running_header` elements, and the folio is ALSO promoted to a page-level
   `printed_page_number` -- which is the number NCERT prints, the number a PYQ's evidence
   citation has to quote, and the number that decides whether a page is a recto or a verso.

6. MOST "IMAGES" ON AN NCERT PAGE ARE NOT FIGURES. Every page carries the full-page scan
   ground (0.99 x 1.00 of the sheet) and the standing `(c) NCERT / not to be republished`
   watermark (0.76 x 0.59, at the same bbox on all 14 pages of BIO11L ch3); body pages also
   carry the header strip art. Emitting those three as figures reproduces the page inside
   itself and pastes the watermark in as artwork. They are classified as `page_furniture`
   so a renderer can draw them as furniture and a figure cutter can skip them.
"""

import argparse
import collections
import json
import os
import hindi_re as re
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runner_core as rc  # noqa: E402
import book_design as design_lib  # noqa: E402

BOLD_NAMES = ("Bold", "Demi", "Black", "Heavy", "Semibold")
ITALIC_NAMES = ("Italic", "Oblique")

# Where a book id's pages live. <SUBJECT><CLASS><EDITION>, edition L=latest O=older.
#
# The folder names say what the thing IS, which is the whole point of the 2026-10-22 re-layout:
# `source_pdfs/new/class_11/biology/` can be read at a glance, where the old
# `inputs/ncert/latest/Class_11th/Biology/` needed you to know that "latest" meant the
# rationalised edition everyone calls "new".
SUBJECT_DIR = {"BIO": "biology", "CHE": "chemistry", "PHY": "physics"}
EDITION_DIR = {"L": "new", "O": "old"}
SOURCE_ROOT = "source_pdfs"


def pdf_path(book_id, chapter_num):
    """The chapter PDF for a book id, trying every filename convention the corpus uses."""
    subject = SUBJECT_DIR[book_id[:3]]
    class_dir = "class_%s" % book_id[3:5]
    edition = EDITION_DIR[book_id[5]]
    base = os.path.join(SOURCE_ROOT, edition, design_lib.medium_dir(book_id), class_dir, subject)
    if not os.path.isdir(base):
        raise SystemExit("no source folder %s (book %s)" % (base, book_id))
    pretty = {"biology": "Bio", "chemistry": "Chem", "physics": "Phy"}[subject]
    names = ["Chapter_%d.pdf" % chapter_num]
    if edition == "old":
        names += ["Old_ncert_%s_Chapter_%d.pdf" % (pretty, chapter_num),
                  "Old_ncert_%s_Chapter_%d.pdf" % (subject.capitalize(), chapter_num),
                  "Old_ncert_%s_Chapter_%d.pdf" % (subject[:4].capitalize(), chapter_num)]
    for n in names:
        p = os.path.join(base, n)
        if os.path.exists(p):
            return p
    # THE OLDER BOOKS DO NOT NAME THEIR FILES AFTER THE CHAPTER'S POSITION IN THE FILENAME'S
    # TAIL. `inputs/ncert/older/Class_11th/Biology/` holds `4 3. Plant Kingdom.pdf` -- a file
    # ordinal, then the printed chapter number, then the title -- so the old `[_ ]N\.pdf$`
    # pattern matched nothing and every older Class 11 chapter raised "no PDF". The chapter
    # number is the one AFTER the file ordinal, which is exactly what runner_core already
    # knows how to read (it is the same convention `iter_ncert_files` registers under), so the
    # fallback asks it rather than inventing a second rule that can disagree with the register.
    candidates = []
    for f in sorted(os.listdir(base)):
        if not f.lower().endswith(".pdf"):
            continue
        try:
            n = rc.extract_chapter_num(f, os.path.join(base, f))
        except Exception:
            n = None
        if n == chapter_num:
            candidates.append(f)
    if not candidates:
        for f in sorted(os.listdir(base)):
            if re.search(r"(?:^|[_ ])%d[. ]" % chapter_num, f) and f.lower().endswith(".pdf"):
                candidates.append(f)
    if candidates:
        return os.path.join(base, candidates[0])
    raise SystemExit("no PDF for %s ch%d under %s (saw: %s)"
                     % (book_id, chapter_num, base,
                        ", ".join(sorted(os.listdir(base))[:6]) or "nothing"))


def _weight(span):
    """Bold from the font NAME first -- see note 1 in the module docstring."""
    name = span["font"]
    return any(k in name for k in BOLD_NAMES) or bool(span["flags"] & 16)


def _slant(span):
    return any(k in span["font"] for k in ITALIC_NAMES) or bool(span["flags"] & 2)


def _smallcaps(spans):
    """Rebuild NCERT's two-size fake small caps into words plus an `sc` flag.

    Returns a list of (text, size, is_smallcaps) or None when the group is not small caps.
    The test is deliberately strict: every span must be uppercase letters/spaces only, at least
    one span must sit at a clearly smaller size than the group's largest, and the small size must
    be 42-88% of the large one (measured: 12.6/26.8 on a chapter title, 9.1/13.0 on a section
    heading). Ordinary ALL-CAPS headings set at one size are left alone.
    """
    letters = [s for s in spans if s["text"].strip()]
    whole = _smallcaps_run(letters)
    if whole or len(letters) < 3:
        return whole
    # A LINE MAY OPEN IN SMALL CAPS AND GO ON IN TEXT. The Unit 4 biography (BIO11L ch11 p002)
    # sets `MELVIN CALVIN born in Minnesota ...` as `M`+`ELVIN`+` C`+`ALVIN` then the body at
    # the capitals' size; the whole-line test failed on the lower-case body, so the name reached
    # the page in plain capitals. The leading capitals are tested on their own, and only where
    # the text goes on at their large size, after a word break.
    k = 0
    while k < len(letters) and re.fullmatch(_SC_CHARS, letters[k]["text"]):
        k += 1
    # The break may be a typed space or only a gap on the page: `TABLE 11.1` + `Fill in the
    # Columns ...` (BIO11L ch11 p148) is `T`+`ABLE`+` 11.1`, then the caption at 9.5pt with no
    # space character between them.
    gap = letters[k]["bbox"][0] - letters[k - 1]["bbox"][2] if k < len(letters) else 0
    if k < 2 or k == len(letters) or not (letters[k]["text"][:1].isspace()
                                          or letters[k - 1]["text"][-1:].isspace()
                                          or gap > 0.15 * letters[k - 1]["size"]):
        return None
    head = _smallcaps_run(letters[:k])
    if not head:
        return None
    return head + [(s["text"], round(s["size"], 1), False) for s in letters[k:]]


_SC_CHARS = r"[A-Z0-9 .,;:'’‘?!()&\-–—]+"


def _smallcaps_run(letters):
    """`_smallcaps` for spans that must ALL be small caps (see there)."""
    if len(letters) < 2:
        return None
    # Punctuation rides along with the letters: `2.6 VIRUSES, VIROIDS, PRIONS AND LICHENS`
    # (BIO11L ch02 p019) splits as `V` + `IRUSES,` -- the comma kept the whole heading out, and
    # it reached the JSON and the page in plain capitals beside its small-caps siblings.
    # ...and so does a dash: `1.1 FLOWER – A FASCINATING ORGAN OF` (BIO12L ch01 p003) sets
    # an en dash in the span `– A F`, and the heading printed in plain title case.
    # ...and so does a closing `?` or apostrophe: `6.3 WHAT ARE THE EVIDENCES FOR EVOLUTION?`
    # (BIO12L ch06 p004) ends on a 14pt `?` span, `4.1 MENDEL’S LAWS` (ch04 p003) sets `’S`.
    if not all(re.fullmatch(_SC_CHARS, s["text"]) for s in letters):
        return None
    sizes = sorted({round(s["size"], 1) for s in letters})
    if len(sizes) < 2:
        return None
    small, large = sizes[0], sizes[-1]
    if not (0.42 <= small / large <= 0.88):
        return None
    # The small size carries LETTERS. A line whose small spans are digits alone is a formula
    # with a subscript: the turnover line `H2O.` (BIO11L ch12 p162) is `H` + a 7pt `2` + `O.`,
    # read as small caps it reached the JSON as `h2o` flagged `sc`, with no subscript at all.
    # (A small-caps heading may still hold one: `11.8 THE C4 PATHWAY` sets `HE`, `ATHWAY` and
    # the subscript `4` all small.)
    if not any(round(s["size"], 1) < (small + large) / 2 and re.search(r"[A-Z]", s["text"])
               for s in letters):
        return None
    out = []
    for s in letters:
        is_small = round(s["size"], 1) < (small + large) / 2
        out.append((s["text"].lower() if is_small else s["text"], large, True))
    return out


def _line_reference(line):
    """(body_size, baseline_y) for a line, taken as the MODAL character size and origin.

    Modal, not maximum: a line is mostly body type with a few small characters sitting off the
    baseline, so the most common value IS the body setting. Using the maximum size works too
    until a line is mostly superscript (a units line like `m s-1 kg-3`), and using the bottom
    of the bounding box -- which is what this module did before -- fails always, because a
    subscript's box bottom sits BELOW the baseline by design and a capital's does not.
    """
    sizes, origins = collections.Counter(), collections.Counter()
    for s in line["spans"]:
        for c in s.get("chars") or ():
            if c["c"].strip():
                sizes[round(s["size"], 1)] += 1
                origins[round(c["origin"][1], 1)] += 1
    if not sizes:
        return None, None
    return sizes.most_common(1)[0][0], origins.most_common(1)[0][0]


def char_script(char, span_size, body_size, baseline):
    """'sup' / 'sub' / None for ONE character, from its own size and baseline.

    THE SINGLE BIGGEST ACCURACY DEFECT THIS MODULE HAD, AND IT WAS NOT THE PDF'S FAULT.
    PyMuPDF's span flag bit 0 marks superscripts and NOTHING marks subscripts, so reading
    formatting off the flags reported ZERO subscripts across the whole of BIO11L ch09 --
    Biomolecules, a chapter of H2O, CO2 and C6H12O6. The chapter's text came out as
    `C6H12O6 (Glucose)`, with the subscripts silently flattened into inline digits, and the
    physics equivalent -- NCERT's `2.0 x 10^11 Pa` becoming `2.0 x 1011 Pa` -- is a materially
    WRONG NUMBER stored as verified NCERT text for an evidence step to quote.

    But the information was there the whole time, one level down. Measured on the glucose line
    of BIO11L ch09 p004, character by character:

        'C' size 9.5  origin_y 201.6        'H' size 9.5  origin_y 201.6
        '6' size 5.5  origin_y 204.8        '1' size 5.5  origin_y 204.8

    The subscripts are 58% of the body size on a baseline 3.2pt lower. Reading characters
    rather than span flags recovers them exactly: re-measured after this change, the same
    chapter yields 53 subscripts, and Class 11 Physics ch01 yields 227 superscripts where the
    flags had found almost none.

    The thresholds are deliberately loose -- smaller than 78% of the body size, and off the
    baseline by more than 8% of it -- because the alternative to a borderline call here is not
    "no script", it is a wrong character in a formula.
    """
    if not body_size or baseline is None:
        return None
    if span_size >= body_size * 0.78:
        return None
    dy = char["origin"][1] - baseline
    if dy > body_size * 0.08:
        return "sub"
    if dy < -body_size * 0.08:
        return "sup"
    return None


def _script(span, line_size, line_base, line_origin=None):
    """'sup' / 'sub' / None. PyMuPDF flags bit 0 is superscript; subscript is not flagged at all
    and has to be read off the baseline, which is why both are decided here together.

    The BASELINE, where PyMuPDF gives one (`origin`), not the box's foot: PHY11L ch07 p013's
    Summary sets `m` + a 5.1pt `1` dropped 1.4pt, whose box ends where the 9pt text's
    descenders do -- by box it was level, and `m1 and m2` printed without subscripts."""
    # (the size first: a span set at the line's own size is no script, whatever its flag --
    # PHY11L ch06 p007's `). Let the masses 100 g` is flagged superscript, raised against the
    # drawn radical of `0.25√3`, and the words printed at a footnote's size)
    if span["size"] >= line_size * 0.86:
        return None
    if span["flags"] & 1:
        return "sup"
    if line_origin is not None and span.get("origin"):
        drop = span["origin"][1] - line_origin
        if drop > line_size * 0.12:
            return "sub"
        if drop < -line_size * 0.10:
            return "sup"
        # (ON the baseline, its own box ending there too, is no script: PHY12L ch08 p006's
        # `λ of the wave` is a 9pt Symbol glyph with no descender, on its line's baseline -- its
        # box ends above the words' descenders, and judged by box it was raised: `length ^λ`.
        # Only then: a subscript's ORIGIN can lie on the baseline while the glyphs are set
        # lower -- PHY12L ch09 p009's ` 32` of `n32` reports the line's origin, its box 5pt
        # under it -- and those paragraphs, scripts unflagged, measured at the scripts' 6.8pt)
        if abs(span["bbox"][3] - span["origin"][1]) <= 0.5:
            return None
    drop = span["bbox"][3] - line_base
    if drop > line_size * 0.12:
        return "sub"
    if drop < -line_size * 0.10:
        return "sup"
    return None


def runs_for_lines(lines):
    """Lines of spans -> merged runs + the joined plain text.

    Joins lines with a space, and de-hyphenates a word broken across a line end (trailing '-'
    followed by a lowercase start), recording each join so the decision stays auditable.
    """
    # Note 4 in the module docstring: the lines come back in the order the PDF's content stream
    # happened to draw them, which on a two-line chapter title is bottom-first. Sort to the
    # order a reader sees -- baseline first, then left-to-right for lines sharing a baseline.
    # BUCKET THE BASELINE, THEN ORDER LEFT TO RIGHT.
    #
    # Sorting on the raw box bottom looks right and is wrong by a hair's breadth. Two pieces set
    # on the SAME printed line do not share a box bottom: measured on BIO11L ch01 p004, the head
    # line is one block of two pieces, `4` with bottom 76.49 and `BIOLOGY` with bottom 76.43 --
    # 0.06pt apart, because a digit and small caps have different descender boxes. Rounded to
    # one decimal those become 76.5 and 76.4, so `BIOLOGY` sorted FIRST and the line read
    # `Biology 4` instead of `4 Biology`. The folio and the running head then swapped ends of
    # the page, which flips the recto/verso test that places the folio tab and mirrors the
    # margin -- every page of the book, from a rounding difference.
    #
    # A 3pt bucket is far smaller than any real line pitch in these books (measured 12-14pt) and
    # far larger than this kind of box-bottom jitter, so same-line pieces group and genuinely
    # different lines stay apart.
    #
    # AND A BUCKET HAS EDGES. Two pieces of one row can still fall either side of one: Figure
    # 3.1's caption (BIO11L ch03 p025) printed `(a) Green algae ... Figure 3.1 Algae :` because
    # its two first-row pieces sat across a 3pt boundary. Rows are therefore grouped by OVERLAP
    # (`_line_rows`), which has no edges, and read left to right within a row.
    row_list = _line_rows(lines)
    lines = [l for row in row_list for l in row]
    # SIZE AND BASELINE ARE A PROPERTY OF THE PRINTED ROW, not of one line object. The text
    # layer can carry a subscript as a line of its own: the `2` of `N2- fixing` (BIO11L ch03
    # p032) is a 6.1pt line under the 10.5pt row. Measured against itself it is a normal
    # character, so `N2` reached the page as a plain 2. Against its row it is plainly a
    # subscript. Same row also means no forced space between `N` and its `2`.
    row_of = {}
    for row in row_list:
        spans_r = [s for l in row for s in l["spans"] if s["text"].strip()]
        if not spans_r:
            continue
        # The row's size is the size MOST OF ITS CHARACTERS are set in, not its largest glyph:
        # PHY11L ch06 p005's `the same origin. The symbol ∑ (the Greek letter` sets a 16pt `∑`
        # in a 10pt line, and against the ∑ every word was a raised smaller run -- the whole
        # line came out superscript and printed at a third of its size.
        weight = collections.Counter()
        for s in spans_r:
            weight[round(s["size"], 1)] += len(s["text"].strip())
        rsize = max(weight.items(), key=lambda kv: (kv[1], kv[0]))[0]
        rbase = max(s["bbox"][3] for s in spans_r if abs(s["size"] - rsize) <= 0.1)
        _org = collections.Counter(round(s["origin"][1], 1) for s in spans_r
                                   if s.get("origin") and abs(s["size"] - rsize) <= 0.1)
        rorig = _org.most_common(1)[0][0] if _org else None
        for k, l in enumerate(row):
            row_of[id(l)] = (rsize, rbase, row[k + 1] if k + 1 < len(row) else None, rorig)
    runs, dehyphenated = [], []
    for li, line in enumerate(lines):
        spans = [s for s in line["spans"] if s["text"].strip()]
        if not spans:
            continue
        line_size, line_base, same_row_next, line_orig = row_of.get(
            id(line), (max(s["size"] for s in spans), max(s["bbox"][3] for s in spans), None, None))
        sc = _smallcaps(spans)
        pieces = []
        for i, s in enumerate(spans):
            text = sc[i][0] if sc else s["text"]
            # A WORD SPACE CAN LIVE IN THE GAP BETWEEN TWO SPANS, NOT IN EITHER SPAN'S TEXT.
            # NCERT sets small caps as `L`+`IVING`+`W`+`ORLD` and a heading as `1.1`+`Diversity`,
            # positioning each piece rather than writing a space. Concatenating the texts gives
            # `TheLivingWorld` and `1.1Diversity`. A gap wider than a quarter of the type size is
            # a space; the tight joins inside one small-cap word stay joined. MEASURED on
            # BIO11L ch01 p003: word gaps are 0.22-0.48 of the line's largest type size
            # (`HE`|`L` 6.23/26.8, `THE`|`L` 3.82/13.0, `HAPTER`|`1` 12.97/26.8) while joins
            # inside a single small-cap word are 0.00-0.10. 0.15 splits them with margin.
            if i and not text.startswith(" ") and not pieces[-1]["t"].endswith(" "):
                gap = s["bbox"][0] - spans[i - 1]["bbox"][2]
                if gap > line_size * 0.15:
                    pieces[-1]["t"] += " "
            pieces.append({
                "t": text,
                "b": _weight(s),
                "i": _slant(s),
                "sc": bool(sc and sc[i][2]),
                # Script detection is SKIPPED inside small caps. The small letters there sit on
                # the SAME baseline as the capitals, but their font box is shorter, so the
                # baseline test reads every one of them as a superscript -- which rendered
                # `The Living World` as `T`+`he `(sup)+`L`+`iving `(sup).
                "script": None if sc and sc[i][2] else _script(s, line_size, line_base, line_orig),
                "color": "#%06x" % s["color"],
                "size": round(s["size"], 1),
                "font": s["font"],
            })
        # A piece followed by more of the SAME printed row: a space only where the page leaves
        # a word gap, never a forced one (`N` + subscript `2` stays `N2`).
        if same_row_next is not None and pieces:
            nx = [t for t in same_row_next["spans"] if t["text"].strip()]
            gap = (nx[0]["bbox"][0] - spans[-1]["bbox"][2]) if nx else 0
            if gap > line_size * 0.15 and not pieces[-1]["t"].endswith(" "):
                pieces[-1]["t"] += " "
            runs.extend(pieces)
            continue
        # last line's trailing hyphen folds into the next line
        if li + 1 < len(lines) and pieces:
            tail = pieces[-1]["t"]
            nxt = [t for t in lines[li + 1]["spans"] if t["text"].strip()]
            if tail.endswith("-") and len(tail) > 1 and re.alpha(tail[-2]) and nxt \
                    and nxt[0]["text"][:1].islower():
                pieces[-1]["t"] = tail[:-1]
                dehyphenated.append(tail)
            elif not tail.endswith(" "):
                pieces[-1]["t"] = tail + " "
        runs.extend(pieces)

    # A MERGED RUN TAKES ITS FIRST TEXT PIECE'S SIZE -- NOT A BULLET'S. Size is not part of the
    # merge key and the first piece sets it (a small-caps run thereby keeps its capitals' size).
    # BIO11L ch12 p161 opens each list item with a 14pt `•`, so the whole 10.5pt list became
    # one 14pt run and the exact render set it at 14pt with its lines piled onto each other.
    merged = []
    for r in runs:
        key = (r["b"], r["i"], r["sc"], r["script"], r["color"], r["font"])
        if merged and merged[-1]["_key"] == key:
            # (...nor a flat SUBSCRIPT's: PHY12O ch06 p025's `M12 = M21` ends in a 5.9pt `21`
            # the layer flags as no script, the same face as the 9pt `8. When a current ...`
            # after it; merged at the `21`'s size, the whole of item 8 printed at 5.9pt)
            _head = merged[-1]["t"].strip()
            if (not r["sc"] and len(_head) <= 3 and r.get("size") and merged[-1].get("size")
                    and float(merged[-1]["size"]) < 0.75 * float(r["size"])
                    and (re.search(r"[A-Za-z]{2,}", r["t"])
                         or re.fullmatch(r"\s*\d{1,2}\.\s*", r["t"]))):
                merged[-1]["size"] = r["size"]
            merged[-1]["t"] += r["t"]
            if merged[-1].pop("_bullet_size", False) and _BULLET_ONLY.sub("", r["t"]):
                merged[-1]["size"] = r["size"]
            elif not _BULLET_ONLY.sub("", merged[-1]["t"]):
                merged[-1]["_bullet_size"] = True
        else:
            r = dict(r); r["_key"] = key
            if not _BULLET_ONLY.sub("", r["t"]):
                r["_bullet_size"] = True
            merged.append(r)
    for r in merged:
        r.pop("_key")
        r.pop("_bullet_size", None)
        r["t"] = re.sub(r"\s+", " ", r["t"])
    merged = [r for r in merged if r["t"].strip() or r["t"] == " "]
    text = "".join(r["t"] for r in merged).strip()
    return merged, text, dehyphenated


_BULLET_ONLY = re.compile(r"[\s•●▪■◦]+")


def columns_for(elements, page_w):
    """Cluster element left edges into columns. NCERT Biology mirrors its wide margin -- the body
    starts at x=38pt on odd pages and x=170pt on even ones -- so the columns are measured per page
    rather than assumed, and a column is only declared when two clusters are >60pt apart."""
    # TEXT roles only, and the same set on both ends of the cluster. Two things used to pollute
    # this: the head line (`24 Biology`), which spans the whole sheet and is now split out into
    # a folio and a running header before this runs, and -- still live before this change --
    # `members` being taken from EVERY element, so a full-bleed image block whose left edge
    # happened to fall inside a column's range set that column's right edge to the trim.
    # Measured on BIO11L ch3 p001: the contents rail came back as x 0.098 -> 0.867, i.e. the
    # whole page, when the rail the book prints is 0.098 -> 0.243. A renderer believing that
    # draws the opening prose underneath the contents list instead of beside it.
    _TEXT_ROLES = ("paragraph", "list", "side_note", "section_heading", "figure_caption",
                   "contents_entry")
    text_els = [e for e in elements if e["role"] in _TEXT_ROLES]
    starts = sorted(e["_x0"] for e in text_els)
    if not starts:
        return []
    groups, cur = [], [starts[0]]
    for x in starts[1:]:
        if x - cur[-1] > 60:
            groups.append(cur); cur = [x]
        else:
            cur.append(x)
    groups.append(cur)
    cols = []
    for g in groups:
        members = [e for e in text_els if min(g) - 1 <= e["_x0"] <= max(g) + 1]
        if not members:
            continue
        cols.append({"x0_pt": round(min(g), 1),
                     "x1_pt": round(max(e["_x1"] for e in members), 1),
                     "elements": len(members)})
    if len(cols) > 1:
        cols[0]["name"] = "side"
        for c in cols[1:]:
            c["name"] = "body"
    else:
        # A SINGLE COLUMN IS NOT NECESSARILY FULL WIDTH. NCERT MIRRORS ITS WIDE MARGIN: measured on
        # BIO11L ch01, the verso p004 sets its body at x 0.314-0.902 with the margin on the LEFT and
        # the recto p007 at x 0.098-0.687 with the margin on the RIGHT. Calling both "full" states
        # that the text runs edge to edge, which is wrong on every page of the chapter, and a
        # renderer believing it puts body text where the book leaves white space.
        only = cols[0]
        left_f, right_f = only["x0_pt"] / page_w, only["x1_pt"] / page_w
        only["name"] = "body" if (left_f > 0.22 or right_f < 0.80) else "full"
    for c in cols:
        c["x0"] = round(c["x0_pt"] / page_w, 4)
        c["x1"] = round(c["x1_pt"] / page_w, 4)
    return cols


def margin_side(cols):
    """Which edge of the page carries the wide margin -- what a renderer needs to place its rail."""
    if not cols:
        return None
    if len(cols) > 1:
        return "left" if cols[0]["x0"] < 0.5 else "right"
    c = cols[0]
    if c["x0"] > 0.22:
        return "left"
    if c["x1"] < 0.80:
        return "right"
    return None


# The imprint NCERT prints at the foot of every page. The older books print a bare `2022-23`;
# the latest Class 11 prints `2024-25`; the latest Class 12 prints `Reprint 2026-27`. The
# original pattern here was `\d{4}-\d{2}` alone, which matched the first two and NOT the third,
# so every page of every latest Class 12 Biology chapter filed its imprint as a running header:
# measured on BIO12L-ch03, 0 elements classified `reprint_line` against 10 pages that each print
# one. The imprint is how a reader tells the editions apart on sight, so losing it loses the one
# visible marker of WHICH BOOK a page came from.
_IMPRINT_RE = re.compile(r"^(?:reprint\s+)?\d{4}\s*[-–—]\s*\d{2}$", re.I)


def is_imprint(text):
    return bool(_IMPRINT_RE.match((text or "").strip()))


def classify(text, runs, bbox, page_w, page_h, body_size,
             foot_y_pt=None, head_y_pt=None):
    """What the element IS on the printed page."""
    size = max((r["size"] for r in runs), default=0)
    x0f, y0f = bbox[0] / page_w, bbox[1] / page_h
    colour = runs[0]["color"] if runs else "#000000"
    if y0f > 0.93 and is_imprint(text):
        return "reprint_line"
    # ARTWORK SET IN TYPE: one letter over and over is a drawing's hatching, never words.
    # PHY11L ch08 p006's Fig. 8.5 shades its floor with `aaaaaaaaaaaaaaaaaaaaa` runs; read as
    # prose they were joined to the Example 8.4 answer above, which then printed as raw layer
    # text with the hatching at its foot and a box reaching down over the figure.
    if re.fullmatch(r"(?:\s*([A-Za-z])\1{9,}\s*)+", text or ""):
        return "page_furniture"
    # A bare number standing on its own, set in the OUTER margin rather than in the measure:
    # that is the folio, and on a Class 12 page it sits two-thirds of the way down (measured
    # BIO12L ch3 p002: `42` at x 0.110-0.138, y 0.794). Without this it classified as a
    # one-word paragraph and landed in the middle of the chapter's prose.
    # (the MARGIN, not the column's edge: PHY11L ch06 p012's `= –25` ends a derivation at the
    # column's left, x 0.21; its `25` was taken for the folio, and `103` was drawn there over it
    # -- so a bare number between 0.16 and 0.22, or 0.78 and 0.84, is a folio only in the head
    # or foot band)
    # (and never a SCRIPT: PHY11L ch12 p008's `(v²rms)Ar` sets its `2` at 6.2pt, x 0.149, and
    # `251` was printed over the formula there; a folio is set at least at body size less a bit)
    yb = y0f < 0.10 or y0f > 0.90
    if re.fullmatch(r"\d{1,3}", text.strip()) and not (
            body_size and size and size < 0.8 * body_size and not yb) and (
            x0f < 0.16 or x0f > 0.84 or ((x0f < 0.22 or x0f > 0.78) and yb)) and not (
            # (the Hindi physics books set every folio at the foot: a graph's tick `10` in the
            # margin, PHY12LH ch13 p007, took its place and `312` printed over the axis)
            re.ACTIVE and not yb):
        return "page_number"
    # MEASURED on BIO11L ch01: every running header sits at y0 0.0825-0.0834 and the first body
    # line of the same page starts at 0.1358, so 0.11 separates them with room to spare. The
    # earlier 0.08 cut sat just ABOVE the headers and read `4 Biology` as a body paragraph.
    # A NUMBERED, BOLD HEADING NEAR THE TOP IS A HEADING. `1.2.1 Stamen, Microsporangium and
    # Pollen Grain` (BIO12L ch01 p005) opens its page at y 0.108 -- the Class 12 page is 777.6pt,
    # its header sits higher -- and was taken for the running head and dropped from the chapter.
    # Class 12 sets its fourth-level headings ITALIC, not bold, at 12pt: `4.2.2.1 Incomplete
    # Dominance` opens BIO12L ch04 p010 at y 0.107 and went the same way.
    if (y0f < 0.11 and re.match(r"^\d+\.\d+(\.\d+)*\s+\S", text) and runs
            and (runs[0].get("b") or runs[0].get("i")) and size >= body_size * 1.05):
        return "section_heading"
    # A TABLE OR FIGURE CAPTION IS NEVER THE RUNNING HEAD. `Table 4.1: Contrasting Traits Studied
    # by` opens BIO12L ch04 p005 at y 0.108 -- the Class 12 sheet's head sits higher -- and was
    # filed as the head, so the table had no caption to grow from and vanished from all three
    # deliverables, its rows with it.
    # (Physics sets `Table 2.4 Range and order of masses` with no colon -- PHY11O ch02 p007's
    # caption at y 0.101 was filed as the head and the table lost it.)
    # (a body line run down into the foot band is not a head: PHY12L ch07 p011 ends on
    # `where Z = R2 + (XC − XL )2 (7.26)` at y 0.923, and the page's head became that equation)
    # Equation numbers print as (13.29) or, in the old Class 12 books, [13.29(c)]; an arrow
    # marks a reaction line (PHY12O ch13 p18 `21H + 21H → 31H + 11H + 4.03 MeV [13.29(c)]`).
    # THE FOOT BAND IS WHERE THE BOOK'S TEXT BLOCK ENDS, not a fixed fraction of the sheet (`text_foot_pt`/`text_top_pt`, measured per book: Class 12 Physics ends its block at 0.951, Biology at 0.930) -- the PHY12L ch01 p011/p023 fragments of 1/4pe0 were read as folios under the fixed 0.92.
    foot_f = (foot_y_pt / page_h) if foot_y_pt else 0.92
    head_f = (head_y_pt / page_h) if head_y_pt else 0.11
    foot_body = y0f > foot_f and ("=" in text or "→" in text
                                or re.search(r"[(\[]\d+\.\d+(\([a-z]\)|[a-z])?[)\]]\s*$", text)
                                or re.match(r"\s*[a-z]", text)
                                # (or a result row opening on `~`, `≈`, `×`: PHY12L ch14 p010's
                                # Example 14.2 ends `~ 4.5 × 10⁹ m–3` at y 0.93)
                                or re.match(r"\s*[~≈≃×∼]", text)
                                # (a sentence going on after a raised number: PHY12L ch01 p020's
                                # footnote ends `... equal to DS/R` / `2, where DS is the area on
                                # the sphere cut out by the cone.`, the `R²` row its own block)
                                or re.match(r"\s*\d{1,2}\s*[,;:]\s+[a-z]", text)
                                # (or a bracketed turnover in body type: PHY12O ch14 p020's list
                                # item (iii) ends `(solar cells).` at y 0.92 -- typed a running
                                # head, the item lost its line and was squeezed onto one)
                                or (re.match(r"\s*\([a-z]", text) and size <= body_size * 1.05))
    if (y0f < head_f or y0f > foot_f) and not foot_body and len(text) < 60 \
            and not _TABLE_RE.match(text) \
            and not re.match(r"\s*Example\s+\d+\.\d+\s", text) \
            and not re.match(r"^\s*Table\s*\d+\.\d+\s", text) \
            and not re.match(r"(?i)^fig(ure|\.)\s*\d+\.\d+", text.strip()):
        if size <= body_size * 1.2:
            return "running_header"
        # A page that is ALL figure has no prose, so its "body size" is the artwork labels' and
        # the head line looks oversized. A title never carries a folio, though: BIO11L ch9 p004
        # (`Biomolecules 107`, Figure 9.1 filling the page) was typed chapter_title, lost its
        # folio, and came out as page "4", verso.
        folio, head, _ = split_head_line(text, runs)
        if folio is not None and head and not re.match(r"(?i)(chapter|unit)\b", head):
            return "running_header"
        return "chapter_title"
    if size >= body_size * 1.8:
        return "chapter_title"
    # (a numbered heading has a WORD after its number: PHY11L ch10 p015's equation line
    # `50.2 2 300( ) 385`, set larger than the text, became section `2 300( ) 385`)
    if (re.match(r"^\d+\.\d+(\.\d+)?\s", text) and (size > body_size * 1.05 or runs[0]["b"])
            and re.match(r"^\d+\.\d+(\.\d+)?\s+\S*[A-Za-z]{2,}", text)):
        return "section_heading"
    # A FOURTH- OR FIFTH-LEVEL HEADING IS SET ITALIC, often at body size: `4.2.11.3 Class --
    # Osteichthyes` (BIO11L ch04 p048, Bookman-LightItalic 10.5) and `4.2.2.2 Co-dominance`
    # (BIO12L ch04, 12pt). Typed a paragraph, the first was absorbed into Figure 4.20 as a label
    # and lost from all three deliverables. A short, numbered, italic or larger line is a heading.
    if (re.match(r"^\d+(\.\d+){3,}\s+\S", text) and len(text) < 80
            and (size > body_size * 1.05 or runs[0]["b"] or runs[0].get("i"))):
        return "section_heading"
    # NCERT's end-of-chapter headings carry no number -- SUMMARY, EXERCISES, GLOSSARY. They are
    # set at heading size, so size is what identifies them; without this they read as one-word
    # paragraphs and a chapter renders with no visible structure after its last numbered section.
    if len(text) < 30 and size > body_size * 1.1 and re.alpha(text.strip()):
        return "section_heading"
    # A CAPTION NAMES THE FIGURE; A SENTENCE MENTIONS IT. `Figure 1.1 Taxonomic categories
    # showing hierarchial arrangement` is a caption; `Table 1.1 indicates the taxonomic
    # categories to which some common organisms belong.` is running prose, and typing it as a
    # caption turned a paragraph into a figure node with no picture. A caption is short and is
    # not a sentence -- it does not end in a full stop and does not run past a line or two.
    m_cap = re.match(r"^(FIGURE|Figure|Fig\.|TABLE|Table)\s*\d+\.\d+(.*)$", text, re.S)
    # A HINDI BOOK WRITES `चित्र` IN BOTH, so the word cannot tell them apart, but the type does:
    # over the 14 chapters of Class 12 every caption's label is bold or coloured (236 of them)
    # and every citation plain black (64). `चित्र 13.1 में बहुत से नाभिकों के लिए ...` (ch13
    # p007) was typed a caption, and the column under it was cropped as that figure's picture.
    if m_cap and re.ACTIVE:
        _r0 = next((r for r in runs or [] if (r.get("t") or "").strip()), {})
        if _r0.get("b") or (_r0.get("color") or "#231f20").lower() not in ("#231f20", "#000000"):
            return "figure_caption"
        m_cap = None
    if m_cap:
        tail = m_cap.group(2).strip()
        # Long is not prose: Figure 3.1's caption lists every alga it shows (BIO11L ch03 p025,
        # 190 characters) and was typed a paragraph, losing its figure number. Prose is a long
        # text that ENDS a sentence.
        looks_like_prose = ((len(text) > 160 and text.rstrip().endswith("."))
                            or re.match(r"^(?:\(\s*[a-z]\s*\)\s*)?(indicates|shows|gives|lists|is|are|was|were|"
                                        r"presents|summaris|describ)", tail, re.I)
                            # (...or the label CITED mid-sentence: PHY12L ch12 p003's column opens
                            # `Fig. 12.1, they directed a beam of ...`, the end of `as shown in`
                            # overleaf -- typed a caption, it took Figure 12.1's place)
                            or re.match(r"^\s*,|^\s*\)?\s*[a-z]", tail))
        # ...unless it is SET as a caption: its label a bold run of its own, the text below body
        # size. Figure 1.8's caption (BIO12L ch01 p010) is 197 characters ending in a full stop,
        # `Figure 1.8` in Bookman-Demi at 9.5pt over 10.5pt prose, and was typed a paragraph.
        label = re.match(r"^(FIGURE|Figure|Fig\.|TABLE|Table)\s*\d+\.\d+", text).group(0)
        set_as_caption = (runs and runs[0].get("b") and runs[0]["t"].strip().startswith(label)
                          and size < body_size * 0.97)
        if set_as_caption or not looks_like_prose:
            return "figure_caption"
    # A note set in the MARGINAL RAIL, not in the measure. The rail mirrors every page, so
    # testing only the left edge found it on versos and missed it on every recto -- measured on
    # BIO11L ch3 p007, whose rail runs x 0.70-0.95 and whose marginal labels classified as body
    # paragraphs. The measure is 0.588 of the sheet wide in both Biology classes, so anything
    # starting beyond 0.68 is past the end of the widest measure a page can set.
    # A rail note is also NARROW. On a recto the measure itself starts at x 0.10, so a block set a
    # half-point under body size ran the whole measure and still passed the left-edge test:
    # BIO11L ch02 p011's `The three-domain system has also been proposed...` (10pt against
    # 10.5pt, 0.588 wide) became a side box. The rail is about 0.17 of the sheet wide.
    if ((x0f < 0.30 or x0f > 0.68) and size < body_size
            and (bbox[2] - bbox[0]) / page_w < 0.40):
        return "side_note"
    if re.match(r"^\(?[ivx]+\)|^\(?[a-d]\)|^\d+\.\s", text.strip()):
        return "list"
    return "paragraph"


def split_head_line(text, runs):
    """`24 Biology` / `Plant Kingdom 29` -> (folio, head_text, folio_at). Else (None, text, None).

    NCERT sets the folio and the running head on ONE line at opposite ends of the measure, and
    PyMuPDF returns them as one block because they share a baseline. Measured on BIO11L ch3:
    p002 gives `24 Biology` (folio at the left, i.e. the outer edge of a verso) and p007 gives
    `Plant Kingdom 29` (folio at the right, the outer edge of a recto). Filed whole, that block
    read as a body paragraph whose first word was a number.

    `folio_at` is "start" or "end", which is independent evidence of the page side: the folio is
    always in the OUTER margin, so folio-at-start means verso and folio-at-end means recto.
    """
    t = (text or "").strip()
    m = re.match(r"^(\d{1,3})\s+(\S.*)$", t)
    if m:
        return int(m.group(1)), m.group(2).strip(), "start"
    m = re.match(r"^(.*\S)\s+(\d{1,3})$", t)
    if m:
        return int(m.group(2)), m.group(1).strip(), "end"
    if re.fullmatch(r"\d{1,3}", t):
        return int(t), "", None
    return None, t, None


def visible_drawings(page, hairlines=False):
    """Every filled or stroked path, with `rect` cut to the part of it that actually PRINTS.

    A path's own rect is not where it prints: a clip path decides that. Figure 10.2's pale-blue
    panel (BIO11L ch10 p004) is a radial gradient drawn as ~100 concentric rings, the outer ones
    spanning x 0.24-1.21 of the page, all clipped to the panel at 0.59-0.86. Clustering the raw
    rects built a figure box running to x=1.03 and starting below the panel's top, so the crop
    cut the Early Prophase circle in half and padded into blank margin. The clip stack is read
    from `get_drawings(extended=True)`: a clip at level L bounds every item nested deeper than L.
    A path clipped away entirely is not returned.

    A ZERO-AREA SCISSOR IS NOT A CLIP. Figure 3.2's drawn panels (BIO11L ch03 p028) sit inside
    clips MuPDF reports as `[494,513,498,513]` -- no height -- yet the artwork prints. Honouring
    them emptied every path in panels (a)-(c) and their labels fell out as loose paragraphs, so
    a degenerate scissor is treated as unknown and the enclosing clip stays in force.
    """
    vis = _read_drawings(page)[0]
    return vis if hairlines else [d for d in vis if not d.get("hairline")]


def path_rects(page):
    """Every path's own rect, clipped or not -- what `get_drawings()` reports, from the same read."""
    return _read_drawings(page)[1]


def _read_drawings(page):
    # Keyed by the file's normalised full path: the figure join opens the same PDF as
    # `source_pdfs/...` where the extractor used `source_pdfs\...`, missed the cache, and
    # re-read p014's 1.83 million paths -- the BIO12L ch01 build ran 45 minutes.
    key = (os.path.normcase(os.path.abspath(page.parent.name)), page.number)
    if key not in _DRAWINGS:
        _DRAWINGS[key] = _disk_cached(page, key[0])
    return _DRAWINGS[key]


# AND ONE READ PER PAGE ACROSS BUILDS. A chapter is rebuilt many times while it is checked, and
# every build walked every page's drawings again (BIO12L ch01: 25 pages, p014 alone 51s). The
# reads are kept on disk under `cache/drawings/<pdf sha256>/`, keyed by the file's CONTENT, so
# a changed PDF can never be served an old read. Only the fields the pipeline uses are kept,
# compressed: a dense page is ~3 MB and loads in a second. Bump `_DRAW_CACHE_VERSION` whenever
# `_visible_drawings` or `_coarse_drawings` changes what it returns.
_DRAW_CACHE_VERSION = 2
_DRAW_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "cache", "drawings")
_DRAW_KEEP = ("type", "rect", "fill", "color", "width", "fill_opacity", "seqno", "items", "coarse",
              "hairline")
_PDF_SHA = {}


def _pdf_sha(path):
    if path not in _PDF_SHA:
        import hashlib
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        _PDF_SHA[path] = h.hexdigest()[:20]
    return _PDF_SHA[path]


def _disk_cached(page, path):
    import pickle
    import zlib
    try:
        f = os.path.join(_DRAW_CACHE_DIR, _pdf_sha(path),
                         "p%04d.v%d.pkl.z" % (page.number + 1, _DRAW_CACHE_VERSION))
    except OSError:
        f = None
    if f and os.path.exists(f):
        try:
            with open(f, "rb") as fh:
                return pickle.loads(zlib.decompress(fh.read()))
        except Exception:                                   # noqa: BLE001 -- re-read below
            pass
    if _content_bytes(page) > _HEAVY_PAGE_BYTES:
        coarse = _coarse_drawings(page)
        got = (coarse, [d["rect"] for d in coarse])
    else:
        vis, raw = _visible_drawings(page)
        slim = []
        for d in vis:
            y = {k: d[k] for k in _DRAW_KEEP if k in d}
            it = y.get("items") or []
            # A long path is artwork; consumers only count its segments' kinds.
            y["items"] = it if len(it) <= 16 else [(i[0],) for i in it[:17]]
            slim.append(y)
        got = (slim, raw)
    if f:
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            tmp = f + ".tmp%d" % os.getpid()
            with open(tmp, "wb") as fh:
                fh.write(zlib.compress(pickle.dumps(got, protocol=5), 1))
            os.replace(tmp, f)
        except OSError:
            pass
    return got


# ONE READ PER PAGE. Five steps walk a page's drawings (figure clustering, drawn marks, fills,
# panels, vector ink), and BIO12L ch01 p014 holds 1.83 million paths -- a 281 MB content stream
# that takes four minutes per read, so the chapter never finished building. Reads are kept for
# the life of the process, keyed by file and page.
_DRAWINGS = {}
#: Compressed content above this is drawn artwork too dense to walk path by path. BIO12L ch01
#: p014 is 24.7 MB; the largest page of BIO11L ch01-ch10 is 2 MB.
_HEAVY_PAGE_BYTES = 8_000_000


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * 255))) for c in rgb[:3])


#: Resolution of the one low-resolution render `_fill_shows` samples per page.
_DECOR_CHECK_DPI = 36


def _fill_shows(page, rect, fill, cache):
    """True when a filled shape's colour actually PRINTS over a fair part of its own box.

    A clip is not the only way a shape is hidden: it can be painted and then covered. Figure
    2.10 (BIO12L ch02 p010) draws two peach rounded shapes and paints its picture over them, so
    the book shows none of either -- and the render, drawing decor over the crop, showed both
    above the ovum. The page is rendered once, small, and a shape whose colour covers under a
    fiftieth of its interior is not decoration anyone can see (the opener's green frame,
    mostly under its photograph, still shows round the edges and is kept).
    """
    if "pix" not in cache:
        cache["pix"] = page.get_pixmap(dpi=_DECOR_CHECK_DPI, alpha=False)
    pix = cache["pix"]
    k = _DECOR_CHECK_DPI / 72.0
    x0, y0 = int(rect.x0 * k) + 1, int(rect.y0 * k) + 1
    x1, y1 = int(rect.x1 * k) - 1, int(rect.y1 * k) - 1
    if x1 <= x0 or y1 <= y0:
        return True                       # too small to sample: keep it
    want = [round(c * 255) for c in fill[:3]]
    hit = tot = 0
    for y in range(max(0, y0), min(pix.height, y1)):
        for x in range(max(0, x0), min(pix.width, x1)):
            px = pix.pixel(x, y)
            tot += 1
            hit += sum(abs(a - b) for a, b in zip(px, want)) <= 45
    return not tot or hit >= tot / 50


def page_decor(page, figure_boxes, ruled_boxes=(), head_bar=False):
    """The page's decoration as the PDF draws it: [{z, kind, bbox_pt, fill, stroke, width,
    opacity, radius}], in paint order (`z` is MuPDF's sequence number, the same order the page
    is painted in).

    THE BOOK'S PANELS ARE VECTOR SHAPES, AND ONLY THEIR MEASUREMENT REPRODUCES THEM. The Class 12
    opener (BIO12L ch01 p003) paints a pale-green panel #d4ead4 over the whole head of the page,
    an orange band #f7941d under it, a peach rounded box #fee6cb behind the contents list and a
    green frame behind the photograph; the summary sits in a tinted box with a double rule and
    captions on tinted strips. None of that is an image, so none of it was cut as art, and the
    render drew the panel's colour behind each title line instead -- boxes round the words --
    and no band, box or tint at all.

    Kept: filled or stroked shapes of a panel's size (>= 20 x 6pt, or a rule >= 40pt long), and
    a rounded box (a few curve segments). Left out: anything centred inside a figure (that is
    the figure's own drawing), the watermark and its 10% mask, a white page ground, and paths
    reaching far off the page.
    """
    import book_design
    pw, ph = page.rect.width, page.rect.height
    out = []
    _pix = {}
    strips = []
    for d in visible_drawings(page, hairlines=True):
        if d.get("coarse"):
            return None
        r = d["rect"]
        w, h = r.width, r.height
        fill, stroke = d.get("fill"), (d.get("color") if "s" in (d.get("type") or "") else None)
        # THE RUNNING HEAD'S SMALL PIECES (Hindi books): the 2pt dark rule closing the grey tab and
        # the two 9.5pt squares, grey and cyan, beside the book's name -- all under a panel's size.
        headpiece = bool(re.ACTIVE and fill and not stroke and not d.get("hairline")
                         and 0.06 * ph < r.y0 and r.y1 < 0.14 * ph
                         and ((w >= 100 and 1 <= h < 4) or (7 <= w <= 14 and 7 <= h <= 14)))
        # A GRADIENT BAND IS A RUN OF SLIVERS. PHY11's opener sets a cyan-to-white band above
        # and below the chapter title as ~100 filled rectangles ~1.7pt wide, each a shade
        # lighter (PHY11L ch01 p001). Each is far under a panel's 20pt, so every sliver was
        # dropped and the opener printed no bands at all. They are collected here and joined
        # into one band below.
        if (not headpiece and fill and not stroke and not d.get("hairline") and w < 20 and 2 <= h <= 60
                # (an example panel's 9pt side bar, its panel only 57pt deep at the page's foot: PHY12LH ch02 p028)
                and not (re.ACTIVE and 7 <= w and h >= 4 * w)
                and [it[0] for it in d.get("items") or []] == ["re"]):
            strips.append((r, fill, d.get("seqno")))
            continue
        # A stroked straight line is recorded as the band of ink it prints (`rect` already
        # carries the stroke's width): a filled rule, so it draws at its true weight.
        if d.get("hairline"):
            fill, stroke = stroke, None
        if not fill and not stroke:
            continue
        if r.x0 < -0.1 * pw or r.x1 > 1.1 * pw or r.y0 < -0.1 * ph or r.y1 > 1.1 * ph:
            continue
        # FURNITURE BLEEDS. A folio tab or band runs off the trim; it is never a figure's own
        # drawing, however a figure box lies, and its thin keyline (5pt under BIO12L ch01's
        # folio tab) counts too. On p012 an early figure box covered the tab's centre and the
        # tab was dropped, leaving the white folio `12` on white.
        bleeds = r.x0 <= 1 or r.y0 <= 1 or r.x1 >= pw - 1 or r.y1 >= ph - 1
        panel = (w >= 20 and h >= 6 and w * h >= 300) or (bleeds and w >= 20 and h >= 2)
        # ...and a tall NARROW BAR: PHY12L's Summary pages set a 13pt cyan stripe down the grey
        # side band (p037-p039), under the 20pt width and dropped -- the band printed plain grey
        # (a SHORT band carries one too: PHY12L ch05 p014's Summary starts at the page foot, its
        # band 77pt deep, and the stripe went -- h >= 4 w is a stripe, whatever its length)
        if fill and not stroke and 4 <= w < 20 and (h >= 100 or h >= 4 * w):
            panel = True
        rule = stroke and ((w >= 40 and h < 3) or (h >= 40 and w < 3))
        # THE RUNNING HEAD'S RULE IS A FILLED BAR. PHY11 closes its running head with a 474 x 4pt
        # cyan bar under it: too thin for a panel, not stroked, so it was dropped and no page drew
        # it (PHY11L ch01, 2026-10-28). A long, thin filled bar at the head of the page is a rule.
        if head_bar and fill and not stroke and h < 6 and w >= 0.5 * pw and r.y1 < 0.12 * ph:
            rule = True
        if d.get("hairline"):
            panel, rule = False, max(w, h) >= 40
            # a table's grid and a figure's own lines are in their crops, not page decoration
            if any(f[0] - 2 <= (r.x0 + r.x1) / 2 <= f[2] + 2 and f[1] - 2 <= (r.y0 + r.y1) / 2
                   <= f[3] + 2 for f in ruled_boxes):
                continue
        panel = panel or headpiece
        if not (panel or rule):
            continue
        items = [it[0] for it in d.get("items") or []]
        # A RADICAL SIGN IS NOT A BOX. The book draws `√` as an open stroke of one to three
        # straight segments (tick, stem, vinculum); measured as a panel it printed a rectangle
        # round `vr2 + vw2` and `352 + 122` (PHY11L ch03 p005). A box closes its outline.
        # (Up to five segments: PHY11L ch03 p018's summary sets `sqrt(ax^2 + ay^2)` as tick,
        # two stem pieces and the vinculum. Open means its last point is not its first.)
        if (not fill and stroke and not rule and items and all(k == "l" for k in items)
                and len(items) <= 5 and not d.get("closePath")):
            seg = d.get("items") or []
            p0, p1 = seg[0][1], seg[-1][2]
            if abs(p0.x - p1.x) > 1 or abs(p0.y - p1.y) > 1:
                continue
        # A box is a few straight sides, or a rounded box: four corners of at most two curve
        # segments each (the opener's contents box is 4 sides + 8 curves).
        if any(k not in ("re", "qu", "l", "c") for k in items) or len(items) > 16:
            continue                      # an outline of artwork, not a box
        # A CURVE THAT DOES NOT CLOSE IS ARTWORK. Fig. 5.12's parabola (PHY11L ch05 p019) is one
        # open stroked curve; its figure is cut from vector ink later, so no figure box covered
        # it here, and measured as a rounded box it printed a blue arc under the axis, through
        # the caption. A rounded box closes its outline.
        # (only paths of lines and curves: a `re`/`qu` item ends in an int, not a point --
        # PHY12O ch15 crashed here)
        if ("c" in items and not fill and not d.get("closePath")
                and all(k in ("l", "c") for k in items)):
            seg = d.get("items") or []
            p0, p1 = seg[0][1], seg[-1][-1]
            if abs(p0.x - p1.x) > 1 or abs(p0.y - p1.y) > 1:
                continue
        if items.count("c") > 8 or items.count("l") > 6:
            continue
        frac = (r.x0 / pw, r.y0 / ph, r.x1 / pw, r.y1 / ph)
        # (a COLOURED panel is never the watermark, whatever its place: PHY12O ch01 p003's
        # `Unification of electricity and magnetism` panel, #c7eafb, sits where the watermark
        # does and was left out -- the box printed with no panel; the watermark's own 10% mask
        # is caught by its opacity)
        if ((book_design.is_watermark(frac) and not (fill and max(fill[:3]) - min(fill[:3]) > 0.08))
                or (fill and (d.get("fill_opacity") or 1) < 0.2)):
            continue
        if fill and min(fill) > 0.97 and w * h > 0.6 * pw * ph:
            continue                      # the white ground
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        if bleeds:
            figure_boxes_here = []
        else:
            figure_boxes_here = figure_boxes
        # (a shape reaching well OUT of the figure is not the figure's: PHY12L ch01 p012's Example
        # panel bar, 9pt wide and the panel's full height, had its centre in Fig. 1.6's box and was
        # dropped -- the page drew only the part the crop held, a blue stub beside the figure)
        # (a PANEL'S SIDE BAR needs to be all but wholly inside: PHY12L ch03 p021's Example 3.7
        # bar runs the panel's height, 72% of it beside Fig. 3.19, and printed as a stub beside
        # the figure only)
        _in_frac = 0.95 if (4 <= w < 20 and h >= 100) else 0.7
        if not headpiece and any(f[0] <= cx <= f[2] and f[1] <= cy <= f[3] and w * h < 0.7 * (f[2] - f[0]) * (f[3] - f[1])
               and (min(r.y1, f[3]) - max(r.y0, f[1])) >= _in_frac * h
               for f in figure_boxes_here):
            continue
        # (the Hindi opener's middle band is covered but for the 9pt strip along its foot)
        if fill and panel and not (re.ACTIVE and w > 0.95 * pw and h > 100
                                   ) and not _fill_shows(page, r, fill, _pix):
            _pix.setdefault("hidden", []).append(r)
            continue                      # painted, then covered: the book never shows it
        # ...and so is the OUTLINE drawn round it as a separate path, which the colour test
        # cannot see through: Figure 2.10's two shapes left their thin black keylines behind.
        if not fill and stroke and panel and any(
                abs(r.x0 - q.x0) < 0.6 and abs(r.y0 - q.y0) < 0.6
                and abs(r.x1 - q.x1) < 0.6 and abs(r.y1 - q.y1) < 0.6
                for q in _pix.get("hidden", [])):
            continue
        radius = 0.0
        if "c" in items:
            c0 = next(it for it in d["items"] if it[0] == "c")
            radius = round(min(abs(c0[1].x - c0[4].x), abs(c0[1].y - c0[4].y)) or
                           max(abs(c0[1].x - c0[4].x), abs(c0[1].y - c0[4].y)), 1)
            # (a corner drawn in two arcs: PHY12LH ch08 p005's box of Maxwell's equations)
            if re.ACTIVE and sum(i_[0] == "c" for i_ in d["items"]) == 8:
                flat = [min(i_[1].x, i_[2].x) - r.x0 for i_ in d["items"]
                        if i_[0] == "l" and abs(i_[1].y - i_[2].y) < .1 and abs(i_[1].x - i_[2].x) > .5 * r.width]
                if flat and 0 < min(flat) < .2 * r.width:
                    radius = round(min(flat), 1)
        out.append({"z": d.get("seqno"), "kind": "rule" if rule and not panel else "panel",
                    "bbox_pt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                    "fill": _hex(fill) if fill else None,
                    "stroke": _hex(stroke) if stroke else None,
                    "width": round(d.get("width") or 0, 2) if stroke else None,
                    "opacity": round(d["fill_opacity"], 3)
                    if fill and (d.get("fill_opacity") or 1) < 0.999 else None,
                    "radius": radius or None})
    out.extend(_gradient_bands(strips, figure_boxes))
    return out


def _gradient_bands(strips, figure_boxes):
    """Join `page_decor`'s slivers into bands: slivers sharing a top and bottom (to 0.6pt) that
    touch side by side, at least 12 of them and 60pt wide, whose colour CHANGES along the run --
    a bar chart's bars keep one colour and sit inside their figure's box, so neither is taken.
    Each band keeps its colour stops (at most 12, evenly spaced) for a left-to-right gradient."""
    rows = {}
    for r, fill, z in strips:
        key = next((k for k in rows if abs(k[0] - r.y0) < 0.6 and abs(k[1] - r.y1) < 0.6), None)
        rows.setdefault(key or (r.y0, r.y1), []).append((r, fill, z))
    bands = []
    for row in rows.values():
        row.sort(key=lambda t: t[0].x0)
        run = [row[0]]
        for t in row[1:] + [None]:
            if t is not None and t[0].x0 <= run[-1][0].x1 + 1.0:
                run.append(t)
                continue
            x0, x1 = run[0][0].x0, run[-1][0].x1
            y0 = min(q[0].y0 for q in run)
            y1 = max(q[0].y1 for q in run)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            colours = [_hex(q[1]) for q in run]
            if (len(run) >= 12 and x1 - x0 >= 60 and len(set(colours)) >= 3
                    and not any(f[0] <= cx <= f[2] and f[1] <= cy <= f[3] for f in figure_boxes)):
                k = min(12, len(run))
                picks = sorted({round(i * (len(run) - 1) / (k - 1)) for i in range(k)})
                stops = [[round((run[i][0].x0 + run[i][0].x1) / 2 - x0, 2) / (x1 - x0),
                          colours[i]] for i in picks]
                stops = [[round(min(max(p_, 0.0), 1.0), 4), c] for p_, c in stops]
                bands.append({"z": min(q[2] for q in run if q[2] is not None)
                              if any(q[2] is not None for q in run) else None,
                              "kind": "panel",
                              "bbox_pt": [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)],
                              "fill": colours[0], "stroke": None, "width": None,
                              "opacity": None, "radius": None, "gradient": stops})
            # ...and a SQUARE is a square, not a sliver: PHY12L's opener sets two ~19pt tiles,
            # grey and cyan, at the band's foot; under the 20pt panel size they were collected
            # as gradient strips, a run of one, and dropped
            elif len(run) <= 2:
                for q in run:
                    qr = q[0]
                    qx, qy = (qr.x0 + qr.x1) / 2, (qr.y0 + qr.y1) / 2
                    if (qr.width >= 10 and qr.height >= 10
                            and 0.5 <= qr.width / qr.height <= 2.0
                            and not any(f[0] <= qx <= f[2] and f[1] <= qy <= f[3]
                                        for f in figure_boxes)):
                        bands.append({"z": q[2], "kind": "panel",
                                      "bbox_pt": [round(qr.x0, 2), round(qr.y0, 2),
                                                  round(qr.x1, 2), round(qr.y1, 2)],
                                      "fill": _hex(q[1]), "stroke": None, "width": None,
                                      "opacity": None, "radius": None})
            run = [t] if t is not None else []
    return bands


def _stamp_image_z(page, elements):
    """Give each placed picture element its paint-order number (`z`), matched by box from the
    page's bbox log, so page art can be drawn in the book's order among `page_decor` shapes:
    on the Class 12 opener the green panel is painted OVER the header picture's lower half."""
    log = [(i, b) for i, (kind, b) in enumerate(page.get_bboxlog()) if "image" in kind]
    for e in elements:
        if e["role"] not in ("page_furniture", "figure"):
            continue
        eb = e["bbox_pt"]
        best = None
        for i, b in log:
            ix = min(eb[2], b[2]) - max(eb[0], b[0]); iy = min(eb[3], b[3]) - max(eb[1], b[1])
            if ix <= 0 or iy <= 0:
                continue
            u = ((eb[2] - eb[0]) * (eb[3] - eb[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy)
            iou = ix * iy / u if u else 0
            if iou > 0.9 and (best is None or iou > best[1]):
                best = (i, iou)
        if best:
            e["z"] = best[0]


def _content_bytes(page):
    doc = page.parent
    # (a Length can be an indirect object, `5 0 R` -- PHY12O ch15 -- and int() of that crashed
    # the build; the raw stream's own size is the same number)
    def _len(x):
        v = doc.xref_get_key(x, "Length")[1] or "0"
        try:
            return int(v)
        except ValueError:
            try:
                return len(doc.xref_stream_raw(x) or b"")
            except Exception:
                return 0
    return sum(_len(x) for x in page.get_contents())


def _coarse_drawings(page, cell=4.0):
    """A page too dense to walk path by path, as its painted area on a `cell`-pt grid.

    `get_bboxlog` gives every path's printed box in under a minute where `get_drawings` takes
    four; the boxes are merged into grid rows of touching cells, so clustering sees the same
    outline of ink from a few thousand rects. No colours: a fill sampled from a page like this
    is artwork, never a tint the renderer needs.
    """
    import numpy as np
    w, h = page.rect.width, page.rect.height
    nx, ny = int(w // cell) + 1, int(h // cell) + 1
    grid = np.zeros((ny, nx), bool)
    # Vectorised: 1.8 million boxes in a Python loop took minutes. A box within one or two
    # cells each way (nearly all of them) marks its corner cells at once; the few larger ones
    # are painted one by one.
    b = np.array([bb for kind, bb in page.get_bboxlog() if "path" in kind], float).reshape(-1, 4)
    x0 = np.clip((b[:, 0] // cell).astype(int), 0, nx - 1)
    y0 = np.clip((b[:, 1] // cell).astype(int), 0, ny - 1)
    x1 = np.clip((b[:, 2] // cell).astype(int), 0, nx - 1)
    y1 = np.clip((b[:, 3] // cell).astype(int), 0, ny - 1)
    ok = (b[:, 2] > b[:, 0]) & (b[:, 3] > b[:, 1])
    small = ok & (x1 - x0 <= 1) & (y1 - y0 <= 1)
    for yy in (y0, y1):
        for xx in (x0, x1):
            grid[yy[small], xx[small]] = True
    for i in np.flatnonzero(ok & ~small):
        grid[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1] = True
    out = []
    for gy in range(ny):
        row = np.flatnonzero(np.diff(np.r_[0, grid[gy].astype(np.int8), 0]))
        for a, b in zip(row[::2], row[1::2]):
            r = pymupdf.Rect(a * cell, gy * cell, b * cell, (gy + 1) * cell) & page.rect
            if not r.is_empty:
                out.append({"type": "f", "rect": r, "fill": None, "coarse": True})
    return out


def _visible_drawings(page):
    out, raw, clips = [], [], []          # clips: [(level, effective rect)]
    for d in page.get_drawings(extended=True):
        lvl = d.get("level", 0)
        while clips and clips[-1][0] >= lvl:
            clips.pop()
        if d["type"] == "clip":
            r = pymupdf.Rect(d["scissor"])
            if r.width < 1 or r.height < 1:
                r = clips[-1][1] if clips else page.rect
            elif clips:
                r = r & clips[-1][1]
            clips.append((lvl, r))
            continue
        if d["type"] == "group" or "rect" not in d:
            continue
        r = pymupdf.Rect(d["rect"])
        raw.append(pymupdf.Rect(r))
        # A RULE HAS NO AREA. A straight stroked line is a zero-height rect, and `is_empty` threw
        # every one away -- so the orange double rule under EXERCISES and the grey bar under the
        # Class 12 contents box (BIO12L ch03-ch06) never reached `page_decor`. Such a line is
        # kept as the band its stroke paints, flagged `hairline`; `visible_drawings` hands it
        # only to callers that ask, so no other consumer sees a drawing it did not see before.
        hair = False
        if (r.is_empty and "s" in (d.get("type") or "") and (d.get("width") or 0) > 0
                and (r.width == 0) != (r.height == 0)
                and all(it[0] == "l" for it in d.get("items") or [])):
            half = d["width"] / 2.0
            r = (pymupdf.Rect(r.x0, r.y0 - half, r.x1, r.y1 + half) if r.height == 0
                 else pymupdf.Rect(r.x0 - half, r.y0, r.x1 + half, r.y1))
            hair = True
        if clips:
            r = r & clips[-1][1]
        if r.is_empty:
            continue
        out.append(dict(d, rect=r, hairline=True) if hair else dict(d, rect=r))
    return out, raw


def vector_figures(page, text_boxes, page_w, page_h, min_frac=0.025):
    """Figures the book DRAWS rather than places as an image.

    NCERT's flowcharts, arrows, ruled boxes and many diagrams are VECTOR art -- Figure 1.1
    (`Species -> Genus -> Family -> ... -> Kingdom`, on a pale yellow ground) has no image
    block at all, so an extractor that only looks for image blocks reports the page as having
    no figure. Measured on BIO11L ch01 p008: 0 image figures found, and the page prints one.

    The drawings ARE in the PDF -- `page.get_drawings()` returns every filled and stroked path.
    They are clustered by occupancy, the same way image slivers are, and any cluster that
    overlaps real text is dropped: a paragraph's underline or a table's rules are drawing
    operations too, and they are not figures.

    This is the FALLBACK. Where A2L has run, the agent's own `figure` bbox is better -- it is
    one judgement about what the reader sees, rather than an inference from path geometry.
    """
    # THE PAGE'S OWN FURNITURE IS DRAWN, TOO. The Class 11 header band, its grey strip, the
    # white folio tab and the green footer bar are all filled rectangles -- vector, exactly like
    # a flowchart. Clustering drawings without excluding them made the BAND the best-scoring
    # "figure" on the page, so a page-wide green strip with `8  BIOLOGY` in it was cropped and
    # dropped into the running text under the caption `Figure 1.1 Taxonomic`.
    #
    # Furniture lives in known zones: the head of the sheet and its foot. Nothing inside them
    # is artwork, so nothing inside them is clustered.
    HEAD_ZONE, FOOT_ZONE = 0.13, 0.92
    rects = []
    for d in visible_drawings(page):
        r = d["rect"]
        if r.width <= 0 or r.height <= 0:
            continue
        if r.width >= 0.97 * page_w and r.height >= 0.97 * page_h:
            continue                      # the page ground
        if r.y1 / page_h <= HEAD_ZONE or r.y0 / page_h >= FOOT_ZONE:
            continue                      # header band / strip / folio tab / footer bar
        if r.width >= 0.95 * page_w:
            continue                      # a full-bleed bar is furniture, never a figure
        # A SHAPE TOUCHING THE TRIM IS FURNITURE (the rule `page_decor` keeps). The Class 12
        # folio tab runs off the left edge two-thirds down; clustered with Figure 4.1 (BIO12L
        # ch04 p004) and Figure 4.11 (p018) it pulled both boxes to x 0. Not on a coarse page:
        # its strips are rows of grid cells, and a row reaching the trim is not furniture (BIO12L
        # ch01 p014's Figure 1.11 then clustered across into the next column).
        if not d.get("coarse") and (r.x0 <= 1 or r.x1 >= page_w - 1):
            continue
        # THE WATERMARK'S MASK IS A PATH. Every page of BIO11L ch02 carries one solid black
        # fill at exactly the watermark's rect (65,192)-(532,658). It touches every drawing in
        # the middle of the page, so clustering fused all of a page's figures, the mask and the
        # text into one page-sized blob -- which the text test below then threw away, and
        # Figures 2.1, 2.3 and 2.6 rendered as labels with no artwork. No real figure is one
        # path covering a third of the page; a drawing is made of many small ones.
        frac = (r.x0 / page_w, r.y0 / page_h, r.x1 / page_w, r.y1 / page_h)
        if design_lib.is_watermark(frac) or r.width * r.height > 0.30 * page_w * page_h:
            continue
        # A PANEL OR ITS FRAME -- a shape round a block of running text -- is no artwork:
        # PHY11O ch06 p009's Example 6.7 box (fill and frame) stands just over Fig. 6.6, was
        # clustered into the figure, and the example lost its box (its lines were striped blue)
        if r.width > 60 and any(tb[0] >= r.x0 - 2 and tb[2] <= r.x1 + 2 and tb[1] >= r.y0 - 2
                                and tb[3] <= r.y1 + 2 and (tb[2] - tb[0]) > 0.4 * r.width
                                and (tb[3] - tb[1]) > 20 for tb in text_boxes):
            continue
        rects.append((r.x0, r.y0, r.x1, r.y1))
    if len(rects) < 3:
        return []
    merged = merge_image_blocks(rects, page_w, page_h, gap_pt=9.0, min_pt=28.0)
    out = []
    for (x0, y0, x1, y1), n_parts in merged:
        w, h = (x1 - x0) / page_w, (y1 - y0) / page_h
        if w < min_frac or h < min_frac:
            continue
        if n_parts < 3:
            continue                      # a rule or a single box is not a figure
        # A cluster that sits on top of running text is page decoration, not artwork.
        covered = sum(1 for tb in text_boxes
                      if tb[0] >= x0 - 2 and tb[2] <= x1 + 2
                      and tb[1] >= y0 - 2 and tb[3] <= y1 + 2)
        if covered > 3:
            continue
        out.append(((x0, y0, x1, y1), n_parts))
    return out


def _absorb_drawn_marks(page, elements, page_w, page_h, pad=14.0):
    """Grow each figure to take in the small DRAWN marks beside it.

    Not every label is text. Figure 3.3's `(a)` under the Selaginella photograph (BIO11L ch03
    p031) is drawn as vector outlines, not set as a character -- the text layer has no `(a)`
    there at all -- and `vector_figures` discards clusters that small as dust. So the crop
    stopped at the photograph's edge and panel (a) printed with no label while (b), (c), (d)
    had theirs. A small cluster within the label reach of a figure is taken into it, by the
    same rules as a text label: it may not make the figure overlap another figure, and the
    grown box may not reach running text (so the crop never bakes prose into the picture).
    """
    figs = [e for e in elements if e["role"] == "figure"]
    if not figs:
        return
    texts = [e["bbox_pt"] for e in elements if e["role"] not in
             ("figure", "page_furniture") and (e.get("text") or "").strip()]
    rects = []
    for d in visible_drawings(page):
        r = d["rect"]
        if 0 < r.width < 40 and 0 < r.height < 40 and r.y0 / page_h > 0.13 and r.y1 / page_h < 0.92:
            rects.append((r.x0, r.y0, r.x1, r.y1))
    if not rects:
        return
    for (mx0, my0, mx1, my1), _n in merge_image_blocks(rects, page_w, page_h, gap_pt=3.0, min_pt=4.0):
        mb = [mx0, my0, mx1, my1]
        if (mx1 - mx0) > 40 or (my1 - my0) > 40 or any(_overlaps(mb, t) for t in texts):
            continue
        near = [f for f in figs if _overlaps(mb, f["bbox_pt"], pad)]
        if len(near) != 1:
            continue
        fig = near[0]
        fb = fig["bbox_pt"]
        grown = [min(fb[0], mx0), min(fb[1], my0), max(fb[2], mx1), max(fb[3], my1)]
        if any(o is not fig and _overlaps(grown, o["bbox_pt"]) for o in figs):
            continue
        if any(_overlaps(grown, t, _CROP_PAD) and not _overlaps(fb, t, _CROP_PAD) for t in texts):
            continue
        fig["bbox_pt"] = grown


def merge_image_blocks(boxes, page_w, page_h, gap_pt=5.0, min_pt=10.0):
    """Thousands of image slivers -> the few real figures they are fragments of.

    A SCANNED NCERT FIGURE IS NOT ONE IMAGE BLOCK. Measured on BIO11L ch3: pages 6, 9 and 11
    return 3174, 3880 and 2625 image blocks, nearly all of them ZERO points tall and two or
    three points wide -- the figure is carried as a stack of single-scan-line strips. Taking
    those at face value produced 9683 "figures" in a 14-page chapter that prints four, and any
    consumer cutting crops from them would have written 9683 one-pixel PNGs.

    The strips are merged by occupancy rather than pairwise: the page is rasterised onto a
    `gap_pt` grid, each box marks the cells it covers, and the connected regions of marked cells
    are the figures. That is O(area) rather than O(n^2), which matters at 3880 boxes, and it
    joins a figure's parts across the small gaps the strips leave between them.

    Components smaller than `min_pt` on BOTH sides are dropped as scan dust -- a real NCERT
    figure is tens of points across, and keeping the dust is what fills a chapter's figure
    folder with blank crops.
    """
    if not boxes:
        return []
    cell = max(2.0, gap_pt)
    nx, ny = int(page_w / cell) + 2, int(page_h / cell) + 2
    owner = {}
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        cx0, cx1 = int(x0 / cell), int(max(x1, x0 + 0.1) / cell)
        cy0, cy1 = int(y0 / cell), int(max(y1, y0 + 0.1) / cell)
        for cx in range(max(0, cx0), min(nx, cx1 + 1)):
            for cy in range(max(0, cy0), min(ny, cy1 + 1)):
                owner.setdefault((cx, cy), []).append(idx)
    seen, merged = set(), []
    for start in list(owner):
        if start in seen:
            continue
        stack, cells, members = [start], [], set()
        seen.add(start)
        while stack:
            c = stack.pop()
            cells.append(c)
            members.update(owner.get(c, ()))
            cx, cy = c
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                n = (cx + d[0], cy + d[1])
                if n in owner and n not in seen:
                    seen.add(n)
                    stack.append(n)
        xs0 = min(boxes[i][0] for i in members)
        ys0 = min(boxes[i][1] for i in members)
        xs1 = max(boxes[i][2] for i in members)
        ys1 = max(boxes[i][3] for i in members)
        if (xs1 - xs0) < min_pt and (ys1 - ys0) < min_pt:
            continue
        merged.append(((xs0, ys0, xs1, ys1), len(members)))
    merged.sort(key=lambda m: (m[0][1], m[0][0]))
    return merged


def classify_image(bbox, page_w, page_h, design, tall_ground=False, scan=False):
    """`figure` or `page_furniture` for a non-text block -- see note 6 in the module docstring."""
    frac = (bbox[0] / page_w, bbox[1] / page_h, bbox[2] / page_w, bbox[3] / page_h)
    if design_lib.is_page_ground(frac) or (tall_ground and design_lib.is_tall_ground(frac)):
        return "page_furniture", "page ground"
    # A SCAN'S PAGE IMAGE IS PLACED WITH A MARGIN. The old Class 12 A4 scans put each page's one
    # image at 0.025-0.975 x 0.07-0.93 -- 0.95 x 0.86, under `is_page_ground`'s 0.97 -- so every
    # page's scan was typed a "figure". Where A2L claimed that element its box was replaced and
    # nothing showed; where it did not, a whole-page figure survived beside the real one, and
    # BIO12O ch02/ch03 attached one page's crop to 5 figures on 5 different pages. On a page
    # with no text layer there is nothing for a page-sized image to be but the page itself.
    if scan and (frac[2] - frac[0]) > 0.85 and (frac[3] - frac[1]) > 0.80:
        return "page_furniture", "page ground"
    if design_lib.is_watermark(frac):
        return "page_furniture", "watermark"
    if design is not None and design_lib.is_header_art(frac, design):
        return "page_furniture", "header art"
    if design is not None and design_lib.is_qr_code(frac, design):
        return "page_furniture", "qr code"
    return "figure", None


def _line_rows(lines):
    """A block's line objects grouped into PRINTED ROWS, rows top to bottom, each left to right.

    PyMuPDF orders a block's lines by its own stream, which for a caption set as a little table
    is column by column: Figure 3.1's caption (BIO11L ch03 p025) came out `(a) Green algae (i)
    Volvox (ii) Ulothrix Figure 3.1 Algae : (b) Brown algae ...`, the figure number in the
    middle. A row is every line whose height overlaps it by half -- a superscript `th` raised
    3pt above `20` still overlaps its line, so it stays where it was printed.
    """
    rows = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1] + l["bbox"][3]) / 2):
        y0, y1 = ln["bbox"][1], ln["bbox"][3]
        for r in rows:
            ov = min(y1, r["y1"]) - max(y0, r["y0"])
            if ov >= 0.5 * min(y1 - y0, r["y1"] - r["y0"]):
                r["lines"].append(ln)
                r["y0"], r["y1"] = min(r["y0"], y0), max(r["y1"], y1)
                break
        else:
            rows.append({"y0": y0, "y1": y1, "lines": [ln]})
    rows.sort(key=lambda r: r["y0"])
    return [sorted(r["lines"], key=lambda l: l["bbox"][0]) for r in rows]


_LABEL_ROW = re.compile(r"^\s*(?:\(\s*[a-z](?:\s*-\s*[ivx]+)?\s*\)\s*)+$")


def _line_text(ln):
    return "".join(s.get("text", "") for s in ln.get("spans", []))


def _split_offcolumn_tail(blocks, gap=40.0):
    """A block's LAST lines, set well left of all its others in another face, are their own block.

    The Unit 3 biography (BIO11L ch08 p002) prints the portrait's caption `G.N. Ramachandran`
    (Bookman-Demi, x 100) under the photograph, and the text layer files it as the last line of
    the biography beside it (Bookman-Light, every line at x 246). The paragraph's box then
    spanned the portrait -- the render set the biography over the photograph -- and the agent's
    text, which never repeats the caption, replaced the name out of the chapter. Trailing lines
    starting > `gap` points left of every other line, in a different face, are split off.
    """
    def face(lines):
        c = collections.Counter()
        for ln in lines:
            for s in ln.get("spans", []):
                if s.get("text", "").strip():
                    c[s.get("font")] += len(s["text"].strip())
        return c.most_common(1)[0][0] if c else None

    def union(lines):
        bs = [ln["bbox"] for ln in lines]
        return (min(b[0] for b in bs), min(b[1] for b in bs),
                max(b[2] for b in bs), max(b[3] for b in bs))
    out = []
    for b in blocks:
        lines = b.get("lines") if b.get("type") == 0 else None
        if not lines or len(lines) < 3:
            out.append(b)
            continue
        # The block's own left edge is where MOST of its lines start: a two-line caption tail
        # must not set the bar for its own second line.
        x0s = sorted(round(ln["bbox"][0]) for ln in lines)
        main_x0 = x0s[len(x0s) // 2]
        k = len(lines)
        while k > 2 and _line_text(lines[k - 1]).strip() and lines[k - 1]["bbox"][0] < main_x0 - gap:
            k -= 1
        if k < len(lines) and min(ln["bbox"][0] for ln in lines[:k]) < main_x0 - gap:
            k = len(lines)                  # the block's body starts out there too: not a tail
        tail, rest = lines[k:], lines[:k]
        # ...or a caption: `Figure 10.2 c to e : A diagrammatic / view of stages in Mitosis`
        # (BIO11L ch10 p124) is mostly in the paragraph's own light face, under its picture at x
        # 80 while the Cytokinesis paragraph runs at x 257 -- glued on, it widened that paragraph
        # over the figure and the caption was lost. A tail that opens with its label goes too.
        is_caption = bool(tail) and _CAPTION_START.match(_line_text(tail[0]).strip())
        if not tail or (face(tail) == face(rest) and not is_caption):
            out.append(b)
            continue
        out.append({**b, "lines": rest, "bbox": union(rest)})
        out.append({**b, "lines": tail, "bbox": union(tail)})
    return out


def _drop_hidden_text(page, raw):
    """White text that the page PAINTS OVER is not printed.

    PHY12L ch08 p006 draws a white sideways `EXAMPLE 8.1` (a tab left from another layout), then
    paints the Hertz panel's blue fill and his portrait over it: nothing of it shows, but the
    text layer returns it and it printed as a white tab across the portrait. A white span that a
    fill or an image painted after it (the paint order is the page's bbox log, the texttrace's
    `seqno`) covers is dropped from the text dict."""
    try:
        log = page.get_bboxlog()
        trace = page.get_texttrace()
    except Exception:
        return
    hidden = []
    # (never a PAGE-SCALE paint: the `not to be republished` watermark is an image laid over
    # the whole text area after everything else -- see-through, it covered the white sideways
    # `HEINRICH RUDOLF HERTZ (1857-1894)` on the same page, which then went missing)
    page_area = page.rect.width * page.rect.height
    # ...and text of ANY ink under a later OPAQUE fill: the Notes page closing PHY12L ch09 draws
    # its running head `Physics`, then a white panel over the whole head band -- the book shows
    # no head there, ours printed one. (An image hides only white text.)
    opaque = set()
    try:
        for dr in page.get_drawings():
            # (a WHITE fill only: a tint painted after its text is blended over it in print --
            # PHY11O ch05 p009's Newton box paints its pale blue after its title `Isaac Newton
            # (1642 - 1727)`, which the book shows; dropped, the title ran into the paragraph)
            if (dr.get("fill") is not None and (dr.get("fill_opacity") or 1.0) >= 0.99
                    and min(dr["fill"]) >= 0.95):
                opaque.add(dr.get("seqno"))
    except Exception:
        pass
    for t in trace:
        if not t.get("color"):
            continue
        white = min(t["color"]) >= 0.95
        b = t["bbox"]
        area = max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)
        for k_, (kind, r) in enumerate(log[t["seqno"] + 1:], start=t["seqno"] + 1):
            if kind not in ("fill-path", "fill-image", "fill-imgmask"):
                continue
            if not white and not (kind == "fill-path" and k_ in opaque):
                continue
            if (r[2] - r[0]) * (r[3] - r[1]) > 0.3 * page_area:
                continue
            ov = (max(0.0, min(b[2], r[2]) - max(b[0], r[0]))
                  * max(0.0, min(b[3], r[3]) - max(b[1], r[1])))
            if ov >= 0.9 * area:
                hidden.append((b, tuple(round(c * 255) for c in t["color"][:3])))
                break
    if not hidden:
        return

    # (only a span IN THE HIDDEN TEXT'S OWN INK: a hidden copy and the visible text can share
    # a box -- PHY11O ch05 p009's Newton title -- and the visible one went with the copy)
    def gone(s):
        sb = s["bbox"]
        c = s.get("color") or 0
        ink = ((c >> 16) & 255, (c >> 8) & 255, c & 255)
        a = max((sb[2] - sb[0]) * (sb[3] - sb[1]), 1e-6)
        return any((max(0.0, min(sb[2], h[2]) - max(sb[0], h[0]))
                    * max(0.0, min(sb[3], h[3]) - max(sb[1], h[1]))) >= 0.8 * a
                   and max(abs(ink[i] - hc[i]) for i in range(3)) <= 24
                   for h, hc in hidden)
    for b in raw.get("blocks") or []:
        if b.get("type") != 0:
            continue
        for ln in b.get("lines") or []:
            ln["spans"] = [s for s in ln.get("spans") or [] if not gone(s)]
        b["lines"] = [ln for ln in b.get("lines") or [] if ln["spans"]]
    raw["blocks"] = [b for b in raw["blocks"] if b.get("type") != 0 or b.get("lines")]


def _split_imprint_lines(blocks):
    """The page's imprint is a block of its own, even when the layer files it IN a paragraph's
    block: PHY12L ch14 p003's `Reprint 2025-26` is the last line of the block holding the page's
    last paragraph, so it was never classed `reprint_line` -- it was joined into the prose and
    printed beside `... at absolute zero.`, a stray `2025-26` over the line above."""
    out = []
    for b in blocks:
        lines = b.get("lines") if b.get("type") == 0 else None
        if lines and len(lines) > 1:
            imp = [ln for ln in lines
                   if is_imprint("".join(s.get("text") or "" for s in ln.get("spans") or []))]
            if imp and len(imp) < len(lines):
                keep = [ln for ln in lines if not any(ln is x for x in imp)]
                def box(ls):
                    return [min(l["bbox"][0] for l in ls), min(l["bbox"][1] for l in ls),
                            max(l["bbox"][2] for l in ls), max(l["bbox"][3] for l in ls)]
                out.append(dict(b, lines=keep, bbox=box(keep)))
                out.append(dict(b, lines=imp, bbox=box(imp), number=(b.get("number") or 0) + 0.5))
                continue
        out.append(b)
    return out


def _join_nuclide_splits(blocks):
    """Two blocks the text layer cut INSIDE A NUCLIDE are one: PHY12L ch13 p006 prints `16/8 O`
    (mass number over atomic number) in its prose, and each such line ends one block with the
    raised `16` and opens the next with the lowered `8 O nucleus ...` on the SAME row. The pieces
    were joined to the wrong paragraphs, and `8 O nucleus to be 15.99053 u. 8 O nucleus is less
    ...` was left over, printed across the page's text. A block whose last line ends in a small
    number, followed by a block whose first line starts at that end, on that row, with a small
    digit, is joined to it -- to a fixpoint, the page chains several."""
    def small_num(span, ref):
        t = (span.get("text") or "").strip()
        return bool(t) and t.isdigit() and span.get("size", 99) < 0.75 * ref
    out = []
    for b in blocks:
        prev = out[-1] if out else None
        if (prev is not None and prev.get("type") == 0 and b.get("type") == 0
                and prev.get("lines") and b.get("lines")):
            la, fb = prev["lines"][-1], b["lines"][0]
            sa = [s for s in la.get("spans") or [] if (s.get("text") or "").strip()]
            sb = [s for s in fb.get("spans") or [] if (s.get("text") or "").strip()]
            ref = max((s.get("size", 0) for s in sa + sb), default=0)
            if (sa and sb and small_num(sa[-1], ref) and small_num(sb[0], ref)
                    and abs(fb["bbox"][1] - la["bbox"][1]) < 4
                    and -8 <= fb["bbox"][0] - la["bbox"][2] <= 2):
                prev["lines"] = prev["lines"] + b["lines"]
                prev["bbox"] = [min(prev["bbox"][0], b["bbox"][0]), min(prev["bbox"][1], b["bbox"][1]),
                                max(prev["bbox"][2], b["bbox"][2]), max(prev["bbox"][3], b["bbox"][3])]
                continue
        out.append(b)
    return out


def _drop_overprint(blocks, tol=1.0):
    """One line for text the page draws several times over itself, marked bold.

    FAKE BOLD. NCERT sets some headings in a light italic and thickens it by drawing the same
    text repeatedly, each copy nudged a fraction of a point: BIO11L ch04 p047 draws `Class --
    Cyclostomata` FIVE times, offsets within 0.35pt. The text layer returns every copy, so the
    heading read `Class -- CyclostomataClass -- CyclostomataClass -- ...` and overflowed its box.
    A line whose text matches a kept line drawn within `tol` points of it is the same ink: it
    is dropped, and the kept copy is flagged bold (PyMuPDF flag 16), because that is how it
    prints. Text repeated ELSEWHERE on the page is untouched.
    """
    # A COPY OF THE LINE'S START IS THE SAME INK TOO. BIO12L ch01 p011 thickens the label of
    # `(i) Autogamy : In this type, pollination ...` by drawing `Autogamy` four more times at the
    # line's own origin. Those copies matched no whole line, so one was kept beside the full line:
    # the text held `Autogamy` twice, its bold copy was placed on the NEXT `Autogamy` in the
    # paragraph (`rare. Autogamy in such flowers`, printed plain) and the label stayed unbold.
    # Such a copy is dropped and the full line's leading characters are flagged bold.
    every = [(ln, _line_text(ln).strip()) for b in blocks
             if b.get("type") == 0 for ln in b.get("lines") or []]
    prefix_copies = set()
    for ln, t in every:
        for other, ot in every:
            if (other is ln or not t or len(ot) <= len(t) or not ot.startswith(t)
                    or abs(other["bbox"][0] - ln["bbox"][0]) >= tol
                    or abs(other["bbox"][1] - ln["bbox"][1]) >= tol):
                continue
            prefix_copies.add(id(ln))
            done = 0
            for s in other["spans"]:
                if done >= len(t):
                    break
                if s["text"].strip():
                    s["flags"] = s.get("flags", 0) | 16
                done += len(s["text"].lstrip() if done == 0 else s["text"])
            break
    kept = []                                   # (text, x0, y0, line)
    out = []
    for b in blocks:
        if b.get("type") != 0 or not b.get("lines"):
            out.append(b)
            continue
        lines = []
        for ln in b["lines"]:
            if id(ln) in prefix_copies:
                continue
            t = _line_text(ln).strip()
            x0, y0 = ln["bbox"][0], ln["bbox"][1]
            twin = next((k for k in kept if t and k[0] == t
                         and abs(k[1] - x0) < tol and abs(k[2] - y0) < tol), None)
            if twin:
                for s in twin[3]["spans"]:
                    s["flags"] = s.get("flags", 0) | 16
                continue
            kept.append((t, x0, y0, ln))
            lines.append(ln)
        if lines:
            bx = [l["bbox"] for l in lines]
            out.append({**b, "lines": lines,
                        "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                 max(x[2] for x in bx), max(x[3] for x in bx))})
    return out


_CAPTION_START = re.compile(r"^\s*(?:Figure|FIGURE|Fig\.|TABLE|Table)\s*\d")


def _caption_beside_label(elements):
    """A caption printed as its label with the words set BESIDE it is one caption.

    PHY11L ch07 p006 sets `Fig. 7.7` and, on the same row to its right, the block `The mass m is
    in a mine located at a depth d ...`. A2 read no caption there, so the words were taken as one
    of the figure's labels and the chapter's Fig. 7.7 had no caption text. A bare-label caption
    takes the block that starts on its first row within 30pt to its right.
    """
    gone = set()
    for cap in elements:
        if cap.get("role") != "figure_caption" or not re.fullmatch(
                r"\s*fig(ure)?\.?\s*\d+\.\d+\s*", cap.get("text") or "", re.I):
            continue
        cb = cap["bbox_pt"]
        nxt = next((e for e in elements if e is not cap and id(e) not in gone
                    and e.get("role") in ("paragraph", "side_note") and e.get("bbox_pt")
                    and 0 <= e["bbox_pt"][0] - cb[2] <= 30 and abs(e["bbox_pt"][1] - cb[1]) <= 4
                    and (e.get("text") or "").strip()), None)
        if nxt is None:
            continue
        nb = nxt["bbox_pt"]
        cap["text"] = cap["text"].rstrip() + " " + nxt["text"].strip()
        cap["runs"] = (cap.get("runs") or []) + [{**((cap.get("runs") or [{}])[-1]), "t": " "}] + (
            nxt.get("runs") or [])
        cap["bbox_pt"] = [min(cb[0], nb[0]), min(cb[1], nb[1]), max(cb[2], nb[2]), max(cb[3], nb[3])]
        cap["_x0"], cap["_x1"] = cap["bbox_pt"][0], cap["bbox_pt"][2]
        cap["_lines"] = sorted((cap.get("_lines") or []) + (nxt.get("_lines") or []),
                               key=lambda l: l[0][3])
        cap["line_count"] = max(cap.get("line_count") or 1, nxt.get("line_count") or 1)
        gone.add(id(nxt))
    return [e for e in elements if id(e) not in gone]


def _join_caption_lines(elements, gap_pt=4.0):
    """A caption's second line, set as a block of its own, is still the caption.

    The text layer can return a two-line caption as two blocks: Figure 8.2 (BIO11L ch08 p006)
    gives `Figure 8.2 Diagram showing comparison of` and, 1.7pt under it, `eukaryotic cell with
    other organisms`; Figure 8.10 gives its `(b) Diagrammatic representation ...` line apart. The
    second block was classed as a side note, placed in reading order after the next paragraph,
    so the join could not hand it to the agent's caption and it printed as a box of loose text.
    A block directly under a `Figure n.m` caption, inside its width and in its type size, is
    the caption's next line.
    """
    caps = [e for e in elements if e["role"] == "figure_caption"
            and _CAPTION_START.match(e.get("text") or "") and e.get("runs")]
    gone = set()
    for cap in caps:
        size = cap["runs"][-1].get("size")
        grown = True
        while grown:
            grown = False
            cb = cap["bbox_pt"]
            for i, e in enumerate(elements):
                if i in gone or e is cap or e["role"] not in ("side_note", "paragraph", "list"):
                    continue
                eb, txt = e["bbox_pt"], (e.get("text") or "").strip()
                if not txt or not e.get("runs") or _CAPTION_START.match(txt):
                    continue
                # It STARTS under the caption; it may run wider than the first line. Figure 1.2's
                # first line `Figure 1.2 (a) A typical stamen;` (BIO12L ch01 p005) is shorter than
                # `(b) three-dimensional cut section`, which was refused, absorbed into the
                # figure as a label, and lost from the caption. The type size keeps prose out.
                # A caption's `Note:` is set a little apart -- 4.7pt under Figure 4.11's last line
                # (BIO12L ch04 p018) -- and was printed as a loose paragraph under the figure.
                reach = 8.0 if re.match(r"(?i)note\s*:", txt) else gap_pt
                # (a line holding a built-up fraction stands further off: PHY12L ch07 p003's
                # Figure 7.3 caption line `peak current im by I = im/√2 = 0.707 im.` is 6.3pt
                # under `FIGURE 7.3 The rms current I is related to the` -- refused, it printed
                # twice, once in the caption and once as loose text under it)
                if e["role"] == "side_note" and size:
                    reach = max(reach, 0.75 * size)
                # (a CENTRED caption's next lines may start a little left of its first: PHY12L
                # ch02 p020's `FIGURE 2.18 The electric field inside a` starts at x 81.4, its
                # `cavity of any conductor ...` lines at 78.4 -- refused, they were matched to the
                # prose beside the figure and printed inside the caption)
                if not (-1.0 <= eb[1] - cb[3] <= reach
                        and cb[0] - 6 <= eb[0] < cb[2]):
                    continue
                # (a script's smaller type is not another size: PHY12L ch02 p012's Figure 2.13
                # caption line `system of charges q1 and q2 is` has 6.2pt subscripts, was refused,
                # and the caption lost `directly proportional to the product` under it)
                # (nor is a symbol's: the same line's `=` signs are set at 9.0pt in its 9.5pt)
                if size is None or any(abs((r.get("size") or 0) - size) > 0.3 for r in e["runs"]
                                       if not r.get("script")
                                       and re.search(r"\w", r.get("t") or "")):
                    continue
                # A TABLE's caption runs on in its own bold: `Table 4.1: Contrasting Traits
                # Studied by` / `Mendel in Pea` (BIO12L ch04 p005). Only a bold line continues it,
                # so the header row under it is never taken.
                if re.match(r"\s*(TABLE|Table)", cap.get("text") or "") and not all(
                        r.get("b") for r in e["runs"] if (r.get("t") or "").strip()):
                    continue
                cap["text"] = cap["text"].rstrip() + " " + txt
                cap["runs"] = cap["runs"] + [dict(cap["runs"][-1], t=" ")] + e["runs"]
                cap["bbox_pt"] = [min(cb[0], eb[0]), cb[1], max(cb[2], eb[2]), eb[3]]
                cap["_x0"], cap["_x1"] = cap["bbox_pt"][0], cap["bbox_pt"][2]
                cap["_lines"] = (cap.get("_lines") or []) + (e.get("_lines") or [])
                cap["line_count"] = (cap.get("line_count") or 1) + (e.get("line_count") or 1)
                gone.add(i)
                grown = True
                break
    return [e for i, e in enumerate(elements) if i not in gone]


def _split_caption_columns(blocks, row_gap=20.0):
    """A figure caption and the prose in the NEXT COLUMN are two blocks, even when the text
    layer delivers them as one.

    Measured on BIO11L ch04 p038: the left column's `Figure 4.2 Showing germinal layers : (a)
    Diploblastic (b) Triploblastic` and the right column's paragraph `Animals in which the cells
    are arranged in two embryonic layers ...` arrive as ONE block. Read row by row they
    interleave, the agent's paragraph text then replaced the whole block, and the caption
    disappeared from the chapter.

    The caption's group is its `Figure n.m` line plus every line joined to it -- on the same
    row within `row_gap` points, or overlapping it horizontally. It is split off only when what
    is left is a separate column that shares no horizontal span with it, so a caption set as a
    little table (Figure 3.1's label beside its rows) stays whole, and a table row is never cut.
    """
    out = []
    for b in blocks:
        lines = b.get("lines") if b.get("type") == 0 else None
        cap = next((l for l in lines or [] if _CAPTION_START.match(_line_text(l))), None)
        if not cap:
            out.append(b)
            continue
        group, grown = [cap], True
        gx0, gx1 = cap["bbox"][0], cap["bbox"][2]
        while grown:
            grown = False
            for l in lines:
                if any(l is g for g in group):
                    continue
                x0, y0, x1, y1 = l["bbox"]
                same_row = any(min(y1, g["bbox"][3]) - max(y0, g["bbox"][1]) > 0
                               and (x0 - g["bbox"][2] < row_gap and g["bbox"][0] - x1 < row_gap)
                               for g in group)
                below = any(0 <= y0 - g["bbox"][3] < 14.0 for g in group)
                if same_row or (below and min(x1, gx1) - max(x0, gx0) > 0):
                    group.append(l)
                    gx0, gx1 = min(gx0, x0), max(gx1, x1)
                    grown = True
        rest = [l for l in lines if not any(l is g for g in group)]
        if not rest or any(min(l["bbox"][2], gx1) - max(l["bbox"][0], gx0) > 0 for l in rest):
            out.append(b)
            continue
        for part in (group, rest):
            bx = [l["bbox"] for l in part]
            out.append({**b, "lines": part,
                        "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                 max(x[2] for x in bx), max(x[3] for x in bx))})
    return out


_BODY_INKS = (0x231f20, 0x000000)


def _split_caption_from_prose(blocks):
    """A caption set wholly in a colour ends where the text in body ink begins.

    PHY12O sets every caption in cyan -- `FIGURE 3.19` and its words alike -- and on ch03 p020
    the text layer delivered `FIGURE 3.19` with `Solution` / `(a) The network is a simple series
    ...` (black, the example's own text) as one block. Typed a caption from its first line, the
    whole solution was set in the caption's narrow box down the middle of the page, over the
    example's equations. Only a caption whose lines are ALL in a non-body ink is cut, at the
    first line that opens in body ink: a Class 11 caption sets a cyan `Fig. 5.12` and black words
    on one line, and is never touched.
    """
    out = []
    for b in blocks:
        lines = b.get("lines") if b.get("type") == 0 else None
        if not lines or not _CAPTION_START.match(_line_text(lines[0])):
            out.append(b)
            continue

        def ink(l):
            sp = [s for s in l.get("spans") or [] if (s.get("text") or "").strip()]
            return sp[0].get("color") if sp else None

        def all_colour(l):
            sp = [s for s in l.get("spans") or [] if (s.get("text") or "").strip()]
            return bool(sp) and all(s.get("color") not in _BODY_INKS for s in sp)
        cut = None
        for k, l in enumerate(lines):
            if k == 0:
                if not all_colour(l):
                    break
                continue
            if ink(l) in _BODY_INKS:
                cut = k
                break
            if not all_colour(l):
                break
        # ...and, whatever the inks, at a line that OPENS AN ANSWER OR AN EXAMPLE: PHY11O ch02
        # p004's `Fig. 2.3` came with Example 2.2's `Answer We have, parallax angle θ = 40°` as
        # one block, and the answer printed blue and italic in the caption's narrow box
        if cut is None:
            cut = next((k for k, l in enumerate(lines) if k >= 1 and re.match(
                r"\s*(?:Answer|Solution|Example\s+\d)\b", _line_text(l))), None)
        if cut is None:
            out.append(b)
            continue
        for part in (lines[:cut], lines[cut:]):
            bx = [l["bbox"] for l in part]
            out.append({**b, "lines": part,
                        "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                 max(x[2] for x in bx), max(x[3] for x in bx))})
    return out


def _split_head_from_title(blocks, page_h):
    """The running head is its own line, even when the text layer files it with a title.

    BIO12L ch03 p010 prints `BIOLOGY` (8pt, y 0.077) above the orange 30pt `EXERCISES`, and the
    layer returns both as ONE block. It classified as a chapter title, `EXERCISES` opened the
    section and `BIOLOGY` was left over as a content box in the JSON, the Markdown and the page.
    A first row in the head zone (top 11% of the page) set at under 60% of the size of the rows
    below it is split off as a block of its own, which then classifies as the running head.
    """
    out = []
    for b in blocks:
        if b.get("type") != 0 or len(b.get("lines") or []) < 2:
            out.append(b)
            continue
        rows = _line_rows(b["lines"])
        if len(rows) < 2:
            out.append(b)
            continue

        def size(r):
            return max((s["size"] for ln in r for s in ln["spans"] if s["text"].strip()),
                       default=0)
        head, rest = rows[0], [ln for r in rows[1:] for ln in r]
        top = min(ln["bbox"][1] for ln in head)
        if top < 0.11 * page_h and 0 < size(head) < 0.6 * max(size(r) for r in rows[1:]):
            for part in (head, rest):
                bx = [ln["bbox"] for ln in part]
                out.append({**b, "lines": part,
                            "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                     max(x[2] for x in bx), max(x[3] for x in bx))})
            continue
        out.append(b)
    return out


def _split_sideways_labels(blocks):
    """A block of SIDEWAYS lines lying apart along the page is one block per label.

    PHY12L ch05 p009 prints the `EXAMPLE 5.3` tab beside the end of Example 5.3 and the
    `EXAMPLE 5.4` tab beside Example 5.4, one column of rotated type; PyMuPDF gives both as one
    block, and the two labels became one side note drawn at the second tab's place. Lines set
    top-to-bottom (or bottom-to-top) with a gap of more than two type sizes along the page between
    them are separate blocks.
    """
    out = []
    for b in blocks:
        lines = b.get("lines") or []
        if (b.get("type") != 0 or len(lines) < 2
                or not all(l.get("dir") and round(abs(l["dir"][1])) == 1 for l in lines)):
            out.append(b)
            continue
        size = max((s.get("size") or 0) for l in lines for s in l["spans"]) or 10.0
        groups = []
        for l in sorted(lines, key=lambda l: l["bbox"][1]):
            if groups and l["bbox"][1] - max(x["bbox"][3] for x in groups[-1]) <= 2 * size:
                groups[-1].append(l)
            else:
                groups.append([l])
        if len(groups) == 1:
            out.append(b)
            continue
        for g in groups:
            out.append(dict(b, lines=g, bbox=(min(l["bbox"][0] for l in g),
                                              min(l["bbox"][1] for l in g),
                                              max(l["bbox"][2] for l in g),
                                              max(l["bbox"][3] for l in g))))
    return out


def _split_heading_from_body(blocks):
    """A numbered heading is its own block, even when the text layer files the prose under it.

    PHY11L ch01 p001 returns `1.2 THE INTERNATIONAL SYSTEM OF UNITS` (cyan Bookman-Demi) and the
    paragraph `In earlier time scientists ...` (black Bookman-Light) as ONE block; it typed as a
    section heading and the paragraph became a heading's body, missing from the page. The leading
    rows that open with `n.m` and are set bold or in colour are split from the plain rows below.
    """
    def styled(row):
        spans = [s for ln in row for s in ln["spans"] if s["text"].strip()]
        return bool(spans) and all((s.get("flags", 0) & 16) or "Demi" in s.get("font", "")
                                   or "Bold" in s.get("font", "")
                                   or (s.get("color", 0) not in (0, 0x231F20)) for s in spans)

    out = []
    for b in blocks:
        if b.get("type") != 0 or len(b.get("lines") or []) < 2:
            out.append(b)
            continue
        rows = _line_rows(b["lines"])
        first = " ".join(s["text"] for ln in rows[0] for s in ln["spans"]).strip()
        k = 0
        while k < len(rows) and styled(rows[k]):
            k += 1
        if 0 < k < len(rows) and re.match(r"^\d+(\.\d+)+\s+\S", first):
            for part in (rows[:k], rows[k:]):
                lines = [ln for r in part for ln in r]
                bx = [ln["bbox"] for ln in lines]
                out.append({**b, "lines": lines,
                            "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                     max(x[2] for x in bx), max(x[3] for x in bx))})
            continue
        out.append(b)
    return out


def _split_numbered_exercises(blocks, chapter_num):
    """Each exercise `C.k` is its own block (Physics numbers its exercises `1.1` ... `1.17`).

    The layer returned exercises 1.3-1.7 as ONE block and 1.8 with 1.10 as another, and as a
    `n.m` line set bold they typed as section headings: five questions vanished into one
    heading's title and three printed as one paragraph (PHY11L ch01 p011). A block is cut at
    every row that opens with this chapter's `C.k` number, and the pieces are marked so the
    classifier types them as the questions they are."""
    num_re = re.compile(r"^\s*%d\.\d{1,2}\s" % chapter_num)
    out = []
    for b in blocks:
        if b.get("type") != 0 or not b.get("lines"):
            out.append(b)
            continue
        rows = _line_rows(b["lines"])
        starts = [k for k, r in enumerate(rows)
                  if num_re.match(" ".join(s["text"] for ln in r for s in ln["spans"]) + " ")]
        if not starts:
            out.append(b)
            continue
        cuts = ([0] if starts[0] else []) + starts + [len(rows)]
        for a, z in zip(cuts, cuts[1:]):
            lines = [ln for r in rows[a:z] for ln in r]
            if not lines:
                continue
            bx = [ln["bbox"] for ln in lines]
            out.append({**b, "lines": lines, "_exercise": a in starts,
                        "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                                 max(x[2] for x in bx), max(x[3] for x in bx))})
    return out


def _trim_line_start(ln, k):
    """Cut the first `k` characters off a text line, span by span (text and `chars` alike)."""
    for s in ln.get("spans") or []:
        if k <= 0:
            break
        cut = min(k, len(s.get("text", "")))
        s["text"] = s["text"][cut:]
        if s.get("chars"):
            s["chars"] = s["chars"][cut:]
            if s["chars"]:
                s["bbox"] = (s["chars"][0]["bbox"][0],) + tuple(s["bbox"][1:])
        k -= cut
    ln["spans"] = [s for s in ln.get("spans") or [] if s.get("text")]


def _drop_span_copies(blocks, tol=1.0):
    """Fake bold drawn as many copies of each SPAN, cut into lines differently, kept once.

    PHY12L ch05 p002 draws `5.2 THE BAR MAGNET` five times, each copy offset by 0.2-0.4pt, and
    the layer cuts every copy into different line pieces (`5.2  T`, `5.2  T`+`HE`, `HE`,
    `HE`+` B` ...), so no piece is another's whole line or its start and `_drop_overprint` kept
    most of them: the heading read `5.2 TheHEhe B BarARar M MagnetAGNET`, its small-caps runs
    set its size, and a garbled copy printed beside A2's heading (ch12 p002's `12.2
    AlphaLPHAlpha-parARTICLE...`). A span with the same text as one already kept, starting
    within `tol` of it on both axes, is the same ink: it goes, and the kept span is bold.
    (Compared regardless of case: one copy can be a small-caps face's lower case, another the
    fake capitals drawn over it -- ch12's `lpha-par` over `LPHA-PAR`.)
    """
    kept = {}
    rows_ = collections.defaultdict(list)          # int(y0) -> kept spans

    def on_row(y0):
        return [k for d in (-1, 0, 1) for k in rows_.get(int(y0) + d, ())
                if abs(k["bbox"][1] - y0) < tol]
    out = []
    for b in blocks:
        if b.get("type") != 0 or not b.get("lines"):
            out.append(b)
            continue
        lines = []
        for ln in b["lines"]:
            spans = []
            for s in ln.get("spans") or []:
                t = s.get("text") or ""
                if not t.strip():
                    spans.append(s)
                    continue
                x0, y0 = s["bbox"][0], s["bbox"][1]
                twin = next((k for k in kept.get(t.lower(), ())
                             if abs(k["bbox"][0] - x0) < tol and abs(k["bbox"][1] - y0) < tol
                             and k is not s), None)
                if twin is not None:
                    twin["flags"] = twin.get("flags", 0) | 16
                    continue
                # ...or cut at a different letter: ch12 p002's copies hold `ARTICLE` and
                # `TICLE` begun inside it. A span starting inside a kept span on its baseline,
                # repeating that span's text from the letter it starts on, is the same ink: the
                # repeated part goes and only what runs past the kept span stays.
                cut = None
                for k in on_row(y0):
                    kt, kb = k.get("text") or "", k["bbox"]
                    if not (kb[0] + tol < x0 < kb[2] - tol) or len(kt.strip()) < 2:
                        continue
                    w = (kb[2] - kb[0]) / max(len(kt), 1)
                    at = round((x0 - kb[0]) / w)
                    for i in (at, at - 1, at + 1):
                        if 0 < i < len(kt):
                            rest = kt[i:].lower()
                            if t.lower().startswith(rest) or rest.startswith(t.lower()):
                                cut = (k, len(rest))
                                break
                    if cut:
                        break
                if cut is not None:
                    k, n = cut
                    k["flags"] = k.get("flags", 0) | 16
                    if n >= len(t):
                        continue
                    s = dict(s, text=t[n:], bbox=(k["bbox"][2], s["bbox"][1], s["bbox"][2],
                                                  s["bbox"][3]))
                    t = s["text"]
                # ...and the other way round, a KEPT span starting inside this one (the copies
                # come in no fixed order): this one keeps only the letters before it
                x1 = s["bbox"][2]
                w = (x1 - s["bbox"][0]) / max(len(t), 1)
                for k in on_row(s["bbox"][1]):
                    kt, kb = (k.get("text") or "").lower(), k["bbox"]
                    if not (s["bbox"][0] + tol < kb[0] < x1 - tol) or len(kt.strip()) < 2:
                        continue
                    at = round((kb[0] - s["bbox"][0]) / w)
                    hit = next((i for i in (at, at - 1, at + 1) if 0 < i < len(t)
                                and (t[i:].lower().startswith(kt) or kt.startswith(t[i:].lower()))),
                               None)
                    if hit is not None and len(t[hit:]) <= len(kt):
                        k["flags"] = k.get("flags", 0) | 16
                        s = dict(s, text=t[:hit], bbox=(s["bbox"][0], s["bbox"][1], kb[0],
                                                        s["bbox"][3]))
                        t = s["text"]
                        break
                if not t.strip():
                    continue
                kept.setdefault(t.lower(), []).append(s)
                rows_[int(s["bbox"][1])].append(s)
                spans.append(s)
            if not any((s.get("text") or "").strip() for s in spans):
                continue
            if len(spans) != len(ln.get("spans") or []) or any(
                    a is not c for a, c in zip(spans, ln.get("spans") or [])):
                live = [s for s in spans if (s.get("text") or "").strip()]
                ln = dict(ln, spans=spans, bbox=(min(s["bbox"][0] for s in live),
                                                 min(s["bbox"][1] for s in live),
                                                 max(s["bbox"][2] for s in live),
                                                 max(s["bbox"][3] for s in live)))
            lines.append(ln)
        if lines and (len(lines) != len(b["lines"])
                      or any(a is not c for a, c in zip(lines, b["lines"]))):
            out.append(dict(b, lines=lines, bbox=(min(l["bbox"][0] for l in lines),
                                                  min(l["bbox"][1] for l in lines),
                                                  max(l["bbox"][2] for l in lines),
                                                  max(l["bbox"][3] for l in lines))))
        elif lines:
            out.append(b)
    return out


def _drop_overlap_copies(blocks, tol=1.0):
    """Fake bold drawn as OVERLAPPING PIECES, not whole copies, kept once.

    BIO11L ch12 p157 thickens the question `What then would be the maximum ...` with copies
    that start part-way along the line -- `What then would be the`, then `the maximum` begun
    inside it, then `maximum` again. No copy is a whole line or a line's start, so
    `_drop_overprint` kept them all: the text read `be the the maximum maximum`, the agent's
    text no longer matched, and only `What then would be` came out italic. A line that STARTS
    INSIDE another line's box on the same baseline and opens with that line's own ending is
    the same ink: the repeated part is cut (all of it, when nothing else is left), and both
    lines are flagged bold, as `_drop_overprint` flags whole copies.
    """
    rows = sorted((ln for b in blocks if b.get("type") == 0 for ln in b.get("lines") or []),
                  key=lambda ln: ln["bbox"][0])
    gone = set()
    for ln in rows:
        t = _line_text(ln)
        if not t.strip():
            continue
        x0, y0 = ln["bbox"][0], ln["bbox"][1]
        for o in rows:
            if o is ln or id(o) in gone or abs(o["bbox"][1] - y0) >= tol:
                continue
            if not (o["bbox"][0] + tol < x0 < o["bbox"][2] - tol):
                continue
            ot = _line_text(o).rstrip()
            def whole_words(j):
                head = t[:j].rstrip()
                return (len(head) >= 3 and ot.endswith(head)
                        and (len(ot) == len(head) or not re.alnum(ot[-len(head) - 1]))
                        and (j == len(t) or not re.alnum(t[j - 1]) or not re.alnum(t[j])))
            k = max((j for j in range(3, len(t) + 1) if whole_words(j)), default=0)
            if not k:
                continue
            # Bold where the ink is doubled: the copy, and only the TAIL of the line it lies
            # on -- `cent. What then would be` starts with plain `cent.`, drawn once.
            left = len(t[:k].rstrip())
            for s in reversed(o.get("spans") or []):
                if left <= 0:
                    break
                if s.get("text", "").strip():
                    s["flags"] = s.get("flags", 0) | 16
                left -= len(s.get("text", "").rstrip() if left == len(t[:k].rstrip())
                            else s.get("text", ""))
            # What is left of the line after the repeated part is bold only in the face of the
            # copy: `ammonotelic in nature.` (BIO11L ch16 p205) repeats the italic `ammonotelic`
            # and prints `in nature.` once, upright -- it came out bold, as did `(ETS) (Figure
            # 12.4) and it is` (ch12 p160). `the maximum` (ch12 p157) is the copy's own face.
            seen, head_fonts = 0, set()
            for s in ln.get("spans") or []:
                if s.get("text", "")[:max(0, k - seen)].strip():
                    head_fonts.add(s.get("font"))
                seen += len(s.get("text", ""))
            if not t[k:].strip():
                gone.add(id(ln))
            else:
                _trim_line_start(ln, k)
            for s in ln.get("spans") or []:
                if s.get("text", "").strip() and s.get("font") in head_fonts:
                    s["flags"] = s.get("flags", 0) | 16
            break
    if not gone:
        return blocks
    out = []
    for b in blocks:
        if b.get("type") == 0 and b.get("lines"):
            lines = [ln for ln in b["lines"] if id(ln) not in gone]
            if not lines:
                continue
            b = {**b, "lines": lines}
        out.append(b)
    return out


# THE SYMBOL FONT'S OWN CODES. A span in Adobe's `Symbol` face can reach the text layer as the
# Latin letter in that glyph's slot: PHY12L ch01 p029 prints ρ, Δ, ′ and → and the layer reads
# `r`, `D`, `¢`, `®` -- `the charge in a volume element DV is rDV`, `let DV®0` -- and the page
# read copied them. A Symbol span's letters are decoded through the font's encoding (a span
# already holding Greek is left alone).
_SYMBOL_ENC = dict(zip(
    "ABGDEZHQIKLMNXOPRSTUFCYWJabgdezhqiklmnxoprstufcywjv¢®Ð×¼¾½£¥",
    "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩϑαβγδεζηθικλμνξοπρστυφχψωϕϖ′→∠×…⏤⏐≤∞"))


def _decode_symbol_spans(raw):
    for b in raw.get("blocks") or []:
        for l in b.get("lines") or []:
            for s in l.get("spans") or []:
                f = s.get("font") or ""
                if re.fullmatch(r"(?i)symbol(?:,\w+|-\w+)?", f) and re.search(r"[A-Za-z¢®Ð]", s.get("text") or ""):
                    s["text"] = "".join(_SYMBOL_ENC.get(c, c) for c in s["text"])


_SYMBOL_FONT = re.compile(r"(?i)wingdings-?\s*3")   # the arrows font; bullets stay in their lists


def _split_marker_lines(blocks):
    """A line printed only in a symbol font is a marker, a block of its own.

    The Example marker ▶ of PHY11L is a Wingdings3 `u` set beside `Example 6.11`; the layer
    filed it with whatever block stood near -- the Answer under the example (ch06 p026), whose
    box then started on the example's first line and printed over it, or a left-column
    paragraph (p006), drawn across both columns."""
    def as_arrow(m):
        # as the arrow it draws, like the layer's own `⊳` markers: a bare `u` read as a word
        # (the Example's arrow `u` points RIGHT, ▶; the layer's own `⊳` is the answer's closing
        # mark, drawn pointing left -- kept apart so each prints as the book draws it)
        return dict(m, spans=[dict(s, text=("▶" if (s.get("text") or "").strip() in ("u", "▶") else "⊳")
                                   if (s.get("text") or "").strip() else s.get("text"))
                              for s in m.get("spans") or []])
    def lead_split(l):
        # A MARKER THAT OPENS A LINE OF TEXT: PHY11L ch13 sets the ▶ as the first span of
        # `u Example 13.1  On an average, a human`, so no line was the symbol alone, the glyph
        # printed nowhere, and the line's box began at the glyph, where `Example` was then set.
        # The span becomes a line of its own (a marker below) and the text line starts after it.
        sp = l.get("spans") or []
        # ...and a marker that CLOSES one (PHY11O ch02 p010: `... clock 2 is to be preferred to
        # clock 1.` then the old book's private-use arrow U+F074, padded with U+F020): split off
        # as a line of its own at the glyph's box -- `_pua` below reads it as the closing mark
        _pu = lambda s: re.sub(r"[\s]", "", s.get("text") or "")
        j = max((i for i, s in enumerate(sp) if _pu(s)), default=None)
        if (j is not None and j > 0 and _pu(sp[j]).endswith(("", ""))
                and re.match(r"TT[0-9A-Fa-f]+[Tt]00$", sp[j].get("font") or "")
                and any(_pu(s) for s in sp[:j]) and len(sp[j].get("chars") or []) == 0):
            glyph = dict(sp[j], text="")
            # the glyph's own box: the span's right end, one em wide
            gb = sp[j]["bbox"]
            em = max(gb[3] - gb[1], 6.0)
            glyph["bbox"] = (gb[2] - em * 0.8, gb[1], gb[2], gb[3])
            keep = [s for s in sp[:j] if _pu(s) or not re.search("", s.get("text") or "")]
            last = max((s for s in keep if _pu(s)), key=lambda s: s["bbox"][2])
            return ([dict(l, spans=keep, bbox=(l["bbox"][0], l["bbox"][1], last["bbox"][2], l["bbox"][3])),
                     dict(l, spans=[glyph], bbox=tuple(glyph["bbox"]))])
        k = next((i for i, s in enumerate(sp) if (s.get("text") or "").strip()), None)
        # (...and the old book's arrow, a `u` in an unnamed subset face, opening the label's own
        # line: PHY11O ch10-ch15 set `u Example 15.3 A steel wire ...` as one line, so the ▶ never
        # printed and the label lost its bold italic)
        _old_u = (k is not None and (sp[k].get("text") or "").strip() == "u"
                  and re.match(r"TT[0-9A-Fa-f]+[Tt]00$", sp[k].get("font") or "")
                  and re.match(r"\s*Example\b", "".join(s.get("text") or "" for s in sp[k + 1:])))
        if (k is None or not (_SYMBOL_FONT.search(sp[k].get("font") or "") or _old_u)
                or not any((s.get("text") or "").strip() for s in sp[k + 1:])):
            return [l]
        rest = [s for s in sp[k + 1:]]
        first = next(s for s in rest if (s.get("text") or "").strip())
        mark = dict(l, spans=[sp[k]], bbox=tuple(sp[k]["bbox"]))
        body = dict(l, spans=rest, bbox=(first["bbox"][0], l["bbox"][1], l["bbox"][2], l["bbox"][3]))
        return [mark, body]
    out = []
    for b in blocks:
        lines = b.get("lines") or []
        if b.get("type") != 0 or not lines:
            out.append(b)
            continue
        lines = [x for l in lines for x in lead_split(l)]
        b = dict(b, lines=lines)
        marks = [l for l in lines
                 if (all(_SYMBOL_FONT.search(s.get("font") or "") or not (s.get("text") or "").strip()
                         for s in l.get("spans") or [])
                     and any((s.get("text") or "").strip() for s in l.get("spans") or []))
                 # ...and the old book's same arrow: a lone `u` in an unnamed subset face
                 # (`TT320T00`, PHY11O ch09) came out as a paragraph saying "u"
                 or (_line_text(l).strip() in ("u", "", "")
                     and all(re.match(r"TT[0-9A-Fa-f]+[Tt]00$", s.get("font") or "")
                             for s in l.get("spans") or [] if (s.get("text") or "").strip()))]
        # (the old book's arrow as a private-use glyph, U+F074, in PHY11O ch02: ONE glyph for
        # both marks -- the opening one stands alone before `Example`, the closing one after the
        # answer's last words on its row, so its direction is read from where it stands)
        def _pua(m):
            if _line_text(m).strip() not in ("", ""):
                return m
            mb = m["bbox"]
            cy = (mb[1] + mb[3]) / 2
            before = any(l is not m and abs((l["bbox"][1] + l["bbox"][3]) / 2 - cy) < 4
                         and l["bbox"][2] <= mb[0] + 1 for l in lines)
            return dict(m, spans=[dict(sp, text=("⊳" if before else "▶"))
                                  if (sp.get("text") or "").strip() else sp
                                  for sp in m.get("spans") or []])
        _new = {id(m): _pua(m) for m in marks}
        lines = [_new.get(id(l), l) for l in lines]
        marks = [_new[id(m)] for m in marks]
        if not marks:
            out.append(b)
            continue
        if len(marks) == len(lines):
            out.append(dict(b, lines=[as_arrow(l) for l in lines]))
            continue
        rest = [l for l in lines if not any(l is m for m in marks)]
        def box(ls):
            return (min(l["bbox"][0] for l in ls), min(l["bbox"][1] for l in ls),
                    max(l["bbox"][2] for l in ls), max(l["bbox"][3] for l in ls))
        # (a marker OPENING the block's first line goes before it: after it, it stood between
        # PHY11O ch15's `Example 15.1 Given below are some` and `examples of wave motion ...`,
        # and the label's line was left a block of its own)
        r0 = box(rest)
        lead = [m for m in marks if m["bbox"][2] <= r0[0] + 1 and m["bbox"][1] <= r0[1] + 3]
        for m in lead:
            out.append(dict(b, lines=[as_arrow(m)], bbox=tuple(m["bbox"])))
        out.append(dict(b, lines=rest, bbox=r0))
        for m in marks:
            if not any(m is x for x in lead):
                out.append(dict(b, lines=[as_arrow(m)], bbox=tuple(m["bbox"])))
    return out


def _split_after_eq_number(blocks):
    """A text block that runs on past an equation's NUMBER is two blocks: the display, and what
    follows it.

    PHY12L ch03 p014's layer block holds `V = Potential difference between P and A / + ... / = ε
    (3.37)` and then `Thus, emf ε is the potential difference ...`. The display's rows are words,
    so the join gave the whole block to A2's `Thus` paragraph; (3.37) was measured on `= ε` alone
    and printed tiny, and the paragraph was drawn over the display's place and the caption beside
    it. The block is cut after the row that ends in a printed number at the right, `(3.37)`,
    when lines follow it.
    """
    out = []
    num = re.compile(r"\s*\(\s*\d{1,2}\.\d{1,3}\s*[a-z]?\s*\)\s*$")
    for b in blocks:
        lines = b.get("lines") or []
        if b.get("type") != 0 or len(lines) < 3:
            out.append(b)
            continue
        bx0, bx1 = b["bbox"][0], b["bbox"][2]
        cut = None
        for ln in lines:
            t = "".join(s["text"] for s in ln["spans"])
            if num.fullmatch(t) and ln["bbox"][0] > (bx0 + bx1) / 2:
                y1 = ln["bbox"][3]
                after = [l for l in lines if l["bbox"][1] >= y1 - 1.0]
                before = [l for l in lines if l["bbox"][1] < y1 - 1.0]
                if after and before:
                    cut = y1
                    break
        if cut is None:
            out.append(b)
            continue
        up = [l for l in lines if l["bbox"][1] < cut - 1.0]
        dn = [l for l in lines if l["bbox"][1] >= cut - 1.0]

        def _bb(ls):
            return (min(l["bbox"][0] for l in ls), min(l["bbox"][1] for l in ls),
                    max(l["bbox"][2] for l in ls), max(l["bbox"][3] for l in ls))
        out.append({**b, "lines": up, "bbox": _bb(up)})
        out.append({**b, "lines": dn, "bbox": _bb(dn)})
    return out


def _join_midsentence_blocks(blocks):
    """Two text blocks that are one sentence broken across the layer's block boundary are one.

    PHY12L ch03 p023's summary breaks its block INSIDE item 10(b): `(b) the relation between V
    and I depends on the sign of V for the same` ends block 10, `absolute value of V.` opens
    block 11 at the next line's pitch. The join could not split block 11 across A2's three
    blocks (the end of (b) and (c), `An example ...`, item 11): the (a)-(c) list printed in two
    lines' depth and item 11 was lost. A block is joined to the one before it only when that
    one's last line runs the full measure with no closing punctuation, and this one opens in
    lower case directly under it, in the same type size and inside the same column.
    """
    out = []
    for b in blocks:
        prev = out[-1] if out else None
        if (prev is not None and prev.get("type") == 0 and b.get("type") == 0
                and prev.get("lines") and b.get("lines")):
            pl = max(prev["lines"], key=lambda ln: ln["bbox"][3])
            fl = min(b["lines"], key=lambda ln: ln["bbox"][1])
            pt = "".join(s["text"] for s in pl["spans"]).rstrip()
            ft = "".join(s["text"] for s in fl["spans"]).lstrip()
            psz = max((s.get("size") or 0) for s in pl["spans"])
            fsz = max((s.get("size") or 0) for s in fl["spans"])
            pb, bb = prev["bbox"], b["bbox"]
            pitch = pl["bbox"][3] - pl["bbox"][1]
            if (pt and ft and ft[0].islower() and pt[-1] not in ".:;?!)]"
                    and pl["bbox"][2] >= pb[2] - 3
                    and abs(psz - fsz) < 0.3
                    and -1.0 <= fl["bbox"][1] - pl["bbox"][3] <= 0.6 * pitch
                    and bb[0] >= pb[0] - 2 and bb[2] <= pb[2] + 2):
                out[-1] = {**prev, "lines": prev["lines"] + b["lines"],
                           "bbox": (min(pb[0], bb[0]), min(pb[1], bb[1]),
                                    max(pb[2], bb[2]), max(pb[3], bb[3]))}
                continue
        out.append(b)
    return out


def _prepare_text_blocks(blocks):
    """Put each text block's lines in reading order, and split panel labels off captions.

    PANEL LABELS ARE NOT CAPTION. Figure 3.5's photographs are labelled `(a)` and `(b)` under
    each picture, and the text layer delivers those two labels in the SAME block as the caption
    below them: the page printed `(b) (a) Figure 3.5 Angiosperms : ...`. Leading rows made only
    of labels are split off, one element per label at its own measured position, so each joins
    the panel it sits under (`_absorb_figure_labels`) and the caption starts at `Figure`. A block
    that is nothing but labels -- `(d) (c)` under two panels of Figure 3.3 -- is split the same
    way, so neither label can drag one panel's box across the other.
    """
    blocks = _split_after_eq_number(_join_midsentence_blocks(_split_marker_lines(_split_offcolumn_tail(_split_caption_from_prose(
        _split_caption_columns(_drop_overlap_copies(_drop_overprint(_join_nuclide_splits(_split_imprint_lines(_drop_span_copies(blocks)))))))))))
    out = []
    for b in blocks:
        if b.get("type") != 0 or not b.get("lines"):
            out.append(b)
            continue
        rows = _line_rows(b["lines"])
        texts = [" ".join(_line_text(l) for l in r).strip() for r in rows]
        lead = 0
        while lead < len(rows) and _LABEL_ROW.match(texts[lead] or "x"):
            lead += 1
        rest = [l for r in rows[lead:] for l in r]
        if lead and (lead == len(rows) or re.match(r"^\s*(FIGURE|Figure|Fig\.)\s*\d", texts[lead])):
            for r in rows[:lead]:
                for ln in r:
                    out.append({**b, "lines": [ln], "bbox": tuple(ln["bbox"])})
            if not rest:
                continue
        else:
            rest = [l for r in rows for l in r]
        bx = [l["bbox"] for l in rest]
        out.append({**b, "lines": rest,
                    "bbox": (min(x[0] for x in bx), min(x[1] for x in bx),
                             max(x[2] for x in bx), max(x[3] for x in bx))})
    return out


def _ink_box(page, line):
    """A layer line's box from its first PRINTED character, not its leading spaces.

    The book indents a derivation's rows with runs of spaces: PHY11L ch08 p006's `= 0.5 m ×
    0.1 m` is the span `                = 0.5 m ` starting at the column's edge. Its box began
    there, so the row was placed at the margin -- the spaces are not drawn -- instead of under
    `A = 50 cm × 10 cm`. Only a line that opens on spaces is re-measured, char by char."""
    box = tuple(line["bbox"])
    spans = line.get("spans") or []
    if not spans or not (spans[0].get("text") or "")[:1].isspace():
        return box
    try:
        raw = page.get_text("rawdict", clip=pymupdf.Rect(box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1))
    except Exception:                                                     # noqa: BLE001
        return box
    ys = (box[1] + box[3]) / 2
    xs = [c["bbox"][0] for b in raw.get("blocks", []) for l in b.get("lines", [])
          for s in l.get("spans", []) for c in s.get("chars", [])
          if not c.get("c", " ").isspace() and c["bbox"][1] <= ys <= c["bbox"][3]]
    if xs and box[0] < min(xs) < box[2]:
        return (min(xs), box[1], box[2], box[3])
    return box


def extract(book_id, chapter_num):
    path = pdf_path(book_id, chapter_num)
    try:
        design = design_lib.design_for(book_id)
    except (KeyError, ValueError):
        # An unregistered book still extracts; it just does not get the canonical sheet or the
        # furniture knowledge. Saying so beats quietly using another book's grid.
        design = None
    doc = pymupdf.open(path)
    pages = []
    in_exercises = False
    # THE PHYSICS RULES (2026-10-28) APPLY ONLY TO BOOKS NOT YET MEASURED. Run over every
    # biology chapter they changed 19 approved Class 11 pages (tables, opener grounds, order);
    # the measured books keep exactly the behaviour they were approved with.
    new_rules = not design_lib.is_measured(book_id)
    for pi, page in enumerate(doc):
        pw, ph = page.rect.width, page.rect.height
        raw = page.get_text("dict")
        _decode_symbol_spans(raw)
        if new_rules:
            _drop_hidden_text(page, raw)
        sizes = collections.Counter()
        for b in raw["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                for s in l["spans"]:
                    if s["text"].strip():
                        sizes[round(s["size"], 1)] += len(s["text"])
        body_size = sizes.most_common(1)[0][0] if sizes else 10.5

        elements, fragments = [], []
        raw["blocks"] = _split_head_from_title(_prepare_text_blocks(raw["blocks"]), ph)
        if new_rules:
            raw["blocks"] = _split_heading_from_body(raw["blocks"])
            raw["blocks"] = _split_sideways_labels(raw["blocks"])
        # PAST THE EXERCISES HEADING, `1.3 A calorie is ...` is a question, not a heading.
        if new_rules and not in_exercises:
            in_exercises = any(re.fullmatch(r"\s*EXERCISES\s*", " ".join(
                s["text"] for ln in b.get("lines", []) for s in ln["spans"]))
                for b in raw["blocks"] if b.get("type") == 0)
        if in_exercises:
            raw["blocks"] = _split_numbered_exercises(raw["blocks"], chapter_num)
        for b in raw["blocks"]:
            # A MIRRORED IMAGE COMES BACK WITH x1 < x0. The Class 12 header strip is drawn
            # flipped on recto pages, so its bbox is (38.4, 0.0, 0.0, 76.9) -- a negative width.
            # Every size test downstream then reads it as 0pt wide, so `is_header_art` did not
            # recognise it and it was emitted as a figure: measured on BIO12L ch6, every odd
            # page carried a "figure" at [0.035, 0.004, -0.0, 0.1].
            b["bbox"] = (min(b["bbox"][0], b["bbox"][2]), min(b["bbox"][1], b["bbox"][3]),
                         max(b["bbox"][0], b["bbox"][2]), max(b["bbox"][1], b["bbox"][3]))
            if b["type"] != 0:
                role, why = classify_image(b["bbox"], pw, ph, design, tall_ground=new_rules,
                                           scan=not sizes)
                if role == "page_furniture":
                    elements.append({"role": role, "bbox_pt": [round(v, 1) for v in b["bbox"]],
                                     "_x0": b["bbox"][0], "_x1": b["bbox"][2],
                                     "runs": [], "text": "", "furniture": why})
                else:
                    fragments.append(tuple(b["bbox"]))
                continue
            runs, text, dehy = runs_for_lines(b["lines"])
            if not text:
                continue
            # THE PRINTED LINE PITCH, MEASURED, NOT ASSUMED.
            #
            # A renderer that places a block at its measured top and then sets the text at its
            # own natural leading produces a block of a DIFFERENT HEIGHT from the printed one.
            # Every such difference accumulates down the page, so blocks either collide (a
            # heading printed over the paragraph under it) or leave gaps the book does not
            # have. Measured on BIO11L ch3 p005: the printed pitch is 12.4pt on 10.5pt type
            # (1.18), against the 1.27 the stylesheet was using -- 7% taller per line, which
            # over a 20-line paragraph is a line and a half of drift.
            #
            # Carrying the pitch per block lets the renderer set `line-height` to the number
            # the page actually prints, so a block occupies the height it occupies in the book.
            # (baselines of TEXT lines: a line holding only script-size type -- a nuclide's
            # `56` over `26`, PHY12L ch13 p016 -- is set on its neighbour's row, not a row of its
            # own; counted, `13.1 Obtain ...` had four lines 5.5pt apart)
            _lsz = collections.Counter()
            for l in b["lines"]:
                for s in l["spans"]:
                    if (s.get("text") or "").strip():
                        _lsz[round(s.get("size", 0), 1)] += len(s["text"].strip())
            _main = _lsz.most_common(1)[0][0] if _lsz else 0
            _text_lines = [l for l in b["lines"] if any(
                (s.get("text") or "").strip() and s.get("size", 0) >= 0.75 * _main
                for s in l["spans"])] or b["lines"]
            ys = sorted({round(l["bbox"][3], 1) for l in _text_lines})
            pitch = None
            n_rows = len(ys)
            if len(ys) > 1:
                gaps = [ys[i + 1] - ys[i] for i in range(len(ys) - 1)]
                # A GAP UNDER HALF THE TYPE SIZE IS A SCRIPT OR A GLYPH, NOT A LINE. The `₀` of
                # `G₀` sits 2.6pt under its line (BIO11L ch10 p129, exercise 4) and a Wingdings
                # bullet 3pt off its text (p121); taken as the pitch, the render packed the lines
                # 2.6pt apart and exercises 3 and 4 printed on top of each other.
                # (the TEXT's size, weighted by characters: PHY12L ch13's exercises set a
                # nuclide's two 5.5pt scripts per symbol, the span median fell to a script's
                # size, a script's 5.5pt offset passed as the pitch and every question printed
                # its lines over one another)
                _szc = collections.Counter()
                for l in b["lines"]:
                    for s in l["spans"]:
                        if (s.get("text") or "").strip():
                            _szc[round(s.get("size", 0), 1)] += len(s["text"].strip())
                _floor = max(1.0, 0.5 * _szc.most_common(1)[0][0]) if _szc else 1.0
                gaps = [g for g in gaps if g > _floor]
                # ...nor a second LINE: small capitals end above their capitals' foot, so PHY12L
                # ch12's two-line `12.2 ALPHA-PARTICLE ...` heading counted four lines
                n_rows = len(gaps) + 1
                if gaps:
                    pitch = round(sorted(gaps)[len(gaps) // 2], 2)
            el = {"bbox_pt": [round(v, 1) for v in b["bbox"]],
                  "_x0": b["bbox"][0], "_x1": b["bbox"][2],
                  "_lines": [(_ink_box(page, l),
                              "".join(s["text"] for s in l["spans"]).strip())
                             for l in sorted(b["lines"], key=lambda l: l["bbox"][3])],
                  "line_count": n_rows,
                  "line_pitch_pt": pitch,
                  # SPAN POSITIONS, kept only long enough to rebuild a table's columns.
                  # A table ROW arrives as ONE block whose cells are separate spans at
                  # different x -- measured on BIO11L ch01 p008, every row of Table 1.1 starts
                  # at x 84.0 and its seven cells are spans across the measure. Clustering
                  # BLOCK left-edges therefore sees a single column and no grid at all; the
                  # column structure only exists one level down.
                  "_spans": [(round(sp["bbox"][0], 1),
                              round(sp["bbox"][1], 1),
                              "".join(c["c"] for c in sp.get("chars") or ()) or sp.get("text", ""))
                             for ln in b["lines"] for sp in ln["spans"]
                             if ("".join(c["c"] for c in sp.get("chars") or ())
                                 or sp.get("text", "")).strip()],
                  "runs": runs, "text": text}
            el["role"] = classify(text, runs, b["bbox"], pw, ph, body_size,
                                  foot_y_pt=getattr(design, "text_foot_pt", None),
                                  head_y_pt=getattr(design, "text_top_pt", None))
            if b.get("_exercise") and el["role"] == "section_heading":
                el["role"] = "paragraph"           # an exercise `C.k`, not a heading
                el["exercise_number"] = text.split()[0]
            if dehy:
                el["dehyphenated"] = dehy
            # TEXT SET SIDEWAYS. PHY12O's margin notes (`Factors affecting capacitance ...` /
            # `Interactive Java tutorial` / `http://...`, ch02 p025) run top to bottom beside
            # the PHYSICS mark; set as horizontal lines in their tall, narrow box they printed
            # one over another. The direction is the PDF's own (`dir`); the render turns it.
            # (by the bulk of its characters: a stray horizontal glyph in the block -- ch02 p025's
            # `Factors affecting ...` carried one -- must not unmark a sideways note)
            dirc = collections.Counter()
            for l in b["lines"]:
                if l.get("dir"):
                    dirc[(round(l["dir"][0]), round(l["dir"][1]))] += len(
                        "".join(s.get("text") or "" for s in l["spans"]).strip())
            tot = sum(dirc.values()) or 1
            if dirc[(0, 1)] >= 0.8 * tot:
                el["rotated"] = "down"
                el["role"] = "side_note"
            elif dirc[(0, -1)] >= 0.8 * tot:
                el["rotated"] = "up"
                el["role"] = "side_note"
            # (each sideways line's own ink and size: PHY12L ch02 p009's note is a black title
            # over a blue URL, and A2's read of it carries neither)
            if el.get("rotated"):
                el["rot_line_style"] = [
                    {"bbox_pt": [round(v, 1) for v in l["bbox"]],
                     "text": "".join(s.get("text") or "" for s in l["spans"]).strip(),
                     "color": "#%06x" % sp["color"], "size": round(sp["size"], 1)}
                    for l in b["lines"]
                    for sp in [next((s for s in l["spans"] if (s.get("text") or "").strip()), None)]
                    if sp]
            elements.append(el)
        elements = _caption_beside_label(_join_caption_lines(elements))

        # Vector artwork, where the page draws rather than places its figure.
        # Only RUNNING TEXT can disqualify a cluster. A diagram's own labels (`Head`, `Collar`,
        # `Cell wall`) sit inside its box, and counting them as text covered by the drawing
        # rejected the dividing-bacterium figure (BIO11L ch02 p014) for being "on top of" its
        # own labels. The threshold is the label length `_absorb_figure_labels` uses.
        _text_boxes = [e["bbox_pt"] for e in elements if len((e.get("text") or "").strip()) > 42]
        _img = merge_image_blocks(fragments, pw, ph)
        _vec = vector_figures(page, _text_boxes, pw, ph)
        # Drop a vector cluster that an image block already covers -- the same figure found
        # twice is worse than found once.
        def _overlaps_any(b, others):
            for (o, _n) in others:
                if not (b[2] < o[0] or o[2] < b[0] or b[3] < o[1] or o[3] < b[1]):
                    return True
            return False
        # A DRAWING TOUCHING AN IMAGE FIGURE IS PART OF IT. Figure 3.2 (BIO11L ch03 p028) is a
        # scanned image for the mosses and vector paths for the Marchantia thalli above them;
        # the vector half was dropped as "already covered", so the thalli printed as bare
        # labels. It now grows the image figure instead of being discarded.
        # But a panel of a GRID must not swallow its neighbours: on p031 Figure 3.3's vector
        # (b) Equisetum touches the scanned (d), and their union overlapped (a) and (c), which
        # would print parts of them twice. Such a drawing is kept as a panel of its own -- it
        # is a real drawing beside real figures, so no caption needs to vouch for it.
        grown_img, panels = [], []
        for k, (ib, inn) in enumerate(_img):
            ib = list(ib)
            others = [o for j, (o, _n) in enumerate(_img) if j != k]
            for vb, vn in list(_vec):
                if not _overlaps(vb, ib, 9.0):
                    continue
                union = [min(ib[0], vb[0]), min(ib[1], vb[1]),
                         max(ib[2], vb[2]), max(ib[3], vb[3])]
                _vec.remove((vb, vn))
                if any(_overlaps(union, o) for o in others):
                    panels.append((vb, vn))
                else:
                    ib, inn = union, inn + vn
            grown_img.append((tuple(ib), inn))
        _img = grown_img + panels
        # A BOX INSIDE ANOTHER IS THE SAME FIGURE FOUND TWICE. Figure 8.3(b)'s animal cell
        # (BIO11L ch08 p008) is one vector drawing with two small placed images inside it; the
        # drawing became a panel and the two images stayed figures of their own, so every label
        # round the cell was refused (absorbing it would overlap a "figure") and printed as a
        # paragraph -- `Nucleus`, `reticulum`, `Cytoplasm` as running text.
        _img = [(b, n) for k, (b, n) in enumerate(_img)
                if not any(j != k and o[0] - 2 <= b[0] and o[1] - 2 <= b[1]
                           and b[2] <= o[2] + 2 and b[3] <= o[3] + 2
                           and (o[2] - o[0]) * (o[3] - o[1]) > (b[2] - b[0]) * (b[3] - b[1])
                           for j, (o, _n) in enumerate(_img))]

        # ONE CAPTION, ONE FIGURE -- WHICH MAY BE SEVERAL DRAWINGS IN A ROW. Figure 2.1 prints
        # cocci, bacilli, spirilla and vibrio side by side, and Figure 2.6 its (a) and (b), each a
        # separate cluster. A GRID is rows stacked: Figure 3.2 prints (a)(b) above (c)(d). A
        # cluster sharing most of its height with another, or just above or below it across no
        # running text, is the same figure.
        def _same_figure(u, c):
            same_row = (min(u[3], c[3]) - max(u[1], c[1])
                        >= 0.3 * min(u[3] - u[1], c[3] - c[1]))
            if same_row:
                return True
            gap_top, gap_bot = (u[3], c[1]) if c[1] >= u[3] else (c[3], u[1])
            if gap_bot - gap_top > 45.0 or min(u[2], c[2]) <= max(u[0], c[0]):
                return False
            return not any(gap_top - 1 <= (t[1] + t[3]) / 2 <= gap_bot + 1
                           for t in _text_boxes)

        # A DRAWING BESIDE AN IMAGE FIGURE IS ANOTHER PANEL OF IT. Figure 8.1 (BIO11L ch08
        # p005) places the tracheid and the mesophyll as images and DRAWS the blood cells,
        # epithelium and nerve cell; Figure 8.10 places (a) and draws (b). The image panels
        # "accounted for" the one caption, so every drawn panel was discarded and its labels
        # printed as paragraphs. The image vouches for the figure the way a caption does: a
        # drawing in its row or grid, with no running text between them, is the same figure.
        # Panels are chained, so a row above the drawing joins through it.
        def _clear_between(u, c):
            gx0, gx1 = min(u[2], c[2]), max(u[0], c[0])
            gy0, gy1 = min(u[3], c[3]), max(u[1], c[1])
            lo_x, hi_x = min(gx0, gx1), max(gx0, gx1)
            lo_y, hi_y = min(gy0, gy1), max(gy0, gy1)
            return not any(lo_x <= (t[0] + t[2]) / 2 <= hi_x and lo_y <= (t[1] + t[3]) / 2 <= hi_y
                           for t in _text_boxes)
        _vec = [(b, n) for b, n in _vec if not _overlaps_any(b, _img)]
        if _img and _vec:
            groups = [[list(b), n] for b, n in _img]
            adopted = True
            while adopted:
                adopted = False
                for vb, vn in list(_vec):
                    hit = [g for g in groups
                           if _same_figure(vb, g[0]) and _clear_between(vb, g[0])]
                    if not hit:
                        continue
                    _vec.remove((vb, vn))
                    g = hit[0]
                    g[0] = [min(g[0][0], vb[0]), min(g[0][1], vb[1]),
                            max(g[0][2], vb[2]), max(g[0][3], vb[3])]
                    g[1] += vn
                    # the grown figure now takes in whatever image panels it reaches
                    for o in [o for o in groups if o is not g and _overlaps(g[0], o[0])]:
                        g[0] = [min(g[0][0], o[0][0]), min(g[0][1], o[0][1]),
                                max(g[0][2], o[0][2]), max(g[0][3], o[0][3])]
                        g[1] += o[1]
                        groups.remove(o)
                    adopted = True
            _img = [(tuple(b), n) for b, n in groups]
        # ONLY CLAIM A VECTOR FIGURE THE PAGE ITSELF NAMES.
        #
        # Clustering drawing paths finds real artwork and also finds every ruled box, every
        # underline and every tint panel -- unleashed on BIO11L ch01 it reported ELEVEN figures
        # on a chapter that prints one, all pointing at the same crop. A heuristic that wrong is
        # worse than no heuristic, because it quietly fills the figure folder and the tree with
        # things that are not figures.
        #
        # The page states its own ground truth: it prints `Figure 1.1 ...` under artwork it
        # considers a figure. So a vector cluster is kept only when the page carries a figure
        # CAPTION that no image-block figure already accounts for, and only the cluster nearest
        # that caption. Everything else waits for A2L, whose whole job is to say what a reader
        # sees as a figure -- a judgement, not an inference from path geometry.
        _caps = [e for e in elements if e["role"] == "figure_caption"
                 and re.match(r"^\s*(FIGURE|Figure|Fig\.)", e.get("text") or "")]
        _unclaimed = max(0, len(_caps) - len(_img))
        if _unclaimed <= 0:
            _vec = []
        elif _vec:
            def _dist_to_cap(b):
                return min((abs((b[1] + b[3]) / 2 - (c["bbox_pt"][1] + c["bbox_pt"][3]) / 2)
                            for c in _caps), default=1e9)
            # Keeping only the nearest cluster kept one panel of a row (Figure 2.1) and one row
            # of a grid (Figure 3.2's Marchantia thalli came out as bare labels), so the chosen
            # cluster grows by `_same_figure`.
            pool, picked = sorted(_vec, key=lambda bn: _dist_to_cap(bn[0])), []
            while pool and len(picked) < _unclaimed:
                (bx0, by0, bx1, by1), bn = pool.pop(0)
                grown = True
                while grown:
                    grown = False
                    for c in list(pool):
                        if _same_figure((bx0, by0, bx1, by1), c[0]):
                            pool.remove(c)
                            bx0, by0 = min(bx0, c[0][0]), min(by0, c[0][1])
                            bx1, by1 = max(bx1, c[0][2]), max(by1, c[0][3])
                            bn += c[1]
                            grown = True
                picked.append(((bx0, by0, bx1, by1), bn))
            _vec = picked
        for (fx0, fy0, fx1, fy1), n_frag in (_img + _vec):
            el = {"role": "figure", "bbox_pt": [round(fx0, 1), round(fy0, 1),
                                                round(fx1, 1), round(fy1, 1)],
                  "_x0": fx0, "_x1": fx1, "runs": [], "text": ""}
            if n_frag > 1:
                el["merged_from_fragments"] = n_frag
            elements.append(el)

        # A HEAD LINE BELOW THE HEAD LINE IS BODY. Physics opens its column at y 0.096, inside
        # the head band, so PHY11L ch03 p040's `y (t) = yo + voy t +(1/2) ay t2` (y 75, under
        # `40 PHYSICS` at y 51-59) was filed as the running head: the equation lost its first
        # line and A2S's three-line read was squeezed into the one left.
        tops = [el for el in elements if el["role"] in ("running_header", "page_number")
                and el["bbox_pt"][1] < ph * 0.11]
        for el in tops:
            if el["role"] == "running_header" and any(
                    o is not el and el["bbox_pt"][1] > o["bbox_pt"][3] + 6 for o in tops):
                el["role"] = "paragraph"
        # --- split the head line into its folio and its running head ------------------------
        printed_folio, folio_at = None, None
        split_out = []
        for el in elements:
            if el["role"] != "running_header":
                split_out.append(el)
                continue
            folio, head, at = split_head_line(el["text"], el["runs"])
            if folio is not None and printed_folio is None:
                printed_folio, folio_at = folio, at
            if folio is None or not head:
                if folio is not None and not head:
                    el["role"] = "page_number"
                    el["printed_page_number"] = folio
                split_out.append(el)
                continue
            # One block becomes two elements anchored at the two ends of the same line.
            x0, y0, x1, y1 = el["bbox_pt"]
            num_w = min(26.0, (x1 - x0) * 0.3)
            if at == "start":
                num_box, head_box = [x0, y0, x0 + num_w, y1], [x0 + num_w, y0, x1, y1]
            else:
                num_box, head_box = [x1 - num_w, y0, x1, y1], [x0, y0, x1 - num_w, y1]
            # The folio in the head's OWN type: with no runs it printed in the renderer's
            # default 13pt black, where PHY11 sets its cyan 8pt Bookman (PHY11L ch01).
            fol_run = next((r for r in el.get("runs") or [] if str(folio) in (r.get("t") or "")),
                           (el.get("runs") or [None])[0])
            if design_lib.is_measured(book_id):
                fol_run = None                 # measured books keep their approved folio
            split_out.append({"role": "page_number", "bbox_pt": num_box,
                              "_x0": num_box[0], "_x1": num_box[2],
                              "runs": [dict(fol_run, t=str(folio))] if fol_run else [],
                              "text": str(folio), "printed_page_number": folio})
            split_out.append({"role": "running_header", "bbox_pt": head_box,
                              "_x0": head_box[0], "_x1": head_box[2],
                              "runs": el["runs"], "text": head})
        elements = split_out
        _sample_fills(page, elements, pw, ph)
        # TABLES BEFORE FIGURE LABELS. Table 4.1's seven rows (BIO12L ch04 p005) sit 14pt left of
        # Figure 4.2 and were absorbed as its labels, so the table grew from its caption into
        # nothing and the rows left the chapter. A table claims its rows first.
        elements = _mark_tables(elements, pw, ph, nocolon=new_rules)
        elements = _absorb_figure_labels(elements, pw, ph, body_size=body_size)
        _absorb_drawn_marks(page, elements, pw, ph)

        # --- the chapter opener's section-contents list -------------------------------------
        # The opener prints the chapter's own section list in the rail beside the title. It
        # extracts as a stack of short `n.m Title` lines and classified as `side_note`, which is
        # the role for a marginal annotation -- so a renderer had no way to tell the chapter's
        # table of contents from a caption in the margin, and the opener's two-column
        # arrangement could not be rebuilt. Measured on BIO11L ch3 p001 (3.1 Algae .. 3.5
        # Angiosperms) and BIO12L ch3 p001 (3.1 .. 3.5).
        if pi == 0:
            # A RAIL IS RECOGNISED BY WHAT IT SAYS, not only by the design's rail geometry. A book
            # with no measured rail (PHY11: a bordered panel at x 0.12-0.34 beside the body) types
            # its list `heading` -- bold cyan `1.1` -- and the whole list became one section node
            # titled "Introduction 1.2 The international system of units 1.3 ...", with its
            # `Summary / Exercises` lines a box (PHY11L-ch01, 2026-10-28).
            def _is_rail(el):
                if el["role"] == "side_note":
                    return True
                return new_rules and (el["role"] in ("heading", "section_heading", "paragraph", "box")
                        and el["bbox_pt"][2] < 0.45 * pw
                        and len(re.findall(r"(?:^|\s)\d+\.\d+\s+[A-Za-z]", el.get("text") or "")) >= 2)

            rail_x1 = max([el["bbox_pt"][2] for el in elements if _is_rail(el)
                           and re.match(r"^\d+\.\d+\s+\S", el["text"])] or [0.0])
            contents_out = []
            for el in elements:
                # The rail's closing `Summary / Exercises` lines, set in the same band.
                if (rail_x1 and el["bbox_pt"][2] <= rail_x1 + 2
                        and re.fullmatch(r"(?:Summary|Exercises|Points to Ponder|Appendix)"
                                         r"(?:\s+(?:Summary|Exercises|Points to Ponder|Appendix))*",
                                         el["text"].strip())):
                    parts = [(b, t.strip()) for b, t in el.get("_lines") or [] if t and t.strip()]
                    if len(parts) < 2:
                        el["role"] = "contents_entry"
                        contents_out.append(el)
                        continue
                    for b, t in parts:          # one entry per printed line
                        box = [round(v, 1) for v in b]
                        contents_out.append({
                            "role": "contents_entry", "bbox_pt": box, "_x0": box[0], "_x1": box[2],
                            "runs": [dict(el["runs"][0], t=t)] if el.get("runs") else [], "text": t})
                    continue
                if not _is_rail(el) or not re.match(r"^\d+\.\d+\s+\S", el["text"]):
                    contents_out.append(el)
                    continue
                # ONE BLOCK IS NOT ONE ENTRY. The Class 12 opener's contents list comes back as
                # a few blocks each holding several entries -- measured on BIO12L ch6, one
                # element read `6.6 Mechanism of Evolution 6.7 Hardy - Weinberg Principle 6.8 A
                # Brief Account of Evolution 6.9 Origin and Evolution of Man`, four entries run
                # together into a sentence. A new entry starts at a line beginning `n.m`, and
                # the lines carry their own boxes, so each entry gets its real position rather
                # than a share of the block's.
                entries, cur = [], None
                lines = el.get("_lines") or []
                # NUMBERS IN A COLUMN OF THEIR OWN. PHY11's rail prints `1.1`..`1.6` as separate
                # text lines left of the titles, so in layer order each number was paired with
                # the title line AFTER it ("1.2 units Significant figures"). Order the lines by
                # height, a title line at the same height as a number joining that number.
                if el["role"] != "side_note":
                    nums = [(b, t) for b, t in lines if re.fullmatch(r"\d+\.\d+", (t or "").strip())]
                    if nums:
                        # Rows by CLUSTERING middles within 4pt, then left to right: rounding the
                        # middle to 3pt buckets put PHY11L ch10's `10.2` (middle 314) and its title
                        # `Temperature and heat` (313) in different rows, and the title joined 10.1.
                        srt = sorted(lines, key=lambda bt: (bt[0][1] + bt[0][3]) / 2)
                        rows_, last = [], None
                        for bt in srt:
                            mid = (bt[0][1] + bt[0][3]) / 2
                            if last is None or mid - last > 4.0:
                                rows_.append([])
                            rows_[-1].append(bt)
                            last = mid
                        lines = [bt for r in rows_ for bt in sorted(r, key=lambda bt: bt[0][0])]
                for lbox, ltext in lines:
                    if not ltext:
                        continue
                    if re.match(r"^\d+\.\d+(\s|$)", ltext) or cur is None:
                        cur = {"box": list(lbox), "parts": [ltext], "rl": [(list(lbox), ltext)]}
                        entries.append(cur)
                    else:
                        cur["parts"].append(ltext)
                        cur["rl"].append((list(lbox), ltext))
                        cur["box"][0] = min(cur["box"][0], lbox[0])
                        cur["box"][1] = min(cur["box"][1], lbox[1])
                        cur["box"][2] = max(cur["box"][2], lbox[2])
                        cur["box"][3] = max(cur["box"][3], lbox[3])
                def _rail_rows(rl):
                    rws = []
                    for lb_, lt_ in sorted(rl or [], key=lambda x: ((x[0][1] + x[0][3]) / 2, x[0][0])):
                        mid_ = (lb_[1] + lb_[3]) / 2
                        if rws and abs(mid_ - rws[-1]["mid"]) <= 4.0:
                            rws[-1]["text"] += " " + lt_.strip()
                            rws[-1]["bbox_pt"] = [min(rws[-1]["bbox_pt"][0], lb_[0]), min(rws[-1]["bbox_pt"][1], lb_[1]),
                                                  max(rws[-1]["bbox_pt"][2], lb_[2]), max(rws[-1]["bbox_pt"][3], lb_[3])]
                        else:
                            rws.append({"mid": mid_, "text": lt_.strip(), "bbox_pt": list(lb_)})
                    return [{"bbox_pt": [round(v, 1) for v in r_["bbox_pt"]], "text": r_["text"]} for r_ in rws]

                # (the TITLE'S HANG, measured from the number's piece to the title's: PHY11O ch11's
                # numbers at x 90, titles at 123 -- 33pt, where the 2.55em fallback set 23 and
                # `11.10` ran into its title)
                def _rail_hang(rl):
                    nx = [lb_[0] for lb_, lt_ in rl or [] if re.fullmatch(r"\d+\.\d+", (lt_ or "").strip())]
                    tx = [lb_[0] for lb_, lt_ in rl or [] if not re.match(r"\d+\.\d+", (lt_ or "").strip())]
                    if nx and tx and min(tx) > min(nx) + 4:
                        return round(min(tx) - min(nx), 1)
                    return None
                if len(entries) <= 1:
                    el["role"] = "contents_entry"
                    if entries and entries[0].get("rl"):
                        _rr = _rail_rows(entries[0]["rl"])
                        if len(_rr) >= 2 and not el.get("line_boxes_pt"):
                            el["line_boxes_pt"] = _rr
                        _h = _rail_hang(entries[0]["rl"])
                        if _h:
                            el["rail_indent_pt"] = _h
                    contents_out.append(el)
                    continue
                # A rail recognised by its text (not a `side_note`) sets its numbers bold and its
                # titles light (PHY11: Bookman-Demi `1.1`, Bookman-Light `Introduction`); the
                # entry takes the TITLE's type and records the number's weight on its own.
                base, num_b = (el["runs"][0] if el["runs"] else None), None
                if el["role"] != "side_note" and el["runs"]:
                    titles = [r for r in el["runs"] if not re.fullmatch(r"[\d.\s]*", r.get("t") or "")]
                    nums = [r for r in el["runs"] if re.fullmatch(r"\s*\d+\.\d+\s*", r.get("t") or "")]
                    if titles:
                        base = max(titles, key=lambda r: len(r.get("t") or ""))
                    if nums:
                        num_b = bool(nums[0].get("b"))
                for ent in entries:
                    box = [round(v, 1) for v in ent["box"]]
                    # (its PRINTED ROWS, a number and its title's first line one row: the render
                    # keeps the book's breaks -- PHY11O ch08's `8.6 Acceleration due to / gravity
                    # below and above / the surface of earth` broke `grav- / ity` when reflowed)
                    contents_out.append({
                        "role": "contents_entry", "bbox_pt": box,
                        "_x0": box[0], "_x1": box[2],
                        "line_boxes_pt": _rail_rows(ent.get("rl")),
                        **({"rail_indent_pt": _rail_hang(ent.get("rl"))} if _rail_hang(ent.get("rl")) else {}),
                        "runs": [dict(base, t=" ".join(ent["parts"]))] if base else [],
                        "text": " ".join(ent["parts"]),
                        **({"num_b": num_b} if num_b is not None else {}),
                    })
            elements = contents_out

        if printed_folio is None:
            cands = [el for el in elements
                     if el["role"] == "page_number" and el["text"].strip().isdigit()]
            # THE FOLIO IS THE DIGITS WHERE THE BOOK PRINTS THE FOLIO. `page_number` is given
            # to any 1-3 digit element in the outer fifth of the sheet, and the FIRST in reading
            # order was taken -- which on a page whose foot carries a displayed equation is the
            # wrong one. The design measured where the folio is printed; a candidate inside that
            # box wins. Only used to CHOOSE, so a page offering one candidate is unaffected.
            fol = getattr(design, "folio", None) if design is not None else None
            if fol and len(cands) > 1 and fol.get("y0_pt") is not None:
                fy0, fh = fol["y0_pt"], (fol.get("h_pt") or 20.0)
                fw = fol.get("w_pt") or 40.0
                fxs = [fol.get("x_recto_pt"), fol.get("x_verso_pt")]

                def _in_folio_box(el):
                    b = el["bbox_pt"]
                    if not (fy0 - 10.0 <= b[1] <= fy0 + fh + 10.0):
                        return False
                    return any(x is not None and x - 14.0 <= b[0] <= x + fw + 14.0 for x in fxs)

                boxed = [el for el in cands if _in_folio_box(el)]
                if boxed:
                    cands = boxed
            for el in cands:
                printed_folio = int(el["text"].strip())
                x_mid = (el["bbox_pt"][0] + el["bbox_pt"][2]) / 2.0
                folio_at = "start" if x_mid < pw / 2 else "end"
                break

        side = ("verso" if folio_at == "start" else "recto") if folio_at else \
            design_lib.page_side(printed_folio, pi + 1)

        # --- the canonical sheet ------------------------------------------------------------
        # Body x0 is measured from real body text only -- furniture sits outside the measure and
        # would drag the offset to the trim edge.
        body_x0 = None
        body_xs = [e["_x0"] for e in elements
                   if e["role"] in ("paragraph", "list", "section_heading")
                   and (e["_x1"] - e["_x0"]) > 0.3 * pw]
        if body_xs:
            body_x0 = min(body_xs)
        # The crop is a property of the SCAN, not of a page, so it is measured on the pages that
        # can measure it and then applied to all of them. Measuring per page put the opener on a
        # different sheet from its own body pages: an opener sets its prose beside the contents
        # rail (BIO11L ch3 p001 starts at x 173.5pt) rather than on the book's 60/192pt grid, so
        # the per-page measurement read that as a 113pt crop and silently centred the page
        # instead. A figure-only page has no body text at all and could not be measured either.
        if design is not None:
            dx, dy, note = design_lib.normalise_page(pw, ph, body_x0, design, side)
            sheet_w, sheet_h = design.trim_pt
            # A PAGE OF ANOTHER SIZE IS ITS OWN SHEET. The page record carries the page's own
            # size as `sheet_pt` (below), so an offset onto the 612 x 784 Class 11 sheet only
            # SHIFTS the page: BIO12L's 568.8 x 777.6 pages set every element 21.6pt right and
            # 3.2pt down, and art bleeding off the edge came out at x +0.038 instead of -0.038.
            if abs(pw - sheet_w) > 2.0 or abs(ph - sheet_h) > 2.0:
                dx, dy, note = 0.0, 0.0, f"own sheet ({pw:.1f}x{ph:.1f}pt)"
        else:
            dx, dy, note, sheet_w, sheet_h = 0.0, 0.0, "no design", pw, ph

        cols = columns_for(elements, pw)
        for e in elements:
            e["column"] = cols[0]["name"] if cols else "full"
            for c in cols:
                if c["x0_pt"] - 2 <= e["_x0"] <= c["x1_pt"]:
                    e["column"] = c["name"]
            e["bbox"] = [round(e["bbox_pt"][0] / pw, 4), round(e["bbox_pt"][1] / ph, 4),
                         round(e["bbox_pt"][2] / pw, 4), round(e["bbox_pt"][3] / ph, 4)]
            e["size_rel"] = round(max((r["size"] for r in e["runs"]), default=body_size) / body_size, 2)
            del e["_x0"], e["_x1"]
            # KEEP THE MEASURED LINES, for the text join to split on.
            #
            # PyMuPDF can return several printed paragraphs as ONE block. Measured on BIO11L ch02
            # p012, the Viroids, Prions and Lichens paragraphs arrive as a single 1,277-character
            # element; A2 correctly reads them as three. With only the block's box, the join had
            # nowhere to put the second and third paragraph and dropped them -- 2 paragraphs
            # gone from a finished chapter. Each line's box is measured, so a split on them is
            # measured too, never an estimate.
            if e.get("_lines"):
                e["line_boxes_pt"] = [{"bbox_pt": [round(v, 1) for v in lbox], "text": ltext}
                                      for lbox, ltext in e["_lines"]]
            e.pop("_lines", None)
            e.pop("_spans", None)
        # reading order: side column first, then body, top to bottom
        order = {"side": 0, "full": 1, "body": 1}
        elements.sort(key=lambda e: (order.get(e["column"], 1), e["bbox"][1]))
        _panel_runs_together(elements)

        imprint = next((e["text"] for e in elements if e["role"] == "reprint_line"), None)
        # THE PAGE'S OWN DECORATION, measured: panels, bands, boxes, tints and borders, in the
        # order the PDF paints them, and the paint order of its placed pictures (see
        # `page_decor`). A page too dense to walk path by path keeps the design's furniture.
        heavy = _content_bytes(page) > _HEAVY_PAGE_BYTES
        decor = None if heavy else page_decor(
            page, [e["bbox_pt"] for e in elements if e["role"] == "figure"],
            [e["bbox_pt"] for e in elements if e["role"] in ("figure", "table")
             and e.get("bbox_pt")], head_bar=new_rules)
        if not heavy:
            _stamp_image_z(page, elements)
        pages.append({
            "page_file": "%03d" % (pi + 1),
            "page_width_pt": round(pw, 1), "page_height_pt": round(ph, 1),
            "sheet_pt": [round(sheet_w, 1), round(sheet_h, 1)],
            "_measured_offset": (dx, dy) if note.startswith("uncropped")
            or note == "canonical" or note.startswith("own sheet") else None,
            "sheet_note": note,
            "_decor_pt": decor,
            "printed_page_number": printed_folio,
            "page_side": side,
            "imprint": imprint,
            "body_text_size_pt": body_size,
            "columns": [{k: v for k, v in c.items() if not k.endswith("_pt")} for c in cols],
            "margin_side": margin_side(cols),
            "has_text_layer": bool(sizes),
            # THE PAGE'S OWN SIZE, not the design's canonical trim. Most of this corpus is
            # 612 x 784pt, but the 8 scanned files are A4 (595.32 x 841.92) -- a different
            # SHAPE, not a crop: 0.707 aspect against 0.781. Forcing the canonical trim on
            # them makes every rendered sheet wider and shorter than the book, so no
            # coordinate can line up however good the CSS is.
            "sheet_pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
            "sheet_aspect": round(page.rect.width / page.rect.height, 4),
            "geometry_source": "text_layer" if sizes else "page_image_required",
            "elements_in_reading_order": elements,
        })
    doc.close()

    _repeated_heads_are_running_heads(pages)
    _folios_in_sequence(pages)
    _apply_chapter_offset(pages)
    return {"book_id": book_id, "chapter_num": chapter_num, "source_pdf": path,
            "design_key": design.key if design else None,
            "sheet_pt": list(design.trim_pt) if design else None,
            "produced_by": "scripts/extract_ncert_layout.py (PDF text layer)",
            "pages": pages}


def _panel_runs_together(elements, gap_pt=6.0):
    """A panel's text kept in one run of the reading order, top to bottom.

    The column sort reads the side column first. A full-width tinted panel at the foot of a
    page whose later paragraphs run wider than its first (wrapping round a picture, then out to
    the page edge) has its first paragraphs filed under `body` and the rest under `side` --
    PHY11O ch15 p008's `Propagation of a pulse on a rope`: `Take a stick ...` and `This is also
    ...` were read BEFORE the right column, A2's one box block was matched onto the wrong
    pieces, and the box's last paragraph joined the next page's prose with the box's tint.
    An element sharing a panel fill with the one printed directly above it (within `gap_pt`,
    overlapping across) follows that one."""
    filled = [e for e in elements if e.get("fill") and e.get("bbox_pt")]
    for e in sorted(filled, key=lambda e: e["bbox_pt"][1]):
        x0, y0, x1, _ = e["bbox_pt"]
        above = [a for a in filled if a is not e and a.get("fill") == e.get("fill")
                 and 0 <= y0 - a["bbox_pt"][3] <= gap_pt
                 and min(x1, a["bbox_pt"][2]) - max(x0, a["bbox_pt"][0]) > 0]
        if not above:
            continue
        a = max(above, key=lambda a: a["bbox_pt"][3])
        # (only a panel the column sort SPLIT: within one column the top-to-bottom order stands --
        # PHY11O ch06 p018's Example panel, moved past the right column's `Fig. 6.10 ...` beside
        # it, was matched to A2's blocks wrongly and printed squeezed into its first lines)
        # (...unless the one above was itself moved past it)
        i, j = elements.index(e), elements.index(a)
        if e.get("column") == a.get("column") and j < i:
            continue
        if i == j + 1 or i > j and all(o.get("fill") == e.get("fill") for o in elements[j + 1:i]):
            continue
        elements.remove(e)
        elements.insert(elements.index(a) + 1, e)


def _repeated_heads_are_running_heads(pages):
    """A large line at the head of the page that the book prints on page after page is the
    running head, not a chapter title.

    PHY12O sets its running head in a grey tab at the top of every page -- `Physics` on versos,
    the chapter's title (`Electric Charges` / `and Fields`) on rectos -- in a display face far
    larger than the text. `classify` judges one page at a time, found a line in the head band
    over 1.2 times the body size, and typed it `chapter_title`: PHY12O ch01 came out with 72
    chapter titles, one or two per page. Seen across the chapter it repeats; a title does not.
    """
    def key(t):
        return re.sub(r"\W+", " ", (t or "").lower()).strip()
    seen = collections.Counter()
    for p in pages:
        for k in {key(e.get("text")) for e in p["elements_in_reading_order"]
                  if e.get("role") == "chapter_title" and e.get("bbox")
                  and e["bbox"][1] < 0.14}:
            if k:
                seen[k] += 1
    rep = {k for k, n in seen.items() if n >= 3}
    if not rep:
        return
    for p in pages:
        for e in p["elements_in_reading_order"]:
            if (e.get("role") == "chapter_title" and e.get("bbox") and e["bbox"][1] < 0.14
                    and key(e.get("text")) in rep):
                e["role"] = "running_header"
                e["role_reason"] = "repeated-head-band"


def _folios_in_sequence(pages):
    """A page's folio follows its neighbours'.

    PHY12O ch01 p027 prints `27` at the foot, right; an equation above it sets the `4` of
    `4πε0` at x 0.18, y 0.92 -- in the folio's zone -- and that `4` was read first and taken for
    the page number. Page 27 became page 4, and everything placed by folio (the electroscope box
    of the real page 4) was drawn on it, 39 lines over 39 lines. Where the pages either side
    agree on what this page must be, a bare number on the page that says so is the folio; the
    wrongly taken one goes back to being text.
    """
    nums = [p.get("printed_page_number") for p in pages]
    for i, p in enumerate(pages):
        want = None
        if 0 < i < len(pages) - 1 and isinstance(nums[i - 1], int) and isinstance(nums[i + 1], int) \
                and nums[i + 1] - nums[i - 1] == 2:
            want = nums[i - 1] + 1
        elif i > 0 and isinstance(nums[i - 1], int) and (i == len(pages) - 1 or nums[i + 1] is None):
            want = nums[i - 1] + 1
        if want is None or nums[i] == want or nums[i] is None:
            continue
        els = p["elements_in_reading_order"]
        hit = next((e for e in els if (e.get("text") or "").strip() == str(want)
                    and e.get("bbox") and (e["bbox"][1] < 0.12 or e["bbox"][1] > 0.88)), None)
        if hit is None:
            continue
        for e in els:
            if e.get("role") == "page_number" and (e.get("text") or "").strip() == str(nums[i]):
                e["role"] = "paragraph"
                e.pop("printed_page_number", None)
        hit["role"] = "page_number"
        hit["printed_page_number"] = want
        p["printed_page_number"] = want
        # ...and the side is where the real folio prints (the `4` sat left: verso; 27 is right)
        p["page_side"] = "recto" if (hit["bbox"][0] + hit["bbox"][2]) / 2 > 0.5 else "verso"
        nums[i] = want


def _sample_fills(page, elements, page_w, page_h):
    """Record the FILL the book prints behind each element.

    NCERT tints its tables and its figure panels -- Table 1.1 sits on a peach ground with a
    darker header row, Figure 1.1 on pale yellow. Those are vector fills: they are in the PDF's
    drawings and nowhere in its text, so a renderer that only reads text draws every table on
    bare white and the page stops looking like the book.

    For each element the largest filled rectangle that CONTAINS it is its background. Taking the
    largest containing rect rather than any overlapping one is what keeps a table's header-row
    tint from being reported as the whole table's fill.
    """
    fills = []
    for d in visible_drawings(page):
        f = d.get("fill")
        if not f:
            continue
        r = d["rect"]
        if r.width <= 2 or r.height <= 2:
            continue
        if r.width >= 0.97 * page_w and r.height >= 0.97 * page_h:
            continue
        fills.append((r.x0, r.y0, r.x1, r.y1,
                      "#%02x%02x%02x" % tuple(int(round(c * 255)) for c in f),
                      r.width * r.height))
    if not fills:
        return
    for e in elements:
        b = e.get("bbox_pt")
        if not b:
            continue
        inside = [x for x in fills
                  if x[0] <= b[0] + 2 and x[1] <= b[1] + 2
                  and x[2] >= b[2] - 2 and x[3] >= b[3] - 2]
        if inside:
            # the TOPMOST containing fill, in paint order: what shows behind the text is the
            # last fill painted under it. PHY12L ch01's opener paints its title band #6dcff6 and
            # then the lighter #c7eafb over it; the smallest containing rect was the hidden band
            # (a hair narrower), and the title printed on a dark block the book does not show
            e["fill"] = inside[-1][4]


def _overlaps(a, b, pad=0.0):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0]
                or a[3] + pad < b[1] or b[3] + pad < a[1])


def _run_size(e):
    return next((r.get("size") for r in e.get("runs") or [] if (r.get("t") or "").strip()
                 and r.get("size")), None)


def caption_continuations(els):
    """{element index} -- lines set straight under a caption, in its size: the caption's own.

    A2's figure box reaches over the caption, so a caption's second and third lines -- which
    the layer returns as separate blocks -- were taken as the figure's labels and vanished into
    its crop: PHY11L ch06 p002 printed `Fig. 6.2 Rolling motion of a cylinder. It is not pure`
    and `Fig. 6.3 Rotation about a fixed axis` with the rest (`translational motion. Points
    P1 ...`, `(a) A ceiling fan (b) A potter's wheel`) gone, and ch07's Fig. 7.1(b) ended at
    `A string has its ends`. A line starting within a line's gap below the caption (or below a
    line already taken), overlapping it across, in the caption's type size, continues it."""
    out = set()
    for cap in [e for e in els if e.get("role") == "figure_caption" and e.get("bbox_pt")]:
        size = _run_size(cap)
        cur = list(cap["bbox_pt"])
        grew = True
        while grew:
            grew = False
            for i, e in enumerate(els):
                b = e.get("bbox_pt")
                if (i in out or e is cap or not b or not (e.get("text") or "").strip()
                        or e.get("role") not in ("side_note", "paragraph", "list",
                                                 "figure_caption")
                        or re.match(r"\s*fig(ure)?\.?\s*\d", e.get("text") or "", re.I)):
                    continue
                s = _run_size(e)
                if size and s and abs(s - size) > 0.6:
                    continue
                # ...or BESIDE a caption that is only its label: PHY11L ch07 p006 sets `Fig. 7.7`
                # and, to its right, `The mass m is in a mine located at a depth d ...`; A2 read
                # no caption, the text was taken as the figure's label and the caption was empty
                if (re.fullmatch(r"\s*fig(ure)?\.?\s*\d+\.\d+\s*", cap.get("text") or "", re.I)
                        and cur is not None and 0 <= b[0] - cur[2] <= 30
                        and abs(b[1] - cur[1]) <= 4):
                    out.add(i)
                    cur = [min(cur[0], b[0]), min(cur[1], b[1]), max(cur[2], b[2]), max(cur[3], b[3])]
                    grew = True
                    continue
                # (8pt: PHY12O ch07 p003's second line `peak current im by I = im/√2 ...` sits
                # 6.4pt under the first -- its radical opens the gap -- and was printed twice)
                if not -2 <= b[1] - cur[3] <= 8:
                    continue
                if min(b[2], cur[2]) - max(b[0], cur[0]) < 0.5 * (b[2] - b[0]):
                    continue
                out.add(i)
                cur = [min(cur[0], b[0]), cur[1], max(cur[2], b[2]), b[3]]
                grew = True
    return out


def _absorb_figure_labels(elements, page_w, page_h, pad=14.0, body_size=None):
    """Text standing INSIDE a figure is part of the figure, not a paragraph beside it.

    NCERT labels its diagrams with short words positioned on the artwork -- `Archegoniophore`,
    `Gemma cup`, `Rhizoids`, `(a)`, `(b)`. Those are ordinary text blocks in the PDF, so they
    came out as paragraphs and the renderer drew them as free-floating text over the page,
    producing the scatter of stray words the owner reported. They are ALSO inside the figure
    crop, because the crop is a render of that region -- so they were being shown twice.

    Absorbing them does two things at once: the figure's box grows to include its own labels
    (so the crop stops cutting them off at the artwork's edge), and they stop being drawn a
    second time as live text.

    A caption is NOT absorbed. `Figure 3.2 Bryophytes: ...` is set under the artwork and reads
    as part of the running page, so it stays a real element.

    The pad is 14pt, not the 6pt first tried. NCERT sets a diagram's labels on leader lines
    that stand well clear of the artwork -- `Haplontic`, `Gametophyte (n)`, `Sporophyte (2n)`
    around the life-cycle diagram on BIO11O ch3 p042 all sit 8-12pt outside the merged artwork
    box, so a 6pt reach left them behind as free-floating words scattered across the page.
    """
    figs = [e for e in elements if e["role"] == "figure"]
    if not figs:
        return elements
    # Grow each figure by anything short that sits inside it, repeating until nothing new is
    # absorbed -- a label just outside the artwork pulls the box out, which can then reach a
    # further label.
    absorbed = caption_continuations(elements)   # a caption's own lines are never labels
    keep_caps = set(absorbed)
    # ...but never further than 40pt from the ARTWORK: grown label by label, PHY11L ch03 p013's
    # figure walked down the column through `xo = 0, yo = 0`, `Then, Eq.(3.34b) becomes :`, the
    # (3.37) line and the heading `Time of maximum height` -- 135pt below its art -- and all of
    # them were lost from the chapter.
    art = {id(f): list(f["bbox_pt"]) for f in figs}
    changed = True
    while changed:
        changed = False
        for fig in figs:
            fb = fig["bbox_pt"]
            for i, e in enumerate(elements):
                if i in absorbed or e["role"] in ("figure", "figure_caption", "page_furniture",
                                                  "page_number", "running_header",
                                                  "reprint_line", "section_heading"):
                    continue
                # (never a note set sideways: PHY12O's vertical `GEORGE WESTINGHOUSE (1846 -
                # 1914)` tab was taken as a label of the page's figure cluster and lost)
                if e.get("rotated"):
                    continue
                # (nor the RUNNING HEAD: display type at the page's head. PHY12L ch01 p024's
                # Figure 1.17 stands at the top of the page, its box took in the 20pt `Physics`
                # in the grey head tab, and the page printed with an empty tab)
                eb_ = e.get("bbox_pt") or [0, 0, 0, 0]
                big_ = max([float(r.get("size") or 0) for r in e.get("runs") or []] or [0])
                if eb_[1] < 0.13 * page_h and (float(e.get("size_rel") or 1.0) >= 1.5
                                               or (body_size and big_ >= 1.5 * body_size)):
                    continue
                # (nor text ABOVE OR BELOW the artwork that does not stand over it across: PHY11O
                # ch05 p009's box title `Isaac Newton (1642 - 1727)` is set above the box's text,
                # left of the portrait and just over its top; taken as the portrait's label, the
                # box lost its title)
                ab_ = art[id(fig)]
                if ((eb_[3] <= ab_[1] + 1 or eb_[1] >= ab_[3] - 1)
                        and min(eb_[2], ab_[2]) - max(eb_[0], ab_[0]) <= 0):
                    continue
                # ...and a BOLD TITLE in a "figure" that is really a PANEL -- a box holding
                # running prose: the Newton box (portrait and tint) came as one figure across the
                # whole box, its title inside it
                _runs = [r for r in e.get("runs") or [] if (r.get("t") or "").strip()]
                if (_runs and all(r.get("b") for r in _runs)
                        and len(re.findall(r"[A-Za-z]{3,}", e.get("text") or "")) >= 2
                        and any(o is not e and len(o.get("text") or "") > 200
                                and o.get("bbox_pt") and o["bbox_pt"][0] >= fb[0] - 2
                                and o["bbox_pt"][2] <= fb[2] + 2 and o["bbox_pt"][1] >= fb[1] - 2
                                and o["bbox_pt"][3] <= fb[3] + 2 for o in elements)):
                    continue
                # ...nor a BIOGRAPHY'S TITLE beside its portrait -- a bold name and life span:
                # PHY11O ch13 p003's `John Dalton (1766–1844)` and `Amedeo Avogadro (1776–1856)`
                # were taken as the Dalton portrait's labels, the "figure" grew across the panel's
                # text, and the portrait was lost with both titles
                # (any era: PHY11O ch10 p007's `Archimedes (287–212 B.C.)`, ch09's `Robert Hooke
                # (1635 – 1703 A.D.)`)
                if (_runs and all(r.get("b") for r in _runs)
                        and re.search(r"\(\s*\d{3,4}\s*[–—-]\s*\d{2,4}\s*(?:[AB]\.?\s*[DC]\.?)?\s*\)",
                                      e.get("text") or "")):
                    continue
                txt = (e.get("text") or "").strip()
                # Only SHORT text is a label. A paragraph that happens to sit beside a marginal
                # figure is still a paragraph, and swallowing it would delete real prose.
                # Short is judged per PRINTED LINE: the text layer fuses neighbouring labels into
                # one block -- Figure 8.2 (BIO11L ch08 p006) gives `A typical eukaryotic cell
                # Viruses (0.02-0.2µm)`, two labels, 44 characters -- and that block was kept as
                # prose. A prose line runs 60+ characters; a stack of a few short lines does not
                # (Figure 8.1's `Mesophyll cells / (round and oval) / A tracheid / (elongated)` is
                # four), and the total cap keeps a narrow marginal note out.
                # (The layer also cuts a line at every odd glyph -- `(0.02-0.2`, `\x1f`, `m)` --
                # so rows are counted by vertical position, not by line objects.)
                lines = [(b, t) for b, t in e.get("_lines") or [] if t]
                rows = []
                for b, _t in sorted(lines, key=lambda bt: bt[0][1] + bt[0][3]):
                    mid = (b[1] + b[3]) / 2
                    if not rows or mid - rows[-1] > 4.0:
                        rows.append(mid)
                if not txt or (len(txt) > 42 and not (
                        lines and len(rows) <= 4 and len(txt) <= 90
                        and all(len(t) <= 42 for _b, t in lines))):
                    continue
                # ...and short is ALSO judged by WIDTH. A justified line in a narrow column holds
                # few characters: BIO11L ch10 p004's bullet `Spindle fibres attach to kinetochores
                # of / chromosomes.` is two lines of <= 42 characters set 273pt wide beside Figure
                # 10.2, and it was swallowed into the figure and lost from the chapter. A label
                # is never set across a column; no line of one runs past 180pt.
                if any(b[2] - b[0] > 180.0 for b, _t in lines):
                    continue
                # (...nor a ROW of pieces that together run past it: PHY12L ch04 p008's
                # `Example 4.4 An element ∆l = ∆x î is placed at the origin and carries` reaches
                # the layer as four short pieces on one line, 330pt wide, and went as Fig. 4.8's
                # label -- the example printed without its first line)
                if any(max(b[2] for b, _t in lines if abs((b[1] + b[3]) / 2 - r) <= 4.0)
                       - min(b[0] for b, _t in lines if abs((b[1] + b[3]) / 2 - r) <= 4.0) > 180.0
                       for r in rows):
                    continue
                # ...and by TYPE. Diagram labels are set below the body size (9.5, 9.3, 9.0,
                # 7.7pt measured on BIO11L ch08); the last words of a paragraph are not. BIO11L
                # ch08 p014 opens its right column with `the aleuroplasts store proteins.` --
                # the end of a sentence from the page before, 10.5pt body type, 32 characters --
                # and it was swallowed into Figure 8.8. Body-size text that ends a sentence is
                # prose.
                body_type = (body_size and e.get("runs")
                             and all(abs((r.get("size") or 0) - body_size) <= 0.15
                                     for r in e["runs"] if (r.get("t") or "").strip()))
                if body_type and re.search(r"[.?!]$", txt):
                    continue
                # ...and body type that CONTINUES A PARAGRAPH'S MEASURE is prose, sentence end
                # or not. BIO12L ch02 p012 sets `Immediately after / implantation, the inner cell
                # / mass (embryo) differentiates` -- a new paragraph, 10.5pt, in the narrow
                # column beside Figure 2.12, 3.4pt under the paragraph before on its left edge --
                # and it was swallowed as a label and lost (it runs on to the next page).
                if body_type and len(rows) >= 2 and any(
                        o is not e and o["role"] in ("paragraph", "list")
                        and abs(o["bbox_pt"][0] - e["bbox_pt"][0]) <= 1.5
                        and 0 <= e["bbox_pt"][1] - o["bbox_pt"][3] <= 20.0
                        for o in elements):
                    continue
                # ...and body type set ON A COLUMN'S TEXT EDGE is the column's own -- a heading
                # (`Time of maximum height`) or a line of prose (`Then, Eq.(3.34b) becomes :`),
                # PHY11L ch03 p013, where Figures 3.16 and 3.17 had been merged into one box
                # across both columns. A label is set on the artwork, not at the margin.
                if body_type and any(
                        o is not e and o["role"] in ("paragraph", "list", "section_heading")
                        and abs(o["bbox_pt"][0] - e["bbox_pt"][0]) <= 1.5
                        and o["bbox_pt"][2] - o["bbox_pt"][0] > 150
                        for o in elements):
                    continue
                # ...and a WIDE line set on a left edge two other wide lines share is a column of
                # text: PHY11L ch05 p019's 5.4 runs in a narrow measure beside Fig. 5.12, each line
                # short enough for a label, and taken for its labels the figure's crop printed
                # the question a second time over itself
                eb_ = e["bbox_pt"]
                if eb_[2] - eb_[0] > 120 and len(txt) > 25 and sum(
                        1 for o in elements if o is not e and o.get("bbox_pt")
                        and o["role"] in ("paragraph", "list")
                        and abs(o["bbox_pt"][0] - eb_[0]) <= 1.5
                        and o["bbox_pt"][2] - o["bbox_pt"][0] > 120) >= 2:
                    continue
                # ...and a line ending on an EQUATION NUMBER is the equation's: PHY11L ch04 p015's
                # `vmax = µsRg (4.18)` was taken for Fig. 4.14's label, the figure's box rose to
                # it across both columns, and the crop printed the left column's last line over
                # the text
                if re.search(r"\(\s*\d+\.\d+\s*[a-z]?\s*\)\s*$", txt):
                    continue
                # ...and body type that OPENS LIKE A SENTENCE is prose: PHY11O ch07 p035's `For a
                # solid sphere k2 = 2R2/5`, indented under `For a ring` and `For a solid
                # cylinder`, 10pt above Fig. 7.38's art, was taken for its label and lost.
                # (whatever its type: the line's superscript `2`s are smaller than the body, so
                # the body-type test above failed it)
                if len(txt.split()) >= 4 and len(txt) >= 15 and re.match(
                        r"(For|Then|Thus|Hence|Now|Note|Since|So|Here|Therefore|where|or|and)\b",
                        txt):
                    continue
                if not _overlaps(e["bbox_pt"], fb, pad) or not _overlaps(
                        e["bbox_pt"], art[id(fig)], 40.0):
                    continue
                # A label may not drag its figure over a NEIGHBOURING figure. On BIO11L ch03
                # p031 the text layer runs `(d) (c)` -- two panels' labels -- into one block, and
                # absorbing it stretched panel (d) across (a) and (c): one crop printing parts of
                # three. Such a label stays text rather than merge two figures.
                grown = [min(fb[0], e["bbox_pt"][0]), min(fb[1], e["bbox_pt"][1]),
                         max(fb[2], e["bbox_pt"][2]), max(fb[3], e["bbox_pt"][3])]
                if any(o is not fig and _overlaps(grown, o["bbox_pt"]) for o in figs):
                    continue
                fb[0] = min(fb[0], e["bbox_pt"][0]); fb[1] = min(fb[1], e["bbox_pt"][1])
                fb[2] = max(fb[2], e["bbox_pt"][2]); fb[3] = max(fb[3], e["bbox_pt"][3])
                fig["bbox_pt"] = fb
                fig["absorbed_labels"] = fig.get("absorbed_labels", []) + [txt]
                absorbed.add(i)
                changed = True
    kept = [e for i, e in enumerate(elements) if i not in absorbed or i in keep_caps]
    _trim_figures_from_text(figs, kept)
    return kept


# The crop pad `cut_figures.PAD_PT`. A figure box must clear real text by at least this much,
# or the crop -- a render of the page region -- carries that text as pixels.
_CROP_PAD = 4.0


def _trim_figures_from_text(figs, elements):
    """Pull each figure's box back off any REAL text it reaches into.

    A figure crop is a render of a page region, so whatever text sits inside it is baked into
    the picture -- and that same text is drawn again as live text. Measured on BIO11L ch02: the
    clusters of Figures 2.1 and 2.6 reached down to their own captions and Figure 2.1's up into
    the last line of the paragraph above, so `Figure 2.6 (a) Tobacco Mosaic Virus` and
    `(Figure 2.1).` printed twice, a pixel copy half-covered by the live one.

    Labels have already been absorbed, so anything still overlapping is a caption or prose. The
    box gives way on the side the text is on, by the crop pad as well, so the crop stops short
    of it. A trim that would collapse the figure is not made -- a crop with a stray line is
    better than no artwork.
    """
    skip = ("figure", "page_furniture", "page_number", "running_header", "reprint_line")
    for fig in figs:
        for e in elements:
            if e is fig or e["role"] in skip or not (e.get("text") or "").strip():
                continue
            fb, tb = fig["bbox_pt"], e["bbox_pt"]
            if not _overlaps(tb, fb, _CROP_PAD):
                continue
            # ...by the LINES that reach in, not the paragraph's box: a paragraph set round a
            # portrait has its box's corner over the art and no line there -- PHY11O ch13 p003's
            # Avogadro text starts right of John Dalton's portrait and runs full width under it,
            # and its box cut the portrait's lower third off (Dalton's text, Avogadro's top)
            lns = [b for b, t in e.get("_lines") or [] if (t or "").strip()]
            if lns:
                hits = [b for b in lns if _overlaps(b, fb, _CROP_PAD)]
                if not hits:
                    continue
                tb = [min(b[0] for b in hits), min(b[1] for b in hits),
                      max(b[2] for b in hits), max(b[3] for b in hits)]
            # The side to give way on: the one that loses the least artwork.
            cut = {"top": tb[3] + _CROP_PAD + 0.5 - fb[1],
                   "bottom": fb[3] - (tb[1] - _CROP_PAD - 0.5),
                   "left": tb[2] + _CROP_PAD + 0.5 - fb[0],
                   "right": fb[2] - (tb[0] - _CROP_PAD - 0.5)}
            side = min(cut, key=cut.get)
            nb = list(fb)
            if side == "top":
                nb[1] = tb[3] + _CROP_PAD + 0.5
            elif side == "bottom":
                nb[3] = tb[1] - _CROP_PAD - 0.5
            elif side == "left":
                nb[0] = tb[2] + _CROP_PAD + 0.5
            else:
                nb[2] = tb[0] - _CROP_PAD - 0.5
            if nb[2] - nb[0] >= 0.5 * (fb[2] - fb[0]) and nb[3] - nb[1] >= 0.5 * (fb[3] - fb[1]):
                fig["bbox_pt"] = nb


# CASE-SENSITIVE, deliberately. NCERT sets the caption in caps -- `TABLE 1.1 Organisms with
# their Taxonomic Categories` -- while the prose that refers to it is title case: `Table 1.1
# indicates the taxonomic categories to which some common organisms belong.` A case-insensitive
# match swallowed that sentence and every paragraph after it into a "table", cropping a block
# of running prose as an image.
# Class 12 sets its captions in title case WITH A COLON -- `Table 4.1: Contrasting Traits Studied
# by Mendel in Pea` (BIO12L ch04) -- which prose never does, so that form is a caption too.
_TABLE_RE = re.compile(r"^\s*(?:TABLE\s*\d+\.\d+|Table\s*\d+\.\d+\s*:)")


def _cell_grid(members, page_w, page_h):
    """Text blocks inside a table region -> a real row/column CELL GRID.

    THE TEXT LAYER GIVES A TABLE'S CELLS ROW-MAJOR WITH NO COLUMN INFORMATION, which is why
    concatenating them reads as a sentence: BIO11L ch01's Table 1.1 comes out as
    `Classes Common Major Stored Cell Wall Flagellar Habitat Name Pigments Food Number and
    Position of Insertions` -- three header rows run together. The column structure is not in
    the TEXT, but it IS in the GEOMETRY: every cell of a column starts at the same x, and every
    cell of a row shares a baseline. Clustering those two gives the grid back exactly.

    Rows are clustered on the vertical midpoint with a tolerance of half the median block
    height, so a two-line cell still belongs to one row. Columns are clustered on the left edge
    with a tolerance of 1.5% of the page width -- wide enough to absorb the sub-point jitter of
    a scan, far narrower than any real column gutter in these books.
    """
    spans = []
    for e in members:
        spans.extend(e.get("_spans") or [])
    if len(spans) < 4:
        return None
    tol_x = page_w * 0.012
    ys = sorted({y for _x, y, _t in spans})
    tol_y = 3.0

    rows = []
    for y in ys:
        if rows and abs(y - rows[-1][0]) <= tol_y:
            rows[-1][0] = (rows[-1][0] + y) / 2.0
        else:
            rows.append([y, []])
    for x, y, t in spans:
        r = min(rows, key=lambda rr: abs(rr[0] - y))
        r[1].append((x, t))

    starts = sorted(x for x, _y, _t in spans)
    cols = []
    for x in starts:
        if cols and x - cols[-1][-1] <= tol_x:
            cols[-1].append(x)
        else:
            cols.append([x])
    col_x = [sum(c) / len(c) for c in cols]
    if len(col_x) < 2 or len(rows) < 2:
        return None          # one column or one row is a paragraph, not a table

    grid = []
    for _y, cells in rows:
        row = [""] * len(col_x)
        for x, t in sorted(cells):
            ci = min(range(len(col_x)), key=lambda i: abs(col_x[i] - x))
            row[ci] = (row[ci] + " " + t).strip() if row[ci] else t.strip()
        if any(c for c in row):
            grid.append(row)
    # A WRAPPED CELL IS NOT A NEW ROW. `Musca domestica` sets over two printed lines, so the
    # second line arrives as a row whose first cell is empty and which fills only the columns
    # that wrapped. Left alone, Table 1.1 came out 9 rows for the 5 the book prints, with
    # `domestica` sitting on a row of its own. A row with an empty first cell and fewer than
    # half its columns filled is a continuation, and is folded into the row above it.
    folded = []
    for row in grid:
        filled = sum(1 for c in row if c)
        if (folded and not row[0] and filled and filled <= max(1, len(col_x) // 2)):
            for i, c in enumerate(row):
                if c:
                    folded[-1][i] = (folded[-1][i] + " " + c).strip()
            continue
        folded.append(list(row))
    if len(folded) < 2:
        return None
    return {"rows": len(folded), "cols": len(col_x), "cells": folded,
            "col_x_pt": [round(x, 1) for x in col_x]}


def _cites_table(t):
    """`सारणी 8.1 में विभिन्न प्रकार की ...` (PHY12LH ch08 p011): a sentence about the table."""
    return bool(re.ACTIVE and re.match(
        r"\s*सारणी\s*\d+\.\d+\s*(?:\([a-z]\)\s*)?(?:में|से|के|की|का|को|पर|तथा|एवं|और|द्वारा|देखिए|,)(?=\s|$)", t or ""))


def _is_table_caption_nocolon(el):
    """Physics prints `Table 1.1 SI Base Quantities and Units*` -- no colon, so `_TABLE_RE`
    (`TABLE n.m` or `Table n.m:`) never matched, the caption typed as a figure caption, Table 1.1's
    rows stayed loose paragraphs and Table 1.2 (drawn, no text layer) had no node for its A2S
    grid (PHY11L-ch01, 2026-10-28). A caption, not a sentence: typed a caption, the title opens
    with a capital, short, and not ending in a full stop -- `Table 1.1 indicates the ...` is prose."""
    t = (el.get("text") or "").strip()
    return (el.get("role") == "figure_caption" and not _cites_table(t) and len(t) < 140 and not t.endswith(".")
            and bool(re.match(r"^Table\s*\d+\.\d+\s+[A-Z(]", t)))


def _mark_tables(elements, page_w, page_h, nocolon=False):
    """A printed TABLE becomes ONE element carrying its CELL GRID.

    An earlier version cropped the table as an image and stopped there, on the grounds that the
    column structure was unrecoverable. It is recoverable -- see `_cell_grid` -- and the schema
    asks for the grid, because a cell is what a flashcard or a PYQ cites. The crop is still cut
    and kept as `figure_file`, so a renderer can show the book's own ruled, tinted table when it
    wants fidelity and the grid when it wants data.

    The region runs from the `TABLE n.m` caption down to the last element that still sits
    inside the table's own column band, stopping at the next heading or a gap wider than two
    lines.
    """
    idx = [i for i, e in enumerate(elements) if (_TABLE_RE.match(e.get("text") or "")
                                                and not _cites_table(e.get("text")))
           or (nocolon and _is_table_caption_nocolon(e))]
    if not idx:
        return elements
    # THE ROWS ARE FOUND BY GEOMETRY, NOT BY LIST ORDER.
    #
    # PyMuPDF does not emit blocks in visual order. Measured on BIO11L ch01 p008, Table 1.1's
    # caption (y 508.5) comes back EIGHTH, after all three of its own rows (y 530.5, 570.7,
    # 599.2). Walking forward from the caption therefore found nothing at all and every table
    # came out as a bare caption with its rows left loose in the running text -- which is what
    # put `Plantae`, `Animalia`, `Monera` down the page as stray bold lines.
    order = sorted(range(len(elements)), key=lambda i: (elements[i]["bbox_pt"][1],
                                                        elements[i]["bbox_pt"][0]))
    pos = {i: k for k, i in enumerate(order)}
    consumed = set()
    for start in idx:
        if start in consumed:
            continue
        cap = elements[start]
        consumed.add(start)
        # A CAPTION'S SECOND LINE IS CAPTION, NOT ROW ONE. Table 11.1 (BIO11L ch11 p148) prints
        # `Fill in the Columns 2 and 3 ... differences` / `between C3 and C4 Plants`, the second
        # line in the caption's bold face, its `3` and `4` as lone subscript pieces. All five
        # pieces became a two-row "grid", the real rows (read by A2S) a second, captionless
        # table, and the caption lost its end. Pieces directly under the caption, inside its
        # width and in its face (or digits set small), join it.
        cb = cap["bbox_pt"]
        lh = max(cb[3] - cb[1], 1.0) if "\n" not in (cap.get("text") or "") else 14.0
        face = next((r.get("font") for r in cap.get("runs") or [] if (r.get("t") or "").strip()), None)
        cont = [j for j in order[pos[start] + 1:]
                if j not in consumed and elements[j].get("role") not in ("figure", "page_furniture")
                and cb[3] - 2.0 <= elements[j]["bbox_pt"][1] <= cb[3] + 0.8 * lh
                and elements[j]["bbox_pt"][0] >= cb[0] - 4.0 and elements[j]["bbox_pt"][2] <= cb[2] + 4.0
                and (all(r.get("font") == face for r in elements[j].get("runs") or []
                         if (r.get("t") or "").strip())
                     or re.fullmatch(r"\s*\d\s*", elements[j].get("text") or ""))]
        # ...as ONE LINE OF WORDS: its pieces sit a word gap apart. A header row is also bold
        # and directly under the caption, but its cells stand a column apart -- Table 2.1's
        # `Characters  Monera  Protista ...` (BIO11L ch02 p011) was swallowed into the caption
        # and its cells printed loose.
        xs = sorted((elements[j]["bbox_pt"] for j in cont), key=lambda b: b[0])
        tight = all(b[0] - a[2] <= 1.5 * lh for a, b in zip(xs, xs[1:]))
        if cont and face and tight and any(not re.fullmatch(r"\s*\d\s*", elements[j].get("text") or "")
                                           for j in cont):
            runs = list(cap.get("runs") or [])
            if runs and not (runs[-1].get("t") or "").endswith(" "):
                runs[-1] = {**runs[-1], "t": runs[-1]["t"] + " "}
            for j in sorted(cont, key=lambda j: elements[j]["bbox_pt"][0]):
                e = elements[j]
                if re.fullmatch(r"\s*\d\s*", e.get("text") or ""):
                    if runs:
                        runs[-1] = {**runs[-1], "t": runs[-1]["t"].rstrip()}
                    runs.append({**((e.get("runs") or [{}])[0]), "t": e["text"].strip() + " ",
                                 "script": "sub"})
                else:
                    if runs and not runs[-1]["t"].endswith(" "):
                        runs[-1] = {**runs[-1], "t": runs[-1]["t"] + " "}
                    runs.extend(dict(r) for r in e.get("runs") or [])
                consumed.add(j)
                eb = e["bbox_pt"]
                cb = [min(cb[0], eb[0]), min(cb[1], eb[1]), max(cb[2], eb[2]), max(cb[3], eb[3])]
            cap["runs"] = runs
            cap["text"] = re.sub(r"\s+", " ", "".join(r["t"] for r in runs)).strip()
            cap["bbox_pt"] = cb
        box = list(cap["bbox_pt"])
        members, parts = [], [cap.get("text", "")]
        for k in range(pos[start] + 1, len(order)):
            j = order[k]
            e = elements[j]
            if j in consumed:
                continue
            eb = e["bbox_pt"]
            # FURNITURE IS NOT A STOP, NOR A FOLIO BESIDE THE TABLE. The watermark spans the page
            # and sorts in among the rows (Table 4.3, BIO12L ch04 p016, cut after row 2), and the
            # Class 12 folio sits in the margin two-thirds down (Table 4.2, p011, `61` beside
            # row 2): each ended the table, leaving its last rows loose over the grid.
            if e["role"] == "page_furniture" or (
                    e["role"] in ("page_number", "running_header")
                    and (eb[0] >= box[2] or eb[2] <= box[0])):
                continue
            if e["role"] in ("section_heading", "page_furniture", "page_number",
                             "running_header", "reprint_line", "figure"):
                break
            if eb[1] - box[3] > 26.0:
                break
            # THE TABLE'S OWN COLUMN BAND, ENFORCED. Once a row has set the table's width, a
            # block reaching well past it is the page's running text, not a row: on BIO11L ch04
            # p046 the right-column paragraph `Phylum Chordata is divided into three subphyla:
            # Urochordata or Tunicata ...` starts 14pt under Table 4.1 and runs 25pt past its
            # right edge -- inside the gap test, so it was swallowed into the table and the
            # sentence vanished from the chapter. It is skipped, not a stop: rows may continue.
            # ...but a ROW starts at the table's own left edge, however far it reaches: Table
            # 4.1's row 2 (`Central nervous system is dorsal, hollow and single.`) is the widest
            # row and was skipped by the width test alone, then printed loose over the grid.
            starts_at_table = abs(eb[0] - box[0]) <= 12.0
            if members and not starts_at_table and (eb[0] < box[0] - 12.0
                                                    or eb[2] > box[2] + 12.0):
                continue
            # THE OTHER COLUMN'S PROSE IS NOT THE FIRST ROW. The band test above waits for a
            # first row, so on a two-column page the next block down -- BIO11L ch09 p105's left
            # column `In higher classes you will learn about how to analyse ...`, wholly left of
            # `TABLE 9.1` in the right column -- became row one; the table then spanned the page
            # and a 31x9 grid of prose and cells replaced it. A long block lying entirely beside
            # the caption's own span is the next column's text. A short cell is never refused.
            cb = cap["bbox_pt"]
            # (30 characters, not 80: PHY11L ch09 p013's `You may like to refer back to Example
            # 6.2 in this context.` -- 60, in the right column beside Table 9.2 -- became a row)
            # (and before the first row, ANY block wholly beside it: `vt = 2a2 (ρ-σ)g / (9η)
            # (9.18)`, 25 characters, sat between Table 9.2's caption and its header row)
            if ((len((e.get("text") or "").strip()) > 30 or not members)
                    and (eb[2] < cb[0] - 8.0 or eb[0] > cb[2] + 8.0)):
                continue
            # A BLOCK SET LARGER THAN EVERY ROW IS THE RUNNING TEXT AGAIN. Table 4.3 (BIO12L ch04
            # p016) sets its rows at 9.5pt and the paragraph under it, `During Anaphase of meiosis
            # I ...`, at 10.5pt, starting at the table's left edge 10pt below the last row -- so
            # it was taken as a row, and the figure under it with it. Judged only inside the table's own
            # column: Table 9.4 (BIO11L ch09 p006) has the left column's prose sorted among its rows.
            # Each block by the size most of its characters are set in: one larger glyph (the
            # minus of `PO4 3-`, BIO11L ch09 Table 9.2) is not running text.
            def main_size(el):
                c = collections.Counter()
                for r in el.get("runs") or []:
                    c[r.get("size") or 0] += len((r.get("t") or "").strip())
                return c.most_common(1)[0][0] if c else 0
            # ...and running text is LONG: Table 9.2's last row `PO4 3-, SO4 2-` is itself set
            # at 10.5pt among 9.5pt rows, 13 characters.
            row_sz = max((main_size(m) for m in members), default=0)
            if members and row_sz and main_size(e) >= row_sz + 0.5 \
                    and len((e.get("text") or "").strip()) > 60:
                break
            # A FOOTNOTE ENDS THE TABLE: `* Adapted from CNR Rao, ...` under Table 9.1 (BIO11L
            # ch09 p002) is the table's source note, not a row.
            if members and re.match(r"^\s*[*†]\s*\w", e.get("text") or ""):
                break
            # ...and so does a worked example or its answer: PHY11L ch08 p006's `Example 8.4 A
            # square lead slab ...` and `Answer The lead slab is fixed ...` sit at Table 8.2's
            # left edge, 12pt under its last row, in its type -- both were taken as rows and
            # lost from the chapter.
            if members and re.match(r"^\s*(Example\s+\d+\.\d+|Answer\b)", e.get("text") or ""):
                break
            # ...and so does a sentence set well clear of the last row: PHY11L ch10 p004's
            # `Similarly, we consider the fractional change` stands 24pt under Table 10.1's rows
            # (which run 12pt apart) at the column's indent, and was taken as a row and lost.
            if (members and eb[1] - box[3] > 18.0
                    and len(re.findall(r"[A-Za-z]{3,}", e.get("text") or "")) >= 4):
                break
            # ...and so does RUNNING TEXT, told by where it stands: a long block of several
            # lines starting LEFT of every row is the column's prose (PHY11L ch10 p005: Table
            # 10.2's rows start at x 139, `Water exhibits an anomalous behaviour ...` at the
            # column's edge, 109), and under a table set across BOTH columns a long block one
            # column wide is that column's prose (p008, Table 10.3, `... has the highest specific
            # heat capacity ...`). Both were taken as rows and lost from the chapter.
            _long = (len((e.get("text") or "").strip()) > 100
                     and (e.get("line_count") or len(e.get("_lines") or [])) >= 2)
            if members and _long and eb[0] < min(m["bbox_pt"][0] for m in members) - 8.0:
                break
            if (members and _long and box[2] - box[0] > 0.6 * page_w
                    and eb[2] - eb[0] < 0.6 * (box[2] - box[0])):
                break
            box[0] = min(box[0], eb[0]); box[1] = min(box[1], eb[1])
            box[2] = max(box[2], eb[2]); box[3] = max(box[3], eb[3])
            members.append(e)
            parts.append(e.get("text", ""))
            consumed.add(j)
        # NO ROWS UNDER IT: the grid was read elsewhere (an A2S table under the caption), so
        # the caption stays a caption and joins that table, rather than becoming an empty one.
        if not members:
            # A DRAWN TABLE (PHY11L ch01 Table 1.2: rules, tints and outlined glyphs, no text
            # layer) has no rows to grow over. Kept a caption-sized `table`, the join grows it
            # over the drawn ink in A2's table box (`grid_drawn`) and A2S gives it its grid.
            cap["role"] = ("table" if nocolon and _is_table_caption_nocolon(cap)
                           else "figure_caption")
            continue
        cap["role"] = "table"
        if nocolon:
            # The caption's own line, kept: the render prints a physics table from its crop
            # UNDER the live caption, and without the line it fell back to the typeset grid.
            cap["caption_bbox_pt"] = list(cap["bbox_pt"])
            # ...its LINES' box: the block also held the header's first line (PHY11L ch08
            # p006/p007, `Material G (109 Nm–2`), the crop began under it, and the blue header
            # band printed empty
            _cl = [ln[0] for ln in cap.get("_lines") or [] if (ln[1] or "").strip()]
            if _cl:
                cap["caption_bbox_pt"] = [min(b[0] for b in _cl), min(b[1] for b in _cl),
                                          max(b[2] for b in _cl), max(b[3] for b in _cl)]
        cap["bbox_pt"] = box
        _f = [m.get("fill") for m in members if m.get("fill")]
        if _f:
            cap["table_fill"] = collections.Counter(_f).most_common(1)[0][0]
        _hdr = [m.get("fill") for m in members[:3] if m.get("fill")]
        if _hdr and _hdr[0] != cap.get("table_fill"):
            cap["table_header_fill"] = _hdr[0]
        cap["table_text"] = " ".join(p for p in parts if p)
        grid = _cell_grid(members, page_w, page_h)
        if grid:
            cap["table_grid"] = grid
        cap["runs"] = []
    return [e for i, e in enumerate(elements) if i not in consumed
            or (i in idx and e.get("role") in ("table", "figure_caption"))]


def _median(vals):
    vals = sorted(vals)
    return vals[len(vals) // 2]


def _apply_chapter_offset(pages):
    """Settle on ONE crop offset for the chapter and place every element on the sheet with it.

    Pages that could measure the offset vote; the median wins; pages that could not measure it
    (the opener, a figure-only page, a textless scan) inherit it. Each page records which it was
    so a reviewer can tell a measured placement from an inherited one.
    """
    votes = [p.pop("_measured_offset") for p in pages]
    good = [v for v in votes if v is not None]
    if good:
        dx = _median([v[0] for v in good])
        dy = _median([v[1] for v in good])
        source = f"chapter median of {len(good)}/{len(pages)} measured pages"
    else:
        dx = dy = 0.0
        source = "no page could be measured; pages left on their own sheet"
    for p, vote in zip(pages, votes):
        pw, ph = p["page_width_pt"], p["page_height_pt"]
        sw, sh = p["sheet_pt"]
        if vote is None:
            p["sheet_note"] = f"inherited: {source}"
        else:
            p["sheet_note"] = f"measured; {source}"
        p["sheet_offset_pt"] = [round(dx, 1), round(dy, 1)]
        decor = p.pop("_decor_pt", None)
        if decor is not None:
            p["decor"] = [dict({k: v for k, v in d.items() if k != "bbox_pt"},
                               bbox=[round((d["bbox_pt"][0] + dx) / sw, 4),
                                     round((d["bbox_pt"][1] + dy) / sh, 4),
                                     round((d["bbox_pt"][2] + dx) / sw, 4),
                                     round((d["bbox_pt"][3] + dy) / sh, 4)])
                          for d in decor]
        for e in p["elements_in_reading_order"]:
            e["bbox_sheet"] = [round((e["bbox_pt"][0] + dx) / sw, 4),
                               round((e["bbox_pt"][1] + dy) / sh, 4),
                               round((e["bbox_pt"][2] + dx) / sw, 4),
                               round((e["bbox_pt"][3] + dy) / sh, 4)]
            if e.get("caption_bbox_pt"):        # a physics table's own caption line
                c = e["caption_bbox_pt"]
                e["caption_bbox_sheet"] = [round((c[0] + dx) / sw, 4), round((c[1] + dy) / sh, 4),
                                           round((c[2] + dx) / sw, 4), round((c[3] + dy) / sh, 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter", help="e.g. BIO11L-ch01")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    m = re.fullmatch(r"([A-Z]{3}\d{2}[LO]H?)-ch(\d+)", a.chapter)
    if not m:
        raise SystemExit("chapter must look like BIO11L-ch01")
    book, num = m.group(1), int(m.group(2))
    data = extract(book, num)
    out = a.out or os.path.join("ncert", "layout", "%s-ch%02d.json" % (book, num))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
    npages = len(data["pages"])
    nel = sum(len(p["elements_in_reading_order"]) for p in data["pages"])
    notext = sum(1 for p in data["pages"] if not p["has_text_layer"])
    print("%s  %d pages, %d elements -> %s%s"
          % (a.chapter, npages, nel, out,
             "  (%d pages have NO text layer)" % notext if notext else ""))


if __name__ == "__main__":
    main()
