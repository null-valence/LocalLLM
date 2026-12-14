import re

SUPERSCRIPT_MAP = str.maketrans({
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ",
    "f": "ᶠ", "g": "ᵍ", "h": "ʰ", "i": "ⁱ", "j": "ʲ",
    "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "n": "ⁿ", "o": "ᵒ",
    "p": "ᵖ", "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ",
    "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ", "z": "ᶻ",
    "A": "ᴬ", "B": "ᴮ", "D": "ᴰ", "E": "ᴱ", "G": "ᴳ",
    "H": "ᴴ", "I": "ᴵ", "J": "ᴶ", "K": "ᴷ", "L": "ᴸ",
    "M": "ᴹ", "N": "ᴺ", "O": "ᴼ", "P": "ᴾ", "R": "ᴿ",
    "T": "ᵀ", "U": "ᵁ", "V": "ⱽ", "W": "ᵂ",
})

SUBSCRIPT_MAP = str.maketrans({
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
    "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎",
    "a": "ₐ", "e": "ₑ", "h": "ₕ", "i": "ᵢ", "j": "ⱼ",
    "k": "ₖ", "l": "ₗ", "m": "ₘ", "n": "ₙ", "o": "ₒ",
    "p": "ₚ", "r": "ᵣ", "s": "ₛ", "t": "ₜ", "u": "ᵤ",
    "v": "ᵥ", "x": "ₓ",
})

SIMPLE_FRACTIONS = {
    ("1", "2"): "½", ("1", "3"): "⅓", ("2", "3"): "⅔",
    ("1", "4"): "¼", ("3", "4"): "¾", ("1", "5"): "⅕",
    ("2", "5"): "⅖", ("3", "5"): "⅗", ("4", "5"): "⅘",
    ("1", "6"): "⅙", ("5", "6"): "⅚", ("1", "8"): "⅛",
    ("3", "8"): "⅜", ("5", "8"): "⅝", ("7", "8"): "⅞",
}

LATEX_SYMBOLS = {
    r"\not\equiv": "≢", r"\not\in": "∉", r"\not\subset": "⊄",
    r"\not\subseteq": "⊈", r"\not\supset": "⊅", r"\not\supseteq": "⊉",
    r"\not\mid": "∤", r"\not=": "≠",
    r"\neq": "≠", r"\ne": "≠", r"\leq": "≤", r"\le": "≤",
    r"\geq": "≥", r"\ge": "≥", r"\ll": "≪", r"\gg": "≫",
    r"\approx": "≈", r"\equiv": "≡",
    r"\sim": "∼", r"\simeq": "≃", r"\cong": "≅", r"\propto": "∝",
    r"\mid": "∣", r"\nmid": "∤", r"\parallel": "∥", r"\perp": "⊥",
    r"\asymp": "≍", r"\doteq": "≐",
    r"\cdot": "·", r"\cdots": "⋯", r"\ldots": "…", r"\dots": "…",
    r"\vdots": "⋮", r"\ddots": "⋱",
    r"\times": "×", r"\div": "÷", r"\pm": "±", r"\mp": "∓",
    r"\ast": "∗", r"\star": "⋆", r"\circ": "∘", r"\bullet": "•",
    r"\oplus": "⊕", r"\ominus": "⊖", r"\otimes": "⊗", r"\odot": "⊙",
    r"\wedge": "∧", r"\land": "∧", r"\vee": "∨", r"\lor": "∨",
    r"\neg": "¬", r"\lnot": "¬",
    r"\forall": "∀", r"\exists": "∃", r"\nexists": "∄",
    r"\in": "∈", r"\notin": "∉", r"\ni": "∋",
    r"\subset": "⊂", r"\subseteq": "⊆", r"\subsetneq": "⊊",
    r"\supset": "⊃", r"\supseteq": "⊇", r"\supsetneq": "⊋",
    r"\cup": "∪", r"\cap": "∩", r"\bigcup": "⋃", r"\bigcap": "⋂",
    r"\setminus": "∖", r"\emptyset": "∅", r"\varnothing": "∅",
    r"\implies": " ⇒ ", r"\Longrightarrow": " ⇒ ", r"\Rightarrow": " ⇒ ",
    r"\impliedby": " ⇐ ", r"\Longleftarrow": " ⇐ ", r"\Leftarrow": " ⇐ ",
    r"\iff": " ⇔ ", r"\Longleftrightarrow": " ⇔ ", r"\Leftrightarrow": " ⇔ ",
    r"\to": " → ", r"\longrightarrow": " → ", r"\rightarrow": " → ",
    r"\leftarrow": " ← ", r"\longleftarrow": " ← ",
    r"\leftrightarrow": " ↔ ", r"\mapsto": " ↦ ", r"\longmapsto": " ↦ ",
    r"\uparrow": "↑", r"\downarrow": "↓",
    r"\therefore": "∴", r"\because": "∵",
    r"\qed": "∎", r"\blacksquare": "∎", r"\square": "□",
    r"\infty": "∞", r"\partial": "∂", r"\nabla": "∇",
    r"\sum": "∑", r"\prod": "∏", r"\coprod": "∐",
    r"\int": "∫", r"\iint": "∬", r"\iiint": "∭", r"\oint": "∮",
    r"\aleph": "ℵ", r"\hbar": "ℏ", r"\ell": "ℓ",
    r"\Re": "ℜ", r"\Im": "ℑ", r"\wp": "℘",
    r"\prime": "′", r"\angle": "∠", r"\triangle": "△",
    r"\langle": "⟨", r"\rangle": "⟩",
    r"\lfloor": "⌊", r"\rfloor": "⌋",
    r"\lceil": "⌈", r"\rceil": "⌉",
    r"\{": "{", r"\}": "}", r"\|": "‖",
    r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
    r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η",
    r"\theta": "θ", r"\vartheta": "ϑ", r"\iota": "ι", r"\kappa": "κ",
    r"\lambda": "λ", r"\mu": "μ", r"\nu": "ν", r"\xi": "ξ",
    r"\pi": "π", r"\varpi": "ϖ", r"\rho": "ρ", r"\varrho": "ϱ",
    r"\sigma": "σ", r"\varsigma": "ς", r"\tau": "τ", r"\upsilon": "υ",
    r"\phi": "φ", r"\varphi": "ϕ", r"\chi": "χ", r"\psi": "ψ",
    r"\omega": "ω",
    r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
    r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Upsilon": "Υ",
    r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
    r"\gcd": "gcd", r"\lcm": "lcm", r"\mod": "mod", r"\bmod": "mod",
    r"\sin": "sin", r"\cos": "cos", r"\tan": "tan",
    r"\csc": "csc", r"\sec": "sec", r"\cot": "cot",
    r"\arcsin": "arcsin", r"\arccos": "arccos", r"\arctan": "arctan",
    r"\sinh": "sinh", r"\cosh": "cosh", r"\tanh": "tanh",
    r"\log": "log", r"\ln": "ln", r"\lg": "lg", r"\exp": "exp",
    r"\lim": "lim", r"\sup": "sup", r"\inf": "inf",
    r"\min": "min", r"\max": "max", r"\arg": "arg",
    r"\det": "det", r"\dim": "dim", r"\ker": "ker", r"\deg": "deg",
    r"\Pr": "Pr", r"\hom": "hom",
    r"\quad": "  ", r"\qquad": "    ", r"\,": " ", r"\;": " ",
    r"\:": " ", r"\!": "", r"\ ": " ",
}

BLACKBOARD_BOLD = {
    "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "R": "ℝ",
    "C": "ℂ", "P": "ℙ", "F": "𝔽", "E": "𝔼", "1": "𝟙",
}

COMBINING_ACCENTS = {
    r"\hat": "\u0302", r"\widehat": "\u0302",
    r"\bar": "\u0304", r"\overline": "\u0305",
    r"\underline": "\u0332", r"\vec": "\u20d7",
    r"\tilde": "\u0303", r"\widetilde": "\u0303",
    r"\dot": "\u0307", r"\ddot": "\u0308",
    r"\cancel": "\u0336", r"\bcancel": "\u0336", r"\xcancel": "\u0336",
}


def _find_matching_brace(text: str, open_pos: int) -> int:
    depth = 0
    for idx in range(open_pos, len(text)):
        if text[idx] == "{" and (idx == 0 or text[idx - 1] != "\\"):
            depth += 1
        elif text[idx] == "}" and (idx == 0 or text[idx - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _replace_macro_1arg(text: str, macro: str, transform) -> str:
    pattern = re.compile(re.escape(macro) + r"(?![a-zA-Z])\s*\{")
    while True:
        match = pattern.search(text)
        if not match:
            break
        brace_start = match.end() - 1
        brace_end = _find_matching_brace(text, brace_start)
        if brace_end == -1:
            break
        inner = text[brace_start + 1 : brace_end]
        replacement = transform(inner)
        text = text[: match.start()] + replacement + text[brace_end + 1 :]
    return text


def _replace_macro_2arg(text: str, macro: str, transform) -> str:
    pattern = re.compile(re.escape(macro) + r"(?![a-zA-Z])\s*\{")
    while True:
        match = pattern.search(text)
        if not match:
            break
        b1_start = match.end() - 1
        b1_end = _find_matching_brace(text, b1_start)
        if b1_end == -1:
            break
        rest = text[b1_end + 1 :].lstrip()
        if not rest.startswith("{"):
            break
        b2_start = text.find("{", b1_end + 1)
        b2_end = _find_matching_brace(text, b2_start)
        if b2_end == -1:
            break
        arg1 = text[b1_start + 1 : b1_end]
        arg2 = text[b2_start + 1 : b2_end]
        replacement = transform(arg1, arg2)
        text = text[: match.start()] + replacement + text[b2_end + 1 :]
    return text


def _format_fraction(num: str, den: str) -> str:
    num_c = _latex_math_to_unicode(num.strip())
    den_c = _latex_math_to_unicode(den.strip())
    if (num_c, den_c) in SIMPLE_FRACTIONS:
        return SIMPLE_FRACTIONS[(num_c, den_c)]
    needs_num_parens = any(ch in num_c for ch in " +-") and not (
        num_c.startswith("(") and num_c.endswith(")")
    )
    needs_den_parens = any(ch in den_c for ch in " +-*/·") and not (
        den_c.startswith("(") and den_c.endswith(")")
    )
    n_str = f"({num_c})" if needs_num_parens else num_c
    d_str = f"({den_c})" if needs_den_parens else den_c
    return f"{n_str}/{d_str}"


def _format_sqrt(inner: str, root: str = "") -> str:
    inner_c = _latex_math_to_unicode(inner.strip())
    prefix = "√"
    if root == "3":
        prefix = "∛"
    elif root == "4":
        prefix = "∜"
    elif root:
        prefix = f"{_to_superscript(root)}√"
    if len(inner_c) <= 2 and inner_c.isalnum():
        return f"{prefix}{inner_c}"
    return f"{prefix}({inner_c})"


def _to_superscript(val: str) -> str:
    val = _latex_math_to_unicode(val.strip())
    if all(ch in "0123456789+-=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVW" for ch in val):
        return val.translate(SUPERSCRIPT_MAP)
    return f"^({val})"


def _to_subscript(val: str) -> str:
    val = _latex_math_to_unicode(val.strip())
    if all(ch in "0123456789+-=()aehijklmnoprstuvx" for ch in val):
        return val.translate(SUBSCRIPT_MAP)
    return f"_({val})"


def _latex_math_to_unicode(expr: str) -> str:
    s = expr.strip()

    s = re.sub(
        r"\\(?:left|right|big|Big|bigg|Bigg|bigl|bigr|Bigl|Bigr|middle)\b\s*(\.)?",
        "",
        s,
    )
    s = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle|limits|nolimits)\b",
        "",
        s,
    )

    s = re.sub(r"\\begin\{(?:aligned|align\*?|array|cases|matrix|pmatrix|bmatrix|vmatrix)\}", "", s)
    s = re.sub(r"\\end\{(?:aligned|align\*?|array|cases|matrix|pmatrix|bmatrix|vmatrix)\}", "", s)
    s = s.replace(r"\\", "\n").replace("&", " ")

    s = _replace_macro_1arg(
        s,
        r"\boxed",
        lambda inner: f"⟦ {_latex_math_to_unicode(inner)} ⟧",
    )

    s = re.sub(
        r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}",
        lambda m: _format_sqrt(m.group(2), m.group(1)),
        s,
    )
    s = _replace_macro_1arg(s, r"\sqrt", _format_sqrt)

    for frac_cmd in (r"\frac", r"\dfrac", r"\tfrac", r"\cfrac"):
        s = _replace_macro_2arg(s, frac_cmd, _format_fraction)
    s = _replace_macro_2arg(
        s,
        r"\binom",
        lambda n, k: f"C({_latex_math_to_unicode(n)}, {_latex_math_to_unicode(k)})",
    )
    for over_cmd in (r"\overset", r"\stackrel"):
        s = _replace_macro_2arg(
            s,
            over_cmd,
            lambda top, bot: f"{_latex_math_to_unicode(bot)}{_to_superscript(top)}",
        )
    s = _replace_macro_2arg(
        s,
        r"\underset",
        lambda bot, top: f"{_latex_math_to_unicode(top)}{_to_subscript(bot)}",
    )

    s = _replace_macro_1arg(
        s, r"\pmod", lambda inner: f" (mod {_latex_math_to_unicode(inner)})"
    )
    s = _replace_macro_1arg(
        s, r"\pod", lambda inner: f" ({_latex_math_to_unicode(inner)})"
    )

    s = _replace_macro_1arg(
        s,
        r"\mathbb",
        lambda inner: "".join(BLACKBOARD_BOLD.get(c) or c for c in inner.strip()),
    )

    for macro, combining in COMBINING_ACCENTS.items():
        s = _replace_macro_1arg(
            s,
            macro,
            lambda inner, comb=combining: "".join(
                ch + comb for ch in _latex_math_to_unicode(inner)
            ),
        )

    for txt_macro in (
        r"\text", r"\textbf", r"\textit", r"\textrm", r"\texttt",
        r"\mathrm", r"\mathbf", r"\mathit", r"\mathcal", r"\mathscr",
        r"\mathfrak", r"\mathsf", r"\mathtt", r"\operatorname*", r"\operatorname",
        r"\overbrace", r"\underbrace",
    ):
        s = _replace_macro_1arg(s, txt_macro, _latex_math_to_unicode)

    s = _replace_macro_1arg(s, "^", _to_superscript)
    s = _replace_macro_1arg(s, "_", _to_subscript)

    s = re.sub(r"\^([0-9a-zA-Z+-])", lambda m: _to_superscript(m.group(1)), s)
    s = re.sub(r"_([0-9a-zA-Z+-])", lambda m: _to_subscript(m.group(1)), s)

    for latex_cmd in sorted(LATEX_SYMBOLS.keys(), key=len, reverse=True):
        if latex_cmd in s:
            if latex_cmd[-1].isalpha():
                s = re.sub(
                    re.escape(latex_cmd) + r"(?![a-zA-Z])",
                    lambda _, rep=LATEX_SYMBOLS[latex_cmd]: rep,
                    s,
                )
            else:
                s = s.replace(latex_cmd, LATEX_SYMBOLS[latex_cmd])

    s = re.sub(r"\\[a-zA-Z]+\s*\{([^{}]*)\}", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def _close_streaming_delimiters(text: str) -> str:
    """Close in-progress code blocks and LaTeX math delimiters while streaming."""
    if text.count("```") % 2 == 1:
        return text + "\n```"
    if text.rfind(r"\[") > text.rfind(r"\]"):
        text += r"\]"
    elif text.count("$$") % 2 == 1:
        text += "$$"
    elif text.rfind(r"\(") > text.rfind(r"\)"):
        text += r"\)"
    return text


def format_math_for_terminal(markdown_text: str, streaming: bool = False) -> str:
    """
    Convert LaTeX math delimiters and raw LaTeX expressions into clean Unicode + Markdown
    while preserving fenced and inline code.
    """
    if not markdown_text:
        return markdown_text

    working = _close_streaming_delimiters(markdown_text) if streaming else markdown_text

    code_stash: list[str] = []

    def _stash_code(match: re.Match) -> str:
        idx = len(code_stash)
        code_stash.append(match.group(0))
        return f"\x00CODE_BLOCK_{idx}\x00"

    protected = re.sub(r"```[\s\S]*?```", _stash_code, working)
    protected = re.sub(r"`[^`\n]+`", _stash_code, protected)

    protected = _replace_macro_1arg(
        protected,
        r"\boxed",
        lambda inner: f"⟦ {_latex_math_to_unicode(inner)} ⟧",
    )

    def _render_block_math(match: re.Match) -> str:
        inner = match.group(1).strip()
        converted = _latex_math_to_unicode(inner)
        lines = [line.strip() for line in converted.splitlines() if line.strip()]
        formatted_lines = "\n".join(f"   > `{line}`" for line in lines)
        return f"\n\n{formatted_lines}\n\n   "

    protected = re.sub(r"\\\[([\s\S]*?)\\\]", _render_block_math, protected)
    protected = re.sub(r"\$\$([\s\S]*?)\$\$", _render_block_math, protected)

    def _render_bracket_block(match: re.Match) -> str:
        inner = match.group(1)
        if "\\" in inner or "^" in inner or "_" in inner or "=" in inner:
            converted = _latex_math_to_unicode(inner)
            return f"\n\n   > `{converted}`\n\n   "
        return match.group(0)

    protected = re.sub(
        r"\[\s+([^\[\]\n]*?(?:\\[a-zA-Z]+|\^|_)[^\[\]\n]*?)\s+\]",
        _render_bracket_block,
        protected,
    )

    def _render_inline_math(match: re.Match) -> str:
        return _latex_math_to_unicode(match.group(1).strip())

    protected = re.sub(r"\\\((.*?)\\\)", _render_inline_math, protected)
    protected = re.sub(
        r"(?<!\$)\$(?!\$)([^\$\n]+?)(?<!\$)\$(?!\$)",
        _render_inline_math,
        protected,
    )

    protected = re.sub(
        r"\(\s+([^\(\)\n]*?(?:\\[a-zA-Z]+|\^|_|\b[a-zA-Z]\b)[^\(\)\n]*?)\s+\)",
        _render_inline_math,
        protected,
    )

    if "\\" in protected:
        protected = re.sub(
            r"\\(?:boxed|sqrt|frac|dfrac|tfrac|binom|neq|ne|leq|le|geq|ge|cdot|times|div|pm|mp|gcd|lcm|pmod|pod|equiv|approx|infty|forall|exists|in|notin|subset|subseteq|cup|cap|implies|iff|to)\b(?:\s*\{[^{}]*\})*",
            lambda m: _latex_math_to_unicode(m.group(0)),
            protected,
        )

    protected = re.sub(r"\n   \n+(\s*(?:\d+\.|[-*+])\s)", r"\n\n\1", protected)
    protected = re.sub(r"\n{3,}", "\n\n", protected)

    for idx, original_code in enumerate(code_stash):
        protected = protected.replace(f"\x00CODE_BLOCK_{idx}\x00", original_code)

    return protected.strip()
