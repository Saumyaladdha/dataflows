"""The PRINTED DESIGN of each NCERT book: page grid, furniture, palette and type.

    from lib.ncert_design import design_for, normalise_page
    d = design_for("BIO11L")          # or "BIO12O", "CHE11L", "PHY11L" ...
    d.trim_pt                         # (612.0, 784.0) -- the canonical sheet
    d.text_box(page_side="verso")     # (x0, y0, x1, y1) in points on that sheet

Why this module exists, and why it is keyed the way it is
---------------------------------------------------------
`export_ncert_chapter_html.py` keys every layout constant off the chapter id's first three
letters -- `BIO`, `CHE`, `PHY` -- so `BIO11L` and `BIO12O` get the same page. Measured against
the source PDFs that is wrong in both directions:

  * Class 11 Biology and Class 12 Biology are DIFFERENT designs. Class 11 prints a pale-green
    header band closed by a grey strip, with the folio in a white tab on that strip and a green
    bar across the foot. Class 12 prints a dark-green top rule with a brown block on the outer
    end, a leaf motif, no footer bar, and the folio in an orange tab two-thirds of the way down
    the outer margin. Keying on `BIO` alone means one of the two is always rendered as the
    other.

  * The older and the latest edition of the SAME class are the SAME design. BIO11O ch3 and
    BIO11L ch3 measure identically -- band #e1ecb6 to y 0.0804, grey strip to 0.0934, footer
    #cbdf7f from 0.9585, folio tab 0.0572 x 0.0460 of the sheet -- and so do BIO12O ch7 and
    BIO12L ch6 (top rule #4b7336, brown block #745a21, hero #d3ead4, divider #f7941d). The
    editions differ in their CONTENT (chapters renumber, sections are removed) and in the
    imprint line at the foot; they do not differ in their typography.

So the design key is (SUBJECT, CLASS) and the edition selects only the imprint line. That is
what lets "generate the new NCERT too" be a data change rather than a second renderer.

The canonical sheet, and why pages must be normalised onto it
-------------------------------------------------------------
Measured over 20 chapter PDFs, every NCERT Biology book sets the SAME text block in absolute
points, on a 612 x 784pt sheet (215.9 x 276.6 mm):

    recto (odd folio)   body x  60.0 -> 420.0      inner margin  60pt
    verso (even folio)  body x 192.0 -> 552.0      outer margin 192pt (the marginal rail)
    measure                     360.0pt            identical on both

    Class 11 text top  y ~104pt, foot ~714pt
    Class 12 text top  y  ~88pt, foot ~715pt

The scans do NOT all carry that sheet. `inputs/ncert/latest/Class_12th/Biology/Chapter_*.pdf`
are 568.8 x 777.6pt, and their body text sits at x 38.4 / 170.4 -> 530.4. That is not a
different book: 60.0 - 38.4 = 21.6 and 612.0 - 568.8 = 43.2 = 2 x 21.6, i.e. the SAME page with
21.6pt trimmed off each side and 3.2pt off the head and foot. Rendering those pages at their own
page size is what makes the new Class 12 book come out narrower than Class 11 and narrower than
its own older edition -- three page sizes for one physical book. `normalise_page` measures the
offset off the page's own text block and puts every page back on the canonical sheet, so a
fraction means the same thing in every book.

Two chapters in that folder (Class_12th/Biology/Chapter_1.pdf and Chapter_11.pdf) are A4
595.3 x 841.9pt with NO text layer at all -- pure scans. They cannot be normalised by
measurement and are the A2L agent's job, not this module's; `normalise_page` says so rather
than guessing an offset.

Every number below was measured, and the measurement is named next to it. Nothing here is
chosen for looks.
"""

# --------------------------------------------------------------------------------------------
# The canonical sheet. 612 x 784pt = 8.5 x 10.889in = 215.9 x 276.6mm.
# Measured as the page size of 18 of the 20 Biology chapter PDFs sampled across both editions
# and both classes (the two exceptions are the textless A4 scans named in the docstring).
CANONICAL_TRIM_PT = (612.0, 784.0)

_PT_PER_IN = 72.0
_MM_PER_IN = 25.4


def pt_to_mm(v):
    return v / _PT_PER_IN * _MM_PER_IN


class Design:
    """One book's printed design. Read-only; built from the table below."""

    def __init__(self, key, **kw):
        self.key = key
        self.__dict__.update(kw)

    # ---- the text block -------------------------------------------------------------------
    def text_box(self, page_side):
        """(x0, y0, x1, y1) in points of the body text block on the canonical sheet.

        `page_side` is "recto" (odd printed folio, binding on the left, wide margin RIGHT) or
        "verso" (even folio, wide margin LEFT). NCERT mirrors the rail every page; a renderer
        that does not mirror puts body text in the margin on half the book.
        """
        W = self.trim_pt[0]
        inner, measure = self.inner_margin_pt, self.measure_pt
        if page_side == "verso":
            x0 = W - inner - measure
        else:
            x0 = inner
        return (x0, self.text_top_pt, x0 + measure, self.text_foot_pt)

    def rail_box(self, page_side):
        """(x0, x1) in points of the WIDE outer margin -- where marginal figures and the folio
        tab live. This is the half of the page the current exporter throws away."""
        W = self.trim_pt[0]
        x0, _, x1, _ = self.text_box(page_side)
        return (x1, W) if page_side == "recto" else (0.0, x0)

    def frac(self, x_pt=None, y_pt=None):
        """Point -> fraction of the canonical sheet, for CSS written in percentages."""
        W, H = self.trim_pt
        if x_pt is not None and y_pt is not None:
            return (x_pt / W, y_pt / H)
        return (x_pt / W) if x_pt is not None else (y_pt / H)

    def imprint(self, edition):
        """The line NCERT prints at the foot. This is the ONLY thing the edition changes.

        Measured: older Biology prints a bare `2022-23`; the latest Class 11 prints `2024-25`;
        the latest Class 12 prints `Reprint 2026-27`. The extractor reads the real string off
        the page -- this is the fallback for a page whose foot did not extract, and the value a
        reviewer compares against.
        """
        return self.imprint_by_edition.get(edition, self.imprint_by_edition.get("L", ""))

    def __repr__(self):
        return f"<Design {self.key} {self.trim_pt[0]:.0f}x{self.trim_pt[1]:.0f}pt>"


# ================================================================================================
# THE MEASURED TABLE.
#
# Keys are (SUBJECT, CLASS). Edition is deliberately NOT part of the key -- see the module
# docstring for the measurement that says the two editions share one design.
#
# Furniture geometry is in POINTS on the canonical sheet, converted from the fractions measured
# with `page.get_drawings()` on the real PDFs. The measurement command and the page it was taken
# from is named on each block so a future change can be checked rather than argued about.
# ================================================================================================

_BIO_COMMON = dict(
    trim_pt=CANONICAL_TRIM_PT,
    # Measured identical in every Biology chapter sampled, both classes, both editions:
    # recto body x 60.0 -> 420.0, verso 192.0 -> 552.0, measure 360.0pt on all of them.
    inner_margin_pt=60.0,
    measure_pt=360.0,
    # Body type. 10.5pt is the modal span size reported by PyMuPDF on every Biology chapter
    # (`body_text_size_pt` in ncert/layout/*.json). Leading measured off consecutive baselines.
    body_pt=10.5,
    leading=1.27,
    body_font='"Bookman Old Style", Bookman, "TeX Gyre Bonum", Georgia, serif',
    display_font='"Century Gothic", "TeX Gyre Adventor", "URW Gothic", Avenir, sans-serif',
    sans_font="Arial, Helvetica, sans-serif",
    ink="#231f20",          # measured run colour of body text on every Biology page
    # THE WATERMARK IS DETECTED BUT NEVER DRAWN (owner's instruction, 2026-10-22).
    # It is a fixed-position IMAGE on every page -- bbox 65.7,192.3 -> 530.6,657.1 on BIO11L ch3,
    # identical on all 14 pages -- so it still has to be RECOGNISED (`is_watermark` below), or a
    # figure cutter files "(c) NCERT / not to be republished" as artwork. Recognising it and
    # drawing it are different decisions: these renders are an internal reading aid, the
    # watermark adds nothing to them, and it sits directly over the body text. So the detector
    # stays and the render omits it. There is deliberately no colour or angle here to draw from.
    draw_watermark=False,
)

_DESIGNS = {
    # --------------------------------------------------------------------------------------
    # CLASS 11 BIOLOGY -- "the green band book".
    # Measured on inputs/ncert/latest/Class_11th/Biology/Chapter_3.pdf (Plant Kingdom) and
    # inputs/ncert/older/Class_11th/Biology/"4 3. Plant Kingdom.pdf". The two are identical to
    # four decimal places on every rectangle below; only the imprint line differs.
    # --------------------------------------------------------------------------------------
    ("BIO", "11"): dict(
        _BIO_COMMON,
        name="NCERT Biology, Class XI",
        # Text grid. MEASURED ACROSS 81 PAGES of this design, body text only (furniture
        # filtered): tops run 64-67pt, bottoms 713-729pt. The earlier 104 -> 714 was a MEDIAN
        # page, not the block -- a median page starts low because it opens under a heading.
        # Using it as the block made the text area 2.5 to 4 lines shorter than the book's on
        # every page, so `fit_factor` reported pages needing up to 142% and the renderer
        # shrank and then clipped them. The block runs from just under the grey header strip
        # (ends 73.1pt) to just above the foot band. See code/measure_text_block.py.
        text_top_pt=88.0,
        text_foot_pt=729.0,
        # --- header band: pale green to y 63, then a grey strip to y 73 ---------------------
        # get_drawings on p002: #e1ecb6 full width y -0.0244 -> 0.0804 ; #d1d3d4 y -> 0.0934.
        header_band=dict(fill="#e1ecb6", y0_pt=0.0, y1_pt=63.0),
        header_strip=dict(fill="#d1d3d4", y0_pt=63.0, y1_pt=73.1),
        # --- folio: a WHITE rounded tab sitting on the grey strip, in the outer margin ------
        # #ffffff w 0.0572 h 0.0460, y 0.0638 -> 0.1098 ; x recto 0.8137, verso 0.1275.
        folio=dict(style="tab", fill="#ffffff", ink="#231f20",
                   w_pt=35.0, h_pt=36.0, y0_pt=50.0,
                   x_recto_pt=498.0, x_verso_pt=78.0,
                   radius_pt=8.0, font="display", size_pt=13.0, weight=700,
                   # The tab is open at the bottom: it is a rounded notch hanging off the band.
                   radius_corners="top"),
        # --- running head: on the grey strip, OUTSIDE the folio -----------------------------
        # Measured bbox y 0.0819 -> 0.0960 (= 64.1 -> 75.1pt), i.e. on the strip.
        # verso prints the SUBJECT ("Biology"), recto the CHAPTER TITLE ("Plant Kingdom"):
        # read off BIO11L ch3 p002 ("24 Biology") and p007 ("Plant Kingdom 29").
        running_head=dict(y_pt=64.0, size_pt=11.0, smallcaps=True, ink="#231f20",
                          font="body", verso="subject", recto="chapter_title",
                          # sits at the INNER end of the strip, the folio taking the outer end
                          inset_pt=78.0),
        # --- foot: a green bar across the full width, imprint centred on it -----------------
        # #cbdf7f x 0.0008 -> 0.9992, y 0.9585 -> 1.0238 (bleeds off the foot).
        footer_bar=dict(fill="#cbdf7f", y0_pt=751.5),
        imprint=dict(y_pt=747.0, size_pt=8.0, font="sans", ink="#000000"),
        # --- the chapter-opening page -------------------------------------------------------
        # p001 carries a full-bleed gradient IMAGE over the band, running green -> white.
        # Sampled down the page: #cde084 at y0.01, #d5e597 at 0.09, white by ~0.44.
        opener=dict(
            kind="gradient",
            gradient=("#cbdf7f", "#e1ecb6", "#f6f8e8", "#ffffff"),
            gradient_stops_pt=(0.0, 150.0, 285.0, 345.0),
            # QR code, measured bbox 449.0,85.9 -> 534.0,170.9 (85 x 85pt, outer margin).
            qr=dict(x_recto_pt=449.0, x_verso_pt=78.0, y_pt=86.0, size_pt=85.0),
            # Title block: "CHAPTER n" then the title, small caps, in the accent blue.
            # bbox 0.3224 -> 0.5784 x, 0.3244 -> 0.4084 y on p001 => x 197pt, y 254 -> 320pt.
            title=dict(x_pt=197.0, y_pt=254.0, chapter_size_pt=20.0, title_size_pt=24.0,
                       ink="#1b75bb", smallcaps=True, font="body", weight=700,
                       line_gap_pt=22.0),
            # Contents rail: italic cyan, left column, measured x 0.098 -> 0.243 (60 -> 149pt),
            # first entry y 0.4518 (354pt), pitch 0.0271 of the page (21.2pt).
            contents=dict(x_pt=60.0, y_pt=354.0, width_pt=132.0, size_pt=10.0,
                          ink="#00a9d4", italic=True, pitch_pt=21.2, panel_fill=None),
            # The opening prose starts beside the rail, not under it.
            body_x_pt=173.5, body_top_pt=354.0,
        ),
        accent="#1b75bb",          # chapter title / section heading blue, measured on p001
        heading_ink="#00a9d4",     # x.y section headings, measured on p002 ("3.1 ALGAE")
        heading_size_rel=1.24,     # measured size_rel of a section heading against body
        imprint_by_edition={"O": "2022-23", "L": "2024-25"},
    ),

    # --------------------------------------------------------------------------------------
    # CLASS 12 BIOLOGY -- "the brown-and-green rule book".
    # Measured on inputs/ncert/latest/Class_12th/Biology/Chapter_6.pdf (Evolution) and
    # inputs/ncert/older/Class_12th/Biology/Old_ncert_Bio_Chapter_7.pdf (the same chapter in
    # the older numbering). Identical furniture; the latest is the cropped scan, so its
    # fractions are converted through normalise_page before being compared.
    # --------------------------------------------------------------------------------------
    ("BIO", "12"): dict(
        _BIO_COMMON,
        name="NCERT Biology, Class XII",
        # Text grid: first body line top y 88pt (median over 5 older chapters; the latest
        # measures 84.4 + 3.2 crop = 87.6), foot 715pt.
        text_top_pt=88.0,
        text_foot_pt=715.0,
        # --- top rule: dark green across, brown block on the OUTER end ----------------------
        # #4b7336 y 0 -> 31.8pt full width; #745a21 from the outer edge, 146.3pt wide.
        header_band=dict(fill="#4b7336", y0_pt=0.0, y1_pt=31.8),
        header_corner=dict(fill="#745a21", w_pt=146.3),
        # The leaf-and-figure motif is a real IMAGE hanging below the rule on the outer end:
        # image block 0,0 -> 568.8,76.9 on p002 (the strip), motif occupying its outer 143px.
        header_motif=dict(w_pt=153.0, h_pt=100.0),
        # --- folio: an ORANGE tab bleeding off the outer edge, two-thirds down --------------
        # #f7941d x recto 0.8379 -> 1.0382, y 0.7850 -> 0.8259, plus a 0.0064-tall underbar
        # at y 0.8288 with a white gap between. Converted through the 21.6/3.2pt crop.
        folio=dict(style="bleed-tab", fill="#f7941d", ink="#ffffff",
                   w_pt=114.0, h_pt=31.8, y0_pt=613.6,
                   x_recto_pt=498.0, x_verso_pt=0.0,
                   underbar_h_pt=5.0, underbar_gap_pt=2.2,
                   font="sans", size_pt=15.0, weight=700,
                   # the number sits at the INNER end of the tab, the tab bleeding outward
                   align="inner", pad_pt=14.0, radius_pt=0.0, radius_corners=None),
        # --- running head: plain small sans, no strip --------------------------------------
        # 'BIOLOGY' bbox y 0.0766 -> 0.0869 => 62.8 -> 70.8pt; x 0.8717 -> 0.935 => 517 -> 553.
        running_head=dict(y_pt=62.8, size_pt=8.0, smallcaps=False, ink="#666666",
                          font="sans", verso="subject", recto="chapter_title",
                          inset_pt=60.0, uppercase=True, weight=700),
        # --- foot: no bar. Just the imprint, centred. ---------------------------------------
        footer_bar=None,
        imprint=dict(y_pt=758.0, size_pt=9.0, font="sans", ink="#000000"),
        # --- the chapter-opening page -------------------------------------------------------
        # Hero #d3ead4 y 31.7 -> 300.1pt full bleed; orange divider #f7941d y 308.9 -> 339.3
        # with a white gap above it; contents panel #ffe6cb x 79.4 -> 241.1, y 328.2 -> 569.3;
        # green plate #4c7335 behind the illustration x 336 -> 502, y 84.6 -> 181.1.
        opener=dict(
            kind="hero",
            hero=dict(fill="#d3ead4", y0_pt=31.8, y1_pt=300.1),
            divider=dict(fill="#f7941d", y0_pt=308.9, y1_pt=339.3, gap_fill="#ffffff"),
            qr=dict(x_recto_pt=76.0, x_verso_pt=76.0, y_pt=52.0, size_pt=96.0),
            # Illustration plate, outer half of the hero.
            plate=dict(fill="#4c7335", x_pt=336.0, y_pt=85.0, w_pt=166.0, h_pt=96.0),
            # "CHAPTER n" and the title, set LARGE in the display sans, ranged left.
            # bbox 0.0675 -> 0.3077 x, 0.2038 -> 0.2373 y => x 41pt, y 158pt; title y 214pt.
            title=dict(x_pt=41.0, y_pt=158.0, chapter_size_pt=26.0, title_size_pt=30.0,
                       ink="#231f20", smallcaps=False, font="display", weight=400,
                       line_gap_pt=56.0, letter_spacing_pt=-0.9),
            contents=dict(x_pt=79.4, y_pt=328.2, width_pt=161.7, size_pt=10.0,
                          ink="#231f20", italic=True, pitch_pt=24.0, panel_fill="#ffe6cb",
                          panel_radius_pt=12.0, panel_pad_pt=12.0,
                          # the grey shadow tab under the panel, measured #d7d9d8
                          panel_shadow="#d7d9d8"),
            body_x_pt=312.0, body_top_pt=328.2,
        ),
        accent="#00a744",          # section heading green, measured on "6.1 ORIGIN OF LIFE"
        heading_ink="#00a744",
        heading_size_rel=1.33,
        imprint_by_edition={"O": "2022-23", "L": "Reprint 2026-27"},
    ),
}

# --------------------------------------------------------------------------------------------
# THE OTHER FOUR BOOKS.
#
# There are SIX designs across this corpus, not three. That is the finding the owner's nine
# reference pages settle, and it is why `_SUBJECT_PROFILES` in the old exporter -- keyed on
# `BIO`/`CHE`/`PHY` alone -- could never render more than a third of the books correctly:
#
#   CHE11  No header band anywhere. `UNIT n` set in red #ed1b2f at the top RIGHT, the title
#          under it in dark blue #2d2b7e closed by a cyan #8fd8ec rule. An Objectives panel in
#          the left column ruled cyan top and bottom, body text in TWO columns.
#   CHE12  A COMPLETELY different book from CHE11 -- not a variation of it. A mauve #c5a9c4
#          hero with an #b592b6 foot rule, a cream #ffedaa badge carrying `Unit` in a script
#          face over a 145pt drop number, the title reversed out in white over the mauve, and
#          an Objectives block ruled with a 21pt coral #e67e78 bar down its left edge. Body
#          pages set a script-face section title in the outer margin over a coral rule.
#   PHY11  Opener CENTRED (every other book ranges left): the chapter line, then the title
#          between two cyan #00abd0 gradient bars. Contents in a bordered #c7e7f0 box.
#          Body pages are TWO EQUAL COLUMNS under a running head closed by a 6pt cyan rule.
#   PHY12  The book already rendered as PHY12O-ch01, with marginal figure columns and a grey
#          running-header tab.
#
# They are registered so `design_for` resolves rather than raising, and everything measured so
# far is recorded -- but they are NOT in MEASURED_KEYS. Biology is the book that has been
# checked page by page against its own PDFs; rendering chemistry on a grid nobody has measured
# would state a fidelity it has not earned. `render_html.py` refuses an unmeasured book unless
# `--allow-unmeasured` is passed, and stamps the output when it is.
_PROVISIONAL = {
    ("CHE", "11"): dict(
        _BIO_COMMON, name="NCERT Chemistry, Class XI",
        text_top_pt=104.0, text_foot_pt=714.0,
        # Measured CHE11L-ch01 (2026-11-06): running head y0 0.0604, bottom 0.0741; the first
        # body line starts at 0.0915, a 12pt heading's box at 0.0899 (p014 `Solution`) -- the
        # 0.11 Biology band ate the first line of every page.
        head_cut_frac=0.08,
        # ...measured from the page BOTTOM when a chapter's sheet is taller: ch02/ch03 print on
        # 784.5pt pages with the extra height at the TOP (head bottom 707.5-708pt above the page
        # bottom in ch01-ch03, first body line at most 696pt above it), so 0.08 let ch02's
        # `structure of atom 37` head into the text and lost every folio (2026-11-07).
        head_cut_from_bottom_pt=702.0,
        # Two columns either side of the page's middle (79-310pt | 324-555pt); split there when
        # display-maths fragments hide the gutter from the left-edge clustering (p014).
        gutter_split=True,
        # `1.2 NATURE OF MATTER`, `SUMMARY`, running heads: InDesign All Caps, absent from the
        # text layer (`Nature of Matter`, `chemistry`); measured CHE11L-ch01 p004/p006.
        caps_topic_headings=True,
        # `EXERCISES` on a green tab drawn as a vector rectangle (CHE11L-ch01 p025).
        tab_headings=True,
        # Exercises (CHE11L-ch01 p025-p028): `1.6` in Bookman #231f20 at x 103pt, the question
        # hung at 142pt.
        question_ink="#231f20", question_hang_pt=39.0,
        # chapter-exact.html is set from the print (`render_print`): ground + live text at the
        # printed positions. The InDesign PDF's text layer is exact (CHE11L-ch01, 2026-11-07).
        print_render=True,
        # its QR code is on the opener only; a square margin portrait is a figure (p015)
        qr_opener_only=True,
        # A caption's `Fig. 1.6` label is set bold-italic; a body line opening with `Fig. 1.6
        # helps to visualise these relations.` (p009, plain Bookman) is prose, not a caption.
        # A picture inside a display equation (p010's `SI unit of mass / SI unit of volume`,
        # placed as an image) is part of that equation, not a figure (user, 2026-11-07).
        caption_label_set=True, equation_art_inline=True,
        header_band=None, header_strip=None, header_corner=None, header_motif=None,
        footer_bar=None,
        folio=dict(style="plain", fill=None, ink="#231f20", w_pt=30.0, h_pt=14.0,
                   y0_pt=60.0, x_recto_pt=520.0, x_verso_pt=60.0, font="body",
                   size_pt=10.0, weight=700, radius_pt=0.0, radius_corners=None, align="inner",
                   pad_pt=0.0),
        running_head=dict(y_pt=62.0, size_pt=9.0, smallcaps=True, ink="#231f20",
                          font="body", verso="subject", recto="chapter_title", inset_pt=60.0, caps=True),
        imprint=dict(y_pt=752.0, size_pt=9.0, font="sans", ink="#000000"),
        opener=None, accent="#00adef", heading_ink="#00adef", heading_size_rel=1.2,
        body_columns=2,
        imprint_by_edition={"O": "2022-23", "L": "2024-25"},
    ),
    ("CHE", "12"): dict(
        _BIO_COMMON, name="NCERT Chemistry, Class XII",
        # Measured CHE12L-ch01 (Reprint 2026-27, Bullzip print, 576 x 784.8pt; 2026-11-12): body
        # lines from y 65.3 to 700; NO running head at the top -- the head and folio are set at
        # the FOOT (`Chemistry  2` at y 708.3, x 60/125.5; `3  Solutions` at x 448/470 on a
        # recto) over a yellow #ffcb04 tab, the imprint at 762.
        text_top_pt=64.0, text_foot_pt=701.0,
        head_cut_frac=0.075, foot_cut_frac=0.897,
        # The PDF's text layer holds every glyph at its printed place (Symbol/MTExtra pieces
        # decoded by render_print), so chapter-exact.html is set from the print.
        print_render=True,
        # Script headings (BallroomTango: `Expressing`, `Summary`, `Exercises`, `Objectives`,
        # `Unit`) are printed as five offset copies -- lib/shadow_text.
        shadow_copies=True,
        # the opener's `Unit 4` badge is not the title; a two-line title joins (ch04)
        title_lines_join=True,
        # display faces kept as printed ink in the print-rendered page (render_print)
        ground_fonts=("BallroomTango", "Crazy1", "Garamond"),
        # panel letters `(a)` `(b)` print at the TOP-LEFT of each panel (Fig. 2.2, ch02 p002)
        panel_letters_above=True,
        qr_opener_only=True,
        # `Fig. 1.1:` is set Bookman-DemiItalic, the caption Bookman-LightItalic 9.5pt.
        caption_label_set=True, equation_art_inline=True,
        # Exercises (p027-p030): `1.1` Bookman-Demi at x 64.6, the question hung at 93.8.
        question_ink="#231f20", question_hang_pt=29.2,
        header_band=None, header_strip=None, header_corner=None, header_motif=None,
        footer_bar=None,
        folio=dict(style="underline", fill=None, ink="#231f20", w_pt=24.0, h_pt=10.0,
                   y0_pt=708.0, x_recto_pt=448.0, x_verso_pt=118.0, font="body",
                   size_pt=9.5, weight=400, rule="#ffcb04", radius_pt=0.0,
                   radius_corners=None, align="inner", pad_pt=0.0),
        running_head=dict(y_pt=708.0, size_pt=9.5, smallcaps=False, ink="#231f20",
                          font="body", verso="subject", recto="chapter_title", inset_pt=60.0),
        imprint=dict(y_pt=762.0, size_pt=8.0, font="sans", ink="#000000"),
        opener=dict(kind="badge-hero",
                    hero=dict(fill="#c5a9c4", y0_pt=64.0, y1_pt=252.0,
                              rule_fill="#b592b6", rule_h_pt=14.0),
                    badge=dict(fill="#ffedaa", w_pt=116.0, h_pt=143.0)),
        accent="#ed191f", heading_ink="#ed191f", heading_size_rel=1.2,
        body_columns=1,
        imprint_by_edition={"O": "2022-23", "L": "Reprint 2026-27"},
    ),
    ("PHY", "11"): dict(
        _BIO_COMMON, name="NCERT Physics, Class XI",
        text_top_pt=96.0, text_foot_pt=714.0,
        header_band=None, header_strip=None, header_corner=None, header_motif=None,
        footer_bar=None,
        folio=dict(style="plain", fill=None, ink="#00acd2", w_pt=30.0, h_pt=14.0,
                   y0_pt=56.0, x_recto_pt=520.0, x_verso_pt=60.0, font="body",
                   size_pt=10.0, weight=400, radius_pt=0.0, radius_corners=None,
                   align="inner", pad_pt=0.0),
        # The running head is closed by a 6pt cyan rule across the full measure, with the
        # chapter title at one end and the subject at the other.
        running_head=dict(y_pt=56.0, size_pt=9.0, smallcaps=False, ink="#00acd2",
                          font="body", verso="subject", recto="chapter_title",
                          inset_pt=60.0, rule="#00b0d6", rule_h_pt=6.0),
        imprint=dict(y_pt=752.0, size_pt=9.0, font="sans", ink="#000000"),
        opener=dict(kind="centred-bars",
                    bars=dict(fill="#00abd0", h_pt=16.0, gradient=True)),
        accent="#00aad5", heading_ink="#00aad5", heading_size_rel=1.0,
        body_columns=2,
        imprint_by_edition={"O": "2022-23", "L": "2024-25"},
    ),
    ("PHY", "12"): dict(
        _BIO_COMMON, name="NCERT Physics, Class XII",
        text_top_pt=96.0, text_foot_pt=714.0,
        header_band=dict(fill="#c6eafb", y0_pt=0.0, y1_pt=34.0),
        header_strip=None, header_corner=None, header_motif=None, footer_bar=None,
        folio=dict(style="plain", fill="#c6eafb", ink="#231f20", w_pt=36.0, h_pt=18.0,
                   y0_pt=716.0, x_recto_pt=560.0, x_verso_pt=16.0, font="display",
                   size_pt=11.0, weight=700, radius_pt=0.0, radius_corners=None,
                   align="inner", pad_pt=0.0),
        running_head=dict(y_pt=10.0, size_pt=9.0, smallcaps=True, ink="#3c3c3c",
                          font="display", verso="subject", recto="chapter_title",
                          inset_pt=98.0, tab_fill="#f3efe7"),
        imprint=dict(y_pt=752.0, size_pt=9.0, font="sans", ink="#000000"),
        opener=None, accent="#00adef", heading_ink="#6d6e71", heading_size_rel=1.2,
        body_columns=1,
        imprint_by_edition={"O": "2022-23", "L": "2024-25"},
        # Exercises (PHY12L ch01 p042-p044): `1.21` in Bookman-Demi #231f20 at x 192pt, the
        # question hung at 220pt -- not the accent cyan Class 11 prints its numbers in.
        question_ink="#231f20", question_hang_pt=28.0,
    ),
}
for _k, _v in list(_PROVISIONAL.items()):
    _DESIGNS.setdefault(_k, _v)

# Only these two have been measured page by page against their own source PDFs.
MEASURED_KEYS = {("BIO", "11"), ("BIO", "12")}


# --------------------------------------------------------------------------------------------
# PER-EDITION OVERRIDES.
#
# The (SUBJECT, CLASS) design stays the base. An entry here is merged over it for that EXACT
# book (subject, class, edition) and no other; L/O/M books have no entry and come out exactly
# as before. The merge is shallow, so a nested dict (folio, running_head, opener) is given
# whole -- built from the base's own dict, so every key it does not name stays the base's.
# --------------------------------------------------------------------------------------------
_B11 = _DESIGNS[("BIO", "11")]
# The book is set in Walkman-Chanakya905 (Norma/Bold/BoldI), a LEGACY font: its glyphs sit on
# Latin code points, so naming it in CSS would draw `CO2` as Devanagari. The Latin bits
# (`CO2`, `ECG`, folios) are Bookman, as in the English book, so Bookman leads and the Unicode
# Devanagari falls through to a Devanagari serif.
_HINDI_FONT = ('"Bookman Old Style", Bookman, "TeX Gyre Bonum", "Noto Serif Devanagari", '
               'Kokila, Mangal, Georgia, serif')

_EDITION_OVERRIDES = {
    # --------------------------------------------------------------------------------------
    # CLASS 11 BIOLOGY, HINDI (BIO11H) -- the green band book, set in Hindi.
    # Measured on source_pdfs/new/class_11/biology_hindi/Chapter_15.pdf (PageMaker 7.0 ->
    # Ghostscript, folios 193-204, Reprint 2026-27) against the English
    # source_pdfs/new/class_11/biology/Chapter_15.pdf (same folios, 2024-25), page by page.
    #
    # SAME SHEET, OTHER WINDOW. Both PDFs carry a 612 x 820.8pt MediaBox and the furniture
    # sits on it identically (band #e1ecb6 to 82.0, strip #d1d3d4 to 92.2, foot #cbdf7f from
    # 769.3, folio tab x 78/498 -- MediaBox y from the top). The English CropBox is
    # (0, 19.1, 612, 801.7); the Hindi one is (18, 18, 594, 802.8): 576 x 784.8pt, 18pt off
    # each side. So every Hindi page coordinate = English - 18 in x and + 1.1 in y, and the
    # pipeline works in the page's own points ("own sheet" in extract_page_layout), which is
    # why the absolute numbers below move while the design does not. The opener gradient
    # samples identically at the same MediaBox point (#cde083 at 20pt ... #ffffff by 360pt).
    # Where the Hindi print really differs from the English: type (Chanakya 14pt), the head's
    # inset, the folio size, the QR's height, the imprint's height, and heading sizes.
    # --------------------------------------------------------------------------------------
    ("BIO", "11", "H"): dict(
        name="NCERT Biology, Class XI (Hindi)",
        # PyMuPDF page rect on all 12 pages (CropBox 18,18 -> 594,802.8).
        trim_pt=(576.0, 784.8),
        # Body lines: recto x 42.0 -> 402.0 (p003/p005/p007/p009), verso 174.0 -> 534.0
        # (p002/p004/p006/p008) -- the English 60/192 grid less the 18pt crop; measure 360.
        inner_margin_pt=42.0,
        # Text grid: the English block (88 -> 729) moved +1.1pt onto this window. This
        # chapter's body lines fall inside it: tops 101.0-104.2 (95.0 on p010, a figure
        # label), deepest bottom 718.0 (p009).
        text_top_pt=89.1,
        text_foot_pt=730.1,
        # Body type: 14.0pt on 20,864 of the 26,158 characters between head and foot (20,303 of
        # them Walkman-Chanakya905Norma); Latin runs in Bookman-Light 10pt inside it. Baseline pitch 16.1pt (130 line pairs; 15.8 on
        # 64) => 16.1 / 14 = 1.15.
        body_pt=14.0,
        leading=1.15,
        body_font=_HINDI_FONT,
        # No display (gothic) face anywhere in the chapter: titles, heads and headings are
        # all Chanakya Bold.
        display_font=_HINDI_FONT,
        # --- header band and strip: same fills, MediaBox band 82.0 / strip 92.2 ----------------
        # get_drawings, every page: #e1ecb6 y -18.0 -> 64.0 ; #d1d3d4 -6.6 -> 74.2.
        header_band=dict(fill="#e1ecb6", y0_pt=0.0, y1_pt=64.0),
        header_strip=dict(fill="#d1d3d4", y0_pt=64.0, y1_pt=74.2),
        # --- folio: the same white tab --------------------------------------------------------
        # #ffffff 35 x 36pt, y 51.0 -> 87.0; x recto 480.0 (p001/p003...), verso 60.0
        # (p002/p004...). The number is Bookman-Demi 10.0pt #231f20 (`193` x 487.9-507.6,
        # y 63.6-73.6 on p001) -- the English ch15 sets it 11pt. Body face, not display.
        # (p008's `200` is printed as five offset Bookman copies -- faux bold, that page only.)
        folio=dict(_B11["folio"], y0_pt=51.0, x_recto_pt=480.0, x_verso_pt=60.0,
                   size_pt=10.0, font="body"),
        # --- running head: Chanakya Bold on the strip, at the TEXT BLOCK's edge ---------------
        # recto chapter title `शरीर द्रव तथा परिसंचरण` 11.0pt at x 43.7, y 62.5 -> 74.0
        # (p001/p003/.../p011); verso subject `जीव विज्ञान` 10.0pt ending x 533.5, y 63.3 -> 73.8
        # (p002/.../p012), i.e. 42.5pt in from the trim. English ch15 starts its recto head
        # at 66.0 in these coordinates -- the Hindi head is set 22pt further out. No small
        # caps (Devanagari has no case); the face is the Bold.
        running_head=dict(_B11["running_head"], y_pt=62.5, size_pt=11.0, size_verso_pt=10.0,
                          smallcaps=False, weight=700, inset_pt=43.0),
        # --- foot: the same green bar; the imprint sits ON it, lower than in English ----------
        # #cbdf7f x -17.5 -> 593.5, y 751.3 -> 802.3 (bleeds off the foot), every page.
        footer_bar=dict(fill="#cbdf7f", y0_pt=751.3),
        # `Reprint 2026-27` Arial 8.0pt #000000, x 259.3 -> 316.7 (centred on 288), y 762.0 ->
        # 772.9 on all 12 pages (the English 2024-25 line is at 745.7, i.e. 746.8 here).
        imprint=dict(y_pt=762.0, size_pt=8.0, font="sans", ink="#000000"),
        # --- the chapter-opening page (p001) --------------------------------------------------
        opener=dict(
            _B11["opener"],
            # same full-bleed gradient image (1275 x 750px), bbox -16,-18 -> 596,342: the
            # English stops moved +1.1pt onto this window
            gradient_stops_pt=(0.0, 151.1, 286.1, 346.1),
            # QR 85 x 85pt at 431.0,117.0 -> 516.0,202.0: 30pt LOWER than the English
            # (449,85.9 = 431,87.0 here). x_verso is the English 78 less the 18pt crop --
            # this chapter opens on a recto, so the verso value is derived, not seen.
            qr=dict(x_recto_pt=431.0, x_verso_pt=60.0, y_pt=117.0, size_pt=85.0),
            # `अध्याय 15` Chanakya Bold 26.0pt #0074bd at x 178.1, y 250.7; the title 30.0pt at
            # y 289.4, one line. No small caps.
            title=dict(_B11["opener"]["title"], x_pt=178.1, y_pt=250.7, chapter_size_pt=26.0,
                       title_size_pt=30.0, ink="#0074bd", smallcaps=False),
            # Contents rail: Chanakya 13.0pt #00aeef from x 42.0, first entry y 351.5; one-line
            # entries 20.4-20.7pt apart (351.5/372.2, 407.9/428.3/449.0). The entry text is
            # slanted (span flags 6), its number `15.1` upright (flags 4).
            contents=dict(_B11["opener"]["contents"], x_pt=42.0, y_pt=351.5, size_pt=13.0,
                          ink="#00aeef", pitch_pt=20.6),
            # opening prose x 155.5 -> 515.6 from y 351.6
            body_x_pt=155.5, body_top_pt=351.6,
        ),
        # Opener title #0074bd (p001); section headings `15.1 रुधिर` Chanakya Bold 18.0pt
        # #00aeef (p001, `सारांश` p011, `अभ्यास` p012), `15.1.1` 16.0pt #00aeef. 18 / 14 = 1.29.
        # (English ch15 prints the same two colours; the base's #1b75bb/#00a9d4 are ch3's.)
        accent="#0074bd",
        heading_ink="#00aeef",
        heading_size_rel=1.29,
        # The print reads `Reprint 2026-27`; the build strips `Reprint ` off a read imprint, so
        # the fallback is the bare years.
        imprint_by_edition={"O": "2022-23", "L": "2024-25", "H": "2026-27"},
        # chapter-exact.html is set from the print (`render_print`): the text layer, through
        # lib/hindi_layer, holds every line at its printed place.
        print_render=True,
        # the Chanakya faces stay printed ink in the print-rendered page; render_print matches
        # by prefix, which takes Walkman-Chanakya905Norma, -Bold and -BoldI
        ground_fonts=("Walkman-Chanakya",),
        # The QR is on the opener only: p001 is the one page with a square 60-120pt image.
        qr_opener_only=True,
        # A caption's label is SET: `चित्र 15.1` / `15.2` / `15.4` Chanakya Bold 13pt before the
        # caption in Norma 13pt (p002, p006, p010; p008's `चित्र 15.3` the same in #6d6f71),
        # `तालिका 15.1` Bold (p003); a sentence citing one -- `(चित्र 15.2)` p007, `(चित्र
        # 15.3)` p008/p009 -- is plain Norma 14pt.
        caption_label_set=True,
    ),
}
# Books in `_EDITION_OVERRIDES` measured page by page against their own PDFs.
MEASURED_EDITIONS = {("BIO", "11", "H")}


def parse_book_id(book_id):
    """'BIO11L-ch03' or 'BIO11L' -> ('BIO', '11', 'L'). Raises on anything else.

    The edition letter is REQUIRED and is never inferred. A book id without it is the single
    most dangerous input this pipeline takes: the two editions renumber their chapters, so
    guessing the edition fetches a different chapter's text and presents it as this one's
    (CLAUDE.md records the case -- Principles of Inheritance is ch4 of the latest Class XII and
    ch5 of the older).

    `H` is the HINDI print of the latest edition (BIO11H). Same chapter numbers and the same
    printed folios as `L`, but a different book: other text, its own PDFs, and its pages cut
    from the sheet through a different window (see `_EDITION_OVERRIDES`). Never fall back
    from H to L or the other way -- that puts the English chapter's text in the Hindi chapter.
    """
    head = (book_id or "").split("-")[0].upper()
    if len(head) != 6 or not head[3:5].isdigit() or head[5] not in "LOMH":
        raise ValueError(
            f"book id {book_id!r} is not <SUBJ><CLASS><EDITION> (e.g. BIO11L, BIO12O)")
    return head[:3], head[3:5], head[5]


def design_for(book_id):
    """The Design for a book id. Raises for a book whose design is not in the table."""
    subject, klass, edition = parse_book_id(book_id)
    try:
        spec = _DESIGNS[(subject, klass)]
    except KeyError:
        raise KeyError(
            f"no measured design for {subject} class {klass}. Designs are keyed by "
            f"(subject, class) -- add one by measuring that book's own pages, never by "
            f"copying another class's numbers.") from None
    over = _EDITION_OVERRIDES.get((subject, klass, edition))
    if over is None:
        return Design(f"{subject}{klass}", **spec)
    # Its own key: export_rows writes one STYLE row per design key from the first book id in
    # sorted order, and `BIO11H` sorts before `BIO11L` -- a shared key would publish the Hindi
    # page as the English book's style.
    return Design(f"{subject}{klass}{edition}", **dict(spec, **over))


def is_measured(book_id):
    subject, klass, edition = parse_book_id(book_id)
    if (subject, klass, edition) in _EDITION_OVERRIDES:
        return (subject, klass, edition) in MEASURED_EDITIONS
    return (subject, klass) in MEASURED_KEYS


def a2l_join(book_id):
    """Whether the build takes A2L's measured layout for this book.

    Not for Physics. Its PDFs carry a full text layer whose boxes, fills and rules are exact,
    and A2L's estimates made the build worse: an `n: null` continuation in the other column
    became a page-wide box (the same text twice), Table 1.1 was boxed over its own text, the
    running head lost its rule and the folio its type, and two uncaptioned table crops were cut
    from A2L's boxes (PHY11L ch01, 2026-10-28; every defect gone with the join off)."""
    subject, klass, _ = parse_book_id(book_id)
    # CHE11 too: an InDesign PDF with an exact text layer, and the A2L join set a column-
    # continued paragraph whole in its first column, boxed the `Balancing a chemical equation`
    # panel off its own text, and doubled box titles (CHE11L-ch01, 2026-11-06).
    # CHE12 likewise: its Bullzip print carries the full layer (CHE12L, 2026-11-12).
    return subject != "PHY" and (subject, klass) not in (("CHE", "11"), ("CHE", "12"))


# --------------------------------------------------------------------------------------------
# NORMALISING A CROPPED SCAN ONTO THE CANONICAL SHEET
# --------------------------------------------------------------------------------------------

def normalise_page(page_w_pt, page_h_pt, body_x0_pt, design, page_side):
    """(dx, dy, note) that puts a scanned page back on the canonical sheet.

    Add dx/dy to every point coordinate measured on the scan to get its position on the
    canonical sheet. Returns dx=dy=0.0 for a page that is already canonical.

    `body_x0_pt` is the left edge of the page's own body text block, which is what makes this a
    MEASUREMENT rather than a guess: the sheet may be cropped by any amount, but the text block
    is set at a known 60pt (recto) / 192pt (verso) from the trim in every Biology book, so the
    difference between where the text actually starts and where the book sets it IS the crop.

    A page with no body text block (an all-figure page, or a textless scan) cannot be measured
    this way. Rather than guess, it falls back to centring the scan on the canonical sheet and
    says so in `note` -- a caller that cares can refuse, and a reviewer can see which pages were
    placed rather than measured.
    """
    W, H = design.trim_pt
    if abs(page_w_pt - W) < 1.0 and abs(page_h_pt - H) < 1.0:
        return 0.0, 0.0, "canonical"

    expected_x0 = design.text_box(page_side)[0]
    if body_x0_pt is None:
        # Centre the crop. Honest, and labelled.
        return ((W - page_w_pt) / 2.0, (H - page_h_pt) / 2.0,
                "centred (no body text block to measure against)")

    dx = expected_x0 - body_x0_pt
    # The vertical crop is assumed symmetric with the horizontal one only when that is what the
    # page sizes say. Measured on the latest Class 12 Biology: 612 - 568.8 = 43.2 (21.6 a side)
    # and 784 - 777.6 = 6.4 (3.2 a side), so the two are NOT the same number and deriving one
    # from the other would be wrong by 18pt.
    dy = (H - page_h_pt) / 2.0
    # A crop should be a few points, not a different page. Anything larger means the page is not
    # this book's sheet at all (the two A4 textless Class 12 scans are the real case), and a
    # silent 100pt shift would put the text block through the header band.
    if abs(dx) > 0.12 * W or abs(dy) > 0.12 * H:
        return ((W - page_w_pt) / 2.0, (H - page_h_pt) / 2.0,
                f"centred (measured offset {dx:.1f},{dy:.1f}pt is too large to be a trim crop; "
                f"page is {page_w_pt:.1f}x{page_h_pt:.1f}pt, book sets {W:.0f}x{H:.0f}pt)")
    return dx, dy, f"uncropped by {dx:.1f},{dy:.1f}pt"


def page_side(printed_folio, page_index):
    """'recto' / 'verso' from the PRINTED folio, falling back to position in the chapter.

    The printed folio is the right answer and the chapter position is not: a chapter starting on
    an even page has every one of its sides flipped relative to its index. Measured on BIO12L
    ch3, whose first page is folio 41 (recto) and on BIO11L ch3, whose first page is folio 23.
    """
    if isinstance(printed_folio, int):
        return "recto" if printed_folio % 2 else "verso"
    return "recto" if page_index % 2 else "verso"


# --------------------------------------------------------------------------------------------
# FURNITURE THAT MUST NEVER BE TREATED AS CONTENT
# --------------------------------------------------------------------------------------------

# The watermark is an IMAGE at a fixed bbox on every page. Measured on BIO11L ch3: all 14 pages
# carry an image block at 65.7,192.3 -> 530.6,657.1 (0.76 x 0.59 of the sheet); BIO12L ch3
# carries the same thing at 45.7,191.1 -> 507.5,652.9. Emitting it as a figure pastes
# "(c) NCERT not to be republished" into the middle of the chapter as if it were artwork.
# 0.86, not 0.84: BIO12L ch01 p021 sets it 0.8400x wide (36,201 -> 500,664 on a 568.8pt
# page) and it went unrecognised by a hair, fusing every panel of Figure 1.15 into one.
_WATERMARK_W_FRAC = (0.70, 0.86)
_WATERMARK_H_FRAC = (0.52, 0.66)
_WATERMARK_CX_FRAC = (0.42, 0.58)
_WATERMARK_CY_FRAC = (0.47, 0.60)


def is_watermark(bbox_frac):
    """True if this fractional bbox is the standing NCERT watermark rather than a figure."""
    x0, y0, x1, y1 = bbox_frac
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    return (_WATERMARK_W_FRAC[0] <= w <= _WATERMARK_W_FRAC[1]
            and _WATERMARK_H_FRAC[0] <= h <= _WATERMARK_H_FRAC[1]
            and _WATERMARK_CX_FRAC[0] <= cx <= _WATERMARK_CX_FRAC[1]
            and _WATERMARK_CY_FRAC[0] <= cy <= _WATERMARK_CY_FRAC[1])


def is_page_ground(bbox_frac):
    """True if this image block is the full-page scan ground, not a figure.

    Every page carries one: BIO11L ch3 p003's image list is the figure (0.70 x 0.73), the page
    ground (0.99 x 1.00) and the watermark (0.76 x 0.59). Pasting the ground in as a figure
    reproduces the whole page inside itself.
    """
    x0, y0, x1, y1 = bbox_frac
    if (x1 - x0) > 0.97 and (y1 - y0) > 0.97:
        return True
    # A FULL-BLEED BAND AT THE FOOT is ground too. BIO11L ch01 p002 (the Ernst Mayr page)
    # fades to green from y 444pt to the trim as one full-width image. Typed as a figure it
    # merged with the portrait into one page-sized "figure", which then swallowed the
    # portrait's caption as a figure label -- the caption vanished from the page, and the
    # band was never drawn. No NCERT figure runs edge to edge and off the foot of the sheet.
    return (x1 - x0) > 0.97 and y1 > 0.99 and y0 > 0.3


def is_tall_ground(bbox_frac):
    """AS TALL AS THE SHEET IS GROUND, however wide (books not yet measured only).

    The Class 11 Physics PDF places its page picture at x 0.04-0.96 from above the head to below
    the foot. Failing `is_page_ground`'s width test it was typed `header art` (it starts at y 0),
    cut by RENDERING the region -- a picture of the whole page, text and all -- and drawn under
    the live text: PHY11L-ch01 printed every line twice (2026-10-28). Biology's openers have
    full-height header art of the same shape, approved as drawn, so this is not applied there."""
    x0, y0, x1, y1 = bbox_frac
    return (y1 - y0) > 0.97 and (x1 - x0) > 0.85


def is_header_art(bbox_frac, design):
    """True if this image block is the page's own header furniture (the Class 11 gradient, the
    Class 12 motif strip) rather than a figure.

    Measured: BIO11L ch3 p001 carries 0,0 -> 612,340.9 (the opener gradient); BIO12L ch3 p002
    carries 0,0 -> 568.8,76.9 (the rule and the leaf motif). The motif strip is drawn MIRRORED
    on recto pages and comes back only 38pt wide once its negative-width bbox is squared up, so
    a width test alone missed it on every odd page -- measured on BIO12L ch6, eight pages each
    emitted a 21x75pt sliver at the trim edge as a figure. Anything flush with the head of the
    sheet and ending inside the header band is furniture; no NCERT figure starts at y=0.
    """
    x0, y0, x1, y1 = bbox_frac
    if y0 > 0.005:
        return False
    return (x1 - x0) > 0.90 or y1 <= 0.16


# The QR code NCERT prints on every chapter opener (it links to the chapter's e-resources).
# Measured 85 x 85pt on BIO11L ch3 p001 (bbox 449.0,85.9 -> 534.0,170.9) and 96 x 96pt on
# BIO12L ch6 p001. It is a real image and worth keeping, but it is FURNITURE: a figure cutter
# that treats it as artwork files it as "Figure 3.0" and an evidence step can quote it.
def is_qr_code(bbox_frac, design):
    x0, y0, x1, y1 = bbox_frac
    W, H = design.trim_pt
    w_pt, h_pt = (x1 - x0) * W, (y1 - y0) * H
    if not (60.0 <= w_pt <= 120.0 and 60.0 <= h_pt <= 120.0):
        return False
    if abs(w_pt - h_pt) > 0.12 * max(w_pt, h_pt):   # a QR is square
        return False
    return y1 < 0.30          # and sits in the head of the opener


__all__ = ["Design", "design_for", "is_measured", "parse_book_id", "normalise_page",
           "page_side", "is_watermark", "is_page_ground", "is_header_art", "is_qr_code",
           "CANONICAL_TRIM_PT", "MEASURED_KEYS", "pt_to_mm"]
