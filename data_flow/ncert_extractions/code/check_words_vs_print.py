"""Per page: words the PDF prints that chapter.json lacks (missing) and words it has that the
page does not print (extra). Counts, case-folded, scripts folded to digits, Symbol decoded.
usage: python code/check_words_vs_print.py <chapter_dir>   (run from data_flow/ncert_extractions)"""
import collections, json, os, re, sys
sys.path.insert(0, 'code')
import lib  # noqa: F401,E402 -- Hindi books: Walkman-Chanakya text layers read as Unicode
import render_print as R

cdir = sys.argv[1]
doc = json.load(open(os.path.join(cdir, 'chapter.json'), encoding='utf-8'))
pdf = R.open_pdf(doc)
R._set_book(doc)                  # faux-bold copies and display faces (CHE12)
FOLD = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉⁻₋⁺", "01234567890123456789--+")


def toks(t):
    t = (t or "").translate(FOLD).lower()
    # Devanagari words (Hindi books, U+0900-0963 / U+0971-097F; never in a Latin chapter)
    return re.findall(r"[a-z]+|[\u0900-\u0963\u0971-\u097F]+|\d+", t)


def latex_words(tex):
    from lib.latex_plain import latex_plain_runs
    return "".join(a for a, _ in latex_plain_runs(tex, tables=True))


have = collections.defaultdict(collections.Counter)


def add(pf, text):
    have[pf].update(toks(text))


def node_pages(n):
    return [b.get('page_file') for b in (n.get('boxes') or []) if b.get('page_file')] or [n.get('page_file')]


def walk(n):
    if isinstance(n, dict):
        if 'kind' in n:
            pfs = node_pages(n)
            texts = []
            if n.get('latex'):
                texts.append(latex_words(n['latex']))
            elif not n.get('table_grid'):
                texts.append(n.get('body') or '')
            for k in ('title', 'caption', 'number'):
                if n.get(k) and not (k == 'number' and n.get('kind') == 'section' and False):
                    texts.append(str(n[k]))
            g = n.get('table_grid') or {}
            for row in g.get('cells') or []:
                texts += [c for c in row if isinstance(c, str)]
            for it in n.get('items') or []:
                pass                       # list body already holds the items
            for sp in n.get('parts') or []:
                (have[sp['page_file']] if sp.get('page_file') else None)
            whole = " ".join(texts)
            rngs = n.get('char_ranges') or []
            if len(pfs) > 1 and len(rngs) == len(pfs) and not n.get('latex'):
                body = n.get('body') or ''
                for r, pf in zip(rngs, pfs):
                    add(pf, body[r['from']:r['to']])
                rest = " ".join(texts[1:])
                add(pfs[0], rest)
            else:
                add(pfs[0], whole)
            for sp in n.get('parts') or []:
                add(sp.get('page_file') or pfs[0], sp.get('body'))
            for q in n.get('panels') or []:
                pass
        for k, v in n.items():
            if k not in ('boxes', 'items', 'parts'):
                walk(v)
    elif isinstance(n, list):
        for v in n:
            walk(v)


walk(doc['tree'])
for p in doc['pages']:                  # running head / folio / imprint live on the page record
    pf = p['page_file']
    for k in ('header', 'footer'):
        add(pf, p.get(k))
    if p.get('printed') is not None:
        add(pf, str(p['printed']))

tot_m = tot_x = 0
for p in doc['pages']:
    pf = p['page_file']
    page = pdf[R.page_index(p)]
    printed = collections.Counter()
    trim = page.trimbox if page.trimbox.width > 50 else page.rect
    figs = []
    def fwalk(n):
        if isinstance(n, dict):
            if n.get('kind') == 'figure' and n.get('image_bbox') and n.get('page_file') == pf:
                b = n['image_bbox']; figs.append((b[0]*page.rect.width, b[1]*page.rect.height, b[2]*page.rect.width, b[3]*page.rect.height))
            for v in n.values(): fwalk(v)
        elif isinstance(n, list):
            for v in n: fwalk(v)
    fwalk(doc['tree'])
    glyphs = []
    for f, s, c, o, d, ch, *shadow in R._runs(page):
        if shadow and shadow[0]:
            continue                      # a faux-bold copy (lib/shadow_text)
        for g, x, y, bb in ch:
            if not (trim.x0 <= x <= trim.x1 and trim.y0 <= y <= trim.y1):
                continue
            if any(a <= x <= cc and b <= y <= dd for a, b, cc, dd in figs):
                continue
            glyphs.append((y, x, bb[2], s, g))
    glyphs.sort()
    lines = []
    for gl in glyphs:
        if lines and abs(gl[0] - lines[-1][0]) < 0.45 * gl[3]:
            lines[-1][1].append(gl)
        else:
            lines.append((gl[0], [gl]))
    for _, gs in lines:
        gs.sort(key=lambda q: q[1])
        txt, prev, psz = "", None, 0
        for y, x, x1, sz, g in gs:
            if prev is not None and (x - prev > 0.12 * sz or abs(sz - psz) > 0.5):
                txt += " "
            txt += g
            prev, psz = x1, sz
        if gs and gs[0][0] > page.rect.height - 30:
            continue                          # the printer's slug line under the trim
        printed.update(toks(txt))
    # figure labels are inside pictures; count words that only occur inside figure node boxes
    missing = printed - have[pf]
    extra = have[pf] - printed
    tot_m += sum(missing.values()); tot_x += sum(extra.values())
    if missing or extra:
        print(f"p{pf}  missing {sum(missing.values())}: {' '.join(f'{w}x{n}' if n > 1 else w for w, n in missing.most_common(30))}")
        if extra:
            print(f"      extra   {sum(extra.values())}: {' '.join(f'{w}x{n}' if n > 1 else w for w, n in extra.most_common(30))}")
print('TOTAL missing', tot_m, 'extra', tot_x)
