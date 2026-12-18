#!/usr/bin/env python3
"""Put the exact render beside the book, page by page -- the check every chapter needs.

    python code/compare_render.py BIO12L-ch01
    python code/compare_render.py BIO12L-ch01 --pages 3,5,7 --dpi 60

The owner reviews chapter-exact.html against the PDF by eye, and every defect fixed so far was
one a build reported as clean. This makes that review a pipeline step instead of a hand-run
script: it prints the render with a headless browser (each `.sheet` is one PDF page), sets every
sheet beside its book page, and reports per page

  * `collide` -- pairs of printed lines that overlap (text on text);
  * `diff`    -- how different the two pages look (0 = identical, mean absolute grey
                 difference after a light blur, so a font substitute's width does not count
                 but a missing panel, band, figure or paragraph does).

Images go to `qa/compare/<chapter id>/` (never into the chapter's deliverable folder):
`pNN.png` per page and `contact.png` for the whole chapter. Pages are listed worst first.
"""

import argparse
import glob
import json
import os
import hindi_re as re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

_BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def browser():
    for b in _BROWSERS:
        if os.path.exists(b):
            return b
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        p = shutil.which(name)
        if p:
            return p
    raise SystemExit("no Edge/Chrome found for headless printing")


def print_html(html_path, pdf_out):
    """chapter-exact.html -> PDF, one page per `.sheet` (fonts and CDN images loaded)."""
    url = "file:///" + os.path.abspath(html_path).replace("\\", "/")
    # Every installed browser in turn: an Edge that stops printing headless (2026-10-30: it
    # wrote nothing even for a one-line page) must not stop the page check while Chrome works.
    for b in [x for x in _BROWSERS if os.path.exists(x)] or [browser()]:
        try:
            subprocess.run([b, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            "--virtual-time-budget=30000", f"--print-to-pdf={pdf_out}", url],
                           capture_output=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if os.path.exists(pdf_out):
            break
    if not os.path.exists(pdf_out):
        raise SystemExit(f"headless print produced nothing for {html_path}")


def _gray(pix):
    import numpy as np
    import fitz
    if pix.n != 1:
        pix = fitz.Pixmap(fitz.csGRAY, pix)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).astype(float)


def page_diff(a_pix, b_pix):
    """Mean absolute grey difference (0-255) of two page images, lightly blurred."""
    import numpy as np
    from scipy import ndimage
    a, b = _gray(a_pix), _gray(b_pix)
    h, w = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1])
    a = ndimage.uniform_filter(a[:h, :w], 5)
    b = ndimage.uniform_filter(b[:h, :w], 5)
    return float(np.abs(a - b).mean())


def collision_pairs(page):
    """Every pair of rendered text lines drawn over each other, as (line, line) dicts."""
    # A typeset formula's own pieces are not text over text: KaTeX sets a script or a row's
    # parts as separate runs the text layer reads as lines (PHY11O ch05 p010's `(p_y)_initial`
    # against its row), placed by KaTeX itself. Two lines BOTH in KaTeX's faces are skipped; a
    # formula over prose still counts.
    def _tex(l):
        return all((s.get("font") or "").startswith("KaTeX") for s in l["spans"]
                   if (s.get("text") or "").strip())
    raw = [l for blk in page.get_text("dict")["blocks"] for l in blk.get("lines", [])
           if "".join(s["text"] for s in l["spans"]).strip()]

    # A big bracket's box is not its ink: KaTeX sets `\left( ... \right)` in its Size faces,
    # whose glyph boxes stand far above and below the bracket drawn (PHY11L ch11 p006's
    # `(1/m)` boxed 36pt tall and "collided" with the clear line above). A line is measured by
    # its other spans when it has any.
    def _box(l):
        keep = [s["bbox"] for s in l["spans"] if (s.get("text") or "").strip()
                and not (s.get("font") or "").startswith("KaTeX_Size")]
        if not keep:
            return l["bbox"]
        return [min(b[0] for b in keep), min(b[1] for b in keep),
                max(b[2] for b in keep), max(b[3] for b in keep)]
    lines = [_box(l) for l in raw]
    tex = [_tex(l) for l in raw]
    out = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            if tex[i] and tex[j]:
                continue
            a, b = lines[i], lines[j]
            # Overprinted, not merely touching: a line carrying a subscript or a superscript
            # has a box 3-5pt taller than its pitch, so consecutive lines of PHY11L ch12 p006's
            # justified prose "collided" while printing cleanly. Half the shorter line's height
            # is text drawn over text.
            if (min(a[2], b[2]) - max(a[0], b[0]) > 20
                    and min(a[3], b[3]) - max(a[1], b[1])
                    > max(3, 0.5 * min(a[3] - a[1], b[3] - b[1]))):
                out.append(tuple(
                    {"text": "".join(s["text"] for s in raw[k]["spans"]).strip()[:80],
                     "bbox": [round(v, 1) for v in raw[k]["bbox"]],
                     "size": round(raw[k]["spans"][0]["size"], 1)} for k in (i, j)))
    return out


def collisions(page):
    return len(collision_pairs(page))


def side_by_side(a_pix, b_pix, out_path):
    import fitz
    a = fitz.Pixmap(fitz.csRGB, a_pix) if a_pix.n != 3 else a_pix
    b = fitz.Pixmap(fitz.csRGB, b_pix) if b_pix.n != 3 else b_pix
    img = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, a.width + b.width + 8,
                                              max(a.height, b.height)), False)
    img.clear_with(70)
    a.set_origin(0, 0)
    img.copy(a, a.irect)
    b.set_origin(a.width + 8, 0)
    img.copy(b, b.irect)
    img.save(out_path)


def compare(cid, pages=None, dpi=60, out_dir=None):
    """[(page_no, diff, collide)] for the chapter, worst first; writes the images."""
    import fitz
    import cdn_publish
    cdir = cdn_publish.chapter_dir(cid)
    with open(os.path.join(cdir, "chapter.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    # `source_pdf` is recorded with the separator of whichever OS built the chapter;
    # normalise before resolving so a Windows-built chapter compares on posix too.
    src = (doc.get("source_pdf") or "").replace("\\", "/")
    pdf = src if os.path.isabs(src) else os.path.join(ROOT, *src.split("/"))
    out_dir = out_dir or os.path.join(ROOT, "qa", "compare", cid)
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(tempfile.mkdtemp(prefix="cmp_"), "render.pdf")
    print_html(os.path.join(cdir, "chapter-exact.html"), tmp)
    book, render = fitz.open(pdf), fitz.open(tmp)
    rows, overlaps = [], {}
    n = min(len(book), len(render))
    for i in range(n):
        if pages and (i + 1) not in pages:
            continue
        a = book[i].get_pixmap(dpi=dpi)
        b = render[i].get_pixmap(dpi=dpi)
        side_by_side(a, b, os.path.join(out_dir, f"p{i + 1:02d}.png"))
        pairs = collision_pairs(render[i])
        if pairs:
            overlaps[i + 1] = pairs
        rows.append((i + 1, round(page_diff(a, b), 1), len(pairs)))
    # A contact sheet of every pair, small, for a one-look review.
    thumbs = sorted(glob.glob(os.path.join(out_dir, "p[0-9][0-9].png")))
    if thumbs:
        from PIL import Image
        ims = [Image.open(t) for t in thumbs]
        for im in ims:
            im.thumbnail((520, 360))
        cols = 3
        W = max(im.width for im in ims)
        H = max(im.height for im in ims)
        sheet = Image.new("RGB", (cols * W, ((len(ims) + cols - 1) // cols) * H), (70, 70, 70))
        for k, im in enumerate(ims):
            sheet.paste(im, ((k % cols) * W, (k // cols) * H))
        sheet.save(os.path.join(out_dir, "contact.png"))
    if len(book) != len(render):
        print(f"  compare   WARNING book has {len(book)} pages, render {len(render)} sheets")
    # THE OVERLAP REPORT: every pair of lines the render draws over each other, by page -- the
    # test `test_render_overlap.py` holds each chapter to its recorded count.
    if not pages:
        with open(os.path.join(out_dir, "overlaps.json"), "w", encoding="utf-8") as fh:
            json.dump({"chapter_id": cid, "pages": len(render), "book_pages": len(book),
                       "total": sum(len(v) for v in overlaps.values()),
                       "by_page": {f"p{k:02d}": v for k, v in sorted(overlaps.items())}},
                      fh, ensure_ascii=False, indent=1)
    return sorted(rows, key=lambda r: (-r[1], -r[2])), out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter_id")
    ap.add_argument("--pages", help="comma-separated page numbers, e.g. 3,5,7")
    ap.add_argument("--dpi", type=int, default=60)
    a = ap.parse_args()
    pages = {int(x) for x in a.pages.split(",")} if a.pages else None
    rows, out_dir = compare(a.chapter_id, pages, a.dpi)
    print(f"compare -> {os.path.relpath(out_dir, ROOT)}  (worst first)")
    for p, d, c in rows:
        flag = "  <-- look" if d > 12 or c > 6 else ""
        print(f"  p{p:02d}  diff {d:5.1f}  collide {c:3d}{flag}")


if __name__ == "__main__":
    main()
