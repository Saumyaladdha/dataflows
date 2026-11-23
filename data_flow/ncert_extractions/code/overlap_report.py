#!/usr/bin/env python3
"""Text-over-text in the exact render, per chapter, from the build's `overlaps.json` reports.

    python code/overlap_report.py                    # table of every chapter with a report
    python code/overlap_report.py PHY11L PHY11O      # only these books (book-id prefixes)
    python code/overlap_report.py --pairs PHY11L-ch06    # the colliding lines, page by page
    python code/overlap_report.py --write-baseline   # record the current counts as the ceiling

Each chapter's build (`run_chapter.py`, compare step) prints the render, finds every pair of text
lines drawn over each other (`compare_render.collision_pairs`) and writes
`qa/compare/<chapter>/overlaps.json`. `test_render_overlap.py` holds every chapter to the count in
`code/overlap_baseline.json`: a fix lowers the ceiling (`--write-baseline`), a regression fails.
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "code", "overlap_baseline.json")


def reports(prefixes=()):
    out = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "qa", "compare", "*", "overlaps.json"))):
        with open(f, encoding="utf-8") as fh:
            r = json.load(fh)
        cid = r.get("chapter_id") or os.path.basename(os.path.dirname(f))
        if prefixes and not any(cid.startswith(p) for p in prefixes):
            continue
        out[cid] = r
    return out


def load_baseline():
    if not os.path.exists(BASELINE):
        return {}
    with open(BASELINE, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("books", nargs="*", help="book-id or chapter-id prefixes, e.g. PHY11L")
    ap.add_argument("--pairs", help="print the colliding lines of one chapter")
    ap.add_argument("--write-baseline", action="store_true",
                    help="record the current counts as each chapter's ceiling")
    a = ap.parse_args()
    if a.pairs:
        r = reports((a.pairs,)).get(a.pairs)
        if not r:
            sys.exit(f"no overlaps.json for {a.pairs} -- build it (run_chapter.py) first")
        for page, pairs in r["by_page"].items():
            print(f"== {page}")
            for x, y in pairs:
                print(f"   [{x['bbox'][1]:.0f}-{x['bbox'][3]:.0f}] {x['text'][:50]!r}  X  "
                      f"[{y['bbox'][1]:.0f}-{y['bbox'][3]:.0f}] {y['text'][:50]!r}")
        return
    rs = reports(tuple(a.books))
    base = load_baseline()
    total = 0
    for cid, r in rs.items():
        b = base.get(cid)
        mark = "" if b is None else ("  REGRESSED" if r["total"] > b else
                                     ("  improved" if r["total"] < b else ""))
        pages = ", ".join(f"{p}({len(v)})" for p, v in r["by_page"].items())
        print(f"{cid:14s} {r['total']:3d}  (baseline {'-' if b is None else b}){mark}  {pages}")
        total += r["total"]
    print(f"{'total':14s} {total:3d} over {len(rs)} chapter(s)")
    if a.write_baseline:
        base.update({cid: r["total"] for cid, r in rs.items()})
        with open(BASELINE, "w", encoding="utf-8") as fh:
            json.dump(dict(sorted(base.items())), fh, indent=1)
        print(f"baseline written: {os.path.relpath(BASELINE, ROOT)}")


if __name__ == "__main__":
    main()
