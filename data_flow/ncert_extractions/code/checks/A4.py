"""Step-specific check for A4 (spec Section 9/A4 'Checks'): every passage covered by >= 1
subtopic; names unique; 4-15 subtopics (SOFT -- outside the range flags only, doesn't fail this
check); run A/run B match rate >= 70% (SOFT, and a cross-run comparison besides -- computed by
step_plugins.A4Plugin.check() across both runs, not here).

Convention: def check(data, context) -> (bool, str); see scripts/checks/S0.py's docstring. This
file checks ONE run's output in isolation (the per-run hard requirements); the soft count check is
folded into the return message as a "note:" even when the check otherwise passes, so the caller
can see it without the whole run being treated as failed (spec: "soft: outside -> flag only").

context["input_data"] may include `all_passage_ids` (every passage id the chapter actually has) --
when absent (no real upstream passage data yet), the coverage check is skipped rather than failed,
since there is nothing to compare "covered" against.
HINDI (input `language: "hi"`, written only for an H book by structure_inputs.write_a4): names
must be Hindi in the book's own words, so a name with no Devanagari, or with a Latin-script word
the chapter never prints (`_latin_words`), fails; `from_heading` must be a heading of the input;
and every passage of the input must be covered by a known passage id (the `tree` input lists
`passages`, not `all_passage_ids`, so the coverage rule above never ran on it). English inputs
have no `language` key and are checked exactly as before.
"""

import re

_DEVA_LETTER = re.compile("[ऄ-हक़-ॡॲ-ॿ]")
_LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def _hindi(subtopics, input_data):
    segs = []
    ids = [p.get("id") for p in input_data.get("passages") or []]
    covered = {pid for s in subtopics for pid in s.get("passages") or []}
    if set(ids) - covered:
        segs.append("A4_SUBTOPICS_DRAFT: passage(s) not covered by any subtopic: "
                    f"{sorted(set(ids) - covered)}")
    if covered - set(ids):
        segs.append(f"A4_SUBTOPICS_DRAFT: passage id(s) not in the input: {sorted(covered - set(ids))}")
    latin = set(input_data.get("_latin_words") or [])
    heads = input_data.get("headings") or []
    allowed_from = {h.get("number") for h in heads if h.get("number")} | \
        {(h.get("text") or "").strip() for h in heads if h.get("text")}
    for s in subtopics:
        name = (s.get("name") or "").strip()
        if not _DEVA_LETTER.search(name):
            segs.append(f"A4_SUBTOPICS_DRAFT: subtopic {s.get('n')} name {name!r} is not in Hindi "
                        "(Devanagari); write it in the book's printed Hindi words")
            continue
        foreign = sorted({w for w in _LATIN_WORD.findall(name) if w.lower() not in latin})
        if foreign:
            segs.append(f"A4_SUBTOPICS_DRAFT: subtopic {s.get('n')} name {name!r} has Latin-script "
                        f"word(s) {foreign} the chapter does not print; use the printed Hindi words")
        fh = s.get("from_heading")
        if fh and str(fh).strip() not in allowed_from:
            segs.append(f"A4_SUBTOPICS_DRAFT: subtopic {s.get('n')} from_heading {fh!r} is not a "
                        "heading number (or unnumbered heading text) of the input")
    return segs


def check(data, context):
    if not isinstance(data, dict):
        return False, "A4 output is not an object"
    if "error" in data:
        return False, f"agent reported error: {data['error']}"

    subtopics = data.get("subtopics") or []
    segments = []
    notes = []

    names = [s.get("name") for s in subtopics]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        segments.append(f"A4_SUBTOPICS_DRAFT: duplicate subtopic name(s): {dupes}")

    input_data = context.get("input_data") or {}
    all_passage_ids = input_data.get("all_passage_ids")
    if all_passage_ids:
        covered = set()
        for s in subtopics:
            covered.update(s.get("passages") or [])
        uncovered = set(all_passage_ids) - covered
        if uncovered:
            segments.append(f"A4_SUBTOPICS_DRAFT: passage(s) not covered by any subtopic: {sorted(uncovered)}")

    if input_data.get("language") == "hi":
        segments += _hindi(subtopics, input_data)

    n = len(subtopics)
    if not (4 <= n <= 15):
        notes.append(f"note: {n} subtopics is outside the usual 4-15 range (soft check only)")

    if segments:
        return False, "; ".join(segments)
    return True, "; ".join(notes) if notes else "ok"
