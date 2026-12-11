# LESSONS — every defect this pipeline has shipped, and the rule that stops it

**Read this before changing anything in `code/` or `agents/`.** It is not a style guide. Every
entry below is a real defect that reached a finished-looking file and was caught by a person
reading it, not by a test. The rule under each one is what the code now enforces, and
`code/check_chapter.py` fails the build on most of them.

If you are an agent or an engineer picking this up: the fastest way to do harm here is to make
a page *look* finished. Everything in this file was, at the time, output that looked fine.

---

## 0 · The three rules that generate all the others

**0.1 — NEVER LET A GUESS LOOK LIKE A MEASUREMENT.**
The single most damaging defect in this project's history was not a wrong number. It was 127
invented bounding boxes, all `0.10–0.90` wide and evenly subdivided down the page, that reached
`chapter.json` carrying no indication they were invented. A consumer cannot tell them from
measurements, so it trusts them. Every box now carries `src`: `measured` (PDF text layer),
`agent` (a2l-layout-reader measured the page image), or `estimated` (invented — a reading-order
guess that describes no printed layout). `BOX_NO_PROVENANCE` and `ESTIMATED_GEOMETRY` fail the
build.

**0.2 — A PIPELINE THAT CANNOT DO THE JOB MUST SAY SO, NOT PRODUCE SOMETHING.**
`BIO12L-ch01` is a pure A4 scan: 595.32 × 841.92 pt, **zero** extractable characters, 6,794
image fragments. Everything downstream of the text layer — boxes, marks, folios, running heads,
figure captions, the chapter title, table grids — had no source at all. The pipeline built it
anyway and reported `23 pages, 26 figures, 137 nodes`. Not one measured box. Not one mark. An
empty chapter title. It looked like success. `SCAN_WITHOUT_LAYOUT_AGENT` now fails that build.

**0.3 — CONTENT THAT DOES NOT FIT MUST BE REPORTED, NEVER HIDDEN.**
The sheet is a fixed height with `overflow:hidden`. A `--fit` floor of 0.72 did not make
content fit; it made the overflow invisible — text ran under the footer bar and stopped
mid-sentence. The floor is gone, the factor now says what the page actually needs, and
`PAGE_OVERFLOW` fails the build below 0.72 because at that point the content is on the wrong
page and shrinking is not the fix.

---

## 1 · Input classes — know what you are reading before you read it

| | born-digital | **pure scan** |
|---|---|---|
| count in corpus | most | **8 files** |
| page size | 612 × 784 pt and kin | **595.32 × 841.92 pt (A4)** |
| aspect | 0.781 | **0.707 — a different SHAPE, not a crop** |
| text layer | yes | **zero characters** |
| geometry from | PyMuPDF spans | **a2l-layout-reader ONLY** |

The eight scans: `new/class_12/biology/Chapter_{1,4,7,9,11}.pdf`,
`old/class_12/biology/Old_ncert_Bio_Chapter_{2,3}.pdf`,
`old/class_11/chemistry/P2/6 5. Organic Chemistry….pdf`.

**Rule.** Read the page's own `mediabox`; never assume the design's canonical trim. Forcing
612 × 784 on an A4 scan makes every sheet wider and shorter than the book, and then *no*
coordinate can line up however good the stylesheet is. `sheet_pt`, `sheet_aspect` and
`geometry_source` are on every page record. `SHEET_NOT_CANONICAL` warns.

---

## 2 · Defects in reading the page

| what shipped | why | rule now |
|---|---|---|
| Folio and running head swapped on **every** page — `Biology 4` read as a heading | `4`.bbox[3]=76.49 vs `BIOLOGY`.bbox[3]=76.43; rounding to 1dp sorted them wrongly, flipping recto/verso | sort lines on a **3pt baseline bucket**, never on raw y |
| `Summary` and `Exercises` rendered **empty** | column-first reading order put the heading (y=0.134) after the paragraph (y=0.168) | order blocks by y before column |
| A whole 479-char paragraph bold | the join gave agent text the **first run's** flags | re-locate each formatted substring inside the agent's text |
| `andtypes`, `Linnaeusused`, `andmelongena`, `Allthese`, `undera`, `triploidendosperm`, `Mangovarieties`, `isthe` | page-break stitching joined `text` with a space and `runs` **without** one — and `body` is built from the runs | insert a separator run when stitching; **verified 0 remaining** |
| Exercises flattened into one block | the agent returned them `\n`-separated and `re.sub(r"\s+", " ")` destroyed it | collapse **spaces and tabs only**, never newlines |
| 11 figures on a 1-figure chapter | vector drawing paths clustered into "figures" | only claim a figure on a page that prints `Figure N.M` |
| A header band rendered mid-page under a caption | bands are vector art too | exclude furniture zones from vector clustering |
| `Monocotyledona` (truncated) in a table cell | geometry split the cell | A2S reads table cells; geometry only grids them |

**The agent is usually right and the join is usually wrong.** Twice I "fixed" an agent that had
returned correct output which my own post-processing then destroyed. Check the agent's raw
output before changing its brief.

---

## 3 · Defects in the tree

- **Orphan nodes put 23 pages on one sheet.** 12 `section` nodes were built inline and never
  given a page key; the renderer buckets by page, so they all landed together, every section
  overlapping the next. → every node carries `pages` **or** `page_file`. `ORPHAN_NODES` fails.
- **Nodes created by a late pass escape tagging.** The question-split runs after the tree is
  assembled, so its nodes reached the file with no `belongs`. → tag **after every pass that can
  create a node**, as the last thing before serialisation.
- **Unit pages were dropped, costing 95 words** including the whole Ernst Mayr biography. They
  belong to the book rather than the chapter — which is a reason to *route* them to `UNIT#`
  rows, never a reason to drop or stop printing them. → one tree over the whole file, every
  node tagged `belongs: unit|chapter`.
- **`pages` must list every page of the source file.** Listing only the chapter's made the
  render 2 sheets short and renumbered every folio after them.

---

## 4 · Defects in the render

- **The page template was inferred from whether a crop existed.** `is_opener = any(a["kind"]
  == "header art" …)` is a fact about our pipeline, not about the book. The Unit opener has no
  such crop, so it was drawn as an ordinary page — header band, running head, single measure —
  none of which that page prints; and on the Class 12 scan art was detected everywhere, so
  **all 22 sheets** were drawn as chapter openers. → `page_kind` is **data** on the page
  record: `unit_opener` | `unit_page` | `chapter_opener` | `ordinary`. `ALL_OPENERS` fails.
- **One sheet per source page, always.** 23 PDF pages → 22 sheets means every folio after the
  gap is one short of the book. `SHEET_COUNT` fails.
- **One crop attached to five different figures** (`i019_fig01.png` on pages 5, 8, 12, 17, 19 —
  pages printing different illustrations). `IMAGE_REUSED` fails.
- **Figure boxes outside the page** (`bbox[3] = 1.0739`). `BOX_OUT_OF_PAGE` fails.
- **26 figures, not one caption** — the captions were in the tree as ordinary paragraphs, which
  also corrupts the prose: `False fruits of apple and strawberryin which fruits develop without
  fertilisation` welds a caption onto the next paragraph and changes the biology.
  `FIGURE_NO_CAPTION` fails.
- **Multi-panel figures lose their grouping.** The four Zoological Parks photos are one
  `Figure 1.3` in a 2×2 grid with one caption; floated individually they stack down the page
  and the last is cut off at the footer.
- **Running head printed the chapter title on every page.** The measured string was on the page
  record; the renderer was passed the chapter title instead. Verso prints `Biology`, recto the
  chapter name.
- **No print pagination.** Without `break-after:page` + `@page size`, Cmd-P repaginates and a
  784pt sheet lands across two A4 leaves.

---

## 4b · The page-break defect — now fixed, and why it mattered most

A paragraph printed across two pages is **one node** in the tree (right: a product asking for
"1.2.1 Species, paragraph 2" wants all of it) but **two fragments** on paper. The renderer
emitted the whole node on the first of its pages. Consequences, all of which were reported as
separate defects by separate reviewers:

- the continuation appeared on the wrong page, and the next page began mid-thought
- the first page overfilled, which is what drove `--fit` down and then clipped it
- an external reviewer named every break point in Class 11 ch01 and all four were wrong

`char_ranges` records which characters printed on which page. The renderer now slices the body
and its marks per range and emits each fragment on its own sheet, so the node stays whole in
the data while the render breaks where the book breaks:

| page | ends | next page begins |
|---|---|---|
| 3 | `…biodiversity or the number and` | `types of organisms present on earth` |
| 5 | `…arrangement of organisms. Linnaeus` | `used Systema Naturae as the title` |
| 6 | `…Solanum includes species like nigrum and` | `melongena. Human beings belong…` |
| 7 | `…the next higher category called Phylum. All` | `these, based on the common features` |

**Rule.** Keep the tree semantic and the render page-faithful. Never resolve the tension by
discarding one of them. Marks are character offsets into the whole body, so a fragment must
clip and re-base them; a mark spanning the break survives on both sides.

### Three more fixed in the same pass

- **A heading prints once, where the book prints it.** Every open heading was re-emitted at the
  top of each new page so a page never opened with orphaned prose. NCERT runs section 1.1 across
  pages 3–5 and prints its heading on page 3 only. The re-emit also pushed real content down and
  fed the overflow. The running head is what orients a reader mid-section.
- **A short formatted fragment must land on a word boundary.** The one superscript run on the
  Ernst Mayr page is the `th` of `20th`; scanning forward for `th` found `the` 76 characters
  earlier and rendered `<sup>th</sup>e Harvard University`. Fragments of ≤3 characters now
  require a non-letter after them.
- **Exercises are numbered consecutively — scan for the NEXT EXPECTED number.** Both regexes
  needed a sentence boundary before the numeral, and three of ten exercises have none (`6.`
  follows `Mangifera indica`, `8.` follows `(c) Species Genus Order Phylum`, `10.` follows
  `(v) Genus`). They were dropped, the split `[1,2,3,4,5,7,9]` had gaps, so the whole block was
  left unsplit and rendered as one run-on paragraph with no numbers. Looking for `6.` only once
  `5.` is found removes the ambiguity entirely — `1.7-1.8 million` cannot match, because by
  then the scan wants a different number. Both editions now yield complete runs (1–11, 1–10).

### And the measurement that explained "the content does not fit"

`fit_factor` computes a page's height from the **book's own** measured line counts and pitch.
When it says a page needs 142%, it is not saying the type is too big — it is saying the text
block we give it is smaller than the book's. The design declared 610pt; measured across 81
pages, NCERT sets 643pt typical and 662pt at the deepest. We were 2.5–4 lines short **per
page**, then shrinking the type to hide it. `code/measure_text_block.py` reports this for every
book design; four of twelve were short.

**Rule.** When a derived number looks wrong, check its inputs before adjusting its output.

---

## 5 · The architectural fact

Two external reviews, on two different chapters, reached the same conclusion independently, and
it is correct:

> Keep **two linked representations** — a semantic chapter tree for reading and search, and a
> page-layout representation for PDF-faithful rendering. The pipeline currently tries to
> recover the second from the first *after* the layout information has been discarded.

`char_ranges` is the prerequisite and now exists, and §4b is the first half of the fix: the
render breaks paragraphs where the book breaks them. Figures and marginal content are now
**placed from their measured boxes** rather than floated, which reproduces multi-panel grids
(Figure 1.3's four photographs are two measured crops side by side, and floating them stacked
the columns and cut the last photograph in half) and puts rail content in the rail.

What remains is the opener templates — the unit opener's curved panel, display type and
seahorse, and the chapter opener's large blue title — which need the measured artwork and A2L
on those pages. **Only a MEASURED box may be used for placement**: an estimated one is a
reading-order guess and would place content confidently in the wrong place, so those still
flow.

---

## 6 · Working rules

- **`../.venv/bin/python`, never `python3`.** System python is 3.6 with an ASCII default and
  truncates these files at the first non-ASCII character.
- **Verify a claim against the data before acting on it** — including a claim in this file, and
  including your own earlier analysis. Both external reviews were ~95% accurate; the parts that
  were wrong would have sent me to rewrite working code.
- **`code/check_chapter.py` runs at the end of every build.** Adding a defect without adding
  its check means the next person ships it again. The reason an external reviewer found 60
  things while the build reported 0 is that the build only checked what I had thought to check.
- **Deterministic checks are half the gate.** `a2v-extraction-verifier` (data vs page images)
  and `a2r-render-reviewer` (render vs page images) catch what no rule can: a cropped diagram,
  a heading at the wrong level, a mark on the wrong word. Both halves are required.

---

## 7 · The two renderers — how layout gets to "exact"

The question "how do we make the layout 100% accurate" has a known answer, and both external
reviews pointed at it. Industry practice splits PDF→HTML into two incompatible goals:

> Visual/pixel-perfect approaches output one absolutely-positioned div per text run and look
> nearly identical to the PDF. Semantic/reflow approaches output headings, paragraphs, lists
> and tables, but only approximately match the original layout.

We had been trying to get the first out of the second. Now there are two renderers over **one**
`chapter.json`:

| | `render_from_tree.py` → `chapter.html` | `render_exact.py` → `chapter-exact.html` |
|---|---|---|
| lays out by | reflowing the semantic tree | placing every measured box |
| good for | reading, search, translation, PYQ citation, reflow | looking exactly like the book, print |
| can drift? | yes — reflow depends on the reader's font metrics | no — nothing is laid out, only placed |
| needs | the tree | a **measured** box for every node |

They stay in step because both read the same boxes and the same `char_ranges`.

**`render_exact.py` refuses to place an `estimated` box.** Placing a reading-order guess at
precise coordinates is worse than not placing it: it is confidently wrong. A chapter built from
a scan with no A2L read therefore renders nothing there, and the page says so.

### What actually makes placement exact

Not font matching — **measured line metrics**. `extract_page_layout.py` measures every block's
`line_count` and `line_pitch_pt`, and `build_chapter_json.py` was carrying the pitch and
dropping the count. Everything downstream then fell back to guessing "about 62 characters to a
line" from the character count — and that guess drives `fit_factor`, which decides whether a
page overflows and how far the type is scaled. So **every page's type size was being set from
an estimate when the real number had been measured two steps earlier and discarded.**

The guess was not close: a 26-character paragraph that the book sets on 2 lines was guessed at
0; a 1321-character block set on 19 lines was guessed at 21. With the real numbers a block's
printed height is `line_count × line_pitch_pt` exactly, the exact renderer sets `line-height`
to the measured pitch, and Class 11 ch01's last `PAGE_TIGHT` warning disappeared on its own.

**Rule.** Before improving a heuristic, check whether the thing it estimates is already
measured somewhere upstream and being thrown away. Twice now it was.

---

## 8 · Markdown is a deliverable, not a by-product

`chapter.md` is what a person is handed. It has no CSS to hide behind, so every content defect
is visible in it — and several defects that *looked* like HTML styling problems were content
defects all along. A reviewer's standard, which is the right one:

1. every source paragraph present **once**, no repetition
2. every sentence continuous — **a figure or caption must never interrupt one**
3. headings, lists, questions and sub-questions keep their structure
4. captions separate from lesson text, linked to the right figure
5. scientific names, symbols, numbers and meaningful emphasis preserved
6. tables keep every cell and its row/column relationship
7. every diagram present as a verified asset or a faithful equivalent
8. source wording preserved; source typos handled explicitly, never silently "corrected"

### What was wrong, and the rule

- **A numbered list held one item containing rules 1–3, and then rules 2 and 3 again.** The
  extractor had both the run-on block and the split blocks and kept both, so a reader saw rule
  2 twice. Fixed by the same consecutive-number scan the exercises use, plus a dedup.
  → *When two representations of the same content arrive, pick one. Keeping both is a defect,
  not redundancy.*
- **`- 1.` is not an ordered list.** It prints a bullet in front of a numeral. The number is
  the list marker; `ordered` is now a property of the node.
- **Splitting a node must re-base its marks, not rebuild its text.** `body_md` is *derived*
  from `(body, marks)`. Cutting `"4. "` off the front shifts every offset by three characters,
  and rebuilding `body_md` from the plain body silently dropped every italic in the list —
  `*Mangifera indica*` came out upright. → *Never regenerate a derived field from a stale one.*
- **Letter-spaced captions reach the text layer as `c a t e g o r i e s`** — not a word in any
  search index. Collapsed.
- **`-196⁰C` uses a superscript zero, not a degree sign.** It is not a temperature.
- **`pollinators.You'll`** — a missing sentence space welds two sentences together.
- **`reprint Reprint 2026-27`** — the header added a word the imprint already carried.

### The ordering bug worth remembering

Two passes — the `belongs` tag and the sub-part split — were placed **before**
`_split_exercise_questions`, the pass that *creates* the question nodes they read. Both
silently did nothing for days: walking a tree that does not yet contain the nodes you are
looking for is not an error, it is a no-op. The `belongs` tag left five questions untagged and
the sub-part split found zero questions.

→ **A pass that reads a node kind must run after every pass that can create one.** When a
transformation appears to have no effect, check its position in the sequence before checking
its logic.

---

## 9 · Absolute positioning does not forgive duplication

The exact renderer's first version was *worse* than the reflowed one, and every fault was the
same fault: **one box, one fragment.**

| defect | cause |
|---|---|
| the nomenclature list printed 4× per page | the node's whole body drawn into each of its 4 boxes |
| page continuations appeared on both pages | same — the fragment was never cut to the box |
| all ten exercises stacked at one position | children inheriting the parent `exercises` node's single box |
| seven black rectangles over the text | `fill` is the measured **ink**, painted as a background |
| the table became a run-on sentence | `table_grid` ignored; in a taxonomy table the row/column relationship *is* the content |
| headings lost `1.2.1` | section nodes keep `number` and `title` separately |

In a flow, drawing something twice looks like a repeat. In absolute positioning it stacks in
place, often invisibly. So the rules are:

- a **list** prints one item per box (4 boxes + 4 items is the extractor having measured each)
- a **paragraph split across pages** prints its own `char_ranges` slice in each box
- anything else prints **once**, at its first box — an unattributable box is better left empty
- nodes **sharing** a box are given successive slices of it, weighted by their length
- a `fill` may only be painted if it is a **light** tint; dark means it is ink

---

## 10 · Only an agent that reads the page image can recover artwork

Two of Class 11 ch01's most important images existed nowhere in the pipeline's output, for two
different reasons, and **neither was recoverable without `a2l-layout-reader`**.

**Figure 1.1, the taxonomic hierarchy flowchart.** `cut_figures.py` crops EMBEDDED IMAGE
BLOCKS. A diagram drawn as vector paths is not an image block, so there was nothing to cut, and
NCERT draws most of its flowcharts and labelled cross-sections that way. The figure node
reached `chapter.json` with a caption, a number, and no artwork — and worse, carrying the
CAPTION's box, which is one line tall. Cropping that box gives a 7mm sliver, which an earlier
build shipped. A2L measured the real artwork at `[0.128, 0.19, 0.362, 0.496]` on its
pale-yellow panel; `crop_vector_figures.py` renders that region out of the PDF.

**The Ernst Mayr portrait.** The only crop containing it was a scan of the WHOLE page —
portrait, caption and every word of the biography. Drawing that would print the biography
twice: once as live text, once baked into pixels underneath. Dropping it is correct, and it
takes the photograph with it. There was no figure node at all, because a photograph on a page
whose text layer describes only the prose produces no block. A2L measured the portrait at
`[0.127, 0.383, 0.394, 0.636]` with its caption as a separate box, and that measurement is the
only record that the photograph exists.

**Rules.**
- A figure node's box is frequently its CAPTION's box. Prefer A2L's measured artwork box, and
  write it back onto the node — cropping the right region while leaving the node pointing at
  the caption makes the renderer place the full diagram into a one-line slot.
- A box shorter than ~24pt is a caption line, not artwork. Never crop it.
- When A2L measures a figure the tree has no node for, CREATE the node. The measurement is
  evidence the artwork exists; discarding it loses the artwork permanently.

## 11 · Two more renderer traps

**`height:auto` ignores the box.** `.fig.placed img{width:100%;height:auto}` keeps the file's
own aspect, so a 289×725 crop placed in a 41×53mm box rendered 104mm tall — double its box —
and every figure on the Class 12 pages overlapped the next and ran off the sheet. Use
`object-fit:contain` inside an `overflow:hidden` box: the artwork fits its measured rectangle
undistorted, and a crop whose aspect disagrees with its measurement can never spill again.

**One page, one bucket key.** A page that prints a folio is keyed by the folio; one that does
not is keyed by its file. Mixing them splits a page in two: Figure 1.1 carried `page_file: 008`
and no folio, so it opened a second sheet `f008` beside page 8's own `p8`, and a 9-page chapter
rendered 10 sheets. Resolve the file to its folio before bucketing.

**And the type must fit the box it was measured in.** A title given a flat 24pt inside a box
measured for the book's own setting wraps to three lines and spills over whatever is positioned
beneath it — absolute positioning gives a block no room to push its neighbours away, so it
simply overlaps them. Box height and printed line count are both measured, so the size that
fits is arithmetic: `(box_height / line_count) / leading`.

## 12 · The exact render, compared page by page with the book (BIO11L ch01-03)

Every item below was found by setting `chapter-exact.html` beside the PDF page and was fixed in
the code, so it applies to every chapter built after it. `run_chapter.py` now writes
`chapter-exact.html` on every build; it used to be a separate command, so a rebuilt chapter
could carry a stale exact page or none.

| what shipped | why | rule now |
|---|---|---|
| Every title blue serif; the unit opener is near-black AvantGarde | colour and face were chosen by node KIND in the stylesheet | `ink`, `print_font`, `print_size_pt` are measured per node and win (`_typography`) |
| `UNIT 1` wrapped, its `1` printed on the subtitle; chapter titles over the first paragraph | the size was fitted from box height; a substitute font wraps a one-line title | measured size; one printed line stays one line; book's own line breaks (`line_starts`, matched on letters so small caps work) |
| Paragraphs a line long, last line over the next block | Georgia fallback is wider; the clone font's space is 3.36pt, the book's justified gap 2.64pt | embed TeX Gyre Bonum/Adventor (glyph widths measured equal to Bookman Light); `word-spacing:-0.7pt`; `_FIT_JS` tightens a block to its measured `lines x pitch` |
| Unit opener page bare white | every full-page ground image was excluded | a ground is cut when it is not a flat tone, by xref, at its unclipped bleed rect, de-duplicated |
| Figure and table captions missing from the page | only the artwork box was placed | `caption_box` kept on the node and drawn; table caption set above its grid |
| Exercises ran over the imprint | question nodes lost the block's size and pitch | questions inherit `_TYPO_KEYS`; inline sub-parts stay on one line (`parts_inline`) |
| Table 2.1 printed twice, cells over the grid | the extractor's table region stopped early; 23 cells stayed loose nodes | with an A2S grid, loose cells inside the table area are absorbed (`_absorb_table_cells`) |
| Numbered list run together, rule 4 missing from the next page | 4 items, 2 boxes: all drawn in the first | items distributed over the boxes by measured lines, one hanging-numbered row each |
| Prions and Lichens paragraphs dropped | one text-layer block, three A2 paragraphs; the join kept the first | split on measured line boxes (`_claim_followers`); the reverse case merges (`_claim_absorbed`) |
| Figures 2.1, 2.3, 2.6 printed as bare labels, no artwork | one black path at the watermark's rect touches every drawing; clustering fused the page into one blob, then dropped it | skip watermark-sized paths; only prose (>42 chars) can veto a cluster; one caption takes its whole row/grid of clusters |
| Figure 3.2's vector thalli lost beside its scanned mosses | the caption was already 'used' by the image | a drawing touching an image figure grows it -- unless that would overlap another panel, then it is its own panel |
| A label spanning two panels (`(d) (c)`) merged three figures | label absorption grew one box across its neighbours | a label may not make its figure overlap another |
| Caption and paragraph text printed twice, once inside the crop | crops are renders of a region and reached into neighbouring text | `_trim_figures_from_text` pulls the box clear of any remaining text by the crop pad |
| Paragraph set around a figure ran over its caption | a block was flowed as one rectangle | every printed line placed at its measured box (`line_geom`); flow only where a line cannot be matched |
| Exercise 7 lost its arrows (`Species -> Order -> ...`); the Summary kept text-layer text | the layer lists the Summary paragraph before its heading; in-order alignment left both blocks unmatched, and the book DRAWS the arrows | unmatched blocks are re-paired by content, any order (`_pair_out_of_order`) |
| The line holding `20<sup>th</sup>` printed over the next line | a browser grows a line box to fit a superscript | `sup,sub{line-height:0}` |
| `categories/` printed as `categories` + `/ranks` | the line-start rule pulled any punctuation onto the next line | only opening brackets and quotes move to the next line |
| **Text cut off**: a line stretched with half its words, the next run off the sheet | a line's start matched a repeated word (`pteridophytes`) earlier in the paragraph | the occurrence nearest the expected position wins, and every placed line must hold the letters the book printed there, else the block flows; a line that still overflows is tightened, never clipped |
| Exercises run off the right edge | a node with no measured `line_count` was treated as one line and forbidden to wrap | `nowrap` only for a MEASURED single line |
| Figure 3.1 caption read `(a) ... Figure 3.1 Algae :` | lines grouped by a 3pt baseline bucket, and a row straddled its edge | rows grouped by vertical overlap (`_line_rows`) |
| Figure 3.5 caption began `(b) (a)` | panel labels share the caption's text block | leading label-only rows are split off and join their panels |
| Figure 3.3 panel (a) had no label | the `(a)` is drawn as vector outlines, not text | small drawn marks next to a figure join it (`_absorb_drawn_marks`) |
| Caption and table-cell genus names upright | only caption text kept; A2S cells are plain strings | `caption_marks`, `cell_italics` |
| Match table run-on, then printed twice | A2S had the table but no element was matched to it; then the merged cells became its caption | `_table_from_cells`; merged cell text is cleared |
| `N2-fixing` without its subscript | the `2` is its own line object, measured against itself | sub/superscripts judged against their printed ROW |
| Figure 2.5's three pictures shipped as ONE crop and one CDN link | a figure was one image whatever it printed | lettered panels measured from the PDF (`_find_panels`): one crop, one JSON entry, one HTML image, one MD line and one CDN link each; split only when >=2 letters, each claims a picture, labels included and no overlap -- otherwise the figure stays whole |
| (i)/(ii)/(iii) steps printed as one run-on paragraph | a list with ONE measured box was drawn as one joined body | every list item is its own row with a hanging marker (`1.`, `(i)`, `(a)`) |
| Agent steps found no PDF, every check failed | the runner still read `inputs/ncert/` and `scripts/checks/` after the split | `iter_ncert_files` also walks `source_pdfs/`; checks load from `code/checks/` |
| `Class -- Cyclostomata` printed five times | fake bold: the PDF draws the text 5x, offset <0.4pt | overprinted copies collapse to one bold line (`_drop_overprint`) |
| `...Urochordata or Tunicata...` swallowed into Table 4.1 | the table grew down to any block within 26pt | a block reaching past the table's column band, not starting at its left edge, is not a row |

**Rule.** A render is checked against the page image, not against its own data. Every row
here passed `check_chapter.py`.

## 13 · BIO11L ch02 audited against the PDF, all three deliverables (2026-10-23)

An external audit of `chapter.md` found two defects; comparing the PDF, the JSON, the Markdown
and the printed exact render page by page found sixteen. Text was word-for-word right and
italics were complete -- every defect was structure, typing or placement.

| what shipped | why | rule now |
|---|---|---|
| Table 2.1's Animalia column printed again under the table (MD) and over the grid (HTML) | `_absorb_table_cells` ran once; the column sat past the table box's FIRST right edge | absorb to a fixpoint -- each pass widens the box |
| The QR code a captionless "figure": drawn twice, top of the MD, filed under viruses | the embedded image became a figure as well as `qr code` furniture | a captionless figure on a furniture box is dropped (`_drop_furniture_figures`) |
| `Figure 2.5 Fungi: (a) Mucor`, then `- (b) Aspergillus (c) Agaricus` inside 2.3.2's paragraph | the caption's 2nd line opens with `(b)`, so it was typed a list | a label-led block on the caption's last line is caption (`_absorb_caption_tails`); the stitcher steps over it |
| Sentences cut by Figures 2.3 and 2.6 (`legume` / figure / `roots, etc.`) | the figure sat between the halves in reading order | stitching steps over figures and captions |
| `The three-domain system...` a side `box` | side-note test was left edge + smaller size; a recto's measure starts at x 0.10 | a rail note is also narrow (< 0.40 of the sheet) |
| `2.6 VIRUSES, VIROIDS, PRIONS AND LICHENS` in capitals | the small-caps detector rejected the comma in `IRUSES,` | punctuation allowed inside small-caps spans |
| `CHAPTER 2` missing, title in capitals | A2's title block replaced the layer's true-case two-line element | `_restore_title_lines`: one node per measured line, layer's case |
| Figure 2.4 one combined crop and CDN link | images (b) and (c) overlap by 2pt; clustering fused them | one embedded image per printed letter seeds its own panel |
| Lettered figures linked twice (combined `image` + panels) | the whole-figure crop stayed on the node | a figure with >= 2 panels is carried by its panels only |
| Half-letters down Figure 2.4's left edge | crops are page renders; the pad reached the justified prose edge | crops are pulled clear of prose lines outside the figure |
| Panel (b) carried the top of panel (c) | sibling-stop only fired for non-overlapping panels | overlapping neighbours part at the middle of the overlap |
| `karyogamy` plain in list item (ii) | layer runs covered item (i) only, A2 listed no bold terms | list items take bold/italic from PDF spans inside the list's box |
| Page 12 continuation reflowed one line long, over the next paragraph | only single-page paragraphs got `line_geom` | `frag_line_geom`: each page-break fragment placed at its own measured lines |
| Table 2.1 drawn 50mm short of the book | rows at minimum height | a tinted grid takes its measured depth |
| `(Figure 2.5a)*, Rhizopus*` | the italic run began with `, ` | comma and semicolon stripped from an emphasis run's start |
| 48 passages all holding the same text, node ids that do not exist | ch02's A3/A4 used the block-number join | A3/A4 re-run on the finished tree (`structure_inputs.py`) |
| Figure 2.1's four bacteria (Cocci, Bacilli, Spirilla, Vibrio) one crop and one link | no `(a)` letters, so the lettered panel search gave up | `_named_panels_from_pdf`: drawings named beneath on one baseline become panels (`key` a,b,c names the file) |
| The green foot strip missing on all 13 sheets | design key is `footer_bar`; the renderer read `footer_band`/`foot_band`, ordinary pages only | `footer_bar` drawn on ordinary and chapter-opener pages |

**CDN.** The upload API names a file `<stem>_<ddmmyyyy>.png`, so a same-day re-upload of a
changed crop reuses its URL, and CloudFront keeps serving the copy it cached first (query
strings are ignored). Verify each URL's bytes against `image_sha256` after a re-upload.
A changed crop the map already knows now goes up as `<stem>-<sha8>.png` (`cdn_publish.link`),
so it gets a URL that has never been cached.

## 14 · BIO11L ch03: every lettered figure split into its own CDN links (2026-10-23)

Figures 3.1-3.3 shipped as one combined image each; 3.4 and 3.5 were already split. Each
failed a different way, and each fix is general:

| what shipped | why | rule now |
|---|---|---|
| Figure 3.2's crop printed two lines of body text above it | `apply_agent_figures` took the WATERMARK image into the figure's box | the watermark is never one of a figure's pictures |
| Figure 3.2 whole (4 letters, 4 pictures) | the label `Antheridial branch` joined the nearest LETTER, (b), so (b) reached into (d) | a leftover piece joins the picture it lies against, or a letter if one is nearer |
| Figure 3.3 whole | `(d)` 224pt below the Equisetum was scored "beneath" it and took (b)'s picture | "just beneath" means within 40pt (also splits ch04 Figure 4.19) |
| Figure 3.3 whole | its `(a)` is drawn as paths: 3 text letters, 4 pictures | one absent letter of a..last + one unclaimed picture-sized piece = that panel |
| Figure 3.3 (a) cut without its letter | the drawn `(a)` is 9pt; clusters under 12pt were dropped | panel clustering keeps clusters down to 6pt |
| Figure 3.1 whole | ONE scanned picture, letters painted into the pixels | `_panels_from_raster`: split the picture's ink, take it only if the drawings fall into exactly the caption's rows (2,3,2); each panel is cut from the picture with only its own pixels (RGBA), since neighbouring boxes overlap |
| `reach *a* height`, chlorophyll's `a` plain | a short fragment matched the first free-standing `a` | a fragment of <= 3 chars is placed by the two words printed before it |
| `gemma cell in Marchantia` plain | A2's block of exercises 1-4 kept only exercise 1's layer runs | absorbed layer blocks bring their runs |
| `*Chara (*Figure 3.1a)` in the MD | the book sets the `(` italic; `*` cannot close after `(` | MD emphasis is trimmed off spaces and brackets; JSON marks unchanged |

## 15 · BIO12L ch01: built from a printed copy, rebuilt from the official PDF (2026-10-23)

The first build used `Chapter_1 (2).pdf`, a **"Microsoft: Print To PDF" re-print**: A4, every
page flattened to pictures, **0 characters of text** on all 23 pages. Everything the pipeline
measures came back empty, so it guessed: a near-full-page picture of each printed page was
filed as "header art" and drawn under the live text (every line printed twice), one page-19
crop was pasted on five pages, 46 of 55 figures were page slices, title and folios were blank.
**Rule: a chapter is built only from the official NCERT file** (`ncert.nic.in/textbook/pdf/
lebo1NN.pdf`; PageMaker -> Ghostscript, real fonts, text on every page). Check `get_text()` is
non-empty before running anything.

The existing A2/A2S reads were kept: the print had placed each book page 1:1 at the sheet's
top-left (registration 0.82-0.97 on all 23 pages, offset 0), so their boxes hold, and only the
page numbers shift by 2 (the official file opens with the Unit VI opener and the Panchanan
Maheshwari page). Originals are in `steps/_archive/BIO12L-ch01-a4print/`; A2L was not carried
over (it existed only to supply guessed geometry for a text-less PDF).

| what shipped / blocked | why | rule now |
|---|---|---|
| Build never finished | p014 is 1.83 M vector paths (281 MB stream), 4 min per `get_drawings`, read 6x | `visible_drawings` reads each page once; a page over 8 MB of compressed content is read as a 4pt ink grid from `get_bboxlog` |
| Figure 1.8 unnumbered | caption is 197 chars ending in `.`, typed prose | a caption is also what is SET as one: bold label run, below body size |
| Figure 1.2's caption cut after line 1 | line 2 is wider than line 1, refused, absorbed as a figure label | a continuation starts under the caption; its width is free |
| Figures 1.14, 1.15 each three overlapping crops, labels printed twice | A2 boxed each panel; the caption followed the run | a figure-block run + one caption naming as many letters = one figure, A2's boxes kept as panel hints |
| Figure 1.14 (a) missing | the fragment holding it ran off the page and was dropped as loose; the rebuild took images only | a dropped loose fragment's vector ink inside A2's box is kept |
| Figure 1.15 one group | the watermark there is 0.8400x wide; the limit was 0.84 | watermark width up to 0.86 |
| Figure 1.9 (b) held (b) and (c) | `(c)` 4pt under the box; a clipped prose line `(ii)` joined a panel | letters looked for 14pt below; label lines read unclipped, >= 60% inside |
| Any short split | -- | a split giving fewer panels than the caption names is refused |
| Summary/exercise ornament shipped as figures | narrow strip A2 never boxed | an unboxed figure < 0.12 of the page wide is `ornament` furniture, drawn as page art |
| `CAPTION_IN_PROSE` on `Figure 1.2a shows ...` | the check took a sentence for a caption | a caption label followed by a verb is prose |

The relaxed caption join also completed five truncated Class 11 captions (Figures 2.5, 4.8,
4.10, 4.14, 5.12); ch04 and ch05 were rebuilt and re-published. ch03 rebuilt identical.
Still one image each (no safe split found): 1.2, 1.7, 1.8, 1.11, 1.13.

## 16 · BIO12L ch01 against the book, page by page: colour, decoration, type (2026-10-23)

The owner compared the exact render with the PDF and asked for it to match exactly -- colours
included -- and for every fix to reach the JSON and Markdown too. What differed, and why:

| what shipped | why | rule now |
|---|---|---|
| Whole page 21.6pt right, 3.2pt down; edge art at x +0.038 | a crop offset onto the 612x784 Class 11 sheet, while the sheet drawn is the PDF page's own size | a page of another size is its own sheet: offset 0 |
| Opener: title lines on green boxes, no full green panel, no orange band, no peach contents box; no summary box or caption tints anywhere | the book's panels are VECTOR shapes; only images were cut as art and the design drew Class 11 bands | `pages[].decor`: measured panels/bands/boxes/rules (fill, stroke, width, radius) with the PDF's paint order `z`; art carries `z` too; the render draws both in that order and skips the design's bands, tab and foot bar on a measured page |
| Leaf motif showing on the opener | the green panel is painted OVER the header picture; order was lost | decor and art drawn in `z` order |
| Contents rail one run of blue 8.6pt text | Class 11's CSS | `contents_rail[].items` (number, title), `indent_pt`, `style` (face, size, colour) measured; MD one bullet per entry |
| Running head large serif | fixed CSS | `pages[].header_style` and `folio` measured; drawn in that face, size and colour |
| `1.2.1 Stamen, ...` missing | it opens its page at y 0.108, read as the running head | a numbered bold line at the top is a heading |
| `1.1 FLOWER - A FASCINATING ...` lost its small caps | the en dash in a span failed the small-caps test | dashes allowed in small-caps spans |
| Figure 1.8 / 1.5 captions printed twice | A2's box takes in the caption; the crop is a render of the box | a figure is cut back at a caption it sits on (overlapping > half the caption's width) |
| Figure 1.5 labels cut to `les`, `cus` | the labels are outlined glyphs left of A2's box | a figure grows over small drawn shapes within 6pt, repeatedly (a leader line brings its label); never a shape inside another figure |
| Bold on the wrong `Autogamy` | fake bold drawn as 4 copies of the word plus the whole line; one copy survived | a copy of a line's START at its origin is the same ink: dropped, the line's first characters bold |
| Italic activity prompts upright | multi-line italic runs over 120 chars were never placed | formatted runs up to 800 chars are placed |
| Opener contents box missing from decor | its rounded corners are 8 curve segments | a rounded box (<= 8 curves, <= 16 segments) is decor |

Class 11 ch03-ch05 were rebuilt after each change: figures, boxes, panels and italics unchanged.

## 17 · BIO12L ch03 (Reproductive Health): first build, checked against the book (2026-10-24)

Built from the official PDF (10 pages, PageMaker -> Ghostscript, 568.8 x 777.6 pt). The October
A2 reads matched the file page for page (99-100% word coverage) and passed today's A2 check. The
five pages whose reads predate today's brief (opener, figure pages, summary, exercises) were
re-read; the replaced reads are in `steps/_archive/BIO12L-ch03-old/`.

| what shipped | why | rule now |
|---|---|---|
| The IUD paragraph (p044, runs on to p045) missing from JSON, MD and page | one layer block held two A2 paragraphs; Figure 3.2 and its caption sat between them in A2's order, so `_claim_followers`' chain broke | an unclaimed paragraph goes to the nearest EARLIER matched block holding its opening words |
| `BIOLOGY` a content box on the Exercises page | the layer filed the running head and the 30pt `EXERCISES` as one block | `_split_head_from_title`: a small first row in the head zone is its own block |
| `CHAPTER 3\nREPRODUCTIVE HEALTH` one node | layer has two title elements; A2 one heading; the join merged them | `_restore_title_lines` also restores several title elements, in the printed case |
| Figure 3.4 (b) before (a) | the tubectomy drawing starts higher; reading order is top-then-left | `_order_lettered_siblings`: adjacent same-numbered figures in caption-letter order |
| `**Figure 3.1(a**)`, `**(IUDs**)` | trailing `)` trimmed off every mark | a bracket the mark itself opens is kept (`runs_to_body_marks`) |
| PAGE_OVERFLOW on p046 (needed 65%) | the 45-line side note in the rail was summed into the text column | a measured side-rail node is out of the flow (`fit_factor`) |
| 12 exercises stacked into the top of p050 | every question carried all 16 boxes of the list | `_distribute_question_boxes`; the questions group spreads over its measured depth; sub-part labels hang |
| `4 45` folio tab on p045 | Figure 3.4 (b)'s rectangle covers the tab corner; the tab decor was dropped and the crop drawn over it | decor touching the trim is never "inside a figure" (d0); edge decor over a figure draws above it |
| A figure growing over the folio tab | -- | shapes touching the padded page-number box are never grown over |

Still open: the contents box's grey under-bar and the orange double rule under the exercises
are not in `decor`; the 3.1 heading's second line is not hung; trailing `?` of an italic
question is set upright (by the trim rule).

## 17 · Build speed and the built-in page check (2026-10-24)

| what was slow / manual | why | now |
|---|---|---|
| BIO12L ch01 build ran 45 min | the drawing cache was keyed by the path as WRITTEN; the figure join opened `source_pdfs/...`, the extractor `source_pdfs\...`, so p014's 1.8 M paths were re-read in a Python loop | cache key is the normalised absolute path; the coarse grid is vectorised (p014: 51s once) |
| every rebuild re-walked every page's drawings | no persistence | `cache/drawings/<pdf sha256>/pNNNN.vK.pkl.z` -- slim, compressed, keyed by file CONTENT; extract 177s -> 75s on a rebuild. Bump `_DRAW_CACHE_VERSION` when the reader changes |
| nobody could see where a build's time went | no timings | `run_chapter.py` prints `time  build Ns, rows, exact.html, cdn, check, compare; total` |
| page-by-page review was a hand-made script after every build | -- | `code/compare_render.py <ID>` (run by `run_chapter.py`; `--no-compare` skips): book page beside render, `qa/compare/<ID>/pNN.png` + `contact.png`, pages listed worst first by blurred grey difference and colliding lines |
| chapter.html built every time | not a deliverable | dropped (owner, 2026-10-24); deliverables are chapter-exact.html, chapter.json, chapter.md |

`apply_agent_figures` spent ~95s of 157s with PyMuPDF rebuilding a page's text page for every
figure and panel; words, text dict and image list are now read once per page (`_page_read`).
BIO12L ch01 end to end: 832s -> 423s (build 711s -> 334s), output identical.

## 19 · BIO12L ch02 (Human Reproduction) against the book, all three deliverables (2026-10-24)

The October A2/A2S reads were kept: every read matched its own page of the official file
(reprint 2026-27), recall 0.92-0.99 against the text layer, the misses being figure labels.
A3/A4 were re-run on the finished tree (10 sections, 13 subtopics).

| what shipped | why | rule now |
|---|---|---|
| Exercises 2-21 inside question 1's part (k); no Exercises section at all (also BIO12L ch01) | Class 12 sets `EXERCISES` in the title face, so it was a `chapter_title` and questions were only split under `exercises`; and an item run `(f)..(k)` could only continue with `(l)` | a `chapter_title` naming an unnumbered section, once a section has opened, is that heading; list items split on two levels -- a number continues the numbers, `(a)`/`(i)` opens parts |
| p040's `(f)-(k)` loose paragraphs; q1's `(a)-(e)` left in its body | the next page's list opened on a part with no question open; `_split_parts` skips a question that has parts | leading parts join the last question (its own body split first); each carries `page_file` + `region`, and the render draws them on that page |
| Question 1 wrapped a word a line, off the sheet | printed at its first box, `1. Fill in the blanks:` (0.18 wide) | a question prints in the union of its boxes on its page |
| Contents rail: 18 bullets, run together in the render | each number is on its own line (`2.1\nThe Male ...`) | `_rail_items` takes a bare number line; MD writes one bullet per entry from `items` |
| Tree and MD opened on a captionless picture, `CHAPTER 2` after it | A2 listed the opener art first; it was a figure node | chapter titles go before opener art; a captionless unnumbered opener figure with a crop is `pages[].art` (`opener art`, its own `z`) |
| `SUMMARY` printed twice; its three paragraphs one | A2 reads the boxed summary as one block, heading included; the join absorbed the layer's three paragraph blocks | the heading word is cut from the first child; absorbed layer blocks that each open on an 8-30pt indent are split back (`_split_absorbed_paragraphs`) |
| `Bo<sup>th</sup>` for `14<sup>th</sup>` | the `th` run follows `14` with no space, so no context words; the boundary search took `Both` | a short fragment glued to a word is placed after that word |
| `Immediately after implantation ... differentiates` lost from all three files | three short body-type lines beside Figure 2.12 were absorbed as its labels | body-size text continuing a paragraph's measure (same left edge, <= 20pt below) is never a label |
| Two peach shapes and their keylines over Figure 2.10 | painted, then covered by the picture; clip-aware reading cannot see that | `_fill_shows`: a filled panel whose colour shows on < 1/50 of its box at 36 dpi is dropped, with any outline of the same rect |
| Rounded Class 11 folio tab, no caption tint on p034/p036 | 29/26 MB pages are read coarse, so `page_decor` returns nothing | trim-touching decor borrowed from the nearest measured page of the same side; caption tint from the measured tint/caption padding |
| Running head bold on versos (BIO11L ch02, reported by e0) | style taken from the first run -- the folio | `header_style` from the first run with a letter |

Figure 2.9's crop (p034) started 0.022 of the page low: on a coarse page `vector_figures` drops
every 4pt strip inside the head zone, which took the graph's top rows. Fixed in
`apply_agent_figures` (`coarse_tops_extended`): on a coarse page only, a figure box stopping
> 10pt under A2's top extends to the coarse ink inside A2's box, never above it.

## 20 · BIO12L ch04 (Principles of Inheritance and Variation): first build, checked against the book (2026-10-24)

Official `lebo104.pdf` (28 pages: Unit VII opener, the Watson/Crick page, then the chapter at
p003). The October A2/A2S reads were made from a chapter-only file: every read matched the
official page two later (word precision 1.00) and its figure boxes registered exactly (p003 opener
art at [287,58,533,210] pt, read [287,59,536,211]), so they were renumbered +2 and kept; all 26
pass today's A2 check, misses being running heads only. Originals: `steps/_archive/BIO12L-ch04-old/`.
p001/p002 stay on the text layer, as in ch01. A3 was re-run on the finished tree.

| what shipped | why | rule now |
|---|---|---|
| Table 4.1 an empty peach box: no caption, no rows (JSON, MD, page) | its caption opens p005 at y 0.108 and was typed the running head; then Figure 4.2, 14pt away, took the rows as labels | a Table/Figure caption is never the running head; `_TABLE_RE` also takes Class 12's `Table 4.1:`; `_mark_tables` runs BEFORE `_absorb_figure_labels` |
| Tables 4.2 and 4.3 cut after two rows, the rest loose text over the grid | the watermark (furniture) and the margin folio `61` sort among the rows and ended the table | furniture, and a folio/running head outside the table's column band, are stepped over; the table stops at a LONG (> 60 chars) block whose MAIN size is larger than its rows' (Table 4.3's 10.5pt prose under 9.5pt rows; BIO11L Table 9.2's 10.5pt `PO4 3-` row stays), judged inside the column band only, and at a `*` footnote |
| Every table caption lost its 2nd line (`Mendel in Pea`, `in Human Population`, `and Genes`) | `_join_caption_lines` knew only `Figure` captions | Table captions too -- continued by a BOLD line only, so a header row never joins |
| Table 4.2's cells `I^A` printed literally everywhere | A2S writes scripts with `^`/`_` | `join_agent_special.cell_scripts`: plain cell text + `table_grid.cell_marks`; MD writes `I<sup>A</sup>`, the render sets it, italic when the layer's italic fragments hold the letters |
| `4.2.2.1 Incomplete Dominance` missing | italic, 12pt, at y 0.107: the top-of-page rule wanted bold | a numbered top line set bold OR italic, larger than body, is a heading; any 4+-level numbered line set italic/bold/larger is a heading (also BIO11L ch04 `4.2.11.3 Class -- Osteichthyes`, swallowed by Figure 4.20) |
| Both Figure 4.13s (honey bee p021, pedigree symbols p022) a third of their artwork | vector drawings with OUTLINED labels, inside a paragraph that wraps round them: the paragraph's block box vetoed the clusters | a figure measured at < 60% of A2's box is re-measured from its own ink inside A2's box (`own_ink`: paths, never one crossing a text line, never furniture or another figure's), held inside A2's box |
| Figure 4.1's column heads and Figure 4.3's parental tier cut off | drawings wholly in the head zone (top 13%) are skipped; the extension existed for coarse pages only | every page: a box stopping > 10pt under A2's top extends up to its own ink inside A2's box |
| Figures 4.1 / 4.11 boxes from x 0 | the Class 12 folio tab (trim-touching) clustered with them | `vector_figures` drops trim-touching paths -- not on a coarse page, whose grid strips run to the trim (BIO12L ch01 Figure 1.11) |
| The binomial and 9:3:3:1 lines printed twice (DUPLICATE_CONTENT) | equation gathering took only blocks <= 42 chars; longer ones were rebuilt from spans beside the original | a block >= 95% inside A2's figure/equation box whose words A2 never read as text is that box's (also Figure 4.9's `Possibility I ...` column heads) |
| `<sup>A</sup> daughter`; `both A and B types` superscript; `HbSHb<sup>S</sup>` | a glued script fragment (`Hb`+`A`, `I`+`A`) not found on its word fell through to any free-standing letter | a glued fragment is placed on its word or not at all; the search looks back over the word when the previous formatted run ended on it (`quiescent stage (G`+`0`); a run ending in its own space (`1 ` of `F1 plants`) has nothing glued after it; never on a range already placed (`G11`) |
| `Note: The strength of linkage ...` a loose paragraph under Figure 4.11 | 4.7pt under the caption; the join allowed 4pt | a caption's `Note:` line joins up to 8pt below |
| (i)/(ii)/(iii) lists set at ~8pt | `.li` rows carry a 1.2mm gap, so 3 rows overran their box and the fit script shrank them | rows at the measured pitch (box depth / printed lines) |
| beta printed like `6` | Bonum's beta is a curled form; NCERT sets Greek in a Times face | a Greek-only `@font-face` (local Times) ahead of Bonum |
| No Summary section; its six paragraphs one 3,300-character paragraph over two pages | A2 reads the box as one block, `SUMMARY` included; the join absorbed the layer's heading with the paragraphs, and the centred heading failed the indent test that splits them back | a section heading the agent block opens with keeps its own element (read before the block); its words leave the agent text |
| `Here can you tell ... yellow/green ...?` upright | the layer's italic run breaks the line after `yellow/`; the agent writes `yellow/green` | `_find_flex`: the space after a word ending `/` or `-` is optional |
| Table 4.3's note row squeezed into column A, the grid running onto the next paragraph | A2S gives it as `[text, ""]` | render: a row with text in its first cell only spans the table (centred when sentence-long) |

**Class 11 regression (built into a scratch folder OUTSIDE `data/` -- a `data/regress_*` copy
was picked up by `export_rows`' `data/*_ncert` glob and briefly overwrote live rows; peer -36
fixed `load_docs`).** BIO11L ch01-10 and BIO12L ch01-03 rebuilt into scratch and diffed against
the live JSON. Changes from these rules: BIO11L Figure 5.8 (cyme) was shipped HALF-cropped and is
now whole; Figure 5.15's top restored; ch10 G0/G1/G2 subscripts unchanged; BIO12L ch01 `3<sup>0</sup>
minutes` (a wrong superscript) now `30`; BIO12L Figure 2.10's sperm tails restored. Class 11
deliverables were NOT republished.

## 21 · BIO12L ch05 (Molecular Basis of Inheritance): first build, checked against the book (2026-10-25)

Built from the official file (`Chapter_5.pdf`, 31 pages, PageMaker -> Ghostscript, 568.8 x 777.6 pt,
the chapter at p001 -- no unit opener). The October A2/A2S reads matched it page for page (word
precision 1.00 on all 31); four pages were re-read under today's brief (p004 figure boxes, p019
continuation flag, p029 caption read as a figure, p031 exercises typed `list`) and A2S re-run for
their special blocks. Originals: `steps/_archive/BIO12L-ch05-old/`. A3 re-run on the finished tree.

| what shipped | why | rule now |
|---|---|---|
| Table 5.1 (the genetic code) a one-line box: 17-row A2S grid squeezed over the list below | the grid is vector art with OUTLINED glyphs -- no text layer -- so only the caption was measured | `apply_agent_figures`: a table covering < 40% of A2's box with no layer text under its caption takes the drawn ink in and touching A2's box (`grid_drawn`); the render prints the crop under the live caption (`caption_box`); JSON/MD keep A2S's grid |
| Griffith's `S strain -> Inject into mice` diagram at 0.8 of the book's size | the crop is the box + ~4pt pad, fitted INTO the box with `object-fit:contain` | `cut_figures` records `crop_bbox_pt`; the node carries `image_bbox`; the render places the picture at the crop's own rect |
| Central dogma diagram cut to `DNA` and its loop; `Central dogma` missing from JSON/MD | A2's box 35pt low (re-read); the label was filed in another cluster's `absorbed_labels` | printed words inside A2's box that no text block holds join the figure; an unnumbered A2S caption printed inside the art becomes the caption (`caption_in_art`, no caption box) |
| `capping`/`tailing` bold at `called as capping and tailing` as well as `In capping` | `_list_marks_from_pdf` marked the first unmarked occurrence however many the book bolds; the join placed long runs at the first copy after the cursor | list marks only while the box prints more styled copies than the items carry, placed by the preceding word; `_take_runs` places any run by its context words, and drops it if no copy is even preceded by the right word |
| `the process of splicing` bold (plain in the book) | a layer block carried another block's runs | same context rule |
| `initiator` (codon) plain; list's last two lines outside its box | the layer block ran the list's tail into the next prompt (`also act as initiator codon. (vi) ... If following ...`), the margin folio having ended the list's own blocks | `_split_leading_tails`: a layer block is cut at a measured line opening with an agent block's first words, before alignment |
| `Compare the structure of purines ...` (italic prompt, p082) missing from all three files | same: item (v)'s end and the prompt in one layer block, absorbed whole by the list | same rule |
| HGP goals (iii)-(vi) inside item (ii) | the book misprints `(iiii)`; it was no successor of `(ii)` | `_ROMAN_MISPRINT`: `iiii` sequences as iii; label kept as printed |
| Exercises one unsplit run, off the sheet | old read typed questions `list`; `1 Group ...` has no full stop | re-read (`question` blocks); the next expected number may lack its stop |
| Rail: `The Search for Genetic` (no number) + `5.2 Material`; `5.4` + `Replication` | the number's layer block took the title's turnover line | `_merge_split_rail`: an unnumbered entry on a numbered entry's row opens its title |
| `15NH4Cl`, `15N`, `14N`, `4.6 x 10^6` flat | a digit fragment had to end its word (meant for `th` in `the`); the glued word `x10` did not match the agent's `x 10`; absorbed blocks' runs were joined with no space (`normal14NH`) | digits may touch a letter (never another digit); glued words match symbol spacing and super/subscript digits; a space run between absorbed blocks |
| Red `B`/`BI`/`BIG` (RAM HAS BRE DCA P) black and partly not bold | a run glued to letters after it was refused; marks had no colour | a run may be glued AFTER (`B` + `RE`); marks carry `color` when a run's ink is neither the block's nor near-black; the render sets it; MD keeps plain bold (colour-only splits rejoined) |
| `... 3 x 10^6 base pairs. DNA fingerprinting ...` printed twice (p105) | `_norm` dropped `6` from `10^6`, so the next layer block's opening `6 base pairs` was never claimed | `_norm` folds super/subscript digits to ASCII |
| Three paragraphs shrunk by the fit script (p090, p095, p105) | `_line_geom` counted the layer's Symbol-font arrow `a-grave` and A2's `10^6` digits as letters | those are not letters to the line match; a row that is only a script's digits is dropped |
| `5.8.1 The Lac operon` upright | headings carried no marks | `title_marks` (italic only); render and MD set them |
| List item (ii) on p095 not hung | a one-item list fragment was set as plain text | a list body opening on a marker is set as hanging rows |

Still open: exercise sub-lines (Q1's second line, Q3/Q4's sequences) run inline -- the question
body is joined; Q1 prints `1.` where the book prints `1`; the `RAM  HAS  RED  CAP` letter-spacing
is single spaces.

## 22 · BIO11L ch14 (Breathing) and ch15 (Body Fluids): first build (2026-10-26)

Built from the official files (`Chapter_14.pdf`, `Chapter_15.pdf`, 12 pages each, PageMaker ->
Ghostscript; ch14 opens with the Unit 5 opener and the Corti biography). The October A2 reads
matched the text layer word for word (precision 1.00 on all 24 pages) and were kept; five pages
were re-read under today's brief as `retry1`: the unit opener (ch14 p001, chapter list not listed
as furniture), both chapter openers (title listed as the running head) and both Exercises pages
(`list` -> one `question` per exercise). The old A2S read of ch15's exercise "table" was archived
(`steps/_archive/BIO11L-ch14-15-old/`). A2L run fresh on all 24 pages; A3 run on the tree (46 and
54 passages, none dangling).

| what shipped | why | rule now |
|---|---|---|
| A lone `–` paragraph after the HCO3 paragraph (ch14 p190), in all three files | the layer set the minus of `forms HCO3- and H+` on its own line; the agent's paragraph already holds it, and the leftover became a `box` node | `_drop_layer_duplicates`: a text-layer para/box with no letter or digit is dropped (no other chapter had one) |
| A2L reported the `2024-25` foot stamp as a second `page_number` (ch14 p001-p004) | the brief has no role for it; `pages[].folio` takes the FIRST page_number element | stripped from those outputs (raw copies archived); tell A2L agents the stamp is not the folio |

Still open: Table 14.1 and Table 15.1 render as a plain, shallow grid with the caption inside the
peach box (each chapter's only table, so `_inherit_table_fill` has nothing to inherit, though the
node's own `fill` is the peach); Figure 14.2 ships whole -- its `(a)`/`(b)` are vector paths with
no layer letters, so no panel split; the colon after a bold run-in term (`Residual Volume (RV):`)
is plain where the book sets it bold.

## 23 · BIO11L ch16-19: first build (2026-10-26)

Official files (12, 13, 9, 14 pages). October A2/A2S reads kept where they matched the text layer
(precision 1.00 everywhere); openers and Exercises pages re-read as `retry1` (ch17 p012, ch18 p008
and ch16 p001 hit the content filter once and passed on retry, built from the text layer by a
script). ch19 p014, the blank NOTE page, re-read with no blocks. A2L fresh on 48 pages; A3 on the
tree. ch15 rebuilt and republished with the same fixes.

| what shipped | why | rule now |
|---|---|---|
| ch19 p251 exercise sub-rows printed over the questions; ch16/ch17 blank-line rows twice | a question whose stem is short keyed its 60-letter alignment key into `(a) ...`, matching no layer block; a `_______.` line stopped `_claim_absorbed`; `T₄` (agent) vs `T4` (layer) never matched | `_align` keys a numbered multi-line block by its first line when its full key matches nothing; claims probe without spaces and step over blank lines |
| Match tables: empty header row, `**Column I Column II**` under the table (MD), loose line (HTML) | the agent reads the header as ONE line; renderers wanted two parts | a single `Column I Column II` part splits into the two header cells (MD and exact HTML) |
| `Match **Column I** with **Column II**` bold in the stem (ch15, ch17) | agent `bold_terms` filled their first plain occurrence; the layer's bold run `Column I Column II` held both | a term inside a run the layer carried in that style is not filled |
| ch16 `(d) Uricotelism` and `(d) ADH` one row | the book prints `(d)` twice; `(d)` is no successor of `(d)` | a letter label repeated at a line start opens a new row |
| `Note` chapter-title inside Exercises (ch19) | the layer's `NOTE` survived on a page the agent found empty | on an empty agent page, layer text the agent listed as furniture is dropped |
| `**in nature**`, `**animals**` bold (ch16 p205); also ch12 p160 `(ETS) (Figure 12.4) and it is` | `_drop_overlap_copies` flagged the whole trimmed line bold | the remainder is bold only in the copy's own face (ch12 not rebuilt) |

Still open: Fig 16.4 crop cuts `Proximal convoluted tubule`; Figs 17.2, 19.3, 19.4 ship unsplit;
exercise sub-parts run inline where the book sets columns (ch19 Q3/Q5); the ch14/15 table tint.

## 24 · PHY11L ch01 (Units and Measurement): first physics chapter, and the step driver (2026-10-28)

The user supplied the official PDF (Bullzip print of the PageMaker file, full text layer) and a
build made elsewhere (zip, `__MACOSX`) that had run **A2 only**: layout 0/12 pages, A2S 2 tables /
0 equations, no A3/A4. Every display equation on pp. 5-11 came out as text-layer fragments. The
cause was not the renderer: the agent steps after A2 could not be listed for a new chapter.

| what was wrong | why | rule now |
|---|---|---|
| `run_step.py A2/A2S/A3 --list` print "none", A2L crashes | they need A2 work inputs, `ncert/blocks/<BOOK>.jsonl` and A2 statuses that nothing rebuilds | `code/chapter_steps.py prepare/list/check/status <STEP> <CID>` -- chapter-scoped, rebuilds what each step needs from the PDF, reuses the plugins and checks |
| every good A2L read "blocked" | `schemas/A2L.json` forbade `text_block`, `fill`, `page_kind`, `space_before`, `indent`, `size_pt`, all required by the brief | schema matches the brief (457/460 stored reads now pass; the 3 left use the forbidden `face`) |
| A2L's block-number test never ran under the runner | the runner passes `input_data`, the check read `blocks` | checks/A2L.py reads `input_data.blocks` too |
| A2 p007 heading matched 0% | declaring the running head `UNITS AND MEASUREMENT` dropped the layer's lone `AND` line | only a folio number or a part of a two-part stamp is a stamp variant; stopwords never (one stored read changed verdict: BIO11L-ch11-p003, already resolved) |
| every PHY11L line printed twice | the page picture (x 0.04-0.96, full height) failed `is_page_ground`'s width test, became `header art`, was cut by RENDERING the region and drawn under the live text | as tall as the sheet and > 0.85 wide is ground; a page picture inked where the prose lines are is a page raster and is never cut (`cut_figures._is_page_raster`; 46 biology page pictures unaffected) |
| physics working (`l b = ... ± 1.6%` / `= ...`) printed from the text layer | `_TEX_NEEDED` typesets only fractions/roots/arrows | physics typesets every display equation, keeps italics, aligns `\` rows on `=` (`_physics_display`); biology/chemistry unchanged |
| our drawn figures had no NCERT path | FIGP lived only in paper_extraction | NCERT FIGP: `agents/figp-figure-redrawer.md` (NCERT copy), `code/figp_bridge.py` runs paper_extraction's `physics_figure`/`figure_text`/`print_trace`/`spec_trace` in its own process (both packages are `lib`); a passing drawing is `image_drawn` (+ `image_drawn_spec`, `image_drawn_layout`), shown in exact HTML and MD, CDN-published as SVG |

Agents writing JSON through a Bash heredoc lose `\` (LaTeX becomes tab/form-feed and the A2S
check still passes) -- every dispatch now says "Write tool, never a heredoc".

Saved workflow `.claude/workflows/ncert-chapter-pipeline.js` (args `{chapter_id, pdf?}`) runs the
whole chain with one retry per step. Not yet run end to end itself -- PHY11L ch01 was dispatched by
hand through the same `chapter_steps.py` lines.

Second pass, after the user's review (page 1 rail, Table 1.1 overprint, Table 1.2 empty):

| what was wrong | why | rule now |
|---|---|---|
| A2L made physics worse (page-wide boxes, Table 1.1 over its own text, no head rule, two stray table crops) | the text layer is exact; A2L's estimates replaced it | `book_design.a2l_join()` is False for PHY: no A2L join, no A2L-box crops, no A2L agents |
| contents rail one section titled "Introduction 1.2 The ... 1.3 ..." | rails were recognised only as `side_note` (design geometry) | a left block of `n.m` entries on page 1 is the rail; numbers in their own column are paired by height; `Summary`/`Exercises` own entries; titles light, number bold (`num_b`) |
| `In earlier time scientists ...` missing (p001) | the layer filed heading + paragraph as one block | `_split_heading_from_body`: bold/coloured `n.m` rows split from plain rows below |
| Table 1.1 rows loose paragraphs, Table 1.2 empty | captions without a colon (`Table 1.1 SI ...`) never matched; a drawn table had no node | `_is_table_caption_nocolon`; a caption-only physics table stays `table` and the join grows it over the drawn ink even when A2's box starts below the caption; physics tables print from their crop, grid kept in JSON/MD |
| columns interleaved; a paragraph's other-column half joined the wrong paragraph; `As discussed above` before its heading | `collect_blocks` sorted down the page | `_two_column_order`: a page with 2+ narrow text blocks in each half is read left column then right, band by band; an absorbed block in the other column keeps its own box (`_column_continuation_cut`, `continues_from_previous`) |
| exercises 1.3-1.7, 1.9 missing, 1.8+1.10 one block, numbers black `1.3.` | `C.k` numbers typed as headings; `collapse_lists` merged the questions | past `EXERCISES`, blocks split at every `C.k` row and typed paragraphs; `C.k` items become questions with their own boxes and marks; number bold in the accent, no stop (HTML and MD) |
| no cyan rule under the running head; folio 13pt black | the rule is a 4pt FILLED bar; the split-off folio had no runs | a long thin filled bar at the head is a rule; the folio takes the head's run (unmeasured books only) |

**Every rule above applies only to books not in MEASURED_KEYS** (`new_rules` in
`extract_page_layout.extract`, `apply_agent_text`; `a2l_join`; physics-subject checks in the
render). Run over all 32 biology chapters (old vs new extraction, `bio_regress.py` pattern) the
ungated rules changed 19 approved Class 11 pages: no-colon table captions (`Table 1.1 Organisms
...`), full-height opener art typed ground, two-column order. Gated, biology content is identical.

Third pass, inline maths (PHY11L ch01 p004-p006):

| what was wrong | why | rule now |
|---|---|---|
| p005's first line across both columns; `= 2π , have a lare (infinite) number g` glued to p006's paragraph | layer scraps of inline maths stayed text-layer paragraphs and page-break stitching joined the next page to the scrap | `_rescue_inline_math_pairs`: an unpaired short layer block whose words are in an adjacent A2 paragraph (inside its box: 60%, within 40pt: 80%) is dropped; never one in an equation's box |
| a paragraph's lines set wrongly when A2 text holds words the rows lack | `_line_geom` offsets slide | physics: `_rows_hold` -- measured lines only when the rows print the fragment's words, else it flows in its box |
| both relative-error equations lost (p006) | the safeguards read `blocks`, which drops A2's text-less equation blocks; equations then fell back onto prose | equation boxes come from A2's full block list; an equation never takes A2 prose, prefers a bare line, and is set in A2's box under the sentence it overlaps |
| text-layer scraps of display equations (`-3`, `2.51 cm`, `1 v`) | MathType reaches the layer in pieces | `_drop_equation_twins` (physics): a short text-layer paragraph inside a transcribed equation's box is dropped |

Still open on PHY11L ch01 (physics render, PHY11 not in MEASURED_KEYS): `l = 16.2 ± 0.1 cm` set
below the column (A2 measured its box at y 0.96; pre-existing); inline `T = t/n` set flat; the
9.89 g equation node keeps a leftover body label beside its LaTeX.

Earlier list (first pass), for the record: Table 1.1 grid set over
its text-layer copy (p02); a paragraph crossing columns or pages laid full-width at the page top
(p08, p09 Example 1.5); A2S equations drop lead-in words ("Then,", "or,", "Actually,"); the
relative-error lines (p06) drawn beside their typeset twins; equations inside Example boxes (1.3)
never deferred to A2S; running head without the 6pt cyan rule, folio black and bold; ◀ end
marker shown as `⊳`; exercises 1.11-1.17 typed as headings; PAGE_OVERFLOW on 6 pages. Not
CDN-published.

## 25 · PHY12L ch01 (Electric Charges and Fields): first Class 12 Physics build (2026-10-29)

The official PDF (`lephy101`, a Bullzip print of the .pmd, 44 pages, no unit pages) has a full
text layer. The Oct 12-22 A2 reads in `steps/` line up with it page for page and all 44 pass
`checks/A2.py` against freshly built inputs, so they were kept; the old A3 reads (block-number
era) and work inputs are archived in `steps/_archive/PHY12L-ch01-pre20261029/`. The workflow
then ran A2S (153), FIGP (2), A3 (33 sections), A4 with no failures. What the first build got
wrong, and the fixes (all gated to books NOT in MEASURED_KEYS):

- **Folio read off an equation.** p023 prints `q / 4πε0(r-a)^2` low beside its folio `23`; the
  `4` (x 0.18, inside classify's margin band) won, so the page claimed to be page 4 and every
  node of the real page 4 was filed onto sheet 023 -- the render showed p004 with only its
  first paragraph. p011 read `1` off `1/4πε0`. `extract_page_layout`: with several bare-number
  candidates, the folio is the one in the head/foot band nearest the outer edge.
- **Symbol-font letters.** Greek and math signs are set in Adobe `Symbol`, whose text layer
  stores the Latin key: `D`=Δ, `W`=Ω, `p`=π, `m`=μ, `¢`=′, `®`=→, `Ð`=∠, `^`=⊥. A2 copies the
  layer, so the chapter said `1 mC (micro coulomb)` and Exercise 1.2 `0.4 mC` -- a value 1000x
  wrong. `lib/symbol_font.py` + `join_agent_text`: the agent's text is aligned with the block's
  layer runs and only characters it copied from a Symbol run are decoded (matches >= 3 chars).
- **Running head typed as chapter title.** PHY12 sets `Physics` (20pt) and `Electric Charges` /
  `and Fields` (15pt) Century Gothic in the grey head tab at y 0.07-0.09, over classify's
  1.2x-body head limit: 61 `chapter_title` nodes. Each made its page a "title page", so
  `_late_opener_art` turned every captionless figure into background art -- 33 of 35 figures
  left the tree, and the Example-box fill painted over them. A head-band chapter title after
  page 1 is now a running header; the two head lines join into one `header` and render as set
  (centred, no small caps).

Second round (2026-10-29/30), after the user's screenshots -- which turned out to be of a STALE
browser download (`chapter-exact (1).html` dropped into `source_pdfs/`; now archived), but the
live build had the same classes of defect. All gated to unmeasured books:

- **Equations glued into prose.** `stitch_across_pages`' "a page ending mid-sentence continues"
  rule took Eq. (1.1) at the top of p007 for the rest of `... is given by` -- LaTeX and number
  lost. `collect_blocks` (physics path) marks equation blocks; they never stitch, as member or
  host. A2S's `number` is now carried (`equation_number` -> node `eq_number`), drawn flush right
  (`.eqno`), and written `$$ ... 	ag{1.1} $$` in the Markdown (36 numbered displays).
- **Displays at 6pt.** Their `print_size_pt` was the layer's smallest span (a subscript); physics
  displays are set at 9.5pt in an Example panel, 10.5pt in running text.
- **Layer twins and crumbs of equations** (`F = 9 x 109 N` under the typeset line; `0 4` from
  `4πε0`, whose tint covered a fraction and which opened the `(ii)` list as an item):
  `_drop_equation_layer_twins` after the special join. NB it first shipped under the name of
  the existing tree-level `_drop_equation_twins`, was shadowed, and never ran -- check names.
- **Equation text in the JSON** was half-flattened LaTeX (`1/4 π arepsilon_0 racq_1...`):
  `lib/latex_plain.py` turns a display into runs (`F = k |q₁ q₂|/r²`, real sub/sup runs).
- **Symbol decode false hit**: a prose run labelled Symbol by an upstream merge decoded `Net flux
  through the cube` to Greek; a Symbol run with three Latin letters in a row is prose.
- **EXAMPLE side labels** are sideways lines (`dir` (0,±1)); read as text, p006's two became one
  11pt-wide paragraph. Extracted as `page_furniture` `side label` (text, rotate, style) and drawn
  rotated on the strip.
- **Bullets**: the remarks' Symbol `·` hangs outside the block; an unordered list with no marker
  of its own gets `marker: •` (exactly the 3 PDF bullets).
- **Points to Ponder rows 6mm / 2.96mm apart**: list pitch from box/line_count is replaced by the
  measured `line_pitch_pt` when it strays >20-25%.
- **Summary displays printed flat**: the grouped-box path now typesets members with LaTeX.
- **p040 table cut short**: the layer table box stopped at 436pt, the print runs to 494pt; its
  last rows stayed loose and the Ponder list (holding a stray `positive charge` cell) was drawn
  over it. `_fit_tables_to_agent_box` takes A2's table box (px x 0.36), drops layer rows inside
  it and trims other blocks' lines inside it.
- **Opener**: `Chapter One` (spelled) + a 2-line title in one layer element; `_restore_title_lines`
  splits spelled labels too, each piece at its own printed size (30pt / 48pt), no panel fill;
  `chapter_title_of` skips spelled labels (else the folder would be renamed `chapter-one`).

Biology regression: BIO12L-ch01 built with and without these changes (scratch, outside data/):
tree, pages and Markdown identical.

Still open: figures carry no `Figure 1.N` number/caption (FIGURE_UNNAMED, 32); the opener's two
small squares; Coulomb's vertical name strip (p007); hats/primes in A2 prose (`ˆr 21`); p020's
inline `r₁²ΔΩ`; exercise numbers cyan and run-in; PAGE_OVERFLOW (estimate) on 6 pages.

Third round (2026-10-30), after the user's "the numbers, symbols and mathematical expressions are
inconsistent" review. ROOT CAUSE: A2 copies inline maths from the text layer, which flattens it
(`9 × 109 Nm2 C2` for 9 × 10⁹ N m²/C², `( 3 /2) l` for (√3/2) l, Example 1.5's force lines
scrambled). Code cannot recover what was never read, so the existing step **A2N (notation fixer)**
was run on all 44 pages (`run_step.py A2N --list --chapters <ID>` builds the inputs; 11 agents x 4
pages) and `join_agent_text._with_a2n` now lays A2N's `corrected_text` over A2's blocks by `n`
(unmeasured books; NFC-normalised, since an agent wrote the OHM SIGN for Ω to pass its check).
**Run A2N on every physics chapter, after A2, before the build.** Known check limits: `checks/A2N`
reads ρ as "rho" and Ω as "omega", and tokens like `cosq`/`EDS`/`2prl` as words, so those Greek
restorations are refused -- the Symbol decode (`lib/symbol_font`) repairs them in the build.
Unicode has no subscript capitals: E_A, F_G, q_A, r_1P stay flat.

Also this round: displays flush left; the p040 units table drawn from its CDN crop (physics tables
with or without a caption); exercise numbers bold black in a 28pt hanging column
(`question_ink`/`question_hang_pt` in the PHY12 design); sub-parts run on where the PDF prints the
first `(a)` after other words on its line (`_mark_runin_from_pdf`); a figure between questions
splits the exercise group (p043); short small-caps runs land on word boundaries (`separatEly`);
a page-level Symbol decode for agent text split across elements; prose-like lines no longer
gathered into equations; prose boxes clipped at displays; displays sitting on a prose line moved
under it; display rows at a paragraph's ends skipped in line matching; Greek folded to its Symbol
key in line matching (161 -> 182 of 219 paragraphs placed at the book's line breaks).
A2N follow-up: the overlay must be applied AFTER A2's blocks are matched to layer elements (laid
over first, `q₁` vs the layer's `q1` shifted p012's pairing and dropped a whole sentence), and
mapped by character alignment onto split elements (`_map_span`). A2S read p018-b10 one line low
(retry1 restored E_A = E₁A + E₂A = 7.2 × 10⁴ N C⁻¹). Figure crops are trimmed off prose lines
the figure's box was grown over (p043, `cut_figures`, unmeasured books). Equation numbers sit at
the column's right edge, not the gathered formula's (p022: (1.11) was printed over `ΔS cos θ`).
Biology BIO12L-ch01 rebuilt with/without all of this: JSON, MD, exact HTML and 65 crops identical.
p013 (Example 1.5/1.6): lines of words with stacked fractions (`Force F₁ on Q ... = 3/(4πε₀) Qq/l²
along AO`) must be A2 `equation` blocks (needs_special) so A2S transcribes the whole line as LaTeX
with \text{}; read as prose they were scrambled. A2 retry1 also cleared a wrong
first_block_continues_from_previous (only the Example BOX continued; the paragraph did not), which
had glued `Thus,` and the F₂ line onto p012's paragraph. A retry renumbers blocks: archive that
page's A2N/A2S outputs and re-run them, and write the A2 status with run `retry1`. Multi-line
displays that are mostly words are set flush left (`\begin{array}{l}`), not aligned on `=`.
JSON vs exact HTML (2026-10-30): every JSON word/number/image/equation is on the page it names, and
the page shows nothing the JSON lacks (furniture and numbering fields counted) -- 44/44 both ways;
checker mutation-tested.

## 26 · CHE11L ch01 (Some Basic Concepts of Chemistry): first chemistry build (2026-11-06/07)

The user reviewed the first build by screenshot (17 pages) and asked that none of these mismatches recur in later chapters.

- **chapter-exact.html is set from the print** (`code/render_print.py`, design flag `print_render`, CHE11). Rebuilding the page from the tree kept producing pages that were not the book: crushed or overflowing displays, Table 1.2 as fragments, exercise parts at guessed indents, the vector-outlined `Objectives` heading and the gradient grounds missing. Now each page is its **ground** (the page with text removed and watermark stripped, `render_print.grounds`, page art with a CDN link) plus **live SVG text**, every glyph at its printed x and baseline, in its size, face and colour. Two text-layer traps are handled. InDesign **All Caps** is read from the embedded font's cmap (the layer stores `chemistry` for CHEMISTRY). The **fi ligature** is split across its glyph (the layer gives `i` gid -1). MathType's built-up bracket pieces stay in the ground. Symbol and MathC private-use codes are decoded, but a glyph PyMuPDF already mapped is kept (`×`, not `⋅`).
- **JSON/MD are checked word by word against the print**: `code/check_words_vs_print.py <chapter_dir>`. What is left after a clean build is tokenizer noise (letter-spaced lines, exponents, the imprint). Read the missing list for real words.
- Chemistry-only build rules added. All are gated (CHE book id, `_CHEM`, or design attributes `head_cut_frac`, `gutter_split`, `caps_topic_headings`, `tab_headings`, `qr_opener_only`, `print_render`), so Biology and Physics outputs cannot move:
  - The head band is 0.08, not 0.11. The book's gutter splits the columns when MathType fragments hide it.
  - Column continuations are claimed across a figure or panel. A box break never falls inside a word, and a page break is re-anchored on the next page's A2 opening words.
  - The `EXERCISES` tab and the green side bars are decor. A run of exercises that opens with the previous question's tail is split. A part printed overleaf is its own part, and question numbers merge with their text.
  - A display's layer fragments in its A2 box join it. When the equation split can't re-match the text, row text comes from the measured lines (p014's `or 1 day/24 h` was lost). Prose repeated by the display beneath it is dropped.
  - Caption fixes: a caption cut short is completed from A2S, and a caption's raised ⁺/⁻ are restored.
  - Table fixes:
    - A table read by A2 row by row takes those rows as its grid (Table 1.2).
    - A spanning header the grid lost becomes the first row (`Measurements/g`).
    - Mass-number superscripts (¹²C) and Symbol glyphs A2 dropped (ΔV) are restored.
  - In `latex_plain`, with `tables=True`, the array spec and rules, `\[4pt]`, and reaction arrows (`⇌ (heat / cool)`) are plain text.
  - A QR code exists only on the opener: a square margin portrait (Gay Lussac) is a figure.
- **Agent re-reads that were needed** (now traps in `.claude/workflows/ncert-chapter-pipeline-a2n.js`):
  - A2S: transcribe every row of a multi-row display; p019 stopped before the 34.73% row.
  - A2S: transcribe a whole scheme line; p020 gave only `mass`.
  - A2N: rewrite a scrambled inline stacked fraction with its tokens reordered (`( 2 54 1 . cm in` → `(2.54 cm / 1 in`).
- Headless Edge 156 prints nothing on this machine. `compare_render.print_html` tries each browser with a private profile, and Chrome works.
- **Pictures must be draggable in the print-rendered HTML** (user, 2026-11-07). On a print-rendered sheet every picture is part of the ground, which ignores the mouse, so nothing could be dragged or copied. `render_print._pictures` now lays each figure's own CDN crop (panels one by one, plus the QR code) over its `image_bbox` as an invisible `img.pic`. The sheet stays pixel-identical; drag, "Copy image" and "Open image in new tab" give that one picture. Tables, ornaments and nodes without `image_bbox` are not overlaid, and the overlays are hidden in print.

## 27 · CHE11L ch02 (Structure of Atom) and ch03 (Classification of Elements): the second and third chemistry builds (2026-11-07)
All rules are gated to chemistry (`_CHEM`, the CHE book id, or CHE11 design attributes) unless noted.
- **Sheet height varies by chapter.** ch01 is 746.7/764.7pt, ch02 and ch03 are 784.5pt, and the extra height sits at the TOP. The head cut is `head_cut_from_bottom_pt=702` (`extract_page_layout._head_cut`). With the 0.08 fraction, ch02's `structure of atom 37` went into paragraphs at 12 page joins and no page got a folio.
- **Ch01 user fixes.** A plain-face `Fig. 1.6 helps to visualise...` is prose; a caption's label is set bold or italic (`caption_label_set`). A picture inside a display equation is part of it (`equation_art_inline`, `_drop_equation_art`).
- **Passages break when the tree changes after A3.** Fingerprints move and passages silently detach. Two causes:
  - `tree_passages` matched identical fingerprints (`Solution`, uncaptioned tables) to the first node in the chapter. It now uses each node once, chapter-wide, in numeric section order.
  - `chapter_steps.py check/list A3` regenerates every A3 input, and `check` renames failing outputs to `.failed`. Never run them by hand mid-chapter. Re-run the workflow instead.
  Also, `_structure_status` wrote the invalid status `pending`; it now writes `stale`.
- **Problem boxes.** A2 reads `Problem 2.6\n...\nSolution ...` as one box, while the layer splits every line. `_align` now keys a CHE box by its first line, as numbered questions are. The first version applied to every CHE block and fused Exercise 3.31's (a)–(f), so it is limited to boxes.
- **Cross-column continuations** (`_claim_absorbed`) must start where the last claimed piece's text ends (`_continues_at`). Matching anywhere in the block let `From Fig. 3.6(a) ... the first ionization enthalpy` claim Problem 3.6's question. A continuation cut keeps an opening `(` with its word (`(iii)`).
- **Lost blocks.** An A2 block attached to no element, whose words or opening the page no longer holds, is put back by `_rescue_lost_blocks`:
  - It replaces the layer's mangled copy, if one survives.
  - It keeps its own spacing, so a chart such as p027's `0   1  2` does not close up.
  - It is skipped by the Symbol decoder, which turned `½ mv²` into `½ μϖ²`.
  Examples: ch02 p022 `Solution / Since K.E. = ½ mv²`, p027's l-value chart, p035's `(i) sᵃ pᵇdᶜ ...... notation`.
- **`unsure` is never printed.** An A2S read whose latex or text is `unsure` is skipped (`join_agent_special`). Five Oct-22 ch02 reads printed the word `unsure` into the MD.
- **Displays read from a misplaced box.** A2's box for (2.11) sat on blank space. A wordless layer piece near a display, in its column, whose every letter and digit the display (with its number) holds, is dropped (`_drop_equation_layer_twins`).
- **Headings.** A tracked heading (`A N D T Y P E S`) loses its word gaps. `_titles_from_a2` takes the spacing from the A2 or A2S read when every character matches, and title marks are remapped (the mismatch was the ch03 to_markdown crash).
- **Table cells.** Inline LaTeX in a cell (`$\Delta H_1$`) becomes `∆H₁` (`cell_math`), using U+2206 as the book prints it.
- **A2N check.** Restoring script letters (`sa pbdc` → `sᵃ pᵇdᶜ`) is not a dropped word; the check compares again with the scripts unmapped.
- **Agent retries needed** (each one `retry1` with `previous_attempt_failed`):
  - A2S p015-b12: the display's last row `= 517 nm` was missing.
  - A2S p013-b6, p018-b12, p020-b10: misplaced boxes, answered `unsure`.
  - A2 p042 and p043: inline-formula prose (`H₂⁺, H₂ and O₂⁺`, Exercise 2.41's nuclides) was deferred as an equation. A2S rightly found no display.
  - A2N p035: `sa pbdc` was left unfixed.
- **Resuming a workflow replays cached build results.** Bump the `-jN` job suffix, or start a fresh run.

## 28 · CHE11L ch04–ch09 (2026-11-07)
- **Source PDFs differ.** ncert.nic.in's kech104/106/108 have broken Identity-H ToUnicode maps (ch08 51% garbled: `VWXG\LQJ` = studying, a code-minus-29 glyph order). The user's attached copies of ch06–09 are clean; use them. For ch04, `code/fix_pdf_tounicode.py` rebuilds the maps from other embedded copies of the same font (23% down to 0.1%).
- **Duplicate pictures from the layer** (`_drop_layer_dupe_figures`). An uncaptioned figure that no page read listed goes when either:
  - 80% of the whole words inside its box are already in the chapter text; or
  - it holds no words, and a page read covers 40% of it, or it is a one-to-two-line strip.
  All 19 such crops across ch02–ch09, each looked at, were displays, tables or text set as images, the EXERCISES tab, tint bands, or second crops of a listed figure.
- **Stacked LaTeX** (`\underset`, `\overset`, `\stackrel`) leaked as `overset+1H` (ch07's oxidation numbers, ch08/09 structures). `latex_plain` now gives `H (+1)`. Inline `$…$` in CHE bodies and captions goes through `cell_math` (letters plus script marks).
- **A caption cut off mid-line** (Table 7.1's subtitle) is completed from the A2 block it stops inside (`_caption_from_a2`, sub- and superscript digits folded).
- **A restored A2 block always gets a box.** A page's first block had none, and ch08's build crashed on KeyError 'bbox'.
- **Acceptance checks now also scan the MD** for leaked LaTeX command names, `$…$`, `unsure` lines and stray `![](…)` pictures, and inspect every uncaptioned layer figure by eye.
- **A long running head with its folio** (`organic chemistry – some basic principles and techniques 257`, 60 characters) was over classify's 60-character head limit, so it was typed a paragraph. Its title split off as a side note into the text 19 times, and every recto lost its folio. With `caption_label_set`, a head-band line that is a title plus a folio is the running head.
- **A caption in the next column, delivered as the tail of a paragraph block** (ch08 p025 `Fig.8.7 Different types of fractionating columns.` inside the left column's block, because the rows share baselines) is split off as a `figure_caption` (`_split_column_tail_captions`). The condition: its lines lie wholly right of the block's others, they are the text's tail, and they open with a bold `Fig. N.M`.
- **A caption-only node belongs to the picture over it** (`_fix_chem_figure_captions` rule 3). A2S left the caption line out of its read of ch08's apparatus figures (8.5, 8.8, 8.11, 8.12, 8.15, 8.17) and the named structures on p010/p020. The caption became its own "figure", cropped from the caption's own lines, and the real picture went out uncaptioned: each figure twice in the MD.
- **An unnumbered caption only A2 read** (ch09 p025, the Kekulé portrait's name and dates, which the layer took into the figure box as labels) goes to the uncaptioned figure A2 listed next to it (`_captions_from_a2_blocks`).
- **A table's sideways labels are the table's.** Table 7.1's `Increasing strength of oxidising/reducing agent` was only page furniture. They are now `side_labels` on the table node and lines under the grid in the MD (`_attach_table_side_labels`).
- **A crop edge never slices a text line** (cut_figures, `caption_label_set`). A line straddling the top or bottom edge with its centre outside the box moves the edge clear of it. The prose-band rule, a line running past the box's sides along its top or bottom, now applies to CHE11 too. Seen on ch09 p025/p026 and ch08 p003/p020/p021.
- **More LaTeX.**
  - `\substack{a\b}` becomes `a b`.
  - `\downarrow`, `\longleftrightarrow` and friends become arrows (Chemistry only).
  - `\diagup`/`\diagdown` and rows of bond lines only (`; | | ;`) are drawing and are dropped.
  - A branch under its bond, `\underset{\substack{|\ Br}}{C}`, is `C (Br)`; a double bond `||` to O is `C (=O)`.
- **Any tree-text change detaches A3 passages** (ch09: 7 equation paragraphs after the `\substack` change). Re-run the workflow so A3 re-dispatches.
- **An estimated box is measured** (`_measure_estimated_boxes`). A restored A2 block's box is a strip under the element before it. ch04 p026's `(ii) Formation of SF6` came after a 20-line paragraph, so its box ran off the page (y 0.90–1.01). The text-layer line that opens the node's text gives the real box.
- **Crops, final CHE11 rules** (`cut_figures`, gated by `caption_label_set`):
  1. An edge moved off a text line goes back out to the figure's own vector strokes, which start inside its box. ch08 p020's `I`/`II` labels are strokes down to y 695.4, under a prose line whose box starts at 694.
  2. Short lines (`butane are:`) are cut off like prose.
  3. A narrow margin bar running well past the box (the exercises' green bar, ch09 p032 and ch08 p038) moves that side edge clear.
  4. Text rows the box opens with, which the page's text already holds (`Problem 8.10 / Write the structural formula of: …`, ch09 Problems 9.1 and 9.7), are trimmed off the top. Trimming stops after a `Solution` row, and at a row with drawn ink beside it (ch08 p015's `NH2`).
  Each changed crop was checked by eye, live against new (`<scratchpad>/crop_diff.py`).
- **More LaTeX:** `\curvearrowright` → ↷; `\ddot{Y}` → Ÿ (a lone pair). Chemistry only.
- **Crop rules, tightened after the live-vs-new review** (2026-11-08):
  - Only a PROSE line moves a crop's SIDE edge. ch04 p005's own `O:` stood right of A2S's narrow box, and the side cut halved [O N O]⁻.
  - An edge follows the figure's strokes at most 3pt. A tall stroke pulled ch07 Fig 7.1's top back over `Reaction (7.15) may be rewritten as :`.
- **Tried and reverted: snapping table crops to their ruled grid.** It lost header rows (Tables 2.3, 2.4, 3.1, 3.4, 3.5, 3.9), because the header fill isn't connected to the body rules. Two table pictures are still wrong from A2S's boxes:
  - ch03 Table 3.6(b): cut at the right.
  - ch06 Table 6.5: shows eq. (6.13) and one header row.
  Both grids are complete in JSON/MD. Fix those boxes with an A2S retry, not a geometry rule.
- **More crop refinements:**
  - A margin bar must run ALONG the box (overlapping half its height). A stroke elsewhere in the column cut ch04 p005's [O N O]⁻.
  - The slice rules apply to pictures only. A table's crop holds its own text, and ch03 Table 3.6(b) lost its header row.
  - A body sentence (5+ words that the page's text holds) inside a figure box is made transparent rather than cut. ch07 Fig 7.1's box takes in `Reaction (7.15) may be rewritten as :` on the row of a figure label.
- **Open:** ch06 Table 6.4's picture is also a wrong region from A2S (it carries a pink box and the 6.4 heading). Same remedy as Tables 3.6(b) and 6.5: an A2S retry.
- **A table stands in A2's box** (`join_agent_special._che_table_at`, CHE only). A2's table boxes match the good tables at IoU 0.8–0.96. The layer element the cover vote picked did not, and gave these:
  - a caption strip as the table's picture (Tables 4.1, 5.2, 6.9, 9.1);
  - a box over two tables (3.6(a), 3.8(a), 8.2);
  - a box across both columns (6.5, whose grid was garbage from eq. (6.13));
  - a left-column paragraph merged into Table 6.2 by the cell-word fallback;
  - no table at all for 6 reads (Table 4.7, the ICE tables on ch06 p013/p016, ch09 p004/p013).

  Now, when the matched element's IoU with A2's box is below 0.6, the table is placed as follows:
  1. The caption element printed just over the box carries the grid. Its line joins the box when it is the grid's width.
  2. Otherwise a new element is set in A2's box.
  3. The layer's lines of the grid inside the box are absorbed: either every word is a cell word (script digits folded, `H₂O` = `H2O`), or it is a fragment of 4 words or fewer lying wholly inside.

  Prose is never absorbed. ch06 p016's block held `Let x mol per litre of PCl5 be dissociated`, and the first version dropped it.
- **Reading order around a full-width table (CHE11).** A2's block numbers read column by column past a full-width table or figure at 5 of 6 such places in ch02–ch09. `_two_column_order` cut the page into bands instead. On ch03 p002 that glued `relationship, referred to as the Law of Triads …`, left column below Table 3.1, to the right column's `The Periodic Law …`. For Chemistry, the order whose text keeps A2's numbering (fewest inversions) now wins.
- **Removed duplicates are not losses.** When a grid's layer lines are absorbed, sentences printed in a table cell are no longer also printed as paragraphs. Table 4.8's `Reason for the shape acquired` column printed twice before. The lost-word check reports them as missing; check that they are in the grid.
- **A caption element that took the header's first words** (`Table 3.1 Dobereiner's Triads Element Atomic`) drops a tail of 2+ words that opens the header.
- **A caption that ran into the header** loses the header's words (`_strip_header_tail`, every CHE table): `… Atomic Hydrogen Series`, `… of Elements Digit`, `… (at 298K) Ionization Constant, Ka`, `… at 298 K Base Kb`. Trailing words made only of header words (2+ letters, or a whole squashed cell such as `Kb`) are cut, and 4 words always stay.
  Still open:
  - Table 3.5's fused header text (`IUPAC nomenclatureName according to …`).
  - Table 8.1's caption, merged with the body line `… can also be classified on the basis of functional groups …`. Trimming it would drop that text.
- **Moved figures keep their order** (`_move_figures_to_first_mention`, CHE). `… shown in Table 4.2. … given in Table 4.3.` moved both tables behind one paragraph, each straight after it, so 4.3 came before 4.2. Figs 4.10/4.11 and 4.13/4.14 swapped the same way. A moved item now follows the items already moved there. Check: every chapter's `**Table N.M` / `***Fig. N.M` sequence is ascending.
- **A drawing's own label is kept** (cut_figures `_own_label`, CHE11). ch06 p033's `Acid strength increases` straddled A2S's box bottom. The slice rule dropped it, so the diagram lost its label. A short line (5 words or fewer) within the drawing's width that the page's text does not hold, and that A2 does not list as a caption, widens the edge to take it in, up to 20pt. Kekulé's name is an A2 caption, so it stays out.
- **Table caption header tails:** script letters are folded (`Kₐ` = `Ka`), and each piece of a header cell is matched squashed (Table 6.6's `Ionization Constant, Ka`).
- **Own-label rule, final form:** "held by page text" means the same whole LINE printed elsewhere, outside every figure. A phrase inside a sentence (`… the acid strength increases. For example,`) does not count, and neither does the label's own element. A line that is part of a longer paragraph block standing on it is prose, not a label (`the reaction (Fig. 6.7) :`). `_page_text` itself stays the page's full text: removing text inside figure boxes from it brought back the Problem 8.10/9.1/9.7 question text and Fig 7.1's sentence.
- **crop_diff pairs nodes by id.** The book's two tables numbered 9.2 trade ids between builds. Their "swapped" crops are identical pictures.
- **What a crop may leave out as "already printed"** is text A2 READ, standing AT that row (`_a2_holds`). It is not any text on the page. ch06 p033's second diagram label `Electronegativity of A increases` is a layer fragment that echoes the paragraph beside it. Trimmed as text, it was lost from every output. The Problem 8.10/9.1/9.7 question rows and Fig 7.1's `Reaction (7.15) …` are A2 paragraphs at their own rows, and stay trimmed or blanked.
- **A caption that runs past A2's stops where A2's does** (`_caption_cut_to_a2`, CHE), when the rest is printed elsewhere:
  - Table 8.1 took the paragraph beside it (`Organic compounds can also be classified …`). That sentence is printed as its own paragraph, so nothing is lost.
  - Table 3.5 took its own header fused (`IUPAC nomenclatureName according to …`). Split at the fusions, every tail word is a header word.

  Dry-run over ch02–ch09: only Tables 3.1, 3.5 and 8.1 change.
- **JSON vs exact HTML** (`code/check_json_vs_html.py <cdir> [--detail]`, every chapter). The exact HTML is the print; the JSON is the tree. Per page the check compares:
  - words printed (outside figures, head and foot) against the JSON nodes nearby, by word and by squashed text;
  - the overlaid figure pictures against the JSON's figures;
  - each caption's words against the page.

  Found 2026-11-10:
  - **ch04's HTML text had no word spaces.** kech104 positions words without space glyphs, so the selected text read `forexample`. `render_print._segments` now puts an invisible space at a word-sized gap (> 0.2 × size) between inked glyphs.
  - **LaTeX names left as words in the JSON:** `ominus` (ΔfH⊖, 92 times in ch05), `oplus`, `rparen`, `triangle` (the heat Δ over an arrow), `bigcirc`, `multicolumn`, `chemfig`. `latex_plain` maps them for Chemistry (⊖ ⊕ ) Δ ⌬, the cell text, ⌬ for a six-ring). `code/check_latex_leaks.py` scans every chapter.

  Expected differences, not defects:
  - the QR code (HTML-only picture);
  - tables printed as pictures (their JSON grid words are not live text in the HTML).
- **An unread crop over a read picture gives it its caption** (`_fix_chem_figure_captions` rule 4). Found by the JSON-vs-HTML picture check: ch04 Fig 4.8's caption sat on a layer crop spanning both columns (half of Fig 4.7 plus the curve). A2's crop of the curve was uncaptioned, and the exact HTML could not overlay it, one picture per place. Dry-run over ch02–ch09: only this figure changes.
- **Bracket pieces in mixed runs** (`render_print.grounds` / `_runs`, 2026-11-11, user report on ch02 eq. 2.13–2.21). MathType sets a tall bracket's pieces (⎛⎜⎝ ⎞⎟⎠) in the same Symbol run as `=`, `−`, `×`. Only all-piece runs were kept in the ground. Mixed runs were removed whole, and their pieces were then drawn as live text in a substitute face, as thin stretched strokes cutting the fraction.
  - The live text now never sets a piece.
  - The ground puts each piece back from the printed render. The window is widened 1.5–2pt, because the curve runs past the glyph box, and other glyphs' boxes in it are excluded.

  Affected: ch02 p019–023, ch05 p026, ch06 p010/p039. ch01, ch03, ch04, ch07, ch08 and ch09 have none.
- **Fonts' own private codes, read from the print** (2026-11-12, user: "its H power ⊖ and not 0").
  - **HTML** (`render_print._FONT_PRIV`): MathB 0x30/0x56 is ⊖ (207 times; it printed `0`), Webdings 0x79 is ⊖, MathB 0x78/0x79 are `|`/`‖` bonds, MathB 0xC4 is ≃, EuclidMathOne 0xC7, MathC 0x6C and WP-MathA 0x20 are ⇌, Wingdings 0xE0 and Wingdings3 0x67 are →. Adobe's private piece codes U+F8E5–F8FE are pieces, so they stay in the ground (ch05's `vaporisation` arrow, ch06's square brackets, ch08's bonds). Bookman glyphs 308/311 are α/σ (ch04's MO lines printed `�`).
  - **JSON** (`_decode_layer_glyphs`): layer text carried Symbol and MathB codes. They are decoded, with bracket pieces read as one bracket, extenders as bond `–`/`|` or dropped as an arrow's shaft, and marks remapped.
  - **Scrambled layer formulas** (`_repair_scrambled_layer_formulas`): an empty `( )` beside a loose `g` is taken from A2's line, formula span only. Fixed `Cl(g) + e⁻¹(g) → Cl⁻(g)` (ch05), `H₂(g) → 2H(g)` (ch05) and the Fig. 6.4 caption (ch06).
- **Pure piece runs are put back too.** A run of only pieces was kept in the ground, but a neighbouring run's redaction box overlapped it and took it out: ch06 p020's [CH4(g)][H2O(g)] square brackets printed as `▯` (user, 2026-11-12). Every piece, in a pure or a mixed run, is copied back from the printed render.
- **Check every font mapping by ink.** WP-MathA's 0x20 (taken for ⇌) has no ink: it is a real space, and the ⇌ beside it is drawn art. Mapped, it would draw ⇌ twice. A mapped code must show ink in its own box that goes away when the text is removed.
- **A chapter-wide glyph map** (`render_print._doc_glyph_maps`, user report on ch08, 2026-11-12). On ch08 p021 and nine other pages the text layer named capital glyphs by lower-case letters: `r esonance e ffect`, `s olution` and `structural` for STRUCTURAL. Those pages' font subsets had no cmap, so the page map was empty. The lower-case letter is also narrower than the printed capital and left a gap. The same font's gids are mapped on other pages (InDesign keeps the original glyph ids), so a page without its own map uses the chapter's. Only ch08 changes (10 pages, all checked against the print). The JSON was already right (A2 read `Resonance Effect`, `Solution`).

## 29 · Hindi books (edition H) (2026-12-10)
First chapter: BIO11H-ch15 (शरीर द्रव तथा परिसंचरण), twin of BIO11L-ch15. **Every Hindi rule is gated on Devanagari text or a Chanakya font**, so English, Chemistry and Physics books stay byte-identical. Keep new rules gated the same way, and regression-check BIO11L only against copies built outside `data/`. Line numbers drift; the pointers below are function names.

### Identity
- **Book id `BIO11H-chNN`.** The edition letter `H` (`book_design.parse_book_id` takes L/O/M/H) means the latest edition, in Hindi. `build_chapter_json.py` sets `EDITION_WORD["H"]="new"`, `EDITION_NAME["H"]="latest"` and `BOOK_LANG["H"]="HI"`; `run_chapter.py --lang` defaults from `BOOK_LANG`. Never fall back from H to L or back: that puts the English text in the Hindi chapter.
- **Source and register.** The PDF is `source_pdfs/new/class_NN/<subject>_hindi/Chapter_N.pdf`, read straight from that folder (`chapter_steps.py`, `step_plugins` source-PDF lookup, `extract_ncert_figures.py`). The `register/books.csv` row is `BIO11H,Biology_hindi,11,Hindi,latest,,2026-27,…`.
- **Output folder** (`chapter_out_dir`): `data/new_ncert/class_NN/<subject>_hindi/chNN_<ENGLISH slug>/`. A Hindi title slugs to nothing, so the folder takes the English twin's folder slug, or `_ENGLISH_SLUG` if there is none.
- **Node ids.** `doc["book"]` is `BIO11` (no letter); `doc["book_id"]` is `BIO11H`. `chapter_tree.stable_id` hashes (book without the edition letter, chapter, tree path), so a PYQ mapped once serves both languages. That holds **only if the Hindi tree has the same shape**. Mid-build ch15 shared 20 of 64 ids (a duplicate title node and missing summary/exercises nodes shifted the paths); after the fixes below it shares 75 of its 78 ids with the twin's 77. After every build, diff the twins' id sets.
- **Rows** (`export_rows.py`):
  - PK is `CH#BIO11-NN#HI`.
  - `_slug` keeps Devanagari for any non-EN lang. The ASCII rule had put 36 of 40 terms on the one key `TERM#`. Duplicate slugs get `-2`, `-3`.
  - The term `list_key` is `TERM#HI#<slug>` (English keeps `TERM#<slug>`). Pairs are `PAIR#BIO11#HI`: Hindi pairs only with Hindi.
  - `subtopic_key` is `BIO11-CH15-HI` (the `-<lang>` suffix for any non-EN lang), so Hindi subtopic rows never land on the English list's key.
  - The STYLE key is `BIO11H`. It must be its own: `BIO11H` sorts before `BIO11L`, so a shared key would publish the Hindi page as the English style.
- **A3/A4** (`structure_inputs`):
  - `norm` (the passage fingerprint) keeps Devanagari after NFC with ZWJ/ZWNJ dropped; the a-z0-9 rule gave 14 of 39 paragraphs the one fingerprint `para|`. Latin strings take the old rule.
  - The A4 list is the Hindi chapter's own, `a4_book` → `BIO11H-CH15` (also used by `join_agent_structure`). Keyed by `doc["book"]`, it read and overwrote the English `BIO11-CH15`: the first ch15 JSON carried 13 English subtopics.
  - The inputs carry `A3_HINDI` / `A4_HINDI` (`language: "hi"` + a note): a sentence ends on `।`; subtopic names are the book's printed Hindi, never a translation. The A4 input also lists `_latin_words` (Latin words the chapter prints).
  - `checks/A4.py _hindi` (runs only on `language: "hi"`): every name has Devanagari and no Latin word outside `_latin_words`; `from_heading` is a heading of the input; every input passage is covered by a known id.
- **CDN folder `ncert/<reprint>/BIO11H/chNN`** (`cdn_publish.publish`, `upload_assets`). The crop names and node ids are the same as the English twin's, so the book id in the folder is all that keeps the keys apart. `publish` therefore refuses a JSON whose `book_id`-chNN is not the chapter asked for, or whose `lang` disagrees with the edition (H book without `HI`, or `HI` on a non-H book).
  - `upload_assets._slug` reads Devanagari digits (`२०२६-२७` → `2026-27`), else the imprint slugged to `unknown`; `upload` raises on any non-ASCII file name or folder before sending.
  - ch15 published 19 keys: 5 crops named by printed folio (`p194_fig01`, `p195_table01`, …), `p193_header`, `p193_qr`, and one `pNNN_ground.png` per page (0.4–2 MB each); `--verify` 19/19 OK.

### The PDF
- **Producer:** PageMaker 7.0 → GPL Ghostscript 8.15.
- **Fonts.** Hindi is set in Walkman-Chanakya905 (Normal, NormalItalic, Bold, BoldItalic), a pre-Unicode legacy encoding: the title's layer reads `'kjhj nzo rFkk ifjlapj.k`. Latin (`CO2`, `ECG`, `Rh`, folios) is Bookman-Light or Bookman-Demi, 10pt beside 14pt Chanakya. The imprint is Arial.
- **Italic shows only in the flags.** PyMuPDF cuts span font names to 24 characters, so Normal and NormalItalic both read `Walkman-Chanakya905Norma`. Read italic from span `flags & 2` (6 vs 4) or from the full names in `page.get_fonts()`. A mark check by font name misses every Hindi italic (ch15 p004).
- **A Latin word in a slanted heading** is set upright and slanted by the text matrix (`Rh`, p004 15.1.3.2). `hindi_layer.mark_sheared` sets flag 2 on spans that start at a sheared `Tm`.
- **No fake bold in prose.** Render mode is 0 throughout; the only overprint is p008's folio. The font flags describe all bold and italic.
- **Page boxes.** The CropBox is (18, 18, 594, 802.8), i.e. 576 × 784.8 pt, on the same 612 × 820.8 sheet as the English (CropBox 0, 19.1, 612, 801.7). Every Hindi coordinate is the English one −18 in x and +1.1 in y. Same design, measured: `book_design._EDITION_OVERRIDES[("BIO","11","H")]`, `MEASURED_EDITIONS`.

### The converter
- **`code/lib/chanakya.py`:**
  - `convert`: one run → Unicode. KrutiDev layout plus Chanakya's own keys, each checked on the ch15 page images.
  - `rebalance`: moves a sign split across adjacent Chanakya runs (है printed as regular `g` + bold `S`).
  - `is_chanakya`: the font name contains `Chanakya`.
- **`code/lib/hindi_layer.py`** patches `pymupdf.Page.get_text` (text, words, blocks, dict, rawdict, json), only on pages that carry a Chanakya font. It is installed by importing `code/lib` (`lib/__init__.py`). **A script that reads a Hindi PDF must `import lib` first**, or it sees raw keys.
- **Hindi glyph positions are approximate.** After conversion, rawdict `chars` are spread evenly over the span box. For real glyph geometry use `hindi_layer._orig`, as `render_print._hindi_runs` does.
- **Open edge:** `(?<=\S)%` → visarga turns `5%` into `5ः` (and a `)%` inside a Chanakya run into `)ः`). Every colon in ch15 had a space before it. Grep each new chapter's layer for `ः` after a digit or a bracket.
- **Nukta letters come out decomposed** (ड + U+093C, NFC-normal), and the A2 reads match. Normalise both sides the same way or not at all; **never NFKC only one side**.
- **Stale inputs after a converter change.** A2 inputs written before the change keep the old text (`मेंं`, `) रू` in ch15's p005/p010/p011 inputs). After any `chanakya.py` change, rebuild the A2 inputs, and compare reads with the live layer, never with stored inputs.
- **ch15 proofread:** 0 converter errors on 12 pages. Book misprints (अकुंर, अलिंदं, एथिरोकाठिंय, `हालांकि;`) stay as printed.

### Layout (`extract_page_layout.py`)
- **A Latin word on a Chanakya baseline is never a script.** `runs_for_lines` records the row's Chanakya origin (`row_origin`), and a span on it gets `script: None`. Before this, the 10pt Bookman `Rh`, `AB` and `स्तंभ I` were read as superscripts.
- **No fake small caps in a Hindi line.** `_smallcaps` returns None for any line with a Chanakya span or Devanagari text: `15.1.3.1 ABO समूह` (size ratio 0.71) came out `abo समूह`.
- **`isalpha()` is False for Hindi words**, because vowel signs (ा ं ्) are Mn/Mc. The unnumbered-heading test also accepts `[ऀ-ॣॱ-ॿ]+`. The same goes for Python's `\w` (it excludes vowel signs) and `\b` (it fires inside words: `re.match(r"शब्दावली\b", …)` is None). In new patterns use `[\wऀ-ॿ]` and `(?![\wऀ-ॿ])`.

### Checks and keys made Devanagari-aware
Detection uses `[ऀ-ॿ]`; words use `[ऀ-ॣॱ-ॿ]` (letters and signs, no danda, no digits).
- **Checks:**
  - `checks/A2.py _prose_words`
  - `check_words_vs_print.toks`
  - `check_html_parity`, which also counts `जीव विज्ञान` and `अध्याय` as furniture
  - `check_json_vs_html`
  - `text_layer_residue` (`DEV`, `_lettered`)
  - `check_chapter`: a word is 4+ Devanagari characters; `CAPTION_IN_PROSE` knows `चित्र`/`तालिका`, and a postposition after the number (`चित्र 15.1 में`) makes it a mention
  - `fix_structure_refs`: a Devanagari start may continue a sentence
- **Join and fingerprint keys:**
  - `join_agent_text._norm` keeps Devanagari. With `[^a-z0-9]`, every Hindi block keyed to its digits, the join ran by position, and p009's second paragraph was dropped.
  - The same `_norm` lets **figure labels be absorbed**: the A2-figure pass (`short_text`, the `absorbed_labels` filter) refuses a label whose `_norm` is in `kept_text` (A2's own blocks). Every Hindi block and label keyed `""`, so every Hindi label counted as "kept as a block" and stayed a stray paragraph.
  - `structure_inputs.norm`: see A3/A4 above.
- **Joining across breaks:** `stitch_across_pages` treats a Devanagari start as lower case and `।`/`॥` as sentence ends.

### Marks placed by layer position (`join_agent_text._take_runs`)
- **Hindi repeats its line endings,** so a mark searched for by its text lands on the first copy. ch15 p002 bolds only the `।` of `(बाईकोनकेव) होती है।` (line 6); the search found `अधिक होती है।` on line 2, and all three deliverables bolded the wrong danda. The context-word test compares `[a-z0-9]` only, which a Devanagari word reduces to nothing.
- **Fix, Devanagari blocks only (`_DEVANAGARI` gate, not CHE11O):** `_hi_layer_map` aligns the layer's run text onto the agent's text (difflib; None under 60% agreement); after each run is placed, `_hi_relocate` moves it, if it sits more than 15 characters from where its layer offset maps (`_hi_text_pos`), to the copy of the same text nearest that spot with the same word/non-word edges and no overlap with earlier marks. `_hi_wordish` is the edge test.
- **A2's term marks skip a copy the layer printed plain** (`_hi_layer_plain`): A2 gives one box's bold terms to every paragraph cut from it, so the `सारांश` box's first paragraph got the bold `ऊतक द्रव` on its plain `लसीका ऊतक द्रव` (p011); the bold copy is in the next paragraph.
- **A lone bold danda drops** like a lone bold full stop: `।` and `॥` are in `chapter_tree._TRIM_TAIL`.

### Contents rail (`build_chapter_json._rail_style`)
- ch15 p001 sets the number `15.1` upright and the title `रुधिर` italic (flags 4 / 6). The entry style came from the first run, the number, so every italic title was lost. For a Devanagari entry the style now comes from the title run (`_rail_title_run`), and `_rail_num_slant` adds `num_i: false` when the number's slant differs (as `num_b` does for PHY11 weight). The MD then writes `- 15.1 *रुधिर*` (`_num_upright`). English entries are unchanged (number and title share one face).

### Figures and tables
- **Hindi table crop (`cut_figures._hindi_table_rect`).** The table element runs from its `तालिका 15.1 …` caption to its last row, so the padded text box put the caption in the crop and cut off the peach ground's edges (p195). For a table whose lines are Chanakya, the crop is the rows under the caption line plus the drawn ground and rules they lie on (half the outline stroke added). Non-Chanakya tables return None and are cut as before.
- **Labels inside a figure** are absorbed via the Devanagari `_norm` (see above).

### Hindi structure words (landed unless marked pending)
- **`अध्याय NN` is the chapter banner, never the title.** Handled in `chapter_title_of`, the `build()` title fallbacks, `_restore_title_lines` (its Latin-only key duplicated the title node), and step_plugins `_CHAPTER_PREFIX_RE`. The `extract_page_layout` guards (a head-band line with a folio in `classify`, both bands; the opener's top-band title in the running-head demotion) take `अध्याय|इकाई|एकक` (unit is `इकाई` in Biology, `एकक` in Chemistry), ended by `(?![\wऀ-ॿ])` because `\b` fires inside `अध्यायों`. No change on ch15, whose `अध्याय 15` sits at y 0.32; they guard unit openers and a Hindi head-tab opener.
- **`सारांश` → summary, `अभ्यास` → exercises.** Handled in `chapter_tree.classify_heading` (`_UNNUMBERED`, Devanagari key), `build_tree`, and the join_agent_text heading-in-box test (end = no letter follows). The Summary needs nothing more: ch15 gives 5 paragraphs with the same ids as English ch15 (3 on p203, the cross-page tail and 1 on p204, the same shape as the twin). The generic join (`join_agent_text._split_absorbed_paragraphs`, indent test) splits it, as for BIO12L. `_split_summary_box` belongs to the `title_lines_join` (Chemistry) path, which no Biology book takes in either language. For a Hindi Chemistry book, use whatever the user decides for CHE12L.
- **`चित्र` / `तालिका` captions and references.** Handled in `_FIG_REF`, `_TAB_REF`, `_FIG_NUM`, `_TAB_NUM`, `_CAPTION_LABEL`, and the caption merge and own-text rules; on the layer side, `_cap_words` and `_CAPTION_START(_UC)`. Without them every figure `number` was None and no figure moved to its first mention.
- **Parts `(क)(ख)(ग)(घ)(ङ)(च)`,** in this order; the book may skip ङ. Handled in `_DEV_PARTS`, `_ITEM_START`, `_PART_LEAD` and `_PART`, and in `extract_page_layout.classify`'s list role (`^\(?[कखगघ]\)`, the twin of `[a-d]`). The role matters only for a layer block that A2 did not claim, because A2's kind overrides `paragraph`/`list`. No change on ch15: no layer block opens on `(क)`.
- **Match the columns:** `मिलान` (`_MATCH_WORD`), rows `(i) … (क) …` (`_MATCH_ROW_HI`), header `स्तंभ I` / `स्तंभ II`.
- **Sentences end on `।`/`॥`,** and on `?`/`!` when Devanagari follows (`chapter_tree._SENT_END`). Before this, every Hindi paragraph was one sentence. A full stop is not a stop: it ends abbreviations (`मिमी.`, `मिली.`).
  - **`_Q_SPLIT`** (exercise fallback split) also takes `।` before the number and a Devanagari letter after it. Before, a flattened Hindi block of TWO questions (`13. … करें। 14. …`), too few for the sequential scan (which needs 3), found no number and was left whole with `needs_agent_split`. ch15 is unchanged: its 14 questions come as one run, and the scan splits it.
  - **`_LINE_END_HYPHEN` stays Latin-only, on purpose.** Hindi ends a line with the colon-dash (`भेद स्पष्ट करें-` / `(क) …`, ch15 p012, the only line-end `-` in the chapter's layer; `जैसे-` is common). Welding that would join a lead-in to the next word. A real compound broken at its hyphen cannot be told from it without layout.
  - *Pending:* the MD meta line (`*Biology · Class 11 · new NCERT · …*`) is still in English.

### A2 page reads on Hindi pages
- **Same brief** (`agents/a2-page-reader.md`); the input `text_layer` is the converted Unicode layer. ch15's block kinds: paragraph 42, heading 18, question 14, figure_caption 5, figure 4, table 1, box 1.
- **Habits that differ from the English reads:**
  - **One line per paragraph** (19 `\n` in 85 blocks). Any rule that reads printed line breaks gets nothing.
  - Exercises come as `question` blocks; for Devanagari text, `_A2_KIND_TO_ROLE_HI` maps them to `list`.
  - The Summary is a `box` whose first line is `सारांश`.
- **p001:** `15.1 रुधिर` is both a contents-rail entry and a heading. List every rail line in `running_header_footer_removed`. The check false-failed ch15's p001 on this, and the read was accepted on review.
- **Marks:** ch15 has 42 bold and 2 italic prose terms, and the reads carry all of them. Check marks by `flags`, not by font name.

### Render (`code/render_print.py`, landed)
- **Switch:** `_set_book` sets `_HINDI` when the design's `ground_fonts` holds a Chanakya face (or the design sets `ground_text`); `_GROUND_DPI` is then `GROUND_DPI_TEXT` (400) unless the design sets `ground_dpi`. Design: `print_render=True`, `ground_fonts=("Walkman-Chanakya",)` (a prefix match: Normal, Bold, BoldI). No web font matches Chanakya; naming it in CSS would draw Latin as Devanagari. Everything below is gated on `_HINDI`.
- **Ground = the print minus the live Latin glyphs.** `_mark_live` redacts each live glyph (not a ground face, not a piece, not invisible) by a 0.1pt square at its box centre, which removes exactly that glyph. `_text_ground` builds the ground from three renders: the print (`full`), the redacted page (`bare`) and a no-text page (`empty`): `empty` inside each live glyph's core box, `bare` only where lighter in a 1.5pt ring, and a Chanakya glyph that MuPDF's rewrite **moved** (p012 `(AVN) तथा …` came back 4.3pt right) is taken from `bare` at its new place. Everywhere else the print is untouched.
- **Ink the print hides** (`_hidden`): the p001 opener keeps its running head and folio `193` in the layer under the picture drawn later. A glyph covered by a later fill (`get_bboxlog` index vs trace `seqno`) whose removal changes no pixel is not set live and gets no overlay.
- **Faux bold** (`_merge_overprint`): p008's folio `200` is five plain copies 0.15pt apart; one copy is kept and the run set `-FauxBold`. **Slant from the text matrix** (`_sheared` → `hindi_layer._sheared_origins`): the Latin `Rh` in the heading is set `-Oblique`; `_hindi_font` likewise adds Bold/Italic from span flags, since the Chanakya names are cut to 24 characters.
- **Overlay:** `_hindi_runs` gives one transparent Unicode element per printed Chanakya span (`HINDI_FACE`, `<html lang="hi">`) for select/copy/search. Glyph geometry comes from `hindi_layer._orig`, and `_word_chars` places **each word** at its printed extent with its characters spread evenly inside (fitting a whole line let a word drift up to a word mid-line). If converted and printed words do not pair one for one, the run is spread evenly as a whole.
- **Symbol/dingbat glyphs stay printed** (`_hindi_ink`, `_INK_FACES`): a non-letter glyph in Symbol, MT-Extra, Math*, Wingdings, Hygiene … or any U+FFFD glyph is neither redacted nor set live (ch16 p006's Hygiene arrow vanished; ch14 p010's MathType `⇌` heads were set apart from their shafts and its `+` raised). Greek letters in Symbol stay live; an overprinted one (ch19 p008 `α` ×5) is stroked at `_OVERPRINT_STROKE` 0.06 em (Cambria Math has no bold).
- **Strip-built art at 200 dpi** (`_sliver_art`): a drawing cluster with 50+ fills under 1pt wide (Illustrator gradients/tubes, ch19 Fig 19.3) is taken from a `GROUND_DPI` render scaled up, text ±1.5pt kept at 400; at 400 dpi the strips blended into a smooth peach and the trachea tube went see-through.
- **Look at every page against the print** anyway; `verify_chapter_full` part 7 and `compare_render` give the diff and collisions.

### ch14, ch16–ch19 (2026-12-10, five chapters in parallel)
- **Converter keys added** (`lib/chanakya.py`, each checked on the page images): `Ï` स्र (स्राव, स्रवण), `ß` ह्र (ह्रास), `Â` न्न (विभिन्न), `à` ह्व (जिह्वा), `Þ` half ह् (ह्यूमेरस), `É` ह (चिंहित), `Ú` फ्र (एपिनेफ्रीन), `Í` ऋ (ऋण). Ordering: the `Q` hook also crosses ्र, ् and reph (`izQ` फ्र, `o~Q` क्, `koZQ` र्क); a reph typed between a half form and its ा, or between ा and े/ै, moves out so the pair composes (प्रदर्शित, सार्कोमियर, पदार्थों); `ैे`→ै (`gSs` है), `ॉा`→ॉ (रॉ), `एे`→ऐ (`,as` ऐं); a nukta typed after the signs moves onto the consonant (जोड़ों); `%` after `)`/`]` is a colon, never a visarga (`(Gout):`); `:&` is `:-`. **Scan every new chapter** for characters outside U+0900–097F/ASCII and for `ाे ाै ैे ॉा ्ा`-type sequences in the converted layer BEFORE building A2 inputs — agents copy the layer, and a stale garble (सार्काेमियर) reached ch17's JSON once.
- **A2 inputs are stale after any converter change**: delete `steps/A2/work/<id>-p*.runA.input.json` and re-run `chapter_steps.py prepare` (prepare skips existing inputs).
- **Openers**: every chapter's p001 false-fails A2 (rail entry and the hidden running-head title copy both equal a printed heading); accept with a status file like ch15's. ch19's last page is a blank `टिप्पणी` notes page (0 blocks) — accept too.
- **ch14 PDF opens with the two unit pages** (unit opener + Corti biography), like the English twin; the unit's chapter list stays as text paras, as in English.
- **Build fixes landed (all Devanagari/Chanakya/lang-HI gated):** `join_agent_text._claim_followers` space-blind probe (`CO₂` vs layer `co2` dropped Q4/Q8 and folded Q5–14 into Q3's parts); `_split_exercise_questions` one box per numbered Hindi question; parts `(अ)(ब)(स)(द)(य)…` (`_DEV_PARTS2`) and `(छ)(ज)(झ)` split like English (a)(b); `extract_page_layout._split_leading_heading_hi` (a bold `n.m` heading fused with the paragraph below made the paragraph a section); `_drop_overlap_copies` compares baselines on Chanakya lines (5× overprinted Latin `DCT` bolded `Na+`); `chapter_tree.runs_to_body_marks` keeps a closing bracket a Devanagari bold run opened; `_vector_ink` uses clipped drawings on Chanakya pages (a clipped gradient pulled Fig 16.2's crop over the header band); `apply_agent_figures` may grow a figure box over a silhouette its own labels cross (Fig 19.1 legs); `text_layer_residue` counts a cross-page node on every page it spans, ignores print words inside figure boxes, and hands a dropped piece's boxes to its owner.
- **Node-id sharing** with the twin depends on paragraph counts before each section; ch16 (Hindi opener has 9 paragraphs vs English 4) and ch17 share few ids. By design — the print differs.
- **Agents**: one page per A2 agent; batches of 3 pages stalled (watchdog) under load. A2S/A2L/A3 at 2–4 items per agent were fine.

### ch01–ch05 (2026-12-11, five chapters in parallel)
- **PDFs**: official Reprint 2026-27 (Ghostscript 8.15, 576×784.8pt). ch01 and ch05 open with the two unit pages (इकाई एक + Ernst Mayr, इकाई दो + Katherine Esau); chapter opener is p003. ch04 also uses `WalkmanChanakya901Normal/Bold` (`is_chanakya` matches on "Chanakya") and repeats the folio in its layer.
- **Converter keys added** (`lib/chanakya.py`, each checked on the page image): `í` द्द (उद्देश्य), `µ` – (dash after उदाहरण), `·` * (`*एकाइनोडर्म`, Chanakya901), `ñ` ॰ (डा॰), `’` ष्ठ (पृष्ठ, प्रकोष्ठ), `$` + (`nks $ ck;ksl` दो + बायोस), `£` = ि + reph on the next cluster (`o£xdh` वर्गिकी, placeholder `` resolved after the ि move). Rules: `I(+)k` before the `Q` hook is फ़ (`DyksjksfI+kQy` क्लोरोफ़िल); `ि` before ं/ँ moves past the cluster ahead of the nasal (`faMoh` डिंवी); a ि hidden under ी is dropped (कॉन्ड्रीक्थीज); a reph typed after a half form moves to the full consonant (`ik'Zo` पार्श्व). ch15–19 layers unchanged; ch14 changes in one span (p007 `$`→`+`), already `+` in its published JSON/MD — only the transparent HTML overlay of ch14 still holds `$` (not re-published).
- **Left as printed / layer quirks**: `fNznz` gives छ्रिद्र where the print shows छिद्र (agents copy the image); misprints स्प्रिुलाइना, तंतुे stay.
- **A2 accepted fails**: ch04 p001 (title twice in the layer, 98.9% recall), ch05 p003 (`5.1 मूल` is rail entry and heading).
- **Agents**: at most 64 subagents run at once; the 65th fails to start. A usage-limit stop kills every running agent — `chapter_steps.py check A2S/A2L` then prints `DONE` because it only checks existing outputs; use `list` to see what is really missing.

### Visual-QA text fixes (2026-12-10, ch14/16–19; all Devanagari/lang-HI gated, BIO11L ch16/17 + CHE11L ch04 byte-identical in a mirror root)
- **Paragraphs by indent, line by line** (`join_agent_text._hi_paragraph_groups`, called from `_split_absorbed_paragraphs`): the layer does not cut a Hindi summary at its paragraphs (ch14 p011 split one paragraph over two blocks, ch16 p011 held two paragraphs in one block), so every measured line 8–30pt in starts a paragraph and each block's runs are cut at its lines.
- **Same-page / page-turn joins** (`stitch_across_pages`): a Devanagari block whose first line is indented (`_hi_opens_indented`) is a new paragraph (ch19 `होते हैं–` / `मोचक हार्मोन`), and a paragraph that already took its continuation from a page does not take a second block there (ch19 p009→p010). Inside `सारांश` a paragraph over the page turn stays two (ch15 convention; ch16 and ch19 now match).
- **A2L furniture** (`join_agent_layout`): an unnumbered `decorative_image` etc. is never matched by overlap onto a Devanagari paragraph (it made a split summary paragraph a `decorative_image`).
- **Colon, not visarga** (`lib/chanakya.visarga_colons`): `ः` after a vowel sign/letter or anusvara, before space/punctuation/end, is `:` — in `convert`, in every A2 read (`join_agent_text.load_a2`, used by all A2 loaders), and on the finished doc (`build_chapter_json._hi_visarga_colons`). ch15's layer is unchanged. A3 inputs cut before it still match (`join_agent_structure.tree_passages.fpk`). A2 inputs/checks for ch14–19 still hold the glyph.
- **Scripts**: `_take_runs` places the layer's script runs on a plain view of the agent text (the old in-order matcher gave `pCO₂` another line's `2`), and `chapter_tree.runs_to_body_marks` turns every Unicode script char in a Devanagari node into plain + `sub`/`sup` mark (English prose form). Parts' marks reach the MD (`to_markdown._part_md`).
- **Figures/captions/parts**: a moved figure never goes before a lower-numbered one after the same paragraph (ch17 17.1/17.2); a caption line break becomes a space unless a panel-label line follows (`_hi_caption_lines`); a Hindi question opening on `(अ)` splits into parts under an empty stem (`_split_parts`, ch18 Q7/Q9).

### Running the next Hindi chapter (order that worked on ch15)
1. **PDF** in `source_pdfs/new/class_NN/<subject>_hindi/Chapter_N.pdf`; `register/books.csv` row present; the book's design in `book_design._EDITION_OVERRIDES` (+ `MEASURED_EDITIONS` once measured). Grep the converted layer for `ः` after a digit or bracket (converter edge, above).
2. **Agent steps** via `code/chapter_steps.py` (`prepare`, then `list`/`check <STEP>` per step) or the `ncert-chapter-pipeline` workflow: **A2 → A2S → A2L**, then the first **build**, then **A3 → A4** (they read the built tree; A4 writes the `BIO11H-CHNN` list).
3. **Build everything:** `python -X utf8 code/run_chapter.py BIO11H-chNN --allow-unmeasured` runs build, rows, exact, cdn, check, compare. (`--allow-unmeasured` is a no-op for BIO11H, which is measured; a new Hindi book needs it until its design is.) CDN runs when `--upload` is given, a CDN map exists or `ARIVIHAN_TOKEN` is set.
   - **Timing:** the 400 dpi text grounds take about 3–4 min per chapter; don't kill the build as hung.
   - **CDN token:** `python code/cdn_login.py --phone <number>` sends the OTP, then `--phone <number> --otp <code>` prints the export lines. Set `ARIVIHAN_TOKEN` / `ARIVIHAN_USER_ID` (user scope wins over a stale shell copy, `upload_assets._creds`). Never write the number or the token into this repo.
   - After upload: `python code/cdn_publish.py BIO11H-chNN --verify` (every link fetched, sha256 compared).
4. **Verify:** `python -X utf8 code/verify_chapter_full.py BIO11H-chNN` (from `data_flow/ncert_extractions`; `--no-render`, `--no-cdn`, `--dir <copy>` for a scratch copy). It is read-only on `data/` and writes `qa/verify/<id>/report.md|json` + `compare/`. It runs the existing checks (check_chapter, check_words_vs_print, text_layer_residue dry run, check_html_parity, check_json_vs_html, compare_render, cdn_publish.verify) plus types, marks vs PDF fonts, positions, MD↔JSON, HTML↔JSON, CDN, layout. `check_json_vs_html` reads only `<text x=`, so on a Hindi page (`<text lang="hi" x=`) its counts mean nothing; part 5 does that comparison. Then diff the twins' node-id sets and look at every page.
5. **Regression-check English** after any shared-code change, never into `data/`: build the twin (e.g. BIO11L-chNN) once with baseline code and once with live code in a **mirror root** (its own `code/` copy, real empty `data/` and `cache/`, copied `flags/` and `register/`, everything else junctioned read-only to the live root; outputs redirected outside `data/`), then diff the two outputs. ch15's harness is temporary and lives in the session scratchpad (`regress/regress.py`: `build <code_dir> <chapter_id> <label>`, `diff <labelA> <labelB> <chapter_id>`); rebuild it if the scratchpad is gone.
