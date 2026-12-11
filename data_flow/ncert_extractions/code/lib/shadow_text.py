"""FAUX-BOLD COPIES IN THE TEXT LAYER (CHE12).

The Class 12 Chemistry book (Bullzip print of the PageMaker file, "Reprint 2026-27") sets every
script-face heading -- `Expressing / Concentration / of Solutions`, `Summary`, `Exercises`,
`Objectives`, `Unit` -- as FIVE copies of the same run, offset by 0.2-0.4pt (a faux-bold
stroke). The text layer therefore reads `ExpressingExpressingExpressing...` and every
consumer of the layer (the extractor, the join, the word check, the print renderer) saw each
heading five times (CHE12L-ch01 p002, 2026-11-12).

A copy is a run with the same text, font and size as one already kept on the page whose box is
within `TOL` points of it on all four sides. The copy kept is the CENTRE one (the median of
the cluster), so the text sits where the stroke's middle is. Used only by books whose design
sets `shadow_copies` -- no other book's output can move.
"""
TOL = 1.2
LINE_TOL = 3.2


def _near(a, b, tol=TOL):
    return all(abs(a[i] - b[i]) <= tol for i in range(4))


def _centre_pick(items, key_bbox):
    """Index (into items) of the copy whose box is the median of its cluster."""
    cx = sorted(items, key=lambda it: (key_bbox(it)[0] + key_bbox(it)[2]) / 2
                + (key_bbox(it)[1] + key_bbox(it)[3]) / 2)
    return cx[len(cx) // 2]


def clusters(items, key_text, key_bbox, min_copies=2, tol=TOL):
    """Group items that are copies of each other. Returns a list of lists (singletons kept)."""
    groups = []
    for it in items:
        t = key_text(it)
        if not t.strip():
            groups.append([it])
            continue
        for g in groups:
            if key_text(g[0]) == t and _near(key_bbox(g[0]), key_bbox(it), tol):
                g.append(it)
                break
        else:
            groups.append([it])
    return groups


def _line_key(line):
    sp = line.get("spans") or []
    return "".join(s.get("text", "") for s in sp) + "|" + "|".join(
        f"{s.get('font')}:{round(s.get('size', 0), 1)}" for s in sp)


def _absorb_partial_copies(raw, min_size=18.0, tol=LINE_TOL):
    """PARTIAL COPIES OF A DISPLAY TITLE (CHE12 ch07-ch10 openers). The title is set as many
    overlapping pieces -- `Alcohols`, `Alcohols, Phenols`, `Phenols`, `and Ether`, `ther`,
    `thers`; `Amines` + `mines` x4 -- in a dark and a white copy, so the layer read
    `Alcohols, Phenols and Etherthers`, `Aminesmines`. Among spans of one face set at
    `min_size` or more: a span whose text lies inside a longer overlapping span's text and box
    is dropped; two that overlap end-to-start on the same text (`and Ether` | `thers`) are
    joined. Modifies `raw` in place."""
    big = []
    for bi, b in enumerate(raw.get("blocks") or []):
        if b.get("type", 0) != 0:
            continue
        for li, l in enumerate(b.get("lines") or []):
            for si, sp in enumerate(l.get("spans") or []):
                if sp.get("size", 0) >= min_size and sp.get("text", "").strip():
                    big.append(sp)
    if len(big) < 2:
        return

    def same(a, b):
        # one colour at a time: the white copy of ch04's title sits in another block, and
        # matching across colours took `d`/`f` out of the dark one
        return (a.get("font") == b.get("font") and a.get("color") == b.get("color")
                and abs(a.get("size", 0) - b.get("size", 0)) < 1
                and min(a["bbox"][3], b["bbox"][3]) - max(a["bbox"][1], b["bbox"][1])
                > 0.5 * (a["bbox"][3] - a["bbox"][1]))
    gone = set()
    order = sorted(big, key=lambda s: -len(s["text"].strip()))
    for s in order:
        if id(s) in gone:
            continue
        st = s["text"].strip()
        for t in order:
            if t is s or id(t) in gone or not same(s, t):
                continue
            tt = t["text"].strip()
            if (len(tt) <= len(st) and tt in st and t["bbox"][0] >= s["bbox"][0] - tol
                    and t["bbox"][2] <= s["bbox"][2] + tol):
                gone.add(id(t))
    changed = True
    while changed:
        changed = False
        live = [s for s in big if id(s) not in gone]
        for s in live:
            for t in live:
                if t is s or id(t) in gone or id(s) in gone or not same(s, t):
                    continue
                st, tt = s["text"].rstrip(), t["text"].strip()
                if not (s["bbox"][0] < t["bbox"][0] < s["bbox"][2] < t["bbox"][2]):
                    continue
                k = next((k for k in range(min(len(st), len(tt)) - 1, 1, -1)
                          if st.endswith(tt[:k])), 0)
                if k:
                    s["text"] = st + tt[k:]
                    s["bbox"] = (s["bbox"][0], min(s["bbox"][1], t["bbox"][1]), t["bbox"][2],
                                 max(s["bbox"][3], t["bbox"][3]))
                    gone.add(id(t))
                    changed = True
    if not gone:
        return
    blocks = []
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            blocks.append(b)
            continue
        lines = []
        for l in b.get("lines") or []:
            kept = [sp for sp in l.get("spans") or [] if id(sp) not in gone]
            if any(sp.get("text", "").strip() for sp in kept):
                lines.append(dict(l, spans=kept, bbox=(
                    min(sp["bbox"][0] for sp in kept), min(sp["bbox"][1] for sp in kept),
                    max(sp["bbox"][2] for sp in kept), max(sp["bbox"][3] for sp in kept))))
        if lines:
            blocks.append(dict(b, lines=lines, bbox=(
                min(l["bbox"][0] for l in lines), min(l["bbox"][1] for l in lines),
                max(l["bbox"][2] for l in lines), max(l["bbox"][3] for l in lines))))
    raw["blocks"] = blocks


def split_script_spans(raw, fonts, gap=12.0):
    """A SCRIPT-FACE LABEL SHARING A LINE WITH BODY TEXT (CHE12). `7.2 Nomenclature` is set in
    the margin on the same baseline as `(a) Alcohols: The common name ...`, and Example 7.2's
    `Solution` on the row of its `(a) (b)` structure labels; PyMuPDF made each one line, so the
    heading became the paragraph's first words and the label a list item (CHE12L-ch07 p003,
    p009). Runs of `fonts` standing `gap` points or more apart from the other runs of their
    line move to a block of their own. Modifies and returns `raw`."""
    if not fonts:
        return raw
    out = []
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            out.append(b)
            continue
        keep_lines, script_lines = [], []
        for l in b.get("lines") or []:
            sp = [s for s in l.get("spans") or [] if s.get("text", "").strip()]
            is_s = [str(s.get("font", "")).split("+")[-1].startswith(fonts) for s in sp]
            if not sp or all(is_s) or not any(is_s):
                keep_lines.append(l)
                continue
            scr = [s for s, f in zip(sp, is_s) if f]
            oth = [s for s, f in zip(sp, is_s) if not f]
            sx0, sx1 = min(s["bbox"][0] for s in scr), max(s["bbox"][2] for s in scr)
            ox0, ox1 = min(s["bbox"][0] for s in oth), max(s["bbox"][2] for s in oth)
            if not (ox0 - sx1 >= gap or sx0 - ox1 >= gap):
                keep_lines.append(l)
                continue

            def mk(spans):
                return dict(l, spans=spans, bbox=(
                    min(s["bbox"][0] for s in spans), min(s["bbox"][1] for s in spans),
                    max(s["bbox"][2] for s in spans), max(s["bbox"][3] for s in spans)))
            keep_lines.append(mk(oth))
            script_lines.append(mk(scr))
        # ...or whole script lines in one block with body lines (`7.2 Nomenclature` x5 over
        # `(a) Alcohols: ...`, CHE12L-ch07 p003), standing apart from them across the page
        def all_script(l):
            sp = [s for s in l.get("spans") or [] if s.get("text", "").strip()]
            return bool(sp) and all(str(s.get("font", "")).split("+")[-1].startswith(fonts)
                                    for s in sp)
        scr_l = [l for l in keep_lines if all_script(l)]
        oth_l = [l for l in keep_lines if not all_script(l)]
        if scr_l and oth_l:
            sx0, sx1 = min(l["bbox"][0] for l in scr_l), max(l["bbox"][2] for l in scr_l)
            ox0, ox1 = min(l["bbox"][0] for l in oth_l), max(l["bbox"][2] for l in oth_l)
            if ox0 - sx1 >= gap or sx0 - ox1 >= gap:
                keep_lines, script_lines = oth_l, script_lines + scr_l
        if not script_lines:
            out.append(b)
            continue
        for ls in (keep_lines, script_lines):
            if ls:
                out.append(dict(b, lines=ls, bbox=(
                    min(x["bbox"][0] for x in ls), min(x["bbox"][1] for x in ls),
                    max(x["bbox"][2] for x in ls), max(x["bbox"][3] for x in ls))))
    raw["blocks"] = out
    return raw


def dedupe_dict(raw):
    """A `get_text("dict")` page with each faux-bold cluster of SPANS reduced to one copy.
    Modifies and returns `raw`; lines and blocks left empty are dropped.

    Per span, not per line: PyMuPDF files copies in mixed company -- the opener's fifth `Unit`
    shares a line with the 110pt `1` (`Unit1Unit`), and one of the title's two copies (white
    over dark) went into the Objectives block, which then typed as the chapter title
    (CHE12L-ch04 p001: `The d- and f- After studying this Unit...`). The copy kept is the one
    in the SMALLEST block, i.e. the one standing on its own.

    First a LINE pass with a wider reach (`LINE_TOL`): the title's white copy is set 1.5-3pt off
    the dark one and split into different spans (`The |d|- and |f|-` against `The |d- |and| f-`),
    so lines are matched on their text without spaces."""
    import re as _re
    # COPIES MERGED INTO ONE SPAN: the five faux-bold `of`s of `Importance and Applications of
    # Coordination Compounds` came as ONE span `ofofofofof`, 10pt wide -- one copy's width
    # (CHE12L-ch05 p019). A span that is one unit repeated, printed in far less width than
    # the repeats would take, is one copy.
    for b in raw.get("blocks") or []:
        for l in b.get("lines") or []:
            for sp in l.get("spans") or []:
                t = sp.get("text", "").strip()
                m = _re.fullmatch(r"(.{1,12}?)\1+", t)
                if not m:
                    continue
                unit = m.group(1)
                k = len(t) // len(unit)
                w = sp["bbox"][2] - sp["bbox"][0]
                if k >= 2 and w < 0.6 * k * len(unit) * 0.5 * max(sp.get("size", 10), 1):
                    sp["text"] = unit
    # ...and copies merged onto the END of a longer display span: CHE12O-ch16's title came as
    # ONE span `Chemistry ininininin` (the five `in`s set within 1pt of each other), so the
    # chapter was titled -- and its folder named -- `Chemistry ininininin Everyday Life`
    # (2026-11-18). In a display span (18pt+) a word that is one unit repeated three or more
    # times is one copy; no title word reads like that.
    for b in raw.get("blocks") or []:
        for l in b.get("lines") or []:
            for sp in l.get("spans") or []:
                if sp.get("size", 0) >= 18 and sp.get("text"):
                    sp["text"] = _re.sub(r"\b(\w{1,12}?)\1{2,}\b", r"\1", sp["text"])
    _absorb_partial_copies(raw)
    lines = []
    for bi, b in enumerate(raw.get("blocks") or []):
        if b.get("type", 0) != 0:
            continue
        bb = b.get("bbox") or (0, 0, 0, 0)
        area = max(bb[2] - bb[0], 0) * max(bb[3] - bb[1], 0)
        for li, l in enumerate(b.get("lines") or []):
            sp = [x for x in l.get("spans") or [] if x.get("text", "").strip()]
            if not sp:
                continue
            big = max(sp, key=lambda x: x.get("size", 0))
            k = (_re.sub(r"\s+", "", "".join(x["text"] for x in sp)) + "|" + str(big.get("font"))
                 + "|" + str(round(big.get("size", 0))))
            lines.append((bi, li, k, l["bbox"], area))
    ldrop = set()
    for g in clusters(lines, lambda x: x[2], lambda x: x[3], tol=LINE_TOL):
        if len(g) < 2:
            continue
        keep = min(g, key=lambda x: (x[4], x[0], x[1]))
        ldrop.update((x[0], x[1]) for x in g if x is not keep)
    if ldrop:
        for bi, b in enumerate(raw.get("blocks") or []):
            if b.get("type", 0) == 0 and b.get("lines"):
                b["lines"] = [l for li, l in enumerate(b["lines"]) if (bi, li) not in ldrop]
        raw["blocks"] = [b for b in raw.get("blocks") or [] if b.get("type", 0) != 0 or b.get("lines")]
        for b in raw["blocks"]:
            if b.get("type", 0) == 0:
                b["bbox"] = (min(l["bbox"][0] for l in b["lines"]), min(l["bbox"][1] for l in b["lines"]),
                             max(l["bbox"][2] for l in b["lines"]), max(l["bbox"][3] for l in b["lines"]))
    spans = []
    for bi, b in enumerate(raw.get("blocks") or []):
        if b.get("type", 0) != 0:
            continue
        bb = b.get("bbox") or (0, 0, 0, 0)
        area = max(bb[2] - bb[0], 0) * max(bb[3] - bb[1], 0)
        for li, l in enumerate(b.get("lines") or []):
            for si, sp in enumerate(l.get("spans") or []):
                spans.append((bi, li, si, sp, area))

    def key(x):
        sp = x[3]
        return f"{sp.get('text', '').strip()}|{sp.get('font')}|{round(sp.get('size', 0), 1)}"
    drop = set()
    for g in clusters(spans, key, lambda x: x[3]["bbox"]):
        if len(g) < 2:
            continue
        keep = min(g, key=lambda x: (x[4], x[0], x[1]))
        drop.update((x[0], x[1], x[2]) for x in g if x is not keep)
    if not drop:
        return raw
    blocks = []
    for bi, b in enumerate(raw.get("blocks") or []):
        if b.get("type", 0) != 0:
            blocks.append(b)
            continue
        lines = []
        for li, l in enumerate(b.get("lines") or []):
            kept = [sp for si, sp in enumerate(l.get("spans") or []) if (bi, li, si) not in drop]
            if not any(sp.get("text", "").strip() for sp in kept):
                continue
            lines.append(dict(l, spans=kept, bbox=(
                min(sp["bbox"][0] for sp in kept), min(sp["bbox"][1] for sp in kept),
                max(sp["bbox"][2] for sp in kept), max(sp["bbox"][3] for sp in kept))))
        if not lines:
            continue
        b = dict(b, lines=lines)
        b["bbox"] = (min(l["bbox"][0] for l in lines), min(l["bbox"][1] for l in lines),
                     max(l["bbox"][2] for l in lines), max(l["bbox"][3] for l in lines))
        blocks.append(b)
    raw["blocks"] = blocks
    return raw


def dedupe_words(words):
    """`get_text("words")` tuples with faux-bold copies reduced to the centre copy."""
    out = []
    for g in clusters(list(words), lambda w: w[4], lambda w: w[:4]):
        out.append(g[0] if len(g) == 1 else _centre_pick(g, lambda w: w[:4]))
    out.sort(key=lambda w: (w[5], w[6], w[7]) if len(w) > 7 else (w[1], w[0]))
    return out


def split_copies(chars, font, size, seen, tol=TOL):
    """Split one run's glyphs [(ch, x, y, bbox)] into (kept, copies): a glyph is a copy when a
    glyph already kept on the page (in `seen`, updated here) has the same character, font and
    size with its origin within `tol` points. Letters of real text advance by more than that."""
    kept, copies = [], []
    k = (str(font), round(float(size or 0), 1))
    last_copy = False
    for g in chars:
        ch, x, y = g[0], g[1], g[2]
        if not ch.strip():
            # a space goes with the glyph before it
            (copies if last_copy else kept).append(g)
            continue
        cell = (k, ch, int(x // 2), int(y // 2))
        dup = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (ox, oy) in seen.get((k, ch, cell[2] + dx, cell[3] + dy), ()):
                    if abs(ox - x) <= tol and abs(oy - y) <= tol:
                        dup = True
                        break
                if dup:
                    break
            if dup:
                break
        last_copy = dup
        if dup:
            copies.append(g)
        else:
            kept.append(g)
            seen.setdefault(cell, []).append((x, y))
    return kept, copies


def shadow_runs(traces):
    """Indices of `get_texttrace()` runs that are faux-bold copies (all but each cluster's
    centre). A run's key is its decoded text, font and size; its box is `bbox`."""
    def text(i):
        tr = traces[i]
        return "".join(chr(c[0]) for c in tr.get("chars") or () if c[0] > 0) + "|" + \
            f"{tr.get('font')}:{round(tr.get('size', 0), 1)}"
    idx = list(range(len(traces)))
    out = set()
    for g in clusters(idx, text, lambda i: traces[i]["bbox"]):
        if len(g) < 2:
            continue
        keep = _centre_pick(g, lambda i: traces[i]["bbox"])
        out.update(i for i in g if i != keep)
    return out


def text_of_dict(raw):
    """Plain text of a deduped dict page, line by line (stands in for `page.get_text()`)."""
    out = []
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            continue
        for l in b.get("lines") or []:
            out.append("".join(s.get("text", "") for s in l.get("spans") or []))
        out.append("")
    return "\n".join(out)


def enabled(book_id):
    """Whether this book's design sets `shadow_copies`."""
    try:
        import book_design
        return bool(getattr(book_design.design_for(book_id), "shadow_copies", False))
    except Exception:
        return False


def unit_badge(raw, min_size=60.0):
    """CHE12's opener badge, `Unit` over a 110pt drop number, as ONE line `Unit N` in its own
    block. PyMuPDF filed the number with whatever lay near it -- the `Unit` copies, or the title
    (`2 Electrochemistry`, CHE12L-ch02 p001, typed a running head) -- and as a bare number it was
    read as the page's FOLIO, so every opener came out as page 1-4. Modifies and returns `raw`."""
    import re as _re
    nums, units = [], []
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            continue
        for l in b.get("lines") or []:
            for sp in l.get("spans") or []:
                t = sp.get("text", "").strip()
                if _re.fullmatch(r"\d{1,2}", t) and sp.get("size", 0) >= min_size:
                    nums.append(sp)
    if not nums:
        return raw
    num = nums[0]
    nb = num["bbox"]
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            continue
        for l in b.get("lines") or []:
            for sp in l.get("spans") or []:
                bb = sp["bbox"]
                if (sp.get("text", "").strip().lower() == "unit" and bb[0] < nb[2] and bb[2] > nb[0]
                        and bb[1] < nb[3] and bb[3] > nb[1]):
                    units.append(sp)
    take = {id(num)} | {id(u) for u in units[:1]} | {id(n) for n in nums}
    blocks = []
    for b in raw.get("blocks") or []:
        if b.get("type", 0) != 0:
            blocks.append(b)
            continue
        lines = []
        for l in b.get("lines") or []:
            kept = [sp for sp in l.get("spans") or [] if id(sp) not in take]
            if any(sp.get("text", "").strip() for sp in kept):
                lines.append(dict(l, spans=kept, bbox=(
                    min(sp["bbox"][0] for sp in kept), min(sp["bbox"][1] for sp in kept),
                    max(sp["bbox"][2] for sp in kept), max(sp["bbox"][3] for sp in kept))))
        if lines:
            b = dict(b, lines=lines, bbox=(
                min(l["bbox"][0] for l in lines), min(l["bbox"][1] for l in lines),
                max(l["bbox"][2] for l in lines), max(l["bbox"][3] for l in lines)))
            blocks.append(b)
    spans = ([dict(units[0], text="Unit ")] if units else [dict(num, text="Unit ")]) + [num]
    bb = (min(s["bbox"][0] for s in spans), min(s["bbox"][1] for s in spans),
          max(s["bbox"][2] for s in spans), max(s["bbox"][3] for s in spans))
    line = {"spans": spans, "bbox": bb, "wmode": 0, "dir": (1.0, 0.0)}
    blocks.append({"type": 0, "number": len(blocks), "bbox": bb, "lines": [line]})
    raw["blocks"] = blocks
    return raw
