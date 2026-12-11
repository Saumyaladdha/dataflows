#!/usr/bin/env python3
"""Leftover pieces of a block the agent already read, dropped from chapter.json.

    python code/text_layer_residue.py <chapter_dir> [...]            # dry run: list what goes
    python code/text_layer_residue.py --apply <chapter_dir> [...]    # write chapter.json

User, 2026-11-20: "ensure that our mds and jsons correctly reflects our html". The exact HTML
draws each page from the print, so a Problem box shows once. The JSON could carry it twice: the
agent's reading of the box (source page_image) and, beside it, pieces the text-layer join left
over from the same lines (source text_layer) -- "+ + CH CH3 2 andCH3 is the least stable
cation.", "3 2 as the (CH3)3C", "CH CH" under CHE11O-ch12 Problem 12.19. Those pieces repeat
words the neighbouring agent block already holds; read as their own paragraphs they are junk in
the JSON and the MD that the HTML never shows.

A text_layer node is residue when, on the same page and within a few nodes of it in reading
order, an agent-read node (any other source) holds at least RESIDUE_SHARE of its words (a
multiset count: case-folded, sub/superscript digits folded) -- and it is no longer than that
node. build_chapter_json.write_chapter calls drop_residue() on every build.

NO-LOSS GUARD (2026-11-20): a match on words alone dropped real text once -- CHE11L-ch09 p029's
"nitronium ion," is its own piece of the sentence "the electrophile, nitronium ion, N⁺O₂ is
produced by ...", and the same two words stood in a scheme label nearby. So a piece goes only
when, with it gone, the page's JSON still holds every word of it at least as often as the print's
text layer does (the HTML is set from that print). Without the PDF nothing is dropped.
"""

import collections
import json
import os
import re
import sys

RESIDUE_SHARE = 0.85
SHORT_SHARE = 0.6            # a piece of <= SHORT words: "+ C H2 (d) CH3"
SHORT = 6
NEAR = 6                       # nodes before/after in reading order
FOLD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉⁻₋⁺", "01234567890123456789--+")
# HINDI BOOKS (BIO11H): a Devanagari word -- letters and signs U+0900-0963, U+0971-097F (the
# danda, digits and abbreviation sign are not letters). Never occurs in a Latin chapter.
DEV = "\u0900-\u0963\u0971-\u097F"
_DEV_WORD = re.compile(f"[{DEV}]+")


def _lettered(w):
    """A real word for the guards: three or more Latin letters, or a Devanagari word."""
    return (w.isalpha() and len(w) >= 3) or bool(_DEV_WORD.fullmatch(w))


def toks(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t or "")
    # the radical dot of Ċl -- but a Devanagari virama / nukta is part of its word
    t = "".join(ch for ch in t if not unicodedata.combining(ch) or "\u0900" <= ch <= "\u097F")
    # the text layer of some NCERT fonts reads Cl as "C1" ("C.H2C1 + C1– C1", CHE11L-ch09 p009)
    t = re.sub(r"C\.?1(?![0-9])", "Cl", t)
    t = t.translate(FOLD).lower()
    return re.findall(f"[a-z]+|[{DEV}]+|\\d+", t)


def _text(n):
    return " ".join(str(n.get(k) or "") for k in ("number", "title", "body", "latex", "caption"))


def _cells(n):
    grid = n.get("table_grid") or {}
    rows = grid.get("cells") if isinstance(grid, dict) else None
    return " ".join(str(c.get("text") if isinstance(c, dict) else c or "")
                    for row in rows or [] for c in row or [])


def _flat(nodes, out, parent=None):
    for n in nodes:
        out.append((n, parent))
        _flat(n.get("children") or [], out, n)
    return out


def find_residue(doc):
    """[(node, parent, owner, share)] of the text_layer pieces another node already holds."""
    flat = _flat(doc.get("tree") or [], [])
    found = []
    for i, (n, parent) in enumerate(flat):
        if n.get("source") != "text_layer" or n.get("kind") not in ("para", "box", "equation", "eq"):
            continue
        text = _text(n).strip()
        mine = collections.Counter(toks(text))
        # a stray script ("+ to") may be one word; anything else needs two
        if sum(mine.values()) < (1 if re.match(r"^[+−–-]", text) else 2):
            continue
        # a row of printed labels under structures ("(A) (B) (C)") is the figure's, kept
        if re.fullmatch(f"(\\(\\s*[A-Za-z0-9ivx{DEV}]+\\s*\\)\\s*)+", text):
            continue
        need = SHORT_SHARE if sum(mine.values()) <= SHORT else RESIDUE_SHARE
        best = None
        for j in range(max(0, i - NEAR), min(len(flat), i + NEAR + 1)):
            o, _p = flat[j]
            # the owner is an agent-read node -- or a table the structures were already set in
            # (CHE11O-ch13 p020: Table 13.x's rows repeated as "12345HC C–CH –CH –CH≡ Pent–1-yne")
            if j == i or o.get("page_file") != n.get("page_file") or \
                    (o.get("source") == "text_layer" and o.get("kind") != "table"):
                continue
            theirs = collections.Counter(toks(_text(o)) + toks(_cells(o)))
            if sum(theirs.values()) < sum(mine.values()):
                continue
            # ...from a table, only when EVERY word of the piece is in it ("Solution" before a
            # table's header row is the book's own word, kept)
            if o.get("kind") == "table" and any(w not in theirs for w in mine if _lettered(w)):
                continue
            share = sum((mine & theirs).values()) / sum(mine.values())
            # ...or a table row spelled again with its subscripts and locants lost: the same
            # letters in the same order ("12345HC C–CH –CH –CH≡ Pent–1-yne" is row I,
            # "HC (1)≡C (2)–C (3)H₂–C (4)H₂–C (5)H₃ | Pent–1-yne", CHE11O-ch13 p020)
            if o.get("kind") == "table" and share < need:
                lt = re.sub(f"[^A-Za-z{DEV}]", "", text)
                if len(lt) >= 8 and lt in re.sub(f"[^A-Za-z{DEV}]", "", _text(o) + " " + _cells(o)):
                    share = 1.0
            if share >= need and (best is None or share > best[1]):
                best = (o, share)
        if best:
            found.append((n, parent, best[0], round(best[1], 2)))
    return found


def find_page_prefix(doc):
    """[(node, owner, cut)]: a text_layer node running over a page turn whose first-page part
    the preceding agent node already holds (CHE11O-ch12 p016/017: "+ H3 may be considered as
    being derived ... orbitals" repeats the paragraph above; "with 1s orbital ..." on p017 is
    the real continuation). `cut` is where the second page's text starts."""
    flat = _flat(doc.get("tree") or [], [])
    out = []
    for i, (n, _parent) in enumerate(flat):
        cr = n.get("char_ranges") or []
        if n.get("source") != "text_layer" or len(cr) < 2 or not n.get("body"):
            continue
        first = cr[0]
        part = n["body"][first.get("from", 0):first.get("to", 0)]
        mine = collections.Counter(toks(part))
        if sum(mine.values()) < 4:
            continue
        for j in range(max(0, i - NEAR), i):
            o = flat[j][0]
            if o.get("source") == "text_layer" or o.get("page_file") != first.get("page_file"):
                continue
            theirs = collections.Counter(toks(_text(o)))
            if sum((mine & theirs).values()) / sum(mine.values()) >= RESIDUE_SHARE:
                out.append((n, o, cr[1].get("from", first.get("to", 0))))
                break
    return out


def _trim(n, cut):
    """Node n from character `cut` on: its body, marks, sentences, page ranges, boxes, geometry.
    Its fingerprint before the trim is kept as `fingerprint_was`: the A3 passages were cut from
    the untrimmed tree, and join_agent_structure.tree_passages matches on either (peer review
    2026-11-20: CHE11O-ch12 p017 'with 1s orbital ...' had fallen out of every passage)."""
    import chapter_tree as ct
    try:
        import structure_inputs as si
        n.setdefault("fingerprint_was", si.fingerprint(n))
    except Exception:                                                      # noqa: BLE001
        pass
    body = n["body"]
    lead = len(body[cut:]) - len(body[cut:].lstrip())
    cut += lead
    n["body"] = body[cut:]
    marks = []
    for m in n.get("marks") or []:
        a, b = m.get("from", 0) - cut, m.get("to", 0) - cut
        if b <= 0:
            continue
        marks.append(dict(m, **{"from": max(a, 0), "to": b}))
    n["marks"] = marks
    if "body_md" in n:
        n["body_md"] = ct.to_body_md(n["body"], marks)
    sents = []
    for s_ in n.get("sentences") or []:
        a, b = s_.get("from", 0) - cut, s_.get("to", 0) - cut
        if b <= 0:
            continue
        sents.append(dict(s_, **{"from": max(a, 0), "to": b, "n": len(sents) + 1}))
    if "sentences" in n:
        n["sentences"] = sents
    rest = n["char_ranges"][1:]
    n["char_ranges"] = [dict(r, **{"from": r.get("from", 0) - cut + lead if False else max(r.get("from", 0) - cut, 0),
                                   "to": r.get("to", 0) - cut}) for r in rest]
    for key in ("boxes", "frag_line_geom", "pages", "page_files"):
        if isinstance(n.get(key), list) and len(n[key]) > 1:
            n[key] = n[key][1:]
    if rest:
        n["page_file"] = rest[0].get("page_file", n.get("page_file"))


def _print_counts(doc):
    """{page_file: Counter of the words the print's text layer has on that page} or None."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lib  # noqa: F401 -- Hindi books: Walkman-Chanakya text layers read as Unicode
        import render_print
        pdf = render_print.open_pdf(doc)
    except Exception:                                                      # noqa: BLE001
        return None
    out = {}
    # HINDI BOOKS (2026-12-10, BIO11H-ch19 p248): a figure node never carries its labels (they are
    # in the picture), yet the print's layer counts them, so a duplicate paragraph sharing a word
    # with a label ("हार्मोन") was KEPT as "would lose printed words". For a non-EN book, words
    # inside a figure's image box are not counted. English keeps the whole-page count unchanged.
    figs = collections.defaultdict(list)
    if (doc.get("lang") or "EN") != "EN":
        for n, _p in _flat(doc.get("tree") or [], []):
            if n.get("kind") == "figure" and n.get("image_bbox") and n.get("page_file"):
                figs[n["page_file"]].append(n["image_bbox"])

    def page(pf):
        if pf not in out:
            try:
                pg = pdf[int(pf) - 1]
                if figs.get(pf):
                    W, H = pg.rect.width, pg.rect.height
                    boxes = [(b[0] * W, b[1] * H, b[2] * W, b[3] * H) for b in figs[pf]]
                    words = [w[4] for w in pg.get_text("words")
                             if not any(x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1
                                        for x0, y0, x1, y1 in boxes)]
                    out[pf] = collections.Counter(toks(" ".join(words)))
                else:
                    out[pf] = collections.Counter(toks(pg.get_text("text")))
            except Exception:                                              # noqa: BLE001
                out[pf] = None
        return out[pf]
    return page


_VOCAB = None


def _word(w):
    """A printed word the guard protects: letters only, three or more (a lone "a" or "ch" is an
    option label or a formula fragment, counted unreliably on both sides) -- and a word the
    agent's own reading of the chapter uses. The text layer the guard counts against is where the
    garble comes from: "andCH3", "CHCH2" are its fusions, in no agent text (CHE11O-ch12 12.19).
    A Devanagari word (Hindi books) counts whatever its length (`_lettered`)."""
    if re.fullmatch(r"[ch]+|cooh|coo|cho", w):
        return False          # a formula fragment ("CHCH2" of CH3CH=CHC+H2), not a word
    return _lettered(w) and (_VOCAB is None or w in _VOCAB)


def _set_vocab(doc):
    global _VOCAB
    v = set()
    for n, _p in _flat(doc.get("tree") or [], []):
        if n.get("source") != "text_layer":
            v.update(toks(_text(n)))
            for key in ("parts", "items"):
                for it in n.get(key) or []:
                    v.update(toks(it.get("body") or "" if isinstance(it, dict) else str(it)))
    _VOCAB = v


def _json_counts(doc):
    """{page_file: Counter of every word the JSON holds there} -- question parts and list items
    included (an exercise's options live there)."""
    c = collections.defaultdict(collections.Counter)
    for n, _p in _flat(doc.get("tree") or [], []):
        words = toks(_text(n)) + toks(_cells(n))
        for key in ("parts", "items"):
            for it in n.get(key) or []:
                words += toks(it.get("body") or it.get("text") or "" if isinstance(it, dict) else str(it))
        c[n.get("page_file")].update(words)
        # HINDI BOOKS: a paragraph that runs over a page turn sits on its first page only, so the
        # next page's print looked short of its words (BIO11H-ch19 p248). Count it on every page
        # it spans. English keeps the first-page count unchanged.
        if (doc.get("lang") or "EN") != "EN":
            for pf in n.get("page_files") or []:
                if pf != n.get("page_file"):
                    c[pf].update(words)
    return c


def no_loss(found, doc):
    """The residue whose removal leaves every word of it on its page at least as often as the
    print has it (see NO-LOSS GUARD)."""
    _set_vocab(doc)
    printed = _print_counts(doc)
    if printed is None:
        return []
    have = _json_counts(doc)
    keep = []
    for item in found:
        n = item[0]
        pf = n.get("page_file")
        pc = printed(pf)
        if pc is None:
            continue
        mine = collections.Counter(toks(_text(n)))
        left = have[pf] - mine
        # words only: a bare number in a formula is a subscript or a locant ("CH2C12" is
        # the text layer's CH2Cl2), not a printed word the page would lose
        if all(left[w] >= pc[w] for w in mine if _word(w)):
            keep.append(item)
            have[pf] = left
    return keep


def find_part_repeats(doc):
    """[(question, part)]: a question's `parts` entry that its own body already holds -- the
    text layer's copy of an option the agent read into the stem (CHE11O-ch12 12.13: body "(a)
    CH₃COOH + HO⁻ → CH₃COO⁻ + H₂O", part "(a) CH COOH3 + HO– → CH COO3 − + H O2")."""
    out = []
    for n, _p in _flat(doc.get("tree") or [], []):
        if not n.get("parts") or not n.get("body"):
            continue
        body = collections.Counter(toks(n["body"]))
        for part in n["parts"]:
            if not isinstance(part, dict):
                continue
            mine = collections.Counter(toks(part.get("body") or ""))
            if sum(mine.values()) >= 3 and sum((mine & body).values()) / sum(mine.values()) >= RESIDUE_SHARE:
                out.append((n, part))
    return out


def drop_residue(doc):
    """Remove the residue nodes from the tree (and trim the page-turn repeats); returns how
    many nodes went or were trimmed."""
    trimmed = []
    _set_vocab(doc)
    printed = _print_counts(doc)
    have = _json_counts(doc)
    for n, o, cut in find_page_prefix(doc):
        pf = (n.get("char_ranges") or [{}])[0].get("page_file")
        pc = printed(pf) if printed else None
        part = collections.Counter(toks(n["body"][:cut]))
        if pc is None or not all((have[pf] - part)[w] >= pc[w] for w in part if _word(w)):
            continue
        have[pf] = have[pf] - part
        _trim(n, cut)
        trimmed.append(n)
    parts_gone = 0
    for q, part in find_part_repeats(doc):
        pf = q.get("page_file")
        pc = printed(pf) if printed else None
        mine = collections.Counter(toks(part.get("body") or ""))
        if pc is None or not all((have[pf] - mine)[w] >= pc[w] for w in mine if _word(w)):
            continue
        have[pf] = have[pf] - mine
        q["parts"] = [x for x in q["parts"] if x is not part]
        parts_gone += 1
    dropped = no_loss(find_residue(doc), doc)
    gone = {id(n) for n, _p, _o, _s in dropped}
    # HINDI: THE OWNER TAKES THE PIECE'S PLACE ON THE PAGE. BIO11H-ch19 p010's paragraph runs
    # above and below Figure 19.5(अ); A2 read it as one block, the layer's lower half (y 662-708pt)
    # was dropped here as its duplicate, and the surviving node kept only the upper half's box --
    # the JSON said the paragraph ended at 0.46 of the page while its text prints down to 0.90.
    # A dropped Devanagari piece's boxes that the owner's boxes do not already cover are added
    # to the owner. Latin pieces are dropped as before.
    for n, _p, o, _s in dropped:
        if not re.search(f"[{DEV}]", _text(n)) or o.get("kind") not in ("para", "box"):
            continue
        have_b = [b for b in (o.get("boxes") or []) if b.get("bbox")]
        for b in n.get("boxes") or []:
            bb = b.get("bbox")
            if not bb or not have_b:
                continue
            cy = (bb[1] + bb[3]) / 2
            if any(h.get("page_file") == b.get("page_file") and h["bbox"][1] <= cy <= h["bbox"][3]
                   and h["bbox"][0] < bb[2] and bb[0] < h["bbox"][2] for h in have_b):
                continue
            # in reading order: after the owner's last box on that page above it
            at = len(o["boxes"])
            for k, h in enumerate(o["boxes"]):
                if h.get("page_file") == b.get("page_file") and h.get("bbox") and h["bbox"][1] < bb[1]:
                    at = k + 1
            o["boxes"].insert(at, dict(b))
            have_b.append(b)

    def prune(nodes):
        keep = []
        for n in nodes:
            if id(n) in gone:
                continue
            if n.get("children"):
                n["children"] = prune(n["children"])
            keep.append(n)
        return keep
    doc["tree"] = prune(doc.get("tree") or [])
    return len(gone) + len(trimmed) + parts_gone


def main(argv):
    apply = "--apply" in argv
    for cdir in [a for a in argv if a != "--apply"]:
        path = os.path.join(cdir, "chapter.json")
        doc = json.load(open(path, encoding="utf-8"))
        cand = find_residue(doc)
        found = no_loss(cand, doc)
        held = [c for c in cand if c not in found]
        trims = find_page_prefix(doc)
        for q, part in find_part_repeats(doc):
            print(f"   part repeat in {q.get('number') or q.get('id')}: {(part.get('body') or '')[:80]!r}")
        for n, _p, _o, share in held:
            print(f"   KEPT (would lose printed words) p{n.get('page_file')} {_text(n).strip()[:80]!r}")
        print(f"== {os.path.basename(cdir)}: {len(found)} residue node(s), {len(trims)} page-turn repeat(s)")
        for n, o, cut in trims:
            print(f"   trim p{n.get('page_file')} at {cut}: drops {n['body'][:cut].strip()[:80]!r}")
        for n, _p, o, share in found:
            print(f"   p{n.get('page_file')} {n.get('kind')} {share:.2f}  {_text(n).strip()[:90]!r}")
            print(f"        held by {o.get('kind')} ({o.get('source')}): {_text(o).strip()[:90]!r}")
        if apply and (found or trims or find_part_repeats(doc)):
            n = drop_residue(doc)
            doc.setdefault("text_join", {})["text_layer_residue_dropped"] = n
            # a published chapter's passages / subtopics still name the removed nodes (a build
            # runs this before the structure join): repair them (peer review, 2026-11-20)
            import fix_structure_refs
            fix_structure_refs.repair(doc)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=1, ensure_ascii=False)
            print(f"   dropped {n}")


if __name__ == "__main__":
    main(sys.argv[1:])
