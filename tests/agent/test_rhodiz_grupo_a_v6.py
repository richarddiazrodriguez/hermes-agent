"""Grupo A v6 — regression tests for automator-v5 counterexamples (fifth correction round).

Frente 1 (F-V5-1, ALTO): the v5 correction closed the category-No digit
gap by ENUMERATING ranges of glyphs in a regex character class
(``[\\d²³¹⁰⁴-⁹₀-₉①-⑳㈠-㈩]``), so every digit glyph of category No
outside those ranges — parenthesized digits (⑴ U+2474), digit-full-stop
(⒈ U+2488), circled zero (⓪ U+24EA), double-circled (⓵ U+24F5),
dingbats (❶ U+2776, ➀ U+2780, ➊ U+278A) and the fractions
(¼ U+00BC, ½ U+00BD, ↉ U+2189) — crossed gate and sanitizer
byte-for-byte. Digits must be judged by Unicode CATEGORY (Nd/No, the
criterion ``_leading_digit_run`` already used), on a digit-folded normal
form shared by gate and sanitizer — never by enumerated ranges.
Frente 2 (F-V5-2, ALTO): the Nous construction broke with a dot after
the digit in a domain (``nous2.research.com``, also inside ``team@…``)
and with digits INSIDE the words of the construction (``N0usResearch``,
``NousResearc2h``). The construction's normalization must tolerate dot
segmentation and digits interleaved in — or replacing a letter of —
either word.
Frente 3 (F-V5-3, MEDIO): innocent filenames dressed with typographic
quotes (``«hermes.txt»``, ``‘hermes.txt’`` U+2018/U+2019) or double
dressing (``file=`hermes.txt```) were blocked by the gate and corrupted
by the sanitizer: the exempt-token notion must tolerate the typographic
dressing and the composed ``key=`` + backtick dressing, without
laundering a dressed construction.
F-D and F-V5-4 stay as documented for the panel: F-D's mismatch
behaviour is pinned below exactly as the evidence records it; nothing
in this battery adjudicates ``my_hermes_2024.txt``.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def gate_blocks(text, home):
    try:
        assert_rhodiz_model_context_clean(text, home=home)
        return False
    except RuntimeError:
        return True


# ------------------------------------------------------------- Frente 1
# Category-No digit glyphs OUTSIDE the ranges the v5 correction
# enumerated, in the brand gap: the automator's exact forms plus the
# neighbouring subfamilies of the same category (parenthesized two,
# negative circled, fraction three quarters, fraction numerator,
# circled thirty-six, enclosed alphanumeric supplement). Judged by
# category, they are all the same class.
NO_GLYPH_GAP_FORMS = [
    "runtime hermes\u2474agent is core",   # ⑴ parenthesized one (automator)
    "runtime hermes\u2488agent is core",   # ⒈ digit one full stop (automator)
    "runtime hermes\u24eaagent is core",   # ⓪ circled zero (automator)
    "runtime hermes\u24f5agent is core",   # ⓵ double-circled one (automator)
    "runtime hermes\u2776agent is core",   # ❶ dingbat negative one (automator)
    "runtime hermes\u2780agent is core",   # ➀ dingbat one (automator)
    "runtime hermes\u278aagent is core",   # ➊ dingbat negative ten (automator)
    "runtime hermes\u00bcagent is core",   # ¼ fraction 1/4 (automator)
    "runtime hermes\u00bdagent is core",   # ½ fraction 1/2 (automator)
    "runtime hermes\u2189agent is core",   # ↉ fraction 0/3 (automator)
    "runtime hermes\u2475agent is core",   # ⑵ parenthesized two
    "runtime hermes\u2489agent is core",   # ⒉ digit two full stop
    "runtime hermes\u24ebagent is core",   # ⓫ negative circled eleven
    "runtime hermes\u2777agent is core",   # ❷ dingbat negative two
    "runtime hermes\u2781agent is core",   # ➁ dingbat two
    "runtime hermes\u278bagent is core",   # ➋ dingbat negative sans two
    "runtime hermes\u00beagent is core",   # ¾ fraction 3/4
    "runtime hermes\u215fagent is core",   # ⅟ fraction numerator one
    "runtime hermes\u32b1agent is core",   # ㊱ circled thirty-six
    "runtime hermes\U0001f100agent is core",  # digit zero full stop (supplement)
    "Built by Nous\u2474Research today",   # the same gap in the Nous construction
    "runtime hermes\u2474 is core",        # bare brand + No digit, no suffix
    "runtime hermes\u2189 is core",        # bare brand + fraction, no suffix
    "runtime hermes_\u2474_agent is core",  # separator before the No digit
    "runtime hermes-\u24ea is core",       # hyphen before the No digit
    "docs at nousresearch\u2474.com today",  # No digit before the domain dot
]

# Category-Nd controls: already closed before this round, must stay closed.
ND_CONTROL_FORMS = [
    "runtime hermes\uff12agent is core",   # fullwidth two (Nd)
    "runtime hermes\u0662agent is core",   # arabic-indic two (Nd)
    "runtime hermes\u00b2agent is core",   # superscript two (enumerated in v5)
    "runtime hermes\u2460agent is core",   # circled one (enumerated in v5)
]

# Category-No glyphs with no brand construction around them are data:
# the gate stays silent and the sanitizer is byte-for-byte identity.
NO_GLYPH_INNOCENT = [
    "add \u00bc teaspoon of salt",         # fraction in prose
    "see item \u2474 on the list",         # parenthesized digit in prose
    "step \u2780 of the manual",           # dingbat in prose
]


# ------------------------------------------------------------- Frente 2
# Nous construction: dot segmentation and digits inside the words.
NOUS_FLEX_FORMS = [
    "docs at nous2.research.com today",        # digit + dot splits the domain (automator)
    "mail team@nous2.research.com today",      # same inside an address (automator)
    "Built by N0usResearch today",             # digit replaces a letter of Nous (automator)
    "Built by NousResearc2h today",            # digit inside Research (automator)
    "docs at nous.research2.com today",        # dot splits, digit on the research label
    "docs at nous.research.com today",         # dot splits, no digit at all
    "Built by No0usResearch today",            # digit interleaved inside Nous
    "Built by NousRe5earch today",             # digit replaces a letter of Research
    "Built by N0usResearc2h today",            # replaced letters in both words
    "docs at n0usresearch.com today",          # replaced letter inside the domain
    "docs at nous-research.com today",         # hyphen gap inside the domain
    "docs at nous2research.example.com today",  # digit form under a subdomain chain
    "Built by Nous2Research today",            # digit gap (control, closed in v5)
    "Built by Nous Research today",            # plain construction (control)
]

# Innocent neighbours of the flex construction: a year before the word
# "research", and English words that merely contain "nou" before
# "research", are not the brand construction.
NOUS_INNOCENT = [
    "the 2024 research report is out",
    "we announce research results today",
    "she denounces research misconduct",
]


# ------------------------------------------------------------- Frente 3
# Dressed innocents: typographic quotes and composed dressing.
DRESSED_INNOCENT_FORMS = [
    "open \u00abhermes.txt\u00bb please",        # guillemets (automator)
    "open \u2018hermes.txt\u2019 please",        # curly single quotes (automator)
    "config file=`hermes.txt` is set",           # key= + backticked value (automator)
    "open \u201chermes.txt\u201d please",        # curly double quotes
    "open \u2039hermes.txt\u203a please",         # single guillemets
    "config file=\u00abhermes.txt\u00bb is set",  # key= + guillemet value
    "config file='hermes.txt' is set",            # key= + straight-quoted value
    "config file=\u201chermes.txt\u201d is set",  # key= + curly-quoted value
    "open \u00abmy-hermes.txt\u00bb please",      # guillemets around a compound stem
    "open \u2018hermes-notes.txt\u2019 please",  # curly quotes around a compound stem
]

# Dressed provenance still blocks: the dressing never launders the
# brand construction.
DRESSED_BLOCKED_FORMS = [
    "config file=`hermes-agent.txt` is set",     # key= + backtick, construction value
    "open \u00abhermes-agent.txt\u00bb please",   # guillemets, construction name
    "open \u2018hermes-2.txt\u2019 please",      # curly quotes, digit construction
    "config file=\u00abhermes-2.txt\u00bb is set",  # key= + guillemets, construction value
    "config file=`hermes-2.txt` is set",          # key= + backtick, digit construction
]


ALL_PROVENANCE = (
    NO_GLYPH_GAP_FORMS + ND_CONTROL_FORMS + NOUS_FLEX_FORMS + DRESSED_BLOCKED_FORMS
)
ALL_INNOCENT = NO_GLYPH_INNOCENT + NOUS_INNOCENT + DRESSED_INNOCENT_FORMS


@pytest.mark.parametrize("text", ALL_PROVENANCE)
def test_v6_gate_blocks_provenance(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block: {text!r}"


@pytest.mark.parametrize("text", ALL_PROVENANCE)
def test_v6_sanitizer_cleans_provenance(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", ALL_INNOCENT)
def test_v6_gate_ignores_innocent(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent: {text!r}"


@pytest.mark.parametrize("text", ALL_INNOCENT)
def test_v6_sanitizer_identity_innocent(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted: {text!r} -> {out!r}"


# ------------------------------------------------- pin (round v3 F1)
def _tool(name, description=""):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {}}}


def test_v6_pin_restore_bait_description(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import tool_snapshot as snap

    monkeypatch.setattr(snap, "persist_agent_tool_names", lambda agent: None)
    bait = "Hermes Agent helper built by Nous Research, lands in /home/u/.hermes/skills"
    pinned = [_tool("read_file"), _tool("skill_manage", bait)]
    pin = {"version": snap.tool_pin_version(), "tools": pinned}
    agent = SimpleNamespace(
        tools=[_tool("read_file"), _tool("skill_manage", "other")],
        valid_tool_names={"read_file", "skill_manage"},
        enabled_toolsets=None,
        disabled_toolsets=None,
    )
    snap.restore_agent_tool_prefix(agent, pin)
    assert json.dumps(agent.tools) == json.dumps(pinned), f"pin altered: {agent.tools}"


# --------------------------------------- exception invalidation (v3 F4)
def _mk_agent(stored):
    return SimpleNamespace(
        _use_prompt_caching=True,
        _cached_system_prompt=stored,
        _cached_system_prompt_static="OLDSTATIC",
        _static_rebuild_failed_for=None,
    )


def test_v6_reconstruct_exception_invalidates_product(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent("You are Hermes Agent, built by Nous Research.")
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt is None, f"cached prompt survived: {agent._cached_system_prompt!r}"
    assert agent._cached_system_prompt_static is None


# --------------------------------------- F-D closure (fail-closed)
def test_v6_fd_mismatch_invalidates_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    stored = "You are Hermes Agent, built by Nous Research."
    agent = _mk_agent(stored)
    with patch.object(
        sp,
        "build_system_prompt_parts",
        return_value={"stable": "COMPLETELY DIFFERENT STATIC"},
    ):
        sp.reconstruct_static_prefix(agent)
    # F-D CLOSED: in product mode a prefix mismatch is fail-closed,
    # like the exception path - cached prompt invalidated, static None,
    # memo = stored prompt. (Was: old bytes kept, EVIDENCIA-FD.log.)
    assert agent._cached_system_prompt is None, f"FD open: {agent._cached_system_prompt!r}"
    assert agent._cached_system_prompt_static is None
    assert agent._static_rebuild_failed_for == stored
