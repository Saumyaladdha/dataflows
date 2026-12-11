"""LaTeX command names left as words in chapter.md / chapter.json text: python latex_scan.py [chNN ...]"""
import collections, glob, json, re, sys

NAMES = ("ominus oplus odot otimes bigcirc triangle rparen lparen multicolumn multirow chemfig "
         "mathrm mathbf frac dfrac cdot hline cline overset underset stackrel substack xrightarrow "
         "rightleftharpoons longrightarrow displaystyle textbf textit operatorname boxed phantom "
         "hspace vspace pmatrix bmatrix ldots cdots quad qquad circ diagup diagdown curvearrowright "
         "ddot uparrow downarrow leftrightarrow longleftrightarrow").split()
ALT = "|".join(sorted(NAMES, key=len, reverse=True))
WHOLE = re.compile(r"(?<![A-Za-z])(" + ALT + r")(?![a-z])")
FUSED = re.compile(r"(?<=[A-Za-z0-9])(ominus|oplus|bigcirc|rparen|lparen|multicolumn|chemfig|"
                   r"overset|underset|frac|mathrm)(?![a-z])")
# English words that collide with a name
OK_WORDS = {"circ", "triangle", "quad", "end"}


def walk(ns):
    for n in ns:
        yield n
        yield from walk(n.get("children") or [])


chs = sys.argv[1:] or ["*"]
for cdir in sorted(g for c in chs for g in glob.glob(f"data/new_ncert/class_11/chemistry/ch{c}_*")):
    md = re.sub(r"\((https?://|figures/)[^)]*\)", "", open(cdir + "/chapter.md", encoding="utf-8").read())
    c = collections.Counter()
    ex = {}
    for m in list(WHOLE.finditer(md)) + list(FUSED.finditer(md)):
        w = m.group(1)
        ctx = md[max(0, m.start() - 25):m.end() + 15].replace("\n", " ")
        # `triangle`/`circ` as plain English in prose
        if w in OK_WORDS and re.search(r"\b(a|the|of|in)\s+" + w, ctx, re.I):
            continue
        c[w] += 1
        ex.setdefault(w, ctx)
    print(cdir.split("chemistry")[1][1:5], dict(c))
    for w, ctx in list(ex.items())[:8]:
        print("     ", w, "|", ctx)
