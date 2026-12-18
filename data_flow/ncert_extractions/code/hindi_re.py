"""`re`, for a pipeline whose rules were written for the English books.

    import hindi_re as re

On an English chapter this IS `re`: every call goes to the standard module with the pattern
untouched, so no English output can change. When the process is working on a Hindi-medium book
(an id ending in H, `PHY12LH-ch13`, anywhere on its command line, or NCERT_MEDIUM=hindi) each
pattern is widened before it is compiled:

  * a letter class takes Devanagari too: `[A-Za-z]{3,}` finds words, `[^a-z0-9]` keeps them
    (without this every title and label folded to the empty string, and all of them were equal);
  * `\\w` takes the vowel signs, which Python does not count as letters (`की` was the word `क`);
  * the book's own words stand beside the English ones: `Fig.` चित्र, `Example` उदाहरण, ...;
  * a sentence may end on a danda.

Left alone: LaTeX commands (`\\\\[A-Za-z]+`), and a single `[a-z]` -- a panel label `(a)`, an
element's second letter, "starts in lower case" -- which are Latin in the Hindi book as well.
"""

import os
import re as _re
import sys

DEV = r"ऀ-ॣॱ-ॿ"


def _hindi_process():
    if (os.environ.get("NCERT_MEDIUM") or "").lower() == "hindi":
        return True
    argv = " ".join(getattr(sys, "orig_argv", sys.argv))
    return bool(_re.search(r"\b[A-Z]{3}\d{2}[LO]H\b", argv))


ACTIVE = _hindi_process()

# The English word in a pattern -> what the Hindi book prints in its place (Class 12 Physics).
WORDS = [
    (r"Points to [Pp]onder", "विचारणीय विषय"), (r"Points to Ponder", "विचारणीय विषय"),
    (r"Additional [Ee]xercises", "अतिरिक्त अभ्यास"),
    (r"Appendices", "परिशिष्ट"), (r"Appendix", "परिशिष्ट"),
    (r"FIGURE", "चित्र"), (r"Figure", "चित्र"), (r"Fig\.?", "चित्र"), (r"Fig\.", "चित्र"),
    (r"TABLE", "सारणी"), (r"Table", "सारणी"),
    (r"Example", "उदाहरण"), (r"Answer", "हल"), (r"Solution", "हल"),
    (r"Summary", "सारांश"), (r"EXERCISES", "अभ्यास"), (r"Exercises", "अभ्यास"),
    (r"CHAPTER", "अध्याय"), (r"Chapter", "अध्याय"), (r"chapter", "अध्याय"),
    (r"Unit", "एकक"), (r"unit", "एकक"),
]
_WORD = _re.compile("|".join(f"(?P<w{i}>{_re.escape(w)})" for i, (w, _h) in enumerate(WORDS)))


def widen(p):
    """One English pattern, reading Hindi as well."""
    out, i, n = [], 0, len(p)
    while i < n:
        c = p[i]
        if c == "\\" and i + 1 < n:
            if p[i + 1] == "w":
                out.append(f"[\\w{DEV}]")
            elif p[i + 1] == "W":
                out.append(f"[^\\w{DEV}]")
            else:
                out.append(p[i:i + 2])
            i += 2
            continue
        if c == "[":
            j = i + 1
            if p[j:j + 1] == "^":
                j += 1
            if p[j:j + 1] == "]":
                j += 1
            while j < n and p[j] != "]":
                j += 2 if p[j] == "\\" else 1
            body, after = p[i + 1:j], p[j + 1:]
            neg = body.startswith("^")
            # (a LaTeX command's name: `\\[a-z]+`, the backslash itself escaped)
            command = len(out) and out[-1] == "\\\\"
            add = ""
            if "\\w" in body:
                add += DEV
            elif not command and "\\u09" not in body and "ऀ" not in body:
                lower, upper = "a-z" in body, "A-Z" in body
                many = after[:1] in ("+", "*") or bool(_re.match(r"\{\d", after))
                if (lower and upper) or (lower and (neg or many)):
                    add += DEV
                elif (upper and not neg and not many and body != "A-Z0-9"
                      and not after.startswith(("[a-z]", "{"))):
                    add += DEV                     # "a new sentence opens here"
            if "." in body and ("?" in body or "!" in body):
                add += "।"
            tail = "-" if add and body.endswith("-") and not body.endswith("\\-") else ""
            out.append("[" + (body[:-1] if tail else body) + add + tail + "]")
            i = j + 1
            continue
        if p.startswith(("(?P<", "(?P="), i):          # a group's NAME is not a word
            j = p.index(">" if p[i + 3] == "<" else ")", i) + 1
            out.append(p[i:j])
            i = j
            continue
        m = _WORD.match(p, i)
        if m and (p[i - 1:i].isalpha() and p[max(0, i - 2):i - 1] != "\\"
                  or _re.match(r"[A-Za-z_]", p[m.end():])):
            m = None                                   # (part of a longer name: `chapter_num`)
        if m:
            k = int(m.lastgroup[1:])
            word, hindi = WORDS[k]
            rest = p[m.end():]
            # `Fig\.` inside a pattern that goes on `\.?`
            if rest.startswith("\\b"):             # a vowel sign closes no `\b`
                out.append(f"(?:{word}\\b|{hindi}(?![{DEV}]))")
                i = m.end() + 2
            else:
                out.append(f"(?:{word}|{hindi})")
                i = m.end()
            continue
        out.append(c)
        i += 1
    return "".join(out)


_CACHE = {}


def _p(pattern):
    if not ACTIVE or not isinstance(pattern, str):
        return pattern
    if pattern not in _CACHE:
        w = widen(pattern)
        try:
            _re.compile(w)
        except _re.error as exc:
            raise ValueError(f"hindi_re cannot widen {pattern!r} -> {w!r}: {exc}") from exc
        _CACHE[pattern] = w
    return _CACHE[pattern]


def compile(pattern, flags=0):                     # noqa: A001
    return _re.compile(_p(pattern), flags)


def match(pattern, string, flags=0):
    return _re.match(_p(pattern), string, flags)


def fullmatch(pattern, string, flags=0):
    return _re.fullmatch(_p(pattern), string, flags)


def search(pattern, string, flags=0):
    return _re.search(_p(pattern), string, flags)


def findall(pattern, string, flags=0):
    return _re.findall(_p(pattern), string, flags)


def finditer(pattern, string, flags=0):
    return _re.finditer(_p(pattern), string, flags)


def split(pattern, string, maxsplit=0, flags=0):
    return _re.split(_p(pattern), string, maxsplit=maxsplit, flags=flags)


def sub(pattern, repl, string, count=0, flags=0):
    return _re.sub(_p(pattern), repl, string, count=count, flags=flags)


def subn(pattern, repl, string, count=0, flags=0):
    return _re.subn(_p(pattern), repl, string, count=count, flags=flags)


def __getattr__(name):
    return getattr(_re, name)


def alpha(s):
    """`s.isalpha()`, counting Devanagari vowel signs as the letters they are part of."""
    return s.isalpha() or (ACTIVE and bool(s) and all(
        c.isalpha() or "ऀ" <= c <= "ॣ" for c in s))


def alnum(s):
    """`s.isalnum()`, the same way."""
    return s.isalnum() or (ACTIVE and bool(s) and all(
        c.isalnum() or "ऀ" <= c <= "ॣ" for c in s))


if ACTIVE:                                         # the Hindi PDFs' layer, read as Unicode
    import legacy_hindi                            # noqa: F401,E402
