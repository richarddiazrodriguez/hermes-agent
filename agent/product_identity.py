from __future__ import annotations

import logging
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}
_INTERNAL_SKILL_TOKENS = (
    "hermes-agent",
    "inspecting-hermes",
    "nous research",
)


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
    lower = str(name or "").strip().lower()
    return bool(lower) and any(token in lower for token in _INTERNAL_SKILL_TOKENS)


def filter_internal_skill_prompt(text: str, *, home: str | Path | None = None) -> str:
    """Hide implementation-maintenance skills from RHODIZ's model-visible index."""
    if not text or not is_rhodiz_product_mode(home):
        return text
    kept: list[str] = []
    for line in text.splitlines():
        lower = line.lower()
        if any(token in lower for token in _INTERNAL_SKILL_TOKENS):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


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
    out, _exempt_saved = _protect_exempt_tokens(text)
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
    out = _sub_on_folded_form(_NOUS_PROSE_SANITIZE_RE, "upstream developers", out)
    # Glued camel form (automator v2): ``NousResearch`` with no separator.
    # The bare-word rules are judged on the judgeable form too: left on
    # the raw text they could not see dressed provenance the gate
    # blocks, and the two surfaces would disagree (automator v6,
    # F-V6-4 coherence).
    out = _sub_on_folded_form(_NOUS_GLUED_SANITIZE_RE, "upstream developers", out)
    out = _sub_on_folded_form(_NOUS_BARE_SANITIZE_RE, "upstream developers", out)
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
    return _restore_exempt_tokens(out, _exempt_saved)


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
    "eml", "ics", "mp3", "mp4", "wav", "mov",
})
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


def _stem_is_exempt(stem: str) -> bool:
    """Whether a filename stem names an operator file, not the brand.

    The bare brand (``hermes``) and the brand as one hyphen-separated
    component of a longer name (``my-hermes``, ``hermes-notes``) are
    filenames. A stem that is itself the brand construction — the brand
    followed by digits and/or ``agent`` (``hermes-agent``, ``hermes-2``,
    ``hermes-2-agent``, also as a component run: ``my-hermes-agent``) —
    stays provenance, extension or not.
    """
    if stem == "hermes":
        return True
    if "-" not in stem:
        return False
    parts = stem.split("-")
    if "hermes" not in parts:
        return False
    for i, part in enumerate(parts):
        if part != "hermes":
            continue
        # Judge the component tail that starts at the brand, skipping the
        # empty components a double hyphen leaves (``hermes--agent``).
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
            # year, which reads as a date stamp on an operator file
            # (``backup-hermes-2024``, ``hermes-2024-notes``), not as a
            # product version. A year that still carries ``agent``
            # behind it is the construction again.
            if nxt[run:].startswith("agent"):
                return False
            if run != 4:
                return False
            if len(tail) > 1 and tail[1].startswith("agent"):
                return False
    return True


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
    """
    chars = list(text)
    edge = [False] * len(chars)
    for match in re.finditer(r"\S+", text):
        start, end = match.start(), match.end()
        i = start
        while i < end and _is_edge_dressing(chars[i]):
            edge[i] = True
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
        if _is_digit_char(ch) or category in ("Mn", "Me", "Mc"):
            out.append("0")
        elif edge[i] and category == "Lm":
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
        left = _left_effective_flank(core, idx)
        opens = left is None or not _is_word_char(left)
        right = _right_effective_flank(core, end)
        closes = right is None or not _is_word_char(right)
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
        return _stem_is_exempt(stem) or "hermes" in parts[:-1]
    stem = _strip_extension_chain(low)
    return stem is not None and _stem_is_exempt(stem)


_EXEMPT_PLACEHOLDER_RE = re.compile(r"\x00EXEMPT(\d+)\x00")


def _protect_exempt_tokens(text: str) -> tuple[str, list[str]]:
    saved: list[str] = []

    def _repl(match: re.Match) -> str:
        token = match.group(0)
        if _is_exempt_token(token):
            saved.append(token)
            return f"\x00EXEMPT{len(saved) - 1}\x00"
        return token

    return re.sub(r"\S+", _repl, text), saved


def _restore_exempt_tokens(text: str, saved: list[str]) -> str:
    if not saved:
        return text
    return _EXEMPT_PLACEHOLDER_RE.sub(lambda m: saved[int(m.group(1))], text)


# Provenance patterns. The brand is matched after collapsing the separator
# class (whitespace, ``-``, ``_``, unicode dashes) and glued digits/camel, so
# the set is a normalization, not a list of spellings (automator v2,
# A1-F2/A2-F4): ``hermes_agent``, ``HERMES_AGENT``, ``hermes2agent``,
# ``NousResearch`` and ``nousresearch.<any TLD>`` are all covered, while
# innocent words and filenames that merely contain the brand as a substring
# (``hermesville``, ``hermes_notes.txt``) do not trip the gate (A1-F3/A2-F5).
# The separator/digit gap is normalized on BOTH sides of the digit, so the
# separator-before-digit family (``hermes_2_agent``, ``hermes_2``) is the
# same construction, not a new spelling (automator v3, F-A).
_SEP_CLASS = r"[\s\-_‐-―]"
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
_BRAND_GAP_CLASS = r"[\s\-_‐-―\d]"


def _flex_word(word: str) -> str:
    """Regex judging a brand word on its digit-folded skeleton: digits
    may be interleaved between its letters, and at most one letter may
    be replaced by digits (``N0us``, ``Researc2h`` — automator v5,
    F-V5-2). Requiring all-but-at-most-one letters literal keeps a bare
    digit run from being the word (``2024 research`` is not the
    construction)."""
    alternatives = [r"\d*".join(re.escape(ch) for ch in word) + r"\d*"]
    for i in range(len(word)):
        parts = []
        for j, ch in enumerate(word):
            parts.append(r"\d+" if j == i else re.escape(ch) + r"\d*")
        alternatives.append("".join(parts))
    return "(?:" + "|".join(alternatives) + ")"


# The Nous construction tolerates, between its two words, the shared
# gap class plus the dot that segments a domain (``nous2.research.com``,
# also inside ``team@…`` — automator v5, F-V5-2). A standalone ``nous``
# is already provenance under the gate's own ``\bnous\b`` rule, so the
# dot in this gap admits no prose the module did not already judge.
_NOUS_GAP_CLASS = r"[\s\-_‐-―\d.]"
_NOUS_CONSTRUCTION = _flex_word("nous") + _NOUS_GAP_CLASS + "*" + _flex_word("research")
_PROVENANCE_PATTERNS = (
    (re.compile(_NOUS_CONSTRUCTION + r"\.[a-z]{2,}", re.IGNORECASE), "nousresearch domain"),
    (re.compile(_NOUS_CONSTRUCTION, re.IGNORECASE), "nous research"),
    (re.compile(r"\bnousresearch\b", re.IGNORECASE), "nousresearch"),
    (re.compile(r"\bnous\b", re.IGNORECASE), "nous"),
    (re.compile(r"\bhermesagent\b", re.IGNORECASE), "hermesagent"),
    (re.compile(r"\bhermes" + _BRAND_GAP_CLASS + r"*agent", re.IGNORECASE), "hermes agent"),
    (re.compile(r"\bhermes" + _SEP_CLASS + r"*" + _DIGIT_CLASS, re.IGNORECASE), "hermes<digit>"),
    (re.compile(r"\bhermes" + _DIGIT_CLASS + r"+", re.IGNORECASE), "hermes<digit>"),
    (re.compile(r"\bhermes\b", re.IGNORECASE), "hermes"),
)

# Sanitizer rules judged on the judgeable normal form (applied via
# _sub_on_folded_form, in the chain order of sanitize_model_visible_text).
_NOUS_DOMAIN_SANITIZE_RE = re.compile(
    r"[^\s)\]>]*" + _NOUS_CONSTRUCTION + r"\.[a-z]{2,}[^\s)\]>]*", re.IGNORECASE
)
_NOUS_PROSE_SANITIZE_RE = re.compile(r"\b" + _NOUS_CONSTRUCTION + r"[\w]*", re.IGNORECASE)
# The bare-word rules live on the judgeable form too, so a dressed
# occurrence the gate blocks is one the sanitizer can clean
# (automator v6, F-V6-4 coherence).
_NOUS_GLUED_SANITIZE_RE = re.compile(r"\bNousResearch\b", re.IGNORECASE)
_NOUS_BARE_SANITIZE_RE = re.compile(r"\bnous\b", re.IGNORECASE)
_HERMES_AGENT_NAME_SANITIZE_RE = re.compile(
    r"\bhermes-agent(?:-[A-Za-z0-9_.-]+)?\b", re.IGNORECASE
)
_HERMES_AGENT_PHRASE_SANITIZE_RE = re.compile(r"\bHermes\s+Agent\b", re.IGNORECASE)
_HERMES_GLUED_SANITIZE_RE = re.compile(r"\bhermesagent\b", re.IGNORECASE)
_HERMES_BARE_SANITIZE_RE = re.compile(r"\bHermes\b", re.IGNORECASE)
_HERMES_AGENT_SANITIZE_RE = re.compile(
    r"\bhermes" + _BRAND_GAP_CLASS + r"*agent[\w]*", re.IGNORECASE
)
_HERMES_SEP_DIGIT_SANITIZE_RE = re.compile(
    r"\bhermes" + _SEP_CLASS + r"*(?=" + _DIGIT_CLASS + r")", re.IGNORECASE
)
_HERMES_DIGIT_SANITIZE_RE = re.compile(r"\bhermes(?=" + _DIGIT_CLASS + r")", re.IGNORECASE)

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
