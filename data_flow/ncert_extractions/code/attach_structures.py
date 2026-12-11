#!/usr/bin/env python3
"""Put the checked SMILES cards (step FIGC) on an already-published chapter, then publish it.

    python code/attach_structures.py CHE11L-ch08

A fresh build attaches the cards itself (build_chapter_json.write_chapter ->
attach_structure_cards). A chapter that is already published needs no rebuild for them: its
chapter.json gets each passing card on its figure node (the crop named through _cdn_map.json, its
`image_local` being gone), and cdn_publish then uploads the drawings and re-renders chapter.md,
chapter-exact.html and the rows from that JSON -- the same path every publish takes.
Run it under the build lock (buildlock.py): it rewrites the chapter's deliverables.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_chapter_json as bcj  # noqa: E402
import cdn_publish  # noqa: E402


def main(cid):
    cdir = cdn_publish.chapter_dir(cid)
    jpath = os.path.join(cdir, "chapter.json")
    with open(jpath, encoding="utf-8") as fh:
        doc = json.load(fh)
    mpath = os.path.join(cdir, "figures", cdn_publish.MAP_NAME)
    url_to_local = {}
    if os.path.exists(mpath):
        with open(mpath, encoding="utf-8") as fh:
            url_to_local = {v.get("url"): f"figures/{k}" for k, v in json.load(fh).items()}
    n = bcj.attach_structure_cards(doc, cdir, cid, local_of=lambda node: url_to_local.get(node.get("image")))
    doc.setdefault("text_join", {})["structure_cards"] = n
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
    _cdir, stats = cdn_publish.publish(cid)
    print(f"{cid}: {n} structure card(s) attached; cdn {stats['uploaded']} uploaded, "
          f"{stats['reused']} re-linked, {len(stats['failed'])} failed {stats['failed'][:3]}")
    return 0 if not stats["failed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
