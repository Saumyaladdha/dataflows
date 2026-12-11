#!/usr/bin/env python3
"""Crop every real figure out of a chapter PDF, into that chapter's own figures/ folder.

    python code/cut_figures.py BIO11L-ch03 --layout <layout.json> --out <chapter>/figures

Figures are the `figure` elements the extractor left after it removed the page ground, the
watermark, the header art and the QR code (see `book_design.is_watermark` and friends for the
measurement behind each). This script only cuts what that pass kept.

WHY THE CROP IS GROWN BEYOND THE MEASURED BOX
---------------------------------------------
The measured box is the ink, and NCERT's figures carry leader lines and labels that sit a few
points outside the artwork's own bounding box. Cutting exactly on the measured box shaves the
labels off -- `Daughter colony`, `Holdfast` and `Air bladder` on BIO11L ch3 p003 all end outside
it. The box is therefore grown by a small pad and clamped to the page.

WHY EACH FIGURE IS NAMED FOR ITS PAGE AND POSITION
---------------------------------------------------
`p003_fig01.png` says which printed page it came from and which figure on it, so a crop can be
checked against the book without opening the layout JSON. The printed FOLIO is used, not the
PDF's page index, because the folio is what the book itself prints and what an evidence
citation quotes.
"""

import argparse
import hashlib
import json
import os
import re
import sys

import pymupdf

PAD_PT = 4.0
DPI = 200


# The header artwork and the QR code are CUT, not redrawn.
#
# An earlier version of the renderer rebuilt the Class 11 chapter-opening page as a four-stop
# CSS gradient sampled off the scan. That is a guess at a photograph: the real opener is a
# single full-bleed IMAGE (block 0,0 -> 612,340.9 on BIO11L ch3 p001) carrying a gradient, its
# own soft edge, and the paper texture under it. Approximating it produced a cover that was
# visibly "a different green" from the book, which is exactly the kind of difference nobody can
# fix by nudging a hex value -- the shape of the fade is wrong, not the colour.
#
# Cutting the artwork out of the page instead makes the header EXACTLY right for every book,
# both classes and both editions, with no per-book colour tuning at all. The watermark and the
# page ground stay excluded -- they are furniture we deliberately do not draw.
# `ornament`: the narrow strip beside a Class 12 summary / exercises (`join_agent_text`).
CUT_FURNITURE = {"header art": "header", "qr code": "qr", "ornament": "ornament"}

# THE PAGE GROUND IS ART WHEN IT CARRIES SOMETHING. Most pages have a full-page ground image
# that draws nothing visible -- measured on BIO11L ch01, every page carries one solid 2480x3508
# grey mask -- and those stay excluded. But the unit opener's ground IS its artwork: the green
# diagonal panel and the seahorse are one full-page image (p001, xref 66), so excluding every
# ground left that page bare white. A ground is cut only when the extracted image is not
# uniform, only by xref (never by rendering the region, which would bake the page's text into
# it), and only on a page with a text layer -- on a scan the ground IS the page, words and all.
GROUND_MIN_STDDEV = 4.0


def _hindi_table_rect(p, box, pw, ph):
    """A HINDI TABLE IS CUT ON ITS PRINTED GROUND, under its caption. Returns (x0, y0, x1, y1)
    in points, or None to leave the usual padded cut.

    BIO11H-ch15 Table 15.1 (p195): the table element runs from its `तालिका 15.1 ...` caption
    line down to its last row of text, so the padded text box put the caption in the crop and cut
    off the peach ground's left, right and bottom edges (rows 73-387pt across, ground 58-395pt
    and down to 640pt). The crop is the rows plus the drawn ground (tint and rules) that they lie
    on, with half the outline's stroke width, and starts under the caption line. Only a table
    whose lines are set in a Chanakya font (the Hindi books) is looked at, so every English,
    Chemistry and Physics crop is cut exactly as before."""
    lines = [(ln["bbox"], "".join(s["text"] for s in ln["spans"]).strip(), ln["spans"])
             for b in p.get_text("dict")["blocks"] for ln in b.get("lines", [])]
    inside = [(bb, t, sp) for bb, t, sp in lines
              if t and box[0] - 1 <= (bb[0] + bb[2]) / 2 <= box[2] + 1
              and box[1] - 1 <= (bb[1] + bb[3]) / 2 <= box[3] + 1]
    if not any("Chanakya" in (s.get("font") or "") for _, _, sp in inside for s in sp):
        return None
    caps = [bb for bb, t, _ in inside if re.match(r"^\s*तालिका\s*\d", t)]
    cap_bottom = max((bb[3] for bb in caps), default=None)
    rows = [bb for bb, t, _ in inside if cap_bottom is None or (bb[1] + bb[3]) / 2 > cap_bottom]
    if not rows:
        return None
    rb = [min(b[0] for b in rows), min(b[1] for b in rows),
          max(b[2] for b in rows), max(b[3] for b in rows)]
    import book_design
    from extract_page_layout import visible_drawings
    grown = list(rb)
    for d in visible_drawings(p):
        r = d["rect"]
        if d.get("coarse") or r.width >= 0.9 * pw or r.height >= 0.9 * ph \
                or book_design.is_watermark((r.x0 / pw, r.y0 / ph, r.x1 / pw, r.y1 / ph)):
            continue
        # the rows' own ground: it overlaps them and reaches no more than a margin past them,
        # and never up over the caption line
        if min(r.x1, rb[2]) - max(r.x0, rb[0]) <= 0 or min(r.y1, rb[3]) - max(r.y0, rb[1]) <= 0:
            continue
        if r.x0 < rb[0] - 24 or r.x1 > rb[2] + 24 or r.y0 < rb[1] - 24 or r.y1 > rb[3] + 24:
            continue
        if cap_bottom is not None and r.y0 < cap_bottom - 1:
            continue
        hw = (d.get("width") or 0.0) / 2 if d.get("color") else 0.0
        grown = [min(grown[0], r.x0 - hw), min(grown[1], r.y0 - hw),
                 max(grown[2], r.x1 + hw), max(grown[3], r.y1 + hw)]
    if grown == rb:
        return None                     # no drawn ground: the padded cut stands
    x0, y0, x1, y1 = grown[0] - 0.5, grown[1] - 0.5, grown[2] + 0.5, grown[3] + 0.5
    if cap_bottom is not None:
        y0 = max(y0, cap_bottom + 0.5)
    return x0, y0, x1, y1


def _is_blank(path):
    """True when an image is one flat tone -- a mask or a plain sheet, nothing to draw."""
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((256, 256))
        return max(ImageStat.Stat(im).stddev) < GROUND_MIN_STDDEV


def _is_page_raster(path, rect, prose):
    """True when a page-sized picture is a RASTER OF THE PAGE ITSELF, text included.

    The Class 11 Physics PDF (Bullzip print of the PageMaker file) places a 2480x3508 picture of
    the whole printed page -- every line of prose in it -- under the live text on every page.
    Its box (x 0.04-0.96) is too narrow for a page ground, so it was cut as `header art` and
    drawn under the text: every line of PHY11L-ch01 printed twice, slightly out of register.
    Biology's page pictures hold only the page's decoration. So a picture is a page raster when
    it is INKED where the text layer's prose lines are: sampled at each prose line's box, most
    lines are darker than the picture's own paper."""
    if not prose or not rect:
        return False
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        im = im.convert("L")
        w, h = im.size
        rx0, ry0, rx1, ry1 = rect
        if rx1 <= rx0 or ry1 <= ry0:
            return False
        sx, sy = w / (rx1 - rx0), h / (ry1 - ry0)
        paper = max(ImageStat.Stat(im.resize((64, 64))).extrema[0][1], 1)
        inked = 0
        sample = prose[:: max(1, len(prose) // 40)]
        for x0, y0, x1, y1 in sample:
            box = (int((x0 - rx0) * sx), int((y0 - ry0) * sy), int((x1 - rx0) * sx), int((y1 - ry0) * sy))
            if box[0] < 0 or box[1] < 0 or box[2] > w or box[3] > h or box[2] <= box[0] or box[3] <= box[1]:
                continue
            if ImageStat.Stat(im.crop(box)).mean[0] < paper * 0.85:
                inked += 1
        return inked >= 0.6 * len(sample)


def _extract_embedded(doc, page, el, out_path, tol=3.0):
    """Write the page's own embedded image for this element, or return False.

    Matched by placement: the element's bbox is where the image is drawn on the page, so the
    xref whose draw rectangle matches that bbox is the image to pull. Returns False when no
    single image accounts for the box -- a composed figure, or a vector band with no image at
    all -- and the caller falls back to rendering the region.
    """
    try:
        x0, y0, x1, y1 = el["bbox_pt"]
        pr = page.rect
        for info in page.get_images(full=True):
            xref = info[0]
            for r in page.get_image_rects(xref):
                # COMPARE AGAINST THE RECT CLIPPED TO THE PAGE. `get_text("dict")` clips an
                # image block to the sheet, `get_image_rects` does not: the Class 11 opener's
                # panel is placed at y -19.1 and reported as y 0 by the block list, a 19pt
                # disagreement that no sane tolerance bridges. Matching the raw rects therefore
                # never fired, every header silently fell back to a rendered crop, and the
                # rendered crop carried the chapter title as baked-in pixels -- which is why
                # the title appeared twice, once as an image and once as live text.
                c = (max(r.x0, pr.x0), max(r.y0, pr.y0), min(r.x1, pr.x1), min(r.y1, pr.y1))
                if (abs(c[0] - x0) <= tol and abs(c[1] - y0) <= tol
                        and abs(c[2] - x1) <= tol and abs(c[3] - y1) <= tol):
                    pix = pymupdf.Pixmap(doc, xref)
                    if pix.colorspace and pix.colorspace.n > 3:      # CMYK -> RGB
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    pix.save(out_path)
                    # The UNCLIPPED draw rectangle, truthy: where the image really sits, which
                    # for a bleed image is partly off the sheet.
                    return (r.x0, r.y0, r.x1, r.y1)
    except Exception:
        return False
    return False


def cut(pdf_path, layout, out_dir, dpi=DPI):
    os.makedirs(out_dir, exist_ok=True)
    doc = pymupdf.open(pdf_path)
    import book_design
    new_rules = bool(layout.get("book_id")) and not book_design.is_measured(layout["book_id"])
    # CHE11 (design `caption_label_set`): A CROP EDGE NEVER SLICES A LINE OF TEXT. A2S's boxes
    # are drawn by eye and stop inside a line: CHE11L-ch09 p026's orbital figure carried the top
    # half of `The unhybridised p orbital of carbon atoms` (body text), p025's portrait the top of
    # `FRIEDRICH` (its name, set below it), ch08 p003/p020/p021 slivers of the prose above.
    try:
        slice_guard = bool(getattr(book_design.design_for(layout.get("book_id") or ""),
                                   "caption_label_set", False))
    except (KeyError, ValueError):
        slice_guard = False
    import pdf_watermark
    pdf_watermark.strip(doc)                  # crops never carry `© NCERT not to be republished`
    from lib import page_turn
    turns = page_turn.turned_pages(page_turn.resolve(pdf_path))
    written = []
    for pi, page in enumerate(layout["pages"]):
        turn = turns.get(pi + 1, 0)
        # A table is cropped exactly like a figure -- see `_mark_tables` for why a ruled
        # grid is reproduced as an image rather than re-typeset from a text layer that
        # carries no columns.
        figs = [e for e in page["elements_in_reading_order"]
                if e["role"] in ("figure", "table")]
        furn = [e for e in page["elements_in_reading_order"]
                if e["role"] == "page_furniture" and e.get("furniture") in CUT_FURNITURE]
        grounds = [e for e in page["elements_in_reading_order"]
                   if e["role"] == "page_furniture" and e.get("furniture") == "page ground"
                   and page.get("has_text_layer")]
        if not figs and not furn and not grounds:
            continue
        p = doc[pi]
        pw, ph = p.rect.width, p.rect.height
        folio = page.get("printed_page_number")
        stem = f"p{folio:03d}" if isinstance(folio, int) else f"i{pi + 1:03d}"

        # The page's PROSE lines: a crop is a render of a page region, so a pad that reaches into
        # the text column bakes slivers of its last letters into the picture. Figure 2.4's crop
        # (BIO11L ch02 p015) began 0.2pt left of the justified right edge of the prose beside it
        # and carried a column of half-letters down its left side.
        _all_lines = [(ln["bbox"], "".join(s["text"] for s in ln["spans"]).strip())
                      for b in p.get_text("dict")["blocks"] for ln in b.get("lines", [])]
        prose = [bb for bb, t in _all_lines if len(t) > 12]
        # every printed word line, short ones too (`FRIEDRICH`), for the slice guard
        words_t = [(bb, t) for bb, t in _all_lines if len(re.sub(r"\W", "", t)) >= 2]
        words = [bb for bb, t in words_t]
        # A2's captions on this page: a line A2 reads as a caption is not the drawing's label
        a2_caps = set()
        if slice_guard and layout.get("book_id") and layout.get("chapter_num"):
            try:
                import join_agent_text
                _ap = join_agent_text.best_a2_path(
                    f"{layout['book_id']}-ch{int(layout['chapter_num']):02d}", pi + 1,
                    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "steps"))
                if _ap:
                    for _b in (join_agent_text.load_a2(_ap) or {}).get("blocks") or []:
                        if (_b.get("kind") or "") in ("figure_caption", "caption"):
                            a2_caps.add(re.sub(r"[^a-z0-9]", "", (_b.get("text") or "").lower()))
            except (OSError, ValueError, TypeError):
                pass
        kept_labels = []

        def _own_label(bb, t, own):
            """A short line under/over the drawing, within its width, that neither the page's
            text nor A2's captions hold, is the drawing's own label (ch06 p033's `Acid strength
            increases` under its arrow): the edge takes it in rather than cutting it off."""
            sq = re.sub(r"[^a-z0-9]", "", (t or "").lower())
            # the same LINE printed elsewhere, outside every figure: a phrase inside a sentence
            # (`... the acid strength increases. For example,`) does not make it prose
            def _in_any_fig(b):
                cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                return any(f["bbox_pt"][0] - 4 <= cx <= f["bbox_pt"][2] + 4
                           and f["bbox_pt"][1] - 4 <= cy <= f["bbox_pt"][3] + 4
                           for f in figs if f.get("bbox_pt"))
            elsewhere = any(_sqz(t2) == sq for b2, t2 in _all_lines
                            if tuple(b2) != tuple(bb) and not _in_any_fig(b2))
            # ...nor is a line that ends (or opens) a paragraph standing on it: `the reaction
            # (Fig. 6.7) :` (ch06 p015) is the last line of the prose over the figure
            cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            in_prose = any(
                e.get("bbox_pt") and e["bbox_pt"][0] - 2 <= cx <= e["bbox_pt"][2] + 2
                and e["bbox_pt"][1] - 2 <= cy <= e["bbox_pt"][3] + 2
                and sq in _sqz(e.get("text")) and len(_sqz(e.get("text"))) > len(sq) + 8
                for e in page["elements_in_reading_order"]
                if e.get("role") not in ("figure", "table", "page_furniture"))
            elsewhere = elsewhere or in_prose
            return (len(t.split()) <= 5 and bb[0] >= own[0] - 6 and bb[2] <= own[2] + 6
                    and len(sq) >= 3 and not elsewhere
                    and not any(sq in c for c in a2_caps))

        def _clear_of_prose(rect, own, guard=False):
            """Shrink `rect` off every prose line whose centre lies outside `own`."""
            x0, y0, x1, y1 = rect
            if guard:
                # a line straddling the top or bottom edge with its centre outside the box
                for (lx0, ly0, lx1, ly1), t in words_t:
                    if lx1 <= x0 or lx0 >= x1:
                        continue
                    cy = (ly0 + ly1) / 2
                    if ly0 < own[3] < ly1 and cy > own[3]:
                        if _own_label((lx0, ly0, lx1, ly1), t, own):
                            y1 = max(y1, min(ly1 + 0.5, own[3] + 20))
                            kept_labels.append((lx0, ly0, lx1, ly1))
                        else:
                            y1 = min(y1, ly0 - 0.5)
                    elif ly0 < own[1] < ly1 and cy < own[1]:
                        if _own_label((lx0, ly0, lx1, ly1), t, own):
                            y0 = min(y0, max(ly0 - 0.5, own[1] - 20))
                            kept_labels.append((lx0, ly0, lx1, ly1))
                        else:
                            y0 = max(y0, ly1 + 0.5)
            # CHE11: a SHORT line poking into the pad is cut off too (`butane are:`, 11
            # characters, ch08 p003 -- under the 12-character prose limit)
            for lx0, ly0, lx1, ly1 in (words if guard else prose):
                if (lx0, ly0, lx1, ly1) in kept_labels:
                    continue                      # the drawing's own label, taken in above
                cx, cy = (lx0 + lx1) / 2, (ly0 + ly1) / 2
                if own[0] <= cx <= own[2] and own[1] <= cy <= own[3]:
                    # ...unless it is a line of prose the figure's box was grown over: it runs
                    # out past the drawing's side and lies along its top or bottom edge. PHY12L
                    # ch01 p043's Fig. 1.31 crop carried 1.17's last line and 1.18's first, drawn
                    # over the live text. Unmeasured books only.
                    band = 0.15 * (own[3] - own[1])
                    if ((new_rules or guard) and (lx0 < own[0] - 8 or lx1 > own[2] + 8)
                            and (cy < own[1] + band or cy > own[3] - band)):
                        if cy < (own[1] + own[3]) / 2:
                            y0 = max(y0, ly1 + 0.5)
                        else:
                            y1 = min(y1, ly0 - 0.5)
                    continue                      # the figure's own label or caption line
                if lx1 <= x0 or lx0 >= x1 or ly1 <= y0 or ly0 >= y1:
                    continue
                # a SHORT line beside the box is the drawing's own label more often than not: ch04
                # p005's `O:` of [O N O]⁻ stood right of A2S's narrow box, and the right edge cut
                # the ion in half. Only a prose line moves a side edge.
                if guard and (lx1 <= own[0] + 1 or lx0 >= own[2] - 1) and \
                        (lx0, ly0, lx1, ly1) not in prose:
                    continue
                # move the edge the line pokes through, choosing the side it sits on
                if lx1 <= own[0] + 1:
                    x0 = max(x0, lx1 + 0.5)
                elif lx0 >= own[2] - 1:
                    x1 = min(x1, lx0 - 0.5)
                elif ly1 <= own[1] + 1:
                    y0 = max(y0, ly1 + 0.5)
                elif ly0 >= own[3] - 1:
                    y1 = min(y1, ly0 - 0.5)
            if guard:
                # ...BUT NEVER INSIDE THE FIGURE'S OWN DRAWING. ch08 p020's `I` and `II` are
                # vector strokes down to y 695.4, under a prose line whose box starts at 694:
                # the cut at 693.5 took their feet off. The edge goes back out to the strokes
                # that start inside the box, never past the pad it began with.
                oh = own[3] - own[1]
                # A MARGIN BAR IS NOT THE FIGURE'S. The exercises' green bar (an image 16pt wide
                # down the column edge, ch09 p032 / ch08 p038) lay inside A2S's box for the
                # exercise structures and printed as a stripe down the crop's side. A narrow item
                # running well past the box, at its side, moves that edge clear.
                for rx0, ry0, rx1, ry1 in _drawing_boxes() + _image_boxes():
                    # ...beside the box: it runs ALONG it (ch04 p005's [O N O]⁻ lost its right
                    # end to a stroke elsewhere in the column when this was not asked)
                    if (rx1 - rx0 < 25 and ry1 - ry0 > 1.5 * oh and (ry0 < own[1] - 4 or ry1 > own[3] + 4)
                            and ry0 < own[3] and ry1 > own[1]
                            and min(ry1, own[3]) - max(ry0, own[1]) > 0.5 * oh
                            and rx1 > x0 and rx0 < x1):
                        if (rx0 + rx1) / 2 < own[0] + 30:
                            x0 = max(x0, rx1 + 0.5)
                        elif (rx0 + rx1) / 2 > own[2] - 30:
                            x1 = min(x1, rx0 - 0.5)
                # at most 3pt: the strokes' feet, not a stroke reaching up past the prose line
                # the edge was moved off (ch07 p004's Fig 7.1 took `Reaction (7.15) may be
                # rewritten as :` back in when the edge followed a tall stroke to the pad)
                y0c, y1c = y0, y1
                for rx0, ry0, rx1, ry1 in _drawing_boxes():
                    if rx1 <= own[0] or rx0 >= own[2] or ry1 - ry0 > 1.5 * oh:
                        continue
                    if own[1] - 1 <= ry0 < own[3] and ry1 > y1:
                        y1 = min(ry1 + 0.4, rect[3], y1c + 3.0)
                    if own[1] < ry1 <= own[3] + 1 and ry0 < y0:
                        y0 = max(ry0 - 0.4, rect[1], y0c - 3.0)
            return x0, y0, x1, y1

        _dcache = []

        def _drawing_boxes():
            """The page's vector strokes and fills, page-size art and tints left out."""
            if not _dcache:
                _dcache.append([(d["rect"].x0, d["rect"].y0, d["rect"].x1, d["rect"].y1)
                                for d in p.get_drawings()
                                if d["rect"].width < 0.6 * pw and d["rect"].height < 0.6 * ph])
            return _dcache[0]

        _icache = []

        def _image_boxes():
            """The page's placed images, page-size grounds left out."""
            if not _icache:
                _icache.append([tuple(i["bbox"]) for i in p.get_image_info()
                                if (i["bbox"][2] - i["bbox"][0]) < 0.6 * pw])
            return _icache[0]

        # The CAPTION TINTS: the filled box a caption is set on. A figure's pad stops at its
        # edge -- Figures 6.2, 6.6, 6.10 and 6.11 (BIO12L ch06) are printed 2-3pt above their
        # tinted caption, and the pad baked a peach strip into the foot of each crop, drawn as
        # a stray rule above the live caption's own tint.
        caps = [e["bbox_pt"] for e in page["elements_in_reading_order"]
                if e["role"] == "figure_caption" and e.get("bbox_pt")]
        tints = []
        if caps:
            from extract_page_layout import visible_drawings
            for d in visible_drawings(p):
                r = d["rect"]
                if d.get("fill") and not d.get("coarse") and r.width < 0.95 * pw and any(
                        r.x0 <= c[0] + 2 and r.y0 <= c[1] + 2 and r.x1 >= c[2] - 2
                        and r.y1 >= c[3] - 2 for c in caps):
                    tints.append((r.x0, r.y0, r.x1, r.y1))

        def _clear_of_tints(rect, own):
            x0, y0, x1, y1 = rect
            for tx0, ty0, tx1, ty1 in tints:
                if tx1 <= x0 or tx0 >= x1:
                    continue
                if own[3] - 1 <= ty0 < y1:
                    y1 = min(y1, ty0 - 0.3)
                elif y0 < ty1 <= own[1] + 1:
                    y0 = max(y0, ty1 + 0.3)
            return x0, y0, x1, y1

        # script digits folded: the page's text reads `C₆H₁₄` where the layer line has `C6H14`
        _fold = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹", "01234567890123456789")
        _sqz = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").translate(_fold).lower())
        # the page's TEXT: not the figures', nor lines lying inside a figure's box (a drawing's own
        # label set as its own element -- ch06 p033's second `Acid strength increases` made the
        # first diagram's identical label look like prose, and it was cut off)
        def _in_fig(e):
            b = e.get("bbox_pt")
            if not b:
                return False
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            return any(f["bbox_pt"][0] - 4 <= cx <= f["bbox_pt"][2] + 4
                       and f["bbox_pt"][1] - 4 <= cy <= f["bbox_pt"][3] + 4
                       for f in figs if f is not e and f.get("bbox_pt"))
        _page_text = "|".join(_sqz(e.get("text")) for e in page["elements_in_reading_order"]
                              if e.get("role") not in ("figure", "table", "page_furniture"))
        # the text A2 READ (it goes into the JSON and the MD): what a crop may leave out as
        # already printed. A layer fragment (ch06 p033's `Electronegativity of A increases`, the
        # second diagram's label) is not -- trimmed as "text", it was lost from every output.
        _a2_els = [e for e in page["elements_in_reading_order"]
                   if e.get("role") not in ("figure", "table", "page_furniture") and e.get("bbox_pt")
                   and (e.get("a2_block_n") is not None or e.get("text_source") == "a2-agent")]

        def _a2_holds(bb, s):
            """A2-read text standing AT this line holds it (not the same phrase elsewhere: ch06
            p033's label `Electronegativity of A increases` echoes the paragraph beside it)."""
            cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            return any(e["bbox_pt"][0] - 3 <= cx <= e["bbox_pt"][2] + 3
                       and e["bbox_pt"][1] - 3 <= cy <= e["bbox_pt"][3] + 3
                       and s in _sqz(e.get("text")) for e in _a2_els)

        def _trim_text_rows(rect, own):
            """CHE11: the rows of TEXT a figure box opens with, which the page's text already
            holds, are left out of the picture. A2S boxed the whole Problem 8.10 box (CHE11L-ch08
            p015) -- `Problem 8.10 / Write the structural formula of: (a) o-Ethylanisole ...
            / Solution` over the four answer structures -- so the question was printed twice, once
            as text and once inside the picture; ch09's Problems 9.1 and 9.7 the same. Top-down,
            each row whose words the page's text holds (15+ letters, or a `Problem`/`Example`/
            `Solution` head) moves the top edge under it; the first row that is not text stops."""
            x0, y0, x1, y1 = rect
            rows = []
            for bb, t in sorted(_all_lines, key=lambda z: z[0][1]):
                cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
                if not (own[0] <= cx <= own[2] and max(y0, own[1]) <= cy <= own[3]) or not t.strip():
                    continue
                if rows and abs(bb[1] - rows[-1][0][1]) < 3:
                    r0 = rows[-1][0]
                    rows[-1] = ([min(r0[0], bb[0]), min(r0[1], bb[1]), max(r0[2], bb[2]),
                                 max(r0[3], bb[3])], rows[-1][1] + " " + t)
                else:
                    rows.append((list(bb), t))
            def _ink_beside(bb):
                # a drawn label at the row's height beside it (ch08 p015's `NH2` over answer (b),
                # level with `Solution`): the row cannot be cut away without cutting the drawing
                for rx0, ry0, rx1, ry1 in _drawing_boxes() + _image_boxes():
                    if rx0 <= bb[0] and rx1 >= bb[2] and ry0 <= bb[1] and ry1 >= bb[3]:
                        continue                  # a ground or tint the row is set on
                    if (min(ry1, bb[3]) - max(ry0, bb[1]) > 1 and rx1 > own[0] and rx0 < own[2]
                            and (rx0 > bb[2] + 4 or rx1 < bb[0] - 4)):
                        return True
                return False

            cut, prev = None, ""
            for bb, t in rows:
                s = _sqz(t)
                # a short row ending the text above it (`compounds:`, ch09 p013) goes with it
                if len(s) >= 6 and _a2_holds(bb, s) and not _ink_beside(bb) and (
                        len(s) >= 15 or re.match(r"(problem|example|solution)", s)
                        or (cut is not None and _a2_holds(bb, prev + s))):
                    cut, prev = bb[3], s
                    # the answer starts under `Solution`: ch09 p003's `(i) CH3–CH2–...` is in the
                    # text too, but it is the first row of the drawn answer
                    if s.startswith("solution"):
                        break
                    continue
                break
            if cut is not None and own[3] - cut >= 0.25 * (own[3] - own[1]):
                y0 = max(y0, cut + 0.5)
            return x0, y0, x1, y1

        def _save(el, name, pad, own=None):
            kept_labels.clear()
            x0, y0, x1, y1 = el["bbox_pt"]
            # a Hindi table: its printed ground, under its caption (`_hindi_table_rect`)
            drawn = (_hindi_table_rect(p, el["bbox_pt"], pw, ph)
                     if el.get("role") == "table" and own is None else None)
            if drawn:
                x0, y0, x1, y1 = drawn
            else:
                # the slice rules are for pictures: a table's crop holds its own text, and A2S's
                # table boxes cut through their header rows (ch03 Table 3.6(b) lost its header)
                x0, y0, x1, y1 = _clear_of_prose((x0 - pad, y0 - pad, x1 + pad, y1 + pad),
                                                 own or el["bbox_pt"],
                                                 guard=slice_guard and el.get("role") != "table")
                x0, y0, x1, y1 = _clear_of_tints((x0, y0, x1, y1), own or el["bbox_pt"])
                if slice_guard and el.get("role") == "figure":
                    x0, y0, x1, y1 = _trim_text_rows((x0, y0, x1, y1), own or el["bbox_pt"])
            rect = pymupdf.Rect(max(0, x0), max(0, y0), min(pw, x1), min(ph, y1))
            if rect.width < 8 or rect.height < 8:
                return None
            # WHERE THE PICTURE WAS CUT. The crop is the box plus a pad (trimmed by the two
            # passes above), so it is larger than the box -- and a render that fits it INTO the
            # box shrinks it: BIO12L ch05 p084's one-row Griffith diagram printed at 0.8 of the
            # book's size, the 4pt pad being a quarter of its height. The exact page places the
            # picture at this rect instead.
            el["crop_bbox_pt"] = [round(rect.x0, 2), round(rect.y0, 2),
                                  round(rect.x1, 2), round(rect.y1, 2)]
            pix = p.get_pixmap(dpi=dpi, clip=rect)
            # A PROSE LINE THAT RUNS INTO THE CROP IS LEFT OUT OF IT. The book wraps text into a
            # figure's space -- `... the variety of architecture -` (BIO12L ch01 p007) ends inside
            # Figure 1.5 (b)'s box, and no edge can be moved without cutting the drawing -- so the
            # crop carried `tecture -` as pixels over the live line. Those pixels are made clear,
            # and the live text shows through. A crop no line enters is saved unchanged.
            own_box = own or el["bbox_pt"]
            # Figures and their panels only: a table's crop holds its own cell text.
            holes = [] if el.get("role") == "table" else [  # (the drawing's own labels kept)
                     (lx0, ly0, lx1, ly1) for lx0, ly0, lx1, ly1 in prose
                     if not (own_box[0] <= (lx0 + lx1) / 2 <= own_box[2]
                             and own_box[1] <= (ly0 + ly1) / 2 <= own_box[3])
                     and lx1 > rect.x0 and lx0 < rect.x1 and ly1 > rect.y0 and ly0 < rect.y1
                     and (lx0, ly0, lx1, ly1) not in kept_labels]
            # CHE11: a BODY SENTENCE inside the figure's box, beside its labels, is made clear the
            # same way. ch07 Fig 7.1's box takes in `Reaction (7.15) may be rewritten as :` on the
            # row of the right reaction's `release of 2e-`: no edge drops the one and keeps the
            # other. A line of five or more words that the page's text holds is not the drawing's.
            if slice_guard and el.get("role") != "table":
                for bb, t in _all_lines:
                    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
                    if (own_box[0] <= cx <= own_box[2] and own_box[1] <= cy <= own_box[3]
                            and len(t.split()) >= 5 and len(_sqz(t)) >= 15
                            and _a2_holds(bb, _sqz(t))):
                        holes.append(tuple(bb))
            if holes:
                from PIL import Image, ImageDraw
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("RGBA")
                alpha = Image.new("L", img.size, 255)
                draw = ImageDraw.Draw(alpha)
                k = dpi / 72.0
                for lx0, ly0, lx1, ly1 in holes:
                    draw.rectangle([(lx0 - rect.x0 - 0.5) * k, (ly0 - rect.y0 - 0.5) * k,
                                    (lx1 - rect.x0 + 0.5) * k, (ly1 - rect.y0 + 0.5) * k], fill=0)
                img.putalpha(alpha)
                img.save(os.path.join(out_dir, name))
            else:
                pix.save(os.path.join(out_dir, name))
            if turn:
                # A PAGE THE BOOK TURNS (lib/page_turn): the figure is printed sideways on the
                # portrait sheet and the PDF shows the page turned, so the crop is turned the same
                # way -- CHE11O ch03 Fig. 3.1 / 3.3 had gone into the JSON and MD on their side.
                from PIL import Image
                fp = os.path.join(out_dir, name)
                with Image.open(fp) as im:
                    up = im.rotate(-turn, expand=True)
                up.save(fp)
            return name

        for k, el in enumerate(sorted(figs, key=lambda e: (e["bbox_pt"][1], e["bbox_pt"][0])), 1):
            kind = "table" if el["role"] == "table" else "fig"
            name = _save(el, f"{stem}_{kind}{k:02d}.png", PAD_PT)
            if name:
                el["figure_file"] = name
                el["figure_dpi"] = dpi
                written.append(name)
            # ONE CROP PER PANEL, beside the whole-figure crop: `p017_fig01a.png`,
            # `p017_fig01b.png` ... Each is a picture the book prints on its own, so each gets
            # its own file, and later its own CDN link (`join_agent_text._find_panels`).
            # A panel crop never reaches into ANOTHER panel: Figure 2.5 (c)'s padded crop took
            # in the `(b)` printed just above it. Each side's pad stops at the nearest edge of a
            # sibling panel that faces it.
            panels = el.get("panels") or []
            for panel in panels:
                # A named panel (`Cocci`, Figure 2.1) carries its file letter as `key`.
                letter = panel.get("key") or re.sub(r"[^a-z]", "", panel.get("label") or "")
                x0, y0, x1, y1 = panel["bbox_pt"]
                ex = [x0 - PAD_PT, y0 - PAD_PT, x1 + PAD_PT, y1 + PAD_PT]
                for o in panels:
                    if o is panel:
                        continue
                    ox0, oy0, ox1, oy1 = o["bbox_pt"]
                    # Neighbours whose boxes OVERLAP a little part at the middle of the overlap:
                    # Figure 2.4's (b) and (c) share 2pt (BIO11L ch02 p015), so neither edge
                    # test fired and (b)'s crop carried the top of the slime mould.
                    if min(x1, ox1) > max(x0, ox0):            # stacked: same columns
                        if oy1 <= y0 or (oy0 < y0 < oy1 < y1):
                            ex[1] = max(ex[1], (y0 + oy1) / 2 if oy1 > y0 else oy1)
                        if oy0 >= y1 or (y0 < oy0 < y1 < oy1):
                            ex[3] = min(ex[3], (oy0 + y1) / 2 if oy0 < y1 else oy0)
                    if min(y1, oy1) > max(y0, oy0):            # side by side: same rows
                        if ox1 <= x0 or (ox0 < x0 < ox1 < x1):
                            ex[0] = max(ex[0], (x0 + ox1) / 2 if ox1 > x0 else ox1)
                        if ox0 >= x1 or (x0 < ox0 < x1 < ox1):
                            ex[2] = min(ex[2], (ox0 + x1) / 2 if ox0 < x1 else ox0)
                if panel.get("raster"):
                    # A panel split out of ONE scanned picture (Figure 3.1) is cut from that
                    # picture, its own drawing only: a page render of its box would carry the
                    # neighbouring drawing that reaches into it, and the watermark.
                    import join_agent_text
                    pname = f"{stem}_{kind}{k:02d}{letter}.png"
                    join_agent_text.raster_panel_image(doc, panel["raster"]).save(
                        os.path.join(out_dir, pname))
                else:
                    pname = _save({"bbox_pt": ex}, f"{stem}_{kind}{k:02d}{letter}.png", 0.0,
                                  own=panel["bbox_pt"])
                if pname:
                    panel["figure_file"] = pname
                    written.append(pname)
        # Furniture is cut with NO pad: it bleeds to the trim, and a pad would pull in a strip
        # of the neighbouring page content and print it inside the header.
        #
        # AND IT IS EXTRACTED, NOT RENDERED. Rendering the page region bakes in whatever TEXT
        # sits over the artwork -- the Class 11 opener's green panel spans y 0 to 0.435 of the
        # sheet, and `CHAPTER 3 / PLANT KINGDOM` is set inside it at y 0.325. A rendered crop
        # therefore carries the title as pixels, and the renderer then draws the same title
        # again as live text on top of it: the same words twice, slightly out of register, and
        # unselectable underneath. Pulling the embedded image out by its xref gives the panel
        # alone, so the title stays real text set over real artwork.
        seen = {}
        for el in furn:
            kind = CUT_FURNITURE[el["furniture"]]
            seen[kind] = seen.get(kind, 0) + 1
            suffix = "" if seen[kind] == 1 else f"{seen[kind]}"
            name = f"{stem}_{kind}{suffix}.png"
            rect = _extract_embedded(doc, p, el, os.path.join(out_dir, name))
            if isinstance(rect, tuple) and _is_page_raster(os.path.join(out_dir, name), rect, prose):
                os.remove(os.path.join(out_dir, name))
                continue
            if rect or _save(el, name, 0.0):
                el["furniture_file"] = name
                written.append(name)
            # A BLEED PICTURE IS PLACED WHERE THE BOOK PLACES IT, as a ground is (below). Class
            # 12's header art is drawn from -0.038 to 1.038 across and from -0.028 down: the
            # whole image squeezed into the clipped box set the green band 11pt too deep on
            # every page (BIO12L ch06; ch01-05 the same).
            if isinstance(rect, tuple) and (rect[0] < -0.5 or rect[1] < -0.5
                                            or rect[2] > pw + 0.5 or rect[3] > ph + 0.5):
                dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
                sw, sh = page.get("sheet_pt") or (pw, ph)
                el["bbox_sheet"] = [round((rect[0] + dx) / sw, 4), round((rect[1] + dy) / sh, 4),
                                    round((rect[2] + dx) / sw, 4), round((rect[3] + dy) / sh, 4)]
        cut_grounds = {}
        for k, el in enumerate(grounds, 1):
            name = f"{stem}_ground{'' if k == 1 else k}.png"
            path = os.path.join(out_dir, name)
            rect = _extract_embedded(doc, p, el, path)
            if not rect:
                continue
            with open(path, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            # Two full-page grounds share the page's box, so both can match the same image:
            # measured on BIO11L ch01 p001, both pulled xref 66. One picture is drawn once.
            if _is_blank(path) or digest in cut_grounds or _is_page_raster(path, rect, prose):
                os.remove(path)
                continue
            cut_grounds[digest] = name
            # PLACED WHERE THE BOOK PLACES IT. The ground bleeds past the trim (p001: -6..615 by
            # -19..802pt); squeezing it into the clipped page box shifted the seahorse left.
            # `bbox_sheet` takes the chapter offset exactly as `_apply_chapter_offset` does.
            dx, dy = page.get("sheet_offset_pt") or (0.0, 0.0)
            sw, sh = page.get("sheet_pt") or (pw, ph)
            el["bbox_sheet"] = [round((rect[0] + dx) / sw, 4), round((rect[1] + dy) / sh, 4),
                                round((rect[2] + dx) / sw, 4), round((rect[3] + dy) / sh, 4)]
            el["furniture_file"] = name
            written.append(name)
    doc.close()
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter")
    ap.add_argument("--layout", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dpi", type=int, default=DPI)
    a = ap.parse_args()
    with open(a.layout, encoding="utf-8") as fh:
        layout = json.load(fh)
    written = cut(layout["source_pdf"], layout, a.out, a.dpi)
    # The layout is rewritten so each figure element now names its own file -- the renderer
    # reads `figure_file` and would otherwise have nothing to point an <img> at.
    with open(a.layout, "w", encoding="utf-8") as fh:
        json.dump(layout, fh, indent=1, ensure_ascii=False)
    print(f"{a.chapter}: {len(written)} figures -> {a.out}")


if __name__ == "__main__":
    main()
