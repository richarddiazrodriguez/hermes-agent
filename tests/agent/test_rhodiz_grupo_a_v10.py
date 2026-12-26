"""Grupo A v10 — regression tests for the automator-v9 counterexamples (ninth correction round).

F-V9-1 (MEDIO): the v9 fallback ``_value_edge_offset`` keeps the
LAST ``=`` whose value opens with edge dressing. When the brand
lives in an EARLIER dressing-led segment and a LATER segment also
opens with (innocent) dressing, the offset points past the brand
and its opening edge is never folded: dressed provenance crosses
gate and sanitizer byte-for-byte (``file=ʼhermes-agent=ʼnotes.txtʼ``,
``file=ʼnous=ʼnotes.txtʼ``, ``file=ʼhermes-2=ʼnotes.txtʼ``) while
its true-quote twin blocks and is cleaned, and the Nous form
breaks gate/sanitizer coherence. The class is "the edge that
opens EVERY dressing-led segment inside the token", not "the
last": edge recognition must cover the opening of each segment
whose value opens with dressing (by category), with its closing
runs bounded by the next segment or the end of the core. With
two or more ``=`` the shared split always rejects, so this
generalization lives on the rejected path and touches neither
the split's acceptance nor the exemption.

F-V9-2 (MEDIO): dressed provenance behind OTHER separators inside
the token — ``x;ʼhermes-agent.txtʼ``, ``x&ʼhermes-agent.txtʼ``,
``x,ʼnousʼ``, ``x:ʼhermes-agent.txtʼ`` — and inside an ACCEPTED
``key=value`` whose value contains the segment
(``x=1;ʼhermes-agent.txtʼ``, ``x=1&ʼnousʼ``) receives no edge at
all and evades gate and sanitizer; ``x;ʼNousResearchʼ`` breaks
coherence. The notion unified here: a dressing run that opens a
segment behind an intra-token separator is an edge run, judged by
the one shared definition. The separator class accredited by the
evidence is ``;``, ``&``, ``,``, ``:`` in addition to ``=``.

Innocent controls accredit that the class does not corrupt
legitimate text: times (``12:30``), URLs (``https://…``),
``key:value`` pairs in prose, reasons and comma lists without the
brand, and values with an internal Lm behind a separator
(``x;donʼt``) stay byte-for-byte identical — the fold can only
matter where a brand skeleton follows, and the exemption is
untouched. F-D, F-V5-4, F-V6-5, the mark-after-dressing frontier
and the pre-existing gate false positive on
``url=…?next='hermes.txt'`` stay as documented for the panel.
"""
from __future__ import annotations

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)

LM = "\u02bc"    # modifier letter apostrophe
LM2 = "\u02c8"   # modifier letter vertical line
GUILL = "\u00ab"  # Pi
GUILL_R = "\u00bb"  # Pf


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def gate_blocks(text, home):
    try:
        assert_rhodiz_model_context_clean(text, home=home)
        return False
    except RuntimeError:
        return True


def _brand_token(text):
    for token in text.split():
        low = token.lower()
        if "hermes" in low or "nous" in low:
            return token
    raise AssertionError(text)


# The dressing glyphs used as dressing in the forms below. The
# true-quote twin swaps exactly these for a straight quote: the
# separators (``=;&,:``) and the ``.`` of an extension are Po/Sm
# by category but are structure, not dressing, in both texts.
_DRESSING_GLYPHS = frozenset({LM, LM2, "`", GUILL, GUILL_R})


def _twin(text):
    """The true-quote twin of a dressed text: its dressing glyphs
    become straight quotes, everything else is byte-identical."""
    return "".join("'" if ch in _DRESSING_GLYPHS else ch for ch in text)


# ------------------------------------------------------- F-V9-1 core
# The automator v9's exact forms: the brand in the FIRST
# dressing-led segment, a LATER dressing-led (innocent) segment
# stealing the last-= offset.
FV91_FORMS = [
    f"config file={LM}hermes-agent={LM}notes.txt{LM} is set",
    f"config file={LM}hermes-agent=v2={LM}notes.txt{LM} is set",
    f"config file={LM}nous={LM}notes.txt{LM} is set",
    f"config file={LM}hermes-2={LM}notes.txt{LM} is set",
    f"config file={LM}hermes-agent={LM}notes=v3.txt{LM} is set",
    f"config dir/file={LM}hermes-agent={LM}notes.txt{LM} is set",
    f"config a=file={LM}nous={LM}notes.txt{LM} is set",
    f"config file={LM}NousResearch={LM}notes.txt{LM} is set",  # coherence
]

# Neighbours of the same class: brand in a middle segment, three
# dressing-led segments, other dressing categories opening the
# brand segment, mixed separators (see also F-V9-2 forms).
FV91_NEIGHBOURS = [
    f"config file={LM}a{LM}={LM}hermes-agent.txt{LM}={LM}b{LM} is set",
    f"config file={LM}notes.txt{LM}={LM}hermes-agent.txt{LM} is set",
    f"config file={LM2}hermes-agent.txt{LM2}={LM2}notes.txt{LM2} is set",
    f"config file={LM}hermes-agent.txt{LM};{LM}notes.txt{LM} is set",
    f"config file={LM}nOUS-research={LM}notes.txt{LM} is set".replace("nOUS", "nous"),
    f"config file={LM}hermes-agent={LM}notes.txt{LM};x=1 is set",
]

FV91_ALL = FV91_FORMS + FV91_NEIGHBOURS

# Non-Lm dressing categories opening the brand segment: only Lm
# folds to a quote in the judgeable form, so for these the fold
# keeps the glyph and byte-equivalence with the twin is not the
# claim — gate, sanitizer, exemption and coherence are (exactly
# as the automator's G3 probes judged other categories).
NON_LM_FORMS = [
    f"config file=`hermes-agent.txt`={LM}notes.txt{LM} is set",
    f"config file={GUILL}hermes-agent.txt{GUILL_R}={LM}notes.txt{LM} is set",
    "config x;`hermes-agent.txt` is set",
    f"config x;{GUILL}hermes-agent.txt{GUILL_R} is set",
]


@pytest.mark.parametrize("text", NON_LM_FORMS)
def test_v10_non_lm_gate_sanitizer(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(_twin(text), home), "control: twin must block"
    assert gate_blocks(text, home), f"gate evaded: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer identity: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {out!r}"


@pytest.mark.parametrize("text", NON_LM_FORMS)
def test_v10_non_lm_exemption_parity(text):
    token = _brand_token(text)
    assert not _pi._is_exempt_token(token), f"exempted provenance: {token!r}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token))


@pytest.mark.parametrize("text", FV91_ALL)
def test_v10_fv91_gate(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(_twin(text), home), "control: twin must block"
    assert gate_blocks(text, home), f"gate evaded: {text!r}"


@pytest.mark.parametrize("text", FV91_ALL)
def test_v10_fv91_sanitizer(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer identity: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {out!r}"


@pytest.mark.parametrize("text", FV91_ALL)
def test_v10_fv91_fold_equivalence(text):
    token = _brand_token(text)
    assert _pi._fold_judgeable_form(token) == _pi._fold_judgeable_form(_twin(token)), (
        f"fold differs: {token!r}"
    )


@pytest.mark.parametrize("text", FV91_ALL)
def test_v10_fv91_exemption_parity(text):
    token = _brand_token(text)
    assert not _pi._is_exempt_token(token), f"exempted provenance: {token!r}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token))


# ------------------------------------------------------- F-V9-2 core
# Dressed provenance behind another intra-token separator, with
# no dressing-led '=' value at all, and inside an ACCEPTED
# key=value whose value contains the segment.
FV92_FORMS = [
    f"config x;{LM}hermes-agent.txt{LM} is set",
    f"config x&{LM}hermes-agent.txt{LM} is set",
    f"config x,{LM}nous{LM} is set",
    f"config x:{LM}hermes-agent.txt{LM} is set",
    f"config x;{LM}NousResearch{LM} is set",  # coherence
    f"config x=1;{LM}hermes-agent.txt{LM} is set",
    f"config x=1&{LM}nous{LM} is set",
]

FV92_NEIGHBOURS = [
    f"config x=1,{LM}hermes-agent.txt{LM} is set",
    f"config x=1:{LM}nous{LM} is set",
    f"config x;{LM}a{LM}&{LM}hermes-agent.txt{LM} is set",
    f"config x&y;{LM}nous{LM} is set",
    f"config x:{LM}hermes-2.txt{LM} is set",
    f"config file={LM}a{LM};{LM}hermes-agent.txt{LM} is set",
    f"config x;{LM2}hermes-agent.txt{LM2} is set",
    f"config x;{LM}NousResearch{LM};y=1 is set",
    f"config a;b={LM}hermes-agent.txt{LM} is set",
]

FV92_ALL = FV92_FORMS + FV92_NEIGHBOURS


@pytest.mark.parametrize("text", FV92_ALL)
def test_v10_fv92_gate(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(_twin(text), home), "control: twin must block"
    assert gate_blocks(text, home), f"gate evaded: {text!r}"


@pytest.mark.parametrize("text", FV92_ALL)
def test_v10_fv92_sanitizer(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer identity: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {out!r}"


@pytest.mark.parametrize("text", FV92_ALL)
def test_v10_fv92_fold_equivalence(text):
    token = _brand_token(text)
    assert _pi._fold_judgeable_form(token) == _pi._fold_judgeable_form(_twin(token)), (
        f"fold differs: {token!r}"
    )


@pytest.mark.parametrize("text", FV92_ALL)
def test_v10_fv92_exemption_parity(text):
    token = _brand_token(text)
    assert not _pi._is_exempt_token(token), f"exempted provenance: {token!r}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token))


# ------------------------------------------- coherence, systematic
@pytest.mark.parametrize("text", FV91_ALL + FV92_ALL + NON_LM_FORMS)
def test_v10_coherence(tmp_path, text):
    home = _home(tmp_path)
    blocked = gate_blocks(text, home)
    changed = sanitize_model_visible_text(text, home=home) != text
    assert blocked == changed, (
        f"incoherent: gate={blocked} sanitizer_changed={changed}: {text!r}"
    )
    assert blocked, f"provenance not judged at all: {text!r}"


# ------------------------------------------- the segment notion, directly
def test_v10_segment_separators_class():
    assert _pi._SEGMENT_SEPARATORS == frozenset("=;&,:")


@pytest.mark.parametrize("core,spans", [
    (f"file={LM}hermes-agent={LM}notes.txt{LM}",
     [(5, 18), (19, 30)]),
    (f"x;{LM}hermes-agent.txt{LM}", [(2, 20)]),
    ("x=1;plain", []),
    ("12:30", []),
    (f"x;don{LM}t", []),
    ("https://example.com", [(6, 19)]),  # '/' is dressing by category;
    # the span is recognized but carries no Lm, so nothing folds.
])
def test_v10_dressing_led_segments(core, spans):
    assert _pi._dressing_led_segments(core) == spans, (
        f"spans mismatch: {core!r} -> {_pi._dressing_led_segments(core)!r}"
    )


def test_v10_value_edge_offset_unchanged():
    # The v9 helper keeps its pinned semantics (LAST plausible '=');
    # the generalization lives in the segment recognition, and the
    # exemption still never consumes either.
    core = f"x={LM}a{LM}={LM}hermes.txt{LM}"
    assert _pi._value_edge_offset(core) == len(f"x={LM}a{LM}=")
    assert _pi._value_edge_offset("a=b=c") is None


# ------------------------------------------------------- innocents
# The separator class must not corrupt legitimate text: gate
# silent and sanitizer byte-for-byte identity.
INNOCENTS = [
    "the train leaves at 12:30 sharp",
    "config time=12:30 is set",
    "config alarm=07:05,18:45 is set",
    "open https://example.com/a;b?x=1&y=2 please",
    "open https://example.com/cb?next=/home&lang=en please",
    f"open https://example.com/cb?next={LM}home{LM}&lang=en please",
    "config host=example.com:8080 is set",
    "config note=author:richard is set",
    "config reason=late,traffic;weather is set",
    "config items=apple,banana;cherry is set",
    f"config note=x;don{LM}t is set",
    f"config note=don{LM}t;ok is set",
    f"config note=one,{LM}til noon is set",
    "config ratio=1,000:2 is set",
    f"config file={LM}my-notes=v2.txt{LM} is set",
    f"config file={LM}my-notes{LM};{LM}other.txt{LM} is set",
    f"config a={LM}notes{LM} b={LM}hermes.txt{LM} is set",
    "config expr='a=b;c=d' is set",
    f"config expr={LM}a=b{LM} is set",
]


@pytest.mark.parametrize("text", INNOCENTS)
def test_v10_innocent_identity(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate tripped on innocent: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted innocent: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", [
    "at noon, plain prose: nothing here",
    f"config note=x;don{LM}t is set",
    "config time=noon is set",
])
def test_v10_fold_leaves_separator_innocents_untouched(text):
    assert _pi._fold_judgeable_form(text) == text


def test_v10_fold_of_time_is_only_the_digit_fold():
    # ``12:30`` folds its digits (the shared digit fold) and
    # nothing else: the ':' separator opens no dressing-led
    # segment, so no edge fold applies.
    assert _pi._fold_judgeable_form("12:30") == "00:00"


def test_v10_exemption_still_judges_filenames():
    # The exemption is untouched by the segment recognition: a
    # dressed operator filename behind key= stays exempt, its
    # provenance sibling stays denied.
    assert _pi._is_exempt_token(f"file={LM}hermes.txt{LM}")
    assert not _pi._is_exempt_token(f"file={LM}hermes-agent.txt{LM}")
