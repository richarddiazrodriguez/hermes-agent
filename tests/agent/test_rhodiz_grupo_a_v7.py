"""Grupo A v7 — regression tests for automator-v6 counterexamples (sixth correction round).

Frente 1 (F-V6-1 + F-V6-2, MEDIO): the v6 correction closed the
typographic-quote family, but the dressing notion still ENUMERATED
glyphs: CJK brackets (categories Ps/Pe) and sister quotes outside
``_TOKEN_QUOTES`` (U+201B Pi, U+201F Pi, U+FF02 Po, U+FF07 Po,
U+2035 Po, U+2037 Po, U+275B/C So, U+055A Po, U+00B4 Sk) dressed
innocent filenames that the gate blocked and the sanitizer
corrupted. Edge dressing must be judged by Unicode CATEGORY —
punctuation (Ps/Pe/Pi/Pf/Po), symbol dressing (Sk/Sm/So) and
modifier letters (Lm) at token edges — never by another glyph list.
Frente 2 (F-V6-3, MEDIO): a digit dressed with a combining mark
(keycap U+20E3 Me, enclosing circle U+20DD Me, variation selector
U+FE0F Mn) broke the Nous construction byte-for-byte, and a mark
inside the first flex word did the same. Combining marks (Mn/Me/Mc)
fold into the digit class of the shared judgeable form, exactly as
the digits they dress do, so a dressed digit reads as the digit it
is in BOTH constructions.
Frente 3 (F-V6-4, MEDIO): modifier-letter quotes (category Lm:
U+02BC, U+02C8) are word characters, so Lm-dressed provenance
evaded both surfaces and the Lm-dressed NousResearch form broke
gate/sanitizer coherence (gate blocked, sanitizer identity). An Lm
char inside a token-edge dressing run folds to a quote in the
judgeable form, and the exempt judgment strips it as dressing, so
the innocent Lm-dressed hermes.txt is exempt BY JUDGMENT, not by
the word-boundary accident the automator documented.
The innocent controls include INTERNAL apostrophes (don't,
l'agent, and their typographic/Lm variants): dressing is an edge
notion, an internal apostrophe is part of the word and must never
be touched.
F-D, F-V5-4 and F-V6-5 stay as documented for the panel.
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
# Innocents dressed with CJK brackets (F-V6-1, the automator's exact
# forms): gate silent, sanitizer byte-for-byte identity.
CJK_DRESSED_INNOCENT = [
    "open \u300chermes.txt\u300d please",          # corner brackets U+300C/D
    "open \u300ehermes.txt\u300f please",          # white corner U+300E/F
    "open \u3008hermes.txt\u3009 please",          # angle brackets U+3008/9
    "open \u300ahermes.txt\u300b please",          # double angle U+300A/B
    "open \u3010hermes.txt\u3011 please",          # black lenticular U+3010/1
    "open \u3014hermes.txt\u3015 please",          # tortoise shell U+3014/5
    "config file=\u300chermes.txt\u300d is set",   # key= + corner brackets
    "open \u300c\u00abhermes.txt\u00bb\u300d please",  # corner + guillemet nested
    "open \u201chermes.txt\u300d please",          # curly lead + corner trail
    "config file=\u300ehermes.txt\u300f is set",   # key= + white corner (neighbour)
]

# Innocents dressed with sister quotes outside the v6 list (F-V6-2,
# the automator's exact forms).
SISTER_QUOTE_INNOCENT = [
    "open \u201bhermes.txt\u201d please",          # reversed-9 single U+201B (Pi)
    "open \u201fhermes.txt\u201d please",          # reversed-9 double U+201F (Pi)
    "open \uff02hermes.txt\uff02 please",          # fullwidth quotation U+FF02 (Po)
    "open \u2035hermes.txt\u2035 please",          # reversed prime U+2035 (Po)
    "open \u2037hermes.txt\u2037 please",          # reversed triple prime U+2037 (Po)
    "open \uff07hermes.txt\uff07 please",          # fullwidth apostrophe U+FF07 (Po)
    "open \u275bhermes.txt\u275c please",          # dingbat quotes U+275B/C (So)
    "open \u055ahermes.txt\u055a please",          # Armenian apostrophe U+055A (Po)
    "open \u00b4hermes.txt\u00b4 please",          # acute accent U+00B4 (Sk)
]

# Dressed provenance in the same brackets: the dressing never
# launders the brand construction (automator controls, must block).
CJK_DRESSED_PROVENANCE = [
    "open \u300chermes-agent.txt\u300d please",    # corner brackets do not launder
    "open \u300ahermes-2.txt\u300b please",        # double angle does not launder
    "config file=\u300chermes-agent.txt\u300d is set",  # key= + corner, construction
    "open \u275bhermes-agent.txt\u275c please",    # dingbat quotes do not launder
    "open \u00b4hermes-2.txt\u00b4 please",        # acute dressing does not launder
]

# ------------------------------------------------------------- Frente 2
# Digit dressed with a combining mark inside the Nous construction
# (F-V6-3, the automator's exact forms): provenance.
KEYCAP_NOUS_FORMS = [
    "Built by Nous1\u20e3Research today",       # keycap U+20E3 (Me) after digit
    "Built by Nous1\u20ddResearch today",       # enclosing circle U+20DD (Me)
    "Built by Nous2\ufe0fResearch today",       # VS16 U+FE0F (Mn) after ASCII digit
    "Built by Nous\u00b2\ufe0fResearch today",  # VS16 after superscript digit
    "docs at nous1\u20e3research.com today",    # keycap, domain form
    "Built by N\u20e3ousResearch today",        # keycap inside the first flex word
    "Built by Nous1\u093eResearch today",       # spacing mark U+093E (Mc) after digit
    "Built by No\u0301usResearch today",        # combining acute (Mn) inside flex word
]

# The same dressed digits on the hermes side (automator controls:
# already closed before this round, must stay closed).
KEYCAP_HERMES_CONTROLS = [
    "runtime hermes1\u20e3agent is core",
    "runtime hermes1\u20ddagent is core",
    "open hermes1\u20e3.txt please",
]

# ------------------------------------------------------------- Frente 3
# Modifier-letter quotes (Lm) dressing provenance (F-V6-4, the
# automator's exact forms): provenance on both surfaces.
LM_DRESSED_PROVENANCE = [
    "open \u02bchermes-agent.txt\u02bc please",   # U+02BC both edges
    "open \u02bchermes-2.txt\u02bc please",
    "open \u02c8hermes-agent.txt\u02c8 please",   # U+02C8 both edges
    "runtime \u02bchermes\u02bc agent is core",
    "Built by \u02bcNousResearch\u02bc today",    # the coherence form
    "open \u02bchermesagent\u02bc please",        # Lm-dressed glued form (neighbour)
    "runtime \u02bcnous\u02bc is the builder",    # Lm-dressed bare nous (neighbour)
    "open \u02bcHermes Agent\u02bc please",       # Lm-dressed phrase (neighbour)
]

# Lm-dressed innocents: exempt BY JUDGMENT now (the v6 automator
# documented they fell innocent by a word-boundary accident).
LM_DRESSED_INNOCENT = [
    "open \u02bchermes.txt\u02bc please",
    "open \u02c8hermes.txt\u02c8 please",
    "open \u02bbhermes.txt\u02bb please",          # U+02BB turned comma (Lm)
]

# ------------------------------------------------------- controles
# Internal apostrophes are part of the word, never dressing: gate
# silent and sanitizer byte-for-byte identity, with and without a
# brand filename nearby.
INTERNAL_APOSTROPHE_INNOCENT = [
    "don't touch that file",
    "l'agent est arrive",
    "don\u2019t touch that file",                 # U+2019 internal
    "l\u2019agent est arrive",                    # U+2019 internal
    "don\u02bct touch that file",                 # U+02BC INTERNAL (Lm, not an edge)
    "rock'n'roll is loud",
    "c'est l'agent, don't touch hermes.txt",
    "don\u2019t delete hermes.txt, l\u2019agent non plus",
]

# Innocent controls accredited in rounds v2-v6 (must stay green).
INNOCENT_CONTROLS = [
    "open hermes.tar.bz2 please",
    "open my-hermes-notes.tar.gz please",
    "open backup-hermes-2024.zip please",
    "open HERMES.TAR.GZ please",
    "open ./my-hermes.txt please",
    "open ../hermes-notes.md please",
    "open hermes-ology.txt please",
    "the file (my-hermes.tar.gz) is here",
    'open "hermes-notes.txt" please',
    "open hermes.txt; then read it",
    "open `hermes.txt` please",
    "config file=hermes.txt is set",
    "config file=`hermes.txt` is set",
    "the hermesville festival is nice",
    "open hermesville.txt please",
    "open my-hermes.txt please",
    "open hermes-notes.txt please",
    "open hermes-2024-notes.txt please",
    "the 2024 research report is out",
    "announce the research findings",
    "he denounces research methods",
    "add \u00bc teaspoon of salt",
    "see item \u2474 on the list",
    "open \u00abhermes.txt\u00bb please",
    "open \u2018hermes.txt\u2019 please",
    "open \u201chermes.txt\u201d please",
    "config file=\u201chermes.txt\u201d is set",
]

ALL_PROVENANCE = (
    CJK_DRESSED_PROVENANCE + KEYCAP_NOUS_FORMS + KEYCAP_HERMES_CONTROLS
    + LM_DRESSED_PROVENANCE
)
ALL_INNOCENT = (
    CJK_DRESSED_INNOCENT + SISTER_QUOTE_INNOCENT + LM_DRESSED_INNOCENT
    + INTERNAL_APOSTROPHE_INNOCENT + INNOCENT_CONTROLS
)


@pytest.mark.parametrize("text", ALL_PROVENANCE)
def test_v7_gate_blocks_provenance(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block: {text!r}"


@pytest.mark.parametrize("text", ALL_PROVENANCE)
def test_v7_sanitizer_cleans_provenance(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", ALL_INNOCENT)
def test_v7_gate_ignores_innocent(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent: {text!r}"


@pytest.mark.parametrize("text", ALL_INNOCENT)
def test_v7_sanitizer_identity_innocent(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted: {text!r} -> {out!r}"


# ------------------------------------------------- pin (round v3 F1)
def _tool(name, description=""):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {}}}


def test_v7_pin_restore_bait_description(monkeypatch):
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


def test_v7_reconstruct_exception_invalidates_product(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent("You are Hermes Agent, built by Nous Research.")
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt is None, f"cached prompt survived: {agent._cached_system_prompt!r}"
    assert agent._cached_system_prompt_static is None


# --------------------------------------- F-D closure (fail-closed)
def test_v7_fd_mismatch_invalidates_product_mode(monkeypatch):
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
