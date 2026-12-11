#!/usr/bin/env python3
"""The chemistry-structure machinery of paper_extraction (step FIGC), run for an NCERT figure.

    python code/figc_bridge.py probe <pdf> <page_index> '<bbox_frac json>'
    python code/figc_bridge.py check <input.json> <output.json> <svg_dir>

User, 2026-11-19: "for organic part of our ncerts ... draw their smiles as we did in paper
extraction, draw the accurate smiles for them". NEET papers and NCERT chapters get their drawn
structures the same way: an agent reads each printed structure into a SMILES card
(agents/figc-structure-reader.md), and code -- never the agent -- checks and draws it. That code
lives in `paper_extraction/code`:

  checks/FIGC.py  every SMILES parses (RDKit), every name rebuilds the same molecule (OPSIN),
                  every printed word is drawn or excluded
  lib/chem_cards  condensed formulas and text groups match their SMILES; the drawings
  lib/print_fit   a drawing from the SMILES turned and mirrored to the printed pose

Imported read-only from there, never copied: one reader brief, one set of checks, one renderer.
Both pipelines call their package `lib`, so this runs as its own process with
paper_extraction/code first on the path and the NCERT code dir removed. Prints one JSON object on
its last line.

WHY NOT THE PAPER'S VECTOR CHECK. The NCERT PDFs draw a structure's atom letters (C, H, O, Cl,
NO2, OCH3) as vector OUTLINES, not text, so lib/print_trace sees bonds with no atoms ("labels:
skeleton only") and lays any SMILES with the same skeleton on them: in the 2026-11-19 pilot the
correct aniline failed and TOLUENE passed (p261), and 1-chloro-2,4-dinitrobenzene could not pass
at all (p269). So the check is the paper's route for picture-printed booklets -- RDKit, OPSIN
rebuilding each name from an independent reading, every printed word -- and each structure is
drawn from its checked SMILES, posed as printed (lib/print_fit). Where a trace does recognise the
printed atom labels and every species lies on it, the book's own vector geometry is drawn
(layout "booklet"), as for the NEET booklets. The NCERT watermark is stripped first.
"""

import copy
import re
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER_CODE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "paper_extraction", "code")
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, PAPER_CODE)

_spec = importlib.util.spec_from_file_location("ncert_pdf_watermark", os.path.join(HERE, "pdf_watermark.py"))
pdf_watermark = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pdf_watermark)

_spec = importlib.util.spec_from_file_location("ncert_book_glyphs", os.path.join(HERE, "book_glyphs.py"))
book_glyphs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(book_glyphs)

ROOT = os.path.dirname(HERE)
_DOCS = {}
#: the font name the outline letters are handed to print_trace under (drawn serif, as printed)
OUTLINE_FONT = "NCERT-outline"


def _install_outline_letters(pdf):
    """print_trace reads a structure's labels from TEXT; NCERT draws them as outlines. Each outline
    read as a letter (book_glyphs) joins the page's text glyphs, and its path leaves the bonds.
    D is deuterium: a label of its own, matched to a SMILES [2H]."""
    from lib import print_trace as pt
    if getattr(pt, "_ncert_outlines", None) == pdf:
        return
    orig_glyphs = getattr(pt, "_ncert_orig_glyphs", pt._glyphs)
    orig_subpaths = getattr(pt, "_ncert_orig_subpaths", pt._subpaths)
    orig_graph = getattr(pt, "_ncert_orig_graph", pt._mol_graph)
    orig_read = getattr(pt, "_ncert_orig_read", pt.read)
    pt._ncert_orig_glyphs, pt._ncert_orig_subpaths, pt._ncert_orig_graph = orig_glyphs, orig_subpaths, orig_graph
    pt._ncert_orig_read = orig_read
    letters = set()
    state = {"found": []}

    def key(r):
        return tuple(round(v, 1) for v in (r[0], r[1], r[2], r[3]))

    def read(page, rect_pt, keep_words=()):
        # the letters first: read() takes the page's paths before its text
        state["found"] = book_glyphs.outline_glyphs(page, rect_pt, pdf)
        letters.clear()
        letters.update(key(d["rect"]) for d, _c, _s in state["found"])
        tr = orig_read(page, rect_pt, keep_words)
        # THE LETTERS ARE DRAWN AS THE BOOK'S OWN OUTLINES, never re-typed from the reading: the
        # reading only serves the atom-for-atom match. Re-typed, a misread showed (2026-11-19:
        # outline-printed names such as "1,2-Dimethylbenzene" came out "Beuauraeue"). Added
        # after read() built the bonds, so they are drawing only.
        for d, _c, _s in state["found"]:
            for sp in orig_subpaths(d):
                if sp.points:
                    sp.book_letter = True
                    tr.subpaths.append(sp)
        return tr

    def glyphs(page, rect):
        out = orig_glyphs(page, rect)
        found = state["found"]
        if not found:
            return out
        heights = sorted(d["rect"].height for d, ch, _s in found if ch.isalpha() and ch.isupper())
        cap = heights[len(heights) // 2] if heights else max(d["rect"].height for d, _c, _s in found)
        for d, ch, _s in found:
            r = d["rect"]
            letters.add(key(r))
            # a capital is ~0.7 em tall: one size for every letter of the figure, so a label's
            # letters share a line; a digit or sign well below cap height is a script
            small = r.height < 0.8 * cap and not ch.isalpha()
            size = (r.height / 0.7) if small else cap / 0.7
            if ch in "+-" and not small:
                size = cap / 0.7
            out.append(pt.Glyph(ch, (r.x0, r.y0, r.x1, r.y1), (r.x0, r.y1), size, OUTLINE_FONT,
                                "#000000", False))
        return out

    def subpaths(drawing):
        r = drawing.get("rect")
        if drawing.get("type") == "f" and r is not None and key(r) in letters:
            return []
        return orig_subpaths(drawing)

    def mol_graph(mol):
        M = orig_graph(mol)
        for atom in mol.GetAtoms():
            if atom.GetAtomicNum() == 1 and atom.GetIsotope() == 2 and atom.GetIdx() in M:
                M.nodes[atom.GetIdx()]["el"] = "D"
        return M

    orig_svg = getattr(pt, "_ncert_orig_svg", pt.svg)
    pt._ncert_orig_svg = orig_svg

    def svg(trace, *args, styles=None, **kw):
        return orig_svg(trace, *args, styles=styles or _Serif(), **kw)

    pt._glyphs, pt._subpaths, pt._mol_graph, pt.read, pt.svg = glyphs, subpaths, mol_graph, read, svg
    pt.ELEMENTS.add("D")
    pt._ncert_outlines = pdf


def _doc(pdf):
    import pymupdf
    path = pdf if os.path.isabs(pdf) else os.path.join(ROOT, pdf)
    if path not in _DOCS:
        doc = pymupdf.open(path)
        pdf_watermark.strip(doc)
        _DOCS[path] = doc
    return _DOCS[path]


def _rect(page, bbox_frac):
    w, h = page.rect.width, page.rect.height
    x0, y0, x1, y1 = bbox_frac
    return [x0 * w, y0 * h, x1 * w, y1 * h]


def _use_chapter_pdf():
    """figure_plugins opens a `source_pdf` against the NEET booklet folder (_source). Here it is
    the chapter PDF, watermark stripped: point the lookup at it."""
    import figure_plugins
    figure_plugins._source = _doc
    return figure_plugins


def probe(pdf, page_index, bbox_frac):
    """Vector strokes inside the figure box, embedded pictures there, and the printed words."""
    import pymupdf
    from lib import figure_text
    doc = _doc(pdf)
    page = doc[int(page_index)]
    rect = pymupdf.Rect(_rect(page, bbox_frac))
    strokes = sum(1 for d in page.get_drawings() if pymupdf.Rect(d["rect"]).intersects(rect))
    pictures = sum(1 for i in page.get_image_info() if pymupdf.Rect(i["bbox"]).intersects(rect)
                   and pymupdf.Rect(i["bbox"]).get_area() > 0.2 * rect.get_area())
    text = figure_text.printed_text(doc, page.number, list(rect), 72)
    return {"strokes": strokes, "pictures": pictures, "printed_text": text}


def _item(inp):
    """The paper check's item for one NCERT figure. `source_pdf` is left out on purpose: without
    it the check does not lay the SMILES on the (label-blind) print trace -- see the docstring."""
    doc = _doc(inp["source_pdf"])
    page = doc[int(inp["page_index"])]
    return {"figures": [{"figure_id": f["figure_id"], "printed_text": f.get("printed_text"),
                         "page": int(inp["page_index"]), "bbox": _rect(page, inp["bbox_frac"])}
                        for f in inp.get("figures") or []]}


def _compose(cells, per_row):
    """render_figure_cards.compose: the species drawings side by side, each with its label."""
    spec = importlib.util.spec_from_file_location("paper_render_cards",
                                                  os.path.join(PAPER_CODE, "render_figure_cards.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.compose(cells, per_row)


class _Serif(dict):
    """print_trace.svg styles: every font serif, as NCERT letters its structures (Bookman)."""

    def get(self, key, default=None):
        return {"serif": True}


def _book_drawing(inp, box, species, stem, whole=False):
    """{status, layout "book", svg, species_svgs, book_match} or None when a species is not a
    printed structure atom for atom (the card then gets the posed RDKit drawing).

    `whole`: a reaction or resonance SCHEME -- the figure's every path (arrows, curved arrows, the
    structures) and every letter drawn, not only the matched structures."""
    from lib import print_trace
    import figure_plugins
    pdf = inp["source_pdf"] if os.path.isabs(inp["source_pdf"]) else os.path.join(ROOT, inp["source_pdf"])
    _install_outline_letters(pdf)
    try:
        trace = figure_plugins.trace_of(inp["source_pdf"], 72, box["page"], box["bbox"])
    except Exception:                                                      # noqa: BLE001
        return None
    # not print_trace.usable(): it wants a ring or a 3-atom labelled chain, and the book's H-C-C-H
    # of ethane is neither -- every species must still lie on a BONDED printed structure below
    if trace is None:
        return None
    results, problems = print_trace.assign(trace, species)
    if problems or not results or any(r.get("shown_as") != "structure" for r in results):
        return None
    G = trace.graph
    pad = 0.25 * trace.L

    def box_of(comps):
        xs, ys = [], []
        for comp in comps:
            for _u, _v, data in G.subgraph(comp["nodes"]).edges(data=True):
                seg = data.get("segment")
                if seg is not None:
                    xs += [seg.a[0], seg.b[0]]
                    ys += [seg.a[1], seg.b[1]]
            for n in comp["nodes"]:
                data = G.nodes[n]
                if data["kind"] in ("label", "h_leaf"):
                    xs += [data["label"].bbox[0], data["label"].bbox[2]]
                    ys += [data["label"].bbox[1], data["label"].bbox[3]]
                else:
                    xs.append(data["pos"][0])
                    ys.append(data["pos"][1])
        if not xs:
            return None
        return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)

    def crop(b):
        """The book's art inside box b, as printed: every path (bonds, outline letters, dots,
        charges, curved arrows) whose middle lies in it; typeset text in it, upright only (an
        italic name under a structure is the card's caption already)."""
        def inside(bb):
            cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            return b[0] <= cx <= b[2] and b[1] <= cy <= b[3]
        subs = {id(sp) for sp in trace.subpaths if inside(sp.bbox)}
        glyphs = {id(g) for g in trace.glyphs if g.font != OUTLINE_FONT
                  and "Italic" not in (g.font or "") and inside(g.bbox)}
        return print_trace.svg(trace, keep_subpaths=subs, keep_glyphs=glyphs, box=b, scale=2.0,
                               styles=_Serif())

    comps = [trace.components[res["component"]] for res in results]
    full = box_of(comps)
    if full is None:
        return None
    if whole:
        # a scheme as printed: every path of the figure (arrows and reagents included) and its
        # upright typeset text -- the outline letters are among the paths
        svg = print_trace.svg(trace, scale=2.0, styles=_Serif(),
                              keep_glyphs={id(g) for g in trace.glyphs if g.font != OUTLINE_FONT
                                           and "Italic" not in (g.font or "")})
    else:
        svg = crop(full)
    per_species = []
    for comp in comps:
        b = box_of([comp])
        per_species.append(crop(b) if b else None)
    out = {"status": "drawn", "layout": "book", "svg": _write(stem + ".svg", svg), "species_svgs": []}
    for n, one in enumerate(per_species, 1):
        out["species_svgs"].append(_write("%s_s%d.svg" % (stem, n), one) if one else None)
    return out


def _book_copy(inp, box, species, stem):
    """{status "drawn", layout "book", svg, species_svgs [], book_match} -- the figure as the book
    prints it, as vectors: every path in the figure box (bonds, the outline letters, numbering,
    lone-pair dots, arrows, wedges) and every typeset character in it, in the book's own colours.

    User, 2026-11-20, on a drawing laid out from its SMILES: "we want everything same ... as it
    is in the ncert, the C nodes the numbering the electron lone pairs and everything". The card's
    SMILES are checked on their own (RDKit, OPSIN, printed words); `book_match` says whether each
    one was also laid atom for atom on the printed bonds (print_trace.assign)."""
    import pymupdf
    from lib import print_trace
    import figure_plugins
    pdf = inp["source_pdf"] if os.path.isabs(inp["source_pdf"]) else os.path.join(ROOT, inp["source_pdf"])
    doc = _doc(inp["source_pdf"])                 # watermark stripped
    page = doc[int(box["page"])]
    clip = pymupdf.Rect(box["bbox"]) & page.rect
    if clip.is_empty or clip.width < 2 or clip.height < 2:
        return None
    # the print itself, as vectors: the page region placed on a page of its own, exported to SVG
    # with every character as its glyph outline (the book's fonts, not a substitute)
    out = pymupdf.open()
    one = out.new_page(width=clip.width, height=clip.height)
    one.show_pdf_page(one.rect, doc, page.number, clip=clip)
    svg = one.get_svg_image(matrix=pymupdf.Matrix(2, 2), text_as_path=True)
    # a tinted panel behind the figure (NCERT's pink / green boxes) is the page's, not the figure's
    svg = re.sub(r"<path[^>]*fill=\"#(?:[c-f][0-9a-f]){3}\"[^>]*/>", "", svg, flags=re.I)
    svg = re.sub(r"<rect[^>]*fill=\"#(?:[c-f][0-9a-f]){3}\"[^>]*/>", "", svg, flags=re.I)
    # did each SMILES also lie atom for atom on the printed bonds? (recorded, not required)
    match = None
    if species and not os.environ.get("NCERT_FIGC_NO_MATCH"):
        try:
            _install_outline_letters(pdf)
            trace = figure_plugins.trace_of(inp["source_pdf"], 72, box["page"], box["bbox"])
            if trace is not None:
                results, problems = print_trace.assign(trace, species)
                match = not problems and all(r.get("shown_as") == "structure" for r in results)
        except Exception:                                                  # noqa: BLE001
            match = None
    return {"status": "drawn", "layout": "book", "svg": _write(stem + ".svg", svg),
            "species_svgs": [], "book_match": match}


def _write(path, svg):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return path


def check(input_path, output_path, svg_dir, draw_only=False):
    """{ok, msg, cards:[{figure_id, status, layout, svg, species_svgs}]}.

    The paper step's own check (checks/FIGC.py) and render_figure_cards' extra card checks run
    unchanged; a passing card is drawn (see the module docstring). `draw_only`: a card that
    already passed is drawn again without re-running the checks (the `draw` verb)."""
    with open(input_path, encoding="utf-8") as fh:
        inp = json.load(fh)
    with open(output_path, encoding="utf-8") as fh:
        output = json.load(fh)
    figure_plugins = _use_chapter_pdf()
    from lib import chem_cards, print_fit, print_trace

    item = _item(inp)
    if draw_only:
        ok, msg = True, "ok (drawn again; checks passed before)"
    else:
        spec = importlib.util.spec_from_file_location("paper_check_figc",
                                                      os.path.join(PAPER_CODE, "checks", "FIGC.py"))
        figc_check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(figc_check)
        ok, msg = figc_check.check(output, item=item)
    if ok and "error" not in output and not draw_only:
        # render_figure_cards.py's two extra checks: a condensed formula, and a group printed as
        # text on a structure, must hold exactly the SMILES's atoms
        wrong = [s.get("smiles") for c in output.get("figures") or [] for s in c.get("species") or []
                 if s.get("condensed") and not chem_cards.condensed_matches(s["condensed"], s.get("smiles"))]
        if wrong:
            ok, msg = False, "condensed formula does not match its SMILES: %s" % ", ".join(map(str, wrong))
        wrong = [p for c in output.get("figures") or [] for s in c.get("species") or []
                 for p in chem_cards.text_groups_match(s)]
        if ok and wrong:
            ok, msg = False, "; ".join(wrong)
    if not ok:
        return {"ok": False, "msg": msg}
    if "error" in output:
        return {"ok": True, "msg": "agent reported an error: %s" % output["error"], "cards": []}

    crop = inp["figures"][0]["image"]
    crop = crop if os.path.isabs(crop) else os.path.join(ROOT, crop)
    box = item["figures"][0]
    os.makedirs(svg_dir, exist_ok=True)
    stem = os.path.join(svg_dir, os.path.basename(output_path).split(".")[0])
    cards = []
    for card in output.get("figures") or []:
        entry = {"figure_id": card.get("figure_id"), "status": None, "layout": None,
                 "svg": None, "species_svgs": []}
        if card.get("kind") == "not_a_structure":
            entry["status"] = "not_a_structure"
            cards.append(entry)
            continue
        # 0. THE BOOK'S OWN FIGURE, copied as vectors -- every structure card, any notation
        # (user, 2026-11-20: "we want everything same ... as it is in the ncert")
        copied = _book_copy(inp, box, card.get("species") or [], stem)
        if copied:
            entry.update(copied)
            cards.append(entry)
            continue
        # Fischer, Haworth, Newman and sawhorse projections and polymer repeating units: no
        # renderer draws them as printed -- a skeletal drawing of a Haworth sugar is a different
        # notation from the book's (paper rule, render_figure_cards "notation"). The checked
        # SMILES stays on the card. Known from the card's own words.
        said = " ".join([card.get("text") or "", card.get("note") or "", card.get("not_drawn") or ""]
                        + [s.get("note") or "" for s in card.get("species") or []])
        if card.get("not_drawn") or re.search(
                r"Haworth|Fischer|Newman|sawhorse|repeating unit|polymer|\bmonomer\b", said, re.I):
            entry.update(status="not_on_print", reason="notation")
            cards.append(entry)
            continue
        species = card.get("species") or []
        # 1. THE BOOK'S OWN DRAWING (user, 2026-11-19: "we need the exact same ... as they are in
        # the ncert"). The outline letters are read back (book_glyphs), so the trace has the
        # print's atoms AND bonds; when every SMILES lies atom for atom on a printed structure
        # (print_trace.assign: elements, H counts, bond orders), the structures are drawn on the
        # book's geometry with the book's lettering -- only the structures and what is printed on
        # them (charges), never the caption text around them (CHE12L-ch10-p290's "α-amino acid"
        # came out "a-amino acid" from the text layer).
        if species:
            booklet = _book_drawing(inp, box, species, stem, whole=bool(card.get("scheme")))
            if booklet:
                entry.update(booklet)
                cards.append(entry)
                continue
        card = copy.deepcopy(card)
        fits = print_fit.fit(crop, species) if os.path.exists(crop) else [None] * len(species)
        for sp_, pose in zip(card.get("species") or [], fits):
            if pose and not sp_.get("orient"):
                sp_["orient"] = {"mirror": pose["mirror"], "turn": pose["turn"]}
        if card.get("scheme"):
            svg = chem_cards.scheme_svg(card)
        else:
            cells = [(s.get("label") or "", chem_cards.species_picture(s))
                     for s in card.get("species") or []]
            per_row = 2 if len(cells) == 4 else min(len(cells), 3) or 1
            svg = _compose(cells, per_row) if cells else None
        if svg:
            entry.update(status="drawn", layout="print_fit", svg=_write(stem + ".svg", svg),
                         print_fit=[{"mirror": f["mirror"], "turn": f["turn"]} if f else None
                                    for f in fits])
        else:
            entry.update(status="not_on_print", reason="render")
        for n, sp_ in enumerate(card.get("species") or [], 1):
            one = chem_cards.species_picture(sp_)
            entry["species_svgs"].append(_write("%s_s%d.svg" % (stem, n), one) if one else None)
        cards.append(entry)
    return {"ok": True, "msg": msg, "cards": cards}


def main():
    verb = sys.argv[1]
    if verb == "probe":
        res = probe(sys.argv[2], sys.argv[3], json.loads(sys.argv[4]))
    elif verb == "check":
        res = check(*sys.argv[2:5])
    elif verb == "draw":
        res = check(*sys.argv[2:5], draw_only=True)
    else:
        raise SystemExit(f"unknown verb {verb}")
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
