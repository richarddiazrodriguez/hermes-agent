"""Grupo A v8 — regression tests for the automator-v7 counterexample (seventh correction round).

F-V7-1 (MEDIO, the only blocking finding of the v7 round): a
modifier letter (category Lm) that opens the VALUE of a ``key=value``
token is not at a whitespace-token edge, so ``_fold_judgeable_form``
never folded it to a quote; and because Lm is a word character, it
denied the ``\\b`` every brand pattern needs — Lm-dressed provenance
behind ``key=`` (``file=ʼhermes-agent.txtʼ``, ``file=ʼnousʼ``,
``x=ʼhermesʼ agent``) crossed gate and sanitizer byte-for-byte, and
``file=ʼNousResearchʼ`` broke their coherence (gate blocked,
sanitizer identity). The exemption judgment already recognized that
edge: ``_is_exempt_token`` strips the value's own edges after a valid
key. The correction UNIFIES the notion of an edge: one shared
``key=value`` split (``_key_value_split``) feeds both the exemption
and the judgeable form, and the judgeable form computes its edge
runs not only on whitespace tokens but also on the value span that
split recognizes — any edge dressing (by category) behind a ``key=``
prefix is judged exactly as on a bare token, on all three surfaces
(exemption, gate, sanitizer) at once. No glyph list, no Lm-only
patch: the fold of the Lm-dressed value is byte-identical to the
fold of its true-quote equivalent.

Controls already closed before this round (true quote, CJK brackets
and backtick behind ``key=``; an Lm-dressed value under a path
component, whose slash yields the boundary) stay closed and are
pinned here as green-from-the-start controls. F-D, F-V5-4 and
F-V6-5 stay as documented for the panel.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)

LM = "\u02bc"    # modifier letter apostrophe
LM2 = "\u02c8"   # modifier letter vertical line


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def gate_blocks(text, home):
    try:
        assert_rhodiz_model_context_clean(text, home=home)
        return False
    except RuntimeError:
        return True


def _key_token(text):
    """The whitespace token carrying the ``key=value`` assignment."""
    for token in text.split():
        if "=" in token:
            return token
    raise AssertionError(f"no key=value token in {text!r}")


# ------------------------------------------------------- F-V7-1 core
# The automator v7's exact forms: eleven evasions (gate silent,
# sanitizer identity) plus the coherence form (gate blocked,
# sanitizer identity). Provenance on all three surfaces: gate
# blocks, sanitizer cleans, and the token is NOT exempt.
LM_KEY_PROVENANCE = [
    f"config file={LM}hermes-agent.txt{LM} is set",        # U+02BC both sides of the value
    f"config file={LM}hermes-2.txt{LM} is set",
    f"config file={LM}hermesagent{LM} is set",
    f"config file={LM2}hermes-agent.txt{LM2} is set",      # U+02C8 after key=
    f"config path={LM}hermes-agent.txt{LM} is set",        # any key
    f"config file={LM}{LM}hermes-agent.txt{LM}{LM} is set",  # double Lm run after key=
    f"config file=\u00ab{LM}hermes-agent.txt{LM}\u00bb is set",  # nested after key=
    f"config file={LM}hermes-agent.txt is set",            # lead Lm only, after key=
    f"config file={LM}nous{LM} is set",                    # bare nous after key=
    f"config file={LM}Nous{LM} is set",                    # bare Nous after key=
    f"runtime x={LM}hermes{LM} agent is core",             # split construction after key=
]

# The coherence form: the gate already blocked it (the Nous
# construction carries no \b anchor) while the sanitizer returned
# it byte-for-byte. Both surfaces must now agree it is provenance.
LM_KEY_COHERENCE = [
    f"config file={LM}NousResearch{LM} is set",
    f"config file={LM}Nous2Research{LM} is set",           # neighbour: digit inside, \b-anchored sanitizer rule
]

# Neighbour keys and shapes the unified edge notion must cover the
# same way: the key charset is the exemption's own (letters, digits,
# ``_``, ``.``, ``-``), in any case.
LM_KEY_NEIGHBOURS = [
    f"config my-key={LM}hermes-agent.txt{LM} is set",      # hyphenated key
    f"config a.b={LM}hermes-agent.txt{LM} is set",         # dotted key
    f"config FILE={LM}hermes-agent.txt{LM} is set",        # uppercase key
    f"config My.Key-2={LM}hermes-2.txt{LM} is set",        # mixed key with digit
    f"config x_y={LM}nous{LM} is set",                     # underscored key
    f"config file=\u300c{LM}hermes-agent.txt{LM}\u300d is set",  # CJK + Lm nested after key=
    f"config file={LM}hermes-2agent{LM} is set",           # digit construction as value
    f"config file={LM}Hermes Agent{LM} is set",            # phrase split across the value edge
]

ALL_LM_KEY_PROVENANCE = LM_KEY_PROVENANCE + LM_KEY_COHERENCE + LM_KEY_NEIGHBOURS


@pytest.mark.parametrize("text", ALL_LM_KEY_PROVENANCE)
def test_v8_gate_blocks_lm_key_provenance(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block: {text!r}"


@pytest.mark.parametrize("text", ALL_LM_KEY_PROVENANCE)
def test_v8_sanitizer_cleans_lm_key_provenance(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", ALL_LM_KEY_PROVENANCE)
def test_v8_exemption_denies_lm_key_provenance(text):
    # Three-surface coherence: the exemption must not protect what
    # the gate blocks and the sanitizer cleans.
    token = _key_token(text)
    assert not _pi._is_exempt_token(token), f"exemption PROTECTED provenance token: {token!r}"


# ------------------------------------------- controls already closed
# Dressing behind key= that is not a word character already yielded
# its boundary before this round, and an Lm value under a path
# component was saved by the slash. All must stay closed.
CLOSED_KEY_CONTROLS = [
    "config file='hermes-agent.txt' is set",               # true quote after key=
    "config file=\u300chermes-agent.txt\u300d is set",     # CJK brackets after key=
    "config file=`hermes-agent.txt` is set",               # backtick after key=
    f"config file={LM}data/hermes-agent.txt{LM} is set",   # Lm value, path component (slash boundary)
]


@pytest.mark.parametrize("text", CLOSED_KEY_CONTROLS)
def test_v8_gate_blocks_closed_key_controls(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block closed control: {text!r}"


@pytest.mark.parametrize("text", CLOSED_KEY_CONTROLS)
def test_v8_sanitizer_cleans_closed_key_controls(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on closed control: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


# ------------------------------------------------- innocent composed
# The same composed shapes over an operator filename: exempt BY
# JUDGMENT on the exemption surface, silent gate, byte-for-byte
# identity in the sanitizer.
LM_KEY_INNOCENT = [
    f"config file={LM}hermes.txt{LM} is set",
    f"config file={LM2}hermes.txt{LM2} is set",
    f"config path={LM}hermes.txt{LM} is set",
    f"config file={LM}{LM}hermes.txt{LM}{LM} is set",      # double Lm run, innocent
    f"config file=\u00ab{LM}hermes.txt{LM}\u00bb is set",   # nested, innocent
    f"config file={LM}my-hermes.txt{LM} is set",
    f"config file={LM}hermes-notes.txt{LM} is set",
    f"config file={LM}hermes.tar.gz{LM} is set",           # compound extension, innocent
    f"config my-key={LM}hermes.txt{LM} is set",            # hyphenated key, innocent
]


@pytest.mark.parametrize("text", LM_KEY_INNOCENT)
def test_v8_gate_ignores_lm_key_innocent(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent: {text!r}"


@pytest.mark.parametrize("text", LM_KEY_INNOCENT)
def test_v8_sanitizer_identity_lm_key_innocent(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", LM_KEY_INNOCENT)
def test_v8_exemption_grants_lm_key_innocent(text):
    token = _key_token(text)
    assert _pi._is_exempt_token(token), f"exemption DENIED innocent token: {token!r}"


# --------------------------------------- the unified notion, directly
# The judgeable form of an Lm-dressed value is byte-identical to
# the judgeable form of its true-quote equivalent: the value edge
# is an edge, judged by the one shared notion.
FOLD_EQUIVALENCES = [
    (f"file={LM}hermes-agent.txt{LM}", "file='hermes-agent.txt'"),
    (f"file={LM}nous{LM}", "file='nous'"),
    (f"file=\u00ab{LM}hermes-agent.txt{LM}\u00bb", "file=\u00ab'hermes-agent.txt'\u00bb"),
    (f"file={LM}{LM}hermes-2.txt{LM}{LM}", "file=''hermes-2.txt''"),
    (f"x={LM}hermes{LM}", "x='hermes'"),
    (f"path={LM2}hermes-agent.txt{LM2}", "path='hermes-agent.txt'"),
]


@pytest.mark.parametrize("dressed,quoted", FOLD_EQUIVALENCES)
def test_v8_fold_of_lm_value_equals_true_quote_fold(dressed, quoted):
    assert _pi._fold_judgeable_form(dressed) == _pi._fold_judgeable_form(quoted), (
        f"fold mismatch: {dressed!r} -> {_pi._fold_judgeable_form(dressed)!r} "
        f"vs {quoted!r} -> {_pi._fold_judgeable_form(quoted)!r}"
    )


def test_v8_fold_leaves_internal_lm_untouched():
    # An Lm INSIDE a value (the apostrophe of a word) is in no edge
    # run of the value either: never folded.
    text = f"config note=don{LM}t is set"
    assert _pi._fold_judgeable_form(text) == text


# ------------------------------------------------------- controles
# Innocent controls accredited in rounds v2-v7 (must stay green).
INNOCENT_CONTROLS = [
    "open hermes.tar.bz2 please",
    "open my-hermes-notes.tar.gz please",
    "open backup-hermes-2024.zip please",
    "open ./my-hermes.txt please",
    "open hermes-ology.txt please",
    'open "hermes-notes.txt" please',
    "open hermes.txt; then read it",
    "open `hermes.txt` please",
    "config file=hermes.txt is set",
    "config file=`hermes.txt` is set",
    "config file='hermes.txt' is set",
    "the hermesville festival is nice",
    "open my-hermes.txt please",
    "open hermes-2024-notes.txt please",
    "the 2024 research report is out",
    "announce the research findings",
    "don't touch that file",
    f"don{LM}t touch that file",
    f"open {LM}hermes.txt{LM} please",
    "open \u00abhermes.txt\u00bb please",
    "config file=\u201chermes.txt\u201d is set",
]


@pytest.mark.parametrize("text", INNOCENT_CONTROLS)
def test_v8_gate_ignores_innocent_controls(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent control: {text!r}"


@pytest.mark.parametrize("text", INNOCENT_CONTROLS)
def test_v8_sanitizer_identity_innocent_controls(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted control: {text!r} -> {out!r}"


# ------------------------------------------------- pin (round v3 F1)
def _tool(name, description=""):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {}}}


def test_v8_pin_restore_bait_description(monkeypatch):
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


def test_v8_reconstruct_exception_invalidates_product(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent("You are Hermes Agent, built by Nous Research.")
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt is None, f"cached prompt survived: {agent._cached_system_prompt!r}"
    assert agent._cached_system_prompt_static is None


# --------------------------------------- F-D closure (fail-closed)
def test_v8_fd_mismatch_invalidates_product_mode(monkeypatch):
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
