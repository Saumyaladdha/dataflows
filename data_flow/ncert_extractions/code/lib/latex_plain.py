"""A physics display's LaTeX as readable text runs: the plain form a reader of the JSON sees.

`latex_to_runs` (join_agent_special) gives up on a fraction or a root -- right for biology,
where the element then keeps the text layer's line -- and a physics display is nearly always a
fraction, so PHY12L ch01's equations reached chapter.json as `F = 1/4 π \\varepsilon_0
\\fracq_1 q_2r_21^2 \\hatr_21`. This writes `F = 1/(4πε0) (q1 q2)/r21^2 r̂21`, with the
scripts as `sub`/`sup` runs, which the Markdown and the rows carry as <sub>/<sup>. The node
keeps the LaTeX itself; this is only its text.
"""

import re

_SYMBOLS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ",
    "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "chi": "χ", "psi": "ψ",
    "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "geq": "≥", "ge": "≥",
    "leq": "≤", "le": "≤", "gg": "≫", "ll": "≪", "approx": "≈", "cong": "≅", "simeq": "≃",
    "sim": "~", "neq": "≠", "ne": "≠", "equiv": "≡", "propto": "∝", "infty": "∞",
    "sum": "Σ", "int": "∫", "oint": "∮", "partial": "∂", "nabla": "∇", "to": "→",
    "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "angle": "∠", "perp": "⊥",
    "parallel": "∥", "circ": "°", "degree": "°", "prime": "′", "ldots": "…", "dots": "…",
    "cdots": "⋯", "AA": "Å", "%": "%", "{": "{", "}": "}", "|": "‖", "langle": "⟨",
    "rangle": "⟩", "hbar": "ħ", "ell": "ℓ",
}
# arrows CHE11L-ch09 printed by name (`; downarrow ;`, `C6H6 longleftrightarrow C6H6`) --
# Chemistry only (`tables=True`), so Physics keeps its approved text
_CHEM_SYMBOLS = {"downarrow": "↓", "uparrow": "↑", "leftrightarrow": "↔",
                 "longleftrightarrow": "⟷", "Longrightarrow": "⟹", "Leftarrow": "⇐",
                 "Leftrightarrow": "⇔", "updownarrow": "↕",
                 # ch08's electron-shift arrows printed `(curvearrowright)`
                 "curvearrowright": "↷", "curvearrowleft": "↶",
                 # JSON-vs-print check, 2026-11-10: names printed as words in ch04-ch09 --
                 # `ΔfHominus` (92 times in ch05), `C (oplus)`, `1rparen HF`, the heat sign over an
                 # arrow `(Soda lime / triangle)`, the benzene ring `bigcirc + CH3Cl`
                 "ominus": "⊖", "oplus": "⊕", "odot": "⊙", "otimes": "⊗",
                 "rparen": ")", "lparen": "(", "triangle": "Δ", "bigcirc": "⌬",
                 "bullet": "•", "ast": "*", "star": "*", "dagger": "†",
                 # cell notation (user 2026-11-17): `Pt(s) \mid H2(g) \mid H+ \parallel Cu2+`
                 # printed `Pt(s) mid H2(g) mid H+ ∥ Cu2+`; the book sets one and two bars
                 "mid": "|", "parallel": "||"}
# ch08's lone pairs `\ddot{Y}` printed `ddotY`: two dots over the letter, as the book sets them
_CHEM_ACCENTS = {"ddot": "̈"}
# Chemistry (`tables=True`): a drawn structure's slanting bond strokes are drawing, not text
# (`H H ; diagdown diagup ; C = C`, CHE11L-ch09 p022)
_BOND_STROKES = {"diagup", "diagdown"}
_SPACES = {"quad": " ", "qquad": "  ", ",": " ", ";": " ", ":": " ", "!": "", " ": " "}
_ACCENTS = {"hat": "̂", "vec": "⃗", "bar": "̅", "overline": "̅",
            "dot": "̇", "tilde": "̃"}
_TEXTLIKE = {"text", "mathrm", "mathbf", "mathit", "textit", "textbf", "boldsymbol",
             "operatorname", "mathsf", "textrm", "bm", "mbox"}
_DROP = {"left", "right", "big", "Big", "bigg", "Bigg", "displaystyle", "textstyle",
         "limits", "nolimits"}
# An array's rules are drawn, not words (`\hline 31.122`, CHE11L-ch01 p013). Dropped, with the
# array's column spec, only with `tables=True` (Chemistry): Physics keeps its approved text.
_RULES = {"hline", "cline", "toprule", "midrule", "bottomrule"}


def latex_plain_runs(tex, tables=False):
    """[(text, script)] for `tex`, script None / "sub" / "sup"; consecutive equal merged."""
    out = []

    def emit(t, script):
        if not t:
            return
        if out and out[-1][1] == script:
            out[-1] = (out[-1][0] + t, script)
        else:
            out.append((t, script))

    def group(s, j):
        while j < len(s) and s[j] == " ":
            j += 1
        if j < len(s) and s[j] == "{":
            depth, k = 0, j
            while k < len(s):
                depth += {"{": 1, "}": -1}.get(s[k], 0)
                if depth == 0:
                    return s[j + 1:k], k + 1
                k += 1
            return s[j + 1:], len(s)
        if j < len(s) and s[j] == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", s[j:])
            return m.group(0), j + len(m.group(0))
        return s[j:j + 1], j + 1

    def flat(s):
        """The text of `s` with scripts kept inline (for a script's own content)."""
        return "".join(t for t, _ in _walk(s, None, []))

    def wrap(t):
        t = t.strip()
        return t if re.fullmatch(r"[\w.′]+|\|[^|]*\||\([^()]*\)", t) else f"({t})"

    def _walk(s, script, acc):
        i = 0
        while i < len(s):
            c = s[i]
            if c in "_^":
                g, i = group(s, i + 1)
                acc.append((flat(g), "sub" if c == "_" else "sup") if script is None
                           else (flat(g), script))
                continue
            if c == "{" or c == "}":
                i += 1
                continue
            if c == "&":
                i += 1
                continue
            if c == "~":
                acc.append((" ", script))
                i += 1
                continue
            if c == "\\":
                m = re.match(r"\\([A-Za-z]+|.)", s[i:], re.S)
                if not m:                       # a lone trailing backslash prints nothing
                    i += 1
                    continue
                name = m.group(1)
                i += len(m.group(0))
                if name == "\\":
                    acc.append(("; ", script))
                    # a row break's spacing `\\[4pt]` is layout: it printed `; [4pt] 1 mol H2O`
                    # in CHE11L-ch01 p022's JSON body (Chemistry, `tables=True`)
                    sp = re.match(r"\s*\[[^\]]*\]", s[i:]) if tables else None
                    if sp:
                        i += len(sp.group(0))
                # REACTION ARROWS (Chemistry, `tables=True`): `\rightleftharpoons` printed as
                # its name, `\xrightleftharpoons[cool]{heat}` as `xrightleftharpoons[cool]heat`
                # (CHE11L-ch01 p005, p022). The arrow, its label above, then the one below.
                elif tables and name in ("rightleftharpoons", "leftrightharpoons",
                                         "rightleftarrows", "longrightarrow", "longleftarrow"):
                    acc.append(({"rightleftharpoons": "⇌", "leftrightharpoons": "⇋",
                                 "rightleftarrows": "⇄", "longrightarrow": "→",
                                 "longleftarrow": "←"}[name], script))
                elif tables and name in ("xrightleftharpoons", "xrightarrow", "xleftarrow",
                                         "xleftrightarrow"):
                    below = ""
                    if s[i:i + 1] == "[":
                        j = s.find("]", i)
                        below, i = (s[i + 1:j], j + 1) if j > 0 else ("", i)
                    above, i = group(s, i)
                    arrow = {"xrightleftharpoons": "⇌", "xrightarrow": "→",
                             "xleftarrow": "←", "xleftrightarrow": "↔"}[name]
                    labels = [flat(x).strip() for x in (above, below) if flat(x).strip()]
                    acc.append((arrow + (" (" + " / ".join(labels) + ")" if labels else ""),
                                script))
                # STACKED LABELS (Chemistry): `\underset{1,2-Dichloropropane}{CH3-CH-CH2}` printed
                # `underset1,2-DichloropropaneCH3...` (CHE11L-ch09 p017), `\overset{\Delta}{\to}`
                # `oversetΔ→`. The base, then its label in brackets -- as the arrows' labels are.
                elif tables and name in ("underset", "overset", "stackrel"):
                    label, i = group(s, i)
                    base, i = group(s, i)
                    # a branch drawn under its bond line, `\underset{\substack{|\\ Br}}{C}`
                    # (CHE11L-ch09 p017), printed `C (| Br)`: the bond is drawing, so `C (Br)`;
                    # a double bond `||` to `O` is `C (=O)`.
                    bond = re.match(r"\s*\\substack\{\s*(\|\||\\\||‖|\||\\vert)\s*\\\\\s*", label)
                    if bond:
                        dbl = bond.group(1) in ("||", "\\|", "‖")
                        label = ("\\substack{" + ("=" if dbl else "")
                                 + label[bond.end():])
                    # a bond line drawn to a branch (`\underset{CH_3}{|}` under `CH`, ch09's
                    # alkanes) is drawing, not text: the branch alone, so `CH (CH3)` -- not
                    # `CH (| (CH3))`
                    if flat(base).strip() in ("|", "‖", "\\vert", "\\|", "\\Vert"):
                        _walk(label, script, acc)
                        continue
                    if re.fullmatch(r"\s*(\\vert|\||‖)\s*", flat(label) or ""):
                        _walk(base, script, acc)
                        continue
                    _walk(base, script, acc)
                    if flat(label).strip():
                        acc.append((" (", script))
                        k0 = len(acc)
                        _walk(label, script, acc)
                        # no space inside the brackets (`\ C_2H_5` left `( C2H5)`)
                        while k0 < len(acc) and not acc[k0][0].strip():
                            acc.pop(k0)
                        if k0 < len(acc):
                            acc[k0] = (acc[k0][0].lstrip(), acc[k0][1])
                        while len(acc) > k0 and not acc[-1][0].strip():
                            acc.pop()
                        if len(acc) > k0:
                            acc[-1] = (acc[-1][0].rstrip(), acc[-1][1])
                        acc.append((")", script))
                # `\underset{\substack{Alkyl\\group}}{R}` printed `substackAlkyl; group`
                # (CHE11L-ch08): the stacked lines are one label, read as words.
                # `\multicolumn{4}{l}{Initial concentration}` printed `multicolumn4lInitial
                # conce...` (ch06 p034): the cell's text only
                elif tables and name in ("multicolumn", "multirow"):
                    _n, i = group(s, i)
                    _spec, i = group(s, i)
                    body, i = group(s, i)
                    _walk(body, script, acc)
                # `\chemfig{*6(=-=-=-)}` printed `chemfig*6(=–=–=–)` (ch08, ch09): a six-ring is
                # the benzene ring the book draws
                elif tables and name == "chemfig":
                    body, i = group(s, i)
                    if re.match(r"\s*\*6\(", body):
                        acc.append(("⌬", script))
                    else:
                        acc.append((re.sub(r"[^A-Za-z0-9]+", "", body) or "", script))
                elif tables and name == "substack":
                    a, i = group(s, i)
                    _walk(re.sub(r"\s*\\\\\s*", " ", a), script, acc)
                elif name in ("frac", "dfrac", "tfrac"):
                    a, i = group(s, i)
                    b, i = group(s, i)
                    for k, part in enumerate((a, b)):
                        if k:
                            acc.append(("/", script))
                        paren = wrap(flat(part)) != flat(part).strip()
                        if paren:
                            acc.append(("(", script))
                        _walk(part, script, acc)
                        if paren:
                            acc.append((")", script))
                elif name == "sqrt":
                    a, i = group(s, i)
                    paren = wrap(flat(a)) != flat(a).strip()
                    acc.append(("√(" if paren else "√", script))
                    _walk(a, script, acc)
                    if paren:
                        acc.append((")", script))
                elif name in _ACCENTS or (tables and name in _CHEM_ACCENTS):
                    a, i = group(s, i)
                    t = flat(a)
                    mark = _ACCENTS.get(name) or _CHEM_ACCENTS[name]
                    acc.append(((t[:1] + mark + t[1:]) if t else "", script))
                elif name in _TEXTLIKE:
                    a, i = group(s, i)
                    _walk(a, script, acc)
                elif name in ("begin", "end"):
                    env, i = group(s, i)
                    # `\begin{array}{lcccl}`: the column spec is layout, not text -- it printed
                    # as `lcccl Hydrogen + Oxygen` (CHE11L-ch01 p015).
                    if (tables and name == "begin" and s[i:i + 1] == "{"
                            and flat(env).strip() in ("array", "tabular")):
                        _spec, i = group(s, i)
                elif name in _DROP or (tables and name in _RULES | _BOND_STROKES):
                    pass
                # a sized space is a space: `\xleftarrow{\hspace{14em}}` printed `hspace14em`
                # (CHE12L-ch08 p025's acidity order). Chemistry only.
                elif tables and name in ("hspace", "vspace", "hphantom", "vphantom", "phantom"):
                    _a, i = group(s, i)
                    acc.append((" ", script))
                elif name in _SPACES:
                    acc.append((_SPACES[name], script))
                elif name in _SYMBOLS:
                    acc.append((_SYMBOLS[name], script))
                elif tables and name in _CHEM_SYMBOLS:
                    acc.append((_CHEM_SYMBOLS[name], script))
                else:
                    acc.append((name, script))
                continue
            acc.append((c, script))
            i += 1
        return acc

    for t, sc in _walk(tex or "", None, []):
        # the book's minus is the en dash (`10–19`, `N C–1`), not the hyphen LaTeX writes
        emit(t.replace("-", "–"), sc)
    # tidy spacing: no run of spaces, none before punctuation
    tidy = []
    for t, sc in out:
        t = re.sub(r" {2,}", " ", t)
        if tables and sc is None:
            # a drawn structure's row of bond lines only (`; | | ;`), or a row its slanting
            # strokes left empty (`; ; `), is drawing: CHE11L-ch09 p010, p022
            t = re.sub(r";[\s|‖]*(?=;)", "", t)
        tidy.append((t, sc))
    if tidy:
        tidy[0] = (tidy[0][0].lstrip(), tidy[0][1])
        tidy[-1] = (tidy[-1][0].rstrip(), tidy[-1][1])
    return [(t, sc) for t, sc in tidy if t]
