#!/usr/bin/env python3
"""passages[] and subtopics[] must address nodes that exist, with text from those nodes.

    python code/fix_structure_refs.py <chapter_dir> [...]          # report dangling references
    python code/fix_structure_refs.py --apply <chapter_dir> [...]  # repair chapter.json

A node removed after the structure join (text_layer_residue on a published chapter, 2026-11-20)
left its id in passages[*].node_ids and subtopics[*].node_ids, and its junk in the passage
`text` (peer review of CHE11O-ch12: 9 deleted ids, 71 dangling references). A full build runs
the residue drop before join_agent_structure, so it is clean; a published chapter is repaired
here: the missing ids leave each passage / subtopic, and every passage's text, kinds, pages and
page_files are recomputed from the members that remain (join_agent_structure._passage_text).
A passage left with no members goes, and so does its id in the subtopics.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _walk(nodes):
    for n in nodes or []:
        yield n
        yield from _walk(n.get("children"))


def dangling(doc):
    ids = {n.get("id") for n in _walk(doc.get("tree"))}
    out = []
    for key in ("passages", "subtopics"):
        for p in doc.get(key) or []:
            out += [(key, p.get("passage_id") or p.get("n"), i) for i in p.get("node_ids") or [] if i not in ids]
    return out


def stale_text(doc):
    """Passages whose text differs from the text of their member nodes."""
    import join_agent_structure as jas
    by_id = {n.get("id"): n for n in _walk(doc.get("tree"))}
    bad = []
    for p in doc.get("passages") or []:
        members = [by_id[i] for i in p.get("node_ids") or [] if i in by_id]
        want = " ".join(jas._passage_text(n) for n in members).strip()
        if want != (p.get("text") or "").strip():
            bad.append(p.get("passage_id"))
    return bad


def cover_continuations(doc):
    """A text node in no passage that carries on the sentence of the node before it (starts in
    lower case, previous node has no full stop at its end) joins that node's passage, right
    after it: a page-turn trim changed its text, so the A3 fingerprint no longer found it
    (CHE11O-ch12 p017 "with 1s orbital of each of the three hydrogen atoms ..."). Returns the
    number of nodes placed."""
    flat = list(_walk(doc.get("tree")))
    of = {}
    for p in doc.get("passages") or []:
        for i in p.get("node_ids") or []:
            of[i] = p
    placed = 0
    for k, n in enumerate(flat):
        body = (n.get("body") or "").lstrip()
        # Devanagari has no case (Hindi books): any Devanagari start may carry on the sentence
        if n.get("id") in of or n.get("kind") not in ("para", "box") or k == 0 or not (
                body[:1].islower() or "\u0900" <= body[:1] <= "\u097F"):
            continue
        prev = flat[k - 1]
        p = of.get(prev.get("id"))
        if not p or (prev.get("body") or "").rstrip().endswith((".", "?", "!", ":", "।", "॥")):
            continue
        ids = p["node_ids"]
        ids.insert(ids.index(prev["id"]) + 1, n["id"])
        of[n["id"]] = p
        n["passage_id"] = p.get("passage_id")
        for key in ("agent_subtopic_n", "agent_subtopic_name"):
            if prev.get(key) is not None:
                n[key] = prev[key]
        for s_ in doc.get("subtopics") or []:
            if prev["id"] in (s_.get("node_ids") or []):
                s_["node_ids"].insert(s_["node_ids"].index(prev["id"]) + 1, n["id"])
        placed += 1
    return placed


def repair(doc):
    import join_agent_structure as jas
    cover_continuations(doc)
    by_id = {n.get("id"): n for n in _walk(doc.get("tree"))}
    kept = []
    for p in doc.get("passages") or []:
        members = [by_id[i] for i in p.get("node_ids") or [] if i in by_id]
        if not members:
            continue
        files = []
        for n in members:
            for f in n.get("page_files") or [n.get("page_file")]:
                if f and f not in files:
                    files.append(f)
        p.update(node_ids=[n["id"] for n in members], kinds=[n.get("kind") for n in members],
                 page_files=files, pages=sorted({x for n in members for x in (n.get("pages") or [])}),
                 text=" ".join(jas._passage_text(n) for n in members).strip())
        kept.append(p)
    doc["passages"] = kept
    pids = {p["passage_id"] for p in kept}
    for s in doc.get("subtopics") or []:
        s["passages"] = [x for x in s.get("passages") or [] if x in pids]
        s["node_ids"] = [i for i in s.get("node_ids") or [] if i in by_id]
    sj = doc.get("structure_join")
    if isinstance(sj, dict):
        sj.update(passages=len(kept), passage_nodes=sum(len(p["node_ids"]) for p in kept),
                  subtopic_links=sum(len(s.get("node_ids") or []) for s in doc.get("subtopics") or []))


def main(argv):
    apply = "--apply" in argv
    for cdir in [a for a in argv if a != "--apply"]:
        path = os.path.join(cdir, "chapter.json")
        doc = json.load(open(path, encoding="utf-8"))
        d, st = dangling(doc), stale_text(doc)
        import copy
        orphans = cover_continuations(copy.deepcopy(doc))
        print(f"{os.path.basename(cdir)[:40]:40s} dangling {len(d):3d}  stale passage text {len(st):3d}"
              f"  orphan continuations {orphans}"
              f"  {sorted({x[2] for x in d})[:6]}")
        if apply and (d or st or orphans):
            repair(doc)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=1, ensure_ascii=False)
            print(f"   repaired: dangling {len(dangling(doc))}, stale {len(stale_text(doc))}")


if __name__ == "__main__":
    main(sys.argv[1:])
