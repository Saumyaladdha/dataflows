#!/usr/bin/env python3
"""Give every DRAWN chemical structure that the tree holds only as text its own picture.

    python code/structure_pictures.py CHE12L-ch06            # crops + chapter.json
    python code/structure_pictures.py CHE12L-ch06 --dry-run  # list what it would cut

WHY
---
A2 transcribes a drawn structure or reaction scheme -- bonds drawn as strokes, atoms set as
text -- as an equation (`latex` + `body` on a para node). The exact HTML shows it, but only
as part of the page's ground, so there was nothing to drag: the C-X bond of CHE12L ch06
p163 and the SN1 butan-2-ol scheme had no picture and no CDN link of their own (user,
2026-11-17: "I want it draggable with its individual CDNs, fix this type of errors
elsewhere also"). 188 such nodes in CHE12 ch01-ch10.

WHAT
----
A node gets a picture when it carries `latex`, is not already a figure / table / picture,
and its printed box is DRAWN (see `_bond_count`: outlined glyphs or bond strokes). The crop is the node's box grown over the
strokes and glyphs that touch it (a lobe or bond can stand past the text box), cut from the
watermark-stripped page at the figure DPI. The node keeps its text and gains:

    image_local -> image (CDN, by cdn_publish)   image_bbox (page fractions)
    drawn_structure: True

`render_print._pictures` lays a draggable overlay on it, `to_markdown` writes the image
after the text, and export_rows carries `image` into the rows.
"""

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DPI = 200
PAD_PT = 2.0
GROW_PT = 3.0          # a stroke or glyph this close to the region belongs to it
MAX_GROW_PT = 30.0     # never grow further than this past the node's own box
LABEL_GAP_PT = 10.0    # live-text labels in the node's box chain to the art across this gap;
                       # the prose column beside ch08 p238's scheme stands ~12pt off
BOND_MIN_PT = 2.5
ART_MIN = 3
SKIP_KINDS = {"figure", "table", "section", "chapter_title", "summary", "exercises", "box"}


def enabled(doc):
    """CHE12 for now: the book whose structures were found without pictures."""
    return str(doc.get("book_id") or "").startswith("CHE12")


def _walk(nodes):
    for n in nodes or []:
        yield n
        yield from _walk(n.get("children"))


def _small_drawings(page):
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.width > 200 or r.height > 200:
            continue                      # panels, frames, page rules
        out.append(d)
    return out


def _bond_count(drawings, B):
    """How much of the box is DRAWN: max(outlined glyphs, bond strokes).

    Two kinds of art, both printed as paths and not as text (measured on CHE12 ch01-ch10):
    * outlined glyphs -- filled paths with curves: ch06-ch10 set whole reaction schemes with
      their letters converted to outlines (178 nodes);
    * bond strokes -- stroked diagonal lines of 2.5pt or more: the C-X bond (ch06 p163),
      rings and branches between live-text atoms (15 nodes).
    A text formula has neither (a fraction bar is horizontal; the radical of `μ = √(n(n+2))`
    is two strokes, under the threshold of 3)."""
    outl = diag = 0
    for d in drawings:
        r = d["rect"]
        if not (r.x0 >= B[0] - 3 and r.x1 <= B[2] + 3 and r.y0 >= B[1] - 3 and r.y1 <= B[3] + 3):
            continue
        if d.get("type") == "f":
            if any(it[0] == "c" for it in d["items"]):
                outl += 1
            continue
        for it in d["items"]:
            if it[0] != "l":
                continue
            a, c = it[1], it[2]
            dx, dy = abs(a.x - c.x), abs(a.y - c.y)
            if dx > 0.8 and dy > 0.8 and math.hypot(dx, dy) >= BOND_MIN_PT:
                diag += 1
    k = max(outl, diag)
    return k if k >= ART_MIN else 0


def _grow(B, rects):
    """B grown over every rect within GROW_PT of it, repeatedly, capped at MAX_GROW_PT."""
    lim = (B[0] - MAX_GROW_PT, B[1] - MAX_GROW_PT, B[2] + MAX_GROW_PT, B[3] + MAX_GROW_PT)
    R = list(B)
    for _ in range(4):
        changed = False
        for r in rects:
            if (r[0] < R[2] + GROW_PT and r[2] > R[0] - GROW_PT
                    and r[1] < R[3] + GROW_PT and r[3] > R[1] - GROW_PT):
                if r[0] < lim[0] or r[1] < lim[1] or r[2] > lim[2] or r[3] > lim[3]:
                    continue
                nr = [min(R[0], r[0]), min(R[1], r[1]), max(R[2], r[2]), max(R[3], r[3])]
                if nr != R:
                    R, changed = nr, True
        if not changed:
            break
    return R


def _frac_inside(g, R):
    ix = max(0.0, min(R[2], g[2]) - max(R[0], g[0]))
    iy = max(0.0, min(R[3], g[3]) - max(R[1], g[1]))
    return ix * iy / max(1e-6, (g[2] - g[0]) * (g[3] - g[1]))


def _gap(g, R):
    dx = max(0.0, R[0] - g[2], g[0] - R[2])
    dy = max(0.0, R[1] - g[3], g[1] - R[3])
    return math.hypot(dx, dy)


def _same_line(g, t):
    ov = min(g[3], t[3]) - max(g[1], t[1])
    return ov >= 0.5 * min(g[3] - g[1], t[3] - t[1])


def _art_rects(drawings, pic_boxes):
    """Paths that can be part of a drawn structure: not a filled bar or tint box (a panel's
    colour strip), not inside a picture that already has its own crop (Fig. 6.2's balls
    beside ch06 p171's scheme were taken in)."""
    out = []
    for d in drawings:
        r = tuple(d["rect"])
        area = (r[2] - r[0]) * (r[3] - r[1])
        if d.get("type") == "f" and not any(it[0] == "c" for it in d["items"]) and area > 30:
            continue
        # a filled shape bigger than any glyph outline: a panel's rounded colour bar (the
        # yellow strip beside ch07 p218's mechanism box came in as `outlined glyphs`)
        if d.get("type") == "f" and area > 150:
            continue
        if any(r[0] >= p[0] - 1 and r[2] <= p[2] + 1 and r[1] >= p[1] - 1 and r[3] <= p[3] + 1
               for p in pic_boxes):
            continue
        out.append(r)
    return out


def _extent(B, rects, glyphs, W, H, foreign=()):
    """The crop: the DRAWN art the box holds, its live-text labels, a small margin.

    * Seeded by the paths touching the node's box and grown over paths only -- the box itself
      can run into the text column beside a scheme (CHE12L ch08 p238, p240 took in `The
      fav...`), and prose is text, never paths. Capped at 120pt past the box: a scheme can
      run well past its measured box (ch07 p208 was cut at `Ar/ROC`).
    * A live-text glyph (an atom label beside a drawn bond, `X` of the C-X bond, `Sodium
      phenoxide` under ch07 p205's rings) joins when it lies in the node's box AND within
      LABEL_GAP_PT of the art or of a glyph already taken.
    * The margin is trimmed back off any glyph it would cut into (the line above's
      descenders showed along ch06 p180's top edge)."""
    # a seed lies mostly IN the box: a panel's side stroke that only grazes it (ch06 p171, a
    # path from y385 to y571) pulled the crop down over the next paragraph and Fig. 6.2
    Bx = (B[0] - 2, B[1] - 2, B[2] + 2, B[3] + 2)
    seeds = [r for r in rects if _frac_inside((r[0], r[1], max(r[2], r[0] + 0.1),
                                               max(r[3], r[1] + 0.1)), Bx) >= 0.5]
    if not seeds:
        art = list(B)
    else:
        art = [min(r[0] for r in seeds), min(r[1] for r in seeds),
               max(r[2] for r in seeds), max(r[3] for r in seeds)]
        lim = (B[0] - 120, B[1] - 120, B[2] + 120, B[3] + 120)
        for _ in range(6):
            changed = False
            for r in rects:
                if (r[0] < art[2] + GROW_PT and r[2] > art[0] - GROW_PT
                        and r[1] < art[3] + GROW_PT and r[3] > art[1] - GROW_PT
                        and r[0] >= lim[0] and r[1] >= lim[1] and r[2] <= lim[2]
                        and r[3] <= lim[3]):
                    nr = [min(art[0], r[0]), min(art[1], r[1]),
                          max(art[2], r[2]), max(art[3], r[3])]
                    if nr != art:
                        art, changed = nr, True
            if not changed:
                break
    R = list(art)
    taken = []
    # a glyph inside ANOTHER text node's box is that node's prose, never this one's label
    pending = [g for g in glyphs if not any(_frac_inside(g, f) >= 0.5 for f in foreign)]
    for _ in range(40):
        more = False
        for g in list(pending):
            if _frac_inside(g, art) >= 0.5 or (
                    _frac_inside(g, B) >= 0.5 and (_gap(g, art) <= LABEL_GAP_PT or any(
                        _same_line(g, t) and _gap(g, t) <= LABEL_GAP_PT for t in taken))) or any(
                    # a glyph TOUCHING a taken label on its line, even just outside the box:
                    # the `(` of `(iii)` (ch07 p219)
                    _same_line(g, t) and _gap(g, t) <= 1.5 for t in taken):
                R = [min(R[0], g[0]), min(R[1], g[1]), max(R[2], g[2]), max(R[3], g[3])]
                taken.append(g)
                pending.remove(g)
                more = True
        if not more:
            break
    # a label glyph the edge would cut through (`(iii)` of ch07 p219, `(vii)` of ch06 p190)
    # is taken whole -- unless it is another node's prose
    for g in pending:
        if _frac_inside(g, R) >= 0.2:
            R = [min(R[0], g[0]), min(R[1], g[1]), max(R[2], g[2]), max(R[3], g[3])]
            taken.append(g)
    core = list(R)
    R = [max(0.0, R[0] - PAD_PT), max(0.0, R[1] - PAD_PT),
         min(W, R[2] + PAD_PT), min(H, R[3] + PAD_PT)]
    tk = set(taken)
    for g in glyphs:
        if g in tk or _frac_inside(g, R) <= 0:
            continue
        if g[3] <= core[1] + 0.5:
            R[1] = max(R[1], min(g[3], core[1]))
        elif g[1] >= core[3] - 0.5:
            R[3] = min(R[3], max(g[1], core[3]))
        elif g[2] <= core[0] + 0.5:
            R[0] = max(R[0], min(g[2], core[0]))
        elif g[0] >= core[2] - 0.5:
            R[2] = min(R[2], max(g[0], core[2]))
    return R


def _covered(pics, pf, B, W, H):
    for bb, _, _ in pics.get(pf, []):
        if (bb[0] * W <= B[0] + 3 and bb[2] * W >= B[2] - 3
                and bb[1] * H <= B[1] + 3 and bb[3] * H >= B[3] - 3):
            return True
    return False


def attach(doc, cdir, pdf=None, dry_run=False):
    """Cut and attach the pictures; return the list of (node id, file, bbox_pt)."""
    import fitz
    import render_print
    if not enabled(doc):
        return []
    pdf = pdf or render_print.open_pdf(doc)
    W, H = doc.get("sheet_pt") or doc["pages"][0]["sheet_pt"]
    pages = {p.get("page_file"): p for p in doc.get("pages") or []}
    pics = render_print._pictures(doc)
    cache, done, count = {}, [], {}
    os.makedirs(os.path.join(cdir, "figures"), exist_ok=True)
    # every TEXT node's printed box, by page: their glyphs are prose, not a structure's labels
    boxes_on = {}
    for m in _walk(doc.get("tree")):
        if m.get("kind") in ("figure", "table", "box", "summary", "exercises", "chapter_title"):
            continue
        for b in m.get("boxes") or []:
            mpf = b.get("page_file") or m.get("page_file")
            if b.get("bbox"):
                bb = b["bbox"]
                boxes_on.setdefault(mpf, []).append((m, (bb[0] * W, bb[1] * H, bb[2] * W, bb[3] * H)))
    for n in _walk(doc.get("tree")):
        if n.get("kind") in SKIP_KINDS or not n.get("latex"):
            continue
        if n.get("drawn_structure"):
            continue                                   # already attached (a re-run)
        best = None
        for b in n.get("boxes") or []:
            pf = b.get("page_file") or n.get("page_file")
            if pf not in pages or not b.get("bbox"):
                continue
            B = [b["bbox"][0] * W, b["bbox"][1] * H, b["bbox"][2] * W, b["bbox"][3] * H]
            if pf not in cache:
                page = pdf[render_print.page_index(pages[pf])]
                drs = _small_drawings(page)
                glyphs = [tuple(c[3]) for tr in page.get_texttrace() for c in tr["chars"]
                          if c[0] > 32]
                cache[pf] = (page, drs, glyphs)
            page, drs, glyphs = cache[pf]
            k = _bond_count(drs, B)
            if k and (best is None or k > best[0]):
                best = (k, pf, B)
        if not best:
            continue
        _, pf, B = best
        if _covered(pics, pf, B, W, H):
            continue
        page, drs, glyphs = cache[pf]
        pic_boxes = [(bb[0] * W, bb[1] * H, bb[2] * W, bb[3] * H) for bb, _, _ in pics.get(pf, [])]
        foreign = []
        for m, fb in boxes_on.get(pf, []):
            if m is n:
                continue
            if fb[0] <= B[0] + 1 and fb[1] <= B[1] + 1 and fb[2] >= B[2] - 1 and fb[3] >= B[3] - 1:
                continue                      # a container (an Example box around the scheme)
            foreign.append(fb)
        R = _extent(B, _art_rects(drs, pic_boxes), glyphs, W, H, foreign)
        printed = pages[pf].get("printed") or pf
        count[pf] = count.get(pf, 0) + 1
        rel = f"figures/p{int(printed):03d}_struct{count[pf]:02d}.png" if str(printed).isdigit() \
            else f"figures/p{pf}_struct{count[pf]:02d}.png"
        if not dry_run:
            pix = page.get_pixmap(dpi=DPI, clip=fitz.Rect(*R), alpha=False)
            pix.save(os.path.join(cdir, rel))
            n["image_local"] = rel
            n["image_bbox"] = [round(R[0] / W, 4), round(R[1] / H, 4),
                               round(R[2] / W, 4), round(R[3] / H, 4)]
            n["image_page_file"] = pf
            n["drawn_structure"] = True
        done.append((n.get("id"), rel, [round(v, 1) for v in R]))
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter_id")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    import cdn_publish
    cdir = cdn_publish.chapter_dir(a.chapter_id)
    path = os.path.join(cdir, "chapter.json")
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    done = attach(doc, cdir, dry_run=a.dry_run)
    if not a.dry_run and done:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
    print(f"{a.chapter_id}: {len(done)} structure picture(s)"
          + (" (dry run)" if a.dry_run else ""))
    for d in done:
        print("  ", d)


if __name__ == "__main__":
    main()
