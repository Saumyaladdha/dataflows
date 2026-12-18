"""Check a chapter's exact render against its book, line by line, from the two PDFs' text.

The owner reviewed every page by eye and sent each fault back as a screenshot pair: a line that
ends on a different word than the book's ("words breaking", "alignment"), type printed smaller or
larger than the book's ("font size"), the wrong ink ("color"), words the book prints and the page
lost (a table's header, `i.e.`), scraps the page prints and the book does not (a stray `•`), and
lines drawn over each other. Every one of those can be read off the text layers: the book PDF
and the render printed by headless Chrome share the page size and coordinates, so each book line
is compared with the render's text at the same place.

    python code/audit_render.py PHY11O-ch02 [PHY11O-ch03 ...]   -> qa/audit/<cid>.json + a table

Findings, per page:
  line_end   a book line whose first or last word differs from the render's at that place
  missing    a book line with no render text at its place, or book words the page never prints
  size       the render's type at a book line differs from the book's by more than 12%
  color      the render's ink at a book line is another colour (blue for black, ...)
  extra      words or marks the render prints that the book's page does not
  overlap    render lines drawn over each other (`compare_render.collision_pairs`)
"""
import collections
import json
import os
import hindi_re as re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_render  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WORD = re.compile(r"[A-Za-z]{2,}|\d+")


def _ink(c):
    """A colour class: the book's near-blacks are one ink."""
    r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
    if max(r, g, b) < 80:
        return "black"
    if b > 150 and r < 120:
        return "blue"
    if r > 150 and g < 120 and b < 120:
        return "red"
    if min(r, g, b) > 200:
        return "white"
    return f"#{c:06x}"


def _lines(page, top, foot):
    """The page's text lines: text, box, words (x-ordered), main size and ink (by characters)."""
    out = []
    for bl in page.get_text("dict")["blocks"]:
        for ln in bl.get("lines") or []:
            spans = [s for s in ln["spans"] if s["text"].strip()]
            if not spans:
                continue
            bb = ln["bbox"]
            if bb[3] < top or bb[1] > foot:
                continue
            text = " ".join(s["text"].strip() for s in spans)
            sizes, inks = collections.Counter(), collections.Counter()
            for s in spans:
                n = len(re.sub(r"\W", "", s["text"]))
                if n:
                    sizes[round(s["size"], 1)] += n
                    inks[_ink(s["color"])] += n
            out.append({"text": text, "bbox": list(bb), "words": _WORD.findall(text),
                        "size": sizes.most_common(1)[0][0] if sizes else None,
                        "ink": inks.most_common(1)[0][0] if inks else None})
    return out


def _rows(lines):
    """Pieces of one printed row joined: a superscript (`10^-14 m`) or a formula cuts a PDF
    line in two, and its pieces compared alone end on the wrong words."""
    out = []
    for ln in sorted(lines, key=lambda l: (round((l["bbox"][1] + l["bbox"][3]) / 2), l["bbox"][0])):
        lb = ln["bbox"]

        # (same row: the boxes share half the smaller's height -- a raised `-14` still does;
        # and close across, or a short label before its text: `2.1` / `Fill in the blanks`)
        def _joins(o):
            ob = o["bbox"]
            v = min(ob[3], lb[3]) - max(ob[1], lb[1])
            gap = lb[0] - ob[2]
            return (v >= 0.5 * min(ob[3] - ob[1], lb[3] - lb[1])
                    and (-2 <= gap <= 14 or (-2 <= gap <= 40 and len(o["text"]) <= 6)))
        host = next((o for o in out if _joins(o)), None)
        if host is None:
            out.append(dict(ln, _sizes=collections.Counter({ln["size"]: len(ln["text"])}),
                            _inks=collections.Counter({ln["ink"]: len(ln["text"])})))
            continue
        host["text"] += " " + ln["text"]
        host["words"] = host["words"] + ln["words"]
        host["bbox"] = [host["bbox"][0], min(host["bbox"][1], ln["bbox"][1]),
                        ln["bbox"][2], max(host["bbox"][3], ln["bbox"][3])]
        host["_sizes"][ln["size"]] += len(ln["text"])
        host["_inks"][ln["ink"]] += len(ln["text"])
    for o in out:
        o["size"] = o.pop("_sizes").most_common(1)[0][0]
        o["ink"] = o.pop("_inks").most_common(1)[0][0]
    return out


def _under(bb, boxes):
    return any(min(bb[2], q[2]) - max(bb[0], q[0]) > 0.5 * (bb[2] - bb[0])
               and min(bb[3], q[3]) - max(bb[1], q[1]) > 0.5 * (bb[3] - bb[1]) for q in boxes)


def _at(rlines, bb, tol=4.0):
    """The render's lines at a book line's place: centred within `tol` pt, overlapping across."""
    cy = (bb[1] + bb[3]) / 2
    hits = []
    for r in rlines:
        rb = r["bbox"]
        if abs((rb[1] + rb[3]) / 2 - cy) > tol:
            continue
        ov = min(rb[2], bb[2]) - max(rb[0], bb[0])
        if ov > 0.3 * min(rb[2] - rb[0], bb[2] - bb[0]):
            hits.append(r)
    return sorted(hits, key=lambda r: r["bbox"][0])


def audit_page(bp, rp):
    H = bp.rect.height
    top, foot = 0.085 * H, 0.955 * H          # running head and folio left out
    # what the render shows as a PICTURE (a table or box kept as the book's crop) is the book's
    # own print: its words are not text on the render's page and are not looked for
    pics = [i["bbox"] for i in rp.get_image_info() if (i["bbox"][2] - i["bbox"][0]) > 20]
    blines = [b for b in _rows(_lines(bp, top, foot)) if not _under(b["bbox"], pics)]
    rlines = _rows(_lines(rp, top, foot))
    f = collections.defaultdict(list)
    for b in blines:
        alpha = [w for w in b["words"] if re.alpha(w) and len(w) >= 3]
        # prose lines only: a formula's line is set by KaTeX in other glyphs
        if len(alpha) < 3 or len(alpha) < 0.6 * len(b["words"]):
            continue
        hits = _at(rlines, b["bbox"])
        rw = [w for r in hits for w in r["words"]]
        if not rw:
            f["missing"].append({"book": b["text"], "y": round(b["bbox"][1])})
            continue
        bw = b["words"]
        # (the LAST word: a line that starts differently ends the line above differently too,
        # and a row's first piece -- `(10`, a question's number -- is often set apart)
        if bw[-1].lower() != rw[-1].lower():
            f["line_end"].append({"book": b["text"], "render": " | ".join(r["text"] for r in hits),
                                  "y": round(b["bbox"][1])})
        rs = collections.Counter()
        ri = collections.Counter()
        for r in hits:
            if r["size"]:
                rs[r["size"]] += len(r["text"])
                ri[r["ink"]] += len(r["text"])
        if b["size"] and rs:
            s = rs.most_common(1)[0][0]
            if not 0.88 <= s / b["size"] <= 1.12:
                f["size"].append({"book": b["text"], "book_pt": b["size"], "render_pt": s,
                                  "y": round(b["bbox"][1])})
        if b["ink"] and ri:
            k = ri.most_common(1)[0][0]
            if k != b["ink"]:
                f["color"].append({"book": b["text"], "book_ink": b["ink"], "render_ink": k,
                                   "y": round(b["bbox"][1])})
    # words, as a bag: what the book prints and the page never does, and the other way
    def bag(lines):
        return collections.Counter(w.lower() for ln in lines for w in ln["words"]
                                   if re.alpha(w) and len(w) >= 3)
    bb_, rb_ = bag(blines), bag(rlines)
    # (a word split in one text layer and whole in the other -- a drop cap `C|hapter`, a
    # hyphenated `num-|ber` -- is the same word: a piece inside a word of the other side counts)
    def _rest(a, b):
        left = a - b
        pool = " ".join(b.keys())
        return sorted(w for w in left.elements() if w not in pool)
    lost = _rest(bb_, rb_)
    if lost:
        f["missing_words"] = lost
    more = _rest(rb_, bb_)
    marks = [ln["text"] for ln in rlines if re.fullmatch(r"[\s•●▪◦·]+", ln["text"])]
    if more or marks:
        f["extra"] = more + marks
    pairs = compare_render.collision_pairs(rp)
    if pairs:
        f["overlap"] = [[p[0]["text"], p[1]["text"]] for p in pairs]
    return dict(f)


def audit(cid, render_pdf=None):
    import fitz
    import cdn_publish
    cdir = cdn_publish.chapter_dir(cid)
    with open(os.path.join(cdir, "chapter.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    src = (doc.get("source_pdf") or "").replace("\\", "/")
    pdf = src if os.path.isabs(src) else os.path.join(ROOT, *src.split("/"))
    if not render_pdf:
        render_pdf = os.path.join(tempfile.mkdtemp(prefix="aud_"), "render.pdf")
        compare_render.print_html(os.path.join(cdir, "chapter-exact.html"), render_pdf)
    book, render = fitz.open(pdf), fitz.open(render_pdf)
    pages = {}
    for i in range(min(len(book), len(render))):
        res = audit_page(book[i], render[i])
        if res:
            pages[f"p{i + 1:02d}"] = res
    out = {"chapter_id": cid, "pages": len(render), "book_pages": len(book),
           "counts": dict(collections.Counter(k for v in pages.values() for k, items in v.items()
                                              for _ in items)),
           "by_page": pages}
    od = os.path.join(ROOT, "qa", "audit")
    os.makedirs(od, exist_ok=True)
    with open(os.path.join(od, f"{cid}.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    return out


KINDS = ("line_end", "missing", "missing_words", "size", "color", "extra", "overlap")


def main():
    cids = sys.argv[1:]
    print(f"{'chapter':<13}" + "".join(f"{k:>14}" for k in KINDS))
    for cid in cids:
        r = audit(cid)
        print(f"{cid:<13}" + "".join(f"{r['counts'].get(k, 0):>14}" for k in KINDS))


if __name__ == "__main__":
    main()
