"""Pages the book TURNS: a sideways figure printed on its own page, which the PDF shows turned.

CHE11O ch03 (2022-23): pages 4 and 10 (Fig. 3.1 Mendeleev's table, Fig. 3.3 the s/p/d/f blocks)
carry /Rotate 90, so a PDF viewer shows them landscape with the figure upright and the running
head down the right edge. `chapter_steps.unrotate_pages` sets those pages back on the portrait
sheet so heads, folios and captions are measured in the book's frame -- and the page then
printed sideways in the exact HTML and its figure crops were cut sideways into the JSON and MD
(user 2026-11-19: "correct the orientation of this figure ... as its in the ncert").

The turn is kept in a sidecar beside the PDF, `<pdf>.turned.json` = {"<1-based page>": 90},
written when the page is unrotated (the PDF itself no longer carries it). A turned page is shown
turned in chapter-exact.html, and its figure/table crops are cut upright.
"""

import json
import os


def sidecar(pdf_path):
    return str(pdf_path) + ".turned.json"


def turned_pages(pdf_path):
    """{1-based page number: clockwise degrees} for the PDF, or {}."""
    try:
        with open(sidecar(pdf_path), encoding="utf-8") as fh:
            return {int(k): int(v) for k, v in (json.load(fh) or {}).items() if int(v) % 360}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def record(pdf_path, pages):
    """Merge {1-based page: degrees} into the sidecar (a later unrotate finds rotation 0 and
    must not erase what the first one recorded)."""
    have = turned_pages(pdf_path)
    have.update({int(k): int(v) for k, v in pages.items()})
    with open(sidecar(pdf_path), "w", encoding="utf-8") as fh:
        json.dump({str(k): v for k, v in sorted(have.items())}, fh, indent=1)
    return have


def resolve(pdf_path):
    """The sidecar for a PDF path that may be relative to the extraction root."""
    if os.path.isabs(str(pdf_path)) or os.path.exists(str(pdf_path)):
        return pdf_path
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(root, str(pdf_path))
