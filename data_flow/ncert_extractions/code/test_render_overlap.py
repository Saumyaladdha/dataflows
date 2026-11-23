#!/usr/bin/env python3
"""No chapter's exact render draws more text over text than its recorded baseline.

Why this test exists. The exact render places every block at its measured position, so a box
measured wrong prints its text on top of the next block's -- a figure label pulled into a
paragraph, an equation measured from the prose line above it, a list squeezed into a box one
line too short. Each such fix (2026-11-05/06, PHY11L and PHY11O) was found by eye on a
screenshot, and several fixes moved the problem to another page. The build now counts the
overlaps itself (`compare_render.collision_pairs`, written to `qa/compare/<id>/overlaps.json`),
and this test turns that count into a ratchet: a chapter may get better, never worse.

    cd code && ../../.venv/Scripts/python.exe -m pytest test_render_overlap.py -q \
        --import-mode=importlib -p no:cacheprovider
(`code/` has an `__init__.py`, so the default import mode looks for `code.test_render_overlap`.)

After a fix lowers counts, record the new ceiling:
    ../.venv/Scripts/python.exe code/overlap_report.py --write-baseline
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overlap_report  # noqa: E402

REPORTS = overlap_report.reports()
BASELINE = overlap_report.load_baseline()


def test_reports_exist():
    assert REPORTS, ("no qa/compare/*/overlaps.json -- build a chapter with "
                     "code/run_chapter.py (its compare step writes the report)")


@pytest.mark.parametrize("cid", sorted(REPORTS))
def test_no_new_overlaps(cid):
    r = REPORTS[cid]
    ceiling = BASELINE.get(cid)
    if ceiling is None:
        pytest.skip(f"{cid}: no baseline yet (overlap_report.py --write-baseline)")
    worst = sorted(r["by_page"].items(), key=lambda kv: -len(kv[1]))[:3]
    detail = "; ".join(f"{p}: {x['text'][:30]!r} over {y['text'][:30]!r}"
                       for p, pairs in worst for x, y in pairs[:1])
    assert r["total"] <= ceiling, (
        f"{cid}: {r['total']} overlapping line pairs, baseline {ceiling} -- {detail} "
        f"(python code/overlap_report.py --pairs {cid})")


@pytest.mark.parametrize("cid", sorted(REPORTS))
def test_every_page_rendered(cid):
    r = REPORTS[cid]
    assert r["pages"] == r["book_pages"], (
        f"{cid}: render has {r['pages']} sheets, the book {r['book_pages']} pages -- a crashed or "
        f"truncated render (PHY11L ch02 once printed 1 of 14 after a renderer error)")


def test_report_format():
    for cid, r in REPORTS.items():
        assert {"chapter_id", "total", "by_page", "pages", "book_pages"} <= set(r), cid
        assert r["total"] == sum(len(v) for v in r["by_page"].values()), cid
        for page, pairs in r["by_page"].items():
            for pair in pairs:
                assert len(pair) == 2 and all("bbox" in x and "text" in x for x in pair), (cid, page)
