"""Does chapter.json reflect chapter-exact.html? python json_vs_html.py <chapter_dir> [--detail]

The exact HTML is the print (page ground + live SVG text from the PDF, picture overlays from the
JSON). Per page this compares:
  * TEXT: words the HTML prints (outside figure boxes, outside the head/foot bands) against the
    words of the JSON nodes on that page (netted against the pages either side, since a paragraph
    or table that runs over a page break carries its words on its first page);
  * PICTURES: the CDN pictures overlaid in the HTML against the JSON's figure/table images;
  * CAPTIONS: every JSON caption's words in the HTML's text of that page.
"""
import html as H
import json
import os
import re
import sys
from collections import Counter

cdir = sys.argv[1]
detail = "--detail" in sys.argv
doc = json.load(open(os.path.join(cdir, "chapter.json"), encoding="utf-8"))
page_html = open(os.path.join(cdir, "chapter-exact.html"), encoding="utf-8").read()

FOLD = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹ₐₑₒₓₕₖₗₘₙₚₛₜ⁺⁻₊₋", "01234567890123456789aeoxhklmnpst+-+-")


def words(t):
    t = (t or "").translate(FOLD).replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff").replace("ﬃ", "ffi").replace("ﬄ", "ffl").lower()
    t = re.sub(r"-\s+", "", t)                         # a hyphen at a line end
    # Devanagari words of 2+ code points (Hindi books; never in a Latin chapter)
    return [w for w in re.findall(r"[a-z]{3,}|[\u0900-\u0963\u0971-\u097F]{2,}", t)]


def walk(ns):
    for n in ns:
        yield n
        yield from walk(n.get("children") or [])


nodes = list(walk(doc["tree"]))
jsq, hsq = {}, {}


def sq(t):
    return re.sub(r"[^a-z0-9\u0900-\u0963\u0971-\u097F]", "", (t or "").translate(FOLD).replace("ﬁ", "fi").replace("ﬂ", "fl").lower())
order = [p["page_file"] for p in doc["pages"]]
idx = {pf: i for i, pf in enumerate(order)}

# --- JSON words per page, figure/table boxes per page, pictures
jw = {pf: Counter() for pf in order}
fig_boxes = {pf: [] for pf in order}
json_pics = set()
captions = []
for n in nodes:
    pfs = [b.get("page_file") for b in n.get("boxes") or [] if b.get("page_file")] or [n.get("page_file")]
    pfs = [p for p in pfs if p in jw] or ([n.get("page_file")] if n.get("page_file") in jw else [])
    txt = []
    for k in ("body", "title", "caption", "number"):
        if isinstance(n.get(k), str):
            txt.append(n[k])
    for key in ("items", "parts", "options", "sub_parts"):
        for it in n.get(key) or []:
            if isinstance(it, dict):
                for kk in ("body", "text", "label", "title"):
                    if isinstance(it.get(kk), str):
                        txt.append(it[kk])
                for sub in it.get("parts") or []:
                    if isinstance(sub, dict):
                        txt.append(sub.get("body") or sub.get("text") or "")
            elif isinstance(it, str):
                txt.append(it)
    for r in ((n.get("table_grid") or {}).get("cells") or []):
        txt.extend(str(c) for c in r if c)
    for sl in n.get("side_labels") or []:
        txt.append(sl.get("text") or "")
    for pf in pfs:
        jw[pf].update(words(" ".join(txt)))
        jsq[pf] = jsq.get(pf, "") + "|" + sq(" ".join(txt))
    if n.get("kind") == "figure" and n.get("image_bbox"):      # what the HTML overlays
        # the CDN link once published, the local crop (`image_local`, figures/...) before: the
        # print renderer overlays whichever the node holds
        for u in ([n.get("image_drawn") or n.get("image") or n.get("image_local")]
                  + [q.get("image") or q.get("image_local") for q in n.get("panels") or []]):
            if u:
                json_pics.add(u)
        if n.get("caption"):
            captions.append((n.get("page_file"), n["caption"]))
        if n.get("kind") == "figure" and n.get("image_bbox") and n.get("page_file") in fig_boxes:
            fig_boxes[n["page_file"]].append(n["image_bbox"])
# running heads and page furniture text count as print, not content
for p in doc["pages"]:
    for f in p.get("furniture") or []:
        if f.get("text") and p["page_file"] in jw:
            jw[p["page_file"]].update(words(f["text"]))
# the opener's contents rail (`pages[].contents_rail`: "15.4 <title>" entries) is JSON text the
# print shows; its words only clear printed words, they are not demanded of the print
rail = {pf: Counter() for pf in order}
for p in doc["pages"]:
    for r in p.get("contents_rail") or []:
        if isinstance(r, dict) and p["page_file"] in rail:
            rail[p["page_file"]].update(words(r.get("text") or ""))

# --- HTML: per sheet, its text (with positions) and its pictures
NUM = re.compile(r"\s*(-?[\d.]+)")


def attr(tag, name):
    """Value of attribute `name` in an opening tag, any attribute order (None if absent)."""
    m = re.search(r'\s' + name + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def first_num(v):
    """First number of an SVG coordinate list (`x="1 2 3"` places each glyph; the run starts at 1)."""
    m = NUM.match(v or "")
    try:
        return float(m.group(1)) if m else None
    except ValueError:
        return None


def svg_texts(sh):
    """(x, y, inner markup) for every <text> element of a sheet, whatever its attribute order:
    `<text x= y= …>`, `<text lang="hi" x= y= …>`, and runs whose words sit in <tspan> children
    (the Hindi overlay writes one transparent tspan per word). A text with no x/y of its own takes
    them from its first tspan."""
    for tm in re.finditer(r'<text\b([^>]*)>(.*?)</text>', sh, re.S):
        head, body = tm.group(1), tm.group(2)
        x, y = first_num(attr(head, "x")), first_num(attr(head, "y"))
        if x is None or y is None:
            ts = re.search(r'<tspan\b([^>]*)>', body)
            if ts:
                x = x if x is not None else first_num(attr(ts.group(1), "x"))
                y = y if y is not None else first_num(attr(ts.group(1), "y"))
        if x is None or y is None:
            continue
        yield x, y, body


def pic_srcs(sh):
    """src of every picture overlay (<img> whose class list holds `pic`), any attribute order."""
    for im in re.finditer(r'<img\b([^>]*)>', sh):
        cls, src = attr(im.group(1), "class"), attr(im.group(1), "src")
        if src and cls and "pic" in cls.split():
            yield src


sheets = re.split(r'(?=<section class="sheet")', page_html)
hw = {}
html_pics = set()
for sh in sheets:
    m = re.match(r'<section class="sheet" id="x?([^"]+)"', sh)
    if not m:
        continue
    pf = m.group(1)
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', sh)
    W, Hh = (float(vb.group(1)), float(vb.group(2))) if vb else (612.0, 792.0)
    for u in pic_srcs(sh):
        html_pics.add(H.unescape(u))
    c = Counter()
    for tx0, ty0, inner in svg_texts(sh):
        x, y = tx0 / W, ty0 / Hh
        if y < 0.105 or y > 0.935:
            continue                                   # head band, folio, foot band
        if any(b[0] - 0.005 <= x <= b[2] + 0.005 and b[1] - 0.005 <= y <= b[3] + 0.01
               for b in fig_boxes.get(pf, [])):
            continue                                   # a drawing's own labels
        # a tspan is one word of an overlay run: keep its edge a word break
        tx = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</?tspan\b[^>]*>", " ", inner)))
        c.update(words(tx))
        hsq[pf] = hsq.get(pf, "") + sq(tx)
    hw[pf] = c


def near(pf, k=1):
    i = idx.get(pf)
    return [order[j] for j in range(max(0, (i or 0) - k), min(len(order), (i or 0) + k + 1))] if i is not None else [pf]


miss_json, miss_html = Counter(), Counter()
per_page = []
for pf in order:
    h, j = hw.get(pf, Counter()), jw.get(pf, Counter())
    jn = sum((jw.get(q, Counter()) for q in near(pf)), Counter())
    hn = sum((hw.get(q, Counter()) for q in near(pf)), Counter())
    js = "|".join(jsq.get(q, "") for q in near(pf))
    hs = "|".join(hsq.get(q, "") for q in near(pf))
    # a word split by a run change (`S` + `olution`) or fused in a formula is still the same text
    rn = sum((rail.get(q, Counter()) for q in near(pf)), Counter())
    a = {w: c for w, c in h.items() if jn[w] == 0 and rn[w] == 0 and w not in js}
    b = {w: c for w, c in j.items() if hn[w] == 0 and w not in hs}
    miss_json.update(a)
    miss_html.update(b)
    if a or b:
        per_page.append((pf, a, b))

cap_bad = []
for pf, cap in captions:
    cw = set(words(cap))
    have = sum((hw.get(q, Counter()) for q in near(pf)), Counter())
    lost = [w for w in cw if have[w] == 0]
    # caption words inside the figure box were dropped from the HTML count; check the raw page
    if lost:
        raw = " ".join(re.sub(r"<[^>]+>", " ", s) for s in sheets if re.match(r'<section class="sheet" id="x?' + re.escape(pf or "") + '"', s))
        rw = set(words(H.unescape(raw)))
        lost = [w for w in lost if w not in rw]
    if lost:
        cap_bad.append((pf, cap[:70], lost))

name = os.path.basename(cdir.rstrip("/\\"))[:12]
print(f"{name}: words printed-not-in-JSON {sum(miss_json.values())} ({len(miss_json)} distinct) | "
      f"JSON-not-printed {sum(miss_html.values())} ({len(miss_html)} distinct) | "
      f"pictures: json {len(json_pics)} html {len(html_pics)} json-only {len(json_pics - html_pics)} "
      f"html-only {len(html_pics - json_pics)} | captions not printed {len(cap_bad)}")
if detail:
    print("  printed-not-in-JSON top:", miss_json.most_common(25))
    print("  JSON-not-printed top:", miss_html.most_common(25))
    for pf, a, b in per_page[:40]:
        print(f"   p{pf}  html-only {sorted(a)[:12]}  json-only {sorted(b)[:12]}")
    for u in sorted(json_pics - html_pics)[:10]:
        print("   json-only pic", u[-50:])
    for u in sorted(html_pics - json_pics)[:10]:
        print("   html-only pic", u[-50:])
    for c in cap_bad[:10]:
        print("   caption", c)
