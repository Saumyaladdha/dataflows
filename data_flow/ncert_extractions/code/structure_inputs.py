#!/usr/bin/env python3
"""A3 / A4 inputs built from the FINISHED chapter tree, so passages and subtopics address nodes
that exist.

    python code/structure_inputs.py BIO11L-ch01 a3      # writes steps/A3/work/<cid>-sNN.tree.input.json
    python code/structure_inputs.py BIO11L-ch01 a4      # after A3: steps/A4/work/<key>.tree.input.json

WHY THE OLD JOIN COULD NOT BE REPAIRED
----------------------------------------
`join_agent_structure.apply_agent_structure` read A3's block numbers as A2's `a2_block_n`. But
A3 numbers blocks WITHIN A SECTION, while `a2_block_n` restarts on every PAGE -- so "block 1"
collected the first block of every page. Measured on BIO11L ch01: passage P01 held `CHAPTER 1`,
the whole Ernst Mayr biography and paragraphs from four different pages (`pages: [4, 5, 8, 9]`),
and the join also ran before later passes renumbered the node ids, leaving 31 passage node ids
and 25 subtopic node ids pointing at nothing. The A3 inputs that defined the numbering were
not kept, so the old outputs cannot be re-read correctly.

So the inputs are built from chapter.json itself, AFTER every tree pass, and each numbered
block records a FINGERPRINT of the node it came from (kind + normalised text). The join matches
fingerprints, not ids, so a rebuild that renumbers paths cannot detach a passage again.

Sections are the tree's own: the unit pages, the chapter's opening (titles + the prose before
the first heading), then every heading node with the content directly under it.
"""

import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

RUN = "tree"
HEADING_KINDS = ("section", "summary", "exercises")

# HINDI (edition letter H). `norm` kept only a-z0-9, so a Devanagari paragraph normalised to ""
# and its fingerprint was the bare `para|`: 14 of BIO11H-ch15's 39 paragraphs (and two of its three
# chapter_title nodes) shared one fingerprint, and the join took "the next unused node" -- right
# only while A3 never interleaves blocks (2026-12-10). A string with Devanagari in it keeps its
# letters, signs and digits (U+0900-U+0963, U+0966-U+097F); the danda । ॥ (U+0964/5) is
# punctuation. Every string without Devanagari -- every L/O/Chemistry/Physics chapter -- takes the
# old expression unchanged, so their fingerprints are byte-identical.
_DEVA = re.compile("[ऀ-ॿ]")
_DEVA_NON_WORD = re.compile("[^a-z0-9ऀ-ॣ०-ॿ]+")
_DEVA_MARK = re.compile("[ऀ-ःऺ-ॏ॑-ॗॢॣ]")
_LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def norm(s):
    if _DEVA.search(s or ""):
        # NFC + no ZWJ/ZWNJ: the same printed word always normalises the same way
        s = unicodedata.normalize("NFC", s).replace("‌", "").replace("‍", "")
        return _DEVA_NON_WORD.sub(" ", s.lower()).strip()
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def is_hindi(doc):
    """The Hindi latest edition: book id ends in H (`BIO11H`)."""
    return (doc.get("book_id") or "")[-1:] == "H"


def a4_book(doc):
    """The book part of the A4 key (`<BOOK>-CH<NN>`). L and O share it on purpose -- one subtopic
    list spans both editions -- but `doc["book"]` is `BIO11` for BIO11H too, so the Hindi chapter
    read (and its A4 input overwrote) the ENGLISH list `BIO11-CH15`: BIO11H-ch15's first
    chapter.json carried BIO11L's 13 English subtopics (2026-12-10). The Hindi list is its own,
    in Hindi, keyed with the letter: `BIO11H-CH15`."""
    return doc["book_id"] if is_hindi(doc) else doc["book"]


def _preview(text, n=200):
    """The first `n` characters a passage shows A4. A Hindi cut never strands a vowel sign,
    virama or nukta from its letter (that would print a different word)."""
    cut = text[:n]
    if not _DEVA.search(cut):
        return cut
    while n < len(text) and (_DEVA_MARK.match(text[n]) or text[n - 1] == "्"):
        n += 1
    return text[:n]


def node_text(n):
    k = n.get("kind")
    if k in HEADING_KINDS:
        return " ".join(x for x in (n.get("number"), n.get("title") or n.get("body")) if x)
    if k in ("figure", "table"):
        return (n.get("caption") or "").strip()
    if k == "question":
        subs = " ".join(s.get("body") or "" for s in n.get("parts") or [])
        return f"{n.get('number')}. {n.get('body') or ''} {subs}".strip()
    return (n.get("body") or "").strip()


def fingerprint(n):
    return f"{n.get('kind')}|{norm(node_text(n))[:80]}"


def sections(doc):
    """[(heading_text, [nodes])] in reading order."""
    out = []
    unit = [n for n in doc["tree"] if n.get("belongs") == "unit"]
    if unit:
        out.append(("Unit pages", unit))
    opening, rest = [], []
    for n in doc["tree"]:
        if n.get("belongs") == "unit":
            continue
        if n.get("kind") in HEADING_KINDS:
            rest.append(n)
        elif rest:
            rest.append(n)
        else:
            opening.append(n)
    if opening:
        out.append(("Chapter opening", opening))

    def rec(n):
        own = [n] + [c for c in n.get("children") or [] if c.get("kind") not in HEADING_KINDS]
        out.append((node_text(n), own))
        for c in n.get("children") or []:
            if c.get("kind") in HEADING_KINDS:
                rec(c)
    for n in rest:
        if n.get("kind") in HEADING_KINDS:
            rec(n)
        else:
            out[-1][1].append(n)
    return out


def chapter_paths(cid):
    import cdn_publish
    cdir = cdn_publish.chapter_dir(cid)
    with open(os.path.join(cdir, "chapter.json"), encoding="utf-8") as fh:
        return cdir, json.load(fh)


def write_a3(cid):
    _, doc = chapter_paths(cid)
    work = os.path.join(ROOT, "steps", "A3", "work")
    os.makedirs(work, exist_ok=True)
    made = []
    for i, (head, nodes) in enumerate(sections(doc), 1):
        blocks = [{"n": k, "kind": n.get("kind"), "text": node_text(n)}
                  for k, n in enumerate(nodes, 1)]
        item = f"{cid}-s{i:02d}"
        path = os.path.join(work, f"{item}.{RUN}.input.json")
        rec = {"book_id": doc["book_id"], "chapter": doc["chapter"]["number"],
               "section_heading": head, "blocks": blocks,
               "_fingerprints": {str(k): fingerprint(n) for k, n in enumerate(nodes, 1)}}
        if is_hindi(doc):
            rec = {**rec, **A3_HINDI}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        made.append((item, path, os.path.join(ROOT, "steps", "A3", "out", f"{item}.{RUN}.json")))
    return made


def write_a4(cid):
    import join_agent_structure as jas
    _, doc = chapter_paths(cid)
    passages = jas.tree_passages(doc, cid, os.path.join(ROOT, "steps"))
    if not passages:
        raise SystemExit(f"{cid}: no A3 `{RUN}` outputs to build subtopics from")
    heads = []

    def rec(ns):
        for n in ns:
            if n.get("kind") in HEADING_KINDS:
                heads.append({"number": n.get("number"), "text": n.get("title") or n.get("body")})
            rec(n.get("children") or [])
    rec(doc["tree"])
    key = f"{a4_book(doc)}-CH{doc['chapter']['number']:02d}"
    work = os.path.join(ROOT, "steps", "A4", "work")
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, f"{key}.{RUN}.input.json")
    hindi = is_hindi(doc)
    out = {"chapter": key, "chapter_title": doc["chapter"]["title"], "headings": heads,
           "passages": [{"id": p["passage_id"], "kind": p["kinds"][0],
                         "text": _preview(p["text"]) if hindi else p["text"][:200]}
                        for p in passages]}
    if hindi:
        # the check needs every Latin-script word the chapter prints (`ABO`, `Rh`, `SAN`), not
        # only the 200-character previews, to tell a printed term from an English name
        words = set()
        for p in passages:
            words.update(w.lower() for w in _LATIN_WORD.findall(p["text"]))
        for h in heads:
            words.update(w.lower() for w in _LATIN_WORD.findall(h.get("text") or ""))
        out = {**out, **A4_HINDI, "_latin_words": sorted(words)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    return path, os.path.join(ROOT, "steps", "A4", "out", f"{key}.{RUN}.json")


# What a Hindi chapter's agents are told on top of their brief (the briefs are English-only and
# shared, so the Hindi rules ride in the input, which only H books get).
A3_HINDI = {
    "language": "hi",
    "language_note": ("The blocks are Hindi (Devanagari) as printed. A Hindi sentence ends with "
                      "। (or ? !). A paragraph block that ends without one of these usually "
                      "continues in the next block (a page or column break): keep the two in "
                      "one passage. Ignore the input keys `_fingerprints` and `language`."),
}
A4_HINDI = {
    "language": "hi",
    "language_note": ("This is the HINDI edition. Write every subtopic `name` in Hindi "
                      "(Devanagari), in the book's own printed words: a subtopic that is one "
                      "heading takes that heading's printed text from `headings` exactly; any "
                      "other name is built only from words printed in its passages. Never "
                      "translate from English and never write an English name; a Latin-script "
                      "term is allowed only as the book prints it (e.g. ABO, Rh). `from_heading` "
                      "is the heading's `number` (for an unnumbered heading, its printed text). "
                      "Ignore the input key `_latin_words`."),
}


if __name__ == "__main__":
    cid, step = sys.argv[1], sys.argv[2]
    if step == "a3":
        for item, i, o in write_a3(cid):
            print(f"{item} | a3-passage-splitter | {os.path.relpath(i, ROOT)} | {os.path.relpath(o, ROOT)}")
    else:
        i, o = write_a4(cid)
        print(f"a4-subtopic-writer | {os.path.relpath(i, ROOT)} | {os.path.relpath(o, ROOT)}")
