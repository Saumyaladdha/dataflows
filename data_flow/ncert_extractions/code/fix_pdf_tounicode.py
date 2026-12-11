#!/usr/bin/env python3
"""Repair a PDF whose text layer maps glyphs to the wrong characters, from the fonts themselves.

    python code/fix_pdf_tounicode.py <in.pdf> <out.pdf> [--ref other.pdf ...]

WHY. Some NCERT InDesign exports (Class 11 Chemistry ch04, ch06, ch08 -- 2026-11-07) embed
Type0 / Identity-H subsets of Bookman whose ToUnicode CMap is incomplete or wrong: a code missing
from it falls back to the glyph number, and in Bookman's glyph order a glyph number is its
character code minus 29 -- `studying` came out `VWXG\\LQJ`, `valence` as `YalenFe`, the folio
`103` as control characters. Every step reads that layer (the page reader's input and check, the
layout, the print renderer's live text, the word check), so the chapter cannot be built on it.

HOW. The subsets keep the FULL font's glyph order (Bookman-Light 399 glyphs, BookmanOldStyle 669)
but drop its `cmap`. Other embedded copies of the same font -- in the same PDF or in the other
chapters' PDFs (`--ref`) -- keep their cmap. Those give glyph number -> character for each
(font name, glyph count); every Identity-H font of that name and size gets a fresh ToUnicode
built from it. A font is only rewritten when the reference agrees with the entries its own
ToUnicode does carry correctly (letters and digits), so a font with a different glyph order is
left alone. The page content, fonts and images are untouched: only ToUnicode streams change.
"""
import io
import re
import sys

import fitz
from fontTools.ttLib import TTFont


def _base(name):
    return (name or "").split("+")[-1]


def _font_table(buf):
    """(glyph count, {gid: char}) from a TrueType program with a cmap, else (count, {})."""
    try:
        tt = TTFont(io.BytesIO(buf), lazy=True)
        order = tt.getGlyphOrder()
    except Exception:                                                  # noqa: BLE001
        return 0, {}
    out = {}
    try:
        cmap = tt["cmap"]
    except Exception:                                                  # noqa: BLE001
        return len(order), {}
    tables = sorted(cmap.tables, key=lambda t: {(3, 1): 0, (0, 3): 1, (3, 0): 2, (1, 0): 3}.get(
        (t.platformID, t.platEncID), 9))
    for t in tables:
        for code, gname in t.cmap.items():
            try:
                gid = tt.getGlyphID(gname)
            except Exception:                                          # noqa: BLE001
                continue
            if (t.platformID, t.platEncID) == (3, 0):
                code = code - 0xF000 if code >= 0xF000 else code       # symbol cmap
            if (t.platformID, t.platEncID) == (1, 0):
                try:
                    ch = bytes([code]).decode("mac_roman")
                except Exception:                                      # noqa: BLE001
                    continue
            else:
                ch = chr(code)
            if gid not in out and ch.isprintable():
                out[gid] = ch
    return len(order), out


def reference(paths):
    """{(font name, glyph count): {gid: char}} from every embedded copy carrying a cmap."""
    ref = {}
    for p in paths:
        doc = fitz.open(p)
        seen = set()
        for pno in range(doc.page_count):
            for fo in doc.get_page_fonts(pno):
                xref, name = fo[0], fo[3]
                if xref in seen:
                    continue
                seen.add(xref)
                try:
                    _n, _e, _t, buf = doc.extract_font(xref)
                except Exception:                                      # noqa: BLE001
                    continue
                if not buf:
                    continue
                n, table = _font_table(buf)
                if n and table:
                    key = (_base(name), n)
                    tgt = ref.setdefault(key, {})
                    for g, ch in table.items():
                        tgt.setdefault(g, ch)
    return ref


def _tounicode(doc, xref):
    """{code: text} of a font's ToUnicode CMap, and its stream xref (or None)."""
    kind, val = doc.xref_get_key(xref, "ToUnicode")
    if kind != "xref":
        return {}, None
    sx = int(val.split()[0])
    s = doc.xref_stream(sx).decode("latin-1")
    m = {}
    for blk in re.findall(r"beginbfchar(.*?)endbfchar", s, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            m[int(a, 16)] = bytes.fromhex(b).decode("utf-16-be", "replace")
    for blk in re.findall(r"beginbfrange(.*?)endbfrange", s, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            for k in range(int(a, 16), int(b, 16) + 1):
                m[k] = chr(int(c, 16) + k - int(a, 16))
    return m, sx


def _cmap_stream(mapping):
    lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
             "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
             "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
             "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
    items = sorted(mapping.items())
    for i in range(0, len(items), 100):
        chunk = items[i:i + 100]
        lines.append(f"{len(chunk)} beginbfchar")
        for g, ch in chunk:
            lines.append(f"<{g:04X}> <{ch.encode('utf-16-be').hex().upper()}>")
        lines.append("endbfchar")
    lines += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(lines).encode("latin-1")


def repair(src, dst, refs=()):
    ref = reference([src, *refs])
    doc = fitz.open(src)
    done, skipped, seen = [], [], set()
    for pno in range(doc.page_count):
        for fo in doc.get_page_fonts(pno):
            xref, ftype, name, enc = fo[0], fo[2], fo[3], fo[5]
            if xref in seen or ftype != "Type0" or "Identity" not in (enc or ""):
                continue
            seen.add(xref)
            try:
                _n, _e, _t, buf = doc.extract_font(xref)
            except Exception:                                          # noqa: BLE001
                continue
            n, own = _font_table(buf) if buf else (0, {})
            if own:
                continue                         # carries its own cmap: its layer is sound
            table = ref.get((_base(name), n))
            if not table:
                skipped.append((xref, name, "no reference"))
                continue
            tu, sx = _tounicode(doc, xref)
            # agreement on the letters/digits its ToUnicode states (a different glyph order
            # would disagree almost everywhere)
            pairs = [(g, t) for g, t in tu.items() if len(t) == 1 and t.isalnum() and g in table]
            agree = sum(1 for g, t in pairs if table[g].lower() == t.lower())
            if pairs and agree < 0.6 * len(pairs):
                skipped.append((xref, name, f"reference disagrees {agree}/{len(pairs)}"))
                continue
            mapping = dict(table)
            for g, t in tu.items():              # keep what it states for glyphs the
                mapping.setdefault(g, t)         # reference does not know (ligatures, symbols)
            stream = _cmap_stream(mapping)
            if sx:
                doc.update_stream(sx, stream)
            else:
                nx = doc.get_new_xref()
                doc.update_object(nx, "<<>>")
                doc.update_stream(nx, stream)
                doc.xref_set_key(xref, "ToUnicode", f"{nx} 0 R")
            done.append((xref, name, len(tu), len(mapping), f"{agree}/{len(pairs)}"))
    doc.save(dst, garbage=0, deflate=True)
    return done, skipped


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    refs = a[a.index("--ref") + 1:] if "--ref" in a else []
    done, skipped = repair(a[0], a[1], refs)
    for d in done:
        print("rewrote", d)
    for s in skipped:
        print("skipped", s)
