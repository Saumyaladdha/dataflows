"""Memoise `pymupdf.Page.get_drawings` for one build process.

A build reads a page's vector paths from eight modules (layout, figure cutting, print render,
measurement, glyphs, structure pictures, ...), each opening the PDF afresh. On an ordinary page
that costs well under a second, but CHE11O ch12 p031 (book 364, official kech205) carries a
172 MB content stream: one `get_drawings` call there takes 5+ minutes, and a build made ~8 of
them (an 80-minute build where the sibling chapters take 1-2 minutes).

The result is cached in memory per (file, page, `extended`, sha1 of the page's content stream
AND of every XObject stream it invokes). The hash makes the cache exact: a page whose content
was changed in memory -- e.g. `pdf_watermark.strip` blanking the watermark form -- hashes
differently and is read afresh, so a caller can never receive drawings of a different state of
the page. Callers get their own list of shallow-copied dicts, so a caller that edits a dict
cannot change what another caller sees.

Only pages whose read took longer than SLOW_S are kept (the cache is for heavy pages; ordinary
pages stay exactly as before, uncached).
"""
import hashlib
import time

import pymupdf

SLOW_S = 2.0
_orig = pymupdf.Page.get_drawings
_cache = {}


def _key(page, extended):
    doc = page.parent
    h = hashlib.sha1()
    for x in page.get_contents():
        h.update(doc.xref_stream(x) or b"")
    for xo in page.get_xobjects():
        try:
            h.update(b"|%d|" % xo[0])
            h.update(doc.xref_stream(xo[0]) or b"")
        except Exception:                               # noqa: BLE001
            pass
    return (doc.name, page.number, bool(extended), h.hexdigest())


def _copy(res):
    return [dict(d) for d in res]


def get_drawings(self, extended=False):
    try:
        k = _key(self, extended)
    except Exception:                                   # noqa: BLE001
        return _orig(self, extended=extended)
    hit = _cache.get(k)
    if hit is not None:
        return _copy(hit)
    t = time.time()
    res = _orig(self, extended=extended)
    if time.time() - t > SLOW_S:
        _cache[k] = _copy(res)
    return res


def install():
    if pymupdf.Page.get_drawings is not get_drawings:
        pymupdf.Page.get_drawings = get_drawings
