"""Grupo A v9 — regression tests for the automator-v8 counterexample (eighth correction round).

F-V8-1 (MEDIO, the only blocking finding of the v8 round): the
unified value-edge notion of v8 only applies where the shared
``_key_value_split`` ACCEPTS the split. When the split is rejected —
the value itself contains ``=`` (``file=ʼhermes-agent=v2.txtʼ``),
the key carries a ``/`` (``dir/file=ʼhermes-agent.txtʼ``), or
assignments nest (``a=file=ʼhermes-agent.txtʼ``) — the value receives
no edges at all: the opening dressing (an Lm, the one dressing that
is a word character) is never folded, and dressed provenance crosses
gate and sanitizer byte-for-byte while its true-quote twin — which
needs no split to yield its boundary — blocks and is cleaned; two
Nous forms also break gate/sanitizer coherence.

The correction does NOT touch the split's acceptance condition:
``_key_value_split`` keeps its exact semantics and the exemption
judgment consumes it alone, so no exemption verdict changes. What
is unified is EDGE RECOGNITION in the judgeable form: when the
split rejects, the form still recognizes the edge that opens a
plausible value — after the LAST ``=`` whose value is non-empty
and opens with edge dressing (by category, the one shared
``_is_edge_dressing``) — and computes its edge runs over that
value span, exactly as it does for an accepted split. The folded
form of a rejected-split Lm form is then byte-identical to the
folded form of its true-quote twin, so the three surfaces judge
the opening edge of the value even when the shared split rejects
it for the shape of the key.

Innocent values carrying ``=`` inside (a dressed operator name
with a version suffix, nested pairs without the brand, URLs with
query strings, a quoted equation) open no brand skeleton in the
folded form and stay byte-for-byte identical, as before. F-D,
F-V5-4, F-V6-5 and the mark-after-dressing frontier stay as
documented for the panel.
"""
from __future__ import annotations

import json
import unicodedata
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


def _twin(text):
    """The true-quote twin of a dressed text: every edge-dressing
    character (by category) becomes a straight quote."""
    return "".join(
        "'" if unicodedata.category(ch) in _pi._EDGE_DRESSING_CATEGORIES else ch
        for ch in text
    )


# ------------------------------------------------------- F-V8-1 core
# The automator v8's exact forms: seven evasions (gate silent,
# sanitizer identity) plus the two coherence forms (gate blocked,
# sanitizer identity). All nine: gate blocks, sanitizer cleans,
# exemption denies — exactly as their true-quote twins already do.
REJECTED_PROVENANCE = [
    f"config file={LM}hermes-agent=v2.txt{LM} is set",     # value contains =
    f"config file={LM}hermes-agent.txt=x{LM} is set",      # value contains =
    f"config file={LM}nous=v2{LM} is set",                 # value contains =, bare word
    f"config dir/file={LM}hermes-agent.txt{LM} is set",    # key contains /
    f"config dir/file={LM}nous{LM} is set",                # key contains /
    f"config a=file={LM}hermes-agent.txt{LM} is set",      # nested assignment
    f"config a=file={LM}nous{LM} is set",                  # nested assignment
    f"config file={LM}NousResearch=x{LM} is set",          # coherence: gate blocked, sanitizer identity
    f"config dir/file={LM}NousResearch{LM} is set",        # coherence, key with /
]

# Neighbours of the same class: the rejected split must not matter,
# only the value's opening edge does.
REJECTED_NEIGHBOURS = [
    f"config a=file={LM2}hermes-agent.txt{LM2} is set",    # U+02C8, nested
    f"config file={LM}{LM}hermes-agent=v2.txt{LM}{LM} is set",  # double Lm run, value with =
    f"config file=\u00ab{LM}hermes-agent=v2.txt{LM}\u00bb is set",  # nested guillemet + Lm, value with =
    f"config file={LM}nousresearch=v2{LM} is set",         # glued Nous with = in the value
    f"config file={LM}hermes-2=v3.txt{LM} is set",         # digit construction, = in the value
    f"config file={LM}hermes.txt=x{LM} is set",            # brand stem with =x suffix (twin blocks)
    f"config file={LM}hermes=v2{LM} is set",               # bare brand, = in the value
    f"config a=b=file={LM}hermes-agent.txt{LM} is set",    # triple assignment
    f"config file=x={LM}hermes-agent.txt{LM} is set",      # last plausible = is the second one
    f"config my_key2={LM}hermes-agent=v2.txt{LM} is set",  # key with _ and digit, rejected by the value
    f"config x={LM}hermes=v2{LM} agent is set",            # split construction behind a rejected value edge
]

ALL_REJECTED_PROVENANCE = REJECTED_PROVENANCE + REJECTED_NEIGHBOURS


@pytest.mark.parametrize("text", ALL_REJECTED_PROVENANCE)
def test_v9_gate_blocks_rejected_split_provenance(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block: {text!r}"


@pytest.mark.parametrize("text", ALL_REJECTED_PROVENANCE)
def test_v9_sanitizer_cleans_rejected_split_provenance(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", ALL_REJECTED_PROVENANCE)
def test_v9_exemption_denies_rejected_split_provenance(text):
    # Three-surface coherence: the exemption must not protect what
    # the gate blocks and the sanitizer cleans — and its verdict on
    # the dressed form equals its verdict on the true-quote twin
    # (the split's semantics did not move).
    token = _key_token(text)
    assert not _pi._is_exempt_token(token), f"exemption PROTECTED provenance token: {token!r}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token)), (
        f"exemption verdict differs from twin: {token!r}"
    )


@pytest.mark.parametrize("text", ALL_REJECTED_PROVENANCE)
def test_v9_sanitizer_output_matches_twin_modulo_dressing(tmp_path, text):
    # The sanitizer's verdict on the dressed form is the twin's
    # verdict: the two outputs coincide once dressing glyphs are
    # normalized to a straight quote.
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    twin_out = sanitize_model_visible_text(_twin(text), home=home)
    assert _twin(out) == twin_out, (
        f"sanitizer output differs from twin: {text!r} -> {out!r} vs {_twin(text)!r} -> {twin_out!r}"
    )


# ------------------------------------------- controls already closed
# Non-word dressing in a rejected split already yielded its
# boundary before this round (the true-quote twins themselves,
# backtick, guillemets). All must stay closed.
CLOSED_REJECTED_CONTROLS = [
    "config file='hermes-agent=v2.txt' is set",            # true quote, value with =
    "config dir/file='hermes-agent.txt' is set",           # true quote, key with /
    "config a=file='hermes-agent.txt' is set",             # true quote, nested
    "config file=`hermes-agent=v2.txt` is set",            # backtick, value with =
    "config file=\u00abhermes-agent=v2.txt\u00bb is set",   # guillemets, value with =
]


@pytest.mark.parametrize("text", CLOSED_REJECTED_CONTROLS)
def test_v9_gate_blocks_closed_rejected_controls(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(text, home), f"gate did NOT block closed control: {text!r}"


@pytest.mark.parametrize("text", CLOSED_REJECTED_CONTROLS)
def test_v9_sanitizer_cleans_closed_rejected_controls(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer IDENTITY on closed control: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {text!r} -> {out!r}"


# ------------------------------------- the fallback notion, directly
# ``_value_edge_offset`` is edge recognition only: the offset just
# after the LAST ``=`` whose value is non-empty and opens with edge
# dressing (by category); ``None`` when no such ``=`` exists. It
# never feeds the exemption judgment.
VALUE_EDGE_OFFSETS = [
    (f"file={LM}hermes-agent=v2.txt{LM}", len("file=")),
    (f"file={LM}nous=v2{LM}", len("file=")),
    (f"dir/file={LM}hermes-agent.txt{LM}", len("dir/file=")),
    (f"a=file={LM}nous{LM}", len("a=file=")),
    (f"x={LM}a{LM}={LM}hermes.txt{LM}", len(f"x={LM}a{LM}=")),
    ("expr='a=b'", len("expr=")),
    (f"file={LM}hermes-agent.txt", len("file=")),          # opening edge only, no closing dressing
]

VALUE_EDGE_NONE = [
    "hermes.txt",                                          # no =
    "file=hermes.txt",                                     # value opens with a letter
    "a=b=c",                                               # no dressing-led value
    "file=",                                               # empty value
    f"file=don{LM}t=x",                                    # Lm is INSIDE the value, not at its opening
    "opts=width=100&height=200",                           # nested pairs, no dressing
]


@pytest.mark.parametrize("core,offset", VALUE_EDGE_OFFSETS)
def test_v9_value_edge_offset_recognizes_plausible_value(core, offset):
    assert _pi._value_edge_offset(core) == offset, (
        f"offset mismatch: {core!r} -> {_pi._value_edge_offset(core)!r}, expected {offset}"
    )


@pytest.mark.parametrize("core", VALUE_EDGE_NONE)
def test_v9_value_edge_offset_rejects_implausible(core):
    assert _pi._value_edge_offset(core) is None, (
        f"unexpected offset: {core!r} -> {_pi._value_edge_offset(core)!r}"
    )


# The judgeable form of a rejected-split Lm form is byte-identical
# to the judgeable form of its true-quote equivalent: the value's
# opening edge is an edge even when the split rejects.
FOLD_EQUIVALENCES = [
    (f"file={LM}hermes-agent=v2.txt{LM}", "file='hermes-agent=v2.txt'"),
    (f"file={LM}hermes-agent.txt=x{LM}", "file='hermes-agent.txt=x'"),
    (f"file={LM}nous=v2{LM}", "file='nous=v2'"),
    (f"dir/file={LM}hermes-agent.txt{LM}", "dir/file='hermes-agent.txt'"),
    (f"dir/file={LM}nous{LM}", "dir/file='nous'"),
    (f"a=file={LM}hermes-agent.txt{LM}", "a=file='hermes-agent.txt'"),
    (f"a=file={LM}nous{LM}", "a=file='nous'"),
    (f"file={LM}NousResearch=x{LM}", "file='NousResearch=x'"),
    (f"dir/file={LM}NousResearch{LM}", "dir/file='NousResearch'"),
    (f"a=file={LM2}hermes-agent.txt{LM2}", "a=file='hermes-agent.txt'"),
]


@pytest.mark.parametrize("dressed,quoted", FOLD_EQUIVALENCES)
def test_v9_fold_of_rejected_lm_value_equals_true_quote_fold(dressed, quoted):
    assert _pi._fold_judgeable_form(dressed) == _pi._fold_judgeable_form(quoted), (
        f"fold mismatch: {dressed!r} -> {_pi._fold_judgeable_form(dressed)!r} "
        f"vs {quoted!r} -> {_pi._fold_judgeable_form(quoted)!r}"
    )


def test_v9_fold_leaves_internal_lm_of_rejected_value_untouched():
    # An Lm INSIDE a rejected value (the apostrophe of a word) is in
    # no edge run: never folded, and no ``=`` of the token opens a
    # dressing-led value.
    text = f"config file=don{LM}t=x is set"
    assert _pi._fold_judgeable_form(text) == text


# ------------------------------------------------- innocent composed
# The same rejected shapes over innocent content: legitimate values
# with ``=`` inside (dressed operator names with a version suffix,
# nested pairs without the brand, URLs with query strings, a
# quoted equation). No brand skeleton opens in the folded form:
# silent gate, byte-for-byte identity in the sanitizer.
REJECTED_INNOCENT = [
    f"config file={LM}my-notes=v2.txt{LM} is set",         # the automator's accredited innocent
    f"config dir/file={LM}notes.txt{LM} is set",           # key with /, innocent name
    f"config a=file={LM}notes=v2.txt{LM} is set",          # nested, innocent
    f"config file={LM}field-notes=v2.txt{LM} is set",      # value with =, no brand component
    "config url=https://example.com/cb?next=/home&lang=en is set",  # URL with query
    "config url=https://example.com/cb?next='home' is set",          # quoted query value
    "config opts=width=100&height=200 is set",             # nested pairs, no brand
    "config expr='a=b' is set",                            # quoted equation
    "open https://example.com/search?q=field-notes&lang=en please",
]


@pytest.mark.parametrize("text", REJECTED_INNOCENT)
def test_v9_gate_ignores_rejected_innocent(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent: {text!r}"


@pytest.mark.parametrize("text", REJECTED_INNOCENT)
def test_v9_sanitizer_identity_rejected_innocent(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted: {text!r} -> {out!r}"


def test_v9_accredited_innocent_exemption_parity_with_twin():
    # The accredited innocent is not exempted — on either surface
    # spelling: the split rejects it for the dressed form and for
    # its true-quote twin alike (parity, as the automator v8
    # recorded); it survives because no pattern touches it.
    token = f"file={LM}my-notes=v2.txt{LM}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token))


# ------------------------------------------------------- controles
# Innocent controls accredited in rounds v2-v8 (must stay green).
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
    f"config file={LM}hermes.txt{LM} is set",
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
def test_v9_gate_ignores_innocent_controls(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate BLOCKED innocent control: {text!r}"


@pytest.mark.parametrize("text", INNOCENT_CONTROLS)
def test_v9_sanitizer_identity_innocent_controls(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted control: {text!r} -> {out!r}"


# ------------------------------------------------- pin (round v3 F1)
def _tool(name, description=""):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {}}}


def test_v9_pin_restore_bait_description(monkeypatch):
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


def test_v9_reconstruct_exception_invalidates_product(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent("You are Hermes Agent, built by Nous Research.")
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt is None, f"cached prompt survived: {agent._cached_system_prompt!r}"
    assert agent._cached_system_prompt_static is None


# --------------------------------------- F-D closure (fail-closed)
def test_v9_fd_mismatch_invalidates_product_mode(monkeypatch):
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
