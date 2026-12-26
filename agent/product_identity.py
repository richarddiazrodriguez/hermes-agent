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
    # ``internal-runtime.nousresearch.com`` (panel A1-F2).
    out = re.sub(r"[^\s)\]>]*nousresearch" + _DIGIT_CLASS + r"*\.[a-z]{2,}[^\s)\]>]*", "RHODIZ internal documentation", out, flags=re.IGNORECASE)
    out = re.sub(r"\bNous" + _BRAND_GAP_CLASS + r"*Research[\w]*", "upstream developers", out, flags=re.IGNORECASE)
    # Glued camel form (automator v2): ``NousResearch`` with no separator.
    out = re.sub(r"\bNousResearch\b", "upstream developers", out, flags=re.IGNORECASE)
    out = re.sub(r"\bNous\b", "upstream developers", out, flags=re.IGNORECASE)
    out = re.sub(r"\bhermes-agent(?:-[A-Za-z0-9_.-]+)?\b", "internal-runtime", out, flags=re.IGNORECASE)
    out = re.sub(r"\bHermes\s+Agent\b", "RHODIZ IA", out, flags=re.IGNORECASE)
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
    out = re.sub(r"\bhermes" + _BRAND_GAP_CLASS + r"*agent[\w]*", "internal-runtime", out, flags=re.IGNORECASE)
    # Separator before a bare digit (``hermes_2``, ``hermes__2024``): the
    # same normalized construction without the ``agent`` suffix.
    out = re.sub(r"\bhermes" + _SEP_CLASS + r"*(?=" + _DIGIT_CLASS + r")", "internal-runtime", out, flags=re.IGNORECASE)
    # Glued forms (panel A2-F4): ``hermesagent``, ``hermes2``, ``hermes/agent``.
    out = re.sub(r"\bhermesagent\b", "internal-runtime", out, flags=re.IGNORECASE)
    out = re.sub(r"\bhermes(?=" + _DIGIT_CLASS + r")", "internal-runtime", out, flags=re.IGNORECASE)
    out = re.sub(r"\bhermes/agent\b", "internal-runtime/agent", out, flags=re.IGNORECASE)
    out = re.sub(r"\bHermes\b", "RHODIZ IA", out, flags=re.IGNORECASE)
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
_TOKEN_EDGE_PUNCT = ".,;:!?)]}>\"'`"
_TOKEN_LEAD_PUNCT = "([{\"'<`"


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


def _leading_digit_run(component: str) -> int:
    """Length of the component's leading digit run, counting ASCII
    digits, category-Nd digits and the category-No digit glyphs
    (superscripts, subscripts and family)."""
    run = 0
    for ch in component:
        if ch.isdigit() or unicodedata.category(ch) in ("Nd", "No"):
            run += 1
        else:
            break
    return run


def _is_exempt_token(token: str) -> bool:
    core = str(token).strip(_TOKEN_LEAD_PUNCT).rstrip(_TOKEN_EDGE_PUNCT)
    if not core:
        return False
    # A filename used as a ``key=value`` config value (``file=hermes.txt``)
    # is still a filename: judge the value, not the dressing. The dressing
    # does not launder provenance — a construction name behind ``key=``
    # (``file=hermes-agent.txt``) is judged by the same stem rule and
    # stays blocked (automator v4, F-V4-5).
    if "=" in core:
        key, _, value = core.rpartition("=")
        if value and re.fullmatch(r"[A-Za-z0-9_.\-]+", key):
            core = value
    low = core.lower()
    if "/" in low or "\\" in low:
        parts = [p for p in re.split(r"[/\\]", low) if p]
        if not parts:
            return False
        stem = _strip_extension_chain(parts[-1])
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
# Digits of the brand constructions: ASCII and category-Nd digits
# (``\d``) plus the digit glyphs of Unicode category No — superscripts
# (``²`` U+00B2), subscripts (``₂`` U+2082) and family — which are word
# characters but are NOT covered by ``\d`` (automator v4, F-V4-3).
_DIGIT_CLASS = r"[\d²³¹⁰⁴-⁹₀-₉①-⑳㈠-㈩]"
_BRAND_GAP_CLASS = r"[\s\-_‐-―\d²³¹⁰⁴-⁹₀-₉①-⑳㈠-㈩]"
_PROVENANCE_PATTERNS = (
    (re.compile(r"nousresearch" + _DIGIT_CLASS + r"*\.[a-z]{2,}", re.IGNORECASE), "nousresearch domain"),
    (re.compile(r"nous" + _BRAND_GAP_CLASS + r"*research", re.IGNORECASE), "nous research"),
    (re.compile(r"\bnousresearch\b", re.IGNORECASE), "nousresearch"),
    (re.compile(r"\bnous\b", re.IGNORECASE), "nous"),
    (re.compile(r"\bhermesagent\b", re.IGNORECASE), "hermesagent"),
    (re.compile(r"\bhermes" + _BRAND_GAP_CLASS + r"*agent", re.IGNORECASE), "hermes agent"),
    (re.compile(r"\bhermes" + _SEP_CLASS + r"*" + _DIGIT_CLASS, re.IGNORECASE), "hermes<digit>"),
    (re.compile(r"\bhermes" + _DIGIT_CLASS + r"+", re.IGNORECASE), "hermes<digit>"),
    (re.compile(r"\bhermes\b", re.IGNORECASE), "hermes"),
)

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
    prose = _prose_outside_absolute_paths(text)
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
