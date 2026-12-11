#!/usr/bin/env python3
"""Draw every passing FIGC card again with the current figc_bridge (no checks re-run).

    python code/redraw_figc.py <worker k> <workers n> [CID ...]

User, 2026-11-19: "the smiles generated looks different from the original book figures, we need
the exact same ... as they are in the ncert, do it for all the figures". figc_bridge now draws a
structure on the book's own geometry and lettering whenever its checked SMILES lies on the printed
structure atom for atom (layout "book"), else the posed RDKit drawing (layout "print_fit"). The
cards' SMILES were checked already and are not touched: only the drawings and the status file's
`cards` change. A status carrying `drawn_rev` == REV is done (a rerun resumes).
Then `code/attach_structures.py <CID>` puts the new drawings on the chapter.
"""

import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import chapter_steps as cs  # noqa: E402

#: book-2026-11-19: first book drawings (letters re-typed from the reading -- garbled where NCERT
#: prints a name in outlines); book2: the letters drawn as the book's own outlines
REV = "copy-2026-11-20"   # every structure card: the book's own figure copied as vectors
FIRST = "book-2026-11-19"


def main(k, n, cids):
    rc, sp = cs.rc, cs.sp
    drawn_dir = rc.pp("steps", "FIGC", "drawn")
    items = []
    for path in sorted(glob.glob(rc.pp("steps", "FIGC", "status", "*.json"))):
        item = os.path.basename(path)[:-5]
        if cids and not any(item.startswith(c + "-") for c in cids):
            continue
        items.append(item)
    done = drawn = book = 0
    for i, item in enumerate(items):
        if i % n != k:
            continue
        st = rc.read_item_status("FIGC", item)
        if not st or st.get("status") != "pass" or st.get("drawn_rev") == REV:
            continue
        if all(c.get("status") == "not_a_structure" for c in st.get("cards") or []):
            continue
        run = st.get("run") or "runA"
        inp = rc.pp("steps", "FIGC", "work", f"{item}.runA.input.json")
        if run != "runA" and os.path.exists(rc.pp("steps", "FIGC", "work", f"{item}.{run}.input.json")):
            inp = rc.pp("steps", "FIGC", "work", f"{item}.{run}.input.json")
        out = sp._out_path("FIGC", item, run)
        try:
            res = cs._figc_bridge("draw", inp, out, drawn_dir)
        except Exception as exc:                                           # noqa: BLE001
            print(f"{item}: draw failed ({exc}); drawing kept", flush=True)
            continue
        if not res.get("ok"):
            print(f"{item}: {res.get('msg')}; drawing kept", flush=True)
            continue
        cards = [dict(c, svg=sp._relpath(c["svg"]) if c.get("svg") else None,
                      species_svgs=[sp._relpath(p) if p else None for p in c.get("species_svgs") or []])
                 for c in res.get("cards") or []]
        extra = {key: v for key, v in st.items() if key not in ("status", "prompt_version", "cards")}
        extra.update(cards=cards, drawn_rev=REV)
        rc.write_item_status("FIGC", item, "pass", st.get("prompt_version") or rc.get_prompt_version("FIGC"),
                             extra=extra)
        done += 1
        drawn += sum(1 for c in cards if c.get("status") == "drawn")
        book += sum(1 for c in cards if c.get("layout") == "book")
        print(f"{item}: {[c.get('layout') for c in cards]}", flush=True)
    print(f"DONE worker {k}/{n}: {done} redrawn, {book} of {drawn} drawings on the book's geometry", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
