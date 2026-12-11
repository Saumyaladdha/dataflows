#!/usr/bin/env python3
"""Build one chapter's CHAPTER JSON -- the nested tree that is the truth.

    python code/build_chapter_json.py BIO11L-ch01
    python code/build_chapter_json.py BIO11O-ch01 --no-agent-text

Pipeline for one chapter, in order:

    extract_page_layout   geometry        bbox, font, colour, pitch, folio, side   [script]
    join_agent_text       words           A2 agent text onto the measured boxes    [script]
    cut_figures           crops           figures and tables as PNG                [script]
    THIS MODULE           structure       the tree, ids, marks, sentences          [script]

What this module decides, and the measurement behind each:

  * UNIT PAGES ARE NOT CHAPTER PAGES. `Chapter_1.pdf` opens with the UNIT opener (`Unit 1 ·
    Diversity in the Living World`, with the unit's chapter list) and then the Ernst Mayr
    biography box, and only then the chapter itself. Measured on both editions: p001 carries a
    `chapter_title` reading `Unit 1` and p002 the Mayr box; the chapter's own title page is
    p003. Filed as chapter content those two pages put another chapter's name and a scientist's
    biography inside Chapter 1.

  * A PARAGRAPH BROKEN BY A PAGE IS ONE PIECE. A2 reports `first_block_continues_from_previous`
    and `last_block_continues_on_next` for exactly this, so the two halves are joined into one
    node with two `boxes`.

  * A LIST IS ONE PIECE. The four universal rules of nomenclature run from page 4 to page 5;
    as four loose nodes the list has no head and no order.

  * A FIGURE BELONGS WHERE IT IS MENTIONED. Figure 1.1 is printed beside the end of 1.2.6 and
    belongs to 1.2.7, the section that discusses it. The printed position stays in `boxes`.
"""

import argparse
import collections
import hashlib
import json
import os
import re
import unicodedata
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import book_design as design_lib          # noqa: E402
import chapter_tree as ct                 # noqa: E402
import cut_figures                        # noqa: E402
import extract_page_layout as extract_mod  # noqa: E402
import join_agent_layout                  # noqa: E402
import join_agent_special                 # noqa: E402
import join_agent_structure               # noqa: E402
import join_agent_text                    # noqa: E402

EDITION_WORD = {"L": "new", "O": "old", "H": "new"}
SUBJECT_WORD = {"BIO": "biology", "CHE": "chemistry", "PHY": "physics"}
SUBJECT_SHORT = {"BIO": "Bio", "CHE": "Chem", "PHY": "Phy"}
# `edition` as chapter.json spells it. H is the latest edition in Hindi (BIO11H): same book,
# same structure, so it is "latest" like L; the language rides on `lang`, not the edition.
EDITION_NAME = {"L": "latest", "O": "older", "H": "latest"}
# A language edition's folder (`biology_hindi`) and default `lang`. Every other letter keeps
# the English folder and "EN".
LANG_FOLDER_SUFFIX = {"H": "_hindi"}
BOOK_LANG = {"H": "HI"}
# The ENGLISH slug of a chapter, for a language edition whose English build is not on disk.
# A Hindi title slugifies to nothing, so the Hindi folder takes its English twin's slug.
_ENGLISH_SLUG = {("BIO", "11"): {
    1: "the-living-world", 2: "biological-classification", 3: "plant-kingdom",
    4: "animal-kingdom", 5: "morphology-of-flowering-plants",
    6: "anatomy-of-flowering-plants", 7: "structural-organisation-in-animals",
    8: "cell-the-unit-of-life", 9: "biomolecules", 10: "cell-cycle-and-cell-division",
    11: "photosynthesis-in-higher-plants", 12: "respiration-in-plants",
    13: "plant-growth-and-development", 14: "breathing-and-exchange-of-gases",
    15: "body-fluids-and-circulation", 16: "excretory-products-and-their-elimination",
    17: "locomotion-and-movement", 18: "neural-control-and-coordination",
    19: "chemical-coordination-and-integration"}}


def _edition_letter(book_id):
    return (book_id or "").split("-")[0].upper()[5:6]


def book_lang(book_id):
    """Default `lang` for a book: "HI" for the Hindi edition (H), else "EN"."""
    return BOOK_LANG.get(_edition_letter(book_id), "EN")


def subject_folder(subject, edition):
    """`biology`, or `biology_hindi` for a language edition."""
    return SUBJECT_WORD[subject] + LANG_FOLDER_SUFFIX.get(edition, "")


def chapter_out_dir(book_id, chapter_num, title):
    """data/<new|old>_ncert/class_NN/<subject folder>/chNN_<slug>/ for a chapter.

    A language edition takes the slug of the English chapter of the same number (its folder
    under the English subject, else `_ENGLISH_SLUG`), never of its own title."""
    subject, klass, edition = design_lib.parse_book_id(book_id)
    root = os.path.join(ROOT, "data", f"{EDITION_WORD[edition]}_ncert", f"class_{klass}")
    if edition in LANG_FOLDER_SUFFIX:
        pre = f"ch{chapter_num:02d}_"
        en = os.path.join(root, SUBJECT_WORD[subject])
        hits = sorted(d for d in os.listdir(en) if d.startswith(pre)) if os.path.isdir(en) else []
        slug = (hits[0][len(pre):] if len(hits) == 1
                else _ENGLISH_SLUG.get((subject, klass), {}).get(chapter_num))
        if not slug:
            raise SystemExit(f"{book_id}-ch{chapter_num:02d}: no English chapter folder or "
                             f"English title to name the folder from (found {hits})")
    else:
        slug = slugify(title)
    return os.path.join(root, subject_folder(subject, edition), f"ch{chapter_num:02d}_{slug}")

_UNIT_RE = re.compile(r"^\s*unit\s+(\d+)\s*$", re.I)
# Devanagari (the Hindi books, BIO11H). Latin text never matches, so a rule gated on it leaves
# every English, Chemistry and Physics book as it was.
_DEVA = re.compile(r"[ऀ-ॿ]")
# The Hindi books name a figure `चित्र 15.2` and a table `तालिका 15.1` (BIO11H-ch15): without
# them every Hindi figure had no number and stayed where it was printed, not at its mention.
_FIG_REF = re.compile(r"\b(?:Figure|Fig\.|चित्र)\s*(\d+\.\d+)", re.I)
_TAB_REF = re.compile(r"\b(?:Table|तालिका)\s*(\d+\.\d+)", re.I)
# Chemistry prints some captions without the stop: `Fig 4.2` (CHE12O ch04 p004), `Fig.2.6`
# (CHE12O ch02) -- they came out with no number (2026-11-17).
_FIG_NUM = re.compile(r"^\s*(?:Figure|Fig\.?|चित्र)\s*(\d+\.\d+)", re.I)
_TAB_NUM = re.compile(r"^\s*(?:TABLE|तालिका)\s*(\d+\.\d+)", re.I)
_Q_RE = re.compile(r"^\s*(?:Q\.?\s*)?(\d{1,2})\s*[.)]\s+(\S)")


def _snapshot_box_labels(layout):
    """{page index: [label element copies]} -- CHE12 panel labels before the text join."""
    snap = {}
    for pi, page in enumerate(layout.get("pages") or []):
        labs = [dict(e) for e in page.get("elements_in_reading_order") or [] if e.get("box_label")]
        if labs:
            snap[pi] = labs
    return snap


def _restore_box_labels(layout, snap):
    """A PANEL LABEL THE TEXT JOIN SWALLOWED. Example 9.2's `Solution` sits just under the
    question; A2's block for the Example ends at the question, but the join grew its element
    over the label and the label's words were lost from all three outputs (CHE12L-ch09 p006,
    ch03 Example 3.4). A label no element on its page still says is put back after the element
    whose box now covers it. Returns the count."""
    n = 0
    pages = layout.get("pages") or []
    for pi, labs in snap.items():
        order = pages[pi].get("elements_in_reading_order") or []
        for lab in labs:
            word = lab["box_label"]
            b = lab.get("bbox_pt")
            if not b:
                continue
            cy = (b[1] + b[3]) / 2
            # still on the page: its own element, or a text that holds it near its place
            if any(word in (e.get("text") or "") and e.get("bbox_pt")
                   and e["bbox_pt"][1] - 4 <= cy <= e["bbox_pt"][3] + 4 for e in order):
                continue
            host = next((i for i, e in enumerate(order) if e.get("bbox_pt")
                         and e["bbox_pt"][1] - 2 <= cy <= e["bbox_pt"][3] + 2
                         and e["bbox_pt"][0] - 2 <= (b[0] + b[2]) / 2 <= e["bbox_pt"][2] + 2), None)
            el = dict(lab, role="paragraph", text=word)
            el.pop("a2_block_n", None)
            if host is None:
                order.append(el)
            else:
                order.insert(host + 1, el)
            n += 1
    return n


def _unswap_equation_pairs(layout, chapter, steps_dir):
    """CHE12: A DISPLAY THAT TOOK THE NEXT PARAGRAPH'S TEXT. The layer element of Eq. 3.2
    (`Increase in concentration of P / Time taken = + ...`) was paired with A2's equation block
    (kind kept) but given the text and number of the paragraph after it (`Since, Δ[R] is a
    negative quantity ...`): that paragraph printed twice and the display, with nothing left
    to land on, was lost (CHE12L-ch03 p003). Such an element -- A2 kind `equation`, A2 text,
    the same text as another element on its page -- goes back to the equation block before
    that number, with no text, for A2S's display to fill. Returns the count."""
    norm = lambda s_: re.sub(r"\W+", " ", s_ or "").strip().lower()  # noqa: E731
    n = 0
    for pi, page in enumerate(layout.get("pages") or [], 1):
        order = page.get("elements_in_reading_order") or []
        sus = [e for e in order if e.get("a2_kind") == "equation"
               and e.get("text_source") == "a2-agent" and norm(e.get("text"))]
        if not sus:
            continue
        path = join_agent_text.best_a2_path(chapter, pi, steps_dir)
        try:
            blocks = join_agent_text.load_a2(path).get("blocks") or [] if path else []
        except (OSError, ValueError):
            blocks = []
        eq_ns = sorted(int(b["n"]) for b in blocks if (b.get("kind") or "").lower() == "equation"
                       and str(b.get("n", "")).isdigit())
        taken = {e.get("a2_block_n") for e in order}
        for e in sus:
            if not any(x is not e and norm(x.get("text")) == norm(e.get("text")) for x in order):
                continue
            try:
                cur = int(e.get("a2_block_n"))
            except (TypeError, ValueError):
                continue
            prev = [k for k in eq_ns if k < cur and k not in taken]
            if not prev:
                continue
            e["a2_block_n"] = prev[-1]
            e["text"] = ""
            e["runs"] = []
            taken.add(prev[-1])
            n += 1
    return n


def _restore_a2_headings(layout, chapter, steps_dir=None):
    """CHE12: an A2 HEADING THE JOIN LOST. A2 read `Potassium permanganate KMnO4` (heading) and
    `Potassium permanganate is prepared by ...` (paragraph) as two blocks; the join gave the
    paragraph's text to the heading's element, so the chapter had a 300-character heading and
    no `Potassium permanganate KMnO4` (CHE12L-ch04 p018). A heading block whose text no element
    on its page carries, beside a heading element holding a longer text that opens with the
    same two words, takes that element back; the long text becomes the paragraph after it.
    Returns the count."""
    steps_dir = steps_dir or os.path.join(ROOT, "steps")
    norm = lambda s_: re.sub(r"\W+", " ", s_ or "").strip().lower()  # noqa: E731
    n = 0
    for pi, page in enumerate(layout.get("pages") or [], 1):
        path = join_agent_text.best_a2_path(chapter, pi, steps_dir)
        if not path:
            continue
        try:
            blocks = join_agent_text.load_a2(path).get("blocks") or []
        except (OSError, ValueError):
            continue
        order = page.get("elements_in_reading_order") or []
        texts = [norm(e.get("text")) for e in order]
        for blk in blocks:
            if (blk.get("kind") or "").lower() != "heading":
                continue
            ht = re.sub(r"\s+", " ", blk.get("text") or "").strip()
            hn = norm(ht)
            if not hn or len(hn.split()) < 2 or any(t == hn for t in texts):
                continue
            head2 = " ".join(hn.split()[:2])
            e = next((x for x in order if x.get("role") == "section_heading"
                      and norm(x.get("text")).startswith(head2)
                      and len(norm(x.get("text"))) > len(hn) + 20), None)
            if e is None:
                continue
            para = {k: v for k, v in e.items() if k not in ("role",)}
            para["role"] = "paragraph"
            e["text"] = ht
            if e.get("runs"):
                e["runs"] = [dict(e["runs"][0], t=ht, text=ht)]
            order.insert(order.index(e) + 1, para)
            texts = [norm(x.get("text")) for x in order]
            n += 1
    return n


def _rejoin_split_title(layout, chapter, steps_dir=None):
    """CHE12O: A2 reads a two-line opener title as TWO headings (`Chemistry in` / `Everyday
    Life`), the layer as ONE element spanning both lines, and the join kept only the last --
    the chapter was titled, and its folder named, `Everyday Life` (CHE12O-ch16, 2026-11-18).
    On the opener page, a chapter_title element whose text is one of a run of consecutive
    unnumbered A2 headings (not the `Unit N` badge, not `Objectives`) takes the whole run.
    Returns the count."""
    steps_dir = steps_dir or os.path.join(ROOT, "steps")
    pages = layout.get("pages") or []
    if not pages:
        return 0
    path = join_agent_text.best_a2_path(chapter, 1, steps_dir)
    if not path:
        return 0
    try:
        blocks = join_agent_text.load_a2(path).get("blocks") or []
    except (OSError, ValueError):
        return 0
    norm = lambda s_: re.sub(r"[^a-z0-9]", "", (s_ or "").lower())  # noqa: E731
    runs, cur = [], []
    for b in blocks:
        t = re.sub(r"\s+", " ", b.get("text") or "").strip()
        if ((b.get("kind") or "").lower() == "heading" and t
                and not re.fullmatch(r"(?i)unit\s*\d+", t) and norm(t) != "objectives"
                and not re.match(r"\d+\.\d", t)):
            cur.append(t)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    n = 0
    for e in pages[0].get("elements_in_reading_order") or []:
        if e.get("role") != "chapter_title":
            continue
        et = norm(e.get("text"))
        for run in runs:
            if len(run) >= 2 and any(norm(t) == et for t in run):
                whole = " ".join(run)
                e["text"] = whole
                if e.get("runs"):
                    e["runs"] = [dict(e["runs"][0], t=whole, text=whole)]
                n += 1
                break
    return n


def _drop_absorbed_fragments(layout, max_tokens=8):
    """CHE12: layer fragments of a block A2 read WHOLE. Question 4.17 prints a small table of
    E° values; A2's question holds it, but the layer's pieces (`4.17`, `2+/Cr`, `-0.9V Cr`,
    `+1.5 V` ...) stayed as loose elements and the exercises printed `4.17` twice with the
    table in crumbs (CHE12L-ch04 p028). A layer element of at most `max_tokens` tokens whose
    centre lies in an A2 element's box on the same page, and every token of which that
    element's text already holds, leaves the page. Returns the count."""
    tk = lambda s_: collections.Counter(re.findall(r"[A-Za-z]+|\d", s_ or ""))  # noqa: E731
    n = 0
    for page in layout.get("pages") or []:
        order = page.get("elements_in_reading_order") or []
        # A BARE QUESTION NUMBER IN THE MARGIN (`4.17`, `4.26`) beside its question's line:
        # dropped when that line already opens with it (A2's text), else put in front of it
        # (`Indicate the steps ...` became question 4.26 without its number).
        for e in list(order):
            t = (e.get("text") or "").strip()
            b = e.get("bbox_pt")
            if not (b and re.fullmatch(r"\d+\.\d{1,2}", t) and e.get("role") in (
                    "paragraph", "list", "side_note")):
                continue
            mate = next((q for q in order if q is not e and q.get("bbox_pt")
                         and abs(q["bbox_pt"][1] - b[1]) <= 6 and q["bbox_pt"][0] >= b[2] - 2
                         and q["bbox_pt"][0] - b[2] <= 40
                         and q.get("role") in ("paragraph", "list", "side_note")), None)
            if mate is None:
                continue
            mt = mate.get("text") or ""
            if not re.match(r"\s*%s\b" % re.escape(t), mt):
                mate["text"] = t + " " + mt.lstrip()
                if mate.get("runs"):
                    mate["runs"] = [dict(mate["runs"][0], t=t + " ", b=True)] + list(mate["runs"])
                mate["exercise_number"] = mate.get("exercise_number") or t
            order.remove(e)
            n += 1
        # A LONE-PAIR CRUMB: the two dots over N in `[–O—N=O]` read as `i i` (CHE12L-ch06
        # p013) -- a layer side note of single letters only, beside the prose
        for e in list(order):
            t = (e.get("text") or "").strip()
            if (e.get("role") == "side_note" and e.get("text_source") == "pdf-text-layer"
                    and re.fullmatch(r"[a-z](\s+[a-z]){0,3}", t)):
                order.remove(e)
                n += 1
        # A LONE SYMBOL SET LARGE (`Λ` opening Example 2.8's `Λ⁰m for NaCl ...`, CHE12L-ch02
        # p020) types as a heading; A2's line beside it already starts with it.
        for e in list(order):
            t = (e.get("text") or "").strip()
            b = e.get("bbox_pt")
            # (still the Symbol font's Latin key here -- `L` for Λ -- decoded later)
            sym = bool(e.get("runs")) and all(
                str(r_.get("font", "")).split("+")[-1].startswith("Symbol") for r_ in e["runs"])
            if not (b and 0 < len(t) <= 2 and (sym or not re.search(r"[A-Za-z0-9]", t))
                    and e.get("role") in ("section_heading", "chapter_title", "paragraph")):
                continue
            if any(q is not e and q.get("text_source") == "a2-agent" and q.get("bbox_pt")
                   and abs(q["bbox_pt"][1] - b[1]) <= 20
                   and (t in (q.get("text") or "")[:12]
                        or (sym and re.match(r"\s*[^\x00-\x7f]", q.get("text") or "")))
                   for q in order):
                order.remove(e)
                n += 1
        a2 = [e for e in order if e.get("text_source") == "a2-agent" and e.get("bbox_pt")
              and e.get("role") in ("paragraph", "list", "side_note")]
        if not a2:
            continue
        keep = []
        for e in order:
            b = e.get("bbox_pt")
            t = e.get("text") or ""
            need = tk(t)
            if (e.get("text_source") == "pdf-text-layer" and b and not e.get("latex")
                    and not e.get("box_label")
                    and e.get("role") in ("paragraph", "list", "side_note")
                    and 0 < sum(need.values()) <= max_tokens):
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                host = next((q for q in a2 if q["bbox_pt"][0] - 2 <= cx <= q["bbox_pt"][2] + 2
                             and q["bbox_pt"][1] - 2 <= cy <= q["bbox_pt"][3] + 2
                             and not (need - tk(q.get("text")))), None)
                # ...or the last line of it, just under its box (`example.`, the end of Example
                # 4.9's question, below the line A2's element was measured on)
                if host is None and sum(need.values()) <= 3:
                    host = next((q for q in a2 if q["bbox_pt"][0] - 2 <= cx <= q["bbox_pt"][2] + 2
                                 and 0 <= b[1] - q["bbox_pt"][3] <= 14
                                 and not (need - tk(q.get("text")))), None)
                if host is not None:
                    n += 1
                    continue
            # A LONGER LAYER PIECE OF A PANEL A2 READ WHOLE. Example 6.7's solution is one A2
            # block that landed on one layer paragraph; the other pieces -- `(i) CH3CH2...`, its
            # second line, `(ii) ...` -- stayed, and the solution printed twice (CHE12L-ch06
            # p017). A layer piece of 9+ tokens, 90% of which one A2 element within 0.2 of the
            # page above or below already holds (scripts folded to digits), is that element's.
            if (e.get("text_source") == "pdf-text-layer" and b and not e.get("latex")
                    and not e.get("box_label")
                    and e.get("role") in ("paragraph", "list", "side_note")
                    and sum(need.values()) > max_tokens):
                _sc = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
                fold = lambda s_: tk((s_ or "").translate(_sc))  # noqa: E731
                need2 = fold(t)
                tot2 = sum(need2.values())
                ph = (page.get("page_height_pt") or page.get("sheet_pt", [0, 785])[1] or 785)
                host = next((q for q in a2 if q is not e
                             and abs((q["bbox_pt"][1] + q["bbox_pt"][3]) / 2
                                     - (b[1] + b[3]) / 2) <= 0.2 * ph
                             and sum(fold(q.get("text")).values()) > tot2
                             and sum((need2 & fold(q.get("text"))).values()) >= 0.9 * tot2), None)
                if host is not None:
                    n += 1
                    continue
            keep.append(e)
        order[:] = keep
    return n


# CHE12O-ch15 prints `Answers of Some Intext Questions` (every other chapter: `to`); the
# heading was not recognised and its five answers were filed as Exercises 15.1-15.5.
_ANSWERS_HEADS = ("answerstosomeintextquestions", "answersofsomeintextquestions")


def _split_objectives_heading(layout):
    """CHE12: A2 reads the opener's Objectives panel as ONE block, `Objectives` + the bullets,
    and the join pours it into the `Objectives` label's element -- the heading then carried the
    whole panel (`## Objectives After studying ...`, CHE12L-ch02). The label keeps `Objectives`;
    the rest becomes the panel (a side note, built as the box Class 11 has under the same
    heading). Returns the count."""
    n = 0
    for page in layout.get("pages") or []:
        order = page.get("elements_in_reading_order") or []
        for i, e in enumerate(list(order)):
            t = e.get("text") or ""
            m = re.match(r"\s*Objectives\s+(\S.*)", t, re.S)
            if e.get("role") not in ("section_heading", "chapter_title") or not m:
                continue
            rest = m.group(1).strip()
            e["text"] = "Objectives"
            e["role"] = "section_heading"
            for k in ("runs",):
                if e.get(k):
                    e[k] = [dict(e[k][0], t="Objectives", text="Objectives")]
            panel = {k: v for k, v in e.items() if k not in ("runs", "text", "role")}
            panel.update(role="side_note", text=rest)
            order.insert(order.index(e) + 1, panel)
            n += 1
    return n


def _split_summary_heading(layout, label=r"Summary", dedupe=False):
    """CHE12: the same for a Summary that opens its page. A2 reads the boxed Summary as ONE
    block (`Summary` + every paragraph), and when the label is the page's first line the join
    pours the whole box into the label's heading: CHE12O-ch07 p043 became a section titled
    `Summary Groups 13 to 18 of the periodic ...` (2026-11-17). The label keeps `Summary`; each
    line of the rest (A2 writes one line per paragraph) becomes a paragraph. Returns the count."""
    n = 0
    for page in layout.get("pages") or []:
        order = page.get("elements_in_reading_order") or []
        for e in list(order):
            t = e.get("text") or ""
            # (`label`: CHE11 prints `SUMMARY` -- CHE11O-ch10 p014, 2026-11-18; the label keeps
            # the case the book prints)
            m = re.match(r"\s*(" + label + r")\s*\n\s*(\S.*)", t, re.S)
            if e.get("role") not in ("section_heading", "chapter_title") or not m:
                continue
            word = m.group(1)
            e["text"] = word
            e["role"] = "section_heading"
            if e.get("runs"):
                e["runs"] = [dict(e["runs"][0], t=word, text=word)]
            at = order.index(e) + 1
            # (`dedupe`, CHE11: the heading may have swallowed only the FIRST paragraph while
            # A2's others are elements already -- CHE11O-ch10 printed `The s-Block of ...` twice)
            _k = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
            have = {_k(x.get("text") or "") for x in order if x is not e} if dedupe else set()
            for line in [s.strip() for s in m.group(2).split("\n") if s.strip()
                         if not (dedupe and _k(s) in have)]:
                para = {k: v for k, v in e.items() if k not in ("runs", "text", "role")}
                para.update(role="paragraph", text=line)
                # ...and the LAYER'S copy of the same paragraph on this page goes, its bold and
                # italics carried onto A2's text (`*s*-**Block**`, `**Group1**`): the layer's
                # copy lacked A2's M⁺/M²⁺ and the page join glued p015's text onto it at `(M`.
                if dedupe:
                    _twin = next((x for x in order if x is not e
                                  and x.get("text_source") == "pdf-text-layer"
                                  and x.get("role") == "paragraph"
                                  and len(_k(line)) >= 60
                                  and _k(x.get("text") or "")[:60] == _k(line)[:60]), None)
                    if _twin is not None:
                        para["runs"] = list(_twin.get("runs") or [])
                        join_agent_text._take_runs(para, _twin)
                        if order.index(_twin) < at:
                            at -= 1
                        order.remove(_twin)
                order.insert(at, para)
                at += 1
            n += 1
    return n


def _split_summary_box(layout):
    """CHE12O: A2 reads the boxed Summary as ONE block, one line per printed paragraph, and the
    join kept it as one paragraph element -- the newlines were folded and the chapter's Summary
    came out as a single 2,283-character paragraph where the book prints seven (CHE12O-ch11
    p029; ch02 p027: five as one, 2026-11-18). On a page that carries a `Summary` heading, an
    A2 paragraph holding two or more prose lines becomes one paragraph per line, as
    `_split_summary_heading` does when the label opens the page. Returns the count."""
    n = 0
    for page in layout.get("pages") or []:
        order = page.get("elements_in_reading_order") or []
        heads = [e for e in order if e.get("role") == "section_heading"
                 and (e.get("text") or "").strip() == "Summary" and e.get("bbox_pt")]
        if not heads:
            continue
        top = min(h["bbox_pt"][1] for h in heads)
        for e in list(order):
            t = e.get("text") or ""
            lines = [s.strip() for s in t.split("\n") if s.strip()]
            b = e.get("bbox_pt")
            # only the panel UNDER the label: ch03 p092's Intext Questions box (3.14 / 3.15)
            # sits above the Summary on the same page and was split into two loose paragraphs
            if (e.get("role") != "paragraph" or e.get("text_source") != "a2-agent"
                    or len(lines) < 2 or min(len(s) for s in lines) < 40
                    or not b or (b[1] + b[3]) / 2 <= top
                    or any(re.match(r"\d+\.\d+\s", s) for s in lines)):
                continue
            at = order.index(e)
            order.pop(at)
            for line in lines:
                para = {k: v for k, v in e.items() if k not in ("runs", "text", "a2_lines")}
                para["text"] = line
                if e.get("runs"):
                    para["runs"] = [dict(e["runs"][0], t=line, text=line)]
                order.insert(at, para)
                at += 1
            n += 1
    return n


def _drop_echo_titles(nodes):
    """CHE12: the opener's script `Objectives` opens an EMPTY section right after the box A2
    already titled `Objectives` -- the chapter printed `## Objectives` twice (CHE12L-ch01). An
    untitled-content section whose title repeats the box before it is dropped; its children,
    if any, stay where they were."""
    out = []
    for n in nodes:
        prev = out[-1] if out else None
        if (n.get("kind") == "section" and not n.get("number") and prev is not None
                and prev.get("kind") == "box"
                and (n.get("title") or "").strip().lower()
                == (prev.get("title") or "").strip().lower() != ""):
            out.extend(n.get("children") or [])
            continue
        # the same as two `chapter_title` nodes: the panel read whole (`Objectives` + newline
        # + `After studying ...`), then its label alone
        def _t(x):
            return (x.get("title") or x.get("body") or "").strip()
        if (n.get("kind") == "chapter_title" and prev is not None
                and prev.get("kind") in ("chapter_title", "box") and not n.get("children")
                and _t(n) and "\n" not in _t(n)
                and _t(prev).split("\n")[0].strip() == _t(n)
                and "\n" in _t(prev)):
            continue
        if n.get("children"):
            n["children"] = _drop_echo_titles(n["children"])
        out.append(n)
    nodes[:] = out
    return nodes


def split_unit_pages(layout, same_page_title=False):
    """(unit_pages, chapter_pages). The unit opener and the pages before the chapter's own
    title page belong to the BOOK partition, not to this chapter.

    `same_page_title` (CHE12, design `title_lines_join`): the `Unit 1` badge and the title
    `Solutions` share the opener, so a page carrying the unit label AND another title is the
    chapter's first page. Without it the opener and 25 pages after it were filed as unit pages
    and the chapter began at `Exercises` (CHE12L-ch01, 2026-11-12)."""
    first_chapter_page = None
    if same_page_title:
        for i, p in enumerate(layout["pages"]):
            titles = [(e.get("text") or "").strip() for e in p["elements_in_reading_order"]
                      if e["role"] == "chapter_title"]
            if any(_UNIT_RE.match(t) for t in titles):
                if any(t and not _UNIT_RE.match(t) for t in titles):
                    return layout["pages"][:i], layout["pages"][i:]
                break
    for i, p in enumerate(layout["pages"]):
        titles = [e["text"] for e in p["elements_in_reading_order"]
                  if e["role"] == "chapter_title"]
        if any(re.match(r"^\s*(?:chapter|अध्याय)\s+\d+", t, re.I) for t in titles):
            first_chapter_page = i
            break
    if first_chapter_page is None:
        # The A2 reader may drop the `CHAPTER 5` label as furniture and keep only the name, so
        # the agent-joined title no longer says `Chapter N`. Measured on BIO11L ch05: no page
        # matched, the Unit 2 opener and the Esau page stayed in the chapter, and the chapter
        # was titled -- and its folder named -- `Unit 2`. After a unit opener, the chapter
        # starts at the first page whose title is not the unit's.
        seen_unit = False
        for i, p in enumerate(layout["pages"]):
            titles = [(e.get("text") or "").strip() for e in p["elements_in_reading_order"]
                      if e["role"] == "chapter_title"]
            if any(_UNIT_RE.match(t) for t in titles):
                seen_unit = True
            elif seen_unit and any(titles):
                first_chapter_page = i
                break
    first_chapter_page = first_chapter_page or 0
    return layout["pages"][:first_chapter_page], layout["pages"][first_chapter_page:]


def unit_number(pages):
    for p in pages:
        for e in p["elements_in_reading_order"]:
            m = _UNIT_RE.match(e.get("text", "") or "")
            if m:
                return int(m.group(1))
    return None


def _page_no(page, idx):
    n = page.get("printed_page_number")
    return n if isinstance(n, int) else None


def _bullet_columns(page):
    """A column of symbol bullets glued to ONE of its items: every item beside it is a list item.

    The text layer gives BIO11L ch10 p121's three bullets (U+F06C, a Wingdings face) as one
    element with the middle item, `\\uf06c \\uf06c S phase (Synthesis) \\uf06c`, spanning all three
    lines, while `G1 phase (Gap 1)` and `G2 phase (Gap 2)` stood alone as paragraphs. The page
    printed S phase over both, and the tree had a two-bullet S item and two loose paragraphs.
    The glued item is cut back to its own line; each short paragraph that starts on a bullet's
    line, at the items' left edge, becomes `• <item>`.
    """
    els = page["elements_in_reading_order"]
    # BARE BULLETS MARK WHERE ITEMS START. A2 reads a bulleted list without its glyphs -- the
    # bullets are a separate Wingdings column -- so `Chromosomal material condenses ...` and
    # `Centrosome which had undergone duplication ...` (BIO11L ch10 p122) came out as ONE item.
    # Each bare bullet sits on the first printed line of its item: that line is cut as a new item.
    # bullets only -- one glyph, or a column of them (` `, BIO11L ch10 p121's
    # Interphase / M Phase): each glyph's own printed line gives a bullet position
    bare_els = [e for e in els if (e.get("text") or "").strip()
                and not (e.get("text") or "").replace("", "").strip() and e.get("bbox_pt")]
    bare = []
    for b in bare_els:
        lns = [ln["bbox_pt"] for ln in b.get("line_boxes_pt") or []
               if "" in (ln.get("text") or "")] or [b["bbox_pt"]]
        bare += [{"bbox_pt": bx} for bx in lns]
    for e in els:
        lbs = sorted(e.get("line_boxes_pt") or [], key=lambda ln: ln["bbox_pt"][1])
        raw = "".join(r.get("t") or "" for r in e.get("runs") or [])
        # bullets printed INSIDE the block's own lines (`Interphase` / `M Phase`, p121)
        if e not in bare_els and any((ln.get("text") or "").strip() == "" for ln in lbs):
            e["_bulleted"] = True
            # the glyph lines sit on the text lines: counted as lines of their own they halved
            # the row pitch and the render set `Interphase` over `M Phase (Mitosis phase)`
            e["line_count"] = len({round(ln["bbox_pt"][3]) for ln in lbs
                                   if (ln.get("text") or "").replace("", "").strip()}) or 1
        if not bare or e in bare_els or len(lbs) < 2 or "\n" not in raw.strip():
            continue

        def on_line(ln):
            # a bullet stands on a line when it covers at least half the line's height -- a
            # column of two glyphs read as ONE line box spans both of its lines
            y0, y1 = ln["bbox_pt"][1], ln["bbox_pt"][3]
            h = max(1.0, y1 - y0)
            return any(min(y1, b["bbox_pt"][3]) - max(y0, b["bbox_pt"][1]) >= 0.5 * h
                       and b["bbox_pt"][0] <= ln["bbox_pt"][0] + 2 for b in bare)
        nl = [i for i, ch in enumerate(raw) if ch == "\n"]
        if on_line(lbs[0]):
            e["_bulleted"] = True           # the list prints the book's bullet (`marker`)
        if raw.count("\n") == len(lbs) - 1:
            # one break per printed line: the bulleted lines start items
            starts = [k for k, ln in enumerate(lbs) if on_line(ln)]
            at = sorted({0 if k == 0 else nl[k - 1] + 1 for k in starts})
        elif on_line(lbs[0]) and raw.count("\n") + 1 <= len(lbs) // 2:
            # A2 joined each item's wrapped lines and broke only BETWEEN items
            at = [0] + [i + 1 for i in nl if raw[:i].strip()]
        else:
            continue
        if not at:
            continue
        new_runs, pos = [], 0
        for r in e.get("runs") or []:
            t = r.get("t") or ""
            out, last = [], 0
            for a in at:
                if pos <= a < pos + len(t) or (a == pos + len(t) and r is e["runs"][-1]):
                    out.append(t[last:a - pos])
                    out.append("• ")
                    last = a - pos
            out.append(t[last:])
            new_runs.append(dict(r, t="".join(out)))
            pos += len(t)
        e["runs"] = new_runs
        e["text"] = "".join(r["t"] for r in new_runs)
        e["role"] = "list"
    for e in els:
        t = e.get("text") or ""
        if t.count("") < 2 or not e.get("bbox_pt") or not e.get("bbox_sheet"):
            continue
        rows = [ln for ln in e.get("line_boxes_pt") or []
                if (ln.get("text") or "").replace("", "").strip()]
        rest = t.replace("", " ").strip()
        if len(rows) != 1 or not rest or len(rest) > 60:
            continue
        bp, bs = e["bbox_pt"], e["bbox_sheet"]
        sx = (bs[2] - bs[0]) / max(1e-6, bp[2] - bp[0])
        sy = (bs[3] - bs[1]) / max(1e-6, bp[3] - bp[1])
        y0, y1 = bp[1], bp[3]
        lx = rows[0]["bbox_pt"][0]
        for o in els:
            ob = o.get("bbox_pt")
            ot = (o.get("text") or "").strip()
            if (o is e or not ob or o.get("role") != "paragraph" or not ot or len(ot) > 60
                    or not (y0 - 2 <= (ob[1] + ob[3]) / 2 <= y1 + 2) or abs(ob[0] - lx) > 14):
                continue
            o["text"] = "• " + ot
            o["runs"] = [dict((o.get("runs") or [{}])[0], t="• ")] + list(o.get("runs") or [])
            o["role"] = "list"
            o.pop("line_pitch_pt", None)        # measured against a bullet's baseline, too
        lb = rows[0]["bbox_pt"]
        e["bbox_pt"] = list(lb)
        e["bbox_sheet"] = [round(bs[0] + (lb[0] - bp[0]) * sx, 4), round(bs[1] + (lb[1] - bp[1]) * sy, 4),
                           round(bs[0] + (lb[2] - bp[0]) * sx, 4), round(bs[1] + (lb[3] - bp[1]) * sy, 4)]
        e["bbox"] = e["bbox_sheet"]
        e["text"] = "• " + rest
        e["runs"] = [dict(r, t=(r.get("t") or "").replace("", "")) for r in e.get("runs") or []]
        e["runs"] = [dict((e["runs"] or [{}])[0], t="• ")] + [r for r in e["runs"] if (r.get("t") or "").strip()]
        e["role"] = "list"
        e["line_boxes_pt"] = rows
        # its pitch was measured between the bullets' baselines and the text's, 3pt apart; the
        # render then set the three phases 3pt apart, one over the next
        e["line_count"] = 1
        e.pop("line_pitch_pt", None)


def _two_column_order(elements):
    """A page set in TWO TEXT COLUMNS is read down the left column, then down the right.

    Down-the-page order (below) interleaved the columns of every Physics page: PHY11L ch01 p003
    read `Note that ...` (left, y 0.39), `the first uncertain digit ...` (right, y 0.39), `We
    employ ...` (left) -- so a paragraph's other-column half joined the wrong paragraph, the
    passages were scrambled and `As discussed above` landed before its own heading 1.3. Only a
    page with at least two narrow text blocks in EACH half is two-column; a biology page (one
    measure, a side rail) never is. Full-width elements (a table, a footnote) cut the page into
    bands, and each band is read left column, then right column."""
    def box(e):
        return e.get("bbox_sheet") or e["bbox"]

    def side(e):
        x0, _y0, x1, _y1 = box(e)
        if x1 - x0 > 0.55:
            return "full"
        return "left" if x1 <= 0.52 else ("right" if x0 >= 0.46 else "full")

    texty = [e for e in elements if e["role"] in ("paragraph", "list", "section_heading")]
    if (sum(side(e) == "left" for e in texty) < 2 or sum(side(e) == "right" for e in texty) < 2):
        return elements
    out, band = [], []

    def flush():
        band.sort(key=lambda e: (side(e) == "right", box(e)[1], box(e)[0]))
        out.extend(band)
        band.clear()
    for e in elements:                       # already sorted down the page
        if e["role"] not in ct._FURNITURE and side(e) == "full":
            flush()
            out.append(e)
        else:
            band.append(e)
    flush()
    # CHE11: A FULL-WIDTH TABLE OR FIGURE NEED NOT CUT THE PAGE INTO BANDS. CHE11L-ch03 p002
    # reads the left column down past Table 3.1 (`... By 1829 he noted` | table | `relationship,
    # referred to as the Law of Triads ...`) before the right column; as a band, `relationship`
    # followed the right column's `The Periodic Law ...` and was glued to it. A2's block numbers
    # give the book's order (column-major at 5 of 6 such tables in CHE11 ch02-ch09): the order
    # -- bands, or the columns read through the picture -- that keeps them in sequence wins.
    if getattr(join_agent_text, "_CHEM", False):
        cut = [e for e in elements if e["role"] in ("table", "figure") and side(e) == "full"]
        if cut:
            alt = sorted(elements, key=lambda e: (
                side(e) == "full" and e["role"] not in ("table", "figure")
                and e["role"] not in ct._FURNITURE,
                side(e) == "right", box(e)[1], box(e)[0]))
            # full-width TEXT still cuts bands; keep the simple form only when there is none
            if not any(side(e) == "full" and e["role"] not in ("table", "figure")
                       and e["role"] not in ct._FURNITURE for e in texty):

                def inversions(seq):
                    ns = [e["a2_block_n"] for e in seq
                          if e["role"] in ("paragraph", "list", "section_heading")
                          and e.get("a2_block_n") is not None]
                    return sum(1 for i in range(len(ns)) for j in range(i + 1, len(ns))
                               if ns[i] > ns[j])
                if inversions(alt) < inversions(out):
                    return alt
    return out


def collect_blocks(pages, two_col=False, head_first=False, foot_letters=False):
    """Every content element of the chapter, in reading order, with its page attached.

    READING ORDER IS DOWN THE PAGE, not column-by-column. `elements_in_reading_order` groups
    the side rail before the body, which is right for the renderer and wrong for the tree:
    measured on BIO11L ch01 p009, the headings `Summary` (y 0.134) and `Exercises` (y 0.512)
    fell into a different measured column from the prose, so they sorted AFTER paragraphs at
    y 0.168 -- and both sections came out empty, with the summary text filed under 1.2.7
    Kingdom instead.
    """
    out = []
    for p in pages:
        folio = _page_no(p, None)
        _bullet_columns(p)
        # CHE12 (`head_first`): a margin heading prints on its first body line, a hair lower
        # (`6.4.2 From Hydrocarbons` at y 654.8, `(I) From alkanes ...` at 654.2): it is read
        # first, or the line went under the previous section (CHE12L-ch06 p006)
        elements = sorted(p["elements_in_reading_order"],
                          key=lambda e: ((e.get("bbox_sheet") or e["bbox"])[1]
                                         - (0.006 if head_first and e.get("role")
                                            == "section_heading" and re.match(
                                                r"\s*\d+(\.\d+)+\s", e.get("text") or "")
                                            else 0.0),
                                         (e.get("bbox_sheet") or e["bbox"])[0]))
        if two_col:                    # physics only: measured books keep down-the-page order
            elements = _two_column_order(elements)
            # a column continuation follows ITS host (`join_agent_text`, `col_cont_of`)
            for m in [e for e in elements if e.get("col_cont_of")]:
                host = next((e for e in elements if e.get("col_key") == m["col_cont_of"]), None)
                if host is not None:
                    elements.remove(m)
                    elements.insert(elements.index(host) + 1, m)
        for e in elements:
            if e["role"] in ct._FURNITURE:
                continue
            # A SYMBOL-FONT BULLET IS A BULLET. NCERT sets list bullets in a Wingdings face whose
            # glyph reaches the text layer as the private-use U+F06C, so `Prophase` / `Metaphase`
            # / ... (BIO11L ch10 p122) came out as four loose paragraphs reading `
            # Prophase`, and a bullet whose item A2 had already read stayed behind as an empty
            # paragraph on four pages. As `•` the list rule takes the items; a bullet alone goes.
            if "" in (e.get("text") or ""):
                e = dict(e, text=e["text"].replace("", "•"),
                         runs=[dict(r, t=(r.get("t") or "").replace("", "•"))
                               for r in e.get("runs") or []])
                if not e["text"].replace("•", "").strip():
                    continue
                if e["role"] == "paragraph" and e["text"].lstrip().startswith("•"):
                    e["role"] = "list"
            if not (e.get("text") or "").strip() and e["role"] not in ("figure", "table"):
                continue
            out.append({"el": e, "page": folio, "page_file": p["page_file"],
                        "continues_from_previous": bool(
                            e.get("continues_from_previous")),
                        "source": e.get("text_source", "text_layer"),
                        # A DISPLAYED EQUATION IS ITS OWN BLOCK (physics only; see
                        # `stitch_across_pages`).
                        **({"equation": True} if two_col and (
                            e.get("a2_kind") == "equation" or e.get("latex")) else {}),
                        # A FOOTNOTE at the page foot (`* An alternate unit V/m ...`) stands
                        # between a paragraph and its continuation overleaf (physics only).
                        # CHE11 (`foot_letters`): also a raised letter -- Table 11.2's
                        # `ᵃMetallic radius, ᵇ 6-coordination, ᶜ Pauling scale,` ends on a comma,
                        # and the page join glued it to p005's `whereas the +3 ...` (CHE11O-ch11,
                        # 2026-11-18).
                        **({"footnote": True} if two_col and re.match(
                            r"^\s*[*†‡ᵃᵇᶜᵈᵉᶠ]" if foot_letters else r"^\s*[*†‡]",
                            e.get("text") or "") and (
                            (e.get("bbox_sheet") or e.get("bbox") or [0, 0, 0, 0])[1] > 0.75)
                           else {})})
    return out


def _hi_opens_indented(el):
    """True when a block's first measured line starts 8-30pt right of its other lines -- the
    book's paragraph indent (the test `join_agent_text._split_absorbed_paragraphs` uses).
    Called for Devanagari blocks only."""
    lbs = sorted(el.get("line_boxes_pt") or [], key=lambda ln: ln["bbox_pt"][1])
    if len(lbs) < 2:
        return False
    return 8.0 <= lbs[0]["bbox_pt"][0] - min(ln["bbox_pt"][0] for ln in lbs[1:]) <= 30.0


def stitch_across_pages(blocks, question_stops=False):
    """Join a paragraph that A2 says continues across the page break into ONE piece.

    `question_stops` (CHE12): a block that OPENS with a question number (`4.16 Describe ...`)
    never continues the one before -- 4.15 closes p027 on `(iii) H2S`, a letter, and 4.16 was
    glued onto it (CHE12L-ch04)."""
    out = []
    hi_summary = False          # inside a Hindi `सारांश` (see below)
    _LABEL = re.compile(r"\s*(Example\s+\d+\.\d+|Solution|Intext\s+Questions?)(\s|$)")

    def labelled(x):
        """a CHE12 panel block or label: never the rest of a sentence (`question_stops`)"""
        return bool(question_stops and (x["el"].get("box_label")
                                        or _LABEL.match(x["el"].get("text") or "")))
    for b in blocks:
        prev = out[-1] if out else None
        # A PANEL NEVER CONTINUES THE PROSE: p012 ends `... linking through`, and the page-break
        # rule took the Example 6.5 box opening p013 for the rest of the sentence -- the Example
        # was swallowed into the paragraph and the real continuation glued to its `Solution`
        # label (CHE12L-ch06).
        if labelled(b):
            b = dict(b, continues_from_previous=False)
            out.append(b)
            continue
        if (question_stops and (b["el"].get("exercise_number")
                                or re.match(r"\s*\d+\.\d{1,2}\s", b["el"].get("text") or ""))):
            b = dict(b, continues_from_previous=False)
            out.append(b)
            continue
        # A DISPLAYED EQUATION NEVER JOINS A PARAGRAPH. `... is given by` closes PHY12L ch01's
        # p006 paragraph, so the page-break rule below took Eq. (1.1) at the top of p007 for
        # the rest of the sentence: the equation became the paragraph's last words, its LaTeX
        # and its number were lost, and the render printed `F = k (` flat. Equally, a paragraph
        # flagged as continuing is not glued INTO an equation.
        if b.get("equation"):
            out.append(b)
            continue
        # A FIGURE SET ACROSS THE MEASURE CUTS A PARAGRAPH ON ITS OWN PAGE too: `...The name
        # cnidaria is derived from the` | Figure 4.6 | `cnidoblasts or cnidocytes ...` (BIO11L
        # ch04 p041). A2 reads the halves as two blocks and no page break joins them, so the
        # JSON and the Markdown carried two paragraphs, the first ending mid-sentence. The
        # halves are one paragraph when a figure or caption stands between them on the same
        # page, the first stops without closing punctuation and the second opens in lowercase.
        # Devanagari has no case, so a Hindi half qualifies on its script, and the danda `।`
        # (`॥`) closes a Hindi sentence; neither occurs in Latin text (BIO11H).
        # ...but a Hindi half whose first printed line is INDENTED is a new paragraph: BIO11H-ch19
        # p002 ends `... दो प्रकार के होते हैं–` and indents `मोचक हार्मोन ...`; p010 ends
        # `... होते है,` and indents `हार्मोन, ग्राहियों के साथ ...`. Both were glued on.
        _b_first = (b["el"].get("text") or "").lstrip()[:1]
        if (not b["continues_from_previous"] and b["el"]["role"] == "paragraph"
                and (_b_first.islower() or ("ऀ" <= _b_first <= "ॿ"
                                            and not _hi_opens_indented(b["el"])))):
            k = len(out) - 1
            while (k >= 0 and out[k].get("page_file") == b.get("page_file")
                   and out[k]["el"]["role"] in ("figure", "table", "figure_caption")):
                k -= 1
            if (0 <= k < len(out) - 1 and out[k]["el"]["role"] == "paragraph"
                    and out[k].get("page_file") == b.get("page_file")
                    and not re.search(r"[.!?:;)\]\"'’”।॥]\s*$", out[k]["el"].get("text") or "")):
                b = dict(b, continues_from_previous=True)
        # A PAGE THAT ENDS MID-SENTENCE CONTINUES ON THE NEXT. A2 read p087's last block as
        # continuing and p088's first as NOT continued (BIO11L ch08), and only the second flag
        # reached here, so `... At about the same time, Theodore` | `Schwann (1839), a British
        # Zoologist ...` shipped as two paragraphs. A paragraph that closes its page on a letter
        # or a comma is unfinished; the next page's first paragraph -- past figures, captions
        # and a running head filed as a title -- is the rest of it, whatever its case.
        if not b["continues_from_previous"] and b["el"]["role"] == "paragraph":
            k = len(out) - 1
            while k >= 0 and (out[k]["el"]["role"] in ("figure", "table", "figure_caption")
                              or out[k].get("footnote")
                              or (out[k]["el"]["role"] == "chapter_title"
                                  and out[k].get("page_file") == b.get("page_file"))):
                k -= 1
            pf_prev, pf_b = out[k].get("page_file") if k >= 0 else None, b.get("page_file")
            if (k >= 0 and out[k]["el"]["role"] == "paragraph" and pf_prev and pf_b
                    and pf_prev.isdigit() and pf_b.isdigit() and int(pf_b) == int(pf_prev) + 1
                    # a Devanagari letter or sign counts as a letter; the danda (U+0964/5),
                    # the Devanagari digits and the abbreviation sign (U+0966-0970) do not
                    and re.search(r"[A-Za-z,ऀ-ॣॱ-ॿ]\s*$",
                                  out[k]["el"].get("text") or "")
                    # prose, not a list entry: the Unit 3 opener's `Chapter 10 Cell Cycle and
                    # Cell Division` also ends on a letter, and joined the biography overleaf.
                    and len((out[k]["el"].get("text") or "").split()) >= 15
                    # HINDI: not when the block's first line is indented (a new printed
                    # paragraph), nor when the paragraph before already took its continuation
                    # from this page -- its `page_file` is still the page it started on, so
                    # BIO11H-ch19's `... होते है,` (p009 -> p010) also swallowed the indented
                    # `हार्मोन, ग्राहियों के साथ ...` printed below that continuation.
                    and not (_b_first and "ऀ" <= _b_first <= "ॿ" and (
                        _hi_opens_indented(b["el"])
                        or any(x.get("page_file") == pf_b
                               for x in out[k].get("extra_boxes") or [])))):
                b = dict(b, continues_from_previous=True)
        # HINDI SUMMARY: a paragraph that runs over the page turn stays two paragraphs, cut at
        # the break, as BIO11H-ch15 (and the English twin) ship it. BIO11H-ch16's box on p011 is
        # flagged as continuing; split into its printed paragraphs (`_split_absorbed_paragraphs`)
        # its first part would otherwise join p010's last paragraph.
        if b["el"]["role"] == "section_heading":
            hi_summary = (b["el"].get("text") or "").strip() == "सारांश"
        elif (hi_summary and b["continues_from_previous"] and out
              and re.search(r"[ऀ-ॿ]", b["el"].get("text") or "")
              and ((out[-1].get("extra_boxes") or [out[-1]])[-1].get("page_file")
                   != b.get("page_file"))):
            b = dict(b, continues_from_previous=False)
        # A FIGURE PRINTED AT THE TOP OF THE NEXT PAGE sits between the two halves in reading
        # order, so the halves never met: `...fixing nitrogen in legume` | Figure 2.3 |
        # `roots, etc.` (BIO11L ch02 p013-014), and Figure 2.6 inside `...outside the living
        # cell. Once they infect a cell...` (p019-020). The sentence was cut by a picture in the
        # JSON and the Markdown. Artwork and captions are stepped over; the figure then follows
        # the whole paragraph.
        if b["continues_from_previous"] and b["el"]["role"] == "paragraph":
            # A caption's second line that opens with a panel letter (`(b) Aspergillus (c)
            # Agaricus`, p017) is typed a list here; it is caption, so it is stepped over too.
            def caption_like(x):
                t = (x["el"].get("text") or "").strip()
                # ...and the continuation page's running head when the extractor filed it as a
                # title (`Animal Kingdom`, BIO11L ch04 p051; `_running_head_titles` returns it
                # to the page later): it stood between `The skin of` and `mammals is unique`.
                bb = x["el"].get("bbox_sheet") or x["el"].get("bbox") or [0, 1, 0, 1]
                if (x["el"]["role"] == "chapter_title" and x.get("page_file") == b.get("page_file")
                        and bb[1] < 0.11):
                    return True
                # ...and a page-foot footnote: PHY12L ch01's remark (i) ran on overleaf and its
                # second half was glued onto `* An alternate unit V/m ...` (p014), four times.
                if x.get("footnote"):
                    return True
                # ...and a CHE12 panel standing between the halves (Example 6.5 and its label)
                if labelled(x) and x.get("page_file") == b.get("page_file"):
                    return True
                return (x["el"]["role"] in ("figure", "table", "figure_caption")
                        or (x["el"]["role"] == "list" and len(t) < 120
                            # (क)-(च): the Hindi books' part labels (BIO11H); never in Latin text
                            and re.match(r"^\(\s?[a-hकखगघङचछजझअबसदयरलवशषह]\s?\)\s*\S", t)
                            and x.get("page_file") != b.get("page_file")))
            k = len(out) - 1
            while k >= 0 and caption_like(out[k]):
                k -= 1
            if k >= 0:
                prev = out[k]
        if (prev and b["continues_from_previous"] and not prev.get("equation")
                and prev["el"]["role"] == b["el"]["role"] == "paragraph"):
            # Each page's printed lines, kept per fragment, so the halves can be placed line
            # by line on their own pages (`_apply_line_geom`) instead of reflowed.
            if "frag_rows" not in prev:
                prev["frag_rows"] = [_print_rows(prev["el"])]
            prev["frag_rows"].append(_print_rows(b["el"]))
            prev["el"] = dict(prev["el"])
            prev_runs = list(prev["el"].get("runs") or [])
            next_runs = list(b["el"].get("runs") or [])
            # A SEPARATOR RUN, or the words fuse. `body` is built by concatenating run texts,
            # so joining the runs without one produced `andtypes`, `Linnaeusused`,
            # `andmelongena` and `Allthese` -- four real corruptions in one chapter, each at a
            # page break. The TEXT field was being joined with a space and the RUNS were not,
            # and `body` comes from the runs.
            if prev_runs and next_runs:
                tail = (prev_runs[-1].get("t") or "")
                head = (next_runs[0].get("t") or "")
                if tail and head and not tail.endswith((" ", "-")) \
                        and not head.startswith(" "):
                    prev_runs.append({"t": " ", "b": False, "i": False, "sc": False,
                                      "script": None,
                                      "color": prev_runs[-1].get("color"),
                                      "size": prev_runs[-1].get("size"),
                                      "font": prev_runs[-1].get("font")})
            # WHICH CHARACTERS CAME FROM WHICH PAGE. A paragraph printed across a page break is
            # one piece with two boxes, and without a character range per box nothing can say
            # which words belong in which box -- so a page-faithful renderer cannot place the
            # halves, and the fragment the book prints on page 4 cannot be shown on page 4.
            prev_len = len("".join(r.get("t", "") for r in prev_runs))
            prev["el"]["runs"] = prev_runs + next_runs
            prev["el"]["text"] = "".join(r.get("t", "") for r in prev["el"]["runs"]).strip()
            if prev["el"].get("a2_lines") or b["el"].get("a2_lines"):
                prev["el"]["a2_lines"] = ((prev["el"].get("a2_lines") or [prev["el"]["text"][:40]])
                                          + (b["el"].get("a2_lines") or []))
            first = prev.get("extra_boxes")
            if not first:
                prev["char_ranges"] = [{"page": prev["page"],
                                        "page_file": prev.get("page_file"),
                                        "from": 0, "to": prev_len}]
            total = len("".join(r.get("t", "") for r in prev["el"]["runs"]))
            prev["char_ranges"] = (prev.get("char_ranges") or []) + [
                {"page": b["page"], "page_file": b.get("page_file"),
                 "from": prev_len, "to": total}]
            prev["extra_boxes"] = prev.get("extra_boxes", []) + [
                {"page": b["page"], "page_file": b.get("page_file"),
                 "bbox": b["el"].get("bbox_sheet") or b["el"]["bbox"]}]
            continue
        out.append(dict(b))
    return out


def collapse_lists(blocks):
    """A run of consecutive `list` blocks becomes ONE list node holding its items."""
    out, run = [], []

    def flush():
        if not run:
            out.extend(deferred)
            deferred.clear()
            return
        head = dict(run[0])
        head["items"] = [{"text": r["el"].get("text", ""),
                          "runs": r["el"].get("runs") or []} for r in run]
        head["extra_boxes"] = head.get("extra_boxes", []) + [
            {"page": r["page"], "bbox": r["el"].get("bbox_sheet") or r["el"]["bbox"]}
            for r in run[1:]]
        out.append(head)
        run.clear()
        out.extend(deferred)
        deferred.clear()

    # A BLOCK IN ANOTHER COLUMN DOES NOT END A LIST. BIO11L ch10 p121's margin box `How do plants
    # and animals continue to grow ...?` sorts between `S phase (Synthesis)` and `G2 phase (Gap
    # 2)`, so the three phases came out as two lists. With a list open, a block on the same page
    # lying wholly beside the list's items, followed by more of the list, waits until it ends.
    deferred = []

    def beside(b, nxt):
        if not run or b["el"]["role"] == "list" or nxt is None or nxt["el"]["role"] != "list":
            return False
        if b.get("page_file") != run[-1].get("page_file") or nxt.get("page_file") != b.get("page_file"):
            return False
        bb = b["el"].get("bbox_sheet") or b["el"]["bbox"]
        xs = [(r["el"].get("bbox_sheet") or r["el"]["bbox"]) for r in run]
        return bb[0] > max(x[2] for x in xs) + 0.02 or bb[2] < min(x[0] for x in xs) - 0.02

    for i, b in enumerate(blocks):
        if beside(b, blocks[i + 1] if i + 1 < len(blocks) else None):
            deferred.append(b)
            continue
        # AN ITEM TYPED AS A PARAGRAPH IS STILL AN ITEM. Question 14's match table (BIO11L ch04
        # p054) extracted `(a)`..`(d)` as list lines and `(e)`..`(h)` as paragraphs, so the list
        # stopped at (d) and four rows printed as loose paragraphs after it. A paragraph that
        # directly follows list items on the same page and opens with a list marker continues
        # the list.
        if (b["el"]["role"] == "paragraph" and run
                and run[-1].get("page_file") == b.get("page_file")
                and _MARK_AT_START.match(b["el"].get("text") or "")):
            b = dict(b, el=dict(b["el"], role="list"))
        if b["el"]["role"] == "list":
            # A LIST PRINTED ON TWO PAGES IS TWO LIST NODES, one on each page. Run together,
            # BIO11L ch04's Exercises took p054's `14. Match the following ... (h)` into p053's
            # list, every question it split into carried p053's page and both pages' boxes, and
            # the render squeezed question 14 into p053's box at a fraction of its size. Questions
            # continue their numbering across blocks (`_split_exercise_questions`), so nothing is
            # lost by keeping each page's items on their page.
            if run and run[-1].get("page_file") != b.get("page_file"):
                flush()
            run.append(b)
            continue
        flush()
        out.append(b)
    flush()
    return out


# A line that opens a new list item: `(ii)`, `(b)`, `2.`, `3)` or a bullet.
# `(f )` with a space inside is how BIO11L ch04's match table prints (f), so the bracket
# may hold spaces round the label.
_ITEM_START = re.compile(
    r"\n(?=[ \t]*(?:\(\s?([ivxlc]{1,5}|[a-z]|[कखगघङचछजझअबसदयरलवशषह])\s?\)|(\d{1,2})[.)]\s|([•▪◦])))")
_MARK_AT_START = re.compile(
    r"^\s*(?:\(\s?([ivxlc]{1,5}|[a-z]|[कखगघङचछजझअबसदयरलवशषह])\s?\)|(\d{1,2})[.)]\s|([•▪◦]))")
# BARE ROMAN NUMERALS -- `i. Philosopher's stone ...` / `ii. 'Elixir of life' ...` (CHE11L-ch01
# p001) -- open items in Chemistry; set per build (`_bare_roman`), so Biology and Physics keep
# the patterns they were approved with.
_ITEM_START_BARE = re.compile(
    r"\n(?=[ \t]*(?:\(\s?([ivxlc]{1,5}|[a-z]|[कखगघङचछजझअबसदयरलवशषह])\s?\)|(\d{1,2})[.)]\s|([•▪◦])"
    r"|([ivx]{1,4})\.\s))")
_MARK_AT_START_BARE = re.compile(
    r"^\s*(?:\(\s?([ivxlc]{1,5}|[a-z]|[कखगघङचछजझअबसदयरलवशषह])\s?\)|(\d{1,2})[.)]\s|([•▪◦])"
    r"|([ivx]{1,4})\.\s)")
_bare_roman = False
_ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]
_ROMAN_MISPRINT = {"iiii": "iii"}
# THE HINDI BOOKS LETTER A QUESTION'S PARTS (क) (ख) (ग) (घ) (ङ) (च) where the English prints
# (a)-(f) (BIO11H ch15 exercise 7). Only these six, in this order; the book may skip ङ, as
# exercise 3's column II runs (घ) then (च). Latin labels never match.
_DEV_PARTS = "कखगघङचछजझ"
# ...and THE SECOND HINDI SERIES (अ) (ब) (स) (द) (य) (र) (ल) (व) (श) (ष) (स) (ह) (BIO11H ch16, ch18,
# ch19: `(अ) मूत्रण ...`, where the English prints (a)-(e)). स comes twice in it (3rd and 11th),
# and the book may skip or swap late letters: ch19 exercise 3 prints (व) (श) (स) (ष) (ह). So any
# LATER letter of the series may follow (cuts are made only at a line start, so a column-II
# `(अ)` after a tab is never one). ch17 runs (क)-(घ) then (च) (छ). Latin labels never match.
_DEV_PARTS2 = "अबसदयरलवशषसह"


def _next_markers(m):
    """The markers that may follow marker `m` as the NEXT item of the same list."""
    if m is None:
        return None                                     # anything may start the run
    if m in "•▪◦":
        return {m}
    if m.isdigit():
        return {str(int(m) + 1)}
    nxt = set()
    if m in _ROMAN[:-1]:
        nxt.add(_ROMAN[_ROMAN.index(m) + 1])
    if len(m) == 1 and m < "z":
        nxt.add(chr(ord(m) + 1))
    if len(m) == 1 and m in _DEV_PARTS[:-1]:
        nxt.add(_DEV_PARTS[_DEV_PARTS.index(m) + 1])
        if m == "घ":
            nxt.add("च")
    if len(m) == 1 and m in _DEV_PARTS2:
        nxt.update(_DEV_PARTS2[_DEV_PARTS2.index(m) + 1:])
    return nxt


def _split_item_runs(runs):
    """One list element's runs, cut into one run list per printed item.

    A2 reads `(i) open type ...` and `(ii) closed type ...` as ONE list block with the items
    on separate lines, and the join keeps that `\\n`. Turning the runs into a body collapses
    it to a space, so both items came out as one item and printed as one run-on line
    (BIO11L ch04 p002). The cut is made only at a line break that starts the NEXT marker in
    sequence -- (i) then (ii), (a) then (b), 1. then 2. A match-the-following table sets
    `(a) Operculum` and `(i) Ctenophora` on lines of their own too, and there `(i)` is the
    other column, not a new item: cutting on any marker broke question 14 into sixteen parts.
    """
    text = "".join(r.get("t") or "" for r in runs)
    item_start, mark_at_start = ((_ITEM_START_BARE, _MARK_AT_START_BARE) if _bare_roman
                                 else (_ITEM_START, _MARK_AT_START))
    m0 = mark_at_start.match(text)
    cur = next((g for g in m0.groups() if g), None) if m0 else None
    # TWO LEVELS: numbered questions and their lettered parts. BIO12L ch02's p040 list runs
    # `(f) ... (k) ...` then `2.` .. `21.`; with one sequence, nothing could follow `(k)` but
    # `(l)`, and questions 2-21 stayed inside part (k). A number continues the numbered level
    # (any number when the list opened mid-question), and `(a)`/`(i)` opens a question's parts.
    top = int(cur) if cur and cur.isdigit() else None
    cuts = []
    for m in item_start.finditer(text):
        mk = next(g for g in m.groups() if g)
        # A MISPRINTED NUMERAL keeps its place in the sequence. BIO12L ch05 p102 prints the
        # HGP goals `(i) (ii) (iiii) (iv) (v) (vi)`; `(iiii)` was no successor of `(ii)`, so
        # items (iii)-(vi) all stayed inside (ii). The printed label is left as printed.
        mk = _ROMAN_MISPRINT.get(mk, mk)
        allowed = _next_markers(cur)
        if cur and cur.isdigit():
            allowed = allowed | {"a", "i", "क", "अ"}
        elif cur and cur not in "•▪◦" and mk.isdigit():
            allowed = (allowed or set()) | ({str(top + 1)} if top is not None else {mk})
        if allowed is None or mk in allowed:
            cuts.append(m.start())
            cur = mk
            if mk.isdigit():
                top = int(mk)
        # A LETTER PRINTED TWICE opens a row of its own. BIO11L ch16 p215's match table prints
        # `(d) Uricotelism` and then `(d) ADH` on the next line; `(d)` was no successor of `(d)`,
        # so ADH's row ran on inside Uricotelism's. The sequence stays where it was.
        elif mk == cur and len(mk) == 1 and mk.isalpha():
            cuts.append(m.start())
    # A LIST WITH NO PRINTED MARKERS IN ITS TEXT is still one item per line when every line is
    # short: the book's bullets are glyphs in a separate column, so A2 read `Interphase\nM Phase
    # (Mitosis phase)` (BIO11L ch10 p121) as one block and it shipped as ONE item. A long line
    # is a wrapped item, and then nothing is cut.
    if not cuts and m0 is None and "\n" in text.strip():
        lines = text.strip().split("\n")
        if len(lines) >= 2 and all(0 < len(ln.strip()) <= 45 for ln in lines):
            cuts = [k for k, ch in enumerate(text) if ch == "\n" and text[:k].strip()]
    if not cuts:
        return [runs]
    bounds = [0] + cuts + [len(text)]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        # The piece starts at the `\n` it was cut on. Trim it off the TEXT, not off a body
        # derived later: a body trimmed after its marks were computed shifts every mark by
        # one, and `(ii) closed type` came out bold on `losed type `.
        piece = join_agent_text._slice_runs(runs, a, b)
        while piece and not (piece[0].get("t") or "").strip():
            piece = piece[1:]
        if piece:
            piece[0] = dict(piece[0], t=piece[0]["t"].lstrip())
            out.append(piece)
    return out


def node_from(block, book_base, chapter_num, path):
    """One tree node, with everything the schema asks a node to carry."""
    el = block["el"]
    role = el["role"]
    kind = ct._KIND.get(role, "para")
    if block.get("items"):
        kind = "list"

    node = {"kind": kind}
    # EVERY BOX SAYS WHERE ITS GEOMETRY CAME FROM.
    #   measured  -- from the PDF text layer, exact
    #   agent     -- from a2l-layout-reader measuring the page image
    #   estimated -- INVENTED. A reading-order guess, 0.10-0.90 wide. Carries no information
    #                about the printed layout and must never be rendered as though it did.
    # An external review of Class 12 ch01 found 127 boxes sharing one x-range with nothing to
    # distinguish them from measurements. A guess that cannot be told from a measurement is
    # worse than no guess at all, because it is trusted.
    src = el.get("layout_source") or ("agent" if el.get("from_a2l") else "measured")
    boxes = [{"page": block["page"], "src": src,
              "bbox": [round(v, 4) for v in (el.get("bbox_sheet") or el["bbox"])]}]
    boxes += block.get("extra_boxes", [])
    # A PAGE THAT PRINTS NO FOLIO IS STILL A PAGE. The textless Class 12 scans carry no page
    # numbers at all, so filtering boxes on `page is not None` emptied every node's `boxes`
    # AND its `pages` -- and the renderer, which buckets by page, then put all 23 pages of the
    # chapter onto one sheet with every paragraph overlapping the next. The box is kept either
    # way; the folio is simply absent, which is the truth about that page.
    pf = block.get("page_file")
    for b in boxes:
        if b.get("page") is None:
            b["page_file"] = pf
        # A box with NO provenance is the thing being fixed here -- it reads as a measurement
        # to anyone who does not know the pipeline. Continuation boxes and merged caption
        # boxes come from the same extractor as the first box, so they inherit its source.
        b.setdefault("src", src)
    node["boxes"] = boxes
    node["pages"] = sorted({b["page"] for b in boxes if b.get("page") is not None})
    # THE CHAPTER-OPENING PAGE PRINTS NO FOLIO. NCERT starts numbering at the first body page,
    # so `Chapter 1 / The Living World` and the contents rail have `pages: []` -- and anything
    # that buckets content by printed page then drops them entirely. The page FILE always
    # exists, so it is carried as the fallback key.
    node["page_file"] = block.get("page_file")
    if block.get("char_ranges"):
        node["char_ranges"] = block["char_ranges"]

    # A TITLE PRINTED INSIDE THE ARTWORK. BIO12L ch05's Central dogma diagram has no `Figure
    # n.m` caption; `Central dogma` is set under the arrows, inside the crop, and A2S read it as
    # the caption. Kept aside here; a figure still captionless at the end takes it (no caption
    # box: it is already in the picture).
    if kind == "figure" and el.get("figure_caption") and not _CAPTION_LABEL.match(
            el["figure_caption"].strip()):
        node["_art_caption"] = el["figure_caption"].strip()
    if kind in ("figure", "table"):
        caption = (el.get("text") or "").strip()
        # A LINE BREAK IN A LETTER-SPACED CAPTION IS A WORD BREAK. Figure 1.1's caption is set
        # in a narrow rail with tracking, one word per line (`c a t e g o r i e s`,
        # `s h o w i n g`). Joined with single spaces, the gap between two lines looks exactly
        # like the gap between two letters, and closing up the tracking fused the words into
        # `categoriesshowinghierarchial` -- which also ran out of the rail over the body text.
        # The printed lines are measured; joining them with the word gap `_despace` already
        # honours keeps every word separate.
        _lines = _printed_lines(el)
        if len(_lines) > 1 and any(_SPACED.search(x) for x in _lines):
            caption = "  ".join(_lines)
        # A CAPTION THE LAYER CUT SHORT. Fig. 1.10's second line `in sodium chloride` is its
        # own layer block, so the caption ended at `ions` in all three outputs; A2S read the
        # whole caption off the picture (CHE11L-ch01 p017, 2026-11-07). Chemistry takes A2S's
        # caption when it is the layer's caption continued.
        a2s_cap = re.sub(r"\s+", " ", el.get("figure_caption") or "").strip()
        if _bare_roman and kind == "figure" and a2s_cap and caption:
            sq_ = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
            if len(sq_(a2s_cap)) > len(sq_(caption)) and sq_(a2s_cap).startswith(sq_(caption)):
                caption = a2s_cap
        m = (_FIG_NUM if kind == "figure" else _TAB_NUM).match(caption)
        if m:
            node["number"] = m.group(1)
        node["caption"] = caption
        # THE CAPTION'S ITALICS. `Figure 3.3 Pteridophytes : (a) Selaginella (b) Equisetum`
        # prints every genus in italic; only the text was kept, so they came out upright.
        # Kept only when the runs spell exactly the caption, so no offset can drift.
        cbody, cmarks = ct.runs_to_body_marks(el.get("runs") or [])
        if cmarks and cbody == caption:
            node["caption_marks"] = cmarks
        if el.get("figure_file"):
            node["image_local"] = f"figures/{el['figure_file']}"
        if el.get("table_text"):
            node["table_text"] = el["table_text"]
        if el.get("table_grid"):
            node["table_grid"] = el["table_grid"]
            if el.get("cell_italics"):
                node["cell_italics"] = el["cell_italics"]
        # A table the book DRAWS (`join_agent_text.apply_agent_figures`): its crop is the
        # printed grid, and its caption keeps the box it was measured at.
        if el.get("caption_bbox_sheet") and not el.get("grid_drawn"):
            # a physics table's caption line (`_mark_tables`): the crop prints under it
            node["caption_box"] = {"page": el.get("page"), "src": "measured",
                                   "bbox": [round(v, 4) for v in el["caption_bbox_sheet"]]}
        if el.get("grid_drawn"):
            node["grid_drawn"] = True
            if el.get("caption_bbox_sheet"):
                node["caption_box"] = {"page": el.get("page"), "src": "measured",
                                       "bbox": [round(v, 4) for v in el["caption_bbox_sheet"]]}
            # THE CELLS ARE TEXT. Storing only the grid left every cell out of `body`, so a
            # search for `Monocotyledonae` or `Anacardiaceae` found nothing -- 17 words of
            # Table 1.1 were absent from the chapter's text entirely.
            node["body"] = " ".join(c for row in el["table_grid"]["cells"] for c in row if c)
        for _k in ("table_fill", "table_header_fill", "fill"):
            if el.get(_k):
                node[_k] = el[_k]
        if el.get("table_caption"):
            node["caption"] = el["table_caption"]
        if el.get("special_source"):
            node["special_source"] = el["special_source"]
        if el.get("latex"):
            node["latex"] = el["latex"]
            if el.get("equation_number"):
                node["eq_number"] = el["equation_number"]
    elif kind == "list":
        node["items"] = []
        if el.get("_bulleted"):
            node["marker"] = "•"
        # A LIST WITH NO MARKER OF ITS OWN IS BULLETED. PHY12 prints its remarks with a Symbol
        # `·` hung in the margin, outside the block's box; A2 reads the block as a list and
        # leaves the glyph out, so the render drew three bulleted remarks (p008, p009) as plain
        # paragraphs. Unmeasured books only.
        elif (not design_lib.is_measured(book_base + "L") and block["items"]
              and not any(re.match(r"^\s*(\(?[0-9ivxa-h]{1,4}[.)]|[•▪◦·])", it.get("text") or "")
                          or it.get("number") for it in block["items"])):
            node["marker"] = "•"
        for it in block["items"]:
            for runs in (_split_item_runs(it["runs"]) if it["runs"] else [None]):
                body, marks = ct.runs_to_body_marks(runs) if runs else (it["text"], [])
                # THE BULLET IS THE LIST'S, NOT THE ITEM'S TEXT. Kept, it printed twice in the
                # Markdown (`- •  G1 phase`, BIO11L ch10 p121) and split the item's bold run.
                lead = re.match(r"^\s*[•▪◦]\s*", body or "")
                if lead and lead.end() < len(body):
                    # ...and says so once: the render hangs the book's bullet on every row
                    node["marker"] = "•"
                    cut = lead.end()
                    body = body[cut:]
                    marks = [{**m, "from": max(0, m["from"] - cut), "to": m["to"] - cut}
                             for m in marks if m["to"] > cut]
                item = {"body": body, "marks": marks, "body_md": ct.to_body_md(body, marks)}
                # The item's printed lines, for `_question_text` (and dropped once it has run):
                # a question's sub-lines are lost once the body joins them with spaces.
                raw = "".join(r.get("t") or "" for r in runs or [])
                if "\n" in raw.strip():
                    # Each line starts AFTER its `\n`: a slice that starts on it is trimmed by
                    # `runs_to_body_marks` without moving the marks, one character late.
                    nl = [k for k, ch in enumerate(raw) if ch == "\n"]
                    item["_lines"] = [ct.runs_to_body_marks(join_agent_text._slice_runs(runs, a, b))
                                      for a, b in zip([0] + [k + 1 for k in nl], nl + [len(raw)])]
                node["items"].append(item)
        node["body"] = " ".join(i["body"] for i in node["items"])
    else:
        body, marks = ct.runs_to_body_marks(el.get("runs") or [])
        # A HYPHEN THAT ENDS A PRINTED LINE belongs to the word: `four-` / `chambered` is
        # `four-chambered`. The line break became a space, so the JSON and the Markdown read
        # `Heart is four- chambered`, `well- developed`, `Sea- hare` (BIO11L ch04). The space
        # goes, and everything that indexes the body moves with it -- the marks AND each page's
        # `char_ranges`: shifting only the marks started p050's half of a paragraph one letter
        # late (`ungs.` for `lungs.`).
        cuts = ct.line_end_hyphen_cuts(body)
        if cuts:
            def shift(o, cuts=cuts):
                return o - sum(1 for c in cuts if c < o)
            body = "".join(ch for k, ch in enumerate(body) if k not in set(cuts))
            marks = [{**m, "from": shift(m["from"]), "to": shift(m["to"])} for m in marks]
            if node.get("char_ranges"):
                node["char_ranges"] = [{**r, "from": shift(r["from"]), "to": shift(r["to"])}
                                       for r in node["char_ranges"]]
        if not body:
            body = (el.get("text") or "").strip()
        node["body"] = body
        if marks:
            node["marks"] = marks
        # AN EQUATION KEEPS ITS LaTeX. Only figures and tables carried A2S's `latex`, so
        # `rate = δP/δt` and the carbonic anhydrase equilibrium (BIO11L ch09) reached the JSON as
        # flattened text alone, and the page could only print it flat -- the book's stacked
        # fraction and labelled arrow were gone. The body stays the readable flat form.
        if el.get("latex"):
            node["latex"] = el["latex"]
            if el.get("equation_number"):
                node["eq_number"] = el["equation_number"]
        node["body_md"] = ct.to_body_md(body, marks)
        node["sentences"] = ct.split_sentences(body)
        terms = ct.terms_in(body, marks)
        if terms:
            node["terms"] = terms

    node["id"] = ct.stable_id(kind, book_base, chapter_num, path)
    node["source"] = ("page_image" if block.get("source") in ("a2-agent", "a2s-agent")
                      else "text_layer")
    node["qa"] = "auto"
    # The ARRANGEMENT travels with the node, so a consumer reading only chapter.json can place
    # it the way the book does without re-deriving anything.
    if el.get("layout_source"):
        node["layout_source"] = el["layout_source"]
    # ---- A2L's MEASURED LAYOUT -------------------------------------------------------------
    # Everything a2l-layout-reader measures off the page image, carried through verbatim so a
    # renderer can reproduce the printed page instead of re-deriving it from heuristics. These
    # are the fields that answer "which side does this sit on, how big is the type, what
    # colour is the panel behind it, how much air is above it".
    for key, out in (("column", "column"), ("size_rel", "size_rel"), ("size_pt", "size_pt"),
                     ("space_before", "space_before"), ("indent", "indent"),
                     ("align", "align"), ("fill", "fill"), ("text_color", "text_color"),
                     ("face", "face"), ("a2l_role", "printed_role")):
        if el.get(key) is not None:
            node[out] = el[key]
    for k in ("layout_align", "layout_font", "layout_fill", "layout_text_color",
              "layout_role"):
        if el.get(k) is not None:
            node[k] = el[k]
    if el.get("column"):
        node["column"] = el["column"]
    if el.get("line_pitch_pt"):
        node["line_pitch_pt"] = el["line_pitch_pt"]
    # HOW MANY LINES THE BOOK ACTUALLY SET, and where each one sat.
    #
    # The extractor measures both and they were dropped here, so everything downstream fell
    # back to guessing "about 62 characters to a line" from the character count. That guess
    # drives `fit_factor`, which decides whether a page overflows and by how much the type is
    # scaled -- so every page's size was being set from an estimate when the real number was
    # measured two steps earlier and thrown away.
    #
    # With the real count, a block's printed height is `line_count x line_pitch_pt` exactly,
    # and a renderer can set the type so it occupies the lines the book gave it.
    if el.get("line_count"):
        node["line_count"] = el["line_count"]
    if el.get("line_boxes"):
        node["line_boxes"] = el["line_boxes"]
    node.update(_typography(el, node.get("body") or ""))
    # The printed lines, for line-by-line placement (`_apply_line_geom`, after the text passes).
    if kind in ("para", "box") and not block.get("extra_boxes"):
        rows = _print_rows(el)
        if rows:
            node["_print_rows"] = rows
    elif kind == "list" and not block.get("extra_boxes"):
        # A LIST ITEM SET AROUND A FIGURE is placed line by line too. BIO12L ch13 p220's
        # `(ii) Species-Area relationships` runs its lines beside Figure 13.2 at x 0.59 and
        # flowed in its full-width box ran over the graph. Only a list that wraps round
        # something -- a line starting far right of the block's edge, not a hanging indent --
        # takes this, so every ordinary list keeps its marker-and-hang setting.
        rows = _print_rows(el)
        if rows and max(r["bbox"][0] for r in rows) - min(r["bbox"][0] for r in rows) >= 0.15:
            node["_print_rows"] = rows
    elif kind == "para" and block.get("frag_rows"):
        node["_frag_rows"] = block["frag_rows"]
    elif (kind == "figure" and (node.get("caption") or "").strip()
          and not node.get("image_local") and not el.get("table_grid")):
        # A CAPTION'S PRINTED LINES. The book hangs a caption's turnover lines under the text
        # after `Figure 6.2`, or centres them (Figure 6.1), and justifies the rest; set as one
        # flowing block the render started every line at the box edge (BIO12L ch06, every
        # caption). Its lines are kept, as a paragraph's are, for `caption_line_geom`.
        rows = _print_rows(el)
        if rows:
            node["_caption_rows"] = rows
    # A numbered block's printed lines travel with it as far as the exercise split, so a
    # question can tell whether the book set its sub-parts on one line or one per line.
    # Removed again before the file is written (`_mark_inline_parts`).
    # (Physics numbers its exercises `1.14`, chapter.question.)
    if re.match(r"^\s*(\d{1,2}[.)]|\d{1,2}\.\d{1,2})\s", node.get("body") or ""):
        pl = _printed_lines(el)
        if pl:
            node["print_lines"] = pl
    # A3 groups blocks into passages by the number A2 gave them, so the number has to survive
    # into the tree or the passage join has nothing to match on.
    if el.get("a2_block_n") is not None:
        node["a2_block_n"] = el["a2_block_n"]
    if el.get("a2_lines") and kind in ("para", "box"):
        node["_a2_lines"] = el["a2_lines"]
    return node


def _printed_lines(el):
    """The text of each line the book printed in this block, top to bottom. Line objects on
    one baseline (a bold run, then the rest of the line) are one printed line."""
    rows = []
    for ln in sorted(el.get("line_boxes_pt") or [],
                     key=lambda ln: (ln["bbox_pt"][3], ln["bbox_pt"][0])):
        if rows and abs(ln["bbox_pt"][3] - rows[-1][0]) < 2.0:
            rows[-1][1].append(ln["text"])
        else:
            rows.append([ln["bbox_pt"][3], [ln["text"]]])
    return [" ".join(t).strip() for _y, t in rows]


def _print_rows(el):
    """The block's printed pieces as [{text, bbox (sheet fractions), row}], in reading order.

    A ROW is one printed line. Within a row, pieces separated by a real gap stay separate: a
    match table prints `(a) Chlamydomonas` and `(i) Moss` on one row in two columns, and each
    must be placed at its own x. Pieces that touch -- `20` and its superscript `th` -- are one.
    """
    lines = [ln for ln in (el.get("line_boxes_pt") or []) if (ln.get("text") or "").strip()]
    pt, sh = el.get("bbox_pt"), el.get("bbox_sheet") or el.get("bbox")
    if len(lines) < 2 or not pt or not sh or (pt[2] - pt[0]) <= 0 or (pt[3] - pt[1]) <= 0:
        return None
    sx = (sh[2] - sh[0]) / (pt[2] - pt[0])
    sy = (sh[3] - sh[1]) / (pt[3] - pt[1])
    rows = []                                   # grouped by vertical overlap, as the extractor
    for ln in sorted(lines, key=lambda l: (l["bbox_pt"][1] + l["bbox_pt"][3]) / 2):
        y0, y1 = ln["bbox_pt"][1], ln["bbox_pt"][3]
        for r in rows:
            if min(y1, r["y1"]) - max(y0, r["y0"]) >= 0.5 * min(y1 - y0, r["y1"] - r["y0"]):
                r["lines"].append(ln)
                r["y0"], r["y1"] = min(r["y0"], y0), max(r["y1"], y1)
                break
        else:
            rows.append({"y0": y0, "y1": y1, "lines": [ln]})
    rows.sort(key=lambda r: r["y0"])
    out = []
    for k, r in enumerate(rows):
        parts = []
        for ln in sorted(r["lines"], key=lambda l: l["bbox_pt"][0]):
            b = ln["bbox_pt"]
            if parts and b[0] - parts[-1]["pt"][2] < 6.0:
                q = parts[-1]
                q["pt"] = [min(q["pt"][0], b[0]), min(q["pt"][1], b[1]),
                           max(q["pt"][2], b[2]), max(q["pt"][3], b[3])]
                q["text"] += ln["text"] if b[0] - q["pt"][2] < 0.5 else " " + ln["text"]
            else:
                parts.append({"pt": list(b), "text": ln["text"]})
        for q in parts:
            out.append({"text": q["text"], "row": k, "solo": len(parts) == 1,
                        "bbox": [round(sh[0] + (q["pt"][0] - pt[0]) * sx, 4),
                                 round(sh[1] + (q["pt"][1] - pt[1]) * sy, 4),
                                 round(sh[0] + (q["pt"][2] - pt[0]) * sx, 4),
                                 round(sh[1] + (q["pt"][3] - pt[1]) * sy, 4)]})
    return out


# Characters that are "letters" to Python but not to a line match: NCERT's Symbol-font arrow
# reaches the text layer as `à` where A2 writes `→`, and A2 writes `10⁶` where the layer has the
# 6 as a separate piece (BIO12L ch05 p090, p095, p105 -- each block lost its line placement,
# flowed, and printed shrunk).
_NOT_LETTER = set("àÀ⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉")


def _is_letter(ch):
    # Letters only: a DIGIT may be a script on one side and plain on the other -- the body's
    # `CO₂` is the page line's `CO2` (BIO11L ch09 p105), so counting digits left that paragraph
    # unplaced and flowed across Table 9.1. Every line still has its letters to match on.
    return ch.isalpha() and ch not in _NOT_LETTER


# Physics: a Greek letter matches the Latin key the Symbol face stored it on (`Δ` / `D`). Set by
# `_apply_line_geom` for a physics book only.
_GREEK_FOLD = {}


def _fold(ch):
    """`₂` and `²` match the `2` the text layer prints: `CO₂` in the body is `CO2` on the page
    line, and the mismatch left BIO11L ch09 p105's paragraph unplaced, flowed across Table 9.1.
    In physics `Δ` matches the layer's `D` too: the body is decoded (`lib/symbol_font`), the
    line text is not, and PHY12L ch01's paragraphs holding a ΔS lost their measured lines."""
    if ch in _GREEK_FOLD:
        return _GREEK_FOLD[ch]
    return unicodedata.normalize("NFKC", ch).lower()[:1] or ch.lower()


def _letters(s):
    return "".join(_fold(ch) for ch in (s or "") if _is_letter(ch))


def _print_lines_of(rows):
    """The layer's row pieces gathered into PRINTED lines: pieces sharing half their height are
    one line, read left to right, under their union box. A `√3` or a hatted `n̂` cuts a line
    into pieces, and the radical's piece starts a little higher -- sorted by top edge,
    PHY12L ch01 p016's `Similarly the total` landed after `... where n̂ is`."""
    out = []
    for r in sorted((r for r in rows or [] if r.get("bbox")), key=lambda r: r["bbox"][1]):
        b = r["bbox"]
        for line in out:
            lb = line["bbox"]
            if min(b[3], lb[3]) - max(b[1], lb[1]) >= 0.5 * min(b[3] - b[1], lb[3] - lb[1]):
                line["_parts"].append(r)
                line["bbox"] = [min(lb[0], b[0]), min(lb[1], b[1]), max(lb[2], b[2]), max(lb[3], b[3])]
                break
        else:
            out.append({"bbox": list(b), "_parts": [r], "row": r.get("row"), "solo": r.get("solo")})
    for line in out:
        parts = sorted(line.pop("_parts"), key=lambda r: r["bbox"][0])
        line["text"] = " ".join((r.get("text") or "").strip() for r in parts)
    return sorted(out, key=lambda r: r["bbox"][1])


def _wrapped(rows):
    """Printed lines starting at different places: a paragraph set round a figure."""
    lines = _print_lines_of(rows)
    return len(lines) > 1 and max(r["bbox"][0] for r in lines) - min(r["bbox"][0] for r in lines) > 0.04


def _share_geom(rows, body):
    """Physics fallback when `_line_geom` cannot match rows to text: each measured row takes a
    share of `body` in proportion to its own letter count, broken at a space.

    A2N rewrites the layer's flattened maths (`T= 2p/ w º 1/n` -> `T = 2π/ω ≡ 1/ν`), so a
    paragraph's rows no longer match its text letter for letter, and PHY12L ch04 p112's `The
    time taken for one revolution ...` -- three lines beside Fig. 4.6, then one at full width --
    lost every line and flowed full width over the figure's caption. The rows' boxes are still
    the book's; only where each one breaks is estimated. Rows that are only a number (`(4.6)`)
    or a stray script are not lines of prose."""
    rows = _print_lines_of(rows)
    rows = [r for r in rows if len(_letters(r.get("text") or "")) >= 3]
    if len(rows) < 2 or not body:
        return None
    sizes = [max(len((r.get("text") or "").strip()), 1) for r in rows]
    total, n = float(sum(sizes)), len(body)
    out, at, acc = [], 0, 0
    for k, r in enumerate(rows):
        out.append({"from": at, "row": r.get("row", k), "solo": bool(r.get("solo")),
                    "hyphen": False, "bbox": list(r["bbox"])})
        acc += sizes[k]
        if k == len(rows) - 1:
            break
        cut = int(round(n * acc / total))
        sp = [m.start() + 1 for m in re.finditer(r" ", body)]
        nxt = min(sp, key=lambda s: abs(s - cut)) if sp else cut
        if nxt <= at or nxt >= n:
            return None
        at = nxt
    return out


def _line_geom(rows, body):
    """Each printed piece of a block: its measured box and where it starts in `body`.

    A paragraph set around a figure is not a rectangle. BIO11L ch02 p014 prints the Mycoplasma
    paragraph's first lines in the narrow column beside Figure 2.3 and the rest at full width;
    flowed as one rectangle, it ran over the figure's caption. And any paragraph flowed in a
    substitute font breaks its lines differently from the book. Placing each line at its own
    measured box reproduces the book's breaks exactly and cannot overrun a neighbour.

    WHERE A LINE STARTS IS SEARCHED NEAR WHERE IT MUST START. The first version took the first
    match of a line's opening letters after the previous one, and a repeated word defeated it:
    on BIO11L ch03 p032 the line beginning `pteridophytes all the spores` matched the earlier
    `pteridophytes. In majority` -- so one line was stretched across the measure with half its
    words and the next ran off the sheet, CUT. A line starts about where the previous one plus
    its own letter count says; the occurrence nearest that point wins.

    AND EVERY PIECE IS CHECKED. Each piece's text must hold about as many letters as the book
    printed on that line. If any does not, nothing is returned and the block flows as a whole
    -- a placed line holding the wrong words is never shipped.
    """
    # A piece that is only a script's digits (`6` of `10⁶`, set a little above its line) is not
    # a printed line of its own.
    rows = [r for r in (rows or []) if not re.fullmatch(r"\s*\d{1,3}\s*", r.get("text") or "")]
    if not rows or len(rows) < 2 or not body:
        return None
    # A PRINTED LINE WITH NO LETTERS -- `11.5).` closing `... electron flow (Figure` on BIO11L
    # ch11 p140 -- has nothing to match letters on, and it used to sink the whole paragraph:
    # flowed in its full-width box, the column beside Figure 11.6 ran across the figure. The
    # lettered lines are placed first; a bare line is then found by its own characters between
    # its neighbours.
    if any(not _letters(r["text"]) for r in rows):
        keep = [r for r in rows if _letters(r["text"])]
        if not keep:
            return None
        geom = (_line_geom(keep, body) if len(keep) > 1 else
                [{"from": 0, "row": keep[0]["row"], "solo": keep[0]["solo"],
                  "hyphen": keep[0]["text"].rstrip().endswith("-"), "bbox": list(keep[0]["bbox"])}])
        if not geom:
            return None
        placed = dict(zip((id(r) for r in keep), geom))
        nb = unicodedata.normalize("NFKC", body)
        nb = nb if len(nb) == len(body) else body
        out, lo = [], 0
        for k, r in enumerate(rows):
            if id(r) in placed:
                out.append(placed[id(r)])
                lo = placed[id(r)]["from"] + 1
                continue
            nxt = next((placed[id(q)]["from"] for q in rows[k + 1:] if id(q) in placed), len(body))
            at = nb.find(r["text"].strip(), lo, nxt)
            if at < 0:
                return None
            out.append({"from": at, "row": r["row"], "solo": r["solo"], "hyphen": False,
                        "bbox": list(r["bbox"])})
            lo = at + 1
        return out
    letters = [(i, _fold(ch)) for i, ch in enumerate(body) if _is_letter(ch)]
    flat = "".join(ch for _i, ch in letters)
    want = [_letters(r["text"]) for r in rows]
    if any(not w for w in want):
        return None
    starts, expect = [], 0
    for k, w in enumerate(want):
        if k == 0:
            starts.append(0)
            expect = len(w)
            continue
        probe = w[:16]
        hits, at = [], flat.find(probe, max(starts[-1] + 1, expect - 60))
        while 0 <= at <= expect + 60:
            hits.append(at)
            at = flat.find(probe, at + 1)
        if not hits:
            return None
        at = min(hits, key=lambda h: abs(h - expect))
        starts.append(at)
        expect = at + len(w)
    # Every piece must carry the letters the book printed there, give or take a hyphen
    # rejoined or a symbol the agent wrote differently.
    for k, w in enumerate(want):
        end = starts[k + 1] if k + 1 < len(starts) else len(flat)
        got = end - starts[k]
        if abs(got - len(w)) > max(4, 0.12 * len(w)):
            return None
    out = []
    for k, (r, at) in enumerate(zip(rows, starts)):
        start = letters[at][0] if k else 0
        # A HINDI LINE OPENS WITH WHAT IT PRINTS BEFORE ITS FIRST LETTER. Lines are matched on
        # letters, so a line opening `60-65 प्रतिशत) तथा ...` (BIO11H-ch15 p002, `60-65` a Bookman
        # run between Chanakya ones) started at `प्रतिशत` and the line above ended `(लगभग 60-65 `.
        # The row's own lead (digits, signs, brackets) is taken back when the body holds exactly
        # it just before the letter. Devanagari lines only, so every Latin book is unchanged.
        if k and start > 0 and _DEVA.search(r["text"] or ""):
            txt = r["text"].strip()
            m = next((q for q, ch in enumerate(txt) if _is_letter(ch)), 0)
            lead = unicodedata.normalize("NFKC", re.sub(r"\s+", "", txt[:m]))
            if lead:
                j, got = start, []
                while j > 0 and len(got) < len(lead):
                    j -= 1
                    if not body[j].isspace():
                        got.append(body[j])
                if (unicodedata.normalize("NFKC", "".join(reversed(got))) == lead
                        and (j == 0 or body[j - 1].isspace())):
                    start = j
        # A line opens with the bracket or quote the book printed there, not with its first
        # letter: `(Figure 2.1)`, `(1898)`, `"virus"` began on the next line in the book and
        # left their `(` / `"` dangling at the end of the line above.
        # OPENING marks only: a `/` or `-` ending the line above stays there (`categories/`).
        while k and start > 0 and body[start - 1] in "([{“‘\"'":
            start -= 1
        # ...and so does a SYMBOL printed in the gap before a piece. The book draws `♂`, `♀`,
        # `⚥` as glyphs outside the text layer's line pieces (BIO11L ch05 p067), so a piece
        # starts at `for male` and the slice before it ends `... ovary, ♂ ` -- the symbol
        # printed at the end of the wrong piece and `♀` closed the line above instead of
        # opening its own. A symbol token just before a piece starts that piece, and the
        # piece's box reaches back into the gap (or to the margin, at a line's start).
        bbox = list(r["bbox"])
        if k and start > 0:
            j = start
            while j > 0 and body[j - 1].isspace():
                j -= 1
            i = j
            while i > 0 and unicodedata.category(body[i - 1]).startswith("S"):
                i -= 1
            if i < j and (i == 0 or body[i - 1].isspace()):
                start = i
                prev = out[-1] if out else None
                if prev and prev["row"] == r["row"]:
                    bbox[0] = round(prev["bbox"][2] + 0.002, 4)
                else:
                    bbox[0] = round(min(x["bbox"][0] for x in rows), 4)
        out.append({"from": start, "row": r["row"], "solo": r["solo"],
                    "hyphen": r["text"].rstrip().endswith("-"), "bbox": bbox})
    return out


def _rows_hold(rows, text):
    """Whether the measured rows print the words of `text` (physics guard for `_line_geom`).

    Inline maths is missing from the layer's rows (`T = t/n` prints its fraction on lines of its
    own), so A2's sentence holds words the rows do not: its line offsets slid and PHY11L ch01
    p005's two-line `or 2.0000 as required. Similarly, in T = t/n, n is an exact number.` was set
    as one line running across both columns. Such a piece flows in its box instead."""
    have = set(re.findall(r"[A-Za-z]{2,}", " ".join(str(r.get("text") or "") for r in rows or [])))
    want = re.findall(r"[A-Za-z]{2,}", text or "")
    return not want or sum(w in have for w in want) >= 0.97 * len(want)


def _drop_display_lead_twins(nodes):
    """Drop a prose line that the display under it already opens with (Chemistry).

    A2 reads `Number of moles of N2` and `1 mol NH3 (g) = 17.0 g NH3 (g)` as prose, and A2S's
    LaTeX for the display under each starts with those same words -- so every such line printed
    twice, once flat and once typeset (CHE11L-ch01 p022, 2026-11-06). A prose node whose every
    token opens, in order, the next node's display on the same page is that display's first row:
    the display keeps it, the flat copy goes. Returns the count dropped."""
    sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉⁻", "01234567890123456789-")
    tok = lambda t: re.findall(r"[A-Za-z]+|\d+", (t or "").translate(sup))
    n_drop = 0

    def rec(lst):
        nonlocal n_drop
        keep = []
        for k, n in enumerate(lst):
            if n.get("children"):
                rec(n["children"])
            nxt = lst[k + 1] if k + 1 < len(lst) else None
            if (n.get("kind") == "para" and not n.get("latex") and nxt is not None
                    and nxt.get("latex") and nxt.get("page_file") == n.get("page_file")):
                a, b = tok(n.get("body")), tok(nxt.get("body"))
                if len(a) >= 3 and b[:len(a)] == a:
                    n_drop += 1
                    continue
            keep.append(n)
        lst[:] = keep
    rec(nodes)
    return n_drop


def _titles_from_a2(doc):
    """A heading's WORD BREAKS from its page read when the text layer lost them (CHE).

    CHE11L-ch03 p009 tracks `AND TYPES OF ELEMENTS:` out with a space after every letter
    (`A N D T Y P E S O F E L E M E N T S :`), so word gaps and letter gaps are the same single
    space and `_despace` closed it up as `ANDTYPESOFELEMENTS`. The A2 read of the page has
    `3.6 ELECTRONIC CONFIGURATIONS AND TYPES OF ELEMENTS: S-, P-, D-, F- BLOCKS`. Taken only
    when the two hold exactly the same letters and digits in the same order (case aside), so
    nothing but spacing can change; the title's case and marks are kept."""
    chapter = f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}"
    steps = os.path.join(ROOT, "steps")
    cache, fixed = {}, 0

    def key(t):
        return re.sub(r"[^0-9a-z]", "", (t or "").lower())

    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") not in ("section", "summary", "exercises") or not n.get("title"):
            continue
        t = n["title"]
        pf = n.get("page_file")
        if not pf or not re.search(r"[A-Za-z]{14,}", t):
            continue                                    # no fused run: nothing to restore
        if pf not in cache:
            try:
                path = join_agent_text.best_a2_path(chapter, int(pf), steps)
                cache[pf] = (join_agent_text.load_a2(path).get("blocks") or []
                             ) if path else []
            except (TypeError, ValueError, OSError):
                cache[pf] = []
            # A heading A2 deferred (`needs_special`) is read by A2S: CHE11L-ch03 p009's `3.6
            # ELECTRONIC CONFIGURATIONS AND TYPES OF ELEMENTS: ...` is only in its b7 output.
            try:
                import glob
                for sp_path in sorted(glob.glob(os.path.join(
                        steps, "A2S", "out", f"{chapter}-p{int(pf):03d}-b*.json"))):
                    sp_txt = (json.load(open(sp_path, encoding="utf-8")) or {}).get("text")
                    if isinstance(sp_txt, str) and sp_txt.strip():
                        cache[pf].append({"text": sp_txt})
            except (TypeError, ValueError, OSError):
                pass
        want = key(t)
        for b in cache[pf]:
            txt = re.sub(r"\s+", " ", b.get("text") or "").strip()
            if n.get("number"):
                txt = re.sub(r"^" + re.escape(n["number"]) + r"\s+", "", txt)
            if (not txt or key(txt) != want or txt.count(" ") <= t.count(" ")
                    or txt.replace(" ", "").lower() != t.replace(" ", "").lower()):
                continue                    # same characters exactly, only spacing may differ
            # spacing from the read, letters (and their case) from the title
            out, j = [], 0
            for ch in txt:
                if ch == " ":
                    if out and out[-1] != " ":
                        out.append(" ")
                    continue
                while j < len(t) and t[j] == " ":
                    j += 1
                out.append(t[j] if j < len(t) else ch)
                j += 1
            new = "".join(out).strip()
            if key(new) != want or new == t:
                continue
            if n.get("title_marks"):
                n["title_marks"] = _remap_marks(n["title_marks"], _offset_map(t, new))
            n["title"] = new
            fixed += 1
            break
    return fixed


def _reanchor_page_breaks(doc):
    """Put a paragraph's page break back where the next page's text begins (Chemistry).

    The stitch records the break as a character offset, and later text passes (dehyphenation,
    notation fixes) shift the body under it: CHE11L-ch01's `... the first question` / `you would
    ask is:` broke five letters late, so `you w` printed at the foot of p018 and p019 opened on
    `ould ask is:` (2026-11-06). The next page's A2 read opens with those words; the break is
    moved to them when they are found within 60 characters of it. Returns the count moved."""
    chapter = f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}"
    steps = os.path.join(ROOT, "steps")
    moved = 0
    # A BREAK NEVER FALLS INSIDE A WORD. Offsets set before a text pass closes a space are a
    # letter off: p021's column break printed `... it is i` / `mportant to understand`. A break
    # between two letters moves to the nearer word start (at most four letters away).
    for n in _walk_nodes(doc["tree"]):
        body = n.get("body") or ""
        rngs = n.get("char_ranges") or []
        for a_, b_ in zip(rngs, rngs[1:]):
            k = a_.get("to")
            if not isinstance(k, int) or not (0 < k < len(body)):
                continue
            if not (body[k - 1].isalnum() and body[k].isalnum()):
                continue
            left = body.rfind(" ", max(0, k - 5), k)
            right = body.find(" ", k, k + 5)
            cands = [x + 1 for x in (left, right) if x >= 0]
            if cands:
                kk = min(cands, key=lambda x: abs(x - k))
                a_["to"], b_["from"] = kk, kk
                n.pop("frag_line_geom", None)
                moved += 1

    def norm_map(t):
        keep = [(k, ch.lower()) for k, ch in enumerate(t) if ch.isalnum()]
        return "".join(c for _, c in keep), [k for k, _ in keep]
    for n in _walk_nodes(doc["tree"]):
        rngs = n.get("char_ranges") or []
        body = n.get("body") or ""
        if len(rngs) != 2 or not body:
            continue
        pf = rngs[1].get("page_file")
        try:
            path = join_agent_text.best_a2_path(chapter, int(pf), steps)
            a2 = join_agent_text.load_a2(path) if path else None
        except (TypeError, ValueError, OSError):
            a2 = None
        if not a2 or not a2.get("first_block_continues_from_previous") or not a2.get("blocks"):
            continue
        head, _ = norm_map((a2["blocks"][0].get("text") or "")[:60])
        head = head[:18]
        flat, idx = norm_map(body)
        if len(head) < 8:
            continue
        cut = rngs[0]["to"]
        hits = [m.start() for m in re.finditer(re.escape(head), flat)]
        hits = [idx[h] for h in hits if abs(idx[h] - cut) <= 60]
        if not hits:
            continue
        at = min(hits, key=lambda h: abs(h - cut))
        if at != cut:
            rngs[0]["to"] = at
            rngs[1]["from"] = at
            n.pop("frag_line_geom", None)
            moved += 1
    return moved


def _apply_line_geom(tree, physics=False):
    """Turn each node's measured `_print_rows` into `line_geom` against its FINAL body.

    Run after every pass that edits text (`_clean_text` adds a sentence space, `_despace`
    closes tracking), because the offsets index the body as it will be written. Prose printed
    on one page only: a paragraph stitched across a page break carries its first page's lines.
    """
    global _GREEK_FOLD
    if physics:
        from lib.symbol_font import _SYMBOL
        _GREEK_FOLD = {g: k.lower() for k, g in _SYMBOL.items() if k.isalpha()}
        _GREEK_FOLD.update({"ϵ": "e", "ϕ": "f", "∆": "d", "Ω": "w", "µ": "m"})
    else:
        _GREEK_FOLD = {}
    for n in _walk_nodes(tree):
        # A caption's lines, against the FINAL caption (`_line_geom` refuses a caption that
        # has since grown -- a folded `(a) ...` line -- so a wrong line is never placed).
        crows = n.pop("_caption_rows", None)
        if crows and n.get("caption") and n.get("caption_box"):
            cg = _line_geom(crows, n["caption"])
            if cg:
                n["caption_line_geom"] = cg
        rows = n.pop("_print_rows", None)
        if (rows and n.get("kind") in ("para", "box", "list") and len(n.get("boxes") or []) == 1
                and not n.get("char_ranges")):
            geom = _line_geom(rows, n.get("body") or "")
            if geom and physics and not _rows_hold(rows, n.get("body") or ""):
                geom = None
            # A STACKED FRACTION printed in the line is two or three thin rows in the layer;
            # A2N writes it on one line (`= (3/(4πε₀))(Qq/l²) along AO`, p013), and cut across
            # those rows the sentence came out scrambled. Such a block flows in its box.
            if geom and physics and re.search(r"\)\(|/\(|√\(", n.get("body") or ""):
                geom = None
            # A DISPLAY'S LINE CAUGHT IN THE PARAGRAPH'S ROWS. PHY12L ch01 p031's `... at the
            # left face is` block carried `EL = ax1/2 = aa1/2` as its last row; that row's
            # letters are not in A2's sentence, so no line matched and the paragraph flowed --
            # a line longer than the book, onto the formula. Rows holding `=` and at most two
            # words, at either end, are the display's; the rest are matched without them.
            if not geom and physics and len(rows) > 1:
                def mathy(r):
                    t = str(r.get("text") or "")
                    return "=" in t and len(re.findall(r"\b[A-Za-z]{3,}\b", t)) <= 2
                rr = list(rows)
                while rr and mathy(rr[-1]):
                    rr.pop()
                while rr and mathy(rr[0]):
                    rr.pop(0)
                if rr and len(rr) < len(rows):
                    g2 = _line_geom(rr, n.get("body") or "")
                    if g2 and _rows_hold(rr, n.get("body") or ""):
                        geom = g2
            # ...and a paragraph wrapped round a figure keeps its rows' boxes whatever happens
            # to its letters (`_share_geom`); flowed, it runs over the figure and its caption
            if (not geom and physics and _wrapped(rows)
                    and not re.search(r"\)\(|/\(|√\(", n.get("body") or "")):
                geom = _share_geom(rows, n.get("body") or "")
            if geom:
                n["line_geom"] = geom
        # A PARAGRAPH ACROSS A PAGE BREAK, placed line by line on BOTH pages. Only its first
        # page used to be measured; the continuation was reflowed in the substitute font and
        # on BIO11L ch02 p012 wrapped one line longer than the book, over the next paragraph.
        # `frag_line_geom[i]` indexes the slice `body[char_ranges[i]]`, as the render cuts it.
        frows = n.pop("_frag_rows", None)
        rngs = n.get("char_ranges") or []
        if frows and len(frows) == len(rngs) == len(n.get("boxes") or []):
            body = n.get("body") or ""
            fg = [(_line_geom(fr, body[r["from"]:min(r["to"], len(body))])
                   if fr and (not physics or _rows_hold(fr, body[r["from"]:min(r["to"], len(body))]))
                   else None)
                  for fr, r in zip(frows, rngs)]
            if physics:
                # rows whose boxes differ in width (a column narrowed by a figure) must be placed
                # even when their letters no longer match the corrected text
                for k, (fr, r) in enumerate(zip(frows, rngs)):
                    if fg[k] is None and fr and _wrapped(fr):
                        fg[k] = _share_geom(fr, body[r["from"]:min(r["to"], len(body))])
            # A FRAGMENT OF ONE PRINTED LINE is that line, at its measured box. `the following
            # key events:` opens BIO11L ch10 p124; with no geometry (one row is not enough for
            # `_line_geom`) it was flowed justified in its short box, wrapped to two lines and
            # printed over the bullet below.
            # (`_print_rows` keeps no rows for a one-line block, so the line is its box: a box one
            # line deep holding a short piece of text.)
            for k, r in enumerate(rngs):
                bx = (n["boxes"][k] or {}).get("bbox")
                if (fg[k] is None and bx and 0 < r["to"] - r["from"] <= 90
                        and bx[3] - bx[1] < 0.025):
                    fg[k] = [{"from": 0, "row": 0, "solo": True, "hyphen": False,
                              "bbox": list(bx)}]
            if any(fg):
                n["frag_line_geom"] = fg


_BULLET_ONLY = re.compile(r"[\s•●▪■◦]+")


def _typography(el, body):
    """The ink, face and size the book printed this block in, and where its lines break.

    All three are measured per run by the text layer and were dropped here, so the exact
    renderer guessed them from the block's KIND: every title came out blue and every block in
    Bookman. Measured on BIO11L ch01 p001, the unit opener prints `Unit 1` in AvantGarde-Book
    40pt and `DIVERSITY IN THE LIVING WORLD` in AvantGarde-Book 16pt, both in near-black
    #231f20 -- the guess made them blue serif, and at the box-fitted size `Unit 1` wrapped and
    printed its `1` on top of the subtitle. The most-printed value wins (by characters).

    `line_starts` -- where each printed line begins in `body` -- is recorded for SHORT blocks
    (titles, headings, captions, rail entries), so a renderer breaks them where the book does:
    the opener rail prints `Chapter 1` / `The Living World` on two lines, and run together and
    justified it spread across the rail. Long paragraphs are left to flow inside their measured
    box. A line start that cannot be found in the body records nothing rather than a guess.
    """
    fonts, inks, sizes = collections.Counter(), collections.Counter(), collections.Counter()
    emph = collections.Counter()
    for r in el.get("runs") or []:
        n = len((r.get("t") or "").strip())
        if not n:
            continue
        # A BULLET IS NOT THE BLOCK'S TYPE. BIO11L ch12 p161 prints its `•` markers in Bookman
        # 14pt beside 10.5pt items; when the bullet column was the measured run, the whole list
        # rendered at 14pt and its lines piled onto each other.
        if not _BULLET_ONLY.sub("", r.get("t") or ""):
            continue
        # THE BLOCK'S FACE IS ITS UNEMPHASISED TEXT'S. Bold and italic are carried by `marks`;
        # counting them here made `Examples: Pleurobrachia and Ctenoplana.` an italic block
        # (23 italic characters to 15 plain) and the renderer set the whole line italic. A
        # block with no plain text at all (a bold heading) falls back to its emphasised face.
        if r.get("font"):
            (emph if any(r.get(k) for k in ("b", "i", "sc", "script")) else fonts)[r["font"]] += n
        if r.get("color"):
            inks[r["color"]] += n
        if r.get("size"):
            sizes[round(float(r["size"]), 1)] += n
    out = {}
    if inks:
        out["ink"] = inks.most_common(1)[0][0]
    if fonts or emph:
        out["print_font"] = (fonts or emph).most_common(1)[0][0]
    # FAKE BOLD. NCERT thickens `4.2.11.1 Class -- Cyclostomata` by drawing its LightItalic text
    # five times over (`_drop_overprint` flags the kept copy bold). The face name says Light,
    # the page prints bold; with only the name, the render set every such heading light grey.
    bold = sum(len((r.get("t") or "").strip()) for r in el.get("runs") or [] if r.get("b"))
    total = sum(len((r.get("t") or "").strip()) for r in el.get("runs") or [])
    if (total and bold == total and out.get("print_font")
            and not re.search(r"Demi|Bold|Heavy|Black", out["print_font"])):
        out["print_bold"] = True
    if sizes:
        out["print_size_pt"] = sizes.most_common(1)[0][0]
    # THE FIRST-LINE INDENT, where the book set one: NCERT indents every paragraph but the first
    # after a heading (measured 18.5pt on BIO11L ch01 p004). The first line starting right of
    # every other line of the block is the indent; nothing is inferred for a one-line block.
    lb = sorted(el.get("line_boxes_pt") or [], key=lambda ln: ln["bbox_pt"][3])
    if len(lb) >= 2:
        indent = lb[0]["bbox_pt"][0] - min(ln["bbox_pt"][0] for ln in lb[1:])
        if 4.0 <= indent <= 40.0:
            out["first_indent_pt"] = round(indent, 1)
    rows = _printed_lines(el)
    if 2 <= len(rows) <= 4 and len(body) <= 200:
        # Matched on LETTERS ONLY, ignoring case and spacing: a small-caps title reaches the
        # text layer as `B IOLOGICAL  C LASSIFICATION` (the capital and the small capitals are
        # separate runs), which a plain substring search never finds in `Biological
        # Classification` -- so chapters 2 and 3 got no breaks and their titles wrapped over
        # the opening paragraph.
        letters = [(i, ch.lower()) for i, ch in enumerate(body) if ch.isalnum()]
        flat = "".join(ch for _i, ch in letters)
        starts, cursor = [], 0
        for text in rows[1:]:
            probe = "".join(ch.lower() for ch in text if ch.isalnum())[:10]
            at = flat.find(probe, cursor + 1) if probe else -1
            if at < 0:
                starts = []
                break
            # An opening bracket or quote glued to the line's first word starts the line with it:
            # matching on letters put the break after `(`, and `6.2.5 Dorsiventral (` /
            # `Dicotyledonous) Leaf` printed where the book sets `Dorsiventral` /
            # `(Dicotyledonous) Leaf` (BIO11L ch06 p076).
            s = letters[at][0]
            while s > 0 and body[s - 1] in "([{‘“\"'":
                s -= 1
            starts.append(s)
            cursor = at
        if starts:
            out["line_starts"] = starts
    return out


def _caps_topics(book_base):
    for bid in (book_base, book_base + "L"):
        try:
            return bool(getattr(design_lib.design_for(bid), "caps_topic_headings", False))
        except (KeyError, ValueError, TypeError):
            continue
    return False


def build_tree(blocks, book_base, chapter_num):
    """Nest the flat block list under its numbered headings."""
    root = []
    # stack[d] = the children list to append to at heading depth d
    stack = {0: root}
    sections = {}          # depth -> the open section node

    pending_figures = []
    _last_el = None

    for b in blocks:
        el = b["el"]
        _prev_el, _last_el = _last_el, el
        # `EXERCISES` AT TITLE SIZE IS STILL THE EXERCISES HEADING. Class 12 sets it in 30pt
        # orange AvantGarde, the chapter title's face, so it is classified `chapter_title` --
        # and BIO12L ch01 and ch02 then had no Exercises section at all: the heading sat
        # inside the last section (or the Summary), and no question was ever split out of the
        # 21 exercises under it. Only once a section has opened, so the opener's own
        # titles are never taken.
        as_heading = (el["role"] == "section_heading"
                      or (el["role"] == "chapter_title" and sections
                          and (ct.classify_heading(el.get("text") or "") or (1,))[0] is None))
        # CHE12: INSIDE EXERCISES A NUMBERED LINE IS A QUESTION. ch08's questions run 8.1-8.20
        # through its own section numbers: `8.10\nAn organic compound ...` (bold number, own
        # line) opened a section `8.10` and took 8.10-8.20 out of the Exercises (CHE12L-ch08).
        if (as_heading and book_base == "CHE12"
                and (sections.get(0) or {}).get("kind") == "exercises"
                and re.match(r"\s*%d\.\d{1,2}\s" % chapter_num, el.get("text") or "")):
            as_heading = False
            el = dict(el, role="paragraph")
            b = dict(b, el=el)
        # ...and a panel label A2 called a heading (`Solution` in Example 8.5, `Example 9.5`)
        # is the run-in label, not a section (CHE12L-ch08, ch09)
        if (as_heading and book_base == "CHE12" and re.fullmatch(
                r"\s*(Solution|Example\s+\d+\.\d+|Intext\s+Questions?)\s*", el.get("text") or "")):
            as_heading = False
            el = dict(el, role="paragraph", box_label=re.sub(r"\s+", " ", el["text"]).strip())
            b = dict(b, el=el)
        if as_heading:
            info = ct.classify_heading(el.get("text") or "")
            # CHE12 sets its numbered margin heads on several lines (`4.3.2 Variation in` /
            # `Atomic and` / ...): `_SECTION_RE` stops at the first line break, so 20 numbered
            # subsections of ch04 came out unnumbered, nested under the one before (CHE12L)
            # ...and so does the old CHE11 book: `11.2 IMPORTANT TRENDS AND` / `ANOMALOUS
            # PROPERTIES OF` / `BORON` nested under (iii) as an unnumbered heading (CHE11O ch01
            # 1.10, ch07 7.1/7.7/7.13, ch11 11.2/11.6, ch14 14.6 -- 2026-11-18)
            if not info and book_base in ("CHE12", "CHE11"):
                info = ct.classify_heading(re.sub(r"\s+", " ", el.get("text") or ""))
            # CHE11O ch01 prints `1.2.2. Classification of Matter` -- a stray stop after the
            # number -- so it was no numbered heading and 1.2.2 nested inside 1.2.1. Its depth
            # comes from the number without the stop; the number keeps the stop as printed.
            if not info and book_base == "CHE11":
                _m = re.match(r"\s*(\d+(?:\.\d+)+)\.\s+(\S.*)", re.sub(
                    r"\s+", " ", el.get("text") or ""))
                _i = ct.classify_heading(f"{_m.group(1)} {_m.group(2)}") if _m else None
                if _i and _i[0]:
                    info = (_m.group(1) + ".", _i[1], _i[2])
            if (not info and book_base == "CHE12" and re.sub(
                    r"[^a-z]", "", (el.get("text") or "").lower()) in _ANSWERS_HEADS):
                info = (None, re.sub(r"\s+", " ", el.get("text") or "").strip(), 0)
            # A FORMULA LINE IS NO SECTION: the layer line `1.4 × M ×2(V V- 1/2) = M` of the
            # Kjeldahl formula (CHE11O ch12 p033) and `0.4813 g BaSO4 contains 32 × 0.4813 g
            # sulphur` (CHE11L ch08) opened sections `1.4` / `0.4813`, and the text after them
            # nested inside. A chemistry section's number starts with its chapter's own number
            # and its title with a letter; anything else is set as an ordinary paragraph.
            if (info and info[0] and book_base in ("CHE11", "CHE12")
                    and (info[0].split(".")[0] != str(chapter_num)
                         or not re.match(r"[A-Za-z(“‘'\"]", info[1] or ""))):
                # ...and when every letter and digit of that line is already in the element just
                # before it, it is the layer's broken copy of that equation's second line
                # (`= 1.4 × M × 2(V–V1/2)/m`, read whole by A2 one block up): printed once in the
                # book, so it is dropped instead of set again as a garbled paragraph.
                _ch = lambda s: collections.Counter(re.sub(r"[^a-z0-9]", "", (s or "").lower()))  # noqa: E731
                _line = _ch(el.get("text"))
                if _line and _prev_el is not None and not (_line - _ch(_prev_el.get("text"))):
                    continue
                info = None
                el = dict(el, role="paragraph")
                b = dict(b, el=el)
            if info:
                number, title, depth = info
                # CHE12: ONE HEADING READ TWICE. `4.3.5 Trends in the M` (the layer, cut at the
                # superscript) and `4.3.5 Trends in the M2+/M Standard Electrode Potentials`
                # (A2) both opened a section (CHE12L-ch04). The second, while the first is still
                # empty, is its title.
                _open = sections.get(depth)
                if (book_base == "CHE12" and number and _open is not None
                        and _open.get("number") == number and not _open.get("children")):
                    if len(title) > len(_open.get("title") or ""):
                        _open["title"] = title
                    continue
                parent = stack.get(depth, root)
                kind = "section"
                # (Devanagari kept, for the Hindi `सारांश` / `अभ्यास`; a Latin key is unchanged)
                low = re.sub(r"[^a-zऀ-ॿ]", "", title.lower())
                if low in ct._UNNUMBERED:
                    kind = ct._UNNUMBERED[low]
                    depth = 0
                    parent = root
                # CHE12 closes each chapter with `Answers to Some Intext Questions` after the
                # Exercises: nested under them, its answers were split as questions 2.5, 2.6,
                # 2.9 ... (CHE12L-ch02). It is a section of its own at the top.
                elif book_base == "CHE12" and low in _ANSWERS_HEADS:
                    depth = 0
                    parent = root
                node = {"kind": kind, "children": []}
                if number:
                    node["number"] = number
                node["title"] = title
                # A TOPIC HEADING IN THE CAPITALS THE BOOK PRINTS. CHE11 sets `1.2 NATURE OF
                # MATTER`, `SUMMARY`, `EXERCISES` with InDesign's All Caps, which the text layer
                # does not carry (`Nature of Matter`); `1.2.1 States of Matter` stays as set.
                # Only for a book whose design says so (CHE11L-ch01, 2026-11-06).
                if (_caps_topics(book_base)
                        and ((number and number.count(".") == 1) or kind in ("summary", "exercises"))):
                    node["title"] = title.upper()
                # THE TITLE'S OWN ITALIC. `5.8.1 The Lac operon` sets `Lac` italic inside the bold
                # heading (BIO12L ch05 p100); the title carried no marks, so it printed upright
                # in every output. Bold is the heading's face, so only italic is kept.
                _tb, _tm = ct.runs_to_body_marks(el.get("runs") or [])
                _at = _tb.find(title) if title else -1
                if _at >= 0:
                    _ti = [{"from": m["from"] - _at, "to": m["to"] - _at, "i": True}
                           for m in _tm if m.get("i") and m["from"] >= _at
                           and m["to"] <= _at + len(title)]
                    # A HINDI HEADING IS SET IN SEVERAL SPANS (Chanakya words, a Bookman `ABO`)
                    # and the spaces between them carry no style, so `15.1.3.1 ABO समूह`, wholly
                    # bold italic, covered 7 of its 8 characters and was marked word by word.
                    # Its coverage is counted over the letters (BIO11H-ch15); a Latin title is
                    # measured as before.
                    _len = (len(re.sub(r"\s", "", title)) if _DEVA.search(title) else len(title))
                    _cov = sum(m["to"] - m["from"] - (len(re.findall(r"\s", title[m["from"]:m["to"]]))
                                                      if _DEVA.search(title) else 0) for m in _ti)
                    if _ti and _cov < 0.9 * _len:
                        node["title_marks"] = _ti
                # The book sets this heading in SMALL CAPS (`1.1 Diversity in the Living World`,
                # `Summary`). The title carries no marks, so the face is said here -- without it
                # the render set the true-case title in ordinary capitals and lower case.
                _sc = sum(len((r.get("t") or "").strip()) for r in el.get("runs") or []
                          if r.get("sc"))
                if _sc and _sc >= 0.5 * len(re.sub(r"\s", "", title)):
                    node["small_caps"] = True
                # The title is normalised (`Exercises`); Class 12 prints `EXERCISES` and
                # `SUMMARY` in plain capitals, not small caps. What it printed is kept for
                # the page render.
                _printed = re.sub(r"\s+", " ", el.get("text") or "").strip()
                if (not number and not node.get("small_caps") and _printed
                        and _printed != title):
                    # (All Caps books print it in capitals whatever case the layer holds:
                    # CHE11's layer reads `exerciseS`.)
                    node["printed_title"] = _printed.upper() if _caps_topics(book_base) else _printed
                node["boxes"] = [{"page": b["page"], "page_file": b.get("page_file"),
                                  "src": el.get("layout_source")
                                         or ("agent" if el.get("from_a2l") else "measured"),
                                  "bbox": [round(v, 4)
                                           for v in (el.get("bbox_sheet") or el["bbox"])]}]
                # A SECTION HEADING IS ON A PAGE TOO. Section nodes are built here rather
                # than through `node_from`, so they were the one kind that never received a
                # `page_file` -- and on a chapter whose pages print no folio (every textless
                # scan) that left them with no page key at all. The renderer buckets by page,
                # so all 13 headings of Class 12 ch01 fell into one bucket and the chapter
                # rendered as a single sheet with every section piled on top of the next.
                node["pages"] = [b["page"]] if b["page"] is not None else []
                node["page_file"] = b.get("page_file")
                node["source"] = ("page_image" if b.get("source") in ("a2-agent", "a2s-agent")
                                  else "text_layer")
                node["qa"] = "auto"
                if el.get("line_count"):
                    node["line_count"] = el["line_count"]
                node.update(_typography(el, " ".join(x for x in (number, title) if x)))
                parent.append(node)
                sections[depth] = node
                stack[depth + 1] = node["children"]
                for d in list(stack):
                    if d > depth + 1:
                        del stack[d]
                continue
        target = stack[max(stack)] if stack else root
        # the deepest OPEN container
        depth = max(d for d in stack)
        target = stack[depth]
        node = node_from(b, book_base, chapter_num, f"tmp{len(target)}")
        if node["kind"] in ("figure", "table"):
            pending_figures.append((node, target))
        target.append(node)

    _move_figures_to_first_mention(root)
    _assign_paths(root, book_base, chapter_num)
    return root



def _walk_nodes(nodes):
    for n in nodes:
        yield n
        if n.get("children"):
            yield from _walk_nodes(n["children"])


def _tagged(unit_nodes, tree):
    """One tree over the whole file, every node saying which part of the book it belongs to.

    Tagged HERE rather than where the nodes are built because the figure/caption merge and the
    section-promotion passes create nodes after the build: tagging earlier left 5 of 87 nodes
    with no `belongs` at all, and an untagged node is one the export cannot route.
    """
    _walk(unit_nodes, lambda n, _p: n.update(belongs="unit"))
    _walk(tree, lambda n, _p: n.update(belongs=n.get("belongs") or "chapter"))
    return unit_nodes + tree


def _walk(nodes, fn, parents=()):
    for n in nodes:
        fn(n, parents)
        if n.get("children"):
            _walk(n["children"], fn, parents + (n,))


# Split on the AGENT'S OWN line breaks first -- it put each question on its own line, so no
# guessing is needed. The sentence-boundary form below is the fallback for a block that
# reached us already flattened.
_Q_LINE = re.compile(r"(?:^|\n)\s*(\d{1,2})\.\s+")
# HINDI: a question ends on the danda `।` (or `?`) and the next one opens on a Devanagari
# letter, which is never `[A-Z(]` -- a flattened Hindi block of two questions (too few for the
# sequential scan below) found no number at all and was left whole for the agent. The danda and
# the Devanagari range never occur in Latin text, so every other book splits as before.
_Q_SPLIT = re.compile(r"(?:(?<=^)|(?<=[.?!।]\s))\s*(\d{1,2})\.\s+(?=[A-Z(ऀ-ॿ])")


_TYPO_KEYS = ("ink", "print_font", "print_size_pt", "line_pitch_pt", "print_lines")


def _typography_of(n):
    """The measured type of the block a question was cut from. A question built as a new node
    lost it, fell back to the stylesheet's 10.5pt at 1.27 leading, and the exercises then ran
    taller than the book and over the imprint at the foot of BIO11L ch01 p009."""
    return {k: n[k] for k in _TYPO_KEYS if n.get(k) is not None}


def _question_text(it):
    """(body, marks, parts) of a list item that opens `N. `, with the number cut off.

    THE MARKS MOVE WITH THE TEXT. Cutting `5. ` off the front shifted the body three characters
    left and left the marks where they were, so BIO11L ch01's question 5 carried an italic mark
    three characters late and running past the end of its body -- and `body_md` was built from
    the plain text, so it printed no italics at all.

    THE BOOK'S OWN SUB-LINES ARE PARTS. Question 5 prints `Mangifera Indica` and `Mangifera
    indica` on lines of their own, each wholly italic -- two names to choose between, not the
    end of a sentence. A2 keeps each printed line, so trailing lines that are wholly emphasised
    become `parts`, the way question 7's (a)(b)(c) do.
    """
    lines = it.get("_lines") or [(it.get("body") or "", it.get("marks") or [])]
    lines = [(b, mk) for b, mk in lines if b.strip()]

    def whole(b, mk):
        s, e = len(b) - len(b.lstrip()), len(b.rstrip())
        return any(x["from"] <= s and x["to"] >= e and (x.get("i") or x.get("b")) for x in mk)

    parts = []
    while len(lines) > 1 and whole(*lines[-1]):
        b, mk = lines.pop()
        parts.insert(0, {"body": b.strip(), "marks": mk, "body_md": ct.to_body_md(b.strip(), mk)})
    if parts:
        body, marks = "", []
        for b, mk in lines:
            off = len(body) + (1 if body else 0)
            body = f"{body} {b}" if body else b
            marks += [dict(x, **{"from": x["from"] + off, "to": x["to"] + off}) for x in mk]
    else:
        body, marks = it.get("body") or "", it.get("marks") or []
    m = re.match(r"^\s*\d{1,2}\s*[.)]\s+", body)
    cut = m.end() if m else 0
    text = body[cut:].rstrip()
    marks = [dict(x, **{"from": max(0, x["from"] - cut), "to": min(len(text), x["to"] - cut)})
             for x in marks if x["to"] - cut > 0 and x["from"] - cut < len(text)]
    return text, [x for x in marks if x["to"] > x["from"]], parts


def _drop_item_lines(n, _p):
    for it in n.get("items") or []:
        it.pop("_lines", None)


def _split_exercise_questions(root, book_base, chapter_num):
    """Ten exercise questions are TEN nodes, not one paragraph.

    NCERT prints `Exercises` as a numbered list and the text layer returns the whole run as one
    block, so the chapter ended with a single 1,400-character paragraph reading
    `1. Why are living organisms classified? 2. Why are the classification systems changing
    every now and then? 3. ...` -- unquotable, unlinkable, and wrong: the schema gives each
    question its own node (`N#005.001` ... `N#005.010`) precisely so a PYQ can cite one.

    Split on a number followed by a full stop at a sentence boundary, which is what the book
    prints and what distinguishes `10.` starting a question from `1.7-1.8 million` inside one.
    """
    # The highest question number emitted so far in the Exercises section being walked, so a
    # later block that continues the run (6, 7, 8 ...) is recognised instead of rejected.
    _q_seen = [0]

    def rec(nodes, parents):
        for n in list(nodes):
            if n.get("children"):
                rec(n["children"], parents + (n,))
        if not parents or parents[-1].get("kind") != "exercises":
            return
        _q_seen[0] = 0
        out = []
        for n in nodes:
            body = n.get("body") or ""
            # PHYSICS NUMBERS ITS EXERCISES `1.1` ... `1.17` (chapter.question), one block each
            # (`extract_page_layout._split_numbered_exercises`). The question keeps the printed
            # number and everything the node measured; its marks move with the text.
            phys = re.match(r"^\s*(%d\.\d{1,2})\s+(.*\S)\s*$" % chapter_num, body, re.S)
            num_re = re.compile(r"^\s*(%d\.\d{1,2})\s+(.*\S)\s*$" % chapter_num, re.S)
            # CHEMISTRY: a run may OPEN with the end of the question before it -- `If mass of air
            # at sea level is 1034 g cm-2, calculate the pressure in pascal.`, 1.13's line after
            # its equation -- and then carry 1.14-1.18. Not opening with `C.k`, the run was never
            # split and five questions printed as one list (CHE11L-ch01 p026, 2026-11-06).
            chem_run = (book_base.startswith("CHE") and n["kind"] == "list" and n.get("items")
                        and any(num_re.match((it.get("body") or "").strip()) for it in n["items"]))
            # A QUESTION'S OWN LAST LINE after its display: `What mass of CaCO3 is required ...`
            # under 1.35's equation, `How many grams of HCl ...` under 1.36's, printed at the
            # question's hang. Left a paragraph, it was set at the column's edge (CHE11L-ch01
            # p028). A wordy, unnumbered paragraph on the question's page joins it; a display
            # (LaTeX) stays its own node. Chemistry only.
            if (book_base.startswith("CHE") and n["kind"] == "para" and not n.get("latex")
                    and out and out[-1].get("kind") == "question"
                    and n.get("page_file") == out[-1].get("page_file")
                    and not re.match(r"^\s*\d", body)
                    and len(re.findall(r"[A-Za-z]{3,}", body)) >= 4):
                pq = out[-1]
                off = len(pq.get("body") or "") + 1
                pq["body"] = (pq.get("body") or "") + "\n" + body.strip()
                pq["marks"] = list(pq.get("marks") or []) + [
                    dict(mk, **{"from": mk["from"] + off, "to": mk["to"] + off})
                    for mk in n.get("marks") or []]
                pq["body_md"] = ct.to_body_md(pq["body"], pq["marks"])
                pq["sentences"] = ct.split_sentences(pq["body"])
                pq["boxes"] = list(pq.get("boxes") or []) + list(n.get("boxes") or [])
                continue
            # A LIST OF SUB-PARTS UNDER ITS QUESTION is that question's parts: 1.28 prints
            # `(i) 1 g Au (s)` .. `(iv) 1 g of Cl2(g)` as a block of its own, which stayed a loose
            # list printed over the question (CHE11L-ch01 p028). Chemistry only.
            if (book_base.startswith("CHE") and n["kind"] == "list" and n.get("items")
                    and out and out[-1].get("kind") == "question"
                    and all(re.match(r"^\s*\((?:[a-z]|[ivx]{1,5})\)", (it.get("body") or ""))
                            for it in n["items"])):
                pq = out[-1]
                if not pq.get("parts"):
                    _split_parts(pq, None)
                own_b = (n.get("boxes") if len(n.get("boxes") or []) == len(n["items"]) else None)
                for k_it, it in enumerate(n["items"]):
                    part = {"body": (it.get("body") or "").strip(), "marks": it.get("marks") or []}
                    if n.get("page_file") != pq.get("page_file"):
                        part["page_file"] = n.get("page_file")
                        part["region"] = ((own_b[k_it] if own_b else (n.get("boxes") or [{}])[0])
                                          .get("bbox"))
                    pq.setdefault("parts", []).append(part)
                if n.get("page_file") == pq.get("page_file"):
                    pq["boxes"] = list(pq.get("boxes") or []) + list(n.get("boxes") or [])
                continue
            if (phys or chem_run) and n["kind"] == "list" and n.get("items"):
                # A run of exercises collapsed into one list (`collapse_lists`): a question at
                # every item that opens with `C.k`, its (a), (b) ... items joining it.
                own = (n.get("boxes") if len(n.get("boxes") or []) == len(n["items"]) else None)
                # ...or one box per QUESTION: each exercise was cut as its own block
                # (`_split_numbered_exercises`), so p011's 11 boxes are its 11 exercises.
                heads = [k for k, it in enumerate(n["items"])
                         if num_re.match((it.get("body") or "").strip())]
                per_q = (n.get("boxes") if not own and len(n.get("boxes") or []) == len(heads)
                         else None)
                # (a chemistry run that opens with the last line of the question before it has
                # one box more: that line's own, which goes with that question)
                lead_box, lead_boxes = None, []
                if (chem_run and not own and not per_q and heads and heads[0] > 0
                        and len(n.get("boxes") or []) == len(heads) + heads[0]):
                    # the leading unnumbered items (the last line of the question before, or its
                    # parts printed overleaf) take one box each, then one box per question
                    lead_boxes, per_q = n["boxes"][:heads[0]], n["boxes"][heads[0]:]
                    lead_box = lead_boxes[0]
                cur = None
                for k_it, it in enumerate(n["items"]):
                    raw_t = it.get("body") or ""
                    t = raw_t.strip()
                    lead_ws = len(raw_t) - len(raw_t.lstrip())
                    m = num_re.match(t)
                    # the item's marks (m², s⁻², italic α) move with its text
                    cut = m.start(2) if m else 0
                    it_marks = [dict(mk, **{"from": mk["from"] - lead_ws - cut,
                                            "to": mk["to"] - lead_ws - cut})
                                for mk in it.get("marks") or [] if mk["from"] - lead_ws >= cut]
                    prev_q = next((q for q in reversed(out) if q.get("kind") == "question"), None)
                    # A SUB-PART PRINTED OVERLEAF is a part on ITS page, as Biology sets them
                    # (BIO12L ch02 q1): 1.19's (iv)-(vi) print on p027 under p026's question.
                    if (chem_run and not m and cur is None and prev_q is not None
                            and n.get("page_file") and n.get("page_file") != prev_q.get("page_file")
                            and re.match(r"^\s*\((?:[a-z]|[ivx]{1,5})\)", t)):
                        if not prev_q.get("parts"):
                            _split_parts(prev_q, None)
                        here = (own[k_it] if own else
                                lead_boxes[k_it] if k_it < len(lead_boxes) else
                                lead_box or (n.get("boxes") or [{}])[0]) or {}
                        prev_q.setdefault("parts", []).append(
                            {"body": t, "marks": it_marks, "page_file": n.get("page_file"),
                             "region": here.get("bbox")})
                        continue
                    if not m and cur is None and chem_run and prev_q is not None:
                        cur = prev_q                  # the previous question's own last line
                        cur.pop("body_md", None)
                        cur.pop("sentences", None)
                        if lead_box:
                            # A QUESTION CONTINUED OVERLEAF prints each page's own characters in
                            # that page's box: 1.19's (iv)-(vi) print on p027, and set in p026's
                            # box they ran past its foot (CHE11L-ch01, 2026-11-06).
                            pf_a = (cur.get("boxes") or [{}])[0].get("page_file")
                            if (len(cur.get("boxes") or []) == 1 and lead_box.get("page_file")
                                    and lead_box.get("page_file") != pf_a):
                                cur["_xpage"] = (len(cur["body"]) + 1, pf_a, lead_box.get("page_file"))
                            cur["boxes"] = list(cur.get("boxes") or []) + [lead_box]
                    if not m and cur is not None:
                        off = len(cur["body"]) + 1
                        cur["marks"] += [dict(mk, **{"from": mk["from"] + off, "to": mk["to"] + off})
                                         for mk in it_marks]
                    if m or cur is None:
                        cur = {"kind": "question", "number": m.group(1) if m else None,
                               "body": m.group(2) if m else t,
                               "pages": n.get("pages"), "page_file": n.get("page_file"),
                               "boxes": ([own[k_it]] if own else
                                         [per_q[heads.index(k_it)]] if per_q and k_it in heads
                                         else n.get("boxes")),
                               "belongs": n.get("belongs"), "source": n.get("source"),
                               "qa": n.get("qa", "auto"), "marks": it_marks,
                               "id": ct.stable_id("question", book_base, chapter_num,
                                                  f"{n.get('path', 'x')}.{k_it}"),
                               **_typography_of(n)}
                        out.append(cur)
                    else:
                        cur["body"] = cur["body"] + "\n" + t
                        if own:
                            cur["boxes"] = cur["boxes"] + [own[k_it]]
                for q in out:
                    xp = q.pop("_xpage", None)
                    if xp and len(q.get("boxes") or []) == 2:
                        q["char_ranges"] = [{"page_file": xp[1], "from": 0, "to": xp[0] - 1},
                                            {"page_file": xp[2], "from": xp[0], "to": len(q["body"])}]
                for q in out:
                    if q.get("kind") == "question" and "body_md" not in q:
                        q["body_md"] = ct.to_body_md(q["body"], q["marks"])
                        q["sentences"] = ct.split_sentences(q["body"])
                continue
            if phys and n["kind"] in ("para", "box", "list"):
                at = phys.start(2)
                q = {k: v for k, v in n.items() if k not in ("items", "line_geom")}
                q.update(kind="question", number=phys.group(1), body=phys.group(2),
                         marks=[dict(mk, **{"from": mk["from"] - at, "to": mk["to"] - at})
                                for mk in n.get("marks") or [] if mk["from"] >= at],
                         id=ct.stable_id("question", book_base, chapter_num,
                                         f"{n.get('path', 'x')}.{phys.group(1)}"))
                q["body_md"] = ct.to_body_md(q["body"], q["marks"])
                q["sentences"] = ct.split_sentences(q["body"])
                out.append(q)
                continue
            # ONE BLOCK CAN BE EXACTLY ONE QUESTION.
            #
            # The text layer can return each exercise as its own block, and the paths below only
            # accept a block holding two or more. Measured on BIO11L ch03: questions 2, 3 and 4
            # arrived one per block and were each flagged NEEDS_AGENT_SPLIT, the count of
            # questions seen stayed at 0, and the block carrying 5-9 was then rejected for not
            # starting at 1 -- so five questions printed as one run-on paragraph. A block that
            # opens with the next expected number and holds no further number in sequence is
            # one whole question; its marks are re-based onto the question's own text.
            # The full stop may be missing on the NEXT expected number only: BIO12L ch05 prints
            # `1 Group the following ...`, and question 1 stayed a paragraph.
            one = (re.match(r"^\s*(\d{1,2})\.\s+(.*\S)\s*$", body, re.S)
                   or re.match(r"^\s*(%d)\s+([A-Z].*\S)\s*$" % (_q_seen[0] + 1), body, re.S))
            if (one and n["kind"] in ("para", "box", "list")
                    and int(one.group(1)) in (1, _q_seen[0] + 1)
                    and not re.search(r"(?<![\d.])%d\.\s+" % (int(one.group(1)) + 1),
                                      one.group(2))):
                num, text, at = one.group(1), one.group(2), one.start(2)
                marks = [dict(mk, **{"from": mk["from"] - at, "to": mk["to"] - at})
                         for mk in n.get("marks") or []
                         if mk["from"] >= at and mk["to"] <= at + len(text)]
                out.append({"kind": "question", "number": num, "body": text,
                            "body_md": ct.to_body_md(text, marks), "marks": marks,
                            "sentences": ct.split_sentences(text),
                            "pages": n.get("pages"), "boxes": n.get("boxes"),
                            "page_file": n.get("page_file"),
                            "id": ct.stable_id("question", book_base, chapter_num,
                                               f"{n.get('path','x')}.{num}"),
                            "belongs": n.get("belongs"),
                            "source": n.get("source"), "qa": n.get("qa", "auto"),
                            **_typography_of(n)})
                _q_seen[0] = int(num)
                continue
            # The run of questions can arrive typed as a `box` or a `list` as well as a
            # `para` -- what matters is that it is a block of text inside `Exercises`, not
            # which role the size-and-position heuristic happened to give it.
            # A NUMBERED LIST INSIDE EXERCISES *IS* THE QUESTIONS.
            # Its `body` is empty -- the text lives in `items` -- so the length guard below
            # rejected it before the items were ever looked at, and six of eleven exercises
            # stayed a bulleted list with no numbers. Each item that opens with "N." is one
            # question; items that do not are sub-parts of the question above them, which is
            # exactly how the book sets (a)(b)(c) under question 7 and (i)-(v) under 9.
            if n["kind"] == "list" and n.get("items"):
                made, last = [], None
                # Each item's OWN measured box when the list has one per item -- a question cut
                # from a list must be placed where it printed, not at the list's first box.
                own = (n.get("boxes") if len(n.get("boxes") or []) == len(n["items"]) else None)
                # HINDI: ONE BOX PER QUESTION. A2 reads each Hindi exercise as one `question`
                # block with its (i)-(v) / (क)(ख) rows inside, so the list has a box per
                # question, not per item: BIO11H-ch16 p012's 11 items (7, its five match rows,
                # 8-12) came with 6 boxes, and every question took all six. The numbered items
                # take the boxes in order when they are exactly as many. Devanagari lists only.
                q_heads = [k for k, it in enumerate(n["items"])
                           if re.match(r"^\d{1,2}\s*[.)]\s+", (it.get("body") or "").strip())]
                per_q = (n.get("boxes") if not own and q_heads
                         and len(n.get("boxes") or []) == len(q_heads)
                         and _DEVA.search(" ".join(it.get("body") or "" for it in n["items"]))
                         else None)
                for k_it, it in enumerate(n["items"]):
                    t = (it.get("body") or "").strip()
                    m = re.match(r"^(\d{1,2})\s*[.)]\s+(.*)$", t, re.S)
                    if m and (last is None or int(m.group(1)) == int(last["number"]) + 1):
                        q_body, q_marks, q_parts = _question_text(it)
                        last = {"kind": "question", "number": m.group(1),
                                "body": q_body, "body_md": ct.to_body_md(q_body, q_marks),
                                "marks": q_marks,
                                "sentences": ct.split_sentences(q_body),
                                "parts": q_parts,
                                "pages": n.get("pages"),
                                "boxes": ([own[k_it]] if own else
                                          [per_q[q_heads.index(k_it)]] if per_q
                                          else n.get("boxes")),
                                "page_file": n.get("page_file"),
                                "id": ct.stable_id("question", book_base, chapter_num,
                                                   f"{n.get('path','x')}.{m.group(1)}"),
                                "belongs": n.get("belongs"),
                                "source": n.get("source"), "qa": n.get("qa", "auto"),
                            **_typography_of(n)}
                        made.append(last)
                    elif last is not None and t:
                        last["parts"].append({"body": t, "marks": it.get("marks") or []})
                    # A LIST THAT OPENS ON A SUB-PART CONTINUES THE QUESTION BEFORE IT.
                    # BIO12L ch02's question 1 prints (a)-(e) on p039 and (f)-(k) on p040;
                    # the second page's list starts `(f)`, so with no question open yet its
                    # six parts became loose paragraphs and questions 2-21 were rejected.
                    elif (t and not made and out and out[-1].get("kind") == "question"
                          and re.match(r"^\s*\((?:[a-z]|[ivx]{1,5}|[कखगघङचछजझअबसदयरलवशषह])\)", t)):
                        # The question's own (a)-(e) may still sit in its body, waiting for
                        # `_split_parts` -- which skips a question that already has parts. Split
                        # them out first, so (f) follows (e) instead of (a)-(e) staying inline.
                        if not out[-1].get("parts"):
                            _split_parts(out[-1], None)
                        # The part printed on THIS list's page, not the question's: the render
                        # draws it there (p040's (f)-(k) under p039's question 1).
                        part = {"body": t, "marks": it.get("marks") or []}
                        if n.get("page_file") != out[-1].get("page_file"):
                            part["page_file"] = n.get("page_file")
                            part["region"] = ((own[k_it] if own else (n.get("boxes") or [{}])[0])
                                              .get("bbox"))
                        out[-1].setdefault("parts", []).append(part)
                    elif t:
                        made.append({**n, "kind": "para", "items": None, "body": t})
                # ONE question is enough when it continues the run: BIO11L ch03's exercise 11 is
                # the only numbered item left in its list once the match table above it is
                # recognised, and requiring two left it a bulleted list item.
                qs = [x for x in made if x.get("kind") == "question"]
                # ...but only a GENUINELY single question: one item holding `1. ...\n2. ...`
                # is a whole run still to be split below.
                if len(qs) >= 2 or (len(qs) == 1 and not re.search(
                        r"(?<![\d.])%d\.\s" % (int(qs[0]["number"]) + 1), qs[0]["body"])):
                    nums_l = [int(x["number"]) for x in made if x.get("kind") == "question"]
                    if nums_l[0] in (1, _q_seen[0] + 1):
                        out.extend(made)
                        _q_seen[0] = nums_l[-1]
                        continue
            if n["kind"] not in ("para", "box", "list") or len(body) < 80:
                out.append(n)
                continue
            if not body and n.get("items"):
                body = " ".join(i.get("body", "") for i in n["items"])
            parts = _Q_LINE.split(body)
            if len(parts) < 5:
                parts = _Q_SPLIT.split(body)
            # SCAN FOR THE NEXT EXPECTED NUMBER, rather than for "a number at a boundary".
            #
            # Both regexes above need a sentence boundary before the numeral, and three of
            # BIO11L ch01's ten exercises do not have one: question 6 follows "Mangifera
            # indica", 8 follows "(c) Species Genus Order Phylum", 10 follows "(v) Genus".
            # They were silently dropped, leaving the split [1,2,3,4,5,7,9] -- and because
            # that has gaps the whole block was then left unsplit, so the page rendered as one
            # run-on paragraph with no question numbers at all.
            #
            # Exercises are numbered 1..N consecutively, which is a far stronger constraint
            # than any boundary rule: look for "6." only once 5 has been found, and the
            # ambiguity disappears. "1.7-1.8 million" cannot match, because by then the scan
            # is looking for a different number entirely.
            # The scan starts at the NEXT EXPECTED number, not at 1, and runs EVERY time. BIO11L
            # ch03's 5-10 continue a run whose 1-4 arrived as blocks of their own; the boundary
            # split found 5, 6, 7, 8 and stopped, because "(vi) isogamy 9." has no full stop
            # before the numeral -- and 5-8 is contiguous, so it passed the gap check and 9 and
            # 10 were left inside question 8. A boundary split can be contiguous AND short; the
            # sequential scan cannot be fooled by a missing full stop, so the longer run wins.
            first = _q_seen[0] + 1
            found = (len(parts) - 1) // 2
            scan, pos, want_n = [], 0, first
            while True:
                m = re.compile(r"(?<![\d.])" + str(want_n) + r"\.\s+").search(body, pos)
                if not m:
                    break
                scan.append((want_n, m.start(), m.end()))
                pos, want_n = m.end(), want_n + 1
            if len(scan) >= 3 and len(scan) > found:
                rebuilt = [body[:scan[0][1]]]
                for i, (num_i, _st, en) in enumerate(scan):
                    nxt = scan[i + 1][1] if i + 1 < len(scan) else len(body)
                    rebuilt += [str(num_i), body[en:nxt].strip()]
                parts = rebuilt
            # A SPLIT THAT SKIPS A NUMBER IS A WRONG SPLIT. Measured on BIO11L ch01, the page
            # prints ten exercises and the regex found 1,2,3,4,5,7,9 -- because question 5
            # carries two italic sub-lines, 7 carries options (a)(b)(c) and 9 carries (i)-(v),
            # and no rule about digits and full stops can tell a question number from a
            # sub-part. Seven questions with three silently missing is worse than one
            # unsplit block: the block is obviously unfinished, the seven look complete.
            # So the split only stands when the numbers run 1..N with no gaps; otherwise the
            # block is left whole and flagged for the agent, whose brief now asks it to return
            # one block per question.
            nums = [int(parts[i]) for i in range(1, len(parts) - 1, 2)]
            # A RUN MAY CONTINUE AN EARLIER BLOCK. The guard below used to demand the numbers
            # start at 1, which is right for the first block of an Exercises section and wrong
            # for every later one: BIO11O ch01 prints questions 1-11, the agent returned 1-5
            # as their own blocks and 6-11 as one more, and that second block was rejected for
            # starting at 6. Six of eleven exercises then stayed inside a list node and lost
            # their numbers. What matters is that the run is CONTIGUOUS and continues where
            # the section left off, not that it begins at one.
            want = _q_seen[0] + 1
            if not nums or nums != list(range(nums[0], nums[0] + len(nums))) \
                    or nums[0] not in (1, want):
                n["needs_agent_split"] = True
                n["split_attempt"] = nums
                out.append(n)
                continue
            if len(parts) < 5:                      # fewer than two questions -- leave it
                out.append(n)
                continue
            lead = parts[0].strip()
            if lead:
                out.append({**n, "body": lead, "body_md": lead,
                            "sentences": ct.split_sentences(lead)})
            # A HINDI RUN KEEPS ITS MARKS. The layer's one-line run of all 14 exercises (BIO11H
            # ch15 p012) carries the bold `स्तंभ I स्तंभ II` header of exercise 3; split with
            # `marks: []` it lost its bold. Each question's marks are re-based onto its text,
            # found in order in the run. Devanagari only: English keeps what it was approved with.
            hi_marks = (n.get("marks") or (n["items"][0].get("marks") if len(n.get("items") or []) == 1
                                           and n["items"][0].get("body") == body else None)
                        if _DEVA.search(body) else None)
            hi_at = 0
            for i in range(1, len(parts) - 1, 2):
                num, text = parts[i], parts[i + 1].strip()
                if not text:
                    continue
                q_marks, q_md = [], text
                if hi_marks:
                    at = body.find(text, hi_at)
                    if at >= 0:
                        hi_at = at + len(text)
                        q_marks = [dict(mk, **{"from": mk["from"] - at, "to": mk["to"] - at})
                                   for mk in hi_marks
                                   if mk["from"] >= at and mk["to"] <= at + len(text)]
                        q_md = ct.to_body_md(text, q_marks) if q_marks else text
                out.append({"kind": "question", "number": num, "body": text,
                            "body_md": q_md, "marks": q_marks,
                            "sentences": ct.split_sentences(text),
                            "pages": n.get("pages"), "boxes": n.get("boxes"),
                            "page_file": n.get("page_file"),
                            "id": ct.stable_id("question", book_base, chapter_num,
                                               f"{n.get('path','x')}.{num}"),
                            "source": n.get("source"), "qa": n.get("qa", "auto"),
                            **_typography_of(n)})
                _q_seen[0] = int(num)
        nodes[:] = out

    rec(root, ())


_PART_LEAD = re.compile(r"^\s*\((?:[a-h]|i{1,3}|iv|v|vi{0,3}|ix|x|[कखगघङचछजझअबसदयरलवशषह])\)\s*")


def _mark_runin_parts(nn, _p):
    """`parts_runin` when the book runs a question's sub-parts on after its own words.

    PHY12L ch01 1.21 prints `... surface charge density of 80.0 µC/m². (a) Find the charge on
    the sphere. (b) What is ...` as one paragraph; split one per line it took twice the book's
    depth. The first part's label printed after other text on its line is the sign. Unmeasured
    books only (a measured book's questions keep their approved layout)."""
    lines = nn.get("print_lines")
    if nn.get("kind") != "question" or not nn.get("parts") or not lines:
        return
    head = re.sub(r"\s+", " ", nn["parts"][0].get("body") or "").strip()[:12]
    if not _PART_LEAD.match(head) or len(head) < 6:
        return
    for line in lines:
        ln = re.sub(r"\s+", " ", line or "").strip()
        at = ln.find(head)
        if at > 3:
            nn["parts_runin"] = True
            return
        if at == 0:
            return


def _mark_runin_from_pdf(doc):
    """`parts_runin` read off the page: within a question's own box, the line that carries its
    first part's label `(a)` has words before it. The printed lines travel with a block only
    when the block starts with its number, so 1.2, 1.19 and 1.23 (PHY12L ch01, one A2 block
    each with their neighbours) were missed by `_mark_runin_parts`."""
    import fitz
    src = doc.get("source_pdf") or ""
    path = src if os.path.isabs(src) else os.path.join(ROOT, src)
    if not os.path.exists(path):
        return
    pdf = fitz.open(path)

    def visit(nn, _p):
        if nn.get("kind") != "question" or not nn.get("parts"):
            return
        m = _PART_LEAD.match(nn["parts"][0].get("body") or "")
        b0 = (nn.get("boxes") or [{}])[0]
        pf, bb = b0.get("page_file"), b0.get("bbox")
        if not m or not bb or not str(pf or "").isdigit() or int(pf) > pdf.page_count:
            return
        label = m.group(0).strip()
        page = pdf[int(pf) - 1]
        W, H = page.rect.width, page.rect.height
        for blk in page.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                x0, y0, x1, y1 = ln["bbox"]
                if not (bb[0] * W - 2 <= (x0 + x1) / 2 <= bb[2] * W + 2
                        and bb[1] * H - 2 <= (y0 + y1) / 2 <= bb[3] * H + 2):
                    continue
                t = re.sub(r"\s+", " ", "".join(s_["text"] for s_ in ln["spans"])).strip()
                at = t.find(label)
                if at == 0:
                    return
                if at > 0:
                    nn["parts_runin"] = True
                    return
    _walk(doc["tree"], visit)


def _mark_inline_parts(nn, _p):
    """`parts_inline` when the book printed two or more of a question's sub-parts on ONE line.

    Measured on BIO11L ch01 p009: question 9 prints `(i) Phylum (ii) Class (iii) Family
    (iv) Order (v) Genus` on a single line, while question 7 sets (a), (b), (c) one per line.
    Drawn one per line, question 9 alone took five lines for the book's one and pushed
    question 10 off the foot of the sheet, over the imprint. A part is matched to a printed
    line by its own opening words, so a label merely repeated elsewhere cannot decide it.
    Then `print_lines` is dropped: it existed only to make this decision.
    """
    lines = nn.pop("print_lines", None)
    if nn.get("kind") != "question" or not nn.get("parts") or not lines:
        return
    # Matched WITH ITS LABEL: question 7's options repeat the same words, so `Species Or` alone
    # was found inside option (b)'s line `(b) Genus Species Order Kingdom` and set three
    # one-per-line options on a single line. `(a) Species` cannot match a line that is (b).
    def norm(s):
        return re.sub(r"\s+", " ", s or "").strip()
    heads = [norm(sp.get("body"))[:12] for sp in nn["parts"]]
    heads = [h for h in heads if _PART_LEAD.match(h) and len(h) >= 6]
    if any(sum(1 for h in heads if h in norm(line)) >= 2 for line in lines):
        nn["parts_inline"] = True


# One row of a match-the-following question: `(a) Operculum` in column I, `(i) Ctenophora` in II.
_MATCH_ROW = re.compile(
    r"^\s*(\(\s?[a-h]\s?\)\s*\S.*?)\s+(\((?:i{1,3}|iv|vi{0,3}|ix|x)\)\s*\S.*)$")
# The Hindi books number column I in roman and column II in Devanagari letters:
# `(i) इयोसिनोफिल्स (क) रक्त जमाव (स्कंदन)` (BIO11H ch15 exercise 3). Latin text never matches.
_MATCH_ROW_HI = re.compile(
    r"^\s*(\(\s?(?:i{1,3}|iv|vi{0,3}|ix|x)\s?\)\s*\S.*?)\s+(\([अक-ह]\)\s*\S.*)$")
# `match` in a Hindi question is `मिलान`, or `जोड़े बनाइए` ("make pairs", BIO11H ch19 exercise 9,
# where the English prints `Match the following`); ड़ may come composed or as ड + nukta.
_MATCH_WORD = re.compile(r"\bmatch\b|मिलान|जो(?:ड़|ड़)े\s+बना", re.I)


def _match_columns(nn, _p):
    """A match-the-following question's parts are ROWS OF TWO COLUMNS, and say so.

    `(a) Operculum (i) Ctenophora` is one part, which is right -- the (i) is the second column,
    not a new part -- but as one string every consumer printed the two columns run together:
    question 14 (BIO11L ch04 p054) came out as eight lines of `(a) Operculum (i) Ctenophora`
    where the book sets two aligned columns. Each such part now carries `columns`
    [column I, column II] with each column's own marks, and the renderers lay them out as such.
    """
    if (nn.get("kind") != "question" or not nn.get("parts")
            or not _MATCH_WORD.search(nn.get("body") or "")):
        return
    hits = [(sp, _MATCH_ROW.match(sp.get("body") or "")
             or _MATCH_ROW_HI.match(sp.get("body") or "")) for sp in nn["parts"]]
    if sum(1 for _sp, m in hits if m) < 3:
        return
    for sp, m in hits:
        if not m:
            continue
        marks = sp.get("marks") or []
        cols, cmarks = [], []
        for g in (1, 2):
            a, z = m.start(g), m.end(g)
            text = m.group(g)
            cut = len(text) - len(text.rstrip())
            cols.append(text.rstrip())
            cmarks.append([{**mk, "from": max(mk["from"], a) - a,
                            "to": min(mk["to"], z - cut) - a}
                           for mk in marks if min(mk["to"], z - cut) > max(mk["from"], a)])
        sp["columns"] = cols
        sp["column_marks"] = cmarks


def _absorb_table_cells(tree):
    """Cells the table did not claim are part of the table, not paragraphs of their own.

    The extractor builds a table's region from its caption down, and stops at a gap. Measured on
    BIO11L ch02 p011, Table 2.1 claimed its header and first rows and left 22 cells -- `Present
    with chitin`, `Tissue/ organ`, `Mode of nutrition`, ... -- as loose nodes. A2S had
    transcribed the whole table correctly, so every one of them was printed twice: once in the
    grid and once as a stray block drawn over it, and the loose copies reached the Markdown and
    search as sentences NCERT never wrote.

    Only a table whose grid came from A2S does this, because only then is the full cell text
    known. A node is a cell when every word of it occurs in the grid's text, it is short, and it
    sits on the table's page inside its columns and below its caption. It is removed and its box
    joins the table's, so the table occupies the region the book printed it in.
    """
    def flat(s):
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())

    tables = [n for n in _walk_nodes(tree) if n.get("kind") == "table"
              and (n.get("table_grid") or {}).get("source") == "a2s-agent" and n.get("boxes")]
    # TO A FIXPOINT. The table's box only reaches its last column once cells are absorbed: Table
    # 2.1's whole Animalia column (BIO11L ch02 p011) sat just past the box's first right edge and
    # survived one pass as four loose `box` nodes -- printed over the grid and repeated in the
    # Markdown under the table. Each pass widens the box; stop when one absorbs nothing.
    for t in tables:
        while _absorb_into(t, tree, flat):
            pass


def _absorb_into(t, tree, flat):
    """One pass of `_absorb_table_cells` for table `t`; True when it absorbed a cell."""
    soup = flat(" ".join(c for row in t["table_grid"]["cells"] for c in row if c))
    first_col = {flat(row[0]) for row in t["table_grid"]["cells"] if row and row[0]}
    tb = t["boxes"][0]
    # A box may record only the printed folio (`page: 11`), so the page is resolved from
    # the box's file, else the node's file, else the folio -- for both sides of the test.
    def page_of(node, box):
        return box.get("page_file") or node.get("page_file") or box.get("page")
    pf, (x0, y0, x1, y1) = page_of(t, tb), tb["bbox"]
    absorbed = []

    def is_cell(n):
        if n is t or n.get("kind") not in ("para", "box") or n.get("children"):
            return False
        b = (n.get("boxes") or [{}])[0]
        bb = b.get("bbox")
        if not bb or page_of(n, b) != pf:
            return False
        # A block that starts INSIDE the table's measured rows may run past its measured
        # right edge: that edge is the text layer's, and is short of the printed one. Table
        # 4.1's row 2 (BIO11L ch04 p010) reached x 0.861 against a table box ending at 0.757,
        # missed the 0.08 allowance, and printed a second time across the grid. Below the
        # rows the allowance stays tight, where the next column's prose can sit.
        reach = 0.95 if bb[1] <= y1 else x1 + 0.08
        # The LEFT edge is short too. Table 4.2 (BIO11L ch04 p051) measured from its second
        # column, so its whole `Phylum` column -- Porifera ... Chordata -- stood beside the grid
        # as eleven loose paragraphs. A block left of the box is a cell only when it IS one of
        # the grid's first-column cells and sits within the rows.
        left_ok = (bb[1] <= y1 and bb[2] <= x0 + 0.02
                   and flat(n.get("body")) in first_col)
        # A table taller than half a page has rows below `y0 + 0.5`: Table 4.2's last row
        # (`Notochord, dorsal hollow nerve cord, ...`) started at 0.848 against a 0.846 limit.
        if (bb[1] < y0 or bb[1] > max(y0 + 0.5, y1 + 0.02)
                or (bb[0] < x0 - 0.02 and not left_ok) or bb[2] > reach):
            return False
        words = [flat(w) for w in (n.get("body") or "").split()]
        words = [w for w in words if w]
        return 0 < len(words) <= 25 and all(w in soup for w in words)

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if is_cell(n):
                absorbed.append(n)
                continue
            out.append(n)
        return out

    tree[:] = prune(tree)
    if absorbed:
        boxes = [tb["bbox"]] + [n["boxes"][0]["bbox"] for n in absorbed]
        tb["bbox"] = [round(min(b[0] for b in boxes), 4), round(min(b[1] for b in boxes), 4),
                      round(max(b[2] for b in boxes), 4), round(max(b[3] for b in boxes), 4)]
        t["cells_absorbed"] = t.get("cells_absorbed", 0) + len(absorbed)
    return bool(absorbed)


def _dedupe_chem_figures(root):
    """Chemistry: one caption node per printed caption, one artwork per printed picture.

    CHE11L-ch03 (2026-11-07):
      * p015 had `Fig. 3.5 ...` twice -- the layer's (`∆iH`) and A2's (`∆ᵢH`) -- so the caption
        merge gave the second copy to the Fig. 3.6 panels, and Fig. 3.6's own caption was left
        a caption with no picture. Caption-only nodes on one page whose letters agree (scripts
        folded) are one caption; A2's is kept.
      * p014's layer made a figure of ONE image spanning both Fig. 3.4 graphs; it took the
        `(a)` caption from A2's own crop of graph (a). Layer-only artwork whose box covers two
        or more of A2's figures on the page is that pair, printed again, and leaves.
    Returns the number of nodes dropped."""
    import unicodedata

    def fold(t):
        out = []
        for ch in t or "":
            d = unicodedata.decomposition(ch)
            if d.startswith(("<super>", "<sub>")):
                ch = chr(int(d.split()[1], 16))
            out.append(ch)
        return re.sub(r"[^a-z0-9]", "", "".join(out).lower())

    figs = []

    def rec(lst):
        for n in lst:
            if n.get("kind") == "figure":
                figs.append((n, lst))
            if n.get("children"):
                rec(n["children"])
    rec(root)

    def page_of(n):
        b = (n.get("boxes") or [{}])[0]
        return b.get("page_file") or n.get("page_file") or b.get("page")

    gone = []
    # 1. one caption node per caption
    keep = {}
    for n, lst in figs:
        cap = (n.get("caption") or "").strip()
        if not cap or n.get("image_local") or n.get("image"):
            continue
        key = (page_of(n), fold(cap))
        if key not in keep:
            keep[key] = (n, lst)
            continue
        o, olst = keep[key]
        loser, llst = ((o, olst) if n.get("a2_block_n") is not None and o.get("a2_block_n") is None
                       else (n, lst))
        if loser is o:
            keep[key] = (n, lst)
        gone.append((loser, llst))
    # 2. a layer crop of several A2 figures at once
    def inside(a, b):                       # share of box a lying inside box b
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        return ix * iy / max((a[2] - a[0]) * (a[3] - a[1]), 1e-9)
    agent = [n for n, _ in figs if n.get("a2_block_n") is not None and n.get("boxes")]
    for n, lst in figs:
        if (n.get("a2_block_n") is not None or n.get("special_source") or not n.get("boxes")
                or not (n.get("image_local") or n.get("image")) or (n.get("caption") or "").strip()):
            continue
        bb = n["boxes"][0].get("bbox")
        if not bb:
            continue
        held = [a for a in agent if page_of(a) == page_of(n) and a["boxes"][0].get("bbox")
                and inside(a["boxes"][0]["bbox"], bb) >= 0.8]
        if len(held) >= 2:
            gone.append((n, lst))
    for n, lst in gone:
        if n in lst:
            lst.remove(n)
    return len(gone)


def _merge_figure_captions(root):
    """A figure's ARTWORK and its CAPTION are one piece, not two.

    The page prints `Figure 2.1 Bacteria of different shapes` under the drawing, and the two
    arrive as separate blocks: the artwork is an image with no text, the caption is text with
    no image. Both map to kind `figure`, so the tree ended up with a caption node carrying no
    picture and a picture node carrying no caption -- measured on BIO11O ch02, six of its
    thirteen figures came out that way, and the HTML rendered the caption as a stray bold line
    with the drawing somewhere else entirely.

    Merged on PAGE and proximity: a caption is matched to the nearest image-only figure on the
    same printed page. A caption with no artwork on its page keeps its own node rather than
    being attached to something further away -- a caption under the wrong picture is worse
    than a caption on its own.
    """
    captioned, artwork = [], []

    def collect(n, parents):
        if n.get("kind") not in ("figure", "table"):
            return
        has_img = bool(n.get("image_local"))
        has_cap = bool((n.get("caption") or "").strip())
        if has_cap and not has_img:
            captioned.append((n, parents))
        elif has_img and not has_cap:
            artwork.append((n, parents))
    _walk(root, collect)

    used = set()
    for cap_node, cap_parents in captioned:
        page = (cap_node.get("pages") or [None])[0]
        best, best_gap = None, None
        for art_node, art_parents in artwork:
            if id(art_node) in used:
                continue
            if page is None or page not in (art_node.get("pages") or []):
                continue
            a = (art_node.get("boxes") or [{}])[0].get("bbox", [0, 0, 0, 0])
            c = (cap_node.get("boxes") or [{}])[0].get("bbox", [0, 0, 0, 0])
            # THE EDGE-TO-EDGE GAP, AND ON THE SIDE THE BOOK PRINTS IT. NCERT sets a figure's
            # caption UNDER or BESIDE its artwork and a table's caption ABOVE it. Matching top
            # to top paired `Figure 4.1 (a) Radial symmetry` with the crab printed under it
            # (BIO11L ch04 p002), and every caption on the page then took the next picture
            # down. Artwork on the wrong side is only taken when nothing else is on the page.
            dx = max(0.0, max(a[0], c[0]) - min(a[2], c[2]))
            dy = max(0.0, max(a[1], c[1]) - min(a[3], c[3]))
            wrong_side = (a[1] >= c[3] - 0.005 if cap_node.get("kind") == "figure"
                          else a[3] <= c[1] + 0.005)
            gap = (dx * dx + dy * dy) ** 0.5 + (1.0 if wrong_side else 0.0)
            if best_gap is None or gap < best_gap:
                best, best_gap, best_parents = art_node, gap, art_parents
        if best is None:
            continue
        used.add(id(best))
        best["caption"] = cap_node["caption"]
        if cap_node.get("caption_marks"):
            best["caption_marks"] = cap_node["caption_marks"]
        if cap_node.get("number"):
            best["number"] = cap_node["number"]
        best["boxes"] = (best.get("boxes") or []) + (cap_node.get("boxes") or [])
        # The caption's own measured box, named, so a renderer can set the caption where
        # the book prints it -- `boxes` is a list of where the node printed, not what printed.
        if cap_node.get("boxes"):
            best["caption_box"] = cap_node["boxes"][0]
            for k in ("ink", "print_font", "print_size_pt", "line_starts", "line_count",
                      "line_pitch_pt", "marks"):
                if cap_node.get(k) is not None:
                    best[f"caption_{k}"] = cap_node[k]
            if cap_node.get("_caption_rows"):
                best["_caption_rows"] = cap_node["_caption_rows"]
        best["pages"] = sorted({b["page"] for b in best["boxes"] if b.get("page")})
        owner = cap_parents[-1]["children"] if cap_parents else root
        if cap_node in owner:
            owner.remove(cap_node)


def _opener_figures_to_art(doc, layout):
    """The opener's captionless picture is the page's artwork, not a figure of the chapter.

    Class 12 sets a picture in the opener's green panel -- an embryo in the uterus (BIO12L
    ch02), fallopian tubes (ch03) -- with no number and no caption. As a figure it opened
    chapter.json's tree and chapter.md as an unlabelled image, and the render drew it as a
    figure box. It is drawn with the page's art instead, at its own paint order `z` (the
    extractor measured it: z 15, over the panel's z 1). A figure with no crop stays a node.
    """
    tree = doc.get("tree") or []
    opener = next((n.get("page_file") for n in tree
                   if n.get("kind") == "chapter_title" and n.get("belongs") != "unit"), None)
    if not opener:
        return
    z_of = {e.get("figure_file"): e.get("z")
            for p in layout["pages"] if p.get("page_file") == opener
            for e in p["elements_in_reading_order"]
            if e["role"] == "figure" and e.get("figure_file")}
    page = next((p for p in doc.get("pages") or [] if p.get("page_file") == opener), None)
    if page is None:
        return
    keep = []
    for n in tree:
        box = ((n.get("boxes") or [{}])[0]).get("bbox")
        if (n.get("kind") == "figure" and n.get("page_file") == opener and box
                and n.get("image_local") and not n.get("number")
                and not (n.get("caption") or "").strip()):
            page.setdefault("art", None)
            page["art"] = (page["art"] or []) + [{
                "kind": "opener art",
                "z": z_of.get(os.path.basename(n["image_local"])),
                "file": n["image_local"], "bbox": box}]
            continue
        keep.append(n)
    tree[:] = keep


def _late_opener_art(doc):
    """An opener picture found only by `crop_vector_figures` is the page's art too.

    The Unit 3 opener's cell illustration (BIO11L ch08 p001) is measured by A2L and cut there,
    after `_opener_figures_to_art` ran, so it stayed a captionless figure appended to the END
    of the tree: chapter.md showed it after the Exercises and A4 filed it under the nucleus.
    A captionless, unnumbered figure with a crop on a page that holds a chapter or unit title
    moves to that page's `art`, as the earlier pass does.
    """
    titles = {n.get("page_file") for n in _walk_nodes(doc["tree"]) if n.get("kind") == "chapter_title"}
    pages = {p.get("page_file"): p for p in doc.get("pages") or []}
    moved = set()
    for n in _walk_nodes(doc["tree"]):
        box = ((n.get("boxes") or [{}])[0]).get("bbox")
        src = n.get("image_local") or n.get("image")
        pf = n.get("page_file")
        if (n.get("kind") == "figure" and pf in titles and pf in pages and box and src
                and not n.get("number") and not n.get("panels")
                and not (n.get("caption") or "").strip()):
            page = pages[pf]
            page["art"] = (page.get("art") or []) + [
                {"kind": "opener art", "z": None, "file": src, "bbox": box}]
            moved.add(id(n))
    if not moved:
        return

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in moved:
                out.append(n)
        return out
    doc["tree"] = prune(doc["tree"])


def _borrow_furniture_decor(doc):
    """A page too heavy to measure takes its FURNITURE from the nearest page on its side.

    `page_decor` gives up on a page over 8 MB of drawing (Figure 2.9 and 2.11, BIO12L ch02
    p034/p036: 29 and 26 MB), so the page had no decor and the render fell back to Class 11's
    rounded folio tab. The tab and edge bands are the same on every verso (and every recto);
    only shapes touching the trim are borrowed, never a page's own boxes or tints, and each
    says where it came from.
    """
    pages = doc.get("pages") or []

    def edge(b):
        return b[0] <= 0.005 or b[1] <= 0.005 or b[2] >= 0.995 or b[3] >= 0.995

    measured = [j for j, q in enumerate(pages) if q.get("decor") and q.get("printed") is not None]
    for i, p in enumerate(pages):
        if p.get("decor") is not None or p.get("printed") is None:
            continue
        donors = sorted((abs(j - i), j) for j in measured
                        if pages[j].get("page_side") == p.get("page_side"))
        if not donors:
            continue
        src = pages[donors[0][1]]
        p["decor"] = [dict(d, borrowed_from=src["page_file"])
                      for d in src["decor"] if d.get("bbox") and edge(d["bbox"])]
        # ...and the CAPTION TINT, the one tint the design sets the same way everywhere: Class
        # 12 prints every figure caption on a #fff1e2 strip. Taken only when a measured page
        # shows a caption on one, with that page's own padding round the caption.
        tint = _caption_tint(doc, measured)
        if tint:
            fill, pad = tint
            for n in _walk_nodes(doc.get("tree") or []):
                cb = (n.get("caption_box") or {})
                if (n.get("kind") == "figure" and cb.get("bbox")
                        and (cb.get("page_file") or n.get("page_file")) == p["page_file"]):
                    b = cb["bbox"]
                    p["decor"].insert(0, {"z": 0, "kind": "panel", "fill": fill, "stroke": None,
                                          "width": None, "opacity": None, "radius": None,
                                          "bbox": [round(b[i] + pad[i], 4) for i in range(4)],
                                          "borrowed_from": "caption tint"})


def _caption_tint(doc, measured):
    """(fill, [dx0, dy0, dx1, dy1]) of the tint the book prints under figure captions, or None.

    Measured: a decor panel on a measured page that encloses a figure's caption box, closely.
    """
    pages = doc.get("pages") or []
    by_pf = {pages[j]["page_file"]: pages[j] for j in measured}
    for n in _walk_nodes(doc.get("tree") or []):
        cb = n.get("caption_box") or {}
        pg = by_pf.get(cb.get("page_file") or n.get("page_file"))
        if n.get("kind") != "figure" or not cb.get("bbox") or not pg:
            continue
        b = cb["bbox"]
        for d in pg.get("decor") or []:
            q = d.get("bbox")
            if (d.get("fill") and q and q[0] <= b[0] and q[1] <= b[1] and q[2] >= b[2]
                    and q[3] >= b[3] and (q[3] - q[1]) < 3 * (b[3] - b[1])):
                return d["fill"], [round(q[i] - b[i], 4) for i in range(4)]
    return None


def _drop_decor_inside_figures(doc):
    """Decor lying wholly inside a figure's artwork box belongs to the figure, not the page.

    The figure's crop already shows whatever printed there. `page_decor` reads shapes without
    their clip, so BIO12L ch02 p010 carried two peach rounded panels that Figure 2.10 draws
    and clips away -- the book shows nothing there, the render drew both over the ovum.
    """
    arts = {}
    for n in _walk_nodes(doc.get("tree") or []):
        if n.get("kind") != "figure":
            continue
        cap = (n.get("caption_box") or {}).get("bbox")
        for b in n.get("boxes") or []:
            if b.get("bbox") and b["bbox"] != cap:
                arts.setdefault(b.get("page_file") or n.get("page_file"), []).append(b["bbox"])

    def inside(a, f, tol=0.004):
        # Never page furniture: BIO12L ch03 p045's folio tab bleeds off the trim (x 1.038), and
        # a figure box reaching the page's empty corner took it, so the page printed no tab.
        if a[0] <= 0.005 or a[1] <= 0.005 or a[2] >= 0.995 or a[3] >= 0.995:
            return False
        return (a[0] >= f[0] - tol and a[1] >= f[1] - tol
                and a[2] <= f[2] + tol and a[3] <= f[3] + tol)

    for p in doc.get("pages") or []:
        figs = arts.get(p.get("page_file")) or []
        if p.get("decor") and figs:
            p["decor"] = [d for d in p["decor"]
                          if not (d.get("bbox") and any(inside(d["bbox"], f) for f in figs))]


def _drop_furniture_figures(doc):
    """A captionless "figure" standing exactly on the page's QR code or banner is that furniture.

    The opener's QR code is an embedded image, so the extractor made a figure of it AS WELL AS
    the `qr code` furniture the page record carries (BIO11L ch02 p010). It printed twice in the
    exact render, reached the Markdown as an unlabelled picture at the top of the chapter, and
    was filed into a passage about viruses. Furniture is drawn from `pages[].art`; the figure is
    the duplicate.
    """
    furn = {}
    for p in doc.get("pages") or []:
        for f in (p.get("furniture") or []) + (p.get("art") or []):
            if f.get("kind") in ("qr code", "header art", "page ground") and f.get("bbox"):
                furn.setdefault(p.get("page_file"), []).append(f["bbox"])

    def iou(a, b):
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return inter / union if union > 0 else 0.0

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            b0 = (n.get("boxes") or [{}])[0]
            if (n.get("kind") == "figure" and not (n.get("caption") or "").strip()
                    and b0.get("bbox") and any(
                        iou(b0["bbox"], fb) > 0.7
                        for fb in furn.get(b0.get("page_file") or n.get("page_file"), []))):
                continue
            out.append(n)
        return out

    doc["tree"] = prune(doc["tree"])


def _inherit_table_fill(tree):
    """A table whose tint was never measured takes the tint the book gives its other tables.

    Table 9.5 (BIO11L ch09 p109) was cut as a picture, so its element carried no `table_fill`;
    A2S's grid then made it a table, and the render set it plain -- no peach ground, no rules --
    beside Table 9.4's tinted grid. Every NCERT table in a book shares one tint.
    """
    tables = [n for n in _walk_nodes(tree) if n.get("kind") == "table"]
    fills = collections.Counter(n["table_fill"] for n in tables if n.get("table_fill"))
    if not fills:
        return
    fill = fills.most_common(1)[0][0]
    for n in tables:
        if not n.get("table_fill") and (n.get("table_grid") or {}).get("cells"):
            n["table_fill"] = fill
            n["table_fill_source"] = "inherited"


def _stack_bullet_boxes(tree):
    """A bulleted list whose items were separate blocks prints in ONE box, one row per item.

    BIO11L ch10 p121's `G1 phase` / `S phase` / `G2 phase` arrived as three one-line blocks; the
    list kept three boxes, and the render squeezed all three rows into the first one-line box.
    Boxes stacked one under the next on one page (gap under a line) become their union.
    """
    for n in _walk_nodes(tree):
        bx = n.get("boxes") or []
        if n.get("kind") != "list" or not n.get("marker") or len(bx) < 2:
            continue
        if len({b.get("page_file") for b in bx}) != 1 or n.get("char_ranges"):
            continue
        bb = sorted((b["bbox"] for b in bx), key=lambda b: b[1])
        line = min(b[3] - b[1] for b in bb)
        if any(bb[i + 1][1] - bb[i][3] > line for i in range(len(bb) - 1)):
            continue
        n["boxes"] = [dict(bx[0], bbox=[round(min(b[0] for b in bb), 4), round(bb[0][1], 4),
                                        round(max(b[2] for b in bb), 4), round(bb[-1][3], 4)])]
        n["line_count"] = max(n.get("line_count") or 0, len(n.get("items") or []))
        n.pop("line_geom", None)


def _nest_unnumbered_subheads(tree):
    """An unnumbered heading inside a numbered section HEADS the content printed under it.

    5.9 Solanaceae (BIO11L ch05 p068-069) prints `Vegetative Characters`, `Floral Characters` and
    `Economic Importance` over their own lines, but the tree held each heading as a childless
    sibling of those lines -- so A3 saw three sections holding only a heading, and every
    consumer that reads a section's children found nothing under them. Following siblings up to
    the next heading move under it. A one-letter "heading" (a stray symbol, BIO11L ch09 `P`, `t`)
    is not a title and takes nothing.
    """
    def is_title(n):
        t = (n.get("title") or n.get("body") or "").strip()
        return len(re.findall(r"[A-Za-z]", t)) >= 6 or len(t.split()) >= 2

    def rec(nodes, numbered_parent):
        i = 0
        while i < len(nodes):
            n = nodes[i]
            if n.get("children"):
                rec(n["children"], bool(n.get("number")) and n.get("kind") == "section")
            if (numbered_parent and n.get("kind") == "section" and not n.get("number")
                    and not n.get("children") and is_title(n)):
                j = i + 1
                while j < len(nodes) and nodes[j].get("kind") not in (
                        "section", "summary", "exercises", "chapter_title"):
                    j += 1
                if j > i + 1:
                    n["children"] = nodes[i + 1:j]
                    del nodes[i + 1:j]
            i += 1
    rec(tree, False)


def _drop_layer_duplicates(doc):
    """A text-layer leftover whose words an agent-read paragraph on its page already holds.

    BIO11L ch08 p098 printed `composed of ribonucleic acid (RNA) and proteins and are not
    surrounded by any membrane.` twice -- once as the end of the agent's Ribosomes paragraph and
    again as a loose text-layer block: the layer had split the paragraph at an inset figure and
    the join absorbed only the first piece. A `text_layer` para or box of >= 25 letters, all of
    which occur in order inside another node's body on the same page, is that copy and goes.
    """
    # Compared through NFKC: the agent's caption holds `CO₂`, the layer's copy `CO2`.
    def flat(s):
        return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", s or "").lower())
    # A CAPTION KEEPS ITS OWN TAIL TOO. Figure 11.8's caption (BIO11L ch11 p144) runs five lines;
    # its measured box held the first, the layer left lines 2-5 as a loose paragraph, and the
    # page printed them twice -- once crammed into the caption's one-line box, once below it.
    def text(k):
        return k.get("body") if k.get("source") == "page_image" and k.get("body") else k.get("caption")
    nodes = list(_walk_nodes(doc["tree"]))
    by_page = collections.defaultdict(list)
    for n in nodes:
        if text(n):
            for pf in {b.get("page_file") for b in n.get("boxes") or []} | {n.get("page_file")}:
                by_page[pf].append(n)
    gone = set()
    for n in nodes:
        if n.get("kind") not in ("para", "box") or n.get("source") != "text_layer":
            continue
        t = flat(n.get("body"))
        # A LEFTOVER WITH NO WORD IN IT IS A STRAY GLYPH. BIO11L ch14 p190 set the minus of
        # `forms HCO3- and H+` on a line of its own in the layer; the agent's paragraph holds
        # it, and the lone `–` became a box node of its own in all three files.
        if not t:
            gone.add(id(n))
            continue
        keep = next((k for k in by_page.get(n.get("page_file"), []) if k is not n
                     and t in flat(text(k))), None)
        # A caption's tail may be short -- `between C3 and C4 Plants`, Table 11.1's second
        # line -- and is still that caption's: the 25-letter floor guards running prose only.
        if keep is None or len(t) < (12 if text(keep) == keep.get("caption") else 25):
            continue
        gone.add(id(n))
        if not (keep.get("source") == "page_image" and keep.get("body")):
            cb, b0 = keep.get("caption_box"), (n.get("boxes") or [None])[0]
            if cb and b0 and b0.get("page_file") == cb.get("page_file"):
                a, c = cb["bbox"], b0["bbox"]
                merged = [min(a[0], c[0]), min(a[1], c[1]), max(a[2], c[2]), max(a[3], c[3])]
                for bx in keep.get("boxes") or []:
                    if bx.get("bbox") == a:
                        bx["bbox"] = merged
                cb["bbox"] = merged
                keep["caption_line_count"] = ((keep.get("caption_line_count") or 1)
                                              + (n.get("line_count") or 1))
                for k in ("caption_line_starts", "caption_line_geom"):
                    keep.pop(k, None)
            continue
        # ITS BOX IS WHERE THE KEEPER'S TAIL PRINTS. The Ribosomes paragraph's measured box
        # holds its first two lines; the last two are set beside Figure 8.9, in the copy's box.
        # Dropped with the copy, the render squeezed four lines into two. When the copy is the
        # keeper's END and the keeper has one box, the copy's box becomes its second fragment.
        tail = (n.get("body") or "").strip()
        body = (keep.get("body") or "").rstrip()
        b0 = (n.get("boxes") or [None])[0]
        if (tail and body.endswith(tail) and len(keep.get("boxes") or []) == 1
                and not keep.get("char_ranges") and b0):
            cut = len(body) - len(tail)
            keep["boxes"] = keep["boxes"] + [dict(b0)]
            keep["char_ranges"] = [
                {"page": keep["boxes"][0].get("page"), "page_file": keep["boxes"][0].get("page_file"),
                 "from": 0, "to": cut},
                {"page": b0.get("page"), "page_file": b0.get("page_file"),
                 "from": cut, "to": len(keep["body"])}]
            keep.pop("line_geom", None)
    if not gone:
        return

    def prune(ns):
        out = []
        for n in ns:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in gone:
                out.append(n)
        return out
    doc["tree"] = prune(doc["tree"])


def _table_own_text(doc):
    """A captionless table's own rows are not its caption, nor its header row a paragraph.

    BIO11L ch11 p145 prints a small `In | Out` table with no number and no caption. The text
    layer read its body as one bold block, which became the table's `caption` -- `Six CO2 One
    glucose 18 ATP ...` printed in a bar above the grid -- and its header row, measured just
    above the table's box, stayed a loose `In Out` paragraph, so the page showed the header
    three times. A caption that does not open `Table` and whose words all lie in the table's
    own cells is dropped; a text-layer paragraph that is exactly the header row, set on the
    table's page directly above it, is folded into the table's box.
    """
    import unicodedata

    def words(s):
        return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", s or "").lower())
    nodes = list(_walk_nodes(doc["tree"]))
    gone = set()
    for t in nodes:
        cells = ((t.get("table_grid") or {}).get("cells") or []) if t.get("kind") == "table" else []
        if not cells or not t.get("boxes"):
            continue
        own = collections.Counter(w for row in cells for c in row for w in words(c))
        cap = t.get("caption") or ""
        if cap and not re.match(r"\s*(?:Table\b|तालिका)", cap, re.I):
            cw = collections.Counter(words(cap))
            if cw and all(own[w] >= k for w, k in cw.items()):
                for k in [k for k in t if k == "caption" or k.startswith("caption_")]:
                    t.pop(k)
        head = words(" ".join(cells[0]))
        tb = t["boxes"][0]
        for p in nodes:
            pb = (p.get("boxes") or [None])[0]
            if (p.get("kind") != "para" or p.get("source") != "text_layer" or not pb
                    or pb.get("page_file") != tb.get("page_file") or words(p.get("body")) != head):
                continue
            a, b = pb["bbox"], tb["bbox"]
            if -0.005 <= b[1] - a[3] <= 0.04 and min(a[2], b[2]) > max(a[0], b[0]):
                gone.add(id(p))
                tb["bbox"] = [min(a[0], b[0]), a[1], max(a[2], b[2]), b[3]]
    if not gone:
        return

    def prune(ns):
        out = []
        for n in ns:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in gone:
                out.append(n)
        return out
    doc["tree"] = prune(doc["tree"])


def _drop_shadow_figures(doc):
    """One picture, one figure node: a captionless figure on a captioned one's box is that figure.

    The Unit 2 opener's portrait of Katherine Esau (BIO11L ch05 p002) arrived twice -- once as
    the embedded image (captionless) and once as A2L's measured figure carrying `Katherine Esau
    (1898 - 1997)` -- so chapter.json, the Markdown and the CDN each carried the portrait two
    times. A captionless figure whose box is >= 80% the same as a captioned figure's on the same
    page is dropped; the captioned one keeps the picture.
    """
    def iou(a, b):
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return inter / union if union > 0 else 0.0

    def box(n):
        b0 = (n.get("boxes") or [{}])[0]
        return b0.get("page_file") or n.get("page_file"), b0.get("bbox")
    named = [box(n) for n in _walk_nodes(doc["tree"])
             if n.get("kind") == "figure" and (n.get("caption") or "").strip()]
    shadow = set()
    # A TABLE'S CAPTION IS NOT A FIGURE OF ITS OWN. Table 11.1's caption (BIO11L ch11 p148) is
    # set above an A2S-read grid; the table took the caption, and the caption's own element
    # stayed behind as an unnumbered figure -- with a vector crop of the caption's ink as its
    # picture -- so the caption printed twice and a picture of text went to the CDN.
    def fold(s):
        return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", s or "").lower())
    tcaps = {(box(t)[0], fold(t.get("caption"))) for t in _walk_nodes(doc["tree"])
             if t.get("kind") == "table" and (t.get("caption") or "").strip()}
    for n in _walk_nodes(doc["tree"]):
        if (n.get("kind") == "figure" and not n.get("number") and (n.get("caption") or "").strip()
                and any(pf == box(n)[0] and fc.startswith(fold(n["caption"])[:40])
                        for pf, fc in tcaps)):
            shadow.add(id(n))
    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") != "figure" or (n.get("caption") or "").strip() or n.get("panels"):
            continue
        pf, bb = box(n)
        if bb and any(p == pf and q and iou(bb, q) >= 0.8 for p, q in named):
            shadow.add(id(n))
    if not shadow:
        return

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in shadow:
                out.append(n)
        return out
    doc["tree"] = prune(doc["tree"])


def _running_head(p, book_id):
    """(text, bbox) of a page's running head.

    PHY12 sets the recto head on TWO lines, `Electric Charges` / `and Fields`, as two elements;
    the first alone was kept and every recto read `Electric Charges`. In an unmeasured book the
    head-band lines are joined, top to bottom, under their union box. Measured books keep the
    first head element, as approved."""
    heads = [e for e in p["elements_in_reading_order"] if e["role"] == "running_header"]
    if not heads:
        return None, None
    box = lambda e: [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])]
    if design_lib.is_measured(book_id):
        return heads[0]["text"], box(heads[0])
    first = box(heads[0])
    band = [e for e in heads if box(e)[1] < 0.15 and abs(box(e)[1] - first[1]) < 0.06]
    band.sort(key=lambda e: box(e)[1])
    if not band:                    # head set below the band (opener-like pages): keep it as is
        return heads[0]["text"], first
    bbs = [box(e) for e in band]
    return ("\n".join(e["text"].strip() for e in band),
            [min(b[0] for b in bbs), min(b[1] for b in bbs),
             max(b[2] for b in bbs), max(b[3] for b in bbs)])


def _running_head_titles(doc):
    """`Animal Kingdom` at the head of a body page is its RUNNING HEAD, not a chapter title.

    BIO11L ch04 p051 opens on Table 4.2, and the extractor filed the page's running head as a
    third `chapter_title` node: the page record kept no `header`, chapter.json carried a title
    NCERT never prints there, and the render drew it in title type over the head band. A title
    off the chapter's opening page, in the head band, whose text is the head the other pages
    print, goes back to its page record -- in the type those pages measured.
    """
    titles = [n for n in _walk_nodes(doc["tree"]) if n.get("kind") == "chapter_title"]
    if not titles:
        return
    opener = titles[0].get("page_file")

    def letters(s):
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())
    pages = {p.get("page_file"): p for p in doc.get("pages") or []}
    heads = {}
    for p in pages.values():
        if p.get("header") and p.get("header_style"):
            heads.setdefault((letters(p["header"]), p.get("page_side")), p)
    moved = set()
    for n in titles:
        pf, b0 = n.get("page_file"), (n.get("boxes") or [{}])[0]
        pg, bb = pages.get(pf), b0.get("bbox")
        if pf == opener or not pg or pg.get("header") or not bb or bb[1] > 0.11:
            continue
        like = heads.get((letters(n.get("body")), pg.get("page_side")))
        if like is None:
            continue
        pg["header"] = like["header"]
        pg["header_bbox"] = bb
        pg["header_style"] = like["header_style"]
        moved.add(id(n))
    if not moved:
        return

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in moved:
                out.append(n)
        return out
    doc["tree"] = prune(doc["tree"])


def _absorb_caption_tails(tree):
    """A caption's second line, set under it and starting with a panel letter, is the caption.

    `Figure 2.5 Fungi: (a) Mucor` / `(b) Aspergillus (c) Agaricus` (BIO11L ch02 p017): the
    second line opens with `(b)`, so it was typed a LIST and filed into 2.3.2 Ascomycetes,
    splitting that section's paragraph in the Markdown while the figure's caption stopped at
    `Mucor`. A short label-led block whose top sits on the caption's last line, under the
    caption's own column, is folded into the caption with its marks.
    """
    figs = [n for n in _walk_nodes(tree) if n.get("kind") == "figure" and n.get("caption_box")
            and (n.get("caption") or "").strip()]
    if not figs:
        return
    claimed = {}
    for n in _walk_nodes(tree):
        if n.get("kind") not in ("list", "para") or n.get("children"):
            continue
        body = (n.get("body") or "").strip()
        b0 = (n.get("boxes") or [{}])[0]
        bb = b0.get("bbox")
        if not bb or len(n.get("boxes") or []) != 1 or len(body) > 120:
            continue
        if not re.match(r"^\(\s?[a-h]\s?\)", body):
            continue
        for f in figs:
            cb = f["caption_box"]["bbox"]
            if (cb and (b0.get("page_file") or n.get("page_file"))
                    == (f["caption_box"].get("page_file") or f.get("page_file"))
                    and cb[3] - 0.004 <= bb[1] <= cb[3] + 0.012
                    and bb[0] < cb[2] and bb[2] > cb[0]):
                claimed[id(n)] = (n, f)
                break
    if not claimed:
        return
    for n, f in claimed.values():
        cap = f["caption"].rstrip()
        body = (n.get("body") or "").strip()
        base = len(cap) + 1
        f["caption"] = f"{cap} {body}"
        # A list's marks still live on its items at this point in the build.
        items = n.get("items") or []
        marks = n.get("marks") or (items[0].get("marks") if len(items) == 1
                                   and (items[0].get("body") or "").strip() == body else []) or []
        f["caption_marks"] = (f.get("caption_marks") or []) + [
            {**m, "from": m["from"] + base, "to": m["to"] + base}
            for m in marks if m["to"] <= len(body)]
        cb, bb = f["caption_box"]["bbox"], n["boxes"][0]["bbox"]
        f["caption_box"] = {**f["caption_box"], "bbox": [
            round(min(cb[0], bb[0]), 4), round(min(cb[1], bb[1]), 4),
            round(max(cb[2], bb[2]), 4), round(max(cb[3], bb[3]), 4)]}
        f["caption_line_count"] = (f.get("caption_line_count") or 1) + (n.get("line_count") or 1)
        # the folded line starts a printed line of its own, as the book sets it
        f["caption_line_starts"] = list(f.get("caption_line_starts") or []) + [base]
        f["boxes"] = [b for b in f.get("boxes") or [] if b.get("bbox") != cb] + [f["caption_box"]]

    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if id(n) not in claimed:
                out.append(n)
        return out

    tree[:] = prune(tree)


def _order_lettered_siblings(tree):
    """Figure 3.4 (a) before Figure 3.4 (b): same-numbered figures side by side, in letter order.

    BIO12L ch03 p045 prints Vasectomy (a) and Tubectomy (b) on one row, each with its own
    caption; the tubectomy drawing starts a few points higher, so reading order (top, then left)
    put (b) first in the JSON and the Markdown. Only a run of ADJACENT figures sharing a number
    and each captioned with a single letter is reordered.
    """
    def letter(n):
        m = re.match(r"^\s*(?:Figure|Fig\.)\s*\d+\.\d+\.?\s*\(([a-z])\)", n.get("caption") or "")
        return m.group(1) if m else None

    def fix(nodes):
        i = 0
        while i < len(nodes):
            j = i
            while (j < len(nodes) and nodes[j].get("kind") == "figure" and nodes[j].get("number")
                   and nodes[j].get("number") == nodes[i].get("number") and letter(nodes[j])):
                j += 1
            if j - i >= 2:
                nodes[i:j] = sorted(nodes[i:j], key=letter)
            i = max(j, i + 1)
        for n in nodes:
            if n.get("children"):
                fix(n["children"])

    fix(tree)


def _title_unnumbered_sections(tree):
    """`Vegetative Characters`, `Floral Characters`, `Economic Importance` are headings.

    An unnumbered bold heading reached the tree as a `section` with its words in `body` and no
    `title` (BIO11L ch05 p068-069). Every consumer reads a section's title, so the heading was
    missing from the Markdown and the page. The body becomes the title.
    """
    for n in _walk_nodes(tree):
        if n.get("kind") != "section" or (n.get("title") or "").strip():
            continue
        body = re.sub(r"\s+", " ", n.get("body") or "").strip()
        if not body or len(body) > 80 or body.endswith("."):
            continue
        n["title"] = body
        for k in ("body", "body_md", "marks", "sentences", "terms"):
            n.pop(k, None)


def _split_label_lines(tree):
    """`Stem: ...` / `Leaves: ...` -- each printed line that opens with a bold label is its own.

    A family's description prints one character per line: `Plants mostly herbs ...`, then
    `Stem: herbaceous ...`, `Leaves: alternate ...`; `Inflorescence :`, `Flower:`, `Calyx:` ...
    (BIO11L ch05 p068-069). A2 kept the lines, but its block became one list item and the line
    breaks were unwrapped, so each description printed as one run-on paragraph in the JSON,
    the Markdown and the page. The bold labels survive as marks: the block is cut before every
    bold `Label:` after its start, and each piece becomes a paragraph sharing the block's box.
    """
    def labels(body, marks):
        cuts = []
        for m in marks:
            if not m.get("b") or m["from"] == 0:
                continue
            word = body[m["from"]:m["to"]].strip()
            after = body[m["to"]:m["to"] + 3]
            # A label right after the item's marker is the item's own term, not a new line:
            # `(iv) Commensalism: This is ...` (BIO12L ch11 p201) was cut into a bare `(iv)`
            # paragraph and the item without its marker, on the page and in the Markdown.
            lead = body[:m["from"]]
            m0 = _MARK_AT_START.match(lead)
            if m0 and not lead[m0.end():].strip():
                continue
            if (word and len(word) <= 30 and (word.endswith(":") or after.lstrip().startswith(":"))
                    and body[m["from"] - 1].isspace()):
                cuts.append(m["from"])
        return cuts

    def split(n):
        if n.get("kind") == "list" and len(n.get("items") or []) == 1:
            body, marks = n["items"][0].get("body") or "", n["items"][0].get("marks") or []
        elif n.get("kind") == "para":
            body, marks = n.get("body") or "", n.get("marks") or []
        else:
            return None
        cuts = labels(body, marks)
        if len(cuts) < 2 and not (cuts and n.get("kind") == "list"):
            return None
        out, pos = [], 0
        for c in cuts + [len(body)]:
            seg = body[pos:c]
            lead = len(seg) - len(seg.lstrip())
            seg = seg.strip()
            if seg:
                a = pos + lead
                pm = [{**m, "from": max(m["from"], a) - a, "to": min(m["to"], a + len(seg)) - a}
                      for m in marks if min(m["to"], a + len(seg)) > max(m["from"], a)]
                piece = {k: v for k, v in n.items()
                         if k not in ("items", "ordered", "body", "body_md", "marks",
                                      "sentences", "terms", "line_geom", "line_starts",
                                      "line_count", "id", "path")}
                piece.update(kind="para", body=seg, marks=pm, body_md=ct.to_body_md(seg, pm),
                             sentences=ct.split_sentences(seg), label_line=True)
                out.append(piece)
            pos = c
        return out if len(out) >= 2 else None

    def walk(nodes):
        i = 0
        while i < len(nodes):
            n = nodes[i]
            if n.get("children"):
                walk(n["children"])
            parts = split(n)
            if parts:
                nodes[i:i + 1] = parts
                i += len(parts)
            else:
                i += 1

    walk(tree)


def _squeeze_caption_spaces(tree):
    """`Figure 2.6  (a) Tobacco...` -> one space, with every caption mark moved to match."""
    for n in _walk_nodes(tree):
        cap = n.get("caption")
        if not isinstance(cap, str) or not re.search(r"\s{2,}", cap.strip()):
            continue
        shifts, out, pos = [], [], 0
        for m in re.finditer(r"\s{2,}", cap):
            out.append(cap[pos:m.start()] + " ")
            shifts.append((m.start(), m.end() - m.start() - 1))
            pos = m.end()
        out.append(cap[pos:])
        new = "".join(out)

        def move(i):
            for at, d in shifts:
                if i > at:
                    i -= min(d, i - at)
            return i
        n["caption"] = new
        n["caption_marks"] = [{**m, "from": move(m["from"]), "to": move(m["to"])}
                              for m in n.get("caption_marks") or []
                              if move(m["to"]) > move(m["from"])]


def _move_figures_to_first_mention(root):
    """A figure sits after the paragraph that first names it, not where it is printed.

    Figure 1.1 is printed beside the end of 1.2.6 but belongs to 1.2.7 -- the section that
    discusses it. The printed position is untouched; only the reading order moves.
    """
    # Keyed by KIND and number: `Figure 1.1` and `Table 1.1` are different things, and keying by
    # the number alone let Table 1.1 overwrite Figure 1.1, so the figure never moved.
    figures = {}

    def collect(n, parents):
        if n.get("kind") in ("figure", "table") and n.get("number"):
            figures[(n["kind"], n["number"])] = (n, parents)
    _walk(root, collect)
    if not figures:
        return

    mentions = {}

    def find(n, parents):
        if n.get("kind") != "para":
            return
        for kind, rx in (("figure", _FIG_REF), ("table", _TAB_REF)):
            for num in rx.findall(n.get("body", "")):
                mentions.setdefault((kind, num), (n, parents))
    _walk(root, find)

    for num, (fig, fig_parents) in figures.items():
        tgt = mentions.get(num)
        if not tgt:
            continue
        para, para_parents = tgt
        src_list = fig_parents[-1]["children"] if fig_parents else root
        dst_list = para_parents[-1]["children"] if para_parents else root
        if src_list is dst_list:
            continue
        if fig in src_list:
            src_list.remove(fig)
            at = dst_list.index(para) + 1
            # CHE11: TWO TABLES NAMED BY ONE PARAGRAPH KEEP THEIR ORDER. `... shown in Table 4.2.
            # ... given in Table 4.3.` (CHE11L-ch04 p009): each went in straight after the
            # paragraph, so 4.3 landed before 4.2. A moved item follows those moved there first.
            if getattr(join_agent_text, "_CHEM", False):
                while at < len(dst_list) and dst_list[at].get("moved_from_printed_position"):
                    at += 1
            # HINDI: ...and it never goes in front of a lower-numbered figure already after the
            # paragraph. BIO11H-ch17's long paragraph (pp218-220) names 17.1 and 17.2; 17.1 is
            # printed in its section and stays after it, 17.2 is printed under 17.2.1 and was
            # moved in straight after the paragraph -- ahead of 17.1.
            elif re.search(r"[ऀ-ॿ]", para.get("body") or ""):
                def _numkey(x):
                    return tuple(int(v) for v in re.findall(r"\d+", x.get("number") or ""))
                while (at < len(dst_list) and dst_list[at].get("kind") == fig.get("kind")
                       and dst_list[at].get("number")
                       and _numkey(dst_list[at]) < _numkey(fig)):
                    at += 1
            dst_list.insert(at, fig)
            fig["moved_from_printed_position"] = True


def _assign_paths(root, book_base, chapter_num):
    """Number each piece's children 001, 002, … ; the path becomes the SK."""
    def rec(nodes, prefix):
        for i, n in enumerate(nodes, 1):
            path = f"{prefix}{i:03d}"
            n["path"] = path
            n["id"] = ct.stable_id(n["kind"], book_base, chapter_num, path)
            if n.get("children"):
                rec(n["children"], path + ".")
    rec(root, "")


def _drop_opener_contents(chapter_pages):
    """Re-label the opener's section-contents rail as furniture, not content.

    The chapter's own title page prints the chapter's section list in a narrow rail beside the
    opening prose. Those entries are the SAME strings as the section headings further in, so
    left as content the chapter begins with two stray lines that duplicate its own headings --
    and they reach search and read-along as though NCERT had written them twice. The schema is
    explicit that the opener's contents list belongs on the chapter row only.

    Matched against the chapter's real headings rather than by position, so a genuine marginal
    note on the opening page survives.
    """
    if not chapter_pages:
        return
    headings = set()
    for p in chapter_pages:
        for e in p["elements_in_reading_order"]:
            if e["role"] == "section_heading":
                headings.add(re.sub(r"[^a-z0-9]", "", (e.get("text") or "").lower()))
    # The rail is not always the headings verbatim. BIO11L ch05's rail wraps `5.8 Semi-technical
    # Description of a` / `Typical Flowering Plant`, and names 5.9 `Description of Some Important
    # Families` where the body heading is `5.9 Solanaceae`; all four lines matched no heading
    # and became content. So a numbered `n.m Title` entry in the rail is contents too, and so is
    # an unnumbered line hanging directly under one (its wrapped continuation).
    prev = None
    rail = sorted((e for e in chapter_pages[0]["elements_in_reading_order"]
                   if e["role"] in ("side_note", "contents_entry")),
                  key=lambda e: e["bbox_pt"][1])
    for e in rail:
        text = (e.get("text") or "").strip()
        key = re.sub(r"[^a-z0-9]", "", text.lower())
        hangs = (prev is not None and e["bbox_pt"][1] - prev["bbox_pt"][3] < 12
                 and e["bbox_pt"][0] >= prev["bbox_pt"][0] - 1)
        if (key and key in headings) or re.match(r"^\d+\.\d+\s+\S", text) or hangs:
            e["role"] = "contents_entry"      # in ct._FURNITURE -> never a node
            prev = e
        else:
            prev = None


def _title_lines_snapshot(layout):
    """The text layer's chapter titles, taken BEFORE the agent join rewrites them."""
    snap = {}
    for p in layout["pages"]:
        for e in p["elements_in_reading_order"]:
            if e["role"] == "chapter_title" and e.get("bbox_pt"):
                snap.setdefault(p["page_file"], []).append(
                    {k: e.get(k) for k in ("text", "runs", "line_boxes_pt", "bbox_pt",
                                           "bbox_sheet", "size_rel", "line_pitch_pt")})
    return snap


def _restore_title_lines(layout, snap):
    """`Chapter 2` and `Biological Classification` are two printed lines, in their own case.

    Two shapes of the same defect, both restored from the layer -- one element per printed
    title line, in the layer's case, small caps only where the layer measured them:
      * Class 11: the layer reads the opener's title as ONE two-line element, true-cased from
        its small capitals (`Chapter 2 Biological Classification`); A2 reads two blocks and the
        join paired the element with the second, so `CHAPTER 2` vanished and the title went out
        in plain capitals (BIO11L ch02 p010).
      * Class 12: the layer has two elements, `CHAPTER 3` and `REPRODUCTIVE HEALTH`; A2 reads one
        heading `CHAPTER 3 / REPRODUCTIVE HEALTH`, the join merged the elements, and the chapter
        number and title became ONE node (BIO12L ch03 p001).
    """
    def letters(s):
        # Devanagari kept: `शरीर द्रव तथा परिसंचरण` reduced to "" and the `keep` filter below
        # left A2's copy beside the restored line -- the title twice (BIO11H-ch15). A Latin
        # string has no Devanagari, so its key is unchanged.
        return re.sub(r"[^a-z0-9ऀ-ॿ]", "", (s or "").lower())

    for p in layout["pages"]:
        pieces = []                      # (text, bbox_pt, bbox_sheet, run, own measures)
        for s in snap.get(p["page_file"]) or []:
            bp, bs = s["bbox_pt"], s["bbox_sheet"] or s["bbox_pt"]
            sx = (bs[2] - bs[0]) / max(1e-6, bp[2] - bp[0])
            sy = (bs[3] - bs[1]) / max(1e-6, bp[3] - bp[1])

            def sheet(b, bp=bp, bs=bs, sx=sx, sy=sy):
                return [round(bs[0] + (b[0] - bp[0]) * sx, 4), round(bs[1] + (b[1] - bp[1]) * sy, 4),
                        round(bs[0] + (b[2] - bp[0]) * sx, 4), round(bs[1] + (b[3] - bp[1]) * sy, 4)]
            run0 = dict((s.get("runs") or [{}])[0])
            lbs = s.get("line_boxes_pt") or []
            m = re.match(r"(?is)^\s*((?:chapter|अध्याय)\s*\d+)\s+(.+?)\s*$", s["text"] or "")
            # PHY12 spells its number -- `Chapter One` (30pt) over `ELECTRIC CHARGES` / `AND
            # FIELDS` (48pt), one layer element of three lines. A2 reads two headings, the join
            # kept the title, and `Chapter One` vanished; the title printed at the label's 30pt
            # in a box filled with a panel colour that is hidden under the opener's band.
            m2 = re.match(r"(?is)^\s*(chapter\s+(?:one|two|three|four|five|six|seven|eight|nine|"
                          r"ten|eleven|twelve|thirteen|fourteen|fifteen))\s+(.+?)\s*$",
                          s["text"] or "")
            if m and len(lbs) == 2:
                for text, lb in ((re.sub(r"\s+", " ", m.group(1)), lbs[0]), (m.group(2), lbs[1])):
                    pieces.append((text, list(lb["bbox_pt"]), sheet(lb["bbox_pt"]), run0, {}))
            elif m2 and len(lbs) >= 2 and letters(lbs[0].get("text")) == letters(m2.group(1)):
                body_pt = float(p.get("body_text_size_pt") or 10.5)
                lb0 = list(lbs[0]["bbox_pt"])
                h0 = lb0[3] - lb0[1]
                pieces.append((re.sub(r"\s+", " ", m2.group(1)), lb0, sheet(lb0),
                               dict(run0, size=round(h0, 1)),
                               {"size_rel": round(h0 / body_pt, 2), "fill": None}))
                rest = lbs[1:]
                ub = [min(l["bbox_pt"][0] for l in rest), min(l["bbox_pt"][1] for l in rest),
                      max(l["bbox_pt"][2] for l in rest), max(l["bbox_pt"][3] for l in rest)]
                h1 = rest[0]["bbox_pt"][3] - rest[0]["bbox_pt"][1]
                own = {"size_rel": round(h1 / body_pt, 2), "fill": None}
                if len(rest) > 1:
                    own.update(line_count=len(rest), line_boxes_pt=rest,
                               line_pitch_pt=round(rest[1]["bbox_pt"][1] - rest[0]["bbox_pt"][1], 1))
                pieces.append((re.sub(r"\s+", " ", m2.group(2)).strip(), ub, sheet(ub),
                               dict(run0, size=round(h1, 1)), own))
            else:
                # A separate layer element keeps ITS OWN size: `CHAPTER 1` is set at 26pt under a
                # 30pt title (BIO12L ch01), and copying the merged element's size_rel gave the
                # chapter number the title's.
                own = {k: s[k] for k in ("size_rel", "line_pitch_pt") if s.get(k) is not None}
                # ...and ITS OWN LINES. `STRUCTURAL ORGANISATION IN / ANIMALS` is one element
                # printed on two lines (BIO11L ch07 p079); stamping it `line_count: 1` made the
                # renderer hold it to one line and shrink it to fit.
                if len(lbs) > 1:
                    own["line_count"] = len(lbs)
                    own["line_boxes_pt"] = lbs
                pieces.append((re.sub(r"\s+", " ", s["text"] or "").strip(), list(bp),
                               list(bs), run0, own))
        if len(pieces) < 2:
            continue
        whole = letters("".join(t for t, *_ in pieces))
        tail = letters("".join(t for t, *_ in pieces[1:]))
        els = p["elements_in_reading_order"]
        hit = next((i for i, e in enumerate(els) if e["role"] == "chapter_title"
                    and letters(e.get("text")) in (whole, tail)), None)
        if hit is None:
            continue
        e = els[hit]
        new = []
        for text, bp_, bs_, run0, own in pieces:
            # The title's face is the heading's own, not a mark inside it.
            new.append({**e, "text": text,
                        "runs": [{**run0, "t": text, "sc": bool(run0.get("sc")),
                                  "b": False, "i": False}],
                        "bbox_pt": bp_, "bbox": bs_, "bbox_sheet": bs_,
                        "line_count": 1, "line_boxes_pt": [{"bbox_pt": bp_, "text": text}],
                        **own})
        # any other title element on the page that one of the pieces now carries goes
        keep = [x for i, x in enumerate(els) if i != hit and not (
            x["role"] == "chapter_title" and letters(x.get("text"))
            and any(letters(x.get("text")) == letters(t) for t, *_ in pieces))]
        at = sum(1 for i in range(hit) if els[i] in keep)
        p["elements_in_reading_order"] = keep[:at] + new + keep[at:]


def _titles_before_opener_art(tree):
    """The chapter's titles open the tree, ahead of the opener's picture.

    The opener prints its artwork level with `CHAPTER 2`, so a reading order may list the
    picture first -- BIO12L ch02's A2 read does -- and chapter.json and chapter.md then opened
    on a captionless image, with the rail and `## CHAPTER 2` after it.
    """
    i = 0
    while i < len(tree) and tree[i].get("kind") == "figure":
        i += 1
    j = i
    while j < len(tree) and tree[j].get("kind") == "chapter_title":
        j += 1
    if i and j > i and len({n.get("page_file") for n in tree[:j]}) == 1:
        tree[:j] = tree[i:j] + tree[:i]


def _strip_repeated_heading(tree):
    """`SUMMARY Humans are ...` -> `Humans are ...` under a Summary heading.

    A2 reads a boxed summary as one block, heading included, while the text layer keeps the
    heading as its own element -- so BIO12L ch02's summary printed `SUMMARY` twice, once as
    the heading and once opening the paragraph.
    """
    for n in tree:
        if n.get("kind") not in ("summary", "exercises") or not n.get("children"):
            continue
        c = n["children"][0]
        if c.get("kind") not in ("para", "box"):
            continue
        body = c.get("body") or ""
        # (`\b` fails after a Devanagari vowel sign -- `सारांश` ends in one -- so a Hindi title
        # ends where no letter follows; a Latin title is matched as before)
        _end = (r"(?![\wऀ-ॿ])" if _DEVA.search(n.get("title") or "") else r"\b")
        m = re.match(r"^\s*%s%s[\s:.]*" % (re.escape(n.get("title") or "~"), _end), body, re.I)
        if not m or m.end() >= len(body):
            continue
        cut = m.end()
        body = body[cut:]
        marks = [dict(x, **{"from": x["from"] - cut, "to": x["to"] - cut})
                 for x in c.get("marks") or [] if x["from"] >= cut]
        c["body"] = body
        if c.get("marks") is not None:
            c["marks"] = marks
        c["body_md"] = ct.to_body_md(body, marks)
        c["sentences"] = ct.split_sentences(body)
        if c.get("terms"):
            c["terms"] = ct.terms_in(body, marks)


def chapter_title_of(pages, join_lines=False):
    for p in pages:
        els = [e for e in p["elements_in_reading_order"] if e["role"] == "chapter_title"]
        if join_lines:
            # CHE12 (`title_lines_join`): the opener's `Unit 4` badge is a label, not the title,
            # and a title set on two lines (`The d- and f-` / `Block Elements`, CHE12L-ch04)
            # comes as two elements -- each was taken alone, the first as the whole title.
            els = [e for e in els if not re.fullmatch(r"(?i)\s*(unit\s*)?\d{1,2}\s*(unit)?\s*",
                                                      e["text"])]
            joined = []
            for e in sorted(els, key=lambda e: (e.get("bbox_pt") or [0, 0])[1]):
                b = e.get("bbox_pt")
                if (joined and b and joined[-1][1]
                        and 0 <= b[1] - joined[-1][1][3] <= 0.6 * (b[3] - b[1])
                        and min(b[2], joined[-1][1][2]) > max(b[0], joined[-1][1][0])):
                    pb = joined[-1][1]
                    joined[-1] = (joined[-1][0] + " " + e["text"].strip(),
                                  [min(pb[0], b[0]), pb[1], max(pb[2], b[2]), b[3]])
                else:
                    joined.append((e["text"].strip(), b))
            titles = [t for t, _ in joined]
        else:
            titles = [e["text"].strip() for e in els]
        for t in titles:
            # `Chapter One` (PHY12) is the label, as `Chapter 2` is -- and so is the Hindi
            # books' `अध्याय 15` (BIO11H-ch15 came out titled `अध्याय 15`)
            if not re.match(r"^\s*(?:chapter|अध्याय)\s+(\d+|one|two|three|four|five|six|seven|"
                            r"eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen)\s*$",
                            t, re.I):
                return re.sub(r"(?i)^(?:chapter|अध्याय)\s*\d+\s*", "", t).strip()
    return ""


def _set_box_pt(e, box):
    """Move an element to `box` (points), carrying its sheet-fraction boxes along linearly."""
    old = e.get("bbox_pt")
    for key in ("bbox", "bbox_sheet"):
        fr = e.get(key)
        if not (old and fr and old[2] > old[0] and old[3] > old[1]):
            continue
        sx = (fr[2] - fr[0]) / (old[2] - old[0])
        sy = (fr[3] - fr[1]) / (old[3] - old[1])
        e[key] = [round(fr[0] + (box[0] - old[0]) * sx, 4), round(fr[1] + (box[1] - old[1]) * sy, 4),
                  round(fr[0] + (box[2] - old[0]) * sx, 4), round(fr[1] + (box[3] - old[1]) * sy, 4)]
    e["bbox_pt"] = [round(v, 1) for v in box]


def _fit_tables_to_agent_box(layout, chapter, steps_dir):
    """A table whose text-layer box stops short takes A2's box; the rows it lost go back to it.

    PHY12L ch01 p040's units table measured y 293-436pt in the layer, but prints to 494pt (A2
    read 286-500pt). Its last rows -- `linear / surface / volume` -- stayed behind as loose
    paragraphs, and the Points to Ponder list, which had swallowed the Remarks cell `positive
    charge` at 405pt, was drawn from there, over the table. A2's table box is taken (its page
    image is 200 dpi, so px x 0.36 = pt); layer leftovers inside it are dropped (the A2S grid
    holds those rows), and other blocks lose the lines they had inside it. Returns the count."""
    scale = 72.0 / 200.0
    fitted = 0
    for pi, page in enumerate(layout["pages"], 1):
        path = join_agent_text.best_a2_path(chapter, pi, steps_dir)
        if not path:
            continue
        try:
            blocks = join_agent_text.load_a2(path).get("blocks") or []
        except (OSError, ValueError):
            continue
        order = page["elements_in_reading_order"]
        for blk in blocks:
            bb = blk.get("bbox")
            if (blk.get("kind") or "").lower() != "table" or not (isinstance(bb, list) and len(bb) == 4):
                continue
            tb = [v * scale for v in bb]

            def frac_in(b):
                ix = min(b[2], tb[2]) - max(b[0], tb[0])
                iy = min(b[3], tb[3]) - max(b[1], tb[1])
                a = max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)
                return max(ix, 0) * max(iy, 0) / a
            tables = [e for e in order if e.get("role") == "table" and e.get("bbox_pt")
                      and frac_in(e["bbox_pt"]) > 0.5]
            if not tables:
                continue
            t = tables[0]
            tp = t["bbox_pt"]
            if tb[3] <= tp[3] + 2 and tb[1] >= tp[1] - 2:
                continue                                   # the layer box was already whole
            _set_box_pt(t, [min(tp[0], tb[0]), min(tp[1], tb[1]),
                            max(tp[2], tb[2]), max(tp[3], tb[3])])
            box = t["bbox_pt"]
            keep = []

            # CHE11: the table's FOOTNOTE under its measured rows is not a row. A2's table box
            # reached down over `*ppm (part per million); ** percentage by weight` and Table
            # 10.2 lost it (CHE11O-ch10 p009). The mark may be a plain letter set RAISED (Table
            # 11.3's `ᶜ Pauling scale;` is run `c`, script sup -- CHE11O-ch11 p009), and once a
            # marked piece opens the footnote LINE, every piece from that line down is footnote
            # (`IV oxidation state;` opens with a raised `IV`).
            def _foot_mark(e):
                rs = e.get("runs") or []
                return bool(re.match(r"\s*[*†‡ᵃᵇᶜᵈᵉᶠ]", e.get("text") or "")
                            or (rs and rs[0].get("script") == "sup"
                                and re.fullmatch(r"\s*[a-f]\s*", rs[0].get("t") or "")))
            _foot_y = None
            if chapter.startswith("CHE11"):
                _inbox = [e for e in order if e is not t and e.get("bbox_pt")
                          and e["bbox_pt"][1] >= tp[3] - 2 and frac_in(e["bbox_pt"]) >= 0.6
                          and e.get("text_source") not in ("a2-agent", "a2s-agent")]
                # (the box's bottom band only: `Densityᵈ/g cm` is a marked ROW label)
                _low = max((e["bbox_pt"][1] for e in _inbox), default=None)
                _ys = [e["bbox_pt"][1] for e in _inbox
                       if _foot_mark(e) and e["bbox_pt"][1] >= _low - 15]
                _foot_y = min(_ys) if _ys else None
            for e in order:
                b = e.get("bbox_pt")
                if (e is not t and b and (e.get("role") in ("paragraph", "list")
                                          or (chapter.startswith("CHE") and e.get("role") == "side_note"))
                        and e.get("a2_block_n") is None and not e.get("latex")
                        and e.get("text_source") not in ("a2-agent", "a2s-agent")
                        and frac_in(b) >= 0.6
                        and not (_foot_y is not None and b[1] >= _foot_y - 1.5)):
                    continue                                # a row of this table
                if (e is not t and b and e.get("line_boxes_pt") and e.get("role") != "table"
                        and frac_in(b) < 0.6):
                    # ...only lines UNDER the table, across as well as down: beside CHE11L-ch01
                    # p015's Proust table (left column) the right column's `oxygen which
                    # combine (i.e., 100 mL and` / `50 mL) bear a simple ratio of 2:1.` share
                    # its rows' height and were cut out of their paragraph (2026-11-06).
                    def under(ln):
                        lb = ln["bbox_pt"]
                        across = min(lb[2], box[2]) - max(lb[0], box[0])
                        return (box[1] <= (lb[1] + lb[3]) / 2 <= box[3]
                                and (not chapter.startswith("CHE")
                                     or across > 0.5 * max(lb[2] - lb[0], 1e-6)))
                    lines = [ln for ln in e["line_boxes_pt"] if not under(ln)]
                    if lines and len(lines) < len(e["line_boxes_pt"]):
                        e["line_boxes_pt"] = lines
                        e["line_count"] = len({round(ln["bbox_pt"][1]) for ln in lines})
                        _set_box_pt(e, [min(ln["bbox_pt"][0] for ln in lines),
                                        min(ln["bbox_pt"][1] for ln in lines),
                                        max(ln["bbox_pt"][2] for ln in lines),
                                        max(ln["bbox_pt"][3] for ln in lines)])
                keep.append(e)
            page["elements_in_reading_order"] = keep
            fitted += 1
    return fitted


# names a display's layer row prints that are not prose words
_MATH_WORDS = {"sin", "cos", "tan", "cot", "sec", "cosec", "log", "exp", "lim", "max", "min",
               "sinh", "cosh", "tanh", "arc"}


def _drop_equation_layer_twins(layout, chem=False, eqno_free=False):
    """Drop text-layer leftovers printed on a displayed equation's own lines; return the count.

    A2 gives an equation no text and A2S its LaTeX, so the layer's flattening of the same
    line stays behind as a paragraph: PHY12L ch01 p007 printed `F = 9 x 109 N` under the typeset
    `F = 9 x 10^9 N`. `join_agent_text`'s twin rule compares texts before A2S has written the
    equation's, so it cannot see these. A layer paragraph with no A2 block whose box lies at
    least half inside an equation's box, on the same lines, is that equation."""
    n = 0
    for page in layout["pages"]:
        order = page["elements_in_reading_order"]
        eqs = [e["bbox_pt"] for e in order if e.get("bbox_pt")
               and (e.get("a2_kind") == "equation" or e.get("latex"))]
        if not eqs:
            continue
        def inside(b, text):
            # ...or a CRUMB of it, `0 4` (the 4 and the subscript 0 of `4πε0`, p009), which
            # spans wider than the display: no word in it, and on the display's lines. Left in,
            # it opened the `(ii)` list below as an item and its tint covered the fraction.
            crumb = len(text) <= 12 and not re.search(r"[A-Za-z]{3}", text)
            for q in eqs:
                dy = min(b[3], q[3]) - max(b[1], q[1])
                dx = min(b[2], q[2]) - max(b[0], q[0])
                # (a crumb may sit just BESIDE the display: the stray `E` printed before
                # Eq. 1.16(a)/(b), p024, read `EE+q`)
                if dy > 0.5 * (b[3] - b[1]) and (dx > 0.3 * (b[2] - b[0]) or (crumb and dx > -30)):
                    return True
            return False
        twins = [e for e in order if e.get("role") in ("paragraph", "list", "side_note")
                 and e.get("bbox_pt") and not e.get("box_label")    # CHE12 `Solution` label
                 and e.get("a2_block_n") is None and not e.get("latex")
                 and e.get("a2_kind") != "equation"
                 and e.get("text_source") not in ("a2-agent", "a2s-agent")
                 # never a line of prose (`Flux through the Gaussian surface`, p034)
                 and len(re.findall(r"[A-Za-z]{3,}", e.get("text") or "")) < 4
                 and inside(e["bbox_pt"], (e.get("text") or "").strip())]
        # A DISPLAY IS EVERY FRAGMENT OF IT. The layer cuts a tall display into pieces -- the
        # integral's limits, `W`, the `r′` exponents (PHY12L ch02 p048, Eq. 2.7) -- and the
        # equation took ONE of them as its box: it was set in a 10pt strip, its integral spilled
        # onto `This, by definition ...` and the other pieces printed as stray letters. A wordless
        # layer fragment sharing rows with a display joins it -- its box grows over the piece,
        # and the piece leaves the page -- until nothing more touches it.
        disp = [e for e in order if e.get("latex") and e.get("bbox_pt")]
        # CHEMISTRY: A DISPLAY IS EVERY LAYER PIECE IN ITS A2 BOX THAT SAYS ITS WORDS. A2S's
        # LaTeX landed on one fragment -- `Mass % of an element =` took a 75pt box, its fraction
        # `mass of that element in the compound x 100 / molar mass of the compound` stayed
        # behind, and the display was set squeezed in the fragment's box and ran into the next
        # column (CHE11L-ch01 p019, 2026-11-06). A piece centred inside the display's A2 box
        # whose words and numbers are 85% the display's own is that display: it leaves the
        # page and the display's box grows over it.
        if chem:
            # CHE12 (`eqno_free`) counts digits one by one: the layer splits `p₁⁰` as `p1 0`,
            # the display's text holds `p10` (CHE12L-ch01 p010, Eq. 1.16's row)
            _tk = lambda s_: collections.Counter(re.findall(  # noqa: E731
                r"[A-Za-z]+|\d" if eqno_free else r"[A-Za-z]+|\d+", s_ or ""))
            for q in disp:
                ab = q.get("a2_box_pt")
                if not ab:
                    continue
                have_q = _tk(q.get("text"))
                qb = list(q["bbox_pt"])
                for e in order:
                    b = e.get("bbox_pt")
                    if (e is q or not b or e.get("latex") or any(e is t for t in twins)
                            or e.get("box_label")
                            or e.get("role") not in ("paragraph", "list", "side_note")):
                        continue
                    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                    if not (ab[0] - 2 <= cx <= ab[2] + 2 and ab[1] - 2 <= cy <= ab[3] + 2):
                        continue
                    # CHE12 (`eqno_free`): the layer copy carries the display's NUMBER, which
                    # its LaTeX does not -- `= Moles of solute (1.8) Volume of solution in
                    # litre` scored 80% and stayed under Eq. 1.8 (CHE12L-ch01 p004)
                    need = _tk(re.sub(r"\(\d+\.\d+[a-z]?\)", " ", e.get("text") or "")
                               if eqno_free else e.get("text"))
                    tot = sum(need.values())
                    if tot and sum((need & have_q).values()) >= 0.85 * tot:
                        twins.append(e)
                        qb = [min(qb[0], b[0]), min(qb[1], b[1]), max(qb[2], b[2]), max(qb[3], b[3])]
                # ...and the DEPTH A2 saw it print at: `Moles of hydrogen = 4.07 g/1.008 g`
                # and its two rows were set in their 22pt layer fragment, crushed into each
                # other, where the book gives them 115pt (p019). The box grows to A2's, across
                # the display's own column, and stops short of every other text block in it.
                yb = [min(qb[1], ab[1]), max(qb[3], ab[3])]
                for e in order:
                    b = e.get("bbox_pt")
                    if (e is q or not b or any(e is t for t in twins) or e.get("role") in (
                            "figure", "page_furniture", "page_number", "running_header",
                            "reprint_line") or not (e.get("text") or "").strip()):
                        continue
                    if min(b[2], qb[2]) - max(b[0], qb[0]) <= 4:
                        continue                      # another column
                    if b[3] <= (qb[1] + qb[3]) / 2:
                        yb[0] = max(yb[0], b[3] + 1)
                    elif b[1] >= (qb[1] + qb[3]) / 2:
                        yb[1] = min(yb[1], b[1] - 1)
                if yb[1] - yb[0] > qb[3] - qb[1]:
                    qb = [qb[0], min(qb[1], yb[0]) if yb[0] <= qb[1] else qb[1],
                          qb[2], max(qb[3], yb[1])]
                    qb[1] = max(qb[1], yb[0])
                if qb != q["bbox_pt"]:
                    _set_box_pt(q, qb)
            # ...AND A LAYER COPY JUST BESIDE A DISPLAY WHOSE BOX A2 SET OFF ITS LINES. A2 put
            # (2.11)'s box on blank space under it (CHE11L-ch02 p018): A2S read the display, but
            # the layer's crumbs of it -- `m r n h`, `n = 1,2,3..... (2.11)` -- lay outside both
            # boxes and printed beside the typeset display. A wordless piece in the display's
            # column, within 40pt of it, whose every letter and digit the display (with its
            # number) holds, is that display.
            _ch = lambda s_: collections.Counter(re.findall(r"[A-Za-z0-9]", s_ or ""))
            for q in disp:
                qb = q["bbox_pt"]
                have_c = _ch((q.get("text") or "") + " " + (q.get("equation_number") or ""))
                for e in order:
                    b = e.get("bbox_pt")
                    if (e is q or not b or e.get("latex") or any(e is t for t in twins)
                            or e.get("role") not in ("paragraph", "list", "side_note")
                            or e.get("a2_block_n") is not None
                            or e.get("text_source") in ("a2-agent", "a2s-agent")
                            or len(re.findall(r"[A-Za-z]{3,}", e.get("text") or "")) >= 2):
                        continue
                    if min(b[2], qb[2]) - max(b[0], qb[0]) <= 0.3 * (b[2] - b[0]):
                        continue                      # not the display's column
                    if max(qb[1] - b[3], b[1] - qb[3]) > 40:
                        continue
                    need = _ch(e.get("text"))
                    if sum(need.values()) >= 2 and not (need - have_c):
                        twins.append(e)

        def _gap(b, qb):
            # vertical distance from a fragment's middle to a display's box (0 inside it)
            cy = (b[1] + b[3]) / 2
            return 0.0 if qb[1] <= cy <= qb[3] else min(abs(cy - qb[1]), abs(cy - qb[3]))
        for q in disp:
            grew = True
            while grew:
                grew = False
                qb = q["bbox_pt"]
                for e in order:
                    b = e.get("bbox_pt")
                    if (e is q or not b or any(e is t for t in twins) or e.get("latex")
                            or e.get("role") not in ("paragraph", "list", "side_note")
                            or e.get("a2_block_n") is not None
                            or e.get("text_source") in ("a2-agent", "a2s-agent")
                            or len([w for w in re.findall(r"[A-Za-z]{3,}", e.get("text") or "")
                                    if w.lower() not in _MATH_WORDS]) >= 2):
                        continue
                    dy = min(b[3], qb[3]) - max(b[1], qb[1])
                    dx = min(b[2], qb[2] + 40) - max(b[0], qb[0] - 40)
                    # a display's own row just above or below (MathType sets `E = Ex(t) = ...`
                    # 6pt over the bracket pieces the display was placed on, ch08 p212)
                    t_ = e.get("text") or ""
                    if (dy <= 0 and dx > 0 and ("=" in t_ or re.search(r"[-]", t_))
                            and -dy < 0.6 * (b[3] - b[1])):
                        dy = 0.31 * min(b[3] - b[1], qb[3] - qb[1]) + 0.01
                    # ...only the NEAREST display's: grown over the B display's first row, the E
                    # display above it (PHY12L ch08 p212) left B a sliver set in 5pt type
                    # A fragment inside a display's A2 box is that display's; otherwise the
                    # nearest display's. Grown first, the E display took the B display's
                    # `B = By(t) = ...` row (ch08 p212).
                    cy_ = (b[1] + b[3]) / 2
                    inside = lambda o: bool(o.get("a2_box_pt")
                                            and o["a2_box_pt"][1] <= cy_ <= o["a2_box_pt"][3])
                    if not inside(q):
                        if any(o is not q and (inside(o) or _gap(b, o["bbox_pt"]) < _gap(b, qb))
                               for o in disp):
                            continue
                    if dy > 0.3 * min(b[3] - b[1], qb[3] - qb[1]) and dx > 0:
                        twins.append(e)
                        qb = [min(qb[0], b[0]), min(qb[1], b[1]), max(qb[2], b[2]), max(qb[3], b[3])]
                        grew = True
                if grew:
                    _set_box_pt(q, qb)
        # A LAYER COPY OF WHAT A2/A2S ALREADY SAY, LYING ON THEM. Example 4.3's solution (PHY12L
        # ch04 p113) is one A2S aligned display; the layer's `Solution Using Eq. (4.5) we find r
        # = m v / (qB) = 9 ×10–31 kg ...` stayed as two paragraphs under it and every line
        # printed twice. Words do not protect such a block: one whose words and numbers are
        # nearly all in the page's agent text and displays, and which lies mostly under them,
        # is a copy. A layer block saying anything new is kept.
        sup = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
        tok = lambda s: collections.Counter(
            re.findall(r"[A-Za-z]+|\d+", (s or "").translate(sup)))
        src = [e for e in order if e.get("bbox_pt") and not any(e is t for t in twins)
               and (e.get("latex") or e.get("text_source") in ("a2-agent", "a2s-agent"))]
        have = collections.Counter()
        for e in src:
            have += tok(e.get("text"))
        eq_ns = {e.get("a2_block_n") for e in order if e.get("latex")} - {None}
        for e in order:
            b = e.get("bbox_pt")
            if (not b or any(e is t for t in twins) or e.get("latex")
                    or e.get("role") not in ("paragraph", "list")
                    # (a layer copy may carry the block number of the display it copies)
                    or (e.get("a2_block_n") is not None and e["a2_block_n"] not in eq_ns)
                    or e.get("text_source") in ("a2-agent", "a2s-agent")
                    # a caption is never a copy: Fig. 4.7's lost all but its last line
                    or re.match(r"\s*(FIGURE|TABLE|Fig\.|Fig(?=\s*\d+\.\d+\s*:))\s*\d", e.get("text") or "")):
                continue
            need = tok(e.get("text"))
            total = sum(need.values())
            # A SHORT LAYER COPY BESIDE ITS DISPLAY. A2's box for a display is an estimate, often
            # a line off, so the layer's own flattening of the display's first or last row lies
            # just OUTSIDE it: `Hydrogen + Oxygen → Water` over the typeset array, `2g 32g 34g`
            # under it, `31 122` under `31.122` (CHE11L-ch01 p015, p013, 2026-11-06). At most two
            # lines, within 1.5 lines of a display in its column, and its words and numbers an
            # UNBROKEN, IN-ORDER run of that display's own -- the mark of a copy, never of prose.
            if chem and total >= 2 and len(e.get("line_boxes_pt") or [0]) <= 2:
                seq = re.findall(r"[A-Za-z]+|\d+", (e.get("text") or "").translate(sup))
                lh = max(b[3] - b[1], 1e-6) / max(len(e.get("line_boxes_pt") or [0]), 1)
                for q in disp:
                    qb = q["bbox_pt"]
                    across = min(b[2], qb[2]) - max(b[0], qb[0])
                    gap = max(qb[1] - b[3], b[1] - qb[3], 0)
                    if across <= 0 or gap > 1.5 * lh:
                        continue
                    qs = re.findall(r"[A-Za-z]+|\d+", (q.get("text") or "").translate(sup))
                    if any(qs[k:k + len(seq)] == seq for k in range(len(qs) - len(seq) + 1)):
                        twins.append(e)
                        break
                if any(e is t for t in twins):
                    continue
            if total < 3 or sum((need & have).values()) < 0.85 * total:
                continue
            area = max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)
            under = sum(max(0, min(b[2], q["bbox_pt"][2]) - max(b[0], q["bbox_pt"][0]))
                        * max(0, min(b[3], q["bbox_pt"][3]) - max(b[1], q["bbox_pt"][1]))
                        for q in src)
            if under >= 0.6 * area:
                twins.append(e)
        # a CHE12 panel label (`Solution` beside a display) is never a twin of it
        twins = [t for t in twins if not t.get("box_label")]
        if twins:
            page["elements_in_reading_order"] = [e for e in order
                                                 if not any(e is t for t in twins)]
            n += len(twins)
    return n


def build(book_id, chapter_num, use_agent=True, lang=None):
    global _bare_roman
    lang = lang or book_lang(book_id)        # "EN", or "HI" for the Hindi edition (BIO11H)
    _bare_roman = book_id.startswith("CHE")
    layout = extract_mod.extract(book_id, chapter_num)
    chapter = f"{book_id}-ch{chapter_num:02d}"
    join_stats = layout_stats = special_stats = None
    title_snap = _title_lines_snapshot(layout)
    if use_agent:
        steps = os.path.join(ROOT, "steps")
        # Figures BEFORE words: the text join would otherwise claim a figure's panel letters as
        # followers of its caption (see `apply_agent_figures`).
        src = layout.get("source_pdf")
        split_stats = join_agent_text.repair_cross_column_blocks(layout)
        fig_stats = join_agent_text.apply_agent_figures(
            layout, chapter, steps_dir=steps,
            pdf_path=src if not src or os.path.isabs(src) else os.path.join(ROOT, src))
        _labels = (_snapshot_box_labels(layout)
                   if getattr(design_lib.design_for(book_id), "title_lines_join", False) else None)
        join_stats = join_agent_text.apply_agent_text(layout, chapter, steps_dir=steps)
        if _labels:
            _restore_box_labels(layout, _labels)
        join_stats["figures"] = fig_stats
        join_stats["cross_column"] = split_stats
        # The layout join runs AFTER the text join, because it matches numbered elements on
        # `a2_block_n` -- which the text join is what writes.
        layout_stats = (join_agent_layout.apply_agent_layout(layout, chapter, steps_dir=steps)
                        if design_lib.a2l_join(book_id) else
                        {"pages": len(layout["pages"]), "skipped": "a2l_join off for this book"})
        # A2S last: it needs `a2_block_n`, which the text join writes, and it overrides the
        # geometry-derived table grid with the agent's transcription where one exists.
        if getattr(design_lib.design_for(book_id), "title_lines_join", False):
            _unswap_equation_pairs(layout, chapter, steps)
        special_stats = join_agent_special.apply_agent_special(layout, chapter, steps_dir=steps)
        if not design_lib.is_measured(book_id):
            special_stats["equation_twins_dropped"] = _drop_equation_layer_twins(
                layout, chem=book_id.startswith("CHE"),
                eqno_free=bool(getattr(design_lib.design_for(book_id), "title_lines_join", False)))
            special_stats["tables_fitted"] = _fit_tables_to_agent_box(layout, chapter, steps)
        _restore_title_lines(layout, title_snap)

    subject, klass, edition = design_lib.parse_book_id(book_id)
    book_base = f"{subject}{klass}"
    _tj = bool(getattr(design_lib.design_for(book_id), "title_lines_join", False))
    if book_base == "CHE11":
        _split_summary_heading(layout, label=r"SUMMARY|Summary", dedupe=True)
    if _tj:
        _split_objectives_heading(layout)
        _split_summary_heading(layout)
        if book_id.startswith("CHE12O"):
            # CHE12L ch01/ch08 (published) share the loss; held for the user's decision
            _split_summary_box(layout)
        _drop_absorbed_fragments(layout)
        _restore_a2_headings(layout, f"{book_id}-ch{chapter_num:02d}")
        if book_id.startswith("CHE12O"):
            _rejoin_split_title(layout, f"{book_id}-ch{chapter_num:02d}")
    title = chapter_title_of(layout["pages"], join_lines=_tj)

    unit_pages, chapter_pages = split_unit_pages(layout, same_page_title=_tj)
    _drop_opener_contents(chapter_pages)
    # The title is read from the CHAPTER's own pages, never the whole file. The unit opener
    # carries `Unit 1` as a `chapter_title` at 4x body size, so scanning every page made the
    # chapter's title come out as "Unit 1" -- the unit's name filed as the chapter's.
    title = chapter_title_of(chapter_pages, join_lines=_tj) or title
    if not title:
        # A textless page carries no `chapter_title` element. The agent read the page, so its
        # first real heading is the chapter's name -- measured on BIO12L ch01, a pure A4 scan
        # whose title came out empty and whose folder was therefore named `ch01_chapter`.
        for _pg in chapter_pages[:2]:
            for _e in _pg["elements_in_reading_order"]:
                _t = (_e.get("text") or "").strip()
                if (_e.get("text_source") == "a2-agent"
                        and _e["role"] in ("section_heading", "chapter_title")
                        and _t and not re.match(r"^\s*\d+\.\d", _t) and len(_t) < 70):
                    title = re.sub(r"(?i)^(?:chapter|अध्याय)\s*\d+\s*", "", _t).strip()
                    break
            if title:
                break
    if not title:
        # No `chapter_title` element exists on a textless page. The agent read the page, so its
        # first heading block is the chapter's name -- measured on BIO12L ch01, which is a pure
        # A4 scan and whose title is otherwise empty.
        for pg in chapter_pages[:2]:
            for e in pg["elements_in_reading_order"]:
                if e.get("text_source") != "a2-agent":
                    continue
                t = (e.get("text") or "").strip()
                if (e["role"] in ("section_heading", "chapter_title")
                        and t and not re.match(r"^\s*\d+\.\d", t) and len(t) < 70):
                    title = re.sub(r"(?i)^(?:chapter|अध्याय)\s*\d+\s*", "", t).strip()
                    break
            if title:
                break
    blocks = collapse_lists(stitch_across_pages(collect_blocks(
        chapter_pages, two_col=not design_lib.is_measured(book_id), head_first=_tj,
        foot_letters=book_base == "CHE11"),
        question_stops=_tj))
    tree = build_tree(blocks, book_base, chapter_num)
    if _tj:
        _drop_echo_titles(tree)
        # a title set on two lines is two `chapter_title` nodes, each printed as a heading
        # (`## The d- and f-`, `## Block Elements`, CHE12L-ch04): the joined title says it
        _tt = re.sub(r"\s+", " ", title or "").strip()
        tree[:] = [n for n in tree if not (
            n.get("kind") == "chapter_title" and _tt
            and (re.sub(r"\s+", " ", n.get("body") or n.get("title") or "").strip() or _tt) != _tt
            and re.sub(r"\s+", " ", n.get("body") or n.get("title") or "").strip() in _tt)]
    _titles_before_opener_art(tree)
    _strip_repeated_heading(tree)

    folios = [p["printed_page_number"] for p in chapter_pages
              if isinstance(p.get("printed_page_number"), int)]
    reprint = next((p.get("imprint") for p in layout["pages"] if p.get("imprint")), None)
    if reprint:
        reprint = re.sub(r"(?i)^reprint\s+", "", reprint).strip()
    else:
        # AN IMAGE-ONLY CHAPTER PRINTS ITS IMPRINT TOO -- we just cannot read it, because there
        # is no text layer to read it from. The book's own imprint for this edition is known
        # from the measured design, so it is used and MARKED as inferred rather than left null
        # and silently stamped onto a row as if it had been read off the page.
        # `Design.imprint` is shadowed by the furniture dict of the same name in the
        # design table, so the mapping is read directly rather than through the method.
        reprint = (design_lib.design_for(book_id)
                   .imprint_by_edition.get(edition))
        reprint_inferred = True

    # ONE TREE FOR THE WHOLE FILE. The unit's nodes are built on their own paths (so their
    # ids never collide with the chapter's) and marked `belongs: "unit"`, then placed ahead of
    # the chapter's in binding order. A consumer walks one tree; the export routes by the tag.
    unit_nodes = (build_tree(collapse_lists(stitch_across_pages(collect_blocks(unit_pages))),
                             book_base, 0) if unit_pages else [])
    _walk(unit_nodes, lambda n, _p: n.update(belongs="unit"))

    doc = {
        "book": book_base,
        "book_id": book_id,
        "edition": EDITION_NAME[edition],
        "grade": int(klass),
        "subject": SUBJECT_WORD[subject],
        "lang": lang,
        "reprint": reprint,
        "reprint_inferred": bool(locals().get("reprint_inferred")),
        "ncert_file": None,
        "design_key": layout.get("design_key"),
        "sheet_pt": layout.get("sheet_pt"),
        "source_pdf": layout["source_pdf"],
        "chapter": {
            "id": ct.stable_id("chapter", book_base, chapter_num, "META"),
            "number": chapter_num,
            "title": title,
            "unit": unit_number(unit_pages),
            "pages": [min(folios), max(folios)] if folios else None,
        },
        "pages": [{
            "page_file": p["page_file"],
            "printed": p.get("printed_page_number"),
            "page_side": p.get("page_side"),
            "size_pt": p.get("sheet_pt"),
            "header": _running_head(p, book_id)[0],
            # Where the running head printed. Its box runs from the folio to the far end of
            # the line, so the head sits at the box's OUTER end: the right on a verso
            # (`Biology` ends at x 550.6 on p004), the left on a recto. Without it the head was
            # placed at a fixed 34% across every verso, mid-page.
            "header_bbox": _running_head(p, book_id)[1],
            "footer": p.get("imprint"),
            # ...where and in what type the imprint prints: Class 12 sets `Reprint 2026-27` in
            # Arial 8pt at y 0.971, centred; the render set it in Bookman 12mm off the foot.
            "imprint": next(({"bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])],
                              "style": _run_style(e)}
                             for e in p["elements_in_reading_order"]
                             if e["role"] == "reprint_line" and (e.get("bbox_sheet") or e.get("bbox"))),
                            None),
            "has_text_layer": p.get("has_text_layer"),
            "sheet_pt": p.get("sheet_pt"),
            "sheet_aspect": p.get("sheet_aspect"),
            "geometry_source": p.get("geometry_source"),
            "text_source": p.get("text_source"),
            # The page's OWN artwork -- the chapter-opening page's green panel and its QR code
            # are cut like any other asset, and the renderer needs them from chapter.json alone.
            # The opener's section-contents rail: rendered in the margin, never part of the
            # readable content stream. Kept on the PAGE record for exactly that reason -- the
            # schema says the opener's contents list belongs to the chapter/page rows, and a
            # renderer still has to draw it where the book prints it.
            # FURNITURE A2L MEASURED, carried through so a renderer can draw a page it has
            # no hand-measured design for.
            #
            # `book_design.py` holds the six designs that were measured page by page, and the
            # renderer draws Class 11's header band, folio tab and foot band from it. Books
            # outside that set -- every scan, and every subject not yet measured -- got NO
            # furniture at all: Class 12 ch01 rendered 23 sheets with no running head and no
            # page number, because nothing in the pipeline knew what they looked like.
            #
            # A2L measures exactly that, per page, off the image: the band's rectangle and
            # fill, the folio block and its ink, where the running head sits and what it
            # says. Carrying it here means a measured page can be drawn correctly even when
            # its book has no design entry -- which is the whole point of having the agent.
            "furniture": [
                {"kind": e.get("furniture") or e.get("layout_role"),
                 "bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e.get("bbox") or [])],
                 "fill": e.get("fill") or e.get("layout_fill"),
                 "text": (e.get("text") or "").strip() or None,
                 "color": e.get("text_color") or e.get("layout_text_color"),
                 "size_rel": e.get("size_rel"),
                 # a sideways label (`EXAMPLE 1.1` on PHY12's Example strip): its turn and type
                 **({"rotate": e["rotate"], "style": e.get("style")} if e.get("rotate") else {})}
                for e in p["elements_in_reading_order"]
                if e.get("role") == "page_furniture" and (e.get("bbox_sheet") or e.get("bbox"))
            ] or None,
            "contents_rail": _merge_split_rail([
                {"text": e.get("text", ""),
                 "bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])],
                 # As printed: each entry its number and title, the title hung at its measured
                 # indent, in the rail's own type (Class 12: black Bookman italic 10pt in a
                 # peach box, not Class 11's blue 8.6pt).
                 "items": _rail_items(e.get("text", "")),
                 "indent_pt": _rail_indent(e),
                 "style": _rail_style(e),
                 # the entry's NUMBER weight when it differs from its title's (PHY11: bold `1.1`)
                 **({"num_b": e["num_b"]} if e.get("num_b") is not None else {}),
                 # ...and its slant (BIO11H: upright `15.1`, italic `रुधिर`)
                 **_rail_num_slant(e)}
                for e in p["elements_in_reading_order"]
                if e["role"] == "contents_entry"],
                keep_closers=not design_lib.is_measured(book_id)) or None,
            # THE BOOK'S OWN DECORATION AND TYPE, measured off the page (see
            # `extract_page_layout.page_decor`): panels, bands, boxes, tints and rules in paint
            # order, and the running head's and folio's face, size and colour.
            "decor": p.get("decor"),
            "header_style": next((_run_style(e, words=True) for e in p["elements_in_reading_order"]
                                  if e["role"] == "running_header"), None),
            # ...the one in the head or foot band first: PHY12L ch04 p113 also typed a small `113`
            # three-quarters down the page a page number, and the folio was drawn there at 6pt
            "folio": next(({"bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])],
                            "style": _run_style(e)}
                           for e in sorted((e for e in p["elements_in_reading_order"]
                                            if e["role"] == "page_number"),
                                           key=lambda e: 0 if (e["bbox"][1] > 0.85
                                                               or e["bbox"][3] < 0.15) else 1)),
                          None),
            # FURNITURE IS A BAND, A TAB OR A MOTIF -- NEVER MOST OF THE PAGE.
            #
            # Every page of the Class 12 scan carried an "i00N_header2.png" covering 88.4% of
            # the sheet, classified as `header art`. It is not art: it is a scan of nearly the
            # whole page, text and all. Drawn as a background with the live text rendered on
            # top, every page showed its own prose TWICE, offset and overlapping -- which is
            # unreadable and also hides that the real text is correct underneath.
            #
            # An external review predicted this exactly: "almost full-page areas are
            # classified as header art ... if those crops include original text, restoring the
            # missing assets could place scanned text underneath newly rendered text."
            #
            # A header band is a strip; a folio is a tab; a motif is a corner. None of them
            # covers a third of the page. Anything that does is a page scan, and on a page
            # that also sets live text it must not be drawn.
            "art": [{"kind": e.get("furniture"),
                     "z": e.get("z"),
                     "file": f"figures/{e['furniture_file']}",
                     "bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])]}
                    for e in p["elements_in_reading_order"]
                    if e["role"] == "page_furniture" and e.get("furniture_file")
                    and (e.get("furniture") == "page ground"
                         or (e.get("furniture") in ("header art", "qr code", "ornament")
                             and _is_furniture_sized(e, p)))] or None,
            # WHICH PART OF THE BOOK THIS PAGE BELONGS TO.
            # The source file holds both: Class 11 ch01's PDF is the Unit 1 opener, the Ernst
            # Mayr biography, then the 7 chapter pages. All 9 are pages of this file and all 9
            # get rendered; the tag is what routes them to UNIT# rows rather than CH# rows on
            # export. Listing only the chapter's 7 made the render 2 sheets short and
            # renumbered every folio after them.
            "belongs": "unit" if p in unit_pages else "chapter",
            # WHAT KIND OF PAGE THIS IS -- stated as data, so the renderer never has to guess.
            #
            # It used to infer "is this an opener?" from whether a header-art crop existed.
            # That is a fact about OUR PIPELINE, not about the book: the Unit 1 opener has no
            # such crop so it was drawn as an ordinary page, with a header band and a running
            # head the book does not print; and on the Class 12 scan every page had art
            # detected, so all 22 sheets were drawn as chapter openers.
            #
            # The three designs are genuinely different pages:
            #   unit_opener     a full-bleed panel, the unit number set ~4x body, the chapter
            #                   list in a side panel. NO running head, NO folio.
            #   chapter_opener  the chapter banner, number and title, the contents rail.
            #                   NO running head.
            #   ordinary        header band, running head, folio tab, foot bar.
            "page_kind": (
                "unit_opener" if p in unit_pages and p is unit_pages[0]
                else "unit_page" if p in unit_pages
                else "chapter_opener" if p is chapter_pages[0]
                else "ordinary"),
        } for p in (unit_pages + chapter_pages)],
        "unit_pages": [p["page_file"] for p in unit_pages],
        # THE UNIT PAGES ARE CONTENT, THEY JUST BELONG TO THE BOOK AND NOT THIS CHAPTER.
        # Dropping them entirely cost 95 words -- the whole Unit 1 opener and the whole Ernst
        # Mayr biography box, which is exam material ("the Darwin of the 20th century"). They
        # are kept as their own small tree so they can be rendered and stored under
        # BOOK#<book>#<lang> / UNIT#<n>, which is where the schema puts them.
        # `unit_tree` is kept as a VIEW for consumers that want the unit alone; the real
        # tree below holds every node of the file so one walk covers the whole source.
        "unit_tree": build_tree(
            collapse_lists(stitch_across_pages(collect_blocks(unit_pages))),
            book_base, 0) if unit_pages else [],
        "unit_page_records": [{
            "page_file": p["page_file"],
            "printed": p.get("printed_page_number"),
            "page_side": p.get("page_side"),
            "footer": p.get("imprint"),
            # FURNITURE IS A BAND, A TAB OR A MOTIF -- NEVER MOST OF THE PAGE.
            #
            # Every page of the Class 12 scan carried an "i00N_header2.png" covering 88.4% of
            # the sheet, classified as `header art`. It is not art: it is a scan of nearly the
            # whole page, text and all. Drawn as a background with the live text rendered on
            # top, every page showed its own prose TWICE, offset and overlapping -- which is
            # unreadable and also hides that the real text is correct underneath.
            #
            # An external review predicted this exactly: "almost full-page areas are
            # classified as header art ... if those crops include original text, restoring the
            # missing assets could place scanned text underneath newly rendered text."
            #
            # A header band is a strip; a folio is a tab; a motif is a corner. None of them
            # covers a third of the page. Anything that does is a page scan, and on a page
            # that also sets live text it must not be drawn.
            "art": [{"kind": e.get("furniture"),
                     "z": e.get("z"),
                     "file": f"figures/{e['furniture_file']}",
                     "bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])]}
                    for e in p["elements_in_reading_order"]
                    if e["role"] == "page_furniture" and e.get("furniture_file")
                    and (e.get("furniture") == "page ground"
                         or (e.get("furniture") in ("header art", "qr code", "ornament")
                             and _is_furniture_sized(e, p)))] or None,
        } for p in unit_pages],
        "tree": _tagged(unit_nodes, tree),
        "text_join": join_stats,
        "layout_join": layout_stats,
        "special_join": special_stats,
    }
    # A PAGE THE BOOK TURNS (lib/page_turn: CHE11O ch03 Fig. 3.1 / 3.3, /Rotate 90 in the PDF):
    # the exact HTML shows it turned, as the PDF does. Only such pages get the field.
    from lib import page_turn
    _turns = page_turn.turned_pages(page_turn.resolve(layout["source_pdf"]))
    for _pg in doc["pages"] if _turns else []:
        try:
            _pn = (_pg["pdf_page"] + 1 if isinstance(_pg.get("pdf_page"), int)
                   else int(str(_pg.get("page_file"))))
        except (TypeError, ValueError):
            continue
        if _turns.get(_pn):
            _pg["turn"] = _turns[_pn]
    if use_agent:
        join_agent_structure.apply_agent_structure(
            doc, layout, chapter, steps_dir=os.path.join(ROOT, "steps"))
    return doc, layout


# A QUESTION'S OPTIONS ARE ALTERNATIVES, NOT A SENTENCE.
#
# Question 7 prints three sequences to compare, one per row; question 9 prints five terms
# to define. Run together on one line -- "(a) Species Order Phylum Kingdom (b) Genus
# Species Order Kingdom (c) ..." -- they stop being alternatives a reader can compare,
# which is the entire point of the question. The book sets them on separate lines and so
# does the Markdown.
# (`(क)` ... `(च)`: the Hindi books' part letters, `_DEV_PARTS`; Latin text never matches.)
_PART = re.compile(r"\s*(\((?:[a-h]|i{1,3}|iv|v|vi{0,3}|ix|x|[कखगघङचछजझअबसदयरलवशषह])\))\s*")

def _split_parts(nn, _p):
    if nn.get("kind") != "question" or nn.get("parts"):
        return
    body = nn.get("body") or ""
    bits = _PART.split(body)
    if len(bits) < 5:                       # fewer than two labelled options
        return
    labels = [bits[i] for i in range(1, len(bits) - 1, 2)]
    # Only split a genuine run: (a)(b)(c) or (i)(ii)(iii), in order, starting at the first.
    if labels[0] not in ("(a)", "(i)", "(क)", "(अ)"):
        return
    stem = bits[0].strip()
    # A part starts only at the NEXT label of the first label's own series. In a match-the-
    # following question `(a) Operculum (i) Ctenophora` is ONE row -- the (i) is the second
    # column -- and splitting on every label printed the two columns as sixteen parts.
    parts, cur = [], None
    for i in range(1, len(bits) - 1, 2):
        txt = (bits[i + 1] or "").strip()
        mk = bits[i].strip("()")
        if parts and cur is not None and mk not in _next_markers(cur):
            parts[-1]["body"] += f" {bits[i]} {txt}".rstrip()
            parts[-1]["body_md"] = parts[-1]["body"]
            continue
        if txt:
            cur = mk
            parts.append({"body": f"{bits[i]} {txt}", "body_md": f"{bits[i]} {txt}",
                          "marks": []})
    # HINDI: A QUESTION MAY OPEN ON ITS FIRST PART. BIO11H-ch18's exercises 7 and 9 print
    # `7. (अ) ... कीजिए।` / `(ब) ...` with no lead-in (the English twin's 9 has `Answer the
    # following:`); with no stem they stayed one paragraph, `(अ) ... (ब) ...` run together. The
    # parts are split under an empty stem, each keeping its own marks (`Na`+sup `+`).
    hi_open = not stem and _DEVA.search(body)
    if len(parts) < 2 or (not stem and not hi_open):
        return
    if hi_open:
        pos = 0
        for p in parts:
            at = body.find(p["body"], pos)
            if at < 0:
                continue
            z = at + len(p["body"])
            p["marks"] = [dict(m, **{"from": m["from"] - at, "to": m["to"] - at})
                          for m in nn.get("marks") or [] if m["from"] >= at and m["to"] <= z]
            p["body_md"] = ct.to_body_md(p["body"], p["marks"])
            pos = z
    # THE MATCH TABLE'S HEADER LINE IS ITS OWN PART. The Hindi run reaches here as one line, so
    # exercise 3's printed header `स्तंभ I स्तंभ II` (bold, on its own line above the rows; BIO11H
    # ch15 p012) ended the stem and the table had no header row. The English reads keep it as a
    # part, `Column I Column II`; so does this, with its bold. Devanagari only.
    head = None
    if _DEVA.search(stem):
        hm = re.search(r"\s(स्तंभ\s+I\s+स्तंभ\s+II)$", stem)
        if hm:
            off = len(bits[0]) - len(bits[0].lstrip())
            a, z = off + hm.start(1), off + hm.end(1)
            h_marks = [dict(m, **{"from": m["from"] - a, "to": m["to"] - a})
                       for m in nn.get("marks") or [] if m["from"] >= a and m["to"] <= z]
            head = {"body": hm.group(1), "marks": h_marks,
                    "body_md": ct.to_body_md(hm.group(1), h_marks)}
            stem = stem[:hm.start(1)].rstrip()
    nn["body"] = stem
    nn["body_md"] = stem
    nn["sentences"] = ct.split_sentences(stem)
    nn["marks"] = [m for m in (nn.get("marks") or []) if m["to"] <= len(stem)]
    nn["parts"] = ([head] if head else []) + parts



def _imprint(v):
    """`2026-27`, never `Reprint Reprint 2026-27`.

    Some books print the bare year range in their imprint line and others print
    `Reprint 2026-27`; the Markdown header adds the word itself, so a book of the second
    kind came out saying it twice.
    """
    return re.sub(r"^\s*Reprint\s+", "", str(v or "")).strip() or "?"


_RUN_IN = re.compile(r"(?<![\d.])(\d{1,2})\.\s+")


def _fix_numbered_list(nn, _p):
    """A numbered list must hold each rule ONCE, as its own item.

    The four universal rules of nomenclature came out as four items where the FIRST held
    rules 1, 2 and 3 run together -- and then 2 and 3 appeared again as items of their own.
    A reader sees rule 2 twice and rule 3 twice, which is a content defect no stylesheet can
    repair: the extractor had the run-on block AND the split blocks and kept both.

    The numbers are consecutive, so the same sequential scan the exercises use applies here:
    split any item that contains a run, then drop any later item that merely repeats one.
    """
    if nn.get("kind") != "list" or not nn.get("items"):
        return
    out, seen, want = [], set(), 1
    for it in nn["items"]:
        t = (it.get("body") or "").strip()
        if not t:
            continue
        marks = _RUN_IN.findall(t)
        if len(marks) >= 2 and int(marks[0]) == want:
            # one item carrying several rules -- cut it at each expected number
            pos, cur = 0, want
            cuts = []
            while True:
                m = re.compile(r"(?<![\d.])" + str(cur) + r"\.\s+").search(t, pos)
                if not m:
                    break
                cuts.append((cur, m.end()))
                pos, cur = m.end(), cur + 1
            for i, (num, st) in enumerate(cuts):
                en = cuts[i + 1][1] - len(f"{cuts[i + 1][0]}. ") if i + 1 < len(cuts) else len(t)
                piece = t[st:en].strip()
                key = re.sub(r"\W+", "", piece.lower())[:60]
                if piece and key not in seen:
                    seen.add(key)
                    # RE-BASE THE MARKS, do not try to recover the markdown string.
                    # `body_md` is DERIVED from (body, marks); cutting a piece out of the
                    # body leaves the mark offsets pointing into the old string, so the
                    # emphasis silently disappears -- rule 4 kept its italic mark but
                    # printed `Mangifera indica` upright. Clip each mark to the piece,
                    # shift it, and regenerate the markdown from the two together.
                    off = st
                    pm = []
                    for m in (it.get("marks") or []):
                        f0, t0 = max(m["from"], off), min(m["to"], off + len(piece))
                        if t0 > f0:
                            pm.append({**m, "from": f0 - off, "to": t0 - off})
                    out.append({**it, "body": piece, "marks": pm,
                                "body_md": ct.to_body_md(piece, pm),
                                "sentences": ct.split_sentences(piece),
                                "number": str(num)})
                    want = num + 1
            continue
        m = _RUN_IN.match(t)
        num, piece = (m.group(1), t[m.end():].strip()) if m else (None, t)
        key = re.sub(r"\W+", "", piece.lower())[:60]
        if key in seen:
            continue                       # already emitted -- this is the duplicate
        seen.add(key)
        # Same re-basing as above: stripping the leading "4. " shifts every mark in the item
        # by three characters, and `body_md` must be regenerated from the shifted marks --
        # not copied from the plain text, which drops the emphasis entirely.
        off = len(t) - len(piece)
        pm = [{**m, "from": max(0, m["from"] - off), "to": m["to"] - off}
              for m in (it.get("marks") or []) if m["to"] - off > 0]
        out.append({**it, "body": piece, "marks": pm,
                    "body_md": ct.to_body_md(piece, pm),
                    "sentences": ct.split_sentences(piece), "number": num})
        if num:
            want = int(num) + 1
    if out:
        nn["items"] = out
        nn["ordered"] = any(i.get("number") for i in out)


# Letter-spaced text: single spaces BETWEEN LETTERS, wider gaps between words. The word gap
# is what tells them apart, so the collapse must keep it: `c a t e g o r i e s   s h o w i n g`
# is two words, and collapsing every space produced `categoriesshowing` -- trading one defect
# for a worse one, because a fused word is invisible to a reader skimming and to any search.
_SPACED = re.compile(r"(?:\b\w(?: |(?=\s{2,})|$)){4,}")


def _run_style(el, words=False):
    """{font, size, color, b, i} of an element's first printed run, or None.

    `words`: the first run holding a LETTER. A verso's running head opens with its folio --
    `12` in Bookman-Demi, then `B`+`IOLOGY` in Bookman-Light -- so the first run made every
    verso head of BIO11L ch02 bold.
    A Devanagari letter is a letter too: BIO11H-ch15's heads (`शरीर द्रव तथा परिसंचरण` in
    Chanakya Bold 11pt, `जीव विज्ञान` 10pt) hold no Latin, so every Hindi page's `header_style`
    was null. A Latin book has no Devanagari run, so its pick is unchanged.
    """
    r = next((r for r in el.get("runs") or [] if (r.get("t") or "").strip()
              and (not words or re.search(r"[A-Za-z]", r.get("t") or "")
                   or _DEVA.search(r.get("t") or ""))), None)
    if not r:
        return None
    return {"font": r.get("font"), "size": r.get("size"), "color": r.get("color"),
            "b": bool(r.get("b")), "i": bool(r.get("i"))}


# A HINDI RAIL ENTRY TAKES ITS TITLE'S TYPE, NOT ITS NUMBER'S. BIO11H-ch15 p001 sets `15.1`
# upright and `रुधिर` italic (flags 4 / 6; Chanakya's name is cut to `...Norma`, so the slant
# is only in the flags); the first run is the number, so the style said upright and the italic
# titles were lost. English sets number and title in one face (`Bookman-LightItalic`), so its
# first run IS the title's type; the entry's style is the title's in both, and a number set
# otherwise says so in `num_i`, as `num_b` does for PHY11's weight. Devanagari entries only.
def _rail_title_run(el):
    if not _DEVA.search(el.get("text") or ""):
        return None
    return next((r for r in el.get("runs") or [] if _DEVA.search(r.get("t") or "")), None)


def _rail_style(el):
    r = _rail_title_run(el)
    return _run_style({"runs": [r]}) if r else _run_style(el)


def _rail_num_slant(el):
    r = _rail_title_run(el)
    n = next((x for x in el.get("runs") or [] if re.fullmatch(r"\s*\d+(?:\.\d+)+\s*", x.get("t") or "")),
             None) if r else None
    return {"num_i": bool(n.get("i"))} if n and bool(n.get("i")) != bool(r.get("i")) else {}


# The title is optional on the number's line: BIO12L ch02 sets each number in its own column,
# so the rail reads `2.1\nThe Male Reproductive\nSystem\n2.2\n...` -- one line per number.
_RAIL_NUM = re.compile(r"^\s*(\d+(?:\.\d+)+)(?:\s+(.*))?$")


def _rail_items(text):
    """`1.1 Flower ...\n1.2 Pre-fertilisation ...` -> [{num, title}] in printed order."""
    out = []
    for ln in (text or "").split("\n"):
        m = _RAIL_NUM.match(ln)
        if m:
            out.append({"num": m.group(1), "title": (m.group(2) or "").strip()})
        elif ln.strip() and out:
            out[-1]["title"] = (out[-1]["title"] + " " + ln.strip()).strip()
        elif ln.strip():
            out.append({"num": None, "title": ln.strip()})
    return out


def _merge_split_rail(entries, keep_closers=False):
    """Rejoin a rail entry the text layer cut in two: number + last title line, and the rest.

    BIO12L ch05's rail came back as `The Search for Genetic` (no number) and `5.2 Material`,
    `5.4` and `Replication` -- the number's block took the title's turnover line, so the MD
    listed a numberless entry and the page printed `Material` over `The Search for Genetic`.
    An unnumbered entry whose first line sits on the same printed row as a numbered entry to
    its left opens that entry's title.
    """
    if not entries:
        return entries
    indents = [e["indent_pt"] for e in entries if e.get("indent_pt")]
    out = list(entries)
    for e in entries:
        its = e.get("items") or []
        if len(its) != 1 or its[0].get("num") or e not in out:
            continue
        host = next((h for h in out if h is not e and len(h.get("items") or []) == 1
                     and h["items"][0].get("num") and h["bbox"][0] < e["bbox"][0]
                     and abs(h["bbox"][1] - e["bbox"][1]) < 0.006), None)
        if host is None:
            continue
        num = host["items"][0]["num"]
        title = " ".join(x for x in (its[0]["title"], host["items"][0]["title"]) if x)
        host.update(items=[{"num": num, "title": title}], text=f"{num} {title}",
                    bbox=[round(min(host["bbox"][0], e["bbox"][0]), 4),
                          round(min(host["bbox"][1], e["bbox"][1]), 4),
                          round(max(host["bbox"][2], e["bbox"][2]), 4),
                          round(max(host["bbox"][3], e["bbox"][3]), 4)],
                    indent_pt=host.get("indent_pt") or (max(set(indents), key=indents.count)
                                                         if indents else None))
        out.remove(e)
    # ...and a TURNOVER LINE BELOW its entry ends that entry's title. BIO11L ch05 p003 prints
    # `5.8 Semi-technical Description of a` / `Typical Flowering Plant`: the second line came back
    # as an entry with no number, and the JSON and the MD listed it as a section of its own. An
    # unnumbered entry set just under a numbered one and indented past its number joins it.
    for e in list(out):
        its = e.get("items") or []
        if len(its) != 1 or its[0].get("num"):
            continue
        k = out.index(e)
        host = out[k - 1] if k else None
        if not host or len(host.get("items") or []) != 1 or not host["items"][0].get("num"):
            continue
        # The rail's closing `Summary` / `Exercises` lines are entries of their own, not the
        # last section's turnover (PHY11L ch01: `1.6 ... applications Summary Exercises`).
        if keep_closers and re.fullmatch(r"(?:Summary|Exercises|Points to Ponder|Appendix)(?:\s+\S.*)?",
                                         (its[0].get("title") or "").strip()):
            continue
        hb, eb = host["bbox"], e["bbox"]
        line = max(eb[3] - eb[1], 0.012)
        if not (eb[0] > hb[0] + 0.005 and -0.004 <= eb[1] - hb[3] <= 1.5 * line):
            continue
        num = host["items"][0]["num"]
        title = " ".join(x for x in (host["items"][0]["title"], its[0]["title"]) if x)
        host.update(items=[{"num": num, "title": title}], text=f"{num} {title}",
                    bbox=[round(min(hb[0], eb[0]), 4), round(min(hb[1], eb[1]), 4),
                          round(max(hb[2], eb[2]), 4), round(max(hb[3], eb[3]), 4)])
        out.remove(e)
    return out


def _rail_indent(el):
    """Points from an entry's number to its title, measured on the rail's own lines."""
    lines = el.get("line_boxes_pt") or []
    # A line that STARTS with the number counts as the number's: the layer joins `6.4` and
    # `What is Adaptive` into one line (BIO12L ch06 p001), and only a bare `6.4` was taken, so
    # 6.4-6.9 had no indent and printed inline. The title's x is then its turnover line's.
    num = re.compile(r"\d+(\.\d+)+(\s|$)")
    nums = [ln["bbox_pt"][0] for ln in lines if num.match((ln.get("text") or "").strip())]
    rest = [ln["bbox_pt"][0] for ln in lines if not num.match((ln.get("text") or "").strip())]
    if nums and rest and min(rest) > min(nums):
        return round(min(rest) - min(nums), 1)
    return None


def _is_furniture_sized(el, page):
    """False for a crop big enough to be a scan of the page rather than a piece of furniture.

    See the note on `art` in the page record. The threshold is deliberately generous -- the
    tallest genuine furniture in this corpus is a chapter opener's banner at roughly a third
    of the sheet -- so only a crop that is plainly a whole-page scan is rejected, and only
    when the page also carries live text that the scan would duplicate.
    """
    bb = el.get("bbox_sheet") or el.get("bbox") or []
    if len(bb) != 4:
        return True
    area = (bb[2] - bb[0]) * (bb[3] - bb[1])
    if area < 0.34:
        return True
    has_text = any((e.get("text") or "").strip()
                   for e in page.get("elements_in_reading_order") or []
                   if e.get("role") not in ("page_furniture",))
    return not has_text


def _merge_split_captions(tree):
    """One figure, one caption. Rejoin a caption the text layer cut in half.

    NCERT sets its figure captions in a narrow rail under the artwork, so a long one breaks
    into several text blocks. Each block became its OWN figure node: Class 11 ch01 ended up
    with two "figures" that were really the two halves of Figure 1.1's caption --
    `Figure 1.1 Taxonomic` and `categories showing hierarchial arrangement in ascending
    order` -- and neither had any artwork, because the diagram itself is vector and left no
    block at all. The chapter's most-cited diagram was therefore absent while two fragments
    of its caption sat in the tree pretending to be figures.

    A fragment is a continuation when it follows a numbered caption on the same page and does
    not start a caption of its own. It is folded into the one above it and its node removed.
    """
    def prune(nodes):
        out = []
        for n in nodes:
            if n.get("children"):
                n["children"] = prune(n["children"])
            if n.get("kind") == "figure" and out:
                prev = out[-1]
                same_page = (n.get("page_file") or "") == (prev.get("page_file") or "")
                cap = (n.get("caption") or "").strip()
                prev_cap = (prev.get("caption") or "").strip()
                starts_own = re.match(r"^(?:Figure|Fig\.|Fig(?=\s*\d+\.\d+\s*:)|Table|चित्र|तालिका)\s*\d",
                                      cap)
                if (prev.get("kind") == "figure" and same_page and cap and prev_cap
                        and not starts_own
                        and re.match(r"^(?:Figure|Fig\.|Fig(?=\s*\d+\.\d+\s*:)|Table|चित्र|तालिका)\s*\d",
                                     prev_cap)):
                    # Two spaces when either half is letter-spaced: that is the word gap
                    # `_despace` keeps, so the seam does not fuse two words.
                    joiner = ("" if prev_cap.endswith("-") else
                              "  " if _SPACED.search(cap) or _SPACED.search(prev_cap) else " ")
                    # The second half's marks shift by the first half's length plus the joiner.
                    base = len(prev_cap.rstrip("-") + joiner)
                    prev["caption_marks"] = (prev.get("caption_marks") or []) + [
                        {**m, "from": m["from"] + base, "to": m["to"] + base}
                        for m in (n.get("caption_marks") or [])]
                    prev["caption"] = (prev_cap.rstrip("-") + joiner + cap).strip()
                    continue
            out.append(n)
        return out

    tree[:] = prune(tree)


def _despace(t):
    """`c a t e g o r i e s   s h o w i n g` -> `categories showing`.

    Each run of letter-spaced characters is closed up on its own; the two-or-more-space gaps
    that separate WORDS are preserved as single spaces. Collapsing those too is how
    `categoriesshowing` happened.
    """
    if not t or not _SPACED.search(t):
        return t

    def close(m):
        return re.sub(r" (?= )|(?<= ) ", "", m.group(0))

    out = []
    for chunk in re.split(r"(\s{2,})", t):
        if chunk.strip() and _SPACED.search(chunk):
            chunk = _SPACED.sub(lambda m: m.group(0).replace(" ", ""), chunk)
        out.append(chunk)
    return re.sub(r"\s{2,}", " ", "".join(out)).strip()


def _clean_text(nn, _p):
    """Repair text defects that are wrong in EVERY renderer, not just in HTML.

    Three kinds, all found by review rather than by any check:
      * LETTER-SPACED CAPTIONS. A caption set with tracking comes out of the text layer as
        `c a t e g o r i e s   s h o w i n g`, which is not a word in any search index.
      * A SUPERSCRIPT ZERO USED AS A DEGREE SIGN -- `-196\u2070C` is not a temperature.
      * A MISSING SENTENCE SPACE -- `pollinators.You'll` is two sentences welded together.

    EVERY OFFSET INTO A REPAIRED STRING MOVES WITH IT. The marks were left where they were, so
    each inserted sentence space pushed every later bold one character off its word: BIO11L
    ch06 p073 shipped `**vascular cambiu**m`, ` **close**d`, ` **radia**l` in the JSON, the
    Markdown and the page. Marks, sentences, per-page `char_ranges` and caption marks are now
    carried through the edit (caption marks used to be dropped outright).
    """
    def fix(t):
        t = _despace(t)
        t = t.replace("\u2070C", "\u00b0C").replace("\u2070 C", "\u00b0C")
        return re.sub(r"(?<=[a-z]{2})\.(?=[A-Z][a-z])", ". ", t)

    for key in ("body", "body_md", "caption", "title"):
        t = nn.get(key)
        if not isinstance(t, str) or not t:
            continue
        new = fix(t)
        if new == t:
            continue
        nn[key] = new
        if key == "body":
            f = _offset_map(t, new)
            if nn.get("marks"):
                nn["marks"] = _remap_marks(nn["marks"], f)
            if nn.get("char_ranges"):
                nn["char_ranges"] = [{**r, "from": f(r["from"]), "to": f(r["to"])}
                                     for r in nn["char_ranges"]]
            if nn.get("sentences"):
                nn["sentences"] = ct.split_sentences(new)
        elif key == "caption" and nn.get("caption_marks"):
            nn["caption_marks"] = _remap_marks(nn["caption_marks"], _offset_map(t, new))
        elif key == "title" and nn.get("title_marks"):
            # CHE11L-ch03 p009: `A N D T Y P E S ...` closed up, the italic `s-, p-, d-, f-`
            # mark left at its old offsets past the title's end -- to_markdown crashed.
            nn["title_marks"] = _remap_marks(nn["title_marks"], _offset_map(t, new))
    for it in nn.get("items") or []:
        for key in ("body", "body_md"):
            t = it.get(key)
            if isinstance(t, str) and t:
                new = fix(t)
                if key == "body" and new != t and it.get("marks"):
                    it["marks"] = _remap_marks(it["marks"], _offset_map(t, new))
                it[key] = new


def _offset_map(old, new):
    """o -> its position in `new`, for a string edited from `old` (insertions and deletions)."""
    import difflib
    ops = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()

    def f(o):
        for tag, i1, i2, j1, j2 in ops:
            if i1 <= o < i2:
                return j1 + (o - i1) if tag == "equal" else min(j2, j1 + (o - i1))
        return len(new)
    return f


def _remap_marks(marks, f):
    out = []
    for m in marks:
        # The end through its LAST character, so a space inserted right after a mark stays out.
        a, z = f(m["from"]), (f(m["to"] - 1) + 1 if m["to"] > m["from"] else f(m["to"]))
        if z > a:
            out.append({**m, "from": a, "to": z})
    return out


def to_markdown(doc):
    """The chapter as CommonMark -- any renderer shows it correctly.

    Built from `body_md`, which already carries the bold and italic as `**`/`*`, so the
    Markdown needs no formatting logic of its own and cannot drift from the JSON.
    """
    ch = doc["chapter"]
    out = [f"# {ch['title'].strip()}", "",
           f"*{doc['subject'].title()} · Class {doc['grade']} · "
           f"{'new' if doc['edition']=='latest' else 'old'} NCERT · chapter {ch['number']} · "
           f"reprint {_imprint(doc.get('reprint'))}*", ""]
    if ch.get("pages"):
        out.append(f"*Printed pages {ch['pages'][0]}–{ch['pages'][1]}*")
        out.append("")

    def rec(nodes, depth):
        for n in nodes:
            k = n["kind"]
            # The opener's contents rail is printed beside the title: the chapter's own list of
            # sections, set in the margin (`pages[].contents_rail`). It follows the titles.
            if k != "chapter_title" and rails.get(n.get("page_file")):
                for rail in rails.pop(n.get("page_file")):
                    # One bullet per ENTRY, not per printed line: a multi-line entry inside
                    # one `*...*` broke the emphasis at the first line end, and BIO12L ch02's
                    # rail, which sets each number on its own line, came out as 18 bullets.
                    for it in rail:
                        entry = " ".join(x for x in (it.get("num"), it.get("title")) if x)
                        # ...the number upright where the book sets it so (BIO11H `num_i`)
                        if it.get("_num_upright") and it.get("num") and (it.get("title") or "").strip():
                            out.append(f"- {it['num']} *{it['title'].strip()}*")
                        elif entry.strip():
                            out.append(f"- *{entry.strip()}*")
                out.append("")
            if k in ("section", "summary", "exercises"):
                title = (ct.to_body_md(n.get("title") or "", n["title_marks"])
                         if n.get("title_marks") else n.get("title"))
                head = " ".join(x for x in (n.get("number"), title) if x)
                out.append(f"{'#' * min(6, depth + 2)} {head}")
                out.append("")
                rec(n.get("children") or [], depth + 1)
            elif k == "table" and n.get("table_grid"):
                # A TABLE IS A TABLE, NOT A PICTURE OF ONE.
                # It was emitted as an image, so every cell -- the thing a flashcard or a PYQ
                # actually cites -- was unreadable, unsearchable and untranslatable in the
                # Markdown. The grid is measured and stored; it is written out as a grid.
                g = n["table_grid"]
                rows = [[(c or "").replace("|", "\\|").replace("\n", " ").strip()
                         for c in r] for r in g["cells"]]
                if rows:
                    cap = (n.get("caption") or "").strip()
                    if cap:
                        out.append(_md_caption(n))
                        out.append("")
                    # The cells' italics as the exact render sets them (`cell_italics`); a cell
                    # with superscripts or subscripts (`I<sup>A</sup>`) is written from its marks.
                    ital = n.get("cell_italics") or []
                    rows = [[(ct.to_body_md(g["cells"][ri][ci], mk)
                              if (mk := join_agent_special.cell_marks(
                                g, ri, ci, ital)) else _md_cell(c, ital))
                             for ci, c in enumerate(r)] for ri, r in enumerate(rows)]
                    width = max(len(r) for r in rows)
                    rows = [r + [""] * (width - len(r)) for r in rows]
                    out.append("| " + " | ".join(rows[0]) + " |")
                    out.append("|" + "|".join([" --- "] * width) + "|")
                    for r in rows[1:]:
                        out.append("| " + " | ".join(r) + " |")
                    out.append("")
                    # the table's sideways labels, as printed (`_attach_table_side_labels`)
                    for sl in n.get("side_labels") or []:
                        out.append(f"*{sl['text']}*")
                        out.append("")
            elif k in ("figure", "table"):
                # Our checked drawing where there is one (`_attach_drawn_figures`), else the crop.
                src = n.get("image_drawn") or n.get("image") or n.get("image_local")
                cap = (n.get("caption") or "").strip()
                panels = [q for q in n.get("panels") or [] if q.get("image") or q.get("image_local")]
                if panels:
                    # One image per printed panel, each named for its letter, so `Figure 2.5
                    # (b)` is its own picture with its own link -- not three in one crop.
                    num = f"Figure {n['number']}" if n.get("number") else "Figure"
                    for q in panels:
                        out.append(f"![{num} {q['label']}]({q.get('image') or q['image_local']})")
                        out.append("")
                elif src:
                    # An uncaptioned picture says what it shows (`alt`, e.g. BIO11L ch04 p047's
                    # Vertebrata classification chart) rather than `![]`.
                    out.append(f"![{cap or (n.get('alt') or '').strip()}]({src})")
                    out.append("")
                if cap:
                    # The caption as printed: its label bold, the rest with its own marks --
                    # not the whole caption in italics, which the book never sets.
                    out.append(_md_caption(n))
                    out.append("")
                # A STRUCTURE'S CHECKED SMILES (step FIGC), beside the book's picture: the
                # structure as the book prints it (layout "book": the print's own vectors), then
                # each species' SMILES and name.
                stc = n.get("structure") if k == "figure" else None
                if stc:
                    if stc.get("drawn"):
                        how = ("Structure as printed" if stc.get("layout") == "book"
                               else "Structure drawn from its SMILES")
                        out.append(f"![{how}: {stc.get('text') or ''}]({stc['drawn']})")
                        out.append("")
                    for s_ in stc.get("species") or []:
                        lab = f"{s_['label']} " if s_.get("label") else ""
                        nm = f" — {s_['name']}" if s_.get("name") else ""
                        out.append(f"- {lab}SMILES `{s_.get('smiles')}`{nm}")
                    if stc.get("reaction_smiles"):
                        out.append(f"- Reaction SMILES `{stc['reaction_smiles']}`")
                    out.append("")
            elif k == "question":
                # THE NUMBER IS PART OF THE QUESTION, in Markdown as much as in HTML.
                # Ten exercises came out as ten anonymous paragraphs, which no question bank
                # can cite and no reader can match to the book.
                num = (n.get("number") or "").strip()
                body = n.get("body_md") or n.get("body", "")
                # `1.3` (Physics, chapter.question) prints bold with no stop, as the book does.
                out.append((f"**{num}** {body}" if "." in num else f"{num}. {body}")
                           if num else body)
                # Sub-parts as the book sets them. One printed line (`parts_inline`, e.g. the
                # (i)-(v) terms) stays one line; otherwise each part is its own paragraph inside
                # the list item -- consecutive indented lines with no blank between them are
                # ONE paragraph to a Markdown renderer, which ran question 7's three sequences
                # together.
                # HINDI: a part's marks (the layer's `pO`+sub `2`) reach the Markdown too; the
                # parts carry `marks` but no `body_md`, so BIO11H-ch14 Q5's options printed
                # `pO2` under a stem that prints `pO<sub>2</sub>`. Latin parts unchanged.
                def _part_md(s):
                    b_ = s.get("body", "")
                    if (not s.get("body_md") and s.get("marks")
                            and re.search(r"[ऀ-ॿ]", b_)):
                        return ct.to_body_md(b_, s["marks"])
                    return s.get("body_md") or b_
                subs = [_part_md(s) for s in n.get("parts") or []
                        if (s.get("body") or "").strip()]
                sps = [s for s in n.get("parts") or [] if (s.get("body") or "").strip()]
                first = next((i for i, s in enumerate(sps) if s.get("columns")), None)
                if first is not None:
                    # A match-the-following question: its two columns as a table, as printed.
                    # The header is the book's own `Column I` / `Column II` parts when it prints
                    # them (BIO11L ch08), else empty -- never words the book does not print.
                    def cell(text, mk):
                        return ct.to_body_md(text, mk).replace("|", "\\|")
                    head = sps[first - 2:first] if first >= 2 and not any(
                        s.get("columns") for s in sps[first - 2:first]) else []
                    cells = [cell(s.get("body", ""), s.get("marks") or []) for s in head]
                    # ...or ONE part holding both, as the agent reads the header line (BIO11L
                    # ch15-ch19): it was printed under the table as `**Column I Column II**`
                    # and the table's header row came out empty.
                    hm = (re.match(r"^\s*(Column\s+I|स्तंभ\s+I)\s+(Column\s+II|स्तंभ\s+II)\s*$",
                                   sps[first - 1].get("body", ""), re.I)
                          if not head and first >= 1 and not sps[first - 1].get("columns")
                          else None)
                    if hm:
                        head = [sps[first - 1]]
                        bold = any(mk.get("b") for mk in sps[first - 1].get("marks") or [])
                        cells = [f"**{g}**" if bold else g for g in hm.groups()]
                    out.append("")
                    out.append("   | " + " | ".join(cells) + " |" if cells else "   |  |  |")
                    out.append("   |---|---|")
                    for s in sps[first:]:
                        if s.get("columns"):
                            cm = s.get("column_marks") or [[], []]
                            out.append(f"   | {cell(s['columns'][0], cm[0])} "
                                       f"| {cell(s['columns'][1], cm[1])} |")
                    taken = {id(s) for s in head} | {id(s) for s in sps if s.get("columns")}
                    subs = [_part_md(s) for s in sps if id(s) not in taken]
                if subs and n.get("parts_runin"):
                    # run on after the question's own words, as the book prints them (PHY12)
                    out[-1] = out[-1] + " " + " ".join(subs)
                elif subs and n.get("parts_inline"):
                    out.append("")
                    out.append("   " + "  ".join(subs))
                else:
                    for sub in subs:
                        out.append("")
                        out.append(f"   {sub}")
                out.append("")
            elif k == "list":
                # An ORDERED list where the book numbers its items. `- 1.` gives a bullet in
                # front of a numeral, which is neither what the book prints nor valid
                # structure -- the number is the list marker, not part of the text.
                items = n.get("items") or []
                if n.get("ordered"):
                    for it in items:
                        num = it.get("number")
                        out.append(f"{num}. {it['body_md']}" if num
                                   else f"   {it['body_md']}")
                else:
                    for it in items:
                        out.append(f"- {it['body_md']}")
                out.append("")
            elif k == "chapter_title":
                # `Unit 1`, `CHAPTER 1`, `THE LIVING WORLD` are titles on the page, not prose.
                # The chapter's own name is already the `#` heading; repeating it as `##`
                # opened BIO11L ch02 with the title twice.
                # (Devanagari kept in the key: a Hindi title line reduced to "" and any Hindi
                # title line without digits was dropped. A Latin key is unchanged.)
                if (re.sub(r"[^a-z0-9ऀ-ॿ]", "", (n.get("body") or "").lower())
                        != re.sub(r"[^a-z0-9ऀ-ॿ]", "", (ch.get("title") or "").lower())):
                    out.append(f"## {n.get('body_md') or n.get('body', '')}")
                    out.append("")
            elif doc.get("subject") == "physics" and n.get("latex"):
                # A physics display as display maths with its printed number, not the flat
                # `F = k (|q1 q2|)/r2` (PHY12L ch01).
                tag = (n.get("eq_number") or "").strip("()[] ")
                out.append(f"$$ {n['latex']}" + (f" \\tag{{{tag}}}" if tag else "") + " $$")
                out.append("")
            else:
                out.append(n.get("body_md") or n.get("body", ""))
                out.append("")
                # a drawn structure held as text also has its own picture (`structure_pictures`)
                src = n.get("drawn_structure") and (n.get("image") or n.get("image_local"))
                if src:
                    out.append(f"![Structure]({src})")
                    out.append("")
    rails = {p.get("page_file"): [
        [dict(it, _num_upright=True) for it in (r.get("items") or _rail_items(r.get("text")))]
        if r.get("num_i") is False and (r.get("style") or {}).get("i") else
        (r.get("items") or _rail_items(r.get("text")))
        for r in p.get("contents_rail") or [] if r.get("text")]
             for p in doc.get("pages") or [] if p.get("contents_rail")}
    rec(doc["tree"], 0)
    return "\n".join(out).rstrip() + "\n"


def _md_caption(n):
    """A figure or table caption with its own marks, as Markdown."""
    cap = (n.get("caption") or "").strip()
    # A printed asterisk (Table 9.1's footnote mark, `... Living Matter*`) is escaped, or the bold
    # caption ends `Matter***` and a Markdown renderer misreads the emphasis. A same-length
    # placeholder keeps every mark offset valid.
    md = ct.to_body_md(cap.replace("*", "\x00"), n.get("caption_marks") or [])
    return md.replace("\x00", "\\*")


def _md_cell(text, italics):
    """A table cell with the fragments the page printed in italic, as `_cell` in the render."""
    out = text
    for frag in sorted(italics, key=len, reverse=True):
        if frag in out and f"*{frag}" not in out:
            out = out.replace(frag, f"*{frag}*")
    return out


# ---------------------------------------------------------------------------------------------
# THE JSON MUST STAND ON ITS OWN
# ---------------------------------------------------------------------------------------------
#
# chapter.json is what is stored (DynamoDB rows are cut from it), and a consumer renders ONE
# node from it with no access to the PDF, the layout or the exact renderer's workarounds. The
# exact render looked right while the JSON under it was wrong in ways the renderer quietly
# compensated for -- measured on BIO11L ch01:
#
#   * all ten exercise questions carried ONE box, the whole Exercises region; the renderer
#     stacked them in a shared container, but a consumer placing question 5 had nowhere to put it;
#   * boxes named their page by printed folio only, and the opener pages print none, so the
#     chapter title, the opening paragraph and the 1.1 heading had `pages: []`;
#   * the Ernst Mayr caption was printed in the photograph's crop as PIXELS and existed nowhere as
#     text -- not in the JSON, not in the Markdown, not searchable;
#   * Table 1.1's italics existed only as glyphs in the PDF (`cell_italics` was empty), and its
#     `table_text` stopped after Housefly while the grid held all four organisms;
#   * the unit pages were stored twice (`unit_tree` and `belongs: unit` in `tree`) under
#     different ids, so any traversal indexed them twice.
#
# This runs LAST, after every pass that creates or moves a node, so nothing can out-step it.

_CAPTION_LABEL = re.compile(
    r"^((?:Figure|Fig\.|Fig(?=\s*\d+\.\d+\s*:)|TABLE|Table|चित्र|तालिका)\s*\d+(?:\.\d+)*)")


def _box_px(bb, rect):
    return [bb[0] * rect.width, bb[1] * rect.height, bb[2] * rect.width, bb[3] * rect.height]


def _norm_box(r, rect):
    return [round(max(0.0, r[0] / rect.width), 4), round(max(0.0, r[1] / rect.height), 4),
            round(min(1.0, r[2] / rect.width), 4), round(min(1.0, r[3] / rect.height), 4)]


def _pdf_lines(page, area):
    """Text lines of `page` whose centre lies in `area` (points), top to bottom."""
    import pymupdf
    out = []
    for b in page.get_text("dict", clip=pymupdf.Rect(*area))["blocks"]:
        for ln in b.get("lines", []):
            x0, y0, x1, y1 = ln["bbox"]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t and area[0] <= cx <= area[2] and area[1] <= cy <= area[3]:
                out.append({"bbox": [x0, y0, x1, y1], "text": t, "spans": ln["spans"]})
    out.sort(key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
    # one printed line per baseline: spans on the same baseline are one line
    merged = []
    for ln in out:
        if merged and abs(merged[-1]["bbox"][3] - ln["bbox"][3]) <= 2.5:
            m = merged[-1]
            m["bbox"] = [min(m["bbox"][0], ln["bbox"][0]), min(m["bbox"][1], ln["bbox"][1]),
                         max(m["bbox"][2], ln["bbox"][2]), max(m["bbox"][3], ln["bbox"][3])]
            m["text"] = (m["text"] + " " + ln["text"]).strip()
            m["spans"] = m["spans"] + ln["spans"]
        else:
            merged.append(dict(ln))
    return merged


def _is_bold(span):
    f = span.get("font") or ""
    return bool(span.get("flags", 0) & 16) or any(k in f for k in ("Bold", "Demi", "Black"))


def _is_italic(span):
    f = span.get("font") or ""
    return bool(span.get("flags", 0) & 2) or "Italic" in f or "Oblique" in f


def _attach_table_side_labels(doc):
    """A TABLE'S SIDEWAYS LABELS ARE PART OF THE TABLE (CHE11).

    CHE11L-ch07 p017 prints `Increasing strength of oxidising agent` and `Increasing strength
    of reducing agent` turned on their side beside Table 7.1's columns. They reached the JSON only
    as page furniture, so the table in chapter.md and its row lost them. A rotated side label lying
    inside a table's box is that table's: `side_labels` on the node (left to right, with its side
    and turn), written under the grid in the Markdown, word for word."""
    furn = {p.get("page_file"): [f for f in p.get("furniture") or []
                                 if f.get("kind") == "side label" and f.get("rotate")
                                 and len(f.get("bbox") or []) == 4 and (f.get("text") or "").strip()]
            for p in doc.get("pages") or []}
    n_done = 0
    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") != "table" or len(n.get("image_bbox") or []) != 4:
            continue
        x0, y0, x1, y1 = n["image_bbox"]
        mine = []
        for f in furn.get(n.get("page_file")) or []:
            a, b, c, d = f["bbox"]
            t = re.sub(r"\s+", " ", f["text"]).strip()
            # a caption set sideways is the caption's, a lone number or label is drawing
            if re.match(r"(?i)(fig|table)\b", t) or len(re.findall(r"[A-Za-z]{3,}", t)) < 3:
                continue
            if a >= x0 - 0.005 and c <= x1 + 0.005 and b >= y0 - 0.005 and d <= y1 + 0.005:
                mine.append((a, {"text": t, "rotate": f["rotate"],
                                 "side": "left" if (a + c) / 2 < (x0 + x1) / 2 else "right",
                                 "bbox": f["bbox"]}))
        if mine:
            n["side_labels"] = [m for _a, m in sorted(mine, key=lambda z: z[0])]
            n_done += len(mine)
    return n_done


def _fix_chem_figure_captions(doc, pdf, pf_index):
    """Chemistry: each caption on the picture the print sets it under. Returns the fixes made.

    CHE11L-ch03 (2026-11-07):
      * p015: A2's `Fig. 3.5 ...` was paired with the layer line that prints `Fig. 3.6(a) ...`,
        so the Fig. 3.6 panels carried Fig. 3.5's caption and Fig. 3.6's own text stood alone,
        with no picture. When the print INSIDE a node's caption box names another figure
        number than its caption, the caption of that number (a caption-only node on the page)
        is the right one: it moves onto this picture and its node leaves.
      * p014: a layer crop spanning both Fig. 3.4 graphs took `Fig. 3.4 (a)`, while A2's crop of
        graph (a) stood uncaptioned. A layer crop covering two or more A2-listed figures gives
        its caption to the uncaptioned listed one standing over the caption, and leaves."""
    import pymupdf

    def walk(ns, par=None):
        for n in ns:
            yield n, par
            yield from walk(n.get("children") or [], n)
    lab = lambda t: (re.match(r"\s*(?:Fig(?:ure)?\.?|Table)\s*(\d+\.\d+)", t or "", re.I) or [None, None])[1]

    def clip(b):
        return [max(0.0, min(1.0, v)) for v in b]

    def area(b):
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    def inter(a, b):
        return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    fixed, gone = 0, []
    pairs = list(walk(doc["tree"]))
    figs = [(n, p) for n, p in pairs if n.get("kind") == "figure"]
    # 1. caption text of another figure number than the print in its box
    for n, _p in figs:
        cap, cb, pf = n.get("caption") or "", (n.get("caption_box") or {}).get("bbox"), n.get("page_file")
        if not (cap and cb and pf in pf_index) or not (n.get("image") or n.get("image_local")
                                                         or n.get("panels")):
            continue
        page = pdf[pf_index[pf]]
        W, H = page.rect.width, page.rect.height
        printed = lab(page.get_text("text", clip=pymupdf.Rect(cb[0] * W, cb[1] * H - 2,
                                                               cb[2] * W, cb[3] * H + 2)))
        if not printed or printed == lab(cap):
            continue
        donor = next((m for m, _ in figs if m is not n and m.get("page_file") == pf
                      and lab(m.get("caption")) == printed
                      and not (m.get("image") or m.get("image_local") or m.get("panels"))), None)
        if donor is None:
            continue
        n["caption"] = donor["caption"]
        if donor.get("caption_marks") is not None:
            n["caption_marks"] = donor["caption_marks"]
        n["number"] = donor.get("number") or printed
        db = (donor.get("caption_box") or (donor.get("boxes") or [{}])[0]).get("bbox")
        if db:
            n["caption_box"] = {**n["caption_box"], "bbox": [min(cb[0], db[0]), min(cb[1], db[1]),
                                                           max(cb[2], db[2]), max(cb[3], db[3])]}
        gone.append(id(donor))
        fixed += 1
    # 2. a layer crop of several listed figures hands its caption to the one over it
    listed = [m for m, _ in figs if m.get("a2_block_n") is not None or m.get("special_source")]
    for n, _p in figs:
        if (id(n) in gone or n in listed or not (n.get("caption") or "").strip()
                or not n.get("boxes")):
            continue
        bb = clip(n.get("image_bbox") or n["boxes"][0]["bbox"])
        held = [m for m in listed if m.get("page_file") == n.get("page_file")
                and area(clip(m.get("image_bbox") or m["boxes"][0]["bbox"]))
                and inter(bb, clip(m.get("image_bbox") or m["boxes"][0]["bbox"]))
                >= 0.8 * area(clip(m.get("image_bbox") or m["boxes"][0]["bbox"]))]
        if len(held) < 2:
            continue
        cb = (n.get("caption_box") or {}).get("bbox")
        if not cb:
            continue
        over = [m for m in held if not (m.get("caption") or "").strip()
                and min(cb[2], (m.get("image_bbox") or m["boxes"][0]["bbox"])[2])
                - max(cb[0], (m.get("image_bbox") or m["boxes"][0]["bbox"])[0])
                > 0.5 * (cb[2] - cb[0])]
        if len(over) != 1:
            continue
        m = over[0]
        for k in ("caption", "caption_marks", "caption_box", "number", "caption_ink",
                  "caption_print_font", "caption_print_size_pt", "caption_line_count"):
            if n.get(k) is not None:
                m[k] = n[k]
        gone.append(id(n))
        fixed += 1
    # 3. A CAPTION-ONLY NODE BELONGS TO THE PICTURE OVER IT (CHE11L-ch08, 2026-11-07).
    # A2S read the apparatus pictures (Fig 8.5, 8.8, 8.11, 8.12(a)/(b), 8.15, 8.17) and the
    # structures over their names (`3-Ethyl-5-methylheptane`, `Benzene`) without the caption
    # line under them, which it judged a separate block. The caption became a figure of its own
    # whose "picture" was a crop of the caption's own lines, and the real picture shipped
    # uncaptioned -- each figure twice in chapter.md. A captioned node with no measured picture
    # box and no page read gives its caption to the uncaptioned listed picture standing just
    # over it (overlapping it across, the nearest such), and leaves.
    pics = [m for m, _ in figs if id(m) not in gone and m.get("image_bbox")
            and (m.get("a2_block_n") is not None or m.get("special_source"))]
    taken = set()
    # CHE12O: A2's own caption block may join too, when the picture is A2's block JUST before
    # it -- Fig. 6.8 (zone refining, ch06 p017): A2 read the drawing (block 3) and its caption
    # (block 4) as two blocks, and the drawing shipped uncaptioned beside a picture-less
    # `Fig. 6.8` node (2026-11-18).
    _next_block = (doc.get("book_id") or "").startswith("CHE12O")
    for n, _p in figs:
        cap = (n.get("caption") or "").strip()
        a2n = n.get("a2_block_n")
        if (id(n) in gone or not cap or n.get("image_bbox") or n.get("special_source")
                or (a2n is not None and not _next_block) or n.get("panels") or not n.get("boxes")
                or re.match(r"(?i)\s*table\b", cap)):
            continue
        cb = n["boxes"][0].get("bbox")
        if not cb or len(cb) != 4:
            continue
        best = None
        for m in pics:
            if (m.get("page_file") != n.get("page_file") or id(m) in taken
                    or (m.get("caption") or "").strip()):
                continue
            if a2n is not None and m.get("a2_block_n") != a2n - 1:
                continue
            mb = m["image_bbox"]
            across = min(cb[2], mb[2]) - max(cb[0], mb[0])
            gap = cb[1] - mb[3]
            if across > 0.4 * min(cb[2] - cb[0], mb[2] - mb[0]) and -0.02 <= gap <= 0.06:
                if best is None or gap < best[0]:
                    best = (gap, m)
        if best is None:
            continue
        m = best[1]
        for k in ("caption", "caption_marks", "caption_box", "number", "caption_ink",
                  "caption_print_font", "caption_print_size_pt", "caption_line_count",
                  "caption_line_geom"):
            if n.get(k) is not None:
                m[k] = n[k]
        if not m.get("caption_box"):
            m["caption_box"] = {"bbox": cb}
        if not m.get("number") and lab(cap):
            m["number"] = lab(cap)
        taken.add(id(m))
        gone.append(id(n))
        fixed += 1
    # 4. AN UNREAD CROP OVER A READ PICTURE gives that picture its caption (CHE11L-ch04 p019).
    # Fig. 4.8's caption went to a layer crop spanning both columns -- half of Fig. 4.7 and the
    # potential-energy curve -- while A2's own crop of the curve stood uncaptioned (and the exact
    # page could not overlay it: one picture per place). A captioned node no page read listed,
    # holding an uncaptioned listed picture (80% of it inside) whose foot the caption box sits
    # under, hands the caption to that picture and leaves.
    for n, _p in figs:
        cap = (n.get("caption") or "").strip()
        cb = (n.get("caption_box") or {}).get("bbox")
        if (id(n) in gone or not cap or not cb or n in listed or not n.get("image_bbox")
                or n.get("panels")):
            continue
        nb = clip(n["image_bbox"])
        under = []
        for m in pics:
            if (id(m) in gone or id(m) in taken or m.get("page_file") != n.get("page_file")
                    or (m.get("caption") or "").strip()):
                continue
            mb = clip(m["image_bbox"])
            if not area(mb) or inter(nb, mb) < 0.8 * area(mb) or area(nb) < 1.3 * area(mb):
                continue
            across = min(cb[2], mb[2]) - max(cb[0], mb[0])
            if across > 0.5 * (cb[2] - cb[0]) and -0.02 <= cb[1] - mb[3] <= 0.05:
                under.append(m)
        if len(under) != 1:
            continue
        m = under[0]
        for k in ("caption", "caption_marks", "caption_box", "number", "caption_ink",
                  "caption_print_font", "caption_print_size_pt", "caption_line_count",
                  "caption_line_geom"):
            if n.get(k) is not None:
                m[k] = n[k]
        taken.add(id(m))
        gone.append(id(n))
        fixed += 1
    if gone:
        def prune(kids):
            out = []
            for k in kids:
                if isinstance(k, dict) and id(k) in gone:
                    continue
                if isinstance(k, dict) and isinstance(k.get("children"), list):
                    k["children"] = prune(k["children"])
                out.append(k)
            return out
        doc["tree"][:] = prune(doc["tree"])
    return fixed


def _captions_to_read_figures(tree):
    """Chemistry: a numbered caption the text layer hung on its OWN crop moves to the figure the
    page read listed directly above that caption, and the layer crop goes.

    CHE11O-ch05 (2026-11-16): Fig. 5.3's caption (right column, p003) sat on a layer crop of the
    LEFT column's Fig. 5.2 art, and Fig. 5.9's (p013) on a strip cut across both columns, while
    the real Fig. 5.3 / 5.9 drawings -- A2 blocks cut by A2S -- shipped uncaptioned. A caption
    moves only when (a) its figure carries no A2 block / A2S read, (b) an uncaptioned, unnumbered
    read figure on the same page ends at most 6% of the page above the caption's top, overlaps
    its width by half and is not the layer crop's own region, and (c) read figures cover 60% of
    the layer crop (it is a copy of read art), so nothing the reads miss is lost. Returns count."""
    def walk(ns):
        for n in ns:
            yield n
            yield from walk(n.get("children") or [])

    def area(b):
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    def inter(a, b):
        return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])

    nodes = list(walk(tree))
    figs = [n for n in nodes if n.get("kind") == "figure" and n.get("boxes")]
    read = lambda n: n.get("a2_block_n") is not None or bool(n.get("special_source"))
    img = lambda n: n.get("image_bbox") or n["boxes"][0].get("bbox")
    moved, drop = 0, set()
    for n in figs:
        cb = (n.get("caption_box") or {}).get("bbox")
        if read(n) or not cb or not n.get("number") or not (n.get("caption") or "").strip():
            continue
        pf = n.get("page_file") or ""
        own = img(n)
        cands = []
        for m in figs:
            mb = img(m)
            if (m is n or not read(m) or (m.get("page_file") or "") != pf or m.get("number")
                    or (m.get("caption") or "").strip() or m.get("panels") or not mb):
                continue
            gap = cb[1] - mb[3]
            wide = min(cb[2], mb[2]) - max(cb[0], mb[0])
            if -0.01 <= gap <= 0.06 and wide >= 0.5 * (cb[2] - cb[0]) \
                    and inter(mb, own) < 0.5 * area(mb):
                cands.append((gap, m))
        if not cands:
            continue
        covered = sum(inter(own, img(m)) for m in figs
                      if m is not n and read(m) and (m.get("page_file") or "") == pf)
        if area(own) and covered < 0.6 * area(own):
            continue
        m = min(cands, key=lambda t: t[0])[1]
        for k in list(n):
            if k.startswith("caption") or k == "number":
                m[k] = n[k]
        m["boxes"] = list(m["boxes"]) + [n["caption_box"]]
        drop.add(id(n))
        moved += 1
    if drop:
        def prune(kids):
            out = []
            for k in kids:
                if isinstance(k, dict) and id(k) in drop:
                    continue
                if isinstance(k, dict) and isinstance(k.get("children"), list):
                    k["children"] = prune(k["children"])
                out.append(k)
            return out
        tree[:] = prune(tree)
    return moved


def _order_numbered_floats(tree):
    """Chemistry: numbered tables (or figures) of one page that stand out of number order among
    their siblings are put back in order -- only when the page's reading order (left column,
    then right; top to bottom) agrees with the numbers, so a layout the book itself prints out
    of sequence keeps its order.

    CHE11O-ch04 p009 (2026-11-17): Tables 4.2 and 4.3 are stacked in the right column, both
    placed by A2S with no A2 block number, and came out 4.3 before 4.2 -- in the JSON, the
    Markdown and the passages. Returns the number of sibling lists reordered."""
    def num(n):
        m = re.match(r"^\s*(\d+)\.(\d+)", str(n.get("number") or ""))
        return (int(m.group(1)), int(m.group(2))) if m else None

    def key(n):
        b = (n.get("boxes") or [{}])[0].get("bbox") or [0, 0, 0, 0]
        return (0 if (b[0] + b[2]) / 2 < 0.5 else 1, b[1])

    fixed = 0

    def visit(kids):
        nonlocal fixed
        groups = {}
        for i, k in enumerate(kids):
            if isinstance(k, dict) and k.get("kind") in ("table", "figure") and num(k) \
                    and (k.get("boxes") or [{}])[0].get("bbox"):
                groups.setdefault((k["kind"], k.get("page_file")), []).append(i)
        for idx in groups.values():
            if len(idx) < 2:
                continue
            nodes = [kids[i] for i in idx]
            by_num = sorted(nodes, key=num)
            if by_num != nodes and by_num == sorted(nodes, key=key):
                for i, n in zip(idx, by_num):
                    kids[i] = n
                fixed += 1
        for k in kids:
            if isinstance(k, dict) and isinstance(k.get("children"), list):
                visit(k["children"])
    visit(tree)
    return fixed


def _drop_display_crumbs(tree):
    """CHE11O: a text-layer paragraph left beside the display it was read into goes.

    CHE11O-ch05 p007 (2026-11-17): A2S read Eq. (5.8)-(5.10) as one display ending `Thus V = k2 T`;
    the layer's own copy of that last row stayed as `= Thus V = k2 T (5.1` -- the same A2 block,
    printed again under the display. A text-layer paragraph goes when a neighbouring display
    (±2 siblings) carries the SAME A2 block number and holds every one of its characters
    (letters/digits, after a trailing equation number, whole or cut, is removed). Returns count."""
    key = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    # raised/lowered letters and digits read as plain ones (`ᵃMetallic` = `aMetallic`)
    fold = lambda t: key(unicodedata.normalize("NFKC", t or ""))
    gone = 0

    def visit(kids):
        nonlocal gone
        drop = set()
        for i, k in enumerate(kids):
            if not isinstance(k, dict):
                continue
            if (k.get("kind") == "para" and k.get("source") == "text_layer"
                    and k.get("a2_block_n") is not None and not k.get("latex")):
                body = re.sub(r"\(\s*\d+(\.\d*)?\s*\)?\s*$", "", (k.get("body") or "").strip())
                kb = key(body)
                if len(kb) >= 4 and any(
                        m is not k and isinstance(m, dict) and m.get("latex")
                        and m.get("a2_block_n") == k.get("a2_block_n")
                        and kb in key(m.get("body"))
                        for m in kids[max(0, i - 2):i + 3]):
                    drop.add(id(k))
            # ...and one with NO A2 block that is a display's layer copy: it ends on an equation
            # number and every word of it is in the displays beside it on its page. CHE11L-ch09
            # p022 kept `Calcium carbide CaC2 + 2H2O Ca(OH)2 + C2H2 (9.57)` -- eq. 9.57's layer
            # text plus eq. 9.56's `(Calcium carbide)` label -- between the two displays
            # (2026-11-18). Short ones only, so a sentence that merely names the species stays.
            # (the number may also OPEN the copy, or be all of it: CHE11O-ch08 p009 kept
            # `(8.37) 0 +1 –1 +2 –1 0 Mg (s) + 2HCl (aq) → ...` and p008 a bare `(8.31` --
            # the display's oxidation numbers read as a row of digits ahead of the formula)
            if (id(k) not in drop and isinstance(k, dict)
                    and k.get("kind") == "para" and k.get("source") == "text_layer"
                    and not k.get("latex")
                    and re.search(r"\(\s*\d+\.\d+\s*\)\s*$|^\s*\(\s*\d+\.\d+\s*\)?",
                                  k.get("body") or "")):
                _nm = (re.search(r"\(\s*\d+\.\d+\s*\)\s*$", k.get("body") or "")
                       or re.match(r"\s*\(\s*\d+\.\d+\s*\)?", k.get("body") or ""))
                rest = (k.get("body") or "").replace(_nm.group(0), " ", 1)
                words = re.findall(r"[a-z0-9]+", rest.lower())
                num = "(" + re.search(r"\d+\.\d+", _nm.group(0)).group(0) + ")"
                beside = [m for m in kids[max(0, i - 2):i + 3]
                          if m is not k and isinstance(m, dict) and m.get("latex")
                          and m.get("page_file") == k.get("page_file")]
                near = {w for m in beside
                        for w in re.findall(r"[a-z0-9]+", (m.get("body") or "").lower())}
                # the display must carry the SAME number, or dropping the copy loses it
                numbered = any(re.sub(r"\s", "", m.get("eq_number") or "") == num
                               for m in beside)
                # letters only: oxidation numbers set over a display come out between its
                # symbols in the display's body but as a separate row in the copy
                letters = lambda t: re.sub(r"[^a-z]", "", (t or "").lower())
                # (any display beside it: the layer reads ACROSS the line, so `(8.37)` -- eq.
                # 8.37's number -- led eq. 8.38's formula)
                same_letters = len(letters(rest)) >= 6 and any(
                    letters(rest) in letters(m.get("body")) for m in beside)
                # (a BARE number stays: it is where the MD shows the display's number)
                if numbered and words and (same_letters or (
                        2 <= len(words) <= 15 and all(w in near for w in words))):
                    drop.add(id(k))
            # ...and a layer piece of a line A2 read whole, left beside it: Table 11.2's footnote
            # line reached the layer as `aMetallic radius,` + the rest, A2 read all of it into the
            # second piece, and the first printed again (CHE11O-ch11 p004, 2026-11-18). It goes
            # when its letters lie inside the next/previous agent paragraph on the SAME line.
            # (a layer SIDE NOTE comes through as a childless `box`: ch11's `aMetallic radius,`)
            if (id(k) not in drop and isinstance(k, dict)
                    and (k.get("kind") == "para"
                         or (k.get("kind") == "box" and not k.get("children")))
                    and k.get("source") == "text_layer" and not k.get("latex")):
                nk = fold(k.get("body"))
                kb0 = ((k.get("boxes") or [{}])[0].get("bbox") or [])
                for m in (kids[i - 1] if i else None, kids[i + 1] if i + 1 < len(kids) else None):
                    if not (isinstance(m, dict) and m.get("kind") == "para"
                            and m.get("source") != "text_layer"
                            and m.get("page_file") == k.get("page_file")):
                        continue
                    mb0 = ((m.get("boxes") or [{}])[0].get("bbox") or [])
                    same_line = (len(kb0) == 4 and len(mb0) == 4
                                 and abs(kb0[1] - mb0[1]) < 0.006)
                    if len(nk) >= 6 and same_line and nk in fold(m.get("body")):
                        drop.add(id(k))
                        break
            if isinstance(k, dict) and isinstance(k.get("children"), list):
                visit(k["children"])
        if drop:
            kids[:] = [k for k in kids if id(k) not in drop]
            gone += len(drop)
    visit(tree)
    return gone


def _drop_panel_copies(tree):
    """Chemistry: drop an uncaptioned figure that is a second crop of one panel of a captioned,
    panelled figure on the same page.

    CHE11O-ch03 p015 (2026-11-16): A2 listed the two Fig. 3.6 graphs as separate figure blocks,
    so A2S cut them as two uncaptioned pictures, while the layer's figure carries the caption and
    the (a)/(b) panels -- every graph shipped twice. A figure goes only when it has no caption,
    number or panels of its own and 70% of its box lies inside one panel's box. Returns the count."""
    def walk(ns):
        for n in ns:
            yield n
            yield from walk(n.get("children") or [])

    def area(b):
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    nodes = list(walk(tree))
    panels = [((n.get("page_file") or ""), p["bbox"]) for n in nodes
              if n.get("kind") == "figure" and (n.get("caption") or "").strip()
              for p in n.get("panels") or [] if p.get("bbox")]
    if not panels:
        return 0
    drop = set()
    for n in nodes:
        if (n.get("kind") != "figure" or n.get("panels") or n.get("number")
                or (n.get("caption") or "").strip()):
            continue
        bb = n.get("image_bbox") or ((n.get("boxes") or [{}])[0].get("bbox"))
        if not bb or not area(bb):
            continue
        pf = n.get("page_file") or ""
        for q, pb in panels:
            ov = [max(bb[0], pb[0]), max(bb[1], pb[1]), min(bb[2], pb[2]), min(bb[3], pb[3])]
            if q == pf and area(ov) >= 0.7 * area(bb):
                drop.add(id(n))
                break
    if not drop:
        return 0

    def prune(kids):
        out = []
        for k in kids:
            if isinstance(k, dict) and id(k) in drop:
                continue
            if isinstance(k, dict) and isinstance(k.get("children"), list):
                k["children"] = prune(k["children"])
            out.append(k)
        return out
    tree[:] = prune(tree)
    return len(drop)


def _drop_layer_dupe_figures(doc, pdf, pf_index):
    """Chemistry: drop a picture only the text layer found when the chapter already holds it.

    A2 reads each page image and lists every figure on it; the layer's image/drawing clustering
    adds crops A2 never listed. Looked at one by one (CHE11L ch02-ch09, 2026-11-07), all 19 were
    the Rydberg display (ch02 p017), Table 2.6 whole (p038), exercise text (p045), the EXERCISES
    tab (ch03 p023), formula lines (ch04 p035/p036, ch08 p037, ch09 p017), the summary page's
    tinted text (ch05 p029, ch08 p036), or second crops of a listed figure (ch04 p025, ch05 p006,
    ch08 p028, ch09 p021/p026) -- shipped as `![](...)` pictures beside the same content.
    A figure with no caption, number, panels, A2 block or A2S read goes when (a) 80% of the
    words the print sets inside its box are already in the chapter's text, or (b) it holds no
    words and half of it lies on a figure A2 listed. Anything else stays. Returns the count."""
    def walk(ns):
        for n in ns:
            yield n
            yield from walk(n.get("children") or [])
    nodes = list(walk(doc["tree"]))
    tok = lambda t: re.findall(r"[a-z]{3,}|\d{2,}", (t or "").lower())
    have = set()
    for n in nodes:
        for k in ("body", "caption", "title", "text", "latex", "table_text"):
            if isinstance(n.get(k), str):
                have.update(tok(n[k]))
        for it in n.get("items") or []:
            have.update(tok(it.get("body")))
    figs = [n for n in nodes if n.get("kind") == "figure" and n.get("boxes")]
    listed = [n for n in figs if n.get("a2_block_n") is not None or n.get("special_source")]
    # every box a page read stands behind: listed figures, A2S tables and displays, A2 blocks
    read_boxes = []
    for m in nodes:
        if m.get("a2_block_n") is None and not m.get("special_source") and not m.get("latex"):
            continue
        bs = ([m["image_bbox"]] if m.get("kind") == "figure" and m.get("image_bbox")
              else [b_.get("bbox") for b_ in m.get("boxes") or [] if b_.get("bbox")])
        for b_ in bs:
            read_boxes.append(((m.get("page_file") or ""), b_))

    def clip(b):
        return [max(0.0, min(1.0, v)) for v in b]

    def area(b):
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    def inter(a, b):
        return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])

    drop = set()
    for n in figs:
        if (n in listed or (n.get("caption") or "").strip() or n.get("number")
                or n.get("panels")):
            continue
        pf = n.get("page_file") or n["boxes"][0].get("page_file")
        if pf not in pf_index:
            continue
        bb = clip(n["boxes"][0].get("bbox") or [0, 0, 0, 0])
        if not area(bb):
            continue
        page = pdf[pf_index[pf]]
        W, H = page.rect.width, page.rect.height
        import pymupdf
        # whole words whose centre lies in the box (a clip cuts `processes` to `cesses`)
        words = []
        for w_ in page.get_text("words"):
            cx, cy = (w_[0] + w_[2]) / 2 / W, (w_[1] + w_[3]) / 2 / H
            if bb[0] <= cx <= bb[2] and bb[1] <= cy <= bb[3]:
                words += tok(w_[4])
        if words:
            if sum(1 for w in words if w in have) >= 0.8 * len(words):
                drop.add(id(n))
        else:
            # a picture with no text layer (a display or a table set as an image, a second
            # crop of a figure): it goes only when a page read covers 40% of it
            on = sum(inter(bb, clip(b_)) for q, b_ in read_boxes if q == pf)
            # ...or it is a strip a line or two high (a display set as an image -- the Rydberg
            # formula ch02 p017, `BF3 + :NH3 -> F3B:NH3` ch04 p036 -- or a tint band, ch05
            # p029): a picture is taller than 8% of the page
            strip = (bb[3] - bb[1]) < 0.08 and area(bb) < 0.03
            if min(on, area(bb)) >= 0.4 * area(bb) or strip:
                drop.add(id(n))
    if not drop:
        return 0

    def prune(kids):
        out = []
        for k in kids:
            if isinstance(k, dict) and id(k) in drop:
                continue
            if isinstance(k, dict) and isinstance(k.get("children"), list):
                k["children"] = prune(k["children"])
            out.append(k)
        return out
    doc["tree"][:] = prune(doc["tree"])
    return len(drop)


def _drop_equation_art(tree):
    """A picture printed INSIDE a display equation is part of that equation, not a figure.

    CHE11L-ch01 p010 places `SI unit of mass / SI unit of volume` as an image inside the display
    `SI unit of density = ... = kg/m³ or kg m⁻³`. The display is in the tree as LaTeX (A2S); the
    image became a figure node of its own, `_caption_under_photo` gave it the display's next row
    `= kg m³ or kg m⁻³` as a caption, and the MD printed that row twice (user, 2026-11-07).
    Dropped: an uncaptioned, unnumbered figure no agent read (no `a2_block_n`) whose box lies
    mostly inside a display's box on the same page. Gated by design `equation_art_inline`."""
    displays = {}
    for n in _walk_nodes(tree):
        if n.get("latex") and n.get("kind") != "figure":
            for b in n.get("boxes") or []:
                if b.get("bbox") and b.get("page_file"):
                    displays.setdefault(b["page_file"], []).append(b["bbox"])

    def inside(bb, pf):
        a = max(1e-9, (bb[2] - bb[0]) * (bb[3] - bb[1]))
        for d in displays.get(pf, []):
            ix = min(bb[2], d[2]) - max(bb[0], d[0])
            iy = min(bb[3], d[3]) - max(bb[1], d[1])
            if ix > 0 and iy > 0 and ix * iy / a >= 0.7:
                return True
        return False

    def is_art(n):
        if n.get("kind") != "figure" or (n.get("caption") or "").strip() or n.get("number"):
            return False
        if n.get("a2_block_n") is not None or n.get("panels") or not n.get("boxes"):
            return False
        b = n["boxes"][0]
        return bool(b.get("bbox")) and inside(b["bbox"], b.get("page_file") or n.get("page_file"))

    dropped = 0

    def prune(kids):
        nonlocal dropped
        keep = []
        for k in kids:
            if isinstance(k, dict) and is_art(k):
                dropped += 1
                continue
            if isinstance(k, dict) and isinstance(k.get("children"), list):
                k["children"] = prune(k["children"])
            keep.append(k)
        return keep

    if isinstance(tree, list):
        tree[:] = prune(tree)
    elif isinstance(tree, dict) and isinstance(tree.get("children"), list):
        tree["children"] = prune(tree["children"])
    return dropped


def _caption_under_photo(n, page, pf, folio, cdir):
    """A photograph with its name printed under it, inside the photo's measured box, has that
    name as its caption -- as TEXT, with the picture re-cut to the photograph alone."""
    if (n.get("caption") or "").strip() or n.get("number") or not n.get("boxes"):
        return False
    box = n["boxes"][0]
    if not box.get("bbox"):
        return False
    rect = page.rect
    area = _box_px(box["bbox"], rect)
    photos = []
    for info in page.get_image_info():
        r = info["bbox"]
        ix = min(r[2], area[2]) - max(r[0], area[0])
        iy = min(r[3], area[3]) - max(r[1], area[1])
        a = max(1e-6, (r[2] - r[0]) * (r[3] - r[1]))
        if ix > 0 and iy > 0 and ix * iy / a >= 0.5 and (r[2] - r[0]) * (r[3] - r[1]) > 2000:
            photos.append([max(r[0], area[0]), max(r[1], area[1]),
                           min(r[2], area[2]), min(r[3], area[3])])
    if not photos:
        return False
    ph = [min(p[0] for p in photos), min(p[1] for p in photos),
          max(p[2] for p in photos), max(p[3] for p in photos)]
    lines = [l for l in _pdf_lines(page, area) if l["bbox"][1] >= ph[3] - 2]
    if not lines or len(lines) > 3 or sum(len(l["text"]) for l in lines) > 80:
        return False
    if all(re.fullmatch(r"\(?[a-z]{1,3}\)?", l["text"]) for l in lines):
        return False                                # panel letters, not a caption
    cap, marks, starts = "", [], []
    for l in lines:
        if cap:
            cap += " "
        starts.append(len(cap))
        for s in l["spans"]:
            t = s["text"]
            if not t:
                continue
            a = len(cap)
            cap += t
            if _is_bold(s) and t.strip():
                marks.append({"from": a + (len(t) - len(t.lstrip())), "to": a + len(t.rstrip()),
                              "b": True})
        cap = cap.rstrip()
    cap = re.sub(r"\s+", " ", cap).strip()
    lb = [min(l["bbox"][0] for l in lines), min(l["bbox"][1] for l in lines),
          max(l["bbox"][2] for l in lines), max(l["bbox"][3] for l in lines)]
    n["caption"] = cap
    n["caption_marks"] = [m for m in marks if m["to"] <= len(cap)]
    n["caption_line_starts"] = starts
    n["caption_line_count"] = len(lines)
    n["caption_print_size_pt"] = round(lines[0]["spans"][0]["size"], 2)
    n["caption_box"] = {"page": folio, "page_file": pf, "src": "measured",
                        "bbox": _norm_box(lb, rect)}
    n["caption_source"] = "pdf-text-layer"
    # The artwork is the photograph alone, re-cut, so the caption is not printed twice.
    n["boxes"] = [{**box, "bbox": _norm_box(ph, rect), "src": "measured",
                   "page_file": pf, "page": folio}] + n["boxes"][1:]
    local = n.get("image_local")
    if local:
        import pymupdf
        pad = 2.0
        clip = pymupdf.Rect(max(0, ph[0] - pad), max(0, ph[1] - pad),
                            min(rect.width, ph[2] + pad), min(rect.height, ph[3] + pad))
        page.get_pixmap(dpi=200, clip=clip).save(os.path.join(cdir, local))
        n.pop("image", None)
        n.pop("image_sha256", None)
        # The crop's rect is now THIS clip. Left at the first cut's rect (which took in the
        # caption), the render stretched the photo over its own caption (BIO11L ch05 p002,
        # Katherine Esau).
        n["image_bbox"] = _norm_box([clip.x0, clip.y0, clip.x1, clip.y1], rect)
    return True


def _question_boxes(questions, page, pf, folio):
    """Each exercise question's OWN measured box, from the PDF lines in their shared region."""
    rect = page.rect
    area = _box_px(questions[0]["boxes"][0]["bbox"], rect)
    area = [area[0] - 2, area[1] - 2, area[2] + 2, area[3] + 2]
    lines = _pdf_lines(page, area)
    starts = {}
    for i, l in enumerate(lines):
        m = re.match(r"^(\d{1,2})\.(?:\s|$)", l["text"])
        if m and m.group(1) not in starts:
            starts[m.group(1)] = i
    nums = [str(q.get("number")) for q in questions]
    if not all(k in starts for k in nums):
        return False
    order = sorted(nums, key=lambda k: starts[k])
    for k, q in zip(nums, questions):
        a = starts[k]
        nxt = [starts[o] for o in order if starts[o] > a]
        b = min(nxt) if nxt else len(lines)
        own = lines[a:b]
        bb = [min(l["bbox"][0] for l in own), min(l["bbox"][1] for l in own),
              max(l["bbox"][2] for l in own), max(l["bbox"][3] for l in own)]
        q["boxes"] = [{"page": folio, "page_file": pf, "src": "measured",
                       "bbox": _norm_box(bb, rect)}]
        q["line_count"] = len(own)
        if len(own) > 1:
            gaps = sorted(own[j + 1]["bbox"][3] - own[j]["bbox"][3] for j in range(len(own) - 1))
            q["line_pitch_pt"] = round(gaps[len(gaps) // 2], 2)
        # WHERE THE TEXT HANGS: from the number to the text on its own baseline. It differs by
        # chapter -- 18pt in BIO11L ch07, 20.9pt in ch13 -- and the stylesheet's one 6.5mm
        # (18.4pt) set ch13's turnover lines 2.5pt left of the book's and wrapped Q4 a word early.
        # `_pdf_lines` joins a baseline's spans, so the number is found among the spans.
        sps = sorted((s for s in lines[a].get("spans") or [] if s["text"].strip()),
                     key=lambda s: s["bbox"][0])
        if sps and re.fullmatch(r"\d{1,2}\.", sps[0]["text"].strip()) and len(sps) > 1:
            hang = sps[1]["bbox"][0] - sps[0]["bbox"][0]
            if 10.0 <= hang <= 40.0:
                q["hang_pt"] = round(hang, 1)
        q.pop("char_ranges", None)
    return True


def _distribute_question_boxes(questions):
    """Each exercise question takes ITS OWN measured lines, not the whole list's.

    BIO12L ch03 p050: the twelve questions came out of the exercise split each carrying all
    sixteen boxes of the list they were cut from, so the render set every question at once in
    the first and the page's questions stacked into its top half. In the book a question opens
    at the question indent and its sub-parts sit further in; walking the boxes top to bottom, a
    box at the question indent starts the next question and an indented box joins the current
    one. Applied only when every question shares the same box list and the question-indent
    boxes are exactly as many as the questions. Each question gets the union of its boxes.
    Returns the number of questions given boxes.
    """
    if len(questions) < 2 or not all(len(q.get("boxes") or []) > 1 for q in questions):
        return 0
    key = json.dumps([b.get("bbox") for b in questions[0]["boxes"]])
    if any(json.dumps([b.get("bbox") for b in q["boxes"]]) != key for q in questions[1:]):
        return 0
    boxes = sorted(questions[0]["boxes"], key=lambda b: b["bbox"][1])
    indent = min(b["bbox"][0] for b in boxes)
    starts = [i for i, b in enumerate(boxes) if b["bbox"][0] <= indent + 0.015]
    if len(starts) != len(questions):
        return 0
    for k, q in enumerate(questions):
        mine = boxes[starts[k]:(starts[k + 1] if k + 1 < len(starts) else len(boxes))]
        bb = [round(min(b["bbox"][0] for b in mine), 4), round(min(b["bbox"][1] for b in mine), 4),
              round(max(b["bbox"][2] for b in mine), 4), round(max(b["bbox"][3] for b in mine), 4)]
        q["boxes"] = [{**mine[0], "bbox": bb}]
    return len(questions)


def _distribute_after_continued_part(questions):
    """The questions on the page a continued question's parts spill onto get their own boxes.

    BIO12L ch10 p187: question 4's options (b)-(d) print at the head of the page (parts with
    `page_file` and `region`), then questions 5-13. The exercises span two pages, so the
    questions carry two different box lists and `_distribute_question_boxes` declined them all;
    5-13 kept every box on p187, the continuation strip included, and the render set them over
    (b)-(d). Per page's box list, the box a continued part claims is dropped and the rest are
    distributed as usual. Only pages holding such a part are touched. Returns questions given boxes.
    """
    claimed = {json.dumps([round(v, 4) for v in sp["region"]])
               for q in questions for sp in q.get("parts") or []
               if sp.get("page_file") and sp.get("region")}
    if not claimed:
        return 0
    groups = collections.defaultdict(list)
    for q in questions:
        if len(q.get("boxes") or []) > 1:
            groups[json.dumps([b.get("bbox") for b in q["boxes"]])].append(q)
    done = 0
    for grp in groups.values():
        boxes = grp[0]["boxes"]
        keep = [b for b in boxes
                if json.dumps([round(v, 4) for v in b.get("bbox") or []]) not in claimed]
        if len(keep) == len(boxes) or len(grp) < 2:
            continue
        for q in grp:
            q["boxes"] = keep
        got = _distribute_question_boxes(grp)
        if not got:
            for q in grp:
                q["boxes"] = boxes
        done += got
    return done


def _list_marks_from_pdf(n, page):
    """Bold and italic the PDF prints inside a list's box, onto items that lack them.

    A2 read the three steps of the fungal sexual cycle as one list block and the layer's runs
    covered only item (i), so `karyogamy` in item (ii) printed bold in the book and plain in
    every output (BIO11L ch02 p017). Returns the number of marks added.

    ONLY THE COPIES THE BOOK STYLES. A styled run used to mark its first unmarked occurrence
    even when the item already carried it: BIO12L ch05 p095 bolds `In capping` and `In
    tailing`, the join had both right, and this added bold to the earlier `called as capping
    and tailing` too. So a word gets a mark only while the box prints more styled copies of it
    than the items already carry, and the copy chosen is the one preceded by the word the book
    prints before the run.
    """
    runs = collections.defaultdict(list)          # (style, text) -> [word printed before it]
    for l in _pdf_lines(page, _box_px(n["boxes"][0]["bbox"], page.rect)):
        before = ""
        for s in l["spans"]:
            st = "b" if _is_bold(s) else "i" if _is_italic(s) else None
            t = re.sub(r"\s+", " ", s["text"]).strip(" ,;:.()")
            if st and len(re.sub(r"[^A-Za-z]", "", t)) >= 3:
                runs[(st, t)].append((re.findall(r"[A-Za-z0-9]+", before) or [""])[-1].lower())
            before += s["text"]
    added = 0
    for (st, t), prevs in runs.items():
        rx = re.compile(r"(?<![A-Za-z0-9])" + r"\s+".join(map(re.escape, t.split()))
                        + r"(?![A-Za-z0-9])")
        free, have = [], 0
        for it in n["items"]:
            body = it.get("body") or ""
            for m in rx.finditer(body):
                if any(x.get(st) and x["from"] < m.end() and x["to"] > m.start()
                       for x in it.get("marks") or []):
                    have += 1
                else:
                    word = (re.findall(r"[A-Za-z0-9]+", body[:m.start()]) or [""])[-1].lower()
                    free.append((it, m, word))
        for prev in prevs[have:]:
            if not free:
                break
            pick = next((f for f in free if f[2] == prev), free[0])
            free.remove(pick)
            it, m, _w = pick
            body = it.get("body") or ""
            marks = it.setdefault("marks", [])
            marks.append({"from": m.start(), "to": m.end(), st: True})
            marks.sort(key=lambda x: x["from"])
            it["body_md"] = ct.to_body_md(body, marks)
            added += 1
    return added


def _table_italics(n, page):
    """Italic fragments printed inside the table's box (genus and binomial names)."""
    area = _box_px(n["boxes"][0]["bbox"], page.rect)
    out = []
    for l in _pdf_lines(page, area):
        for s in l["spans"]:
            t = re.sub(r"\s+", " ", s["text"]).strip(" ,;:.")
            if _is_italic(s) and len(t) >= 2 and t not in out:
                out.append(t)
    return out


_SUB_FORM = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


_SUP_FORM = str.maketrans("0123456789–-+", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁻⁺")


def _table_rules(n, page):
    """The rules the book draws in a table: colour, weight and whether body ROWS are ruled.

    CHE11 rules Table 1.2 (SI definitions) on every row but Tables 1.1 and 1.4 only down their
    columns, under the header and round the outside -- and draws them 0.5pt #221f1f, where the
    stylesheet set every cell in Biology's .4pt peach (CHE11L-ch01, 2026-11-06). Measured off the
    page's own vector strokes inside the table's box; None when it draws none."""
    x0, y0, x1, y1 = _box_px(n["boxes"][0]["bbox"], page.rect)
    hs, vs, cols, widths, fills = [], [], collections.Counter(), collections.Counter(), []
    for d in page.get_drawings():
        r = d["rect"]
        if d.get("fill") and not d.get("color") and r.width > 20 and r.height > 6 and (
                x0 - 3 <= r.x0 and r.x1 <= x1 + 3 and y0 - 3 <= r.y0 and r.y1 <= y1 + 3):
            fills.append((r, "#%02x%02x%02x" % tuple(int(c * 255) for c in d["fill"][:3])))
            continue
        if not d.get("color") or d.get("fill"):
            continue
        if not (x0 - 3 <= r.x0 and r.x1 <= x1 + 3 and y0 - 3 <= r.y0 and r.y1 <= y1 + 3):
            continue
        if r.height < 1.0 and r.width > 8:
            hs.append(r)
        elif r.width < 1.0 and r.height > 4:
            vs.append(r)
        else:
            continue
        cols["#%02x%02x%02x" % tuple(int(c * 255) for c in d["color"][:3])] += 1
        widths[round(float(d.get("width") or 0.5), 2)] += 1
    out = {}
    # THE TWO GROUNDS: a band at the top is the header's, the largest the body's (Table 1.3's
    # lavender header over a peach body; the sampler kept one colour per table).
    if fills:
        body = max(fills, key=lambda f: f[0].width * f[0].height)
        top = min(fills, key=lambda f: f[0].y0)
        out["body_fill"] = body[1]
        if top is not body and top[1] != body[1] and top[0].y1 <= body[0].y0 + 2:
            out["header_fill"] = top[1]
    if hs or vs:
        ys = sorted({round(r.y0) for r in hs})
        xs = sorted({round(r.x0) for r in vs})
        # rows ruled: more horizontal rule heights than top + under-header + foot; columns
        # ruled: rules inside the table, not just its two sides
        out.update(color=cols.most_common(1)[0][0],
                   width_pt=widths.most_common(1)[0][0] if widths else 0.5,
                   rows_ruled=len(ys) > 3, cols_ruled=len(xs) > 2)
    return out or None


def _restore_symbol_glyphs(n, page):
    """Symbol-face glyphs A2 dropped from a table's cells, put back from the print (Chemistry).

    The layer sets Table 1.2's `Δ` in the Symbol face as a private-use code; A2 copied
    `frequency VCs` for `frequency ΔVCs` in all seven rows (CHE11L-ch01 p008, 2026-11-07). A
    Symbol glyph the page prints in the table's box right before a word the cell holds goes
    back on it. Returns the number of cells changed."""
    import render_print
    x0, y0, x1, y1 = _box_px(n["boxes"][0]["bbox"], page.rect)
    pairs = set()
    for font, size, col, op, d, chars, *_ in render_print._runs(page):
        if not str(font).split("+")[-1].startswith("Symbol"):
            continue
        for g, x, y, bb in chars:
            if g in "ΔΣΩπμαβγθλσνδ" and x0 <= x <= x1 and y0 <= y <= y1:
                pairs.add((g, round(x, 1), round(y, 1)))
    if not pairs:
        return 0
    # the letters printed right after each glyph (a subscript sits a little lower)
    glyphs = [(x, y, bb[2], g) for font, size, col, op, d, chars, *_ in render_print._runs(page)
              for g, x, y, bb in chars]
    follow = set()
    for g, gx, gy in pairs:
        nxt = sorted((q for q in glyphs if abs(q[1] - gy) < 4.0 and gx + 0.5 < q[0] < gx + 30),
                     key=lambda q: q[0])
        w, end = "", gx + 6.0
        for x, y, x1, c in nxt:
            if x - end > 2.5 or not c.isalnum():
                break
            w += c
            end = x1
        if w:
            follow.add((g, w))
    changed = 0
    grid = n.get("table_grid") or {}
    by_sym = collections.defaultdict(set)
    for g, w in follow:
        if w:
            by_sym[g].add(w)
    for g, ws in by_sym.items():
        # one pass, longest form first: `ΔVCs`, never `VΔCs` from a shorter `ΔV` read
        alts = "|".join(re.escape(w) for w in sorted(ws, key=len, reverse=True))
        rx = re.compile(r"(?<!" + re.escape(g) + r")(" + alts + r")(?![a-z])")
        for row in grid.get("cells") or []:
            for k, c in enumerate(row):
                if isinstance(c, str):
                    new = rx.sub(lambda m: g + m.group(1), c)
                    if new != c:
                        row[k] = new
                        changed += 1
    return changed


def _spanning_header(n, page, caption_anywhere=False):
    """A header line printed across a table's columns that the grid lost (Chemistry).

    Table 1.4 prints `Measurements/g` over its columns 1, 2 and Average; A2S read the column
    heads and dropped the line spanning them, so all three outputs lost it (CHE11L-ch01 p013,
    2026-11-07). A line inside the table's box, above its first row and below its caption,
    whose words are in no cell, becomes the first row, set under the column it is centred
    over. Returns 1 when a row was added."""
    g = n.get("table_grid") or {}
    cells = g.get("cells") or []
    if not cells or not n.get("boxes"):
        return 0
    tok = lambda t: re.findall(r"[a-z]+|\d+", (t or "").lower())
    have = {w for row in cells for c in row for w in tok(c)}
    area = _box_px(n["boxes"][0]["bbox"], page.rect)
    cap = (n.get("caption_box") or {}).get("bbox")
    cap_y1 = cap[3] * page.rect.height if cap else area[1]
    lines = [l for l in _pdf_lines(page, area) if (l["bbox"][1] + l["bbox"][3]) / 2 > cap_y1 + 1]
    head = [c for c in cells[0] if (c or "").strip()]
    if not lines or not head:
        return 0
    # where the head row prints, and each head cell's x
    xs, head_y = {}, None
    for l in lines:
        for sp in l["spans"]:
            t = sp["text"].strip()
            for k, c in enumerate(cells[0]):
                if c and t and t == c.strip() and k not in xs:
                    xs[k] = (sp["bbox"][0] + sp["bbox"][2]) / 2
                    head_y = sp["bbox"][1] if head_y is None else min(head_y, sp["bbox"][1])
    if head_y is None:
        return 0
    capw = set(tok(n.get("caption")))
    for l in lines:
        t = " ".join(sp["text"].strip() for sp in l["spans"] if sp["text"].strip())
        ws = tok(t)
        if set(ws) <= capw:
            continue                          # the caption's own second line
        big = {w for w in ws if len(w) >= 3}
        # CHE12 (`caption_anywhere`): its faux-bold caption copies interleave, so a caption
        # line reads `-1 ) for the first row Transition Table 4.4: Thermochemical ...` and
        # became Table 4.4's first row (CHE12L-ch04 p011)
        if caption_anywhere and (re.search(r"(?i)table\s+\d+\.\d+", t)
                                 or (big and len(big & capw) >= 0.7 * len(big))):
            continue
        if (l["bbox"][3] <= head_y + 0.5 and big and not big & have
                and not re.match(r"(?i)table\s", t)):
            cx = (l["bbox"][0] + l["bbox"][2]) / 2
            k = min(xs, key=lambda j: abs(xs[j] - cx)) if xs else 1
            # a line centred over several columns sits under the middle one's left neighbour
            # only when it is nearer that column; else the nearest head column takes it
            row = [""] * len(cells[0])
            row[k] = t
            g["cells"] = [row] + cells
            g["rows"] = len(g["cells"])
            if n.get("table_text"):
                n["table_text"] = " | ".join(row) + "\n" + n["table_text"]
            return 1
    return 0


def _measure_estimated_boxes(doc, pdf, pf_index):
    """AN ESTIMATED BOX IS MEASURED WHERE THE PRINT SETS THE NODE'S OPENING (CHE11).

    A2 block restored by `_rescue_lost_blocks` gets an ESTIMATED box -- a strip under the element
    before it. CHE11L-ch04 p026's `(ii) Formation of SF6 (sp3d2 hybridisation):` followed a
    20-line paragraph ending at y 720, so its box was y 0.90-1.01, off the page (BOX_OUT_OF_PAGE)
    -- the heading is printed at y 600. The text layer's line whose letters open the node's text
    is the node's first line: its box (and the lines after it, while they continue the text in
    the same column) replaces the estimate. Returns the count."""
    _sub = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")       # `SF₆` is `SF6` in the layer
    sq = lambda t: re.sub(r"[^a-z0-9]", "",
                          (t or "").translate(_FOLD_SCRIPTS).translate(_sub).lower())
    done = 0
    lines_of = {}
    for n in _walk_nodes(doc["tree"]):
        bx = n.get("boxes") or []
        if len(bx) != 1 or bx[0].get("src") != "estimated" or n.get("page_file") not in pf_index:
            continue
        text = n.get("title") if n.get("kind") == "section" else n.get("body")
        if n.get("kind") == "section" and n.get("number"):
            text = f"{n['number']} {text or ''}"
        st = sq(text)
        if len(st) < 12:
            continue
        pf = n["page_file"]
        if pf not in lines_of:
            page = pdf[pf_index[pf]]
            W, H = page.rect.width, page.rect.height
            lines_of[pf] = [([l["bbox"][0] / W, l["bbox"][1] / H, l["bbox"][2] / W, l["bbox"][3] / H],
                             sq("".join(s["text"] for s in l["spans"])))
                            for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
        ls = lines_of[pf]
        cands = [i for i, (bb, lt) in enumerate(ls)
                 if len(lt) >= 8 and st.startswith(lt[:min(len(lt), 24)])]
        for i, (bb, lt) in enumerate(ls):
            if i not in cands:
                continue
            box, got = list(bb), len(lt)
            for bb2, lt2 in ls[i + 1:]:
                if (got >= len(st) or not lt2 or abs(bb2[0] - box[0]) > 0.05
                        or bb2[1] - box[3] > 0.02 or st[got:got + len(lt2)][:12] != lt2[:12]):
                    break
                box = [min(box[0], bb2[0]), box[1], max(box[2], bb2[2]), max(box[3], bb2[3])]
                got += len(lt2)
            # a short opening (`Solution`, three times on ch02 p022) is only this node's when
            # the lines after it go on with its text
            if got < min(len(st), 20) and len(cands) > 1:
                continue
            bx[0]["bbox"] = [round(max(0.0, v), 4) for v in box[:2]] + \
                            [round(min(1.0, v), 4) for v in box[2:]]
            bx[0]["src"] = "measured"
            done += 1
            break
    return done


def _captions_from_a2_blocks(doc):
    """AN UNNUMBERED CAPTION A2 READ, LOST BY THE LAYER, ON THE PICTURE BESIDE IT (CHE11).

    CHE11L-ch09 p025: the portrait's name `FRIEDRICH AUGUST KEKULÉ (7th September 1829–13th July
    1896)`, printed under the photograph, was taken into the figure's box as drawing labels by
    the layer; A2 read it as its own `figure_caption` block (3) after the figure (2), but with no
    layer element to stand on it never reached the tree -- the name was in neither the JSON nor
    the Markdown. An A2 `figure_caption` block whose words appear nowhere in the chapter goes to
    the uncaptioned figure A2 listed just before it (or just after it). Returns the count."""
    _sub = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")
    sq = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").translate(_FOLD_SCRIPTS).translate(_sub).lower())
    nodes = list(_walk_nodes(doc["tree"]))
    have = []
    for n in nodes:
        for k in ("body", "caption", "title", "table_text"):
            if isinstance(n.get(k), str):
                have.append(sq(n[k]))
        for it in n.get("items") or []:
            have.append(sq(it.get("body")))
    have = "|".join(have)
    by_page = {}
    for n in nodes:
        if (n.get("kind") == "figure" and n.get("a2_block_n") is not None
                and not (n.get("caption") or "").strip()):
            by_page.setdefault(n.get("page_file"), {})[n["a2_block_n"]] = n
    done = 0
    cid = f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}"
    for pf, figs in by_page.items():
        try:
            path = join_agent_text.best_a2_path(cid, int(pf), os.path.join(ROOT, "steps"))
            blocks = (join_agent_text.load_a2(path) or {}).get("blocks") or [] if path else []
        except (TypeError, ValueError, OSError):
            continue
        for b in blocks:
            t = re.sub(r"\s+", " ", b.get("text") or "").strip()
            # numbered captions (`Fig. 9.3 ...`) have their own joins; only an unnumbered one
            if (b.get("kind") != "figure_caption" or len(sq(t)) < 6 or sq(t) in have
                    or re.match(r"(?i)\s*(fig(ure)?|table)\.?\s*\d", t)):
                continue
            try:
                bn = int(b.get("n"))
            except (TypeError, ValueError):
                continue
            m = figs.get(bn - 1) or figs.get(bn + 1)
            if m is None or (m.get("caption") or "").strip():
                continue
            m["caption"] = t
            m.pop("caption_marks", None)
            have += "|" + sq(t)
            done += 1
    return done


def _caption_cut_to_a2(doc, n, pf):
    """A caption that runs on past the one A2 read stops where A2's does -- when the rest is
    printed elsewhere (CHE11).

    The layer joined lines onto two table captions:
      * Table 8.1 (CHE11L-ch08 p007) took the paragraph above it, `Organic compounds can also be
        classified on the basis of functional groups, into families or homologous series.`,
        printed as its own paragraph in the column beside it;
      * Table 3.5 (ch03 p007) took its own header, fused: `IUPAC nomenclatureName according to
        Symbol Official NameIUPAC`.
    A2 read each caption whole and alone. When the node's caption opens with A2's caption for the
    same label and the rest is either another node's text or the table's header letters, the rest
    goes. Nothing else is cut. Returns 1 or 0."""
    cap = n.get("caption") or ""
    lab = re.match(r"\s*(Table|Fig(?:ure)?\.?)\s*(\d+\.\d+(?:\s*\([a-z]\))?)", cap)
    if not pf or not lab:
        return 0
    try:
        path = join_agent_text.best_a2_path(
            f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}", int(pf),
            os.path.join(ROOT, "steps"))
        blocks = (join_agent_text.load_a2(path) or {}).get("blocks") or [] if path else []
    except (TypeError, ValueError, OSError):
        return 0
    _sub = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")
    sq = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").translate(_FOLD_SCRIPTS).translate(_sub).lower())
    num = re.sub(r"\s+", "", lab.group(2))
    a2 = next((re.sub(r"\s+", " ", b.get("text") or "").strip() for b in blocks
               if re.match(r"\s*(Table|Fig(?:ure)?\.?)\s*" + re.escape(num) + r"(?![\d.])",
                           re.sub(r"(?<=\d)\s+(?=\()", "", b.get("text") or ""))), None)
    if not a2:
        return 0
    sc, sa = sq(cap), sq(a2)
    if len(sa) < 10 or not sc.startswith(sa) or len(sc) - len(sa) < 10:
        return 0
    tail = sc[len(sa):]
    others = "|".join(sq(m.get("body") or m.get("title") or "")
                      for m in _walk_nodes(doc["tree"]) if m is not n)
    # the header's pieces fused in another order (`nomenclatureName`): split at each fusion, every
    # word is a header word
    hwords = set(re.findall(r"[a-z0-9]{2,}", " ".join(
        str(c) for c in (((n.get("table_grid") or {}).get("cells") or [[]])[0])).lower()))
    cnt0, k0 = 0, 0
    while k0 < len(cap) and cnt0 < len(sa):
        if sq(cap[k0]):
            cnt0 += 1
        k0 += 1
    tail_words = re.findall(r"[a-z0-9]{2,}", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", cap[k0:]).lower())
    fused_head = bool(hwords) and bool(tail_words) and all(w in hwords for w in tail_words)
    if not (tail in others or fused_head):
        return 0
    # cut at the character where A2's letters end
    cnt, j = 0, 0
    while j < len(cap) and cnt < len(sa):
        if sq(cap[j]):
            cnt += 1
        j += 1
    while j < len(cap) and not sq(cap[j]) and cap[j] in ".)]’'\"":
        j += 1                                   # a closing mark A2 kept stays
    new = cap[:j].rstrip()
    n["caption"] = new
    if n.get("caption_marks"):
        n["caption_marks"] = [dict(m, to=min(m["to"], len(new))) for m in n["caption_marks"]
                              if m.get("from", 0) < len(new)]
    return 1


def _caption_from_a2(doc, n, pf):
    """A caption that stops partway into one of the page read's blocks, completed from it.

    Table 7.1's subtitle (CHE11L-ch07 p017) is set on two lines; the caption merge took the
    layer's first one, and the caption ended `... H2O as liquid; gases and`. A2 read the line
    whole: `Ions are present as aqueous species and H2O as liquid; gases and solids are shown by
    g and s respectively.` When the caption's tail (15+ letters, at a word start) is the OPENING
    of an A2 block that runs on past it, the caption takes the rest of that block. Returns 1."""
    cap = n.get("caption") or ""
    if not pf or len(cap) < 20:
        return 0
    try:
        path = join_agent_text.best_a2_path(
            f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}", int(pf),
            os.path.join(ROOT, "steps"))
        blocks = (join_agent_text.load_a2(path) or {}).get("blocks") or [] if path else []
    except (TypeError, ValueError, OSError):
        return 0
    # sub- and superscript digits folded: the caption may still read `H2O` where A2 has `H₂O`
    _sub = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-")
    sq = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").translate(_FOLD_SCRIPTS).translate(_sub).lower())
    starts = [m.start() for m in re.finditer(r"(?<!\S)\S", cap)]
    for k in starts:                                   # longest tail first
        tail = cap[k:]
        st = sq(tail)
        if len(st) < 15:
            break
        for b in blocks:
            bt = re.sub(r"\s+", " ", b.get("text") or "").strip()
            sb = sq(bt)
            if len(sb) > len(st) and sb.startswith(st):
                # the A2 text past the tail, joined on the tail's own letters
                cnt, j = 0, 0
                while j < len(bt) and cnt < len(st):
                    if sq(bt[j]):
                        cnt += 1
                    j += 1
                rest = bt[j:]
                if not sq(rest):
                    continue
                n["caption"] = cap.rstrip() + rest
                return 1
    return 0


def _complete_caption(doc, n, pf):
    """A figure caption the text layer cut short, completed from A2S's read of the picture.

    Fig. 1.10's second line `in sodium chloride` is its own layer block, so the caption ended at
    `ions` (CHE11L-ch01 p017, 2026-11-07). An A2S figure read on the same page whose caption is
    this caption CONTINUED replaces it. Returns 1 when it did."""
    import glob as _glob
    cap = n.get("caption") or ""
    if not pf or not cap:
        return 0
    cid = f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}"
    sq_ = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").translate(_FOLD_SCRIPTS).lower())
    best = {}
    for f in _glob.glob(os.path.join(ROOT, "steps", "A2S", "out", f"{cid}-p{pf}-b*.json")):
        item, run = os.path.basename(f).rsplit(".", 2)[:2]
        rank = join_agent_text._RUN_PRIORITY.get(run, 9)
        if item not in best or rank < best[item][0]:
            best[item] = (rank, f)
    for _, f in best.values():
        try:
            sp = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        a2s = re.sub(r"\s+", " ", sp.get("caption") or "").strip()
        if (sp.get("kind") == "figure" and len(sq_(a2s)) > len(sq_(cap))
                and sq_(a2s).startswith(sq_(cap))):
            n["caption"] = a2s
            return 1
    return 0


_FOLD_SCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")


def _caption_scripts(n, page):
    """A caption's raised signs and digits, as printed (Chemistry): `Na+ and Cl– ions` is set
    `Na⁺ and Cl⁻` (CHE11L-ch01 Fig. 1.10). Each `word + small raised +/-/digits` pair printed
    in the caption's box is rewritten wherever it stands. Returns 1 when the caption changed."""
    cb = (n.get("caption_box") or {}).get("bbox")
    cap = n.get("caption") or ""
    if not cb or not cap:
        return 0
    pairs = set()
    for l in _pdf_lines(page, _box_px(cb, page.rect)):
        sp = [s_ for s_ in l["spans"] if s_["text"].strip()]
        for prev, s_ in zip(sp, sp[1:]):
            m = re.search(r"([A-Za-z]{1,3}|\d{1,3})\s*$", prev["text"])
            if (m and re.fullmatch(r"\s*(?:[+–-]|[–-]?\d{1,2}[+–-]?)\s*", s_["text"])
                    and s_["size"] <= 0.8 * prev["size"]
                    and s_["bbox"][3] < prev["bbox"][3] - 0.8
                    and s_["bbox"][0] - prev["bbox"][2] < 1.5):
                pairs.add((m.group(1), s_["text"].strip()))
    new = cap
    for b, e in sorted(pairs, key=lambda t: -len(t[0] + t[1])):
        new = re.sub(r"(?<![A-Za-z0-9])" + re.escape(b) + re.escape(e) + r"(?![0-9])",
                     b + e.translate(_SUP_FORM), new)
    if new != cap and len(new) == len(cap):
        n["caption"] = new
        return 1
    return 0


def _table_scripts(n, page, supers=False):
    """The subscripts the book printed inside a table, put back into its agent-read cells.

    A2S reads a table's cells off the picture and writes `CO2` and `C3 Plants`; Table 11.1
    (BIO11L ch11 p148) prints `CO₂` and `C₃ Plants` in every row, and the JSON, the Markdown
    and the page all showed plain digits. The text layer sets each such digit as a small span
    right after the word it belongs to: every `word + small digits` pair printed inside the
    table's box is rewritten wherever that exact token stands in the cells. Returns the
    number of cells changed.
    """
    area = _box_px(n["boxes"][0]["bbox"], page.rect)
    toks = set()
    for l in _pdf_lines(page, area):
        sp = [s for s in l["spans"] if s["text"].strip()]
        for prev, s in zip(sp, sp[1:]):
            m = re.search(r"([A-Za-z]{1,4})\s*$", prev["text"])
            if (m and re.fullmatch(r"\s*\d{1,2}\s*", s["text"]) and s["size"] <= 0.8 * prev["size"]
                    and s["bbox"][0] - prev["bbox"][2] < 1.5
                    # a RAISED digit is an exponent (`m³`), not a subscript
                    and not (supers and s["bbox"][3] < prev["bbox"][3] - 1.0)):
                toks.add((m.group(1), s["text"].strip()))
    # RAISED EXPONENTS TOO (unmeasured books). CHE11's Table 1.3 prints `10⁻²⁴ ... 10²⁴`; the
    # layer sets `10` then a small RAISED `–24`, A2S copied `10–24`, and all three outputs
    # printed it flat (CHE11L-ch01 p009, 2026-11-06).
    sups, pre = set(), set()
    if supers:
        for l in _pdf_lines(page, area):
            sp = [s_ for s_ in l["spans"] if s_["text"].strip()]
            for prev, s_ in zip(sp, sp[1:]):
                m = re.search(r"(\d{1,3}|[A-Za-z]{1,4})\s*$", prev["text"])
                if (m and re.fullmatch(r"\s*[–-]?\d{1,2}\s*", s_["text"])
                        and s_["size"] <= 0.8 * prev["size"]
                        and s_["bbox"][3] < prev["bbox"][3] - 1.0
                        and s_["bbox"][0] - prev["bbox"][2] < 1.5):
                    sups.add((m.group(1), s_["text"].strip()))
                # ...and a MASS NUMBER raised BEFORE its symbol: `12C` is set ¹²C (Table of
                # carbon isotopes, CHE11L-ch01 p017)
                m2 = re.match(r"\s*([A-Z][a-z]?)", s_["text"])
                if (m2 and re.fullmatch(r"\s*\d{1,3}\s*", prev["text"])
                        and prev["size"] <= 0.8 * s_["size"]
                        and prev["bbox"][3] < s_["bbox"][3] - 1.0
                        and s_["bbox"][0] - prev["bbox"][2] < 1.5):
                    pre.add((prev["text"].strip(), m2.group(1)))
    changed = 0
    if pre:
        ppat = re.compile(r"(?<![A-Za-z0-9.⁰¹²³⁴⁵⁶⁷⁸⁹])(" + "|".join(
            re.escape(d) + re.escape(w) for d, w in sorted(pre, key=lambda t: -len(t[0] + t[1])))
            + r")(?![a-z])")

        def pfix(c):
            if not isinstance(c, str):
                return c
            return ppat.sub(lambda m: next(d.translate(_SUP_FORM) + w for d, w in pre
                                           if m.group(1) == d + w), c)
        for row in (n.get("table_grid") or {}).get("cells") or []:
            for k, c in enumerate(row):
                if pfix(c) != c:
                    row[k] = pfix(c)
                    changed += 1
        if changed:
            for k in ("table_text", "body", "body_md"):
                if n.get(k):
                    n[k] = pfix(n[k])
    if sups:
        spat = re.compile(r"(?<![A-Za-z0-9.])(" + "|".join(
            re.escape(b) + re.escape(e) for b, e in sorted(sups, key=lambda t: -len(t[0] + t[1])))
            + r")(?![0-9])")

        def sfix(c):
            if not isinstance(c, str):
                return c
            return spat.sub(lambda m: next(b + e.translate(_SUP_FORM) for b, e in sups
                                           if m.group(1) == b + e), c)
        grid = n.get("table_grid") or {}
        for row in grid.get("cells") or []:
            for k, c in enumerate(row):
                if sfix(c) != c:
                    row[k] = sfix(c)
                    changed += 1
        if changed:
            for k in ("table_text", "body", "body_md"):
                if n.get(k):
                    n[k] = sfix(n[k])
    if not toks:
        return changed
    pat = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(
        re.escape(w) + re.escape(d) for w, d in sorted(toks, key=lambda t: -len(t[0] + t[1])))
        + r")(?![0-9])")

    def fix(s):
        return pat.sub(lambda m: re.sub(r"\d+$", lambda d: d.group().translate(_SUB_FORM),
                                        m.group(1)), s) if isinstance(s, str) else s
    grid = n.get("table_grid") or {}
    for row in grid.get("cells") or []:
        for k, c in enumerate(row):
            if fix(c) != c:
                row[k] = fix(c)
                changed += 1
    # The caption too (`between C₃ and C₄ Plants`): same length, so its marks stand.
    for k in ("table_text", "body", "body_md", "caption") if changed else ("caption",):
        if n.get(k):
            n[k] = fix(n[k])
    return changed


_PIECE_BRACKET = {**{c: "(" for c in "⎛⎜⎝"}, **{c: ")" for c in "⎞⎟⎠"},
                  **{c: "[" for c in "⎡⎢⎣"}, **{c: "]" for c in "⎤⎥⎦"},
                  **{c: "{" for c in "⎧⎨⎩⎪"}, **{c: "}" for c in "⎫⎬⎭"}}


def _clean_layer_glyphs(text):
    """(text, index map) with the layer's undecoded private-use glyphs read (CHE11).

    Text that kept the PDF's own layer (TEXT_LAYER_NODES) still carried private codes in the JSON
    and the MD (2026-11-12, JSON-vs-HTML check and user report):
      * Symbol's `      ` for `( ) + − = Δ →`;
      * MathB's / Webdings' standard-state sign: `` and `` after H, G, S or U are
        `⊖` -- "its H power ⊖ and not 0" (user) -- not Symbol's `0` / `ψ`;
      * a tall bracket's stacked pieces ``: one bracket;
      * extenders ` `: a drawn bond `–` / `|` in a structure (ch08 `CH3–CH2–CH`), or
        nothing when they are the shaft of an arrow;
      * Bookman's `` α.
    `map[i]` is where old character i now starts, so marks keep their letters."""
    import render_print as _rp
    dec = []
    for k, ch in enumerate(text):
        o = ord(ch)
        d = ch
        if ch == "":
            d = "α"
        elif ch == "":
            d = "σ"
        elif o in (0xF030, 0xF056) or (o == 0xF079 and re.search(r"[HGSU]\s*$", text[:k])):
            d = "⊖"
        elif o in _rp._ADOBE_PRIV or 0xF000 <= o <= 0xF0FF:
            d = _rp._decode(ch, "Symbol")
        dec.append(d)
    arrows = set("→⟶⇌⇋←↔")
    out, idx = [], []
    last = None
    for k, d in enumerate(dec):
        idx.append(len(out))
        if d in ("⎯", "⏐"):
            nxt = next((x for x in dec[k + 1:] if x not in ("⎯", "⏐", " ")), "")
            prv = out[-1] if out else ""
            if nxt in arrows or prv in arrows or last == d:
                last = d
                continue                              # an arrow's shaft, or the same bond again
            out.append("–" if d == "⎯" else "|")
            last = d
            continue
        if d in _rp._PIECES:
            br = _PIECE_BRACKET.get(d)
            if br and br != last:
                out.append(br)
            last = br if br else last
            continue
        last = None
        out.append(d)
    idx.append(len(out))
    return "".join(out), idx


def _decode_layer_glyphs(doc):
    """Apply `_clean_layer_glyphs` to every text the JSON carries, marks remapped. Returns the
    count of texts changed."""
    pua = re.compile("[-]")
    n_changed = 0

    def fix(holder, key, mark_keys, md_key=None):
        nonlocal n_changed
        t = holder.get(key)
        if not isinstance(t, str) or not pua.search(t):
            return
        new, idx = _clean_layer_glyphs(t)
        holder[key] = new
        for mk in mark_keys:
            for m in holder.get(mk) or []:
                if isinstance(m, dict) and "from" in m and "to" in m:
                    m["from"] = idx[min(max(0, m["from"]), len(idx) - 1)]
                    m["to"] = idx[min(max(0, m["to"]), len(idx) - 1)]
            if isinstance(holder.get(mk), list):
                holder[mk] = [m for m in holder[mk]
                              if not (isinstance(m, dict) and m.get("to", 1) <= m.get("from", 0))]
        if md_key:
            marks = holder.get(mark_keys[0]) if mark_keys else None
            holder[md_key] = ct.to_body_md(new, marks) if marks else new
        n_changed += 1

    for n in _walk_nodes(doc["tree"]):
        fix(n, "body", ["marks", "sentences", "char_ranges"], "body_md")
        fix(n, "caption", ["caption_marks"])
        fix(n, "title", ["title_marks"])
        for key in ("items", "parts"):
            for it in n.get(key) or []:
                if isinstance(it, dict):
                    fix(it, "body", ["marks"], "body_md")
        g = n.get("table_grid") or {}
        for r in g.get("cells") or []:
            for j, c in enumerate(r):
                if isinstance(c, str) and pua.search(c):
                    r[j] = _clean_layer_glyphs(c)[0]
                    n_changed += 1
        if isinstance(n.get("table_text"), str) and pua.search(n["table_text"]):
            n["table_text"] = _clean_layer_glyphs(n["table_text"])[0]
    for p in doc.get("passages") or []:
        if isinstance(p.get("text"), str) and pua.search(p["text"]):
            p["text"] = _clean_layer_glyphs(p["text"])[0]
            n_changed += 1
    return n_changed


def _repair_scrambled_layer_formulas(doc):
    """A formula the text layer scrambled is replaced by A2's reading of it (CHE11).

    Where the JSON kept the PDF's layer text, MathType's phase labels came out of order:
    `Cl g( ) + e−1( )g → Cl g( )` (ch05 p020, list item 4), `(iv) H2 () →g 2H g()` (ch05 p024),
    Fig. 6.4's caption `Ng3Hg2NH g223 ()+ () ()` (ch06 p007). A2 read each line in order (`4.
    Cl(g) + e⁻¹(g) → Cl⁻(g), electron gained by chlorine atoms`). A text with an empty `( )` beside
    a loose `g` is scrambled; it takes the A2 line on its page whose letters and digits are its
    own (80% overlap), whole. Book text like `METALS ( ), NON-METALS ( )` (colour keys) has no
    loose `g` and is left. Returns the count."""
    import collections as _c
    scr = re.compile(r"g\s*\(\s*\)|\(\s*\)\s*[→+⇌]?\s*g\b|\(\s*\)\s*\+?\s*\(\s*\)")
    fold = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "01234567890123456789+-")
    bag = lambda t: _c.Counter(re.sub(r"[^a-z0-9]", "", (t or "").translate(fold).lower()))
    cid = f"{doc['book_id']}-ch{int(doc['chapter']['number']):02d}"
    lines_of = {}

    def a2_lines(pf):
        if pf not in lines_of:
            out = []
            try:
                path = join_agent_text.best_a2_path(cid, int(pf), os.path.join(ROOT, "steps"))
                for b in ((join_agent_text.load_a2(path) or {}).get("blocks") or []
                          if path else []):
                    out += [ln.strip() for ln in (b.get("text") or "").split("\n") if ln.strip()]
            except (TypeError, ValueError, OSError):
                pass
            lines_of[pf] = out
        return lines_of[pf]

    def best(t, pf):
        bt = bag(t)
        top, score = None, 0.0
        for ln in a2_lines(pf):
            bl = bag(ln)
            inter = sum((bt & bl).values())
            sc = inter / max(1, max(sum(bt.values()), sum(bl.values())))
            if sc > score:
                top, score = ln, sc
        return top if score >= 0.8 else None

    word4 = re.compile(r"[A-Za-z]{4,}")

    def formula_span(t, m):
        """The scrambled formula: from the last long word before it to the first after it."""
        st = 0
        for w in word4.finditer(t[:m.start()]):
            st = w.end()
        nxt = word4.search(t, m.end())
        en = nxt.start() if nxt else len(t)
        return st, en

    def best_chunk(seg, pf):
        bt = bag(seg)
        top, score = None, 0.0
        for ln in a2_lines(pf):
            # the A2 line's own formula pieces, between its long words
            cuts = [0] + [x for w in word4.finditer(ln) for x in (w.start(), w.end())] + [len(ln)]
            for k in range(0, len(cuts) - 1, 2):
                ch = ln[cuts[k]:cuts[k + 1]].strip(" ,;:")
                if not ch:
                    continue
                bl = bag(ch)
                inter = sum((bt & bl).values())
                sc = inter / max(1, max(sum(bt.values()), sum(bl.values())))
                if sc > score:
                    top, score = ch, sc
        return top if score >= 0.8 else None

    done = 0
    for n in _walk_nodes(doc["tree"]):
        pf = n.get("page_file")
        if not pf:
            continue
        for holder, key, marks, md in ([(n, "body", ["marks", "sentences", "char_ranges"], "body_md"),
                                        (n, "caption", ["caption_marks"], None)]
                                       + [(it, "body", ["marks"], "body_md")
                                          for it in (n.get("items") or []) if isinstance(it, dict)]):
            t = holder.get(key)
            if not isinstance(t, str):
                continue
            m = scr.search(t)
            if not m:
                continue
            if key == "caption":
                # a caption is read whole: the A2 caption of its own label
                lab = re.match(r"\s*(Fig(?:ure)?\.?|Table)\s*\d+\.\d+", t) or re.search(
                    r"(Fig(?:ure)?\.?|Table)\s*\d+\.\d+", t)
                rep = None
                if lab:
                    num = re.search(r"\d+\.\d+", lab.group(0)).group(0)
                    rep = next((ln for ln in a2_lines(pf)
                                if re.match(r"\s*(Fig(?:ure)?\.?|Table)\s*" + re.escape(num) + r"\b", ln)),
                               None)
                if rep:
                    holder[key] = rep
                    for mk in marks:
                        if mk in holder:
                            holder[mk] = []
                    done += 1
                continue
            st, en = formula_span(t, m)
            seg = t[st:en]
            rep = best_chunk(seg, pf)
            if not rep:
                continue
            num = re.compile(r"\s*\(?(?:\d+|[ivx]+)[.)]\s+")
            if num.match(rep) and not num.match(seg):
                rep = num.sub("", rep, count=1)        # the item's own number stays the item's
            lead = seg[:len(seg) - len(seg.lstrip())]
            tail = seg[len(seg.rstrip()):]
            new = t[:st] + lead + rep + (tail or " ") + t[en:].lstrip() if t[en:] else t[:st] + lead + rep
            delta = len(new) - len(t)
            holder[key] = new
            for mk in marks:
                kept = []
                for mm in holder.get(mk) or []:
                    if not isinstance(mm, dict) or "from" not in mm:
                        kept.append(mm)
                        continue
                    if mm["to"] <= st:
                        kept.append(mm)
                    elif mm["from"] >= en:
                        kept.append(dict(mm, **{"from": mm["from"] + delta, "to": mm["to"] + delta}))
                if mk in holder:
                    holder[mk] = kept
            if md:
                holder[md] = ct.to_body_md(new, holder.get(marks[0])) if holder.get(marks[0]) else new
            done += 1
    return done


def _drop_caption_headings(tree):
    """A TABLE'S CAPTION IS NO SECTION. A2 read the caption over a full-page table as the page's
    heading (CHE11O ch12 p012 `Table 12.4 Some Functional Groups and Classes of Organic
    Compounds`): the table node carries that caption already, so it printed twice -- and as an
    unnumbered section it took the next page's Problem 12.8 (iii)-(iv) and Problem 12.9 inside
    it. An unnumbered section whose title IS a table's caption is removed and its children are
    put back where it stood. Returns the number removed."""
    def norm(s):
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())
    caps = set()
    _walk(tree, lambda n, _p: caps.add(norm(n.get("caption")))
          if n.get("kind") == "table" and norm(n.get("caption")) else None)
    if not caps:
        return 0
    removed = 0

    def fix(children):
        nonlocal removed
        out = []
        for n in children:
            if n.get("children"):
                fix(n["children"])
            if (n.get("kind") == "section" and not n.get("number")
                    and norm(n.get("title")) in caps):
                out.extend(n.get("children") or [])
                removed += 1
                continue
            out.append(n)
        children[:] = out
    fix(tree)
    return removed


def _finalise_for_consumers(doc, cdir):
    import pymupdf
    src = doc.get("source_pdf") or ""
    src = src if os.path.isabs(src) else os.path.join(ROOT, src)
    pdf = pymupdf.open(src) if os.path.exists(src) else None
    if pdf is not None:
        import pdf_watermark
        pdf_watermark.strip(pdf)              # a re-cut photo never carries the watermark
    pages = doc.get("pages") or []
    pf_index = {p.get("page_file"): i for i, p in enumerate(pages)}
    folio_to_pf = {p.get("printed"): p.get("page_file") for p in pages
                   if p.get("printed") is not None}
    pf_to_folio = {p.get("page_file"): p.get("printed") for p in pages}
    # the layer's private-use glyphs, read as printed (CHE11; see `_decode_layer_glyphs`)
    _glyphs_fixed = (_decode_layer_glyphs(doc)
                     if (doc.get("book_id") or "").startswith("CHE") else 0)
    _scrambled_fixed = (_repair_scrambled_layer_formulas(doc)
                        if (doc.get("book_id") or "").startswith("CHE") else 0)
    stats = collections.Counter()
    stats["layer_glyphs_decoded"] = _glyphs_fixed
    stats["scrambled_formulas_repaired"] = _scrambled_fixed

    # the figure follows the paragraph that first names it -- re-run now that the artwork and
    # its caption are one node (in `build_tree` only the caption node could move)
    _move_figures_to_first_mention(doc["tree"])

    def pf_of(b, n):
        return (b.get("page_file") or folio_to_pf.get(b.get("page"))
                or n.get("page_file"))

    # 1. every box names its page both ways; every node lists the page FILES it prints on
    for n in _walk_nodes(doc["tree"]):
        for b in (n.get("boxes") or []) + ([n["caption_box"]] if n.get("caption_box") else []):
            pf = pf_of(b, n)
            if pf:
                b["page_file"] = pf
                b["page"] = pf_to_folio.get(pf)
        for r in n.get("char_ranges") or []:
            if not r.get("page_file"):
                r["page_file"] = folio_to_pf.get(r.get("page")) or n.get("page_file")
        files = []
        for b in n.get("boxes") or []:
            if b.get("page_file") and b["page_file"] not in files:
                files.append(b["page_file"])
        if files:
            n["page_files"] = files
            n["page_file"] = files[0]
            n["pages"] = [pf_to_folio[f] for f in files if pf_to_folio.get(f) is not None]
        elif n.get("page_file"):
            n["page_files"] = [n["page_file"]]
    doc["chapter"]["page_files"] = [p["page_file"] for p in pages
                                    if p.get("belongs", "chapter") == "chapter"]

    # 1b. a picture inside a display equation belongs to the equation (CHE11, design-gated)
    try:
        _eq_art = getattr(design_lib.design_for(doc.get("book_id") or ""),
                          "equation_art_inline", False)
    except (KeyError, ValueError):
        _eq_art = False
    if _eq_art:
        stats["equation_art_dropped"] += _drop_equation_art(doc["tree"])

    # 1c. a table's sideways labels are the table's (CHE11)
    if (doc.get("book_id") or "").startswith("CHE"):
        stats["table_side_labels"] = _attach_table_side_labels(doc)

    # 2. per-node fixes that need the PDF
    if pdf is not None and (doc.get("book_id") or "").startswith("CHE"):
        stats["layer_dupe_figures_dropped"] += _drop_layer_dupe_figures(doc, pdf, pf_index)
        stats["figure_captions_fixed"] += _fix_chem_figure_captions(doc, pdf, pf_index)
        stats["captions_from_a2_blocks"] = _captions_from_a2_blocks(doc)
        stats["estimated_boxes_measured"] = _measure_estimated_boxes(doc, pdf, pf_index)
    if pdf is not None:
        def page_of(n):
            pf = n.get("page_file")
            return (pdf[pf_index[pf]], pf, pf_to_folio.get(pf)) if pf in pf_index else (None,) * 3

        for n in _walk_nodes(doc["tree"]):
            if n.get("kind") == "figure":
                page, pf, folio = page_of(n)
                if page is not None and _caption_under_photo(n, page, pf, folio, cdir):
                    stats["photo_captions"] += 1
            if n.get("kind") == "list" and n.get("items") and len(n.get("boxes") or []) == 1:
                page, pf, folio = page_of(n)
                if page is not None:
                    stats["list_item_marks"] += _list_marks_from_pdf(n, page)
            # inline LaTeX left in a body (`(i.e., $^{A}_{Z}$X)`, CHE11L-ch02 p007): its letters,
            # scripts as marks, the body's own marks carried across
            if ((doc.get("book_id") or "").startswith("CHE") and isinstance(n.get("body"), str)
                    and re.search(r"\$[^$\n]{1,80}\$", n["body"])
                    and n.get("kind") not in ("table",)):
                import join_agent_special as _jas
                old = n["body"]
                new, mk = _jas.cell_math(old)
                if new != old and new.strip():
                    f = _offset_map(old, new)
                    marks = _remap_marks(n.get("marks") or [], f)
                    for m in mk:
                        if not any(o["from"] == m["from"] and o["to"] == m["to"]
                                   and (o.get("sup") or o.get("sub")) for o in marks):
                            marks.append(m)
                    marks.sort(key=lambda m: (m["from"], m["to"]))
                    n["body"], n["marks"] = new, marks
                    n["body_md"] = ct.to_body_md(new, marks)
                    if n.get("char_ranges"):
                        n["char_ranges"] = [{**r, "from": f(r["from"]), "to": f(r["to"])}
                                            for r in n["char_ranges"]]
                    stats["body_latex"] = stats.get("body_latex", 0) + 1
            if (n.get("kind") in ("figure", "table") and n.get("caption")
                    and (doc.get("book_id") or "").startswith("CHE")):
                stats["captions_completed_a2"] = (stats.get("captions_completed_a2", 0)
                                                  + _caption_from_a2(doc, n, page_of(n)[1]))
                stats["captions_cut_to_a2"] = (stats.get("captions_cut_to_a2", 0)
                                               + _caption_cut_to_a2(doc, n, page_of(n)[1]))
                # inline LaTeX in a caption (Table 6.3's `$\mathrm{H_2(g) + I_2(g)
                # \rightleftharpoons 2HI(g)}$`, CHE11L-ch06) is set as text, scripts in Unicode
                if "$" in n["caption"]:
                    import join_agent_special as _jas
                    old = n["caption"]
                    new, _mk = _jas.cell_math(old)
                    if new != old:
                        if n.get("caption_marks"):
                            n["caption_marks"] = _remap_marks(n["caption_marks"],
                                                              _offset_map(old, new))
                        n["caption"] = new
                        stats["caption_latex"] = stats.get("caption_latex", 0) + 1
            if (n.get("kind") == "figure" and n.get("caption")
                    and (doc.get("book_id") or "").startswith("CHE")):
                page, pf, folio = page_of(n)
                stats["captions_completed"] += _complete_caption(doc, n, pf)
                if page is not None:
                    stats["caption_scripts"] += _caption_scripts(n, page)
            if n.get("kind") == "table" and n.get("table_grid") and n.get("boxes"):
                page, pf, folio = page_of(n)
                if page is not None and not n.get("cell_italics"):
                    ital = _table_italics(n, page)
                    if ital:
                        n["cell_italics"] = ital
                        stats["table_italics"] += len(ital)
                if (page is not None and (doc.get("book_id") or "").startswith("CHE")
                        and not n.get("table_rules")):
                    tr = _table_rules(n, page)
                    if tr:
                        if tr.get("body_fill"):
                            n["table_fill"] = tr.pop("body_fill")
                        if tr.get("header_fill"):
                            n["table_header_fill"] = tr.pop("header_fill")
                        if tr.get("color"):
                            n["table_rules"] = tr
                if page is not None and (doc.get("book_id") or "").startswith("CHE"):
                    stats["table_spanning_heads"] += _spanning_header(
                        n, page, caption_anywhere=(doc.get("book_id") or "").startswith("CHE12"))
                    if (n.get("table_grid") or {}).get("source") == "a2-agent-rows":
                        stats["table_symbols"] += _restore_symbol_glyphs(n, page)
                if page is not None:
                    stats["table_scripts"] += _table_scripts(
                        n, page, supers=(doc.get("book_id") or "").startswith("CHE"))
        # exercise questions sharing one box get their own
        for n in _walk_nodes(doc["tree"]):
            qs = [c for c in n.get("children") or [] if c.get("kind") == "question"
                  and c.get("boxes") and len(c["boxes"]) == 1]
            groups = collections.defaultdict(list)
            for q in qs:
                groups[json.dumps(q["boxes"][0]["bbox"])].append(q)
            for grp in groups.values():
                if len(grp) < 2:
                    continue
                page, pf, folio = page_of(grp[0])
                if page is not None and _question_boxes(grp, page, pf, folio):
                    stats["question_boxes"] += len(grp)
        pdf.close()
    # exercise questions all carrying the whole list's boxes get their own
    for n in _walk_nodes(doc["tree"]):
        qs = [c for c in n.get("children") or [] if c.get("kind") == "question"]
        stats["question_boxes_split"] += (_distribute_question_boxes(qs)
                                          or _distribute_after_continued_part(qs))

    # 2b. ONE LINK PER PICTURE. A figure the book prints as lettered panels is carried by its
    #     panels alone -- each its own crop, JSON entry, image and CDN link. The whole-figure
    #     crop beside them was a second, combined picture of the same artwork, linked from the
    #     JSON as `image` (BIO11L ch02 Figures 2.4-2.6).
    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") == "figure" and len([q for q in n.get("panels") or []
                                               if q.get("image_local") or q.get("image")]) >= 2:
            for k in ("image_local", "image", "image_sha256"):
                n.pop(k, None)
            stats["panel_figures"] += 1

    # 3. tables: ONE text representation, derived from the grid the render draws
    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") == "table" and (n.get("table_grid") or {}).get("cells"):
            rows = [[re.sub(r"\s+", " ", c or "").strip() for c in r]
                    for r in n["table_grid"]["cells"]]
            text = "\n".join(" | ".join(r) for r in rows)
            n["table_text"] = text
            n["body"] = text
            n["body_md"] = text
            for k in ("marks", "sentences", "terms", "line_starts", "line_geom"):
                n.pop(k, None)

    # 4. a caption's printed label is bold, in the data as on the page. A TABLE's caption is
    #    printed bold throughout (`TABLE 1.1 Organisms with their Taxonomic Categories`), which
    #    is how the exact render sets it.
    # ...unless that "title" is prose the page already prints outside the picture: A2S gave the
    # Vertebrata chart (BIO11L ch04 p047) the sentence above it, `The subphylum Vertebrata is
    # further divided as follows:`, which then printed twice in the Markdown and the page.
    def _flat(s):
        return re.sub(r"[^a-z0-9]", "", (s or "").lower())
    _prose = {(x.get("page_file"), _flat(x.get("body"))) for x in _walk_nodes(doc["tree"])
              if x.get("kind") in ("para", "box", "list") and x.get("body")}
    for n in _walk_nodes(doc["tree"]):
        art_cap = n.pop("_art_caption", None)
        if art_cap and (n.get("page_file"), _flat(art_cap)) in _prose:
            art_cap = None
        if n.get("kind") == "figure" and art_cap and not (n.get("caption") or "").strip():
            n["caption"] = art_cap
            n["caption_in_art"] = True
        cap = (n.get("caption") or "").strip()
        m = _CAPTION_LABEL.match(cap)
        if n.get("kind") == "table" and cap and n.get("table_grid"):
            n["caption_marks"] = [{"from": 0, "to": len(cap), "b": True}]
            continue
        if n.get("kind") in ("figure", "table") and m:
            cm = n.get("caption_marks") or []
            if not any(x.get("b") and x.get("from") == 0 for x in cm):
                n["caption_marks"] = [{"from": 0, "to": m.end(), "b": True}] + cm

    # 5. a list's own marks are its items' marks, at the items' offsets in the list body
    for n in _walk_nodes(doc["tree"]):
        if n.get("kind") != "list" or not n.get("items"):
            continue
        body, pos, marks = n.get("body") or "", 0, []
        for it in n["items"]:
            ib = it.get("body") or ""
            at = body.find(ib, pos) if ib else -1
            if at < 0:
                marks = None
                break
            marks += [{**m, "from": m["from"] + at, "to": m["to"] + at}
                      for m in it.get("marks") or []]
            pos = at + len(ib)
        if marks is not None and marks != (n.get("marks") or []):
            n["marks"] = sorted(marks, key=lambda m: m["from"])
            n["body_md"] = ct.to_body_md(body, n["marks"])
            stats["list_marks"] += 1

    # 6. one representation of the unit pages: `tree`, tagged `belongs: unit`
    doc.pop("unit_tree", None)

    # 6b. (chemistry) a caption the layer hung on its own crop goes to the read figure above it,
    # and a second crop of a panel goes -- BEFORE passages are matched: A3's inputs are
    # fingerprinted from the finished chapter.json, so a node changed after step 8 detached its
    # passage (CHE11O-ch05 Fig. 5.9, 2026-11-17)
    if (doc.get("book_id") or "").startswith("CHE"):
        stats["captions_to_read_figures"] = _captions_to_read_figures(doc["tree"])
        stats["panel_copies_dropped"] = _drop_panel_copies(doc["tree"])
        stats["floats_reordered"] = _order_numbered_floats(doc["tree"])
        # (CHE12L ch07 p005 `Table 7.2: ...` has the same fault; CHE12 waits for the user's
        # go-ahead, 2026-11-19, so the rule is Class 11 only for now)
        if (doc.get("book_id") or "") in ("CHE11O", "CHE11L"):
            stats["caption_headings_dropped"] = _drop_caption_headings(doc["tree"])
        if (doc.get("book_id") or "") in ("CHE11O", "CHE11L"):
            stats["display_crumbs_dropped"] = _drop_display_crumbs(doc["tree"])

    # 6b. text-layer pieces of a block the agent already read (user 2026-11-20: "ensure that our
    # mds and jsons correctly reflects our html" -- the exact HTML prints the block once). Here,
    # after every split and merge (a question's `parts` are final only now) and before ids,
    # paths and the passage join, so a build drops exactly what a standalone pass would.
    import text_layer_residue
    stats["text_layer_residue_dropped"] = text_layer_residue.drop_residue(doc)

    # 7. ids/paths last, after anything moved
    _assign_paths(doc["tree"], doc["book"], doc["chapter"]["number"])
    _walk(doc["tree"], lambda n, _p: n.update(belongs=n.get("belongs") or "chapter"))

    # 8. passages and subtopics address the FINAL ids (see `structure_inputs.py`)
    _st = join_agent_structure.apply_tree_structure(
        doc, f"{doc['book_id']}-ch{doc['chapter']['number']:02d}",
        steps_dir=os.path.join(ROOT, "steps"))
    if _st:
        stats["passages"] = _st["passages"]
        stats["subtopics"] = _st["subtopics"]
    # A mark past the end of its text breaks every consumer that slices by offset. It is a bug
    # upstream, so it is counted and reported -- never silently kept.
    for n in _walk_nodes(doc["tree"]):
        for k in ("marks", "caption_marks"):
            body = n.get("body" if k == "marks" else "caption") or ""
            if n.get(k):
                ok = [m for m in n[k] if 0 <= m.get("from", 0) < m.get("to", 0) <= len(body)]
                if len(ok) != len(n[k]):
                    stats["bad_marks_dropped"] += len(n[k]) - len(ok)
                    print(f"  WARNING   {len(n[k]) - len(ok)} mark(s) outside the text of "
                          f"{n.get('kind')} {n.get('number') or ''} {body[:40]!r}")
                    n[k] = ok
    # A BOOK SET FROM ITS PRINT (`render_print`): each page's ground -- the page without its
    # text or watermark -- is page art, published to the CDN with the figures.
    try:
        _d = design_lib.design_for(doc.get("book_id") or "")
    except (KeyError, ValueError):
        _d = None
    if getattr(_d, "print_render", False) and pdf is not None:
        import render_print
        stats["print_grounds"] = render_print.grounds(doc, cdir)
        # drawn structures held as text get their own draggable crop (CHE12, 2026-11-17)
        import structure_pictures
        # `pdf` was closed above (after the table/question passes): attach opens its own copy
        # (CHE12O-ch05 crashed `document closed`, 2026-11-17)
        stats["structure_pictures"] = len(structure_pictures.attach(doc, cdir))
    doc["consumer_finalise"] = dict(stats)
    return stats


def slugify(s):
    s = re.sub(r"[^A-Za-z0-9]+", "-", (s or "").strip().lower()).strip("-")
    return s or "chapter"


def _caption_paint(doc, pdf):
    """The ink and small capitals of every measured caption that has no measured ink yet.

    A caption joined from an A2S table (PHY12L ch08 p211, Table 8.1) carries its box but not
    its paint, so the renderer fell back to the caption grey #6d6e71 -- on a bar the book fills
    #6d6f71, so the title printed invisibly. The book sets it white, in small capitals (`T` and
    a smaller `ABLE`). Both are read here from the spans inside the caption's measured box.
    Unmeasured books only. Returns the number of captions painted."""
    import pymupdf
    if not pdf:
        return 0
    path = pdf if os.path.isabs(pdf) else os.path.join(ROOT, pdf)
    if not os.path.exists(path):
        return 0
    src = pymupdf.open(path)
    painted = 0

    def walk(ns):
        nonlocal painted
        for n in ns:
            cb = n.get("caption_box") or {}
            bb, pfile = cb.get("bbox"), cb.get("page_file")
            if (n.get("caption") and bb and pfile and cb.get("src") == "measured"
                    and not n.get("caption_ink")):
                try:
                    page = src[int(pfile) - 1]
                except (ValueError, IndexError):
                    page = None
                if page is not None:
                    r = page.rect
                    area = [bb[0] * r.width - 1, bb[1] * r.height - 1,
                            bb[2] * r.width + 1, bb[3] * r.height + 1]
                    inks, sizes, small = collections.Counter(), [], False
                    spans = [s for ln in _pdf_lines(page, area) for s in ln["spans"]
                             if s["text"].strip()]
                    for s in spans:
                        inks[f'#{s["color"]:06x}'] += len(s["text"].strip())
                        sizes.append(s["size"])
                    if spans:
                        big = max(sizes)
                        # Small capitals: capital letters set in a smaller size beside
                        # full-size ones (`T` 12pt + `ABLE` 8.4pt).
                        small = any(re.fullmatch(r"[A-Z]{2,}", s["text"].strip())
                                    and s["size"] < 0.85 * big for s in spans)
                        n["caption_ink"] = inks.most_common(1)[0][0]
                        # ...and its size: without one the renderer set the .cap default
                        # 9pt, where Table 8.1 prints at 12pt.
                        if not n.get("caption_print_size_pt"):
                            n["caption_print_size_pt"] = round(big, 2)
                        if small:
                            cap = n["caption"]
                            n["caption_marks"] = [m for m in (n.get("caption_marks") or [])
                                                  if not m.get("sc")] + \
                                [{"from": 0, "to": len(cap), "sc": True}]
                        painted += 1
            walk(n.get("children") or [])
    walk(doc.get("tree") or [])
    return painted


def _lines_beside_displays(doc):
    """A measured line that shares its row with a display starts after the display.

    PHY12L ch08 p212 prints `c = 1/√(μ0ε0). The value of c equals the speed of light ...` on
    one line: the layer row runs from the formula's left edge, so the prose line was placed
    over the typeset formula. A line whose row a display opens (same row, the display at the
    line's left edge and ending well before its right) begins just after the display."""
    eqs = {}
    for n in _walk_nodes(doc["tree"]):
        if n.get("latex"):
            for b in n.get("boxes") or []:
                if b.get("bbox"):
                    eqs.setdefault(b.get("page_file") or n.get("page_file"), []).append(b["bbox"])
    moved = 0
    for n in _walk_nodes(doc["tree"]):
        if n.get("latex"):
            continue
        geoms = [(n.get("page_file"), n.get("line_geom") or [])]
        for cr, fg in zip(n.get("char_ranges") or [], n.get("frag_line_geom") or []):
            geoms.append((cr.get("page_file"), fg or []))
        for pf, gs in geoms:
            for g in gs:
                lb = g.get("bbox")
                if not lb:
                    continue
                for e in eqs.get(pf, []):
                    h = lb[3] - lb[1]
                    if (min(lb[3], e[3]) - max(lb[1], e[1]) > 0.5 * h and e[0] <= lb[0] + 0.02
                            and e[2] < lb[2] - 0.1 and e[2] > lb[0]):
                        g["bbox"] = [round(e[2] + 0.006, 4), lb[1], lb[2], lb[3]]
                        moved += 1
                        break
    return moved


def _drop_part_copies(nodes):
    """A list or paragraph that only repeats a question's sub-parts is dropped.

    Exercise 5.6's `(a) What is the magnetic moment ...` / `(b) What is the force and torque ...`
    print at the top of PHY12L ch05 p153. The question took them as its parts, and the list
    they were read as stayed in the tree beside it, so both printed, one over the other (same in
    ch06 p176 and ch08 p214). A node whose words are exactly its question's parts goes."""
    sq = lambda t: re.sub(r"\W+", "", (t or "").lower())
    gone = 0

    def walk(ns):
        nonlocal gone
        if not ns:
            return
        parts = set()
        for x in ns:
            if x.get("kind") == "question" and x.get("parts"):
                parts.add(sq("".join(p.get("body") or "" for p in x["parts"])))
        keep = []
        for x in ns:
            if (parts and x.get("kind") in ("list", "para")
                    and sq(x.get("body") or "".join(i.get("body") or "" for i in x.get("items") or []))
                    in parts):
                gone += 1
                continue
            keep.append(x)
            walk(x.get("children"))
        ns[:] = keep
    walk(nodes)
    return gone


def _drop_maths_decor(doc):
    """A display's own strokes -- fraction bars, radical boxes -- are not page decoration.

    MathType draws a fraction's bar and a radical's overline as vector strokes; the page's
    decor kept them as `rule`s and unfilled `panel`s, and with the display typeset by KaTeX
    they printed a second time: a loose bar under `a_p = eE/m_p ...` (PHY12L ch01 p018), under
    Eq. 4.7(a) (ch04 p113), outlined boxes round `√(2hm_p/eE)`. A small rule or an unfilled,
    stroked panel lying on a typeset display (with a little slack) is dropped."""
    eqs = {}
    for n in _walk_nodes(doc["tree"]):
        if n.get("latex"):
            for b in n.get("boxes") or []:
                if b.get("bbox"):
                    eqs.setdefault(b.get("page_file") or n.get("page_file"), []).append(b["bbox"])
    gone = 0
    for p in doc.get("pages") or []:
        boxes = eqs.get(p.get("page_file"))
        if not boxes or not p.get("decor"):
            continue
        keep = []
        for d in p["decor"]:
            bb = d.get("bbox") or []
            mathy = (d.get("kind") == "rule" or (d.get("kind") == "panel" and not d.get("fill")
                                                 and d.get("stroke")))
            small = len(bb) == 4 and bb[2] - bb[0] < 0.5 and bb[3] - bb[1] < 0.06
            if mathy and small and any(bb[0] < e[2] + 0.02 and bb[2] > e[0] - 0.02
                                       and bb[1] < e[3] + 0.015 and bb[3] > e[1] - 0.015
                                       for e in boxes):
                gone += 1
                continue
            keep.append(d)
        p["decor"] = keep
    return gone


def _captions_in_drawn_art(nodes):
    """A redrawing that prints its own `FIGURE n.m` label: the caption is not drawn again.

    Drawn while the label was read as part of the art, the SVG sets `FIGURE 1.10` under the
    drawing, and the caption below printed it a second time over `Solution In Fig. 1.10(a)`
    (PHY12L ch01 p017). Run last, once each figure has its caption. The SVG sets each letter
    apart, so the two are compared without spaces."""
    n_set = 0
    for n in _walk_nodes(nodes):
        cap = re.sub(r"\s", "", n.get("caption") or "")
        spec = n.get("image_drawn_spec") or ""
        if n.get("kind") != "figure" or not cap or len(cap) > 16 or not spec:
            continue
        item = os.path.basename(spec).split(".")[0]
        svg = os.path.join(ROOT, "steps", "FIGP", "drawn", f"{item}.svg")
        if not os.path.exists(svg):
            continue
        with open(svg, encoding="utf-8", errors="ignore") as fh:
            art = re.sub(r"\s", "", re.sub(r"<[^>]+>", "", fh.read()))
        if cap.lower() in art.lower():
            n["caption_in_art"] = True
            n_set += 1
    return n_set


def _hard_breaks(nodes, markers=False):
    """Where A2 broke a block's text, as offsets into its final body (`hard_breaks`).

    The body is rebuilt from the layer's runs, which carry no newlines, so Example 1.6's close
    (PHY12L ch01 p014) -- `... bisecting the ∠BCA.` / `It is interesting ...` / `F1 + F2 + F3 =
    0` / `The result is ...`, four printed lines A2 kept apart -- ran together as one paragraph,
    the equation in mid-sentence. Each A2 line after the first is found, in order, by its first
    two tokens (scripts folded to digits); a line that cannot be found adds no break."""
    fold = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉₊₋⁺⁻", "01234567890123456789+-+-")
    n_set = 0
    for n in _walk_nodes(nodes):
        lines = n.pop("_a2_lines", None)
        body = n.get("body") or ""
        if not lines or len(lines) < 2 or not body or n.get("latex"):
            continue
        flat = body.translate(fold)
        at, out = 0, []
        for ln in lines[1:]:
            toks = re.findall(r"[A-Za-z]+|\d+", ln.translate(fold))[:2]
            if not toks:
                continue
            m = re.compile(r"\b" + r"\W{0,4}".join(map(re.escape, toks))).search(flat, at)
            if not m:
                continue
            k = m.start()
            # A LINE OPENING WITH ITS LIST MARKER breaks BEFORE the marker: the tokens skip `•`,
            # and CHE11's Objectives printed each bullet at the end of the line above
            # (CHE11L-ch01 p001, 2026-11-06). Chemistry only.
            lead = re.match(r"\s*(•)\s", ln) if markers else None
            if lead:
                j = k
                while j > 0 and body[j - 1] == " ":
                    j -= 1
                if j > 0 and body[j - 1] == "•":
                    k = j - 1
            if k > 0 and body[k - 1] in " \n":
                out.append(k)
                at = m.end()
        if out:
            n["hard_breaks"] = out
            n_set += 1
    return n_set


def _title_untitled_sections(nodes):
    """A heading node whose words sit in `body`, with no `title`, takes them as its title.

    `2. At the surface of a charged conductor, electrostatic field must be normal to the surface
    at every point` (PHY12L ch02 p062) is no `N.N Title` heading, so it came through as a bold
    paragraph typed `section`: its text in `body`, no `title` -- and the render and the MD print a
    section's title only, so headings 2 and 4 left blank bands on the page. Returns the count."""
    n = 0
    for x in nodes or []:
        if x.get("kind") == "section" and not x.get("title") and (x.get("body") or "").strip():
            x["title"] = re.sub(r"\s+", " ", x["body"]).strip()
            for k in ("body", "body_md", "marks", "sentences"):
                x.pop(k, None)
            n += 1
        n += _title_untitled_sections(x.get("children"))
    return n


def _clear_equation_overlaps(doc):
    """Clip each physics display's box clear of the prose lines printed above and below it.

    A display's box is gathered from the layer spans inside A2's estimate of it, and that
    estimate reaches into the sentence that introduces it: PHY12L ch01 p031's `E_L = ax^1/2`
    was typeset over `the electric field at the left face is`. Each prose line's own box is
    measured (`line_geom`), so a line whose middle is above the display's middle moves the
    display's top under it, and one below moves its bottom above it. Returns the count."""
    if doc.get("subject") != "physics":
        return 0
    lines, eqs = {}, []

    def walk(ns):
        for n in ns or []:
            if n.get("latex"):
                eqs.append(n)
            else:
                # A one- or two-line paragraph carries no `line_geom`; its box IS its lines.
                # PHY12L ch02 p052's `where x is in cm. That is,` was invisible here and
                # `3/x - 2/(15 - x) = 0` was typeset on it.
                if not n.get("line_geom") and not n.get("char_ranges") and n.get("kind") in (
                        "para", "box", "list", "question"):
                    for b in n.get("boxes") or []:
                        bb = b.get("bbox")
                        if bb and bb[3] - bb[1] <= 0.03:
                            lines.setdefault(b.get("page_file"), []).append(bb)
                for g in n.get("line_geom") or []:
                    pf = g.get("page_file") or n.get("page_file")
                    if g.get("bbox"):
                        lines.setdefault(pf, []).append(g["bbox"])
                for cr, fg in zip(n.get("char_ranges") or [], n.get("frag_line_geom") or []):
                    for g in fg or []:
                        if g.get("bbox"):
                            lines.setdefault(cr.get("page_file"), []).append(g["bbox"])
            walk(n.get("children"))
    walk(doc["tree"])
    moved = 0
    # A PARAGRAPH WITH NO MEASURED LINES whose box runs down into a display ends at the display:
    # p031's `perpendicular to x direction ... at the left face is` measured to 0.774 over
    # `E_L = ax^1/2` at 0.751, and set in that box its last line printed on the formula.
    eq_boxes = [(b.get("page_file"), b["bbox"]) for n in eqs for b in n.get("boxes") or []
                if b.get("bbox")]

    def clip_prose(ns):
        nonlocal moved
        for n in ns or []:
            if not n.get("latex") and not n.get("line_geom") and n.get("kind") in ("para", "box"):
                for b in n.get("boxes") or []:
                    bb = b.get("bbox")
                    if not bb:
                        continue
                    for pf, eb in eq_boxes:
                        if (pf == b.get("page_file") and min(bb[2], eb[2]) > max(bb[0], eb[0])
                                and bb[1] + 0.5 * (bb[3] - bb[1]) < eb[1] < bb[3]):
                            b["bbox"] = [bb[0], bb[1], bb[2], round(eb[1] - 0.001, 4)]
                            bb = b["bbox"]
                            moved += 1
            clip_prose(n.get("children"))
    clip_prose(doc["tree"])
    for n in eqs:
        for b in n.get("boxes") or []:
            bb = b.get("bbox")
            if not bb:
                continue
            y0, y1 = bb[1], bb[3]
            # A DISPLAY SITTING ON A PROSE LINE is a line too high (p031's `E_R = ...` box
            # was A2's, on `... at the right face is`): it moves under that line, keeping its
            # height -- the book prints it there, between that line and the next.
            for _ in range(2):
                hit = next((lb for lb in lines.get(b.get("page_file"), [])
                            if min(lb[2], bb[2]) > max(lb[0], bb[0])
                            and min(lb[3], y1) - max(lb[1], y0) > 0.5 * (y1 - y0)), None)
                if hit is None:
                    break
                h = y1 - y0
                y0, y1 = hit[3] + 0.001, hit[3] + 0.001 + h
            mid = (y0 + y1) / 2
            for lb in lines.get(b.get("page_file"), []):
                if min(lb[2], bb[2]) <= max(lb[0], bb[0]) or lb[3] <= y0 or lb[1] >= y1:
                    continue
                if (lb[1] + lb[3]) / 2 < mid:
                    y0 = max(y0, lb[3] + 0.001)
                else:
                    y1 = min(y1, lb[1] - 0.001)
            if (y0, y1) != (bb[1], bb[3]) and y1 - y0 >= 0.012:
                b["bbox"] = [bb[0], round(y0, 4), bb[2], round(y1, 4)]
                moved += 1
    return moved


def _drop_equation_twins(doc):
    """A text-layer scrap inside an equation A2S transcribed is that equation, printed again.

    MathType equations reach the text layer as scattered pieces -- `-3` and `2.51 cm` beside
    `Density = 4.237g/2.51 cm^3`, `m = 0 − m 2 1/2 .` and `1 v` under exercise 1.13 (PHY11L
    ch01) -- and each piece the text join could not pair stayed a paragraph of its own, drawn
    over the typeset equation and listed as prose in the JSON and the Markdown. A short
    text-layer paragraph lying mostly inside (or within a line of) a transcribed equation's box
    is dropped. Physics only: its display maths is all transcribed (A2S)."""
    if doc.get("subject") != "physics":
        return 0
    eq = {}

    def boxes(n):
        return [(b.get("page_file"), b["bbox"]) for b in n.get("boxes") or [] if b.get("bbox")]

    def walk(ns):
        for n in ns or []:
            if n.get("latex"):
                for pf, bb in boxes(n):
                    eq.setdefault(pf, []).append(bb)
            walk(n.get("children"))
    walk(doc["tree"])

    def inside(pf, bb):
        a = max((bb[2] - bb[0]) * (bb[3] - bb[1]), 1e-9)
        g = 0.012                                      # about a line of slack
        for e in eq.get(pf, []):
            ix = min(bb[2], e[2] + g) - max(bb[0], e[0] - g)
            iy = min(bb[3], e[3] + g) - max(bb[1], e[1] - g)
            if ix > 0 and iy > 0 and ix * iy >= 0.5 * a:
                return True
        return False
    # A CRUMB of an equation's text -- `0 4`, the 4 and the ε0 subscript of `4πε0` that the
    # layer set apart (PHY12L ch01 p009) -- spans more than the equation's own box, so the area
    # test misses it. No word in it, and on the equation's lines, it is still the equation.
    def crumb_on(pf, bb, body):
        if len(body) > 12 or re.search(r"[A-Za-z]{3}", body):
            return False
        for e in eq.get(pf, []):
            iy = min(bb[3], e[3]) - max(bb[1], e[1])
            ix = min(bb[2], e[2]) - max(bb[0], e[0])
            if ix > 0 and iy >= 0.5 * (bb[3] - bb[1]):
                return True
        return False
    dropped = [0]

    def prune(ns):
        keep = []
        for n in ns:
            body = (n.get("body") or "").strip()
            if (n.get("kind") == "para" and n.get("source") == "text_layer" and not n.get("latex")
                    and len(body) < 60 and not n.get("children") and boxes(n)
                    and all(inside(pf, bb) or crumb_on(pf, bb, body) for pf, bb in boxes(n))):
                dropped[0] += 1
                continue
            if n.get("children"):
                n["children"] = prune(n["children"])
            keep.append(n)
        return keep
    doc["tree"] = prune(doc["tree"])
    return dropped[0]


def _attach_drawn_figures(doc, cdir, cid):
    """A figure we drew ourselves (step FIGP) replaces its crop in what the reader sees.

    The agent writes a spec, code checks it against the PDF's own vector drawing and draws it
    (`chapter_steps.py check FIGP` -> steps/FIGP/drawn/<item>.svg). Only a drawing whose check
    PASSED is attached: `image_drawn` is the SVG (a CDN link after publishing), and the JSON keeps
    the crop beside it (`image_local`/`image`) and the checked spec (`image_drawn_spec`). The
    exact HTML and the Markdown show the drawing; a figure without a passing drawing keeps its
    crop. Same field names as the PHY11L-ch01 build shared by the team (2026-10-28)."""
    import shutil
    figures = []

    def rec(ns):
        for x in ns or []:
            if x.get("kind") == "figure":
                figures.append(x)
            rec(x.get("children"))
    rec(doc["tree"])
    for n in figures:
        if not n.get("image_local"):
            continue
        item = f"{cid}-{os.path.splitext(os.path.basename(n['image_local']))[0]}"
        st_path = os.path.join(ROOT, "steps", "FIGP", "status", f"{item}.json")
        if not os.path.exists(st_path):
            continue
        with open(st_path, encoding="utf-8") as fh:
            st = json.load(fh)
        svg = st.get("svg")
        if st.get("status") != "pass" or not svg or not os.path.exists(os.path.join(ROOT, svg)):
            continue
        name = f"{item}.svg"
        shutil.copyfile(os.path.join(ROOT, svg), os.path.join(cdir, "figures", name))
        n["image_drawn"] = f"figures/{name}"
        n["image_drawn_spec"] = f"steps/FIGP/out/{item}.{st.get('run') or 'runA'}.json"
        n["image_drawn_layout"] = st.get("layout")
        # A REDRAWING THAT PRINTS ITS OWN LABEL. Drawn while `FIGURE 1.10` was still read as a
        # label inside the art, the SVG sets it under the drawing; the caption was then printed
        # a second time below, over `Solution In Fig. 1.10(a) ...` (PHY12L ch01 p017).
        cap = re.sub(r"\s+", " ", n.get("caption") or "").strip()
        if cap and len(cap) <= 16:
            with open(os.path.join(ROOT, svg), encoding="utf-8", errors="ignore") as fh:
                art = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fh.read()))
            # (the SVG sets each letter apart: compared without spaces)
            if re.sub(r"\s", "", cap).lower() in re.sub(r"\s", "", art).lower():
                n["caption_in_art"] = True


def _clean_smiles(smiles):
    """Canonical SMILES without atom-map numbers (RDKit); the map-stripped string if RDKit is
    missing or cannot parse it."""
    if not smiles:
        return smiles
    try:
        from rdkit import Chem
        from rdkit import RDLogger
        RDLogger.DisableLog("rdApp.*")
        if ">" in smiles:
            return re.sub(r":\d+\]", "]", smiles)
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            raise ValueError
        for a in mol.GetAtoms():
            a.SetAtomMapNum(0)
        return Chem.MolToSmiles(mol)
    except Exception:                                          # noqa: BLE001
        return re.sub(r"\[([A-Za-z][a-z]?H?\d*):\d+\]", r"\1", smiles)


def attach_structure_cards(doc, cdir, cid, local_of=None):
    """A figure's checked SMILES card (step FIGC) goes on its node, with the structure drawn on
    the book's own geometry; returns how many figures got one.

    User, 2026-11-19: SMILES for the structures of every organic chapter, "as we did in paper
    extraction", the drawing in the JSON and MD beside the book's picture (the exact HTML keeps
    the printed crop). Only a card whose check PASSED is attached (`chapter_steps.py check FIGC`:
    RDKit, OPSIN rebuilding each name, every printed word, and each SMILES laid atom for atom on
    the PDF's vector drawing). `structure` holds the card -- kind, the one-line `text`, every
    species with its label, SMILES and name, the reaction SMILES -- and `drawn` (the figure drawn
    on the print's geometry) plus a drawing per species where the print shows it as a structure.
    A card that could not be placed on the print keeps its SMILES and has no drawing: an RDKit
    layout is not the publisher's figure. An apparatus or orbital picture (`not_a_structure`)
    gets nothing. `local_of(node)` names the node's crop file when `image_local` is gone (a
    published chapter: its CDN link)."""
    import shutil
    n_cards = 0
    figs = []

    def rec(ns):
        for x in ns or []:
            if x.get("kind") == "figure":
                figs.append(x)
            rec(x.get("children"))
    rec(doc["tree"])
    for n in figs:
        local = n.get("image_local") or (local_of(n) if local_of else None)
        if not local:
            continue
        item = f"{cid}-{os.path.splitext(os.path.basename(local))[0]}"
        st_path = os.path.join(ROOT, "steps", "FIGC", "status", f"{item}.json")
        if not os.path.exists(st_path):
            continue
        with open(st_path, encoding="utf-8") as fh:
            st = json.load(fh)
        if st.get("status") != "pass":
            continue
        out_path = os.path.join(ROOT, "steps", "FIGC", "out", f"{item}.{st.get('run') or 'runA'}.json")
        if not os.path.exists(out_path):
            continue
        with open(out_path, encoding="utf-8") as fh:
            out = json.load(fh)
        drawn = {c.get("figure_id"): c for c in st.get("cards") or []}
        for card in out.get("figures") or []:
            if card.get("kind") == "not_a_structure":
                continue
            d = drawn.get(card.get("figure_id")) or {}
            species = []
            for k, sp_ in enumerate(card.get("species") or [], 1):
                # The SMILES a reader or a search uses is the CANONICAL one, without the atom-map
                # numbers the card carries only to place its drawing's annotations
                # (`[CH3:1][OH:2]` is methanol, `CO`); the card's own string is kept beside it.
                one = {"label": sp_.get("label") or "", "smiles": _clean_smiles(sp_.get("smiles")),
                       "name": sp_.get("name") or ""}
                if one["smiles"] != sp_.get("smiles"):
                    one["smiles_as_read"] = sp_.get("smiles")
                svgs = d.get("species_svgs") or []
                src = svgs[k - 1] if k - 1 < len(svgs) else None
                if src and os.path.exists(os.path.join(ROOT, src)):
                    name = f"{item}_s{k}.svg"
                    shutil.copyfile(os.path.join(ROOT, src), os.path.join(cdir, "figures", name))
                    one["drawn"] = f"figures/{name}"
                species.append(one)
            node = {"kind": card.get("kind"), "text": card.get("text") or "", "species": species,
                    "status": d.get("status") or "not_on_print",
                    # what checks/FIGC.py ran (figc_bridge: no vector atom match -- the NCERT
                    # atom letters are outlines); the drawing is the book's own figure
                    "checked": "RDKit + OPSIN name + printed words",
                    "card": f"steps/FIGC/out/{os.path.basename(out_path)}"}
            if card.get("reaction_smiles"):
                node["reaction_smiles"] = card["reaction_smiles"]
            if d.get("svg") and os.path.exists(os.path.join(ROOT, d["svg"])):
                name = f"{item}_structure.svg"
                shutil.copyfile(os.path.join(ROOT, d["svg"]), os.path.join(cdir, "figures", name))
                node["drawn"] = f"figures/{name}"
                node["layout"] = d.get("layout") or "booklet"
            n["structure"] = node
            n_cards += 1
            break                       # one figure per item
    return n_cards


def _hi_visarga_colons(doc):
    """HINDI (lang HI): the page readers copy the converted layer's colon-visarga (`हैंः`,
    `बताएंः`, `करेंः`), which `lib/chanakya.convert` now writes as `:`; every string of the doc
    gets the same rule (`chanakya.visarga_colons`) so the agent text, the layer text and the
    render agree. One character for one, so marks, sentences and char ranges keep their offsets.
    Runs last, after the A3/A4 joins, whose passage fingerprints were made from the reads."""
    from lib import chanakya
    n = [0]
    seen = set()

    def fix(x):                                  # in place: nodes stay the same objects
        if id(x) in seen:
            return
        seen.add(id(x))
        keys = range(len(x)) if isinstance(x, list) else list(x.keys())
        for k in keys:
            v = x[k]
            if isinstance(v, str):
                y = chanakya.visarga_colons(v)
                if y != v:
                    x[k] = y
                    n[0] += 1
            elif isinstance(v, (list, dict)):
                fix(v)
    for k in ("chapter", "tree", "passages", "subtopics", "pages", "unit_pages"):
        if isinstance(doc.get(k), (list, dict)):
            fix(doc[k])
    return n[0]


def _hi_caption_lines(doc):
    """HINDI (lang HI): a caption's printed line break is not text. A2 reads Fig 17.9's two
    lines as `... अग्रपाद अस्थियां\\n(सामने से अभिदर्शित)` (BIO11H-ch17 p009) while 17.10's same
    wording came as one line, and the break reached the JSON caption and the Markdown alt text.
    A break becomes a space (same length: marks and `caption_line_geom` offsets hold), except
    before a panel label line `(अ) ... (ब) ...`, which the English captions keep on its own
    line too (`... :\\n(a) Protein hormone`, BIO11L ch19 Figure 19.5)."""
    n = 0
    for x in _walk_nodes(doc["tree"]):
        cap = x.get("caption")
        if (x.get("kind") in ("figure", "table") and isinstance(cap, str) and "\n" in cap
                and re.search(r"[ऀ-ॿ]", cap)):
            new = re.sub(r"\n(?![ \t]*\([a-zअक-ह]\))", " ", cap)
            if new != cap:
                x["caption"] = new
                n += 1
    return n


def write_chapter(book_id, chapter_num, use_agent=True, lang=None):
    """Build one chapter and write chapter.json, chapter.md and figures/ into its folder."""
    doc, layout = build(book_id, chapter_num, use_agent=use_agent, lang=lang)
    # A CROP THAT CONTAINS THE PAGE'S OWN TEXT IS NOT A FIGURE.
    #
    # The Ernst Mayr page is a photograph with the biography set beside it. The extractor cut
    # a single block spanning the full page width from y 0.383 to the foot -- 61.7% of the
    # sheet -- which contains the portrait, the caption AND every word of the biography. The
    # renderer then drew that crop AND the live text it had already extracted, so the page
    # showed the same biography twice: once as selectable text, once baked into pixels
    # underneath it.
    #
    # A real figure does not contain the running prose around it. So a crop that covers two or
    # more of its own page's text nodes is a scan of a page REGION, not artwork, and is
    # dropped -- the text is already in the tree, which is where it belongs and where it can
    # be searched, marked up and translated.
    def _drop_page_region_crops(doc_tree, pages_list):
        text_boxes = {}
        for nn in _iter_nodes(doc_tree):
            if nn.get("kind") in ("para", "list", "section", "question", "box"):
                for bb in nn.get("boxes") or []:
                    if bb.get("bbox"):
                        text_boxes.setdefault(bb.get("page_file"), []).append(bb["bbox"])

        def covers(fig_bb, t):
            return (fig_bb[0] <= t[0] + 0.02 and fig_bb[2] >= t[2] - 0.02
                    and fig_bb[1] <= t[1] + 0.02 and fig_bb[3] >= t[3] - 0.02)

        dropped = []

        def prune(nodes):
            keep = []
            for nn in nodes:
                if nn.get("children"):
                    nn["children"] = prune(nn["children"])
                if nn.get("kind") == "figure":
                    bb0 = (nn.get("boxes") or [{}])[0]
                    bb = bb0.get("bbox")
                    pf_ = bb0.get("page_file") or nn.get("page_file")
                    if bb and len(bb) == 4:
                        inside = sum(1 for t in text_boxes.get(pf_, []) if covers(bb, t))
                        # A FULL-BLEED CROP ON A PAGE THAT ALSO SETS TEXT is a scan of the
                        # page, not a figure. On the Ernst Mayr page the embedded image is a
                        # picture of the whole page -- portrait, biography, caption, imprint
                        # and all -- sitting below the same biography rendered as live text,
                        # so the page showed its own content twice. Opener artwork IS
                        # full-bleed and is drawn from the page record's `art`, never from a
                        # figure node, so excluding it here costs nothing.
                        full_bleed = (bb[0] <= 0.02 and bb[2] >= 0.98
                                      and (bb[3] - bb[1]) >= 0.40)
                        if inside >= 2 or (full_bleed and text_boxes.get(pf_)):
                            dropped.append((pf_, round(
                                (bb[2] - bb[0]) * (bb[3] - bb[1]), 3), inside))
                            continue
                keep.append(nn)
            return keep

        out_tree = prune(doc_tree)
        return out_tree, dropped

    def _iter_nodes(ns):
        for nn in ns:
            yield nn
            if nn.get("children"):
                yield from _iter_nodes(nn["children"])

    doc["tree"], _dropped_crops = _drop_page_region_crops(doc["tree"], doc.get("pages") or [])
    if _dropped_crops:
        doc["dropped_page_region_crops"] = [
            {"page_file": a, "area": b, "text_nodes_covered": c}
            for a, b, c in _dropped_crops]

    # PDF LINE WRAPPING IS NOT PART OF THE TEXT.
    #
    # A2's text keeps newlines, and that is deliberate -- the Exercises block needs them to be
    # split into questions, and collapsing them once destroyed ten exercises into one run-on
    # paragraph. But once the questions ARE split, the newlines left inside ordinary prose are
    # just where the BOOK's column happened to wrap, and they are not content: 16 of 28
    # paragraphs in Class 11 ch01 carried them into `body`, `body_md` and the Markdown, where
    # they are wrong in every renderer and wrong for anyone diffing or translating the text.
    #
    # Sentence offsets are recomputed afterwards, because they index into this string.
    def _unwrap(nn, _p):
        if nn.get("kind") not in ("para", "box", "question", "summary", "list"):
            return

        def rewrap(text, marks):
            """Collapse the wrap AND carry every mark with it.

            `re.sub` shortens the string, so a mark recorded at character 412 of the wrapped
            text points somewhere else entirely in the unwrapped one. Rewriting the body
            without moving the marks is what produced `example <i>of Mangifera ind</i>ica` --
            the italic three characters early, eating the wrong words. `body_md` is derived
            from (body, marks), so a stale offset corrupts the Markdown too.

            Every edit is applied as a (position, delta) so the offsets move with the text
            instead of being recomputed from a string that no longer exists.
            """
            if not text or "\n" not in text:
                return text, marks
            shifts, out, pos = [], [], 0
            for m in re.finditer(r"[ \t]*\n[ \t]*", text):
                out.append(text[pos:m.start()])
                out.append(" ")
                shifts.append((m.start(), (m.end() - m.start()) - 1))
                pos = m.end()
            out.append(text[pos:])
            new_text = "".join(out)

            def move(i):
                for at, delta in shifts:
                    if i > at:
                        i -= delta
                return max(0, min(i, len(new_text)))

            new_marks = []
            for m in marks or []:
                f, t_ = move(m["from"]), move(m["to"])
                if t_ > f:
                    new_marks.append({**m, "from": f, "to": t_})
            return new_text.strip(), new_marks

        body, marks = rewrap(nn.get("body"), nn.get("marks") or [])
        if body is not None and body != nn.get("body"):
            nn["body"] = body
            nn["marks"] = marks
            nn["body_md"] = ct.to_body_md(body, marks)
            nn["sentences"] = ct.split_sentences(body)
        for it in nn.get("items") or []:
            ib, im = rewrap(it.get("body"), it.get("marks") or [])
            if ib is not None and ib != it.get("body"):
                it["body"] = ib
                it["marks"] = im
                it["body_md"] = ct.to_body_md(ib, im)

    _walk(doc["tree"], _unwrap)

    # CHE12's BOX LABELS ARE BOLD. `Example 1.3`, `Solution`, `Intext Questions` are printed in
    # the script face in the panel's margin -- Class 11's `Problem 2.1` / `Solution` run-in
    # labels. The bold the extractor gives them is lost wherever A2's text replaces the layer's
    # (CHE12L-ch02: 3 of 22 labels bold), so it is set here on the node (design
    # `title_lines_join`, the CHE12 switch).
    if getattr(design_lib.design_for(book_id), "title_lines_join", False):
        _lab = re.compile(r"(Example\s+\d+\.\d+|Solution|Intext\s+Questions?)(?=\s|$)")

        # AN EXAMPLE A2 READ AS ONE BLOCK STAYS ONE PARAGRAPH. The text join spread Example
        # 2.1's block over two layer lines -- `... Calculate its E(cell) if` | `E°(cell) =
        # 3.17 V. Solution The cell ...` -- and the run-in `Solution` in the second piece was
        # never bolded (CHE12L-ch02 p009). A sibling paragraph from the same A2 block on the
        # same page, right after an `Example n.n` paragraph, is its continuation.
        def _rejoin_examples(nodes):
            i = 0
            while i < len(nodes) - 1:
                a, b = nodes[i], nodes[i + 1]
                if (a.get("kind") == b.get("kind") == "para"
                        and a.get("a2_block_n") is not None
                        and a.get("a2_block_n") == b.get("a2_block_n")
                        and a.get("page_file") == b.get("page_file")
                        and re.match(r"\s*Example\s+\d+\.\d+", a.get("body") or "")
                        and not _lab.match((b.get("body") or "").lstrip())
                        and isinstance(b.get("body"), str)):
                    ab = a["body"].rstrip()
                    bb = b["body"].lstrip()
                    lead = len(b["body"]) - len(bb)
                    off = len(ab) + 1
                    a["marks"] = ([m for m in a.get("marks") or [] if m["from"] < len(ab)]
                                  + [dict(m, **{"from": m["from"] - lead + off,
                                                "to": m["to"] - lead + off})
                                     for m in b.get("marks") or [] if m["from"] >= lead])
                    a["body"] = ab + " " + bb
                    a["body_md"] = ct.to_body_md(a["body"], a["marks"])
                    a["sentences"] = ct.split_sentences(a["body"])
                    a["boxes"] = (a.get("boxes") or []) + (b.get("boxes") or [])
                    for k in ("line_geom", "line_starts", "line_count"):
                        a.pop(k, None)
                    del nodes[i + 1]
                    continue
                i += 1
            for x in nodes:
                if x.get("children"):
                    _rejoin_examples(x["children"])

        _rejoin_examples(doc["tree"])

        # A MARGIN LABEL SET ON ITS TEXT'S FIRST LINE READS FIRST. `Example 2.7` and its
        # question share a line (tops 0.386 / 0.386), as do `Solution` and Example 2.8's first
        # equation; the height sort put the text first and the label after it (CHE12L-ch02
        # p020). A2 read each label before its text, so a label whose top is within a line of
        # the sibling just before it, and whose A2 block comes earlier, swaps ahead of it.
        def _top(n):
            b = (n.get("boxes") or [{}])[0]
            return b.get("page_file"), (b.get("bbox") or [0, None])[1]

        def _order_label_rows(nodes):
            moved = True
            while moved:
                moved = False
                for i in range(1, len(nodes)):
                    a, b = nodes[i - 1], nodes[i]
                    if not _lab.fullmatch((b.get("body") or "").strip()):
                        continue
                    (pa, ya), (pb, yb) = _top(a), _top(b)
                    na, nb = a.get("a2_block_n"), b.get("a2_block_n")
                    if (pa and pa == pb and ya is not None and yb is not None
                            and abs(ya - yb) < 0.012 and na is not None and nb is not None
                            and nb < na and a.get("kind") in ("para", "box", "list")):
                        nodes[i - 1], nodes[i] = b, a
                        moved = True
            for x in nodes:
                if x.get("children"):
                    _order_label_rows(x["children"])

        # (called last, before the write, with the figure rows: a later pass re-sorts siblings)

        # A MARGIN HEAD SPLIT AT ITS SUPERSCRIPT. `4.3.5 Trends in the M²⁺/M Standard Electrode
        # Potentials` is set over four lines; the layer cut it at the `²⁺` into a section
        # `Trends in the M`, a bold `2+` crumb and the rest, which A2 retitled in full -- two
        # 4.3.5 sections in a row (CHE12L-ch04 p010, p011). Same-number siblings whose titles
        # are one the other's start become ONE section with the full title, children in order.
        def _norm_t(t):
            return re.sub(r"[^a-z0-9]", "", (t or "").lower())

        def _merge_split_heads(nodes):
            i = 0
            while i < len(nodes) - 1:
                a, b = nodes[i], nodes[i + 1]
                if (a.get("kind") == b.get("kind") == "section" and a.get("number")
                        and a.get("number") == b.get("number")):
                    ta, tb = _norm_t(a.get("title")), _norm_t(b.get("title"))
                    if ta and tb and (ta.startswith(tb) or tb.startswith(ta)):
                        full = b if len(tb) >= len(ta) else a
                        kids = (a.get("children") or []) + (b.get("children") or [])
                        for k in ("title", "title_md", "title_marks", "source", "line_count",
                                  "line_starts", "first_indent_pt", "agent_subtopic_n",
                                  "agent_subtopic_name"):
                            if k in full:
                                a[k] = full[k]
                        a["boxes"] = (a.get("boxes") or []) + (b.get("boxes") or [])
                        a["children"] = kids
                        del nodes[i + 1]
                        continue
                i += 1
            for x in nodes:
                if x.get("children"):
                    _merge_split_heads(x["children"])

        _merge_split_heads(doc["tree"])

        # ...and the layer's other leftovers beside A2's text: a lone charge `2+`/`3–` cut off a
        # formula A2 already wrote whole (`[Mn(H₂O)₆]²⁺`, CHE12L-ch05 Exercises 5.7), and a
        # short layer piece a sibling just before already holds (`- (i) [Cr(C2O4)3]` under
        # A2's question 5.10).
        _fold = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "01234567890123456789+-")

        def _key(t):
            # NFKC folds letter scripts too (`Λ⁰ₘ` -> `Λ0m`), which the digit table cannot
            t = unicodedata.normalize("NFKC", (t or "").translate(_fold).replace("°", "o"))
            return re.sub(r"[^a-z0-9+\-]", "", t.lower().replace("–", "-").replace("−", "-"))

        def _text_of(n):
            return " ".join([n.get("body") or ""] + [it.get("body") or ""
                                                     for it in (n.get("items") or [])
                                                     + (n.get("parts") or [])]
                            + [q.get("body") or "" for q in n.get("children") or []
                               if q.get("kind") in ("para", "list", "question")])

        def _charge(x):
            return (x.get("kind") in ("para", "box")
                    and re.fullmatch(r"\s*\d?[+\-−–]\s*", x.get("body") or "")
                    and (any(m.get("sup") for m in x.get("marks") or [])
                         or (x.get("print_size_pt") or 99) < 8))

        def _drop_charge_crumbs(nodes):
            # neighbours: A2's nodes within three places on either side
            a2 = [i for i, y in enumerate(nodes)
                  if y.get("source") != "text_layer" and not _charge(y)]
            drop = set()
            for i, x in enumerate(nodes):
                if _charge(x):
                    drop.add(i)
                    continue
                if (x.get("source") != "text_layer" or x.get("kind") not in ("para", "box", "list")
                        or x.get("children")):
                    continue
                t = _text_of(x)
                k = _key(t)
                if _lab.fullmatch(t.strip()) or not 0 < len(t.split()) <= 8:
                    continue
                # a script-size leftover of a character or two (`o)`, CHE12L-ch04 p010)
                if len(k) <= 2 and (x.get("print_size_pt") or 99) < 8:
                    drop.add(i)
                    continue
                reach = 3 if len(k) >= 6 else 2 if len(k) >= 2 else 0
                if reach and any(k in _key(_text_of(nodes[j])) for j in a2
                                 if 0 < abs(j - i) <= reach
                                 and nodes[j].get("page_file") == x.get("page_file")):
                    drop.add(i)
                    continue
                # CHE12O: a leftover cut by superscripts reads out of order (`related to
                # standard Gibbs energy (∆rG (∆r` beside A2's `... Gibbs energy (∆ᵣG⊖ = –nFE⊖(cell))
                # and equilibrium constant (∆ᵣG⊖ ...`, ch03 Summary) -- no substring of A2's text,
                # but every word of it is in the A2 text beside it (2026-11-17).
                if (str(doc.get("book_id") or "").startswith("CHE12O")
                        and len(t.split()) <= 8):
                    _w = lambda s: {w for w in re.findall(
                        r"[a-z0-9]+", unicodedata.normalize("NFKC", s or "").lower()) if len(w) >= 2}
                    ws = _w(t)
                    near = set()
                    for j in a2:
                        if 0 < abs(j - i) <= 3 and nodes[j].get("page_file") == x.get("page_file"):
                            near |= _w(_text_of(nodes[j]))
                    if len(ws) >= 3 and ws <= near:
                        drop.add(i)
            if os.environ.get("CHE12_DEBUG"):
                for i in sorted(drop):
                    print("CRUMB", nodes[i].get("page_file"), (nodes[i].get("body") or "")[:40])
            nodes[:] = [x for i, x in enumerate(nodes) if i not in drop]
            for x in nodes:
                if x.get("children"):
                    _drop_charge_crumbs(x["children"])

        _drop_charge_crumbs(doc["tree"])

        # AN A2 PARAGRAPH THE TEXT JOIN NEVER PLACED. `The stability of the half-filled d
        # sub-shell in Mn²⁺ and the completely filled d¹⁰ configuration in Zn²⁺ ...` is cut by
        # its superscripts into five layer pieces (`... in Mn` | `filled d` | `2+ and the
        # completely` | ...), none of which the join matched, so the chapter printed the
        # pieces and A2's text was lost (CHE12L-ch04 p011, p012). When under half of an A2
        # paragraph is found anywhere in the tree, the layer pieces on its page that it
        # contains become that one paragraph.
        def _k2(t):
            t = unicodedata.normalize("NFKC", (t or "").replace("°", "o"))
            return re.sub(r"[^a-z0-9]", "", t.lower())

        _owner = []

        def _collect(nodes):
            for x in nodes:
                _owner.append((nodes, x))
                if x.get("children"):
                    _collect(x["children"])

        _collect(doc["tree"])
        _cid = f"{book_id}-ch{chapter_num:02d}"
        _restored = 0
        for pf in sorted({x.get("page_file") for _l, x in _owner if x.get("page_file")}):
            if not str(pf).isdigit():
                continue
            path = join_agent_text.best_a2_path(_cid, int(pf), os.path.join(ROOT, "steps"))
            try:
                blocks = join_agent_text.load_a2(path).get("blocks") or [] \
                    if path else []
            except (OSError, ValueError):
                blocks = []
            for blk in blocks:
                text = re.sub(r"\s*\n\s*", " ", blk.get("text") or "").strip()
                if (blk.get("kind") or "").lower() != "paragraph" or len(text.split()) < 10:
                    continue
                bk = _k2(text)
                mid = bk[len(bk) // 3: 2 * len(bk) // 3]
                placed = len(mid) >= 20 and any(
                    mid in _k2(x.get("body")) for _l, x in _owner
                    if x.get("source") != "text_layer" and isinstance(x.get("body"), str))
                frags = [(lst, x) for lst, x in _owner
                         if x.get("page_file") == pf and x.get("source") == "text_layer"
                         and x.get("kind") in ("para", "box") and x.get("a2_block_n") is None
                         and not x.get("children") and len(_k2(x.get("body"))) >= 5
                         and _k2(x.get("body")) in bk]
                if sum(len(_k2(x.get("body"))) for _l, x in frags) < 0.5 * len(bk):
                    continue
                if os.environ.get("CHE12_DEBUG"):
                    print("RESTORE", pf, blk.get("n"), "placed" if placed else "new",
                          [(_x.get("body") or "")[:30] for _l, _x in frags])
                if placed:  # A2's paragraph is in the tree already: the pieces are copies
                    gone = {id(x) for _l, x in frags}
                    for lst, x in frags:
                        lst[:] = [y for y in lst if id(y) not in gone]
                    _owner[:] = [(l_, x) for l_, x in _owner if id(x) not in gone]
                    continue
                if len(frags) < 2:  # one whole layer paragraph keeps its own marks
                    continue
                lst0, first = frags[0]
                first.update({"kind": "para", "body": text, "marks": [],
                              "body_md": ct.to_body_md(text, []),
                              "sentences": ct.split_sentences(text),
                              "source": "page_image", "a2_block_n": blk.get("n"),
                              "a2_restored": True})
                for k in ("line_geom", "line_starts", "line_count", "terms"):
                    first.pop(k, None)
                gone = {id(x) for _l, x in frags[1:]}
                for lst, x in frags[1:]:
                    lst[:] = [y for y in lst if id(y) not in gone]
                _owner[:] = [(l_, x) for l_, x in _owner if id(x) not in gone]
                _restored += 1
        doc.setdefault("text_join", {})["a2_paragraphs_restored"] = _restored

        def _bold_label(nn, _parents):
            if nn.get("kind") not in ("para", "box"):
                return
            b = nn.get("body")
            if not isinstance(b, str):
                return
            # A SUPERSCRIPT ON A DECIMAL'S FIRST DIGIT is a layer run misplaced on A2's text:
            # `p1⁰ = <sup>0</sup>.850 bar` (Example 1.6's solution) -- the ⁰ belongs to p1⁰
            ms = nn.get("marks") or []
            # ...or on the digits after its point: `91.<sup>0</sup> S cm²` (Example 2.8)
            bad = [x for x in ms if x.get("sup") and re.fullmatch(r"\d+", b[x["from"]:x["to"]])
                   and (re.match(r"\.\d", b[x["to"]:x["to"] + 2])
                        or re.search(r"\d\.$", b[max(0, x["from"] - 2):x["from"]]))]
            # ...and a super/subscript mark over a whole phrase (`<sup>How will you convert
            # 4-nitrotoluene to 2-bromobenzoic acid</sup>`, Example 9.5): a layer run misplaced
            bad += [x for x in ms if (x.get("sup") or x.get("sub"))
                    and " " in b[x["from"]:x["to"]].strip() and x["to"] - x["from"] > 8
                    and not any(x is y for y in bad)]
            if bad:
                nn["marks"] = [x for x in ms if not any(x is y for y in bad)]
                nn["body_md"] = ct.to_body_md(b, nn["marks"])
            m = _lab.match(b)
            if not m:
                return
            marks = [x for x in nn.get("marks") or [] if not (x.get("b") and x["from"] < m.end())]
            if m.group(1).startswith("Example"):
                # the question is set in Bookman-Light: a bold run carried over from the label's
                # line (`**Example 1.2 Calculate the molarity ...**`) is the label's only
                marks = [x for x in marks if not x.get("b")]
            # a super/subscript mark over a phrase is a layer run misplaced on A2's text
            # (`<sup>The vapour pressure of pure benzene ...</sup>`, Example 1.6)
            marks = [x for x in marks if not (
                (x.get("sup") or x.get("sub") or x.get("script"))
                and " " in b[x["from"]:x["to"]] and x["to"] - x["from"] > 8)]
            marks.insert(0, {"from": 0, "to": m.end(), "b": True})
            # A2 read question and answer as ONE block: `Example 4.1 On what ground ...? Solution
            # On the basis ...` -- the run-in `Solution` after the question is the label too
            if m.group(1).startswith("Example"):
                # (after the question's last word too: `... (C2H5)2NH, NH3 Solution The ...`,
                # Example 9.4 -- a capital or bracket follows the label)
                # ...or closing the block: `... (ii) C6H5-CH2-Cl into ... Solution` (Example 9.2)
                for sm in re.finditer(r"(?<=[.?!)\]])\s+(Solution)(?=\s|$)"
                                      r"|(?<=\S)\s+(?=Solution(?:\s+[A-Z(]|\s*$))(Solution)", b):
                    g = 1 if sm.group(1) else 2
                    if not any(x.get("b") and x["from"] <= sm.start(g) < x["to"] for x in marks):
                        marks.append({"from": sm.start(g), "to": sm.end(g), "b": True})
                    # one label per Example: a later `Solution will contain 20 g ...` is the
                    # word, not the label (Example 1.1)
                    break
                marks.sort(key=lambda x: (x["from"], x["to"]))
            nn["marks"] = marks
            nn["body_md"] = ct.to_body_md(b, marks)

        _walk(doc["tree"], _bold_label)

        # ...and the layer's own `Solution` label, when the Example's A2 text already carries
        # it inline: the chapter printed it twice (CHE12L-ch01: 16 labels for 13 Examples)
        _inline = re.compile(r"(^|[.?!)\]]\s+|\S\s+)Solution(\s+[A-Z(]|\s*$)")

        def _drop_twin_labels(nodes):
            keep = []
            for i, x in enumerate(nodes):
                if (x.get("kind") == "para" and (x.get("body") or "").strip() == "Solution"
                        and any(_inline.search(y.get("body") or "")
                                for y in nodes[max(0, i - 2):i + 3] if y is not x
                                and y.get("kind") in ("para", "box"))):
                    continue
                if x.get("children"):
                    _drop_twin_labels(x["children"])
                keep.append(x)
            nodes[:] = keep

        _drop_twin_labels(doc["tree"])

        # A LAYER TABLE INSIDE A2S'S TABLE. Table 4.4's faux-bold header strip came out of the
        # layer as a table of its own (`D D H H a a`), printed before A2S's whole table with
        # the caption twice (CHE12L-ch04 p011). A table node no agent read whose box lies 70%
        # or more inside an A2S table's box on its page is that table's fragment.
        def _box(n):
            b = (n.get("boxes") or [{}])[0]
            # a box may carry no page: the node's own page then, never `None == None` (layer
            # pieces on CHE12L-ch02 p029 matched Table 2.1 on p014 and Exercise 2.2 went)
            return b.get("page_file") or n.get("page_file"), b.get("bbox")
        a2s_tabs = [_box(n) + (n,) for n in _walk_nodes(doc["tree"])
                    if n.get("kind") == "table" and n.get("special_source") == "a2s-agent"]

        def _inside(n, words=False):
            pf, b = _box(n)
            if not b:
                return False
            area = max((b[2] - b[0]) * (b[3] - b[1]), 1e-9)
            for qpf, q, tab in a2s_tabs:
                if not pf or qpf != pf or not q:
                    continue
                ix = max(0, min(b[2], q[2]) - max(b[0], q[0]))
                iy = max(0, min(b[3], q[3]) - max(b[1], q[1]))
                if ix * iy < 0.7 * area:
                    continue
                if not words:
                    return True
                # a paragraph only when its words are the table's own: A2S's box can reach
                # over a neighbouring panel (CHE12L-ch03 p024's Intext Questions went)
                tw = set(re.findall(r"\w+", unicodedata.normalize(
                    "NFKC", tab.get("table_text") or "").lower()))
                pw = re.findall(r"\w+", unicodedata.normalize("NFKC", n.get("body") or "").lower())
                if pw and sum(w in tw for w in pw) >= 0.6 * len(pw):
                    if os.environ.get("CHE12_DEBUG"):
                        print("INTABLE", pf, (n.get("body") or "")[:40], "|", tab.get("kind"),
                              tab.get("table_text", "")[:120].replace(chr(10), " / "))
                    return True
            return False

        def _drop_layer_tables(nodes):
            # ...and a layer paragraph inside one is a row of its text (` VX2 CrX2 MnX2 ...`
            # under Table 4.5, CHE12L-ch04 p012)
            nodes[:] = [x for x in nodes if not (
                x.get("kind") == "table" and not x.get("special_source") and _inside(x)
                or x.get("kind") in ("para", "box") and x.get("source") == "text_layer"
                and not x.get("children") and _inside(x, words=True))]
            for x in nodes:
                if x.get("children"):
                    _drop_layer_tables(x["children"])

        _drop_layer_tables(doc["tree"])

        # A TABLE'S CAPTION SPLIT OFF AS A PICTURE-LESS FIGURE. Table 3.3's caption is set on two
        # lines; the table kept `Table 3.3: Units of` and A2's whole caption `Table 3.3: Units of
        # rate constant` became a figure node with no picture, printed under the table
        # (CHE12L-ch03 p009). Such a node's caption goes to the table it extends; the node goes.
        tabs = [n for n in _walk_nodes(doc["tree"]) if n.get("kind") == "table"]
        _norm = lambda t: re.sub(r"\W+", " ", t or "").strip().lower()  # noqa: E731

        def _fold_caption_figures(nodes):
            keep = []
            for x in nodes:
                cap = x.get("caption") or ""
                if (x.get("kind") == "figure" and not (x.get("image") or x.get("image_local")
                                                       or x.get("panels"))
                        and re.match(r"\s*(?:Table|तालिका)\s+\d+\.\d+", cap)):
                    t = next((t for t in tabs if t.get("page_file") == x.get("page_file")
                              and _norm(t.get("caption"))
                              and _norm(cap).startswith(_norm(t.get("caption")))), None)
                    if t is not None:
                        if len(cap) > len(t.get("caption") or ""):
                            t["caption"] = re.sub(r"\s+", " ", cap).strip()
                            t.pop("caption_marks", None)
                        continue
                if x.get("children"):
                    _fold_caption_figures(x["children"])
                keep.append(x)
            nodes[:] = keep

        _fold_caption_figures(doc["tree"])

        # A BOX LABEL READ AS A TABLE'S FIRST COLUMN. Example 8.1's answer is set as a two-
        # column list beside the script `Solution` label; A2S read label + list as one grid with
        # `Solution` in cell [0][0] and that column empty below it (CHE12L-ch08 p008). The label
        # goes back out as the bold paragraph every other Example has; the column goes.
        _tlab = re.compile(r"\s*(Solution|Example\s+\d+\.\d+)\s*$")

        def _lift_table_labels(nodes):
            out = []
            for x in nodes:
                g = (x.get("table_grid") or {}) if x.get("kind") == "table" else {}
                cells = g.get("cells") or []
                if (cells and len(cells[0]) > 2 and _tlab.match(cells[0][0] or "")
                        and all(not (r[0] or "").strip() for r in cells[1:])):
                    lab = cells[0][0].strip()
                    out.append({"kind": "para", "boxes": x.get("boxes"), "pages": x.get("pages"),
                                "page_file": x.get("page_file"), "body": lab,
                                "body_md": f"**{lab}**",
                                "marks": [{"from": 0, "to": len(lab), "b": True}],
                                "sentences": [{"n": 1, "from": 0, "to": len(lab)}],
                                "id": "p_" + (x.get("id") or "t_x")[2:] + "L",
                                "source": "a2s-agent", "qa": "auto", "column": "side",
                                "role": "box_label", "path": x.get("path"),
                                "belongs": x.get("belongs"), "page_files": x.get("page_files"),
                                **{k: x[k] for k in ("passage_id", "agent_subtopic_n",
                                                     "agent_subtopic_name") if k in x}})
                    cells = [r[1:] for r in cells]
                    g["cells"], g["cols"] = cells, g.get("cols", len(cells[0]) + 1) - 1
                    txt = "\n".join(" | ".join(r) for r in cells)
                    x["table_text"] = x["body"] = x["body_md"] = txt
                if x.get("children"):
                    _lift_table_labels(x["children"])
                out.append(x)
            nodes[:] = out

        _lift_table_labels(doc["tree"])

        # THE OBJECTIVES ARE A BULLETED LIST. The opener's side panel prints `After studying
        # this Unit, you will be able to` over one bullet per objective. A2 read the panel as ONE
        # block (`... able to • name haloalkanes ...; • describe ...`, CHE12L-ch02..10), and the
        # layer, where A2 was not used, gave one node per bullet sorted in among the body
        # column's epigraph and opening paragraph by height (CHE12L-ch01). Either way the
        # intro stays in its box and the bullets become one list right after it.
        _obj = re.compile(r"\s*After studying this Unit,? you will be able to\s*", re.I)
        _bul = re.compile(r"\s*[•·]\s*")

        def _cut(body, marks, a, b):
            t = body[a:b]
            lead = len(t) - len(t.lstrip())
            t = t.strip()
            a += lead
            mk = [dict(m, **{"from": max(m["from"], a) - a, "to": min(m["to"], a + len(t)) - a})
                  for m in marks or [] if m["to"] > a and m["from"] < a + len(t)]
            return t, mk

        def _objectives(nodes):
            for i, x in enumerate(nodes):
                if x.get("page_file") != "001" or x.get("kind") not in ("box", "para"):
                    continue
                m = _obj.match(x.get("body") or "")
                if not m:
                    continue
                body, marks = x["body"], x.get("marks") or []
                items = []
                pos = [b.start() for b in re.finditer(r"[•·]", body)]
                for a, b in zip(pos, pos[1:] + [len(body)]):
                    t, mk = _cut(body, marks, a + 1, b)
                    if t:
                        items.append((t, mk))
                take = []
                if not pos:  # the layer's own bullet nodes, wherever the sort put them
                    take = [y for y in nodes[i + 1:]
                            if y.get("page_file") == "001" and y.get("column") == x.get("column")
                            and y.get("kind") in ("box", "para")
                            and _bul.match(y.get("body") or "")
                            and (y.get("body") or "").lstrip()[:1] in "•·"]
                    for y in take:
                        yb = y["body"]
                        t, mk = _cut(yb, y.get("marks"), _bul.match(yb).end(), len(yb))
                        items.append((t, mk))
                if len(items) < 2:
                    continue
                cut = pos[0] if pos else len(body)
                x["body"], x["marks"] = _cut(body, marks, 0, cut)
                x["body_md"] = ct.to_body_md(x["body"], x["marks"])
                x["sentences"] = ct.split_sentences(x["body"])
                x.pop("line_geom", None)
                x.pop("line_starts", None)
                lst = {"kind": "list", "boxes": x.get("boxes"), "pages": x.get("pages"),
                       "page_file": "001", "id": "l_" + (x.get("id") or "b_x")[2:] + "O",
                       "items": [{"body": t, "marks": mk, "body_md": ct.to_body_md(t, mk)}
                                 for t, mk in items],
                       # a list's `body` holds its items (the word check and rows read it)
                       "body": " ".join(t for t, _mk in items),
                       "ordered": False, "marker": "•",
                       "bullet": "•", "source": x.get("source"), "qa": "auto",
                       "column": x.get("column"), "path": x.get("path"),
                       "belongs": x.get("belongs"), "page_files": ["001"],
                       **{k: x[k] for k in ("passage_id", "agent_subtopic_n",
                                            "agent_subtopic_name", "fill", "ink",
                                            "print_font", "print_size_pt") if k in x}}
                gone = {id(y) for y in take}
                nodes[:] = ([y for y in nodes[:i + 1]] + [lst]
                            + [y for y in nodes[i + 1:] if id(y) not in gone])
                return True
            return any(_objectives(x["children"]) for x in nodes if x.get("children"))

        _objectives(doc["tree"])

        # A ONE-LETTER ITALIC ON THE LAST LETTER OF A WORD. The layer's italic variable (`t`,
        # `d`, `r`) was placed on the first matching letter of A2's text, which can end an
        # ordinary word: `If we plo*t* a graph ... vs t` (CHE12L-ch03), `an*d* d¹⁰`,
        # `directe*d*` (ch04, ch05). The mark moves to the next free-standing copy of that
        # letter within 60 characters -- the variable the book sets in italic -- or goes.
        # `n*s*`, `(n-1)*d*`, `d*t*` (a word of fewer than 3 letters) are the book's own.
        def _fix_word_end_italics(n):
            b = n.get("body") or ""
            marks = n.get("marks") or []
            held = {m["from"] for m in marks if m.get("i") and m["to"] - m["from"] == 1}
            moved = False
            for m in marks:
                if not m.get("i") or m["to"] - m["from"] != 1 or not b[m["from"]:m["to"]]:
                    continue
                a = m["from"]
                if a + 1 < len(b) and b[a + 1].isalpha():
                    continue
                w0 = a
                while w0 > 0 and b[w0 - 1].isalpha():
                    w0 -= 1
                word = b[w0:a + 1]
                if not (len(word) >= 3 and word.isalpha() and word.islower()):
                    continue
                tgt = next((k for k in range(a + 1, min(len(b), a + 61))
                            if b[k] == b[a] and k not in held
                            and not b[k - 1].isalpha()
                            and not (k + 1 < len(b) and b[k + 1].isalpha())), None)
                held.discard(a)
                if tgt is None:
                    m["_drop"] = True
                else:
                    m["from"], m["to"] = tgt, tgt + 1
                    held.add(tgt)
                moved = True
            if moved:
                n["marks"] = sorted((m for m in marks if not m.get("_drop")),
                                    key=lambda x: (x["from"], x["to"]))
                n["body_md"] = ct.to_body_md(b, n["marks"])

        for n in _walk_nodes(doc["tree"]):
            _fix_word_end_italics(n)
            for it in n.get("items") or []:
                _fix_word_end_italics(it)

        # FIGURES SIDE BY SIDE READ LEFT TO RIGHT. Fig. 3.4 and Fig. 3.5 share a row on
        # CHE12L-ch03 p014; the column sort put the right-hand 3.5 first. Two adjacent sibling
        # figures on one page whose boxes overlap in height go in order of their left edge.
        def _fig_box(n):
            b = (n.get("boxes") or [{}])[0]
            return b.get("page_file"), b.get("bbox")

        def _order_figure_rows(nodes):
            for i in range(len(nodes) - 1):
                a, b = nodes[i], nodes[i + 1]
                if a.get("kind") == b.get("kind") == "figure":
                    (pa, ba), (pb, bb) = _fig_box(a), _fig_box(b)
                    if (pa and pa == pb and ba and bb and bb[0] < ba[0]
                            and min(ba[3], bb[3]) - max(ba[1], bb[1])
                            > 0.5 * min(ba[3] - ba[1], bb[3] - bb[1])):
                        nodes[i], nodes[i + 1] = b, a
            for x in nodes:
                if x.get("children"):
                    _order_figure_rows(x["children"])

        # (called last, before the write: the figure/caption merge runs after this block)

        # THE UNIT BADGE IS NOT A SUPERSCRIPT. `Unit` is printed above the big numeral, so the
        # badge's text came out marked `sup` and the Markdown opened `## <sup>Unit 6</sup>`
        # (CHE12L-ch01..10).
        for n in _walk_nodes(doc["tree"]):
            if (n.get("kind") == "chapter_title"
                    and re.fullmatch(r"\s*Unit\s+\d+\s*", n.get("body") or "")):
                n["marks"] = [m for m in n.get("marks") or []
                              if not (m.get("sup") or m.get("sub") or m.get("script"))]
                n["body_md"] = ct.to_body_md(n["body"], n["marks"])


    # LAST WORD ON PROVENANCE. The question-split pass runs after the tree is assembled, so
    # its 5 question nodes reached the file with no `belongs` at all. Re-tagging here, after
    # every pass that can create a node, is the only place that cannot be out-stepped.
    subject, klass, edition = design_lib.parse_book_id(book_id)
    cdir = chapter_out_dir(book_id, chapter_num, doc["chapter"]["title"])
    os.makedirs(cdir, exist_ok=True)

    # Crops are cut from the SAME layout the tree was built from, so a node's `figure_file`
    # and the file on disk cannot disagree.
    n_figs = len(cut_figures.cut(layout["source_pdf"], layout,
                                 os.path.join(cdir, "figures")))
    # re-walk the tree and attach the crop filenames the cutter just assigned
    by_box, el_by_box = {}, {}
    for p in layout["pages"]:
        for e in p["elements_in_reading_order"]:
            if e.get("figure_file"):
                key = tuple(round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"]))
                by_box[key] = e["figure_file"]
                el_by_box[key] = e

    def attach(n, _parents):
        if n["kind"] in ("figure", "table") and not n.get("image_local"):
            for b in n.get("boxes") or []:
                f = by_box.get(tuple(b["bbox"]))
                if f:
                    n["image_local"] = f"figures/{f}"
                    # The crop's own rect on the sheet (`cut_figures`), by the element's own
                    # pt -> sheet mapping: the render places the picture there, not in the box.
                    e = el_by_box[tuple(b["bbox"])]
                    cp, bp, bs = e.get("crop_bbox_pt"), e.get("bbox_pt"), e.get("bbox_sheet")
                    if cp and bp and bs and bp[2] > bp[0] and bp[3] > bp[1]:
                        sx = (bs[2] - bs[0]) / (bp[2] - bp[0])
                        sy = (bs[3] - bs[1]) / (bp[3] - bp[1])
                        n["image_bbox"] = [round(bs[0] + (cp[0] - bp[0]) * sx, 4),
                                           round(bs[1] + (cp[1] - bp[1]) * sy, 4),
                                           round(bs[2] + (cp[2] - bp[2]) * sx, 4),
                                           round(bs[3] + (cp[3] - bp[3]) * sy, 4)]
                    # The figure's lettered panels, each its own crop (see `cut_figures`): the
                    # node stays ONE figure under one caption, and carries its pictures.
                    panels = [{"label": q["label"],
                               "bbox": [round(v, 4) for v in q["bbox_sheet"]],
                               "image_local": f"figures/{q['figure_file']}"}
                              for q in el_by_box[tuple(b["bbox"])].get("panels") or []
                              if q.get("figure_file") and q.get("bbox_sheet")]
                    if len(panels) >= 2:
                        n["panels"] = panels
                    break
    _walk(doc["tree"], attach)
    # ONLY NOW can artwork and caption be merged: `image_local` is attached by the loop above,
    # and the merge needs to know which node has the picture. Running it inside build_tree --
    # where it was first put -- saw no images at all, so `artwork` was empty and every caption
    # stayed a node of its own with the drawing somewhere else.
    # THE PAGE'S ARTWORK IS ATTACHED HERE, NOT IN `build()`. `cut_figures` runs after the tree
    # is constructed, so at the time `doc["pages"]` was assembled no element carried a
    # `furniture_file` yet and every page recorded `art: null` -- the same ordering mistake that
    # left figure captions detached from their pictures. Anything that depends on a crop
    # existing has to run after the crops are cut.
    _by_file = {}
    for _p in layout["pages"]:
        _arts = [{"kind": e.get("furniture"),
                  "z": e.get("z"),
                  "file": f"figures/{e['furniture_file']}",
                  "bbox": [round(v, 4) for v in (e.get("bbox_sheet") or e["bbox"])]}
                 for e in _p["elements_in_reading_order"]
                 if e["role"] == "page_furniture" and e.get("furniture_file")
                 and e.get("furniture") in ("page ground", "header art", "qr code", "ornament")]
        if _arts:
            _by_file[_p["page_file"]] = _arts
    for _pg in doc["pages"]:
        if _by_file.get(_pg["page_file"]):
            _pg["art"] = _by_file[_pg["page_file"]]
        # A one-line contents entry (`6.5 Biological Evolution`) has no turnover to measure
        # its title's x from; it hangs at its rail's indent, measured on a sibling at its x.
        _rail = _pg.get("contents_rail") or []
        _ind = [r["indent_pt"] for r in _rail if r.get("indent_pt")]
        for r in _rail:
            if not r.get("indent_pt") and _ind and any(
                    abs(s["bbox"][0] - r["bbox"][0]) < 0.004 for s in _rail if s.get("indent_pt")):
                r["indent_pt"] = max(set(_ind), key=_ind.count)
    _opener_figures_to_art(doc, layout)
    _attach_drawn_figures(doc, cdir, f"{book_id}-ch{chapter_num:02d}")
    doc.setdefault("text_join", {})["structure_cards"] = attach_structure_cards(
        doc, cdir, f"{book_id}-ch{chapter_num:02d}")
    doc.setdefault("text_join", {})["equation_scraps_dropped"] = _drop_equation_twins(doc)

    _split_exercise_questions(doc["tree"], doc["book"], doc["chapter"]["number"])
    _walk(doc["tree"], _drop_item_lines)
    # EVERYTHING THAT READS A QUESTION NODE MUST RUN AFTER THE PASS THAT CREATES ONE.
    # Both of these were placed earlier in the function and silently did nothing: the
    # `belongs` tag left five questions untagged, and the sub-part split saw zero questions
    # to split. Neither failed loudly, because walking a tree that does not yet contain the
    # nodes you are looking for is not an error -- it is just a no-op.
    _walk(doc["tree"], lambda n, _p: n.update(belongs=n.get("belongs") or "chapter"))
    _walk(doc["tree"], _split_parts)
    _walk(doc["tree"], _mark_inline_parts)
    # CHEMISTRY's parts printed on ONE line (`(i) H₂O  (ii) CO₂  (iii) CH₄`, question 1.1): its
    # questions come from list items, which carry no `print_lines`, so the measured box decides
    # -- too shallow for the stem and one line per part means the parts share a line. Set one
    # per line, 1.1's parts ran over 1.2 (CHE11L-ch01 p025, 2026-11-06).
    if (doc.get("book_id") or "").startswith("CHE"):
        H = float((doc.get("sheet_pt") or [0, 746.7])[1])

        def _chem_inline(nn, _p):
            if (nn.get("kind") != "question" or len(nn.get("parts") or []) < 2
                    or nn.get("parts_inline") or any(sp.get("page_file") for sp in nn["parts"])):
                return
            bx = [b["bbox"] for b in nn.get("boxes") or [] if b.get("bbox")]
            if not bx:
                return
            h_pt = (max(b[3] for b in bx) - min(b[1] for b in bx)) * H
            pitch = float(nn.get("print_size_pt") or 9.5) * 1.15
            # (a box of the stem's line alone, `1.28`, says nothing about its parts). The stem's
            # own lines are estimated from its length: 1.34's three-line stem made its box look
            # deep enough for one part a line, and the question was shrunk to 6pt.
            w_pt = (max(b[2] for b in bx) - min(b[0] for b in bx)) * float(
                (doc.get("sheet_pt") or [630.0])[0]) - 39.0
            size = float(nn.get("print_size_pt") or 9.5)
            stem_lines = max(1, -(-int(len(nn.get("body") or "") * 0.5 * size) // max(int(w_pt), 1)))
            if 1.5 * pitch <= h_pt < (stem_lines + len(nn["parts"])) * pitch * 0.85 and all(
                    len(sp.get("body") or "") <= 40 for sp in nn["parts"]):
                nn["parts_inline"] = True
        _walk(doc["tree"], _chem_inline)
    _walk(doc["tree"], _match_columns)
    _merge_split_captions(doc["tree"])
    _walk(doc["tree"], _fix_numbered_list)
    _walk(doc["tree"], _clean_text)
    # `_dedupe_chem_figures` is OFF until its caption pairing is fixed: on CHE11L-ch03 p015 it
    # let Fig. 3.6's caption go to the Fig. 3.5 graph (2026-11-07).
    _merge_figure_captions(doc["tree"])
    _drop_shadow_figures(doc)
    _drop_layer_duplicates(doc)
    _table_own_text(doc)
    _nest_unnumbered_subheads(doc["tree"])
    _stack_bullet_boxes(doc["tree"])
    _absorb_caption_tails(doc["tree"])
    _squeeze_caption_spaces(doc["tree"])
    _order_lettered_siblings(doc["tree"])
    _title_unnumbered_sections(doc["tree"])
    _split_label_lines(doc["tree"])
    _drop_furniture_figures(doc)
    _running_head_titles(doc)
    _drop_decor_inside_figures(doc)
    _borrow_furniture_decor(doc)
    _absorb_table_cells(doc["tree"])
    _inherit_table_fill(doc["tree"])
    if (doc.get("book_id") or "").startswith("CHE"):
        doc.setdefault("text_join", {})["page_breaks_reanchored"] = _reanchor_page_breaks(doc)
        doc["text_join"]["display_lead_twins_dropped"] = _drop_display_lead_twins(doc["tree"])
        doc["text_join"]["titles_spaced_from_a2"] = _titles_from_a2(doc)
    _apply_line_geom(doc["tree"], physics=doc.get("subject") == "physics")
    _apply_line_geom(doc.get("unit_tree") or [])
    _assign_paths(doc["tree"], doc["book"], doc["chapter"]["number"])

    # VECTOR ARTWORK, CROPPED BEFORE ANYTHING IS WRITTEN.
    # `cut_figures` can only crop embedded image blocks, so every diagram NCERT draws as
    # vector paths -- which is most of its flowcharts and labelled cross-sections -- reached
    # this point with a caption and no artwork. Running the crop afterwards as a separate
    # command left chapter.md and chapter.html stale: the JSON gained `image_local` and the
    # two files a reader actually opens still showed no figure at all.
    try:
        import crop_vector_figures
        made, _err = crop_vector_figures.crop_chapter(cdir, doc)
        if made:
            print(f"  vectors   {made} vector figure(s) cropped from measured boxes")
            # THE THIRD TIME THIS EXACT BUG HAS APPEARED: a pass that CREATES nodes running
            # after the pass that gives nodes their identity. These figure nodes are built
            # from A2L's measurements, so they arrive after `_assign_paths` has already
            # walked the tree -- and a node with no `path` has no sort key, so the DynamoDB
            # export dies on `KeyError: 'path'`. Re-assigning is cheap and idempotent.
            _assign_paths(doc["tree"], doc["book"], doc["chapter"]["number"])
            _walk(doc["tree"],
                  lambda n, _p: n.update(belongs=n.get("belongs") or "chapter"))
    except Exception as exc:                                  # noqa: BLE001
        print(f"  vectors   SKIPPED ({type(exc).__name__}: {exc})")
    # Again here: the CAPTIONED copy of a picture can be made only now, by `crop_vector_figures`
    # (the Unit 2 portrait of Katherine Esau, BIO11L ch05 p002), after the first pass ran.
    _drop_shadow_figures(doc)
    _late_opener_art(doc)

    # Last, after every pass that creates or moves a node: the JSON a consumer stores must be
    # complete on its own (see `_finalise_for_consumers`).
    _fin = _finalise_for_consumers(doc, cdir)
    if _fin:
        print(f"  final     {dict(_fin)}")

    # A REBUILD MUST NOT DESTROY THE CDN URLS.
    #
    # `upload_assets.py` writes the live URL onto each figure node and each page-art entry of
    # chapter.json. A rebuild regenerates those nodes from the PDF, so every URL vanished --
    # 98 of them on Class 12 ch01, silently, in a run whose output said nothing was wrong.
    # The assets are still on the CDN; only the pointers were lost, and re-uploading identical
    # bytes to get them back is pure waste.
    #
    # So the URLs are carried forward by the SHA of the file they point at: if the crop on
    # disk is byte-identical to the one that was uploaded, its URL is still correct. A crop
    # whose bytes changed keeps no URL and will be re-uploaded, which is right.
    _prev_path = os.path.join(cdir, "chapter.json")
    if os.path.exists(_prev_path):
        try:
            with open(_prev_path, encoding="utf-8") as fh:
                _prev = json.load(fh)
        except Exception:                                     # noqa: BLE001
            _prev = None
        if _prev:
            _by_local = {}
            for _n in _walk_nodes(_prev.get("tree") or []):
                if _n.get("image_local") and _n.get("image"):
                    _by_local[_n["image_local"]] = (_n["image"], _n.get("image_sha256"))
            _art_by_file = {a["file"]: a for pg in (_prev.get("pages") or [])
                            for a in (pg.get("art") or []) if a.get("url") and a.get("file")}

            def _sha_of(rel):
                fp = os.path.join(cdir, rel or "")
                if not os.path.exists(fp):
                    return None
                h = hashlib.sha256()
                with open(fp, "rb") as fh2:
                    for chunk in iter(lambda: fh2.read(1 << 16), b""):
                        h.update(chunk)
                return h.hexdigest()

            _kept = 0
            for _n in _walk_nodes(doc["tree"]):
                hit = _by_local.get(_n.get("image_local"))
                if hit and hit[1] and hit[1] == _sha_of(_n.get("image_local")):
                    _n["image"], _n["image_sha256"] = hit
                    _kept += 1
            for _pg in doc.get("pages") or []:
                for _a in (_pg.get("art") or []):
                    old = _art_by_file.get(_a.get("file"))
                    if old and old.get("sha256") and old["sha256"] == _sha_of(_a.get("file")):
                        _a["url"], _a["sha256"] = old["url"], old["sha256"]
                        _kept += 1
            if _kept:
                print(f"  cdn       {_kept} url(s) carried forward from the previous build")

    # Last, once questions carry their boxes and paragraphs their measured lines (unmeasured
    # books; both were no-ops when run with the other question passes).
    if not design_lib.is_measured(book_id):
        _mark_runin_from_pdf(doc)
        doc.setdefault("text_join", {})["equation_boxes_cleared"] = _clear_equation_overlaps(doc)
        doc["text_join"]["sections_titled"] = _title_untitled_sections(doc["tree"])
        doc["text_join"]["hard_breaks"] = _hard_breaks(
            doc["tree"], markers=(doc.get("book_id") or "").startswith("CHE"))
        doc["text_join"]["captions_in_art"] = _captions_in_drawn_art(doc["tree"])
        doc["text_join"]["maths_decor_dropped"] = _drop_maths_decor(doc)
        doc["text_join"]["part_copies_dropped"] = _drop_part_copies(doc["tree"])
        doc["text_join"]["lines_beside_displays"] = _lines_beside_displays(doc)
        doc["text_join"]["captions_painted"] = _caption_paint(doc, layout.get("source_pdf"))
    if getattr(design_lib.design_for(book_id), "title_lines_join", False):
        _order_figure_rows(doc["tree"])
        _order_label_rows(doc["tree"])
        # a question part the layer added that another part already holds: Q5.10's
        # `(i) [Cr(C2O4)3]` after A2's `(i) [Cr(C₂O₄)₃]³⁻` (CHE12L-ch05 p021; the parts are
        # gathered after the CHE12 block, so this runs here)
        # Only a part under the SAME label is a copy: the folded keys drop the brackets, so
        # `(i) Ferromagnetism` (`iferromagnetism`) sat inside `(iv) Antiferromagnetism`
        # (`ivantiferromagnetism`) and Q1.26's first part was deleted (CHE12O-ch01 p034).
        def _plab(t):
            m_ = re.match(r"\s*\(([a-z]{1,4})\)", t or "")
            return m_.group(1) if m_ else None
        for x in _walk_nodes(doc["tree"]):
            ps = x.get("parts") or []
            if len(ps) > 1:
                ks = [_key(p.get("body")) for p in ps]
                ls = [_plab(p.get("body")) for p in ps]
                x["parts"] = [p for i, p in enumerate(ps) if not (
                    len(ks[i]) >= 4 and any(j != i and len(ks[j]) > len(ks[i])
                                            and ls[j] == ls[i]
                                            and ks[i] in ks[j] for j in range(len(ps))))]
        # A PART THAT BELONGS TO THE QUESTION BEFORE: 13.7 sets its seven parts in two columns,
        # and the right column's layer lines (`(ii) Diazotisation`, `(iv) Coupling reaction`,
        # `(vi) Acetylation`) were also filed under 13.8, between its (iii) and (iv) (CHE12O-ch13
        # p021; CHE12L-ch09 Q9.8 has the same, 2026-11-18). A part leaves a question only when its
        # label occurs twice in that question AND the question just before holds it word for word.
        for x in _walk_nodes(doc["tree"]):
            kids = x.get("children") or []
            for qi in range(1, len(kids)):
                q, prev = kids[qi], kids[qi - 1]
                if (q.get("kind") != "question" or prev.get("kind") != "question"
                        or len(q.get("parts") or []) < 3 or not prev.get("parts")):
                    continue
                before = {_key(p.get("body")) for p in prev["parts"]}
                labs = [_plab(p.get("body")) for p in q["parts"]]
                keep = [p for p, lab in zip(q["parts"], labs)
                        if not (lab and labs.count(lab) > 1 and _key(p.get("body")) in before)]
                if keep and len(keep) < len(q["parts"]):
                    q["parts"] = keep

    if doc.get("lang") == "HI":
        doc.setdefault("text_join", {})["visarga_colons"] = _hi_visarga_colons(doc)
        doc["text_join"]["caption_breaks_joined"] = _hi_caption_lines(doc)
    with open(os.path.join(cdir, "chapter.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(cdir, "chapter.md"), "w", encoding="utf-8") as fh:
        fh.write(to_markdown(doc))
    return cdir, doc, n_figs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter")
    ap.add_argument("--no-agent-text", action="store_true")
    ap.add_argument("--lang", default=None, help="default: HI for a Hindi book (H), else EN")
    a = ap.parse_args()
    m = re.fullmatch(r"([A-Z]{3}\d{2}[LOH])-ch(\d+)", a.chapter)
    if not m:
        raise SystemExit("chapter must look like BIO11L-ch01")
    book, num = m.group(1), int(m.group(2))
    cdir, doc, n_figs = write_chapter(book, num, use_agent=not a.no_agent_text, lang=a.lang)
    n = [0]

    def count(x, _p):
        n[0] += 1
    _walk(doc["tree"], count)
    print(f"{a.chapter}: {n[0]} nodes, {len(doc['pages'])} pages, {n_figs} figures, "
          f"reprint={doc['reprint']}, title={doc['chapter']['title']!r}")
    print(f"   -> {os.path.relpath(cdir, ROOT)}")
    if doc["text_join"]:
        s = doc["text_join"]
        print(f"   agent text: {s['pages_with_agent']}/{s['pages']} pages, "
              f"{s['blocks_replaced']} blocks replaced, {s['blocks_kept_pdf']} kept from layer")


if __name__ == "__main__":
    main()
