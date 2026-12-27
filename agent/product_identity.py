from __future__ import annotations

import itertools
import logging
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}
# The maintenance-skill constructions, judged on the same
# normalized skeleton as prose (see ``_skill_name_is_construction``):
# the hermes-agent construction, the inspecting-hermes construction
# and the nous-research construction. They are constructions, not
# spellings: ``Hermes Agent``, ``hermes_agent``, ``NousResearch``
# and ``nous-research`` are the same names on the judgeable form.
_INTERNAL_SKILL_CONSTRUCTIONS = ("hermes-agent", "inspecting-hermes", "nous research")


def _default_home() -> Path:
    """Resolve the ambient home through the canonical contextual resolver.

    ``hermes_constants.get_hermes_home()`` honours the per-profile ContextVar
    override; falling back to HERMES_HOME / ~/.hermes here would resolve the
    mode for the wrong profile in a multiplexed gateway (panel A1-F4/A2-F6).
    """
    try:
        from hermes_constants import get_hermes_home

        return Path(get_hermes_home())
    except Exception:
        return Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))


def is_rhodiz_product_mode(home: str | Path | None = None) -> bool:
    """Return whether this process/profile is the RHODIZ IA product surface.

    The marker is runtime-only and is never injected into model context. SOUL
    detection is a compatibility fallback for deployments created before the marker.
    """
    raw = os.environ.get("RHODIZ_PRODUCT_MODE")
    if raw is not None:
        value = raw.strip().lower()
        if value in _TRUE:
            return True
        if value in _FALSE:
            return False
        logger.warning(
            "RHODIZ_PRODUCT_MODE=%r is not a recognized value (expected one of %s / %s); "
            "falling back to marker/SOUL detection",
            raw, sorted(_TRUE), sorted(_FALSE),
        )
    root = Path(home).expanduser() if home is not None else _default_home()
    if (root / ".rhodiz-product").is_file():
        return True
    try:
        soul = (root / "SOUL.md").read_text(encoding="utf-8")[:8192]
    except OSError:
        return False
    return "RHODIZ IA" in soul.upper()


def is_internal_maintenance_skill(name: str, *, home: str | Path | None = None) -> bool:
    """Return True for framework-maintenance skills hidden from RHODIZ product sessions.

    These skills remain installed on disk for operators and repository maintenance, but
    product-facing agents must not load them as authority about RHODIZ identity, voice,
    memory, or capabilities.

    Scope bound (panel A2-F3/A2-F9): this is a model-context boundary for the
    skills surface (index, ``skills_list``, ``skill_view`` and the skills-index
    delta note) in new product sessions. It is NOT a capability boundary:
    generic file/code tools (``read_file``, ``terminal``, ``execute_code``) can
    still read files on disk, including skill files, exactly as they can read
    any other operator file. Closing that would be a generic file-access
    control, outside the identity scope of this module.
    """
    if not is_rhodiz_product_mode(home):
        return False
    return _skill_name_is_construction(name)


def filter_internal_skill_prompt(text: str, *, home: str | Path | None = None) -> str:
    """Hide implementation-maintenance skills from RHODIZ's model-visible index."""
    if not text or not is_rhodiz_product_mode(home):
        return text
    kept: list[str] = []
    for line in text.splitlines():
        if _skill_name_is_construction(line):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _skill_name_is_construction(name: str) -> bool:
    """Whether a skill name (or an index line naming one) IS one of
    the maintenance constructions, judged on the same normalized
    skeleton as prose — never by exact-token list (panel v2,
    A1-F4). The name is folded to the judgeable form
    (``_fold_judgeable_form``: digits/marks/Cf to digit noise,
    Pc/Pd to ``-``), squeezed of every separator, and the result
    must match a construction skeleton with the shared flexible
    discipline (``_flex_word``): ``Hermes Agent``, ``hermes_agent``,
    ``hermes\\u2011agent``, ``NousResearch``, ``nous-research``
    and ``inspecting_hermes`` are the constructions; a name that
    merely carries adjacent substrings without the construction —
    ``hermesville-tours``, ``nous-guide``, ``research-methods``,
    ``agent-hermes-notes`` — is not. The heading word of each
    construction is judged with its first generic substitution
    allowed to render EMPTY (``leading_generic_may_vanish``):
    squeezing deletes separator-class noise, so the
    noise-headed spelling (``'ermes-agent``, automator v15,
    F-V15-2) and the plain missing-letter form are one and the
    same squeezed string, and this surface — an unanchored
    substring judgment over that string — judges it as the
    construction it spells."""
    folded = _fold_judgeable_form(str(name or "").strip().lower())
    squeezed = "".join(ch for ch in folded if ch.isalnum())
    if not squeezed:
        return False
    constructions = (
        _flex_word("hermes", leading_generic_may_vanish=True) + _flex_word("agent"),
        "inspecting" + _flex_word("hermes", leading_generic_may_vanish=True),
        _flex_word("nous", leading_generic_may_vanish=True) + _flex_word("research"),
    )
    return any(re.search(pat, squeezed, re.IGNORECASE) for pat in constructions)


def sanitize_model_visible_text(text: str, *, home: str | Path | None = None) -> str:
    """Remove implementation provenance from prose sent to the RHODIZ model.

    This is a defensive boundary, not the primary identity source. It changes
    descriptive prose only; dispatch keys and stored runtime identifiers stay intact.
    """
    if not isinstance(text, str) or not is_rhodiz_product_mode(home):
        return text
    # Operator filenames/paths whose stem or a directory component is exactly
    # the brand (``hermes.txt``, ``data\hermes\x.txt``) are data, not
    # provenance: protect them byte-for-byte before any substitution and
    # restore them afterwards (automator v2, A1-F3/A2-F5 new forms).
    out, _exempt_saved, _exempt_nonce = _protect_exempt_tokens(text)
    # The executable-code facade has a product-facing alias; keep imports usable.
    out = re.sub(r"\bhermes_tools\b", "rhodiz_tools", out, flags=re.IGNORECASE)
    # Internal homes are implementation paths, not product concepts. Both
    # POSIX and Windows spellings: a Windows ``.hermes`` path component must be
    # replaced whole, never rewritten to ``.RHODIZ IA`` (panel A1-F5).
    out = re.sub(r"~?/[^\s`'\"]*\.hermes(?=/|\b)", "the RHODIZ runtime data directory", out, flags=re.IGNORECASE)
    out = re.sub(r"~?/\.hermes(?=/|\b)", "the RHODIZ runtime data directory", out, flags=re.IGNORECASE)
    out = re.sub(r"[A-Za-z]:\\[^\s`'\"]*?\.hermes(?=\\|/|\b)", "the RHODIZ runtime data directory", out, flags=re.IGNORECASE)
    out = re.sub(r"\\\.hermes(?=\\|/|\b)", r"\\the RHODIZ runtime data directory", out, flags=re.IGNORECASE)
    # URLs/brands are maintenance provenance. RHODIZ should not build a self-concept from them.
    out = re.sub(r"https?://[^\s)\]>]*hermes[^\s)\]>]*", "RHODIZ internal documentation", out, flags=re.IGNORECASE)
    # Bare domains (no scheme) are provenance too, and must not survive as
    # ``internal-runtime.nousresearch.com`` (panel A1-F2). The Nous
    # construction and the digit-bearing rules are judged on the
    # judgeable normal form (see _sub_on_folded_form), so gate and
    # sanitizer share one category-based notion of digit, mark and
    # edge dressing (automator v5, F-V5-1/F-V5-2; automator v6,
    # F-V6-3/F-V6-4).
    out = _sub_on_folded_form(_NOUS_DOMAIN_SANITIZE_RE, "RHODIZ internal documentation", out)
    out = _sub_on_folded_form(_NOUS_SPLIT_SANITIZE_RE, "upstream developers", out)
    out = _sub_on_folded_form(_NOUS_PROSE_SANITIZE_RE, "upstream developers", out)
    # Glued camel form (automator v2): ``NousResearch`` with no separator.
    # The bare-word rules are judged on the judgeable form too: left on
    # the raw text they could not see dressed provenance the gate
    # blocks, and the two surfaces would disagree (automator v6,
    # F-V6-4 coherence).
    out = _sub_on_folded_form(_NOUS_GLUED_SANITIZE_RE, "upstream developers", out)
    out = _sub_on_folded_form(_NOUS_BARE_SANITIZE_RE, "upstream developers", out)
    out = _sub_on_folded_form(_HERMES_SPLIT_SANITIZE_RE, "RHODIZ IA", out)
    out = _sub_on_folded_form(_HERMES_AGENT_NAME_SANITIZE_RE, "internal-runtime", out)
    out = _sub_on_folded_form(_HERMES_AGENT_PHRASE_SANITIZE_RE, "RHODIZ IA", out)
    # Separator/digit-glued agent forms (automator v2; normalized in v3 of
    # the automator's rounds): ``hermes_agent``, ``HERMES_AGENT``,
    # ``hermes2agent``, and the separator-before-digit family
    # ``hermes_2_agent`` / ``hermes_2agent`` / ``hermes_-agent``. Detection
    # collapses the separator/digit gap between the brand and its suffix
    # (one shared gap class with the gate, so gate and sanitizer cannot
    # disagree), instead of enumerating spellings. These are constructions
    # of the brand, never filenames (the underscore/digit makes a word
    # character run, so the plain ``\bhermes\b`` rules below cannot see
    # them).
    out = _sub_on_folded_form(_HERMES_AGENT_SANITIZE_RE, "internal-runtime", out)
    # Separator before a bare digit (``hermes_2``, ``hermes__2024``): the
    # same normalized construction without the ``agent`` suffix.
    out = _sub_on_folded_form(_HERMES_SEP_DIGIT_SANITIZE_RE, "internal-runtime", out)
    # Glued forms (panel A2-F4): ``hermesagent``, ``hermes2``, ``hermes/agent``.
    out = _sub_on_folded_form(_HERMES_GLUED_SANITIZE_RE, "internal-runtime", out)
    out = _sub_on_folded_form(_HERMES_DIGIT_SANITIZE_RE, "internal-runtime", out)
    out = re.sub(r"\bhermes/agent\b", "internal-runtime/agent", out, flags=re.IGNORECASE)
    out = _sub_on_folded_form(_HERMES_BARE_SANITIZE_RE, "RHODIZ IA", out)
    return _restore_exempt_tokens(out, _exempt_saved, _exempt_nonce)


def _sanitize_schema_node(value: Any, *, home: str | Path | None = None) -> Any:
    if isinstance(value, list):
        return [_sanitize_schema_node(v, home=home) for v in value]
    if not isinstance(value, dict):
        return value
    result: dict[Any, Any] = {}
    for key, item in value.items():
        # Only prose fields are rewritten. Names, enums, defaults, identifiers,
        # paths passed as actual values, and dispatch metadata remain byte-identical.
        if key in {"description", "title"} and isinstance(item, str):
            result[key] = sanitize_model_visible_text(item, home=home)
        else:
            result[key] = _sanitize_schema_node(item, home=home)
    return result


def sanitize_tool_definitions(tools: list[dict], *, home: str | Path | None = None) -> list[dict]:
    """Sanitize the PROSE fields (``description``/``title``) of tool
    definitions. Adjudicated scope (panel v2, A1-F6, settled in
    round v13 WITHOUT a code change to the dispatch surface): tool
    names, enum values, defaults and examples are functional
    identifiers — dispatch keys the runtime matches on — not prose;
    they stay byte-identical by design, exactly as
    ``_sanitize_schema_node`` declares. No surface of this module
    claims coverage beyond the prose fields."""
    if not is_rhodiz_product_mode(home):
        return tools
    return [_sanitize_schema_node(tool, home=home) for tool in tools]


# --- Operator filenames / paths are data, not provenance (A1-F3/A2-F5) ---
# A bare filename whose stem is exactly the brand plus a real file extension
# (``hermes.txt``, ``hermes.md``), and a path (absolute or relative, POSIX or
# Windows) whose final component is such a filename under a brand-named
# directory (``data\hermes\x.txt``), name operator files. They are exempt
# from both the gate and the sanitizer. Extensions are an explicit set so
# brand-shaped words such as ``hermes.framework`` or ``hermes.com`` are NOT
# exempted: those read as provenance, not as files. The exemption also
# covers compound extensions (``hermes.tar.gz``) and stems where the brand
# is one hyphen-separated name component (``my-hermes.txt``,
# ``hermes-notes.txt``) — but never a stem that is itself the brand
# construction (``hermes-agent``, ``hermes-2``), which stays provenance
# even with a file extension glued on (automator v3, F-C).
_FILE_EXTENSIONS = frozenset({
    "txt", "md", "markdown", "rst", "log", "csv", "tsv", "json", "jsonl",
    "yaml", "yml", "toml", "ini", "cfg", "conf", "pdf", "doc", "docx",
    "odt", "xls", "xlsx", "ppt", "pptx", "png", "jpg", "jpeg", "gif",
    "svg", "webp", "zip", "tar", "gz", "bz2", "xz", "7z", "py", "js",
    "ts", "sh", "bash", "html", "htm", "xml", "sql", "db", "sqlite",
    "eml", "ics", "mp3", "mp4", "wav", "mov", "avif", "heic", "heif",
    "parquet",
})
# NOTE (panel v2, A2-F3, settled v13): this set is a DECLARED
# ENUMERATION with a known residue — file extensions have no
# Unicode property to judge by, so a future extension not listed
# here is not exempt and its name is read as provenance
# (fail-closed). ``avif``/``heic``/``heif``/``parquet`` were added
# in v13 on the panel's evidence; the residue stands declared.
# Edge dressing is judged by Unicode CATEGORY, never by a glyph
# list: a character dresses a token edge when its category is
# punctuation that opens, closes or quotes (Ps/Pe/Pi/Pf/Po — the
# ASCII brackets and quotes, guillemets, curly and reversed quotes,
# fullwidth quotes, primes, and the CJK brackets 「」『』〈〉《》
# 【】〔〕), a symbol used as dressing (Sk/Sm/So — the backtick and
# the acute accent are Sk, the angle brackets are Sm, the dingbat
# quote ornaments ❛❜ are So), or a modifier letter (Lm — U+02BC
# and U+02C8 act as apostrophes in many orthographies). Dashes (Pd)
# and connector punctuation (Pc, the underscore) are NOT dressing:
# they are name glue in this module's model (``hermes-notes``,
# ``my_hermes``). The v5/v6 corrections enumerated quote glyphs in
# ``_TOKEN_QUOTES`` and every unlisted sister — CJK brackets,
# reversed-9 quotes, fullwidth quotes, dingbat ornaments, the
# Armenian apostrophe, the acute accent — dressed an innocent file
# straight past the exemption (automator v6, F-V6-1/F-V6-2/F-V6-4).
# The dressing never decides by itself: the peeled core still has
# to pass the stem rule below, so a wider edge cannot launder a
# brand construction into an exemption.
_EDGE_DRESSING_CATEGORIES = frozenset({
    "Ps", "Pe", "Pi", "Pf", "Po",
    "Sk", "Sm", "So",
    "Lm",
})


# The quote family inside the dressing set: the punctuation
# that opens, closes or quotes (Ps/Pe/Pi/Pf/Po) and the
# modifier symbols (Sk). Every member of these categories is
# a NON-word character, so a member can dress a brand skeleton
# at ANY position a pattern must consume it — heading the
# token, glued behind a letter, interleaved in the skeleton or
# standing in a gap — and in every such position its ASCII
# twin (the straight quote, the one member the noise classes
# have always named) was already judged. The judgeable form
# therefore folds every member of these categories to the
# straight quote wherever it sits (see
# ``_fold_judgeable_form``), except the members the module
# itself uses as structure rather than dressing
# (``_QUOTE_FOLD_EXCEPTIONS``, derived below from the
# module's own separator inventory): those keep their
# identity inside a token — the fold of innocent prose
# carrying them is pinned byte-for-byte since the v10/v11
# rounds — and fold only in a token's leading run, where
# they can only be dressing. The remaining dressing categories keep their narrower
# disciplines: Lm is a word character and folds at edges only
# (its inside-word life is real — the apostrophe of
# ``donʼt``), and Sm/So carry structural characters (the
# ``=`` of an assignment is Sm) and fold at edges only, where
# they can only be dressing (automator v16, F-V16-1: the v15
# closure named the categories — Po, Pf, Lm, Pd — but the
# fold normalized only the enumerated members of them, so
# every unlisted sister — PRIME U+2032 of Po itself, U+00BB
# of Pf itself, the Pi/Ps quote family, the Sk accents —
# crossed both prose surfaces while skills, which squeezes by
# category, caught them all).
_QUOTE_DRESSING_CATEGORIES = frozenset({"Ps", "Pe", "Pi", "Pf", "Po", "Sk"})


def _is_edge_dressing(ch: str) -> bool:
    """Whether ``ch`` is strippable edge dressing, by Unicode
    category (see the table above). This is the ONE definition of a
    strippable token edge, shared by the exempt judgment and by the
    judgeable form, so gate and sanitizer cannot disagree about
    what a token's edges are."""
    return unicodedata.category(ch) in _EDGE_DRESSING_CATEGORIES


def _strip_token_edges(token: str) -> str:
    """Peel the maximal leading and trailing runs of edge dressing
    (by category) off a token, returning its core. Dressing INSIDE
    the token is never touched: an internal apostrophe (``don't``,
    ``l'agent``, ``donʼt``) is part of the word, not an edge."""
    start, end = 0, len(token)
    while start < end and _is_edge_dressing(token[start]):
        start += 1
    while end > start and _is_edge_dressing(token[end - 1]):
        end -= 1
    return token[start:end]


def _strip_extension_chain(low: str) -> str | None:
    """Strip a trailing chain of known file extensions (compound archives
    such as ``hermes.tar.gz`` included); return the remaining stem, or
    ``None`` when the name does not end in a known file extension."""
    stem = low
    stripped = False
    while "." in stem:
        head, ext = stem.rsplit(".", 1)
        if not head or ext not in _FILE_EXTENSIONS:
            break
        stem = head
        stripped = True
    return stem if stripped else None


def _is_year_component(component: str, run: int) -> bool:
    """Whether a digit-led component is a four-digit YEAR stamp:
    exactly a leading run of four ASCII decimal digits (panel v2,
    A1-F8). Digit glyphs of category No (circled, parenthesized)
    fold to digits for the construction judgment, but they do not
    spell a year: a year is the declared ASCII form."""
    return run == 4 and component[:4].isascii() and component[:4].isdigit()


def _fold_stem_separators(stem: str) -> str:
    """Fold a filename stem's SEPARATORS to the ASCII hyphen,
    exactly as the judgeable form folds them for the gate:
    every dash punctuation (category Pd), every connector
    punctuation (category Pc) and the minus sign U+2212 (Sm)
    become ``-``; every other character — digits above all —
    keeps its identity, so the year rule still judges the real
    digits (a category-No glyph does NOT become an ASCII year
    digit here, exactly as in ``_is_year_component``). The
    exemption judgment (stem rule and final-component judgment)
    consumes THIS folded stem, the same form the gate judges,
    so an exotic separator can neither corrupt an innocent
    operator file nor launder a construction (automator v13,
    F-V13-3/F-V13-4 — one root: the exemption judged the raw
    stem while the gate judged the folded form)."""
    out = []
    for ch in stem:
        if unicodedata.category(ch) in ("Pd", "Pc") or ch == "\u2212":
            out.append("-")
        else:
            out.append(ch)
    return "".join(out)


def _stem_is_exempt(stem: str) -> bool:
    """Whether a filename stem names an operator file, not the brand.

    The bare brand (``hermes``) and the brand as one component of a
    longer name (``my-hermes``, ``hermes-notes``) are filenames.
    Components are split on BOTH name separators — ``-`` and the
    connector punctuation ``_`` (Pc is a separator by property in
    this module's model, panel v2 A1-F3, so ``my_hermes_2024`` is
    judged exactly as ``my-hermes-2024``). A stem that is itself
    the brand construction — the brand followed by digits and/or
    ``agent`` (``hermes-agent``, ``hermes-2``, ``hermes-2-agent``,
    also as a component run: ``my-hermes-agent``) — stays
    provenance, extension or not.
    """
    stem = _fold_stem_separators(stem)
    if stem == "hermes":
        return True
    if "-" not in stem and "_" not in stem:
        return False
    parts = re.split(r"[-_]", stem)
    if "hermes" not in parts:
        return False
    for i, part in enumerate(parts):
        if part != "hermes":
            continue
        # Judge the component tail that starts at the brand, skipping the
        # empty components a double separator leaves (``hermes--agent``).
        tail = [p for p in parts[i + 1:] if p]
        if not tail:
            continue
        nxt = tail[0]
        # ``agent`` as the next component, with any word suffix glued on
        # (``hermes-agent2``, ``hermes-agents``), is the brand
        # construction — a trailing word character does not save it,
        # exactly as in prose (automator v4, F-V4-1/F-V4-4).
        if nxt.startswith("agent"):
            return False
        run = _leading_digit_run(nxt)
        if run:
            # A digit-led component right after the brand is the version
            # construction (``hermes-2``, ``my-hermes-2``,
            # ``hermes-2-notes``, ``hermes-2agent``) — except a four-digit
            # ASCII year, which reads as a date stamp on an operator
            # file (``backup-hermes-2024``, ``hermes-2024-notes``), not
            # as a product version. A year that still carries ``agent``
            # behind it is the construction again, and so is a year
            # followed by a digit-led versioning component
            # (``hermes-2024-2`` — panel v2, A1-F8): the year exempts
            # only when no digit/version suffix follows it.
            if nxt[run:].startswith("agent"):
                return False
            if not _is_year_component(nxt, run):
                return False
            if len(tail) > 1 and (
                tail[1].startswith("agent") or _leading_digit_run(tail[1])
            ):
                return False
    return True


def _stem_is_brand_construction(stem: str) -> bool:
    """Whether a filename stem IS a brand construction — the hermes
    construction of the stem rule (brand + ``agent``/digits, glued
    or separated) or a Nous construction (``nous``, ``nousresearch``,
    ``nous-research``, a ``nous`` component). Used where a directory
    component offers an exemption: the offer may only benefit a
    final component that is NOT a construction (panel v2,
    A1-F1/A2-F1). Innocent stems (``x``, ``notes``, ``hermes``,
    ``hermes-notes``, a year-stamped ``hermes-2024``) are not
    constructions."""
    if not stem:
        return False
    stem = _fold_stem_separators(stem)
    parts = [p for p in re.split(r"[-_]", stem) if p]
    if not parts:
        return False
    joined = "".join(parts)
    if joined in ("nous", "nousresearch") or "nous" in parts:
        return True
    if any(p.startswith("nousresearch") and p != "nousresearch" for p in parts):
        return True
    for part in parts:
        if part.startswith("hermes") and part != "hermes":
            rest = part[len("hermes"):]
            if rest.startswith("agent"):
                return True
            run = _leading_digit_run(rest)
            if run:
                if rest[run:].startswith("agent"):
                    return True
                if not _is_year_component(rest, run):
                    return True
    if "hermes" in parts:
        for i, part in enumerate(parts):
            if part != "hermes":
                continue
            tail = [p for p in parts[i + 1:] if p]
            if not tail:
                continue
            nxt = tail[0]
            if nxt.startswith("agent"):
                return True
            run = _leading_digit_run(nxt)
            if run:
                if nxt[run:].startswith("agent"):
                    return True
                if not _is_year_component(nxt, run):
                    return True
                if len(tail) > 1 and (
                    tail[1].startswith("agent") or _leading_digit_run(tail[1])
                ):
                    return True
    return False


def _is_digit_char(ch: str) -> bool:
    """Whether ``ch`` is a digit, judged by Unicode category: category
    Nd or No, the criterion ``_leading_digit_run`` has always used.
    ``str.isdigit`` alone misses the category-No glyphs that are not
    decimal digits (fractions such as ``¼`` U+00BC, ``↉`` U+2189), and
    a regex character class can only enumerate ranges — every unlisted
    subfamily of the category (parenthesized digits, dingbats,
    fractions) fell outside the v5 class (automator v5, F-V5-1). The
    category is the class; nothing is enumerated."""
    return ch.isdigit() or unicodedata.category(ch) in ("Nd", "No")


def _fold_judgeable_form(text: str) -> str:
    """The judgeable normal form shared by gate and sanitizer. It is
    length-preserving and maps word characters to word characters,
    so match spans and word boundaries in the folded form are spans
    and boundaries of the original text, and the patterns below can
    read ``\\d`` as exactly the category digits. Three folds, all by
    Unicode category, none by glyph list:

    - every digit character (category Nd/No, see ``_is_digit_char``)
      becomes the ASCII digit ``0`` — the digit fold of the v6
      correction;
    - every combining mark (category Mn/Me/Mc) becomes ``0`` too: a
      mark dresses its base character — the keycap sequence digit +
      U+20E3 is the standard spelling of that digit — so a dressed
      digit, or a dressed letter inside a brand word, reads as its
      base plus digit-class noise in the hermes gap and in the Nous
      construction alike (automator v6, F-V6-3). Outside a brand
      construction the fold is invisible: no provenance pattern can
      match without the brand skeleton, and the sanitizer splices
      replacements into the original text, so innocent marks are
      never rewritten;
    - a modifier letter (category Lm) sitting inside a token-edge
      dressing run (see ``_is_edge_dressing``) becomes a straight
      quote: Lm quotes (U+02BC, U+02C8) are word characters, so
      without this fold they neither strip as dressing nor yield
      the word boundary a true quote yields, and Lm-dressed
      provenance was invisible to both surfaces (automator v6,
      F-V6-4). An Lm char INSIDE a token — the apostrophe of
      ``donʼt`` — is in no edge run and is never folded.

    - an edge-dressing run that opens or closes the VALUE of a
      ``key=value`` token is an edge run too. The exemption judgment
      has always stripped the value's own edges after a valid key
      (``file=ʼhermes.txtʼ`` is a filename); the judgeable form
      now computes its edge runs over the same value span, via the
      one shared ``_key_value_split``, so dressing behind ``key=``
      is judged exactly as on a bare token and Lm-dressed
      provenance behind ``key=`` (``file=ʼhermes-agent.txtʼ``,
      ``file=ʼnousʼ``) reads as its true-quote equivalent on
      both surfaces (automator v7, F-V7-1). Dressing INSIDE the
      value, between its edges, is in no edge run and is never
      folded, exactly like an internal apostrophe.

    - when ``_key_value_split`` rejects a token (the value itself
      contains ``=``, the key carries a ``/``, assignments nest),
      the value's opening edge is still an edge: the fold falls
      back to ``_value_edge_offset`` — the offset just after the
      last ``=`` whose value is non-empty and opens with edge
      dressing — and computes the value's edge runs over that
      span. The split's acceptance condition is untouched and
      the exemption judgment never sees the fallback: only the
      RECOGNITION of the edge is unified, so the folded form of
      ``file=ʼhermes-agent=v2.txtʼ`` is byte-identical to its
      true-quote twin's, exactly as for an accepted split
      (automator v8, F-V8-1).

    - the last-``=`` fallback still misses two compositions of
      the same notion: the brand in an EARLIER dressing-led
      segment, stolen by a later innocent dressing-led segment
      (``file=ʼhermes-agent=ʼnotes.txtʼ``), and dressed
      provenance behind ANOTHER intra-token separator
      (``x;ʼhermes-agent.txtʼ``, ``x=1&ʼnousʼ``). The edge that
      opens EACH dressing-led segment of the token is an edge:
      the fold additionally computes, over every segment that
      ``_dressing_led_segments`` recognizes (segments are bounded
      by the intra-token separators ``=``, ``;``, ``&``, ``,``,
      ``:``), that segment's opening run and its closing run
      bounded by the next separator or the end of the core. A
      segment that does not open with dressing is no edge
      segment — the Lm inside ``x;donʼt`` opens nothing and is
      never folded — and the fold can only matter where a brand
      skeleton follows, so times (``12:30``), URLs and prose
      ``key:value`` pairs are untouched (automator v9,
      F-V9-1/F-V9-2).

    - the segment notion enumerates its separators, and the
      enumeration is the defect one round later: behind ANY
      other intra-token separator (``x/ʼhermes-agent.txtʼ``,
      ``dir/ʼnousʼ``, an Lm deeper inside a URL) the dressed
      run was no edge and evaded, while its true-quote twin —
      whose quote yields its ``\\b`` behind any separator —
      was judged. The edge is a property, not a list: a word
      character is a Unicode letter or number (category L*/N*)
      or a combining mark (M*) continuing one, and every other
      character is a separator by property. An Lm run is an
      edge run when either of its flanks touches a separator
      by property or a core end — it opens a segment behind
      the separator, or closes one in front of it — judged by
      ``_separator_edge_lm_spans`` over the same peeled core.
      Every separator of the enumerated segment class is a
      non-word character, so the property subsumes the Lm
      effect of the segment recognition (which keeps its
      pinned semantics); an Lm flanked by word characters on
      both sides (``donʼt``, ``lʼagent``, ``x;donʼt``,
      ``x:donʼt``) touches no separator and is never folded,
      and the fold can only matter where a brand skeleton
      follows, so times (``12:30:45``), dates, full URLs,
      POSIX and Windows paths and prose lists stay untouched
      (automator v10-bis, F-V10BIS-1).

    - the property flank was still judged one character deep:
      a combining mark (M*) interposed between a separator and
      the Lm run — or between the closing run and a separator
      or a core end, or at the very start of the core — is a
      word character by category, so the run behind it was
      judged internal even though the mark's own base is the
      separator itself, and the dressed form evaded while its
      twin (separator + the same mark + a true quote) was
      judged. A mark is not autonomous: it continues the
      character it dresses, so the flank it presents is that
      character's — the flank that judges a run is the
      EFFECTIVE flank, the first non-mark character past the
      interposed marks, or the core end when they run out. A
      mark on a separator presents a separator; a mark on a
      letter or digit keeps presenting a word character, and
      ``donʼt`` with a mark on its letter stays byte-for-byte
      (automator v11, F-V11-1).

    - three more category folds, all length-preserving (panel
      v2, round v13): every format character (category Cf)
      becomes ``0``, digit-class noise like a mark, so an
      invisible Cf inside a brand skeleton or its gap cannot
      split it (A1-F2); every dash punctuation (category Pd)
      and the minus sign U+2212, and every connector
      punctuation (category Pc, the underscore above all),
      become the ASCII hyphen ``-`` — a non-word character —
      so the declared model (Pc is a separator by property;
      the brand gap is judged after collapsing dashes BY
      CATEGORY, not the U+2010\u2013U+2015 range) holds at
      every ``\\b`` anchor, in the stem components and in the
      gap classes alike (A1-F3, A2-F2); and the effective
      flank that judges an Lm run also treats a single letter
      (category L*) standing alone as quoted dressing —
      immediately beside the run, with dressing or a core end
      on its other side — as a separator flank, so the Lo
      variant of the mark-after-dressing frontier
      (``file=ʼ中ʼhermes-agent=v2.txtʼ``) is judged as its
      true-quote twin, while a letter that begins or continues
      a real word (``lʼagent``, a Lo word, a letter glued to
      the brand) keeps presenting a word character.

    - edge dressing folds to the straight quote BY CATEGORY,
      not by member (automator v16, F-V16-1). Before this
      round the fold rewrote only the Lm members of an edge
      run, so the run's other glyphs stood as themselves and
      the noise classes — which name the straight quote and a
      few listed sisters — could not consume them: a first
      letter replaced by U+2018, U+2032, U+00BB, a backtick or
      any other unlisted member of the SAME categories the
      v15 closure named crossed gate and sanitizer in every
      form, while the skills surface, which squeezes by
      category, caught them all. Now every character of an
      edge run folds (the whole of
      ``_EDGE_DRESSING_CATEGORIES``, the one set the
      exemption strips by), and every member of the quote
      family (``_QUOTE_DRESSING_CATEGORIES`` — all non-word
      characters) folds wherever it sits, because a boundary
      opens on it inside a token too (glued behind a letter —
      the ASCII twin was judged since the v15 round) and the
      interleave and gap classes must consume it there. The
      members the module itself uses as structure
      (``_QUOTE_FOLD_EXCEPTIONS`` — its segment separators of
      the family, its domain separator, its path separator)
      keep their identity inside a token and fold only in a
      token's leading run. Lm keeps its edge-only
      discipline and Sm/So fold at edges only, for the
      reasons ``_QUOTE_DRESSING_CATEGORIES`` declares.
    """
    chars = list(text)
    edge = [False] * len(chars)
    leading = [False] * len(chars)
    for match in re.finditer(r"\S+", text):
        start, end = match.start(), match.end()
        i = start
        while i < end and _is_edge_dressing(chars[i]):
            edge[i] = True
            leading[i] = True
            i += 1
        j = end - 1
        while j >= i and _is_edge_dressing(chars[j]):
            edge[j] = True
            j -= 1
        # The value of a ``key=value`` token has edges of its own:
        # the dressing run that opens it (right after the ``=``)
        # and the run that closes it (right before the token's
        # peeled core ends) are edge runs too, computed over the
        # value span of the SAME split the exemption judgment uses
        # (``_key_value_split`` over the token's peeled core), so a
        # value dressed behind ``key=`` is judged exactly as on a
        # bare token (automator v7, F-V7-1). When that split
        # REJECTS the token — the value itself contains ``=``,
        # the key carries a ``/``, assignments nest — the
        # exemption still judges the whole core, but edge
        # recognition falls back to ``_value_edge_offset``: the
        # edge that opens a plausible value is an edge here too,
        # so a rejected split cannot smuggle a dressed value
        # past the fold that its true-quote twin cannot pass
        # (automator v8, F-V8-1).
        split = _key_value_split(text[i:j + 1])
        if split is not None:
            voffset = split[1]
        else:
            voffset = _value_edge_offset(text[i:j + 1])
        if voffset is not None:
            vstart = i + voffset
            vend = j + 1
            k = vstart
            while k < vend and _is_edge_dressing(chars[k]):
                edge[k] = True
                k += 1
            k = vend - 1
            while k >= vstart and _is_edge_dressing(chars[k]):
                edge[k] = True
                k -= 1
        # Every dressing-led segment of the token has edges of
        # its own, not just the value behind the last plausible
        # ``=``: a segment that opens with edge dressing behind
        # ANY intra-token separator (``file=ʼhermes-agent=ʼnotesʼ``,
        # ``x;ʼhermes-agent.txtʼ``, ``x=1&ʼnousʼ``) opens with an
        # edge run, and its closing run is bounded by the next
        # separator or the end of the core (automator v9,
        # F-V9-1/F-V9-2). This is the same recognition, widened
        # from "the last plausible value" to "each dressing-led
        # segment"; the split's acceptance and the exemption are
        # untouched, as with the fallback above.
        for seg_start, seg_end in _dressing_led_segments(text[i:j + 1]):
            sstart = i + seg_start
            send = i + seg_end
            k = sstart
            while k < send and _is_edge_dressing(chars[k]):
                edge[k] = True
                k += 1
            k = send - 1
            while k >= sstart and _is_edge_dressing(chars[k]):
                edge[k] = True
                k -= 1
        # The segment notion above still enumerates its
        # separators; the edge is a PROPERTY, not a list. An Lm
        # run whose flank touches a separator by property — any
        # character that is not a word character (see
        # ``_is_word_char``) — or a core end opens or closes a
        # segment behind that separator, whatever it is (``/``,
        # ``|``, ``?``, ``#``, ``_``, brackets, a backtick, …),
        # and is an edge run: ``_separator_edge_lm_spans``
        # recognizes exactly those runs (automator v10-bis,
        # F-V10BIS-1). Every separator of the enumerated class
        # is a non-word character, so this recognition subsumes
        # the Lm effect of the segment spans above; an Lm
        # flanked by word characters on both sides — the
        # apostrophe of ``donʼt`` behind any separator too
        # (``x;donʼt``, ``x:donʼt``) — is in no span and is
        # never folded. The flanks are EFFECTIVE: a combining
        # mark interposed on a side of the run is skipped to
        # the character it dresses, so a mark on a separator
        # cannot shield the run, and a mark on a letter cannot
        # open it either (automator v11, F-V11-1).
        for lm_start, lm_end in _separator_edge_lm_spans(text[i:j + 1]):
            for k in range(i + lm_start, i + lm_end):
                edge[k] = True
    out: list[str] = []
    for i, ch in enumerate(chars):
        category = unicodedata.category(ch)
        if _is_digit_char(ch) or category in ("Mn", "Me", "Mc", "Cf"):
            # Format characters (category Cf — ZWJ, ZWNJ, ZWSP,
            # FEFF, SHY, WJ) fold to digit-class noise exactly as
            # marks do: inside a token they are invisible glue, and
            # left standing they split every brand skeleton while
            # remaining perfectly legible (panel v2, A1-F2). The
            # fold is length-preserving and the sanitizer splices
            # the original text, so an innocent Cf inside a word
            # of another language is never rewritten — the fold
            # can only matter where a brand skeleton follows.
            out.append("0")
        elif category in ("Pd", "Pc") or ch == "\u2212":
            # Every dash punctuation (category Pd, by category —
            # not the U+2010–U+2015 range the gap classes used to
            # enumerate, panel v2 A2-F2), the minus sign U+2212
            # (category Sm, the one sign the evidence accredits)
            # and every connector punctuation (category Pc — the
            # underscore above all: Pc is a separator by property
            # in this module's model, panel v2 A1-F3) fold to the
            # ASCII hyphen: a non-word character of the same
            # length, so ``\\b`` anchors, stem components and gap
            # classes all judge Pc/Pd exactly as the model
            # declares. ``my_hermes`` folds to ``my-hermes`` and
            # ``upstream developers\\uff0dresearch`` loses its
            # residue.
            out.append("-")
        elif category in _QUOTE_DRESSING_CATEGORIES \
                and ch not in _QUOTE_FOLD_EXCEPTIONS:
            # The quote family folds to the straight quote
            # wherever it sits (see the docstring and
            # ``_QUOTE_DRESSING_CATEGORIES``): all its members
            # are non-word characters, so the fold preserves
            # every boundary and can only matter where a brand
            # skeleton follows. The structural members are
            # excepted (``_QUOTE_FOLD_EXCEPTIONS``): they keep
            # their identity inside a token and fold under
            # the next branch at an edge, like the rest of the
            # dressing set.
            out.append("'")
        elif edge[i] and category in _EDGE_DRESSING_CATEGORIES \
                and (ch not in _QUOTE_FOLD_EXCEPTIONS or leading[i]):
            # The rest of the dressing set at an edge: Lm (the
            # standing v6 fold — a word character, folded only
            # here, where it can only be dressing) and Sm/So
            # (structural inside a token, dressing at an edge).
            # The structural exceptions of the quote family
            # reach this branch too, but fold only in a token's
            # LEADING run: a separator heading a token can only
            # be dressing, while the structural one is flanked
            # by the operands it separates — a trailing or
            # internal separator in innocent prose (the comma
            # and colon of ``at noon, plain prose: nothing
            # here``) is pinned byte-for-byte since the v10
            # round and keeps its identity here.
            out.append("'")
        else:
            out.append(ch)
    return "".join(out)


def _sub_on_folded_form(pattern: re.Pattern[str], repl: str, text: str) -> str:
    """Substitute ``pattern`` matches judged on the judgeable normal
    form, splicing the replacements into the ORIGINAL text. Because the
    fold preserves length, spans found in the folded form are spans of
    the original; digit glyphs, marks and dressing outside a match are
    never rewritten, so innocent text stays byte-for-byte identical."""
    folded = _fold_judgeable_form(text)
    pieces: list[str] = []
    last = 0
    for match in pattern.finditer(folded):
        pieces.append(text[last:match.start()])
        pieces.append(repl)
        last = match.end()
    if not pieces:
        return text
    pieces.append(text[last:])
    return "".join(pieces)


def _leading_digit_run(component: str) -> int:
    """Length of the component's leading digit run, counting ASCII
    digits, category-Nd digits and the category-No digit glyphs
    (superscripts, subscripts and family) — by category, via the one
    shared criterion ``_is_digit_char``."""
    run = 0
    for ch in component:
        if _is_digit_char(ch):
            run += 1
        else:
            break
    return run


_KEY_VALUE_KEY_RE = re.compile(r"[A-Za-z0-9_.\-]+")


def _key_value_split(core: str) -> tuple[str, int] | None:
    """Split a token core at its ``key=value`` assignment, returning
    ``(key, value_start)`` — the key and the offset within ``core``
    where the value begins — or ``None`` when the core is not a
    ``key=value`` assignment with a plain config key and a non-empty
    value. This is the ONE notion of where a ``key=value`` value
    begins and what its edges are, shared by the exemption judgment
    (which strips the value's own edges and judges the bare name)
    and by the judgeable form (which computes its edge runs over
    the same value span), so the surfaces cannot disagree about
    the value's edges (automator v7, F-V7-1). The exemption
    consumes this split alone; the judgeable form additionally
    falls back to ``_value_edge_offset`` for edge recognition
    when this split rejects (automator v8, F-V8-1)."""
    if "=" not in core:
        return None
    key, _, value = core.rpartition("=")
    if not value or _KEY_VALUE_KEY_RE.fullmatch(key) is None:
        return None
    return key, len(core) - len(value)


def _value_edge_offset(core: str) -> int | None:
    """Offset where a plausible ``key=value`` value begins, for
    EDGE RECOGNITION in the judgeable form only, when
    ``_key_value_split`` rejects the split. The split's acceptance
    condition is the exemption's semantics and does not move; but
    a rejected split — the value itself contains ``=``
    (``file=ʼhermes-agent=v2.txtʼ``), the key carries a ``/``
    (``dir/file=ʼhermes-agent.txtʼ``), assignments nest
    (``a=file=ʼnousʼ``) — leaves the value with no edges at all,
    and a word-character dressing (an Lm) at its opening then
    denies every pattern its ``\\b`` while the true-quote twin,
    which needs no split to yield its boundary, is judged
    (automator v8, F-V8-1). A value edge is plausible where a
    value could open: just after the LAST ``=`` of the core whose
    value is non-empty and opens with edge dressing (by category,
    the one shared ``_is_edge_dressing``). Returns that offset,
    or ``None`` when no ``=`` of the core opens such a value.
    The exemption judgment never consumes this: it only tells
    the judgeable form where a rejected value's edges are."""
    offset: int | None = None
    for idx, ch in enumerate(core):
        if ch != "=":
            continue
        value = core[idx + 1:]
        if value and _is_edge_dressing(value[0]):
            offset = idx + 1
    return offset


# The intra-token separators that bound a segment for edge
# recognition: the assignment ``=`` and the separators the
# automator-v9 evidence accredits (``;``, ``&``, ``,``, ``:``).
# A dressing run that opens a segment behind any of them is an
# edge run, judged by the one shared ``_is_edge_dressing``.
_SEGMENT_SEPARATORS = frozenset("=;&,:")


# The members of the quote family (``_QUOTE_DRESSING_CATEGORIES``)
# that the module itself uses as STRUCTURE, not dressing, and
# that therefore keep their identity inside a token in the
# judgeable form: the domain separator (the full stop, a
# literal of the brand patterns below), the path separator
# (the solidus — a slash-headed token is an absolute path,
# which the gate drops as operator data before any folding,
# so the sanitizer's form must not fold it either), and every
# segment separator that belongs to the family. The set is
# derived from the module's own separator inventory, not
# enumerated by glyph: a future separator joins it by joining
# ``_SEGMENT_SEPARATORS``. In the fold they keep their
# identity everywhere except a token's leading run, where a
# separator can only be dressing: the structural one is
# flanked by the operands it separates, and a trailing or
# internal separator in innocent prose is pinned
# byte-for-byte since the v10 round.
_QUOTE_FOLD_EXCEPTIONS = frozenset({".", "/"}) | frozenset(
    ch
    for ch in _SEGMENT_SEPARATORS
    if unicodedata.category(ch) in _QUOTE_DRESSING_CATEGORIES
)


def _dressing_led_segments(core: str) -> list[tuple[int, int]]:
    """The ``[start, end)`` spans of the segments of ``core`` that
    open with edge dressing (by category, the one shared
    ``_is_edge_dressing``), where a segment is a maximal run of
    the core bounded by intra-token separators (see
    ``_SEGMENT_SEPARATORS``) or by the core's own ends. Edge
    RECOGNITION in the judgeable form only, like
    ``_value_edge_offset`` — but covering EVERY dressing-led
    segment, not only the value behind the last plausible ``=``:
    the v9 fallback pointed past a brand sitting in an earlier
    dressing-led segment when a later segment also opened with
    dressing (``file=ʼhermes-agent=ʼnotes.txtʼ``), and it saw no
    segment at all behind another separator
    (``x;ʼhermes-agent.txtʼ``, ``x=1&ʼnousʼ``) (automator v9,
    F-V9-1/F-V9-2). A segment that does not open with dressing is
    not returned: its characters are inside the token, exactly
    like the internal apostrophe of ``donʼt`` behind a separator
    (``x;donʼt``), and are never folded. The exemption judgment
    never consumes this: it only tells the judgeable form where
    a segment's edges are."""
    spans: list[tuple[int, int]] = []
    seg_start = 0
    for idx in range(len(core) + 1):
        if idx == len(core) or core[idx] in _SEGMENT_SEPARATORS:
            if seg_start < idx and _is_edge_dressing(core[seg_start]):
                spans.append((seg_start, idx))
            seg_start = idx + 1
    return spans


def _is_word_char(ch: str) -> bool:
    """Whether ``ch`` is a word character, by Unicode property:
    a letter (category L*), a number (N*), or a combining mark
    (M*) — a mark continues the character it dresses, so the
    flank it presents is that character's. Every other
    character — punctuation of every subcategory (connector
    punctuation ``_`` included), symbols, separators, control
    characters — is NOT a word character: it is a separator by
    property. This is the ONE definition of the separator
    property for edge recognition; no separator is enumerated
    anywhere in it (automator v10-bis, F-V10BIS-1)."""
    return unicodedata.category(ch)[0] in "LMN"


def _is_mark_char(ch: str) -> bool:
    """Whether ``ch`` is a combining mark (category M*): a
    character that is never autonomous — it continues the
    character it dresses (see ``_is_word_char``)."""
    return unicodedata.category(ch)[0] == "M"


def _left_effective_flank(core: str, idx: int) -> str | None:
    """The character that effectively flanks the left of
    position ``idx``: the first non-mark character reached by
    skipping the combining marks interposed immediately before
    ``idx`` — the marks dress THAT character, so the flank they
    present is its — or ``None`` when the marks run out at the
    start of the core (their base is the core end itself)."""
    pos = idx - 1
    while pos >= 0 and _is_mark_char(core[pos]):
        pos -= 1
    return core[pos] if pos >= 0 else None


def _right_effective_flank(core: str, end: int) -> str | None:
    """The character that effectively flanks the right of
    position ``end``: the first non-mark character reached by
    skipping the combining marks interposed immediately after
    ``end`` — the marks dress the character before them, so
    looking through them the flank is what follows them — or
    ``None`` when the marks run out at the end of the core."""
    pos = end
    while pos < len(core) and _is_mark_char(core[pos]):
        pos += 1
    return core[pos] if pos < len(core) else None


def _left_effective_flank_pos(core: str, idx: int) -> int:
    """Position of the left effective flank of ``idx`` (see
    ``_left_effective_flank``), or ``-1`` at the core start."""
    pos = idx - 1
    while pos >= 0 and _is_mark_char(core[pos]):
        pos -= 1
    return pos


def _right_effective_flank_pos(core: str, end: int) -> int:
    """Position of the right effective flank of ``end`` (see
    ``_right_effective_flank``), or ``len(core)`` at the core end."""
    pos = end
    while pos < len(core) and _is_mark_char(core[pos]):
        pos += 1
    return pos


def _is_quoted_isolated_letter(core: str, pos: int, away: int) -> bool:
    """Whether ``core[pos]`` is a letter (category L*) standing
    ALONE as quoted dressing: immediately adjacent to the Lm run
    it flanks (no mark interposed), with edge dressing — or a
    core end — on its other side (``file=ʼ中ʼhermes-agent=v2.txtʼ``:
    the single Lo letter sits between two dressing glyphs and is
    part of no word). Such a letter presents a separator flank,
    exactly as a true quote in its place does (panel v2, the Lo
    variant of the mark-after-dressing frontier). A letter that
    begins or continues a real word is NOT isolated: ``lʼagent``
    (the letter's other side is the ``=`` of its token and the
    run's other side is a word), a Lo word of two or more letters,
    and a letter glued to the brand itself all keep presenting a
    word character."""
    if pos < 0 or pos >= len(core):
        return False
    if unicodedata.category(core[pos])[0] != "L":
        return False
    if away < 0 or away >= len(core):
        return False
    # The other side must be DRESSING proper — a quote-family
    # glyph — not an intra-token separator: the ``=`` in
    # ``note=lʼagent`` is category Sm (dressing by category)
    # but it is the assignment separator, and the letter before
    # an internal Lm there begins a real word.
    return _is_edge_dressing(core[away]) and core[away] not in _SEGMENT_SEPARATORS


def _separator_edge_lm_spans(core: str) -> list[tuple[int, int]]:
    """The ``[start, end)`` spans of the Lm runs of ``core``
    that are edge runs BY PROPERTY: a maximal run of Lm
    characters is an edge run when either of its EFFECTIVE
    flanks touches a separator — a character that is not a word
    character (see ``_is_word_char``), whatever it is — or a
    core end. Such a run opens a segment behind that
    separator (``x/ʼhermes-agent.txtʼ``, ``dir/ʼnousʼ``, an
    Lm behind ``|``, ``?``, ``#``, ``_``, a bracket or a
    backtick, and every separator of the enumerated segment
    class alike), or closes a segment in front of one — the
    position a true quote yields its ``\\b`` in, so the
    dressed form is judged exactly as its twin. An Lm run
    flanked by word characters on BOTH sides is inside a
    word — the apostrophe of ``donʼt`` or ``lʼagent``, also
    behind a separator (``x;donʼt``, ``x:donʼt``) — and is
    never returned. Edge RECOGNITION in the judgeable form
    only, like ``_dressing_led_segments``: the exemption
    judgment never consumes this.

    The flank is EFFECTIVE, not immediate: a combining mark
    interposed on a side of the run is skipped, because a mark
    continues the character it dresses, so the flank it
    presents is that character's (the rationale ``_is_word_char``
    already declares). A mark on a separator — between the
    separator and an opening run, between a closing run and a
    separator or a core end, or at the very start of the core,
    where the mark's base is the core end itself — presents a
    separator and cannot launder the run into an internal one;
    a mark on a letter or a digit keeps presenting a word
    character, so the ``donʼt`` principle is untouched (a mark
    on the closing run itself, with a letter behind the mark,
    is internal for the same reason). One shared effective-
    flank rule (``_left_effective_flank`` /
    ``_right_effective_flank``) judges every position — opening,
    closing, core start and core end alike (automator v11,
    F-V11-1)."""
    spans: list[tuple[int, int]] = []
    idx = 0
    while idx < len(core):
        if unicodedata.category(core[idx]) != "Lm":
            idx += 1
            continue
        end = idx + 1
        while end < len(core) and unicodedata.category(core[end]) == "Lm":
            end += 1
        lpos = _left_effective_flank_pos(core, idx)
        left = core[lpos] if lpos >= 0 else None
        opens = (
            left is None
            or not _is_word_char(left)
            or (lpos == idx - 1 and _is_quoted_isolated_letter(core, lpos, lpos - 1))
        )
        rpos = _right_effective_flank_pos(core, end)
        right = core[rpos] if rpos < len(core) else None
        closes = (
            right is None
            or not _is_word_char(right)
            or (rpos == end and _is_quoted_isolated_letter(core, rpos, rpos + 1))
        )
        if opens or closes:
            spans.append((idx, end))
        idx = end
    return spans


def _is_exempt_token(token: str) -> bool:
    core = _strip_token_edges(str(token))
    if not core:
        return False
    # A filename used as a ``key=value`` config value (``file=hermes.txt``)
    # is still a filename: judge the value, not the dressing. The dressing
    # does not launder provenance — a construction name behind ``key=``
    # (``file=hermes-agent.txt``) is judged by the same stem rule and
    # stays blocked (automator v4, F-V4-5).
    split = _key_value_split(core)
    if split is not None:
        # The value may carry its own dressing — backticks or quotes
        # composed with the ``key=`` prefix (``file=`hermes.txt```,
        # ``file='hermes.txt'``): strip it and judge the bare name.
        # The composed dressing does not launder provenance — the
        # stem rule still rejects a dressed construction
        # (``file=`hermes-agent.txt``` stays blocked) (automator v5,
        # F-V5-3).
        core = _strip_token_edges(core[split[1]:])
        if not core:
            return False
    low = core.lower()
    if "/" in low or "\\" in low:
        parts = [p for p in re.split(r"[/\\]", low) if p]
        if not parts:
            return False
        # The last component is a filename with edges of its own:
        # strip them before the stem rule, exactly as the token's
        # and the value's edges are stripped above, so a dressed
        # operator filename behind a path separator
        # (``path=dir/ʼhermes.txt``) is judged as its true-quote
        # twin is. The stem rule itself does not move: a dressed
        # construction behind the same separator
        # (``dir/ʼhermes-agent.txtʼ``) still fails it and stays
        # provenance (automator v8 innocent, restored in v11 when
        # the property fold made the dressed form visible).
        stem = _strip_extension_chain(_strip_token_edges(parts[-1]))
        if stem is None:
            return False
        # A brand-named directory offers the exemption only to a
        # final component that is NOT itself a brand construction
        # (panel v2, A1-F1/A2-F1): the final component is judged
        # against BOTH constructions — the hermes stem
        # construction and the nous/nousresearch constructions —
        # and a construction stays provenance under any directory
        # (``hermes/hermes-agent.txt``, ``hermes/nous.txt``,
        # ``x/hermes/hermes2agent.txt``). The directory + final
        # composition ``hermes/agent`` is the glued construction
        # across the separator and is judged the same. Innocent
        # operator files under a brand directory
        # (``data/hermes/x.txt``, ``hermes/notes.txt``) keep the
        # exemption, as declared since v3.
        if _stem_is_brand_construction(stem):
            return False
        if stem == "agent" and "hermes" in parts[:-1]:
            return False
        return _stem_is_exempt(stem) or "hermes" in parts[:-1]
    stem = _strip_extension_chain(low)
    return stem is not None and _stem_is_exempt(stem)


def _protect_exempt_tokens(text: str) -> tuple[str, list[str], str]:
    # Placeholders are UNFORGEABLE (panel v2, A1-F7): each call
    # mints a fresh random nonce and only placeholders carrying
    # THIS call's nonce are restorable. A literal
    # ``\x00EXEMPT0\x00`` already present in the input carries
    # no nonce, so it can never cash out as an emitted exempt
    # token — and, carrying no provenance either, it survives
    # byte-for-byte like any other operator text.
    nonce = os.urandom(8).hex()
    saved: list[str] = []

    def _repl(match: re.Match) -> str:
        token = match.group(0)
        if _is_exempt_token(token):
            saved.append(token)
            return f"\x00EXEMPT{len(saved) - 1}-{nonce}\x00"
        return token

    return re.sub(r"\S+", _repl, str(text)), saved, nonce


def _restore_exempt_tokens(text: str, saved: list[str], nonce: str) -> str:
    if not saved:
        return text
    pattern = re.compile(r"\x00EXEMPT(\d+)-" + re.escape(nonce) + r"\x00")
    return pattern.sub(
        lambda m: saved[int(m.group(1))] if int(m.group(1)) < len(saved) else m.group(0),
        text,
    )


# Provenance patterns. The brand is matched after collapsing the separator
# class (whitespace and the hyphen the judgeable form makes of every
# Pd/Pc — dashes and connector punctuation by CATEGORY, panel v2
# A2-F2/A1-F3; no dash range is enumerated anywhere) and glued
# digits/camel, so
# the set is a normalization, not a list of spellings (automator v2,
# A1-F2/A2-F4): ``hermes_agent``, ``HERMES_AGENT``, ``hermes2agent``,
# ``NousResearch`` and ``nousresearch.<any TLD>`` are all covered, while
# innocent words and filenames that merely contain the brand as a substring
# (``hermesville``, ``hermes_notes.txt``) do not trip the gate (A1-F3/A2-F5).
# The separator/digit gap is normalized on BOTH sides of the digit, so the
# separator-before-digit family (``hermes_2_agent``, ``hermes_2``) is the
# same construction, not a new spelling (automator v3, F-A).
_SEP_CLASS = r"[\s\-_'’ʼˈ]"
# Normalization gap: between the brand and its suffix, any interleaving of
# separators and digits is the same construction (``hermes2agent``,
# ``hermes_2_agent``, ``hermes_2agent``, ``hermes_-agent``). Detection
# collapses that gap — the token is judged on its normalized form — instead
# of enumerating spellings, and the gate and the sanitizer share this one
# class so they cannot disagree (automator v3, F-A/F-B).
# Digits in the brand constructions are judged by Unicode CATEGORY on the
# judgeable normal form (see ``_fold_judgeable_form``): every character of
# category Nd or No has become an ASCII digit there, so ``\d`` in the
# classes below denotes exactly the category digits — ASCII, Nd and the
# whole of No (superscripts, subscripts, circled, parenthesized, dingbat
# and fraction glyphs alike). The v5 correction instead enumerated glyph
# ranges of category No inside the class, and every unlisted subfamily
# crossed both surfaces (automator v5, F-V5-1); ranges are not the
# category, so nothing is enumerated here.
_DIGIT_CLASS = r"\d"
# The modifier letters of the gap classes below (their Lm
# members), derived from the Unicode table at import time:
# the category is the class and no glyph is enumerated — the
# discipline the module already keeps for digits (categories
# Nd/No behind ``\d`` on the judgeable form) and for the
# quote family (folded by category in
# ``_fold_judgeable_form``). An Lm inside a token stands as
# itself in the judgeable form — the fold folds an Lm only
# at a token edge, to the straight quote the classes already
# carry — so an Lm sitting in the gap is judged only if the
# class itself carries the whole category. The two glyphs
# the classes used to list (U+02BC, U+02C8) left their
# unlisted sisters outside the one class the v17 round
# declared shared by both brands: U+02BB crossed the gap of
# Hermes and Nous alike and U+02B9 crossed the Nous gap,
# while U+02B9 in the Hermes gap was caught by the suffix
# machinery instead — the same glyph judged differently by
# brand inside the shared class (automator v17, F-V17-1).
_GAP_LM_FRAGMENT = "".join(
    f"\\u{cp:04x}" if cp <= 0xFFFF else f"\\U{cp:08x}"
    for cp in range(0x110000)
    if unicodedata.category(chr(cp)) == "Lm"
)
_BRAND_GAP_CLASS = r"[\s\-_\d.'\u2019" + _GAP_LM_FRAGMENT + "]"


# The flexible skeleton discipline, shared by BOTH brand words
# (panel v2, A1-F2): between a skeleton's letters, bounded noise
# may be interleaved — digit-class noise (digits, and the marks
# and Cf the judgeable form folds to ``0``), apostrophes (Po, and
# the Lm apostrophes U+02BC/U+02C8/U+02B9 that the fold leaves
# standing inside a token) and the hyphen the fold makes of every
# Pd/Pc — and at most one letter may be REPLACED by such noise
# (the substitution budget ``_flex_word`` has always allowed
# Nous). ``her{Mn}mes``, ``h3rmes``, ``her-mes`` and
# ``hermesʼagent`` are the hermes skeleton under this discipline,
# exactly as ``n0us`` was the Nous one; a bare noise run is never
# the word, and innocent words (``hermesville`` — a letter, not
# noise, follows the skeleton) stay outside.
_FLEX_NOISE = "[\\d'\\u2019\\u02bc\\u02c8\\u02b9\\u02ca-]"
# The interleave class WITHOUT the digit: what may ride along
# with a digit-for-letter substitution (a dressed or hyphenated
# leet digit) without spending digit budget.
_FLEX_NOISE_NODIGIT = "['\\u2019\\u02bc\\u02c8\\u02b9\\u02ca-]"


def _flex_roles(word: str) -> list[tuple[str, ...]]:
    """The substitution discipline of one skeleton, as role plans:
    one tuple of per-slot roles (``"lit"`` the letter itself,
    ``"gen"`` the letter replaced by generic noise, ``"dig"``
    the letter replaced by a digit) per admitted rendering.

    The ledger is SINGLE (automator v14, F-V14-3): every
    substitution of any class discounts from the one budget of
    HALF the skeleton, so the skeleton stays majority-literal,
    and the generic class additionally keeps its standing cap
    of ONE (a letter replaced by apostrophe/hyphen noise
    exhausts at one — two generic substitutions, ``h'rm's``,
    are a different, innocent spelling, adjudicated in the v14
    round). The admitted families:

    - the plain word (every slot literal);
    - exactly one generic substitution — a single DIGIT
      substitution rides this family too, its noise class
      including digits (``h3rmes``, ``n0us``);
    - digit substitutions in any subset of size 2..budget
      (``h3rm3s``, ``h3rm35``, ``n0u5`` — automator v13,
      F-V13-1);
    - MIXED renderings, new in this round: exactly one generic
      substitution plus digit substitutions, the TOTAL inside
      the same budget (``h3rm's``, ``h'rm3s``). Before this
      round the budgets were kept per class and their
      composition evaded every surface.
    """
    n = len(word)
    budget = n // 2
    plans: list[tuple[str, ...]] = [("lit",) * n]
    for i in range(n):
        roles = ["lit"] * n
        roles[i] = "gen"
        plans.append(tuple(roles))
    for count in range(2, budget + 1):
        for subs in itertools.combinations(range(n), count):
            roles = ["lit"] * n
            for i in subs:
                roles[i] = "dig"
            plans.append(tuple(roles))
    for g in range(n):
        others = [i for i in range(n) if i != g]
        for count in range(1, budget):
            for subs in itertools.combinations(others, count):
                roles = ["lit"] * n
                roles[g] = "gen"
                for i in subs:
                    roles[i] = "dig"
                plans.append(tuple(roles))
    return plans


def _flex_slot(
    letter: str,
    role: str,
    *,
    trailing: bool,
    last: bool,
    plain: bool,
    gen_may_vanish: bool = False,
) -> str:
    """The regex fragment for one skeleton slot under ``role``.
    A generic substitution is noise-plus; a digit substitution
    is a digit plus digit-free noise (a dressed leet digit
    spends no further budget); a literal letter carries
    trailing interleave noise — except the plain rendering's
    last letter, which stays bare in both forms, and any last
    letter in the non-trailing form (see ``_flex_word``).
    ``gen_may_vanish`` is the skills surface's own adaptation
    (see ``_flex_word``): there, and only there, a generic
    substitution may render as the empty string."""
    if role == "gen":
        return _FLEX_NOISE + ("*" if gen_may_vanish else "+")
    if role == "dig":
        return r"\d" + _FLEX_NOISE_NODIGIT + "*"
    if last and (plain or not trailing):
        return re.escape(letter)
    return re.escape(letter) + _FLEX_NOISE + "*"


def _flex_word(
    word: str, *, trailing: bool = True, leading_generic_may_vanish: bool = False
) -> str:
    """Regex judging a brand word on its folded skeleton: noise
    (see ``_FLEX_NOISE``) may be interleaved between its letters,
    and the skeleton may carry substitutions under the SINGLE
    ledger of :func:`_flex_roles` — at most one generic
    substitution (``N0us``, ``Researc2h``, ``h3rmes``,
    ``herʼmes`` — automator v5, F-V5-2; panel v2, A1-F2),
    digit substitutions up to half the skeleton (``h3rm3s``,
    ``h3rm35``, ``n0u5`` — automator v13, F-V13-1), or one
    generic plus digits inside that same budget (``h3rm's`` —
    automator v14, F-V14-3). Requiring the skeleton to stay
    majority-literal keeps a bare digit run from being the
    word (``2024 research`` is not the construction).

    ``leading_generic_may_vanish`` serves ONE consumer, the
    skills surface (``_skill_name_is_construction``): that
    surface judges the SQUEEZED form of a name, and squeezing
    deletes separator-class noise outright, so a heading
    skeleton whose first letter was replaced by such noise
    (``'ermes-agent``) reaches the flex discipline with the
    first slot's noise already gone — rendered empty. The
    flag lets exactly that slot's generic substitution render
    empty, on that surface only; prose never sets it, because
    in prose the noise is physically present and is judged
    as present (automator v15, F-V15-2)."""
    # The trailing allowance is digit-class noise only (digits,
    # and the marks/Cf the fold makes ``0``): apostrophe-class
    # noise after the last letter belongs to the GAP classes,
    # and letting the skeleton eat it would extend sanitizer
    # replacement spans past the twin's (v9 modulo-dressing
    # parity).
    tail = r"\d*" if trailing else ""
    alternatives = []
    for roles in _flex_roles(word):
        plain = all(role == "lit" for role in roles)
        parts = []
        for j, (ch, role) in enumerate(zip(word, roles)):
            parts.append(
                _flex_slot(
                    ch,
                    role,
                    trailing=trailing,
                    last=j == len(word) - 1,
                    plain=plain,
                    gen_may_vanish=leading_generic_may_vanish and j == 0,
                )
            )
        alternatives.append(r"\d*" + "".join(parts) + (tail if plain else ""))
    return "(?:" + "|".join(alternatives) + ")"



# The two constructions share ONE gap discipline (automator
# v16, F-V16-2): between a brand skeleton and its suffix, any
# interleaving of separators and digits — and the dot that
# segments a domain (``nous2.research.com``, also inside
# ``team@…`` — automator v5, F-V5-2) — is the same
# construction. The dot stood only in the Nous class, so the
# split Hermes construction with a dot gap (``her mes.agent``)
# crossed both prose surfaces while its Nous twin was caught.
# A standalone brand word is already provenance under the
# gate's own bare rules, so the dot in this gap admits no
# prose the module did not already judge: it can only matter
# where the suffix follows, and skeleton + dot + suffix IS
# the construction. ``_BRAND_GAP_CLASS`` and
# ``_NOUS_GAP_CLASS`` are the same class from this round on;
# they keep their separate names because each is composed
# into its own brand's patterns.
def _split_flex_alternatives(word: str, lowercase_fragment: str | None = None) -> list[str]:
    """Every split rendering of ``word``: the SAME substitution
    discipline as the unsplit skeleton (:func:`_flex_roles`,
    one ledger — automator v14, F-V14-2: before this round the
    split alternatives were plain letters only, so a
    substitution inside a fragment crossed the prose whole
    while skills, which squeezes separators, caught it), with
    a whitespace boundary admitted between fragments. The
    split skeleton remains the flexible skeleton's limit form
    — the separator the skills surface already squeezes away —
    so prose judges the same composition when the construction
    suffix follows (automator v13, F-V13-2).

    The boundary itself is a whitespace RUN (``\\s+``), not
    one simple separator (automator v14, F-V14-1): the gate
    judges the prose after ``_prose_outside_absolute_paths``,
    whose split/join collapses every run to one space, so a
    pattern demanding exactly one ``\\s`` left the sanitizer
    returning ``her  mes agent`` byte-identical — blocked by
    the gate, uncleanable, incoherent. The sanitizer consumes
    the same form the gate judges (the F-V13-3/F-V13-5
    coherence root, applied to the split family).

    Two boundary disciplines, one per brand doctrine:

    - Without ``lowercase_fragment`` (Hermes): ONE designated
      first boundary carries the run (``\\s+``); any later
      boundary is a run-or-nothing (``\\s*``). Every
      partition of the skeleton is admitted — choosing its
      first boundary as the designated one renders it — and
      the admitted set is exactly the non-empty boundary
      subsets.
    - With ``lowercase_fragment`` (Nous): every partition is
      enumerated with a run at EVERY boundary, and the
      partition whose final fragment is exactly that fragment,
      with all its slots literal, renders the fragment as one
      case-pinned solid token (``(?-i:us)``): the case is the
      only property separating ``no us research`` from ``no US
      research``, and the pin holds whenever the final fragment
      is the bare token, whatever substitutions the earlier
      fragments carry (``n0 us research`` is the construction;
      ``n0 US research`` stays innocent — the F-V14-2 extension
      of the F-V13-2 pin).
    """
    n = len(word)
    frag_len = len(lowercase_fragment) if lowercase_fragment else 0
    alts: list[str] = []
    for roles in _flex_roles(word):
        rendered = [
            _flex_slot(ch, role, trailing=True, last=False, plain=False)
            for ch, role in zip(word, roles)
        ]
        if lowercase_fragment is None:
            for first in range(n - 1):
                parts = []
                for idx, part in enumerate(rendered):
                    if idx:
                        parts.append(r"\s+" if idx - 1 == first else r"\s*")
                    parts.append(part)
                alts.append("".join(parts))
        else:
            top = n - frag_len - 1  # boundary index opening the final fragment
            for mask in range(1, 1 << (n - 1)):
                pin = (
                    bool(mask & (1 << top))
                    and not mask & ~((1 << (top + 1)) - 1)
                    and all(role == "lit" for role in roles[n - frag_len:])
                )
                parts = []
                for idx, part in enumerate(rendered):
                    if idx == n - frag_len and pin:
                        parts.append(r"\s+(?-i:" + re.escape(lowercase_fragment) + ")")
                        break
                    if idx:
                        if mask & (1 << (idx - 1)):
                            parts.append(r"\s+")
                    parts.append(part)
                alts.append("".join(parts))
    return alts


def _split_construction(word: str, *, lowercase_fragment: str | None = None) -> str:
    """The split-skeleton pattern for ``word``. When
    ``lowercase_fragment`` names a fragment spelling that is
    ALSO a real innocent word in another case (``us`` the
    pronoun vs ``US`` the country adjective in ``no US
    research``), the alternative carrying that exact fragment
    as a whole token requires it in lowercase: the case is the
    only property that separates ``no us research`` (the split
    Nous construction) from ``no US research`` (an innocent
    English phrase), so the frontier is drawn there and
    declared, not swept (automator v13, F-V13-2 hard control;
    the pin's extension to substituted earlier fragments is
    automator v14, F-V14-2)."""
    return "(?:" + "|".join(_split_flex_alternatives(word, lowercase_fragment)) + ")"



_NOUS_GAP_CLASS = r"[\s\-_\d.'\u2019" + _GAP_LM_FRAGMENT + "]"
_NOUS_CONSTRUCTION = _flex_word("nous") + _NOUS_GAP_CLASS + "*" + _flex_word("research")
_HERMES_FLEX = _flex_word("hermes")

# The left edge of every brand pattern (automator v15,
# F-V15-2). A brand match opens at a word boundary, as it
# always has — and ALSO on the generic noise itself when that
# noise heads the token: a first letter replaced by non-word
# noise (``'ermes``, ``'er mes agent``, ``'ous``) has no ``\b``
# before it, because a boundary needs a word character on one
# side and the noise is none, so the whole class crossed every
# ``\b``-anchored surface while its digit twin (``3ermes``, a
# word character, its boundary intact) was caught. The edge is
# a UNION, not a replacement: ``\b`` already opens on the
# noise when a word character precedes it (``a'ermes`` was
# judged before this round, on the word-to-noise transition),
# and the added branch opens on the noise when a NON-word
# character (or the start of the string) precedes it. The only
# start still refused is inside a word — a word character on
# BOTH sides — which is exactly the discipline that keeps
# ``xhermes`` innocent. The added branch can only ever consume
# what the pattern's first slot admits (a generic
# substitution's noise run), so no other text becomes
# reachable through it.
_BRAND_LEFT = r"(?:\b|(?<!\w)(?=\W))"

# The split construction's suffix is composed from the same
# single source as everything else (automator v15, F-V15-1):
# the flexed suffix or the split suffix. Before this round
# the split patterns ended in the LITERAL suffix, so any
# admitted substitution in the second word — or the suffix's
# own partition — crossed the prose whole while skills, which
# squeezes separators and flexes both words, judged it; the
# unsplit spaced twin was covered only incidentally by the
# bare-token rule, and in the split form there is no bare
# token to lean on.
_SPLIT_SUFFIX_AGENT = "(?:" + _flex_word("agent") + "|" + _split_construction("agent") + ")"
_SPLIT_SUFFIX_RESEARCH = (
    "(?:" + _flex_word("research") + "|" + _split_construction("research") + ")"
)
_SPLIT_HERMES_AGENT = (
    _BRAND_LEFT + _split_construction("hermes") + _BRAND_GAP_CLASS + r"*" + _SPLIT_SUFFIX_AGENT
)
_SPLIT_NOUS_RESEARCH = (
    _BRAND_LEFT + _split_construction("nous", lowercase_fragment="us")
    + _NOUS_GAP_CLASS + r"*" + _SPLIT_SUFFIX_RESEARCH
)
_PROVENANCE_PATTERNS = (
    (re.compile(_SPLIT_HERMES_AGENT, re.IGNORECASE), "split hermes agent"),
    (re.compile(_SPLIT_NOUS_RESEARCH, re.IGNORECASE), "split nous research"),
    (re.compile(_NOUS_CONSTRUCTION + r"\.[a-z]{2,}", re.IGNORECASE), "nousresearch domain"),
    (re.compile(_NOUS_CONSTRUCTION, re.IGNORECASE), "nous research"),
    (re.compile(_BRAND_LEFT + _flex_word("nous") + _flex_word("research") + r"\b", re.IGNORECASE), "nousresearch"),
    (re.compile(_BRAND_LEFT + _flex_word("nous", trailing=False) + r"\b", re.IGNORECASE), "nous"),
    # The glued Hermes construction folds BOTH components, as the Nous
    # glued twin always did (automator v14, F-V14-4: ``hermesag3nt`` crossed
    # the prose while ``nousr3search`` was caught).
    (re.compile(_BRAND_LEFT + _HERMES_FLEX + _flex_word("agent") + r"\b", re.IGNORECASE), "hermesagent"),
    (re.compile(_BRAND_LEFT + _HERMES_FLEX + _BRAND_GAP_CLASS + r"*agent", re.IGNORECASE), "hermes agent"),
    (re.compile(_BRAND_LEFT + _HERMES_FLEX + _SEP_CLASS + r"*" + _DIGIT_CLASS, re.IGNORECASE), "hermes<digit>"),
    (re.compile(_BRAND_LEFT + _HERMES_FLEX + _DIGIT_CLASS + r"+", re.IGNORECASE), "hermes<digit>"),
    (re.compile(_BRAND_LEFT + _flex_word("hermes", trailing=False) + r"\b", re.IGNORECASE), "hermes"),
)

# Sanitizer rules judged on the judgeable normal form (applied via
# _sub_on_folded_form, in the chain order of sanitize_model_visible_text).
_NOUS_DOMAIN_SANITIZE_RE = re.compile(
    r"[^\s)\]>]*" + _NOUS_CONSTRUCTION + r"\.[a-z]{2,}[^\s)\]>]*", re.IGNORECASE
)
# The gate's Nous CONSTRUCTION pattern carries no left ``\b``
# (it blocks ``anous research``), so the sanitizer must see the
# construction with the same left discipline (automator v13,
# F-V13-5, the A1-F5 class by letter interposition): a letter
# run glued to the left of the skeleton is part of the judged
# token and is consumed with it — what the gate blocks can
# never leave the sanitizer intact. The bare word ``anous``
# (a real word, a seabird genus) WITHOUT the construction
# behind it matches nothing here: the construction — the
# ``research`` that follows — is what is consumed.
_NOUS_LETTER_PREFIX = r"[^\W\d_]*"
_NOUS_PROSE_SANITIZE_RE = re.compile(
    _NOUS_LETTER_PREFIX + _NOUS_CONSTRUCTION + r"[\w]*", re.IGNORECASE
)
_NOUS_SPLIT_SANITIZE_RE = re.compile(_SPLIT_NOUS_RESEARCH + r"[\w]*", re.IGNORECASE)
_HERMES_SPLIT_SANITIZE_RE = re.compile(_SPLIT_HERMES_AGENT + r"[\w]*", re.IGNORECASE)
# The bare-word rules live on the judgeable form too, so a dressed
# occurrence the gate blocks is one the sanitizer can clean
# (automator v6, F-V6-4 coherence).
_NOUS_GLUED_SANITIZE_RE = re.compile(
    _NOUS_LETTER_PREFIX + _flex_word("nous") + _flex_word("research") + r"\b", re.IGNORECASE
)
_NOUS_BARE_SANITIZE_RE = re.compile(_BRAND_LEFT + _flex_word("nous", trailing=False) + r"\b", re.IGNORECASE)
_HERMES_AGENT_NAME_SANITIZE_RE = re.compile(
    _BRAND_LEFT + _HERMES_FLEX + r"-agent(?:-[A-Za-z0-9_.-]+)?\b", re.IGNORECASE
)
_HERMES_AGENT_PHRASE_SANITIZE_RE = re.compile(_BRAND_LEFT + _HERMES_FLEX + r"\s+Agent\b", re.IGNORECASE)
_HERMES_GLUED_SANITIZE_RE = re.compile(_BRAND_LEFT + _HERMES_FLEX + _flex_word("agent") + r"\b", re.IGNORECASE)
_HERMES_BARE_SANITIZE_RE = re.compile(_BRAND_LEFT + _flex_word("hermes", trailing=False) + r"\b", re.IGNORECASE)
_HERMES_AGENT_SANITIZE_RE = re.compile(
    _BRAND_LEFT + _HERMES_FLEX + _BRAND_GAP_CLASS + r"*agent[\w]*", re.IGNORECASE
)
_HERMES_SEP_DIGIT_SANITIZE_RE = re.compile(
    _BRAND_LEFT + _HERMES_FLEX + _SEP_CLASS + r"*(?=" + _DIGIT_CLASS + r")", re.IGNORECASE
)
_HERMES_DIGIT_SANITIZE_RE = re.compile(_BRAND_LEFT + _HERMES_FLEX + r"(?=" + _DIGIT_CLASS + r")", re.IGNORECASE)

_ABSOLUTE_PATH_TOKEN = re.compile(r"^(?:[a-z]:[\\/]|/|~/|~\\|\\\\)", re.IGNORECASE)


def _prose_outside_absolute_paths(text: str) -> str:
    """Drop absolute-path tokens (POSIX or Windows) and exempt filename /
    relative-path tokens: filesystem paths are operator data, not
    provenance — a directory whose name merely contains "hermes" (scratch
    dirs, ``C:\\data\\hermes\\x.txt``) or a file named ``hermes.txt`` must
    not trip the gate. Relative references such as ``hermes/agent`` stay
    in the prose and are checked, because they read as provenance, not as
    a location on disk."""
    kept = []
    for token in str(text).split():
        if _ABSOLUTE_PATH_TOKEN.match(token):
            continue
        if _is_exempt_token(token):
            continue
        kept.append(token)
    return " ".join(kept)


def assert_rhodiz_model_context_clean(text: str, *, home: str | Path | None = None) -> None:
    if not is_rhodiz_product_mode(home):
        return
    # Judged on the same judgeable normal form the sanitizer uses,
    # so the two surfaces cannot disagree about what a digit, a mark
    # or a token edge is.
    prose = _fold_judgeable_form(_prose_outside_absolute_paths(text))
    leaks = [label for pattern, label in _PROVENANCE_PATTERNS if pattern.search(prose)]
    if leaks:
        logger.warning(
            "RHODIZ model-visible context blocked by clean-context gate: %s",
            ", ".join(leaks),
        )
        raise RuntimeError(
            "RHODIZ model-visible context leaked implementation provenance: "
            + ", ".join(leaks)
        )
