"""Grupo A v12 — regression tests for the automator-v11 counterexample (eleventh correction round).

F-V11-1 (MEDIO): a combining mark M* (Mn/Mc/Me) interposed
between a separator and an Lm run (opening), between a closing
Lm run and a separator or a core end (closing), or at the very
start of the core ``protects`` the run: ``_separator_edge_lm_spans``
judged the flank by the category of the IMMEDIATE character only,
a mark is a word character, and the run was judged internal even
though the mark's own base is the separator itself. The dressed
form evaded gate and sanitizer while its twin — separator + the
same mark + a true quote — blocked and was sanitized.

The correction applies the rationale the module already declares
for marks (``_is_word_char``: "a mark continues the character it
dresses, so the flank it presents is that character's"): the
flank that judges an Lm run is the EFFECTIVE flank — the first
non-mark character reached by skipping the combining marks
interposed on that side, or the core end when the marks run out.
A mark on a separator presents a separator; a mark on a letter
or digit keeps presenting a word character, so the ``donʼt``
principle is untouched: an Lm flanked by effective word
characters on both sides is internal and is never folded, and
the automator's settled classification (mark on a letter/digit
glued to a brand is NOT a finding) is pinned here as a control,
not reopened. One shared effective-flank definition subsumes
the opening, closing, core-start and core-end positions; no
position is patched separately.

Settled for the panel and NOT touched: F-D, F-V5-4, F-V6-5, the
mark-after-dressing frontier in its settled form (a mark/digit
glued behind the opening dressing of a bare token and of a valid
split, with parity), and the pre-existing gate false positive on
``url=…?next='hermes.txt'``.
"""
from __future__ import annotations

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)

LM = "\u02bc"     # Lm modifier letter apostrophe
LM2 = "\u02c8"    # Lm modifier letter vertical line
MN = "\u0301"     # Mn combining acute accent
MN2 = "\u0357"    # Mn combining dot above right
MC = "\u093e"     # Mc spacing mark (Devanagari sign AA)
ME = "\u20e3"     # Me combining enclosing keycap
MARKS = [MN, MN2, MC, ME]


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def gate_blocks(text, home):
    try:
        assert_rhodiz_model_context_clean(text, home=home)
        return False
    except RuntimeError:
        return True


def _twin(text):
    return text.replace(LM, "'").replace(LM2, "'")


def _brand_token(text):
    for token in text.split():
        low = token.lower()
        if "hermes" in low or "nous" in low:
            return token
    raise AssertionError(text)


def _assert_caught(text, home):
    assert gate_blocks(_twin(text), home), f"control: twin must block: {text!r}"
    assert gate_blocks(text, home), f"gate evaded: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer identity: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {out!r}"


def _assert_parity(text, home):
    twin = _twin(text)
    assert gate_blocks(text, home) == gate_blocks(twin, home), (
        f"gate parity broken: {text!r}"
    )
    changed = sanitize_model_visible_text(text, home=home) != text
    twin_changed = sanitize_model_visible_text(twin, home=home) != twin
    assert changed == twin_changed, f"sanitizer parity broken: {text!r}"
    token = _brand_token(text)
    twin_token = _twin(token)
    assert _pi._fold_judgeable_form(token) == _pi._fold_judgeable_form(twin_token), (
        f"fold differs: {token!r} -> {_pi._fold_judgeable_form(token)!r} "
        f"vs {_pi._fold_judgeable_form(twin_token)!r}"
    )
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(twin_token), (
        f"exemption differs: {token!r}"
    )


CONSTRUCTIONS = ["hermes-agent.txt", "hermes-2.txt", "nous", "NousResearch"]

# --------------------------------------- F-V11-1: opening shield
# Separator + combining mark + Lm run + brand: the mark dresses
# the SEPARATOR, so the run's effective opening flank is the
# separator. The automator-v11 opening matrix, verbatim in shape:
# 14 separators x 4 marks x 4 constructions, caught and parity
# as separate tests so the red maps exactly.
SHIELD_SEPS = ["/", "|", "?", "#", "_", "=", ";", ":", "&", ",", ".", "-", "(", "~"]


def _opening_text(sep, mark, construction):
    return f"config x{sep}{mark}{LM}{construction}{LM} is set"


@pytest.mark.parametrize("sep", SHIELD_SEPS)
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v12_mark_shield_opening_caught(tmp_path, sep, mark, construction):
    _assert_caught(_opening_text(sep, mark, construction), _home(tmp_path))


@pytest.mark.parametrize("sep", SHIELD_SEPS)
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v12_mark_shield_opening_parity(tmp_path, sep, mark, construction):
    _assert_parity(_opening_text(sep, mark, construction), _home(tmp_path))


# --------------------------------------- F-V11-1: core start
# The token itself opens with mark + Lm: the mark's base is the
# core start, the other core end by property.
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v12_mark_shield_core_start(tmp_path, mark, construction):
    text = f"config {mark}{LM}{construction}{LM} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


# --------------------------------------- F-V11-1: mark chains, URL,
# split phrase, Nous coherence, path surfaces, neighbours
@pytest.mark.parametrize("m1,m2", [
    (MN, MN), (MN2, MN2), (MC, MC), (ME, ME),
    (MN, MC), (MC, ME), (ME, MN2), (MN2, MN),
])
def test_v12_mark_chain_shield(tmp_path, m1, m2):
    text = f"config x/{m1}{m2}{LM}hermes-agent.txt{LM} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_url(tmp_path, mark):
    text = f"open https://example.com/{mark}{LM}hermes-agent.txt{LM} please"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_split_phrase(tmp_path, mark):
    text = f"config x/{mark}{LM}hermes agent is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_nous_coherence(tmp_path, mark):
    home = _home(tmp_path)
    text = f"config x/{mark}{LM}NousResearch{LM} is set"
    blocked = gate_blocks(text, home)
    changed = sanitize_model_visible_text(text, home=home) != text
    assert blocked == changed, (
        f"incoherent: gate={blocked} sanitizer_changed={changed}: {text!r}"
    )
    assert blocked, f"provenance not judged at all: {text!r}"
    _assert_parity(text, home)


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_path_surface_parity(tmp_path, mark):
    text = f"config path=dir/{mark}{LM}hermes-agent.txt{LM} is set"
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_neighbour_value_sep(tmp_path, mark):
    text = f"config x=1/{mark}{LM}hermes-agent.txt{LM} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_neighbour_deeper_segment(tmp_path, mark):
    text = f"config x/y/{mark}{LM}nOUS{LM} is set".replace("nOUS", "nous")
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


# --------------------------------------- F-V11-1: closing shield
# A bare brand closes with an Lm run followed by a combining
# mark and then a separator / the token end. The mark dresses
# the Lm run itself (a letter); looking through the mark, the
# run's effective closing flank is that separator or core end.
CLOSE_SEPS = ["/", ";", ",", ":", "|", "#"]


@pytest.mark.parametrize("sep", CLOSE_SEPS)
@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_closing_nous(tmp_path, sep, mark):
    text = f"config x/nous{LM}{mark}{sep}y is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_closing_at_end(tmp_path, mark):
    text = f"config x/nous{LM}{mark} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_closing_hermes_parity(tmp_path, mark):
    text = f"config x/hermes{LM}{mark};y is set"
    _assert_parity(text, _home(tmp_path))


# Core-end symmetry of the core-start case: the closing run is
# followed by a mark that runs into the very end of the token.
@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_closing_run_mark_at_token_end_parity(tmp_path, mark):
    text = f"config x/{LM}hermes-agent.txt{LM}{mark} is set"
    _assert_parity(text, _home(tmp_path))


# --------------------------------------- F-V11-1: sibling shapes
# The other Lm glyph behind the shield, and a double Lm run
# behind the shield.
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("construction", ["hermes-agent.txt", "nous"])
def test_v12_mark_shield_lm2(tmp_path, mark, construction):
    text = f"config x/{mark}{LM2}{construction}{LM2} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


@pytest.mark.parametrize("sep", ["/", "_", "="])
@pytest.mark.parametrize("mark", MARKS)
def test_v12_mark_shield_double_lm_run(tmp_path, sep, mark):
    text = f"config x{sep}{mark}{LM}{LM}hermes-agent.txt{LM}{LM} is set"
    _assert_caught(text, _home(tmp_path))
    _assert_parity(text, _home(tmp_path))


# --------------------------------------- the effective flank, directly
def test_v12_word_char_property_unchanged():
    # The property itself does not move: a mark is still a word
    # character IN ISOLATION (it continues its base); what changes
    # is only which character judges the flank.
    for ch in "aZ09\u00e9\u4e2d":
        assert _pi._is_word_char(ch), f"not a word char: {ch!r}"
    assert _pi._is_word_char(LM)
    for mark in MARKS:
        assert _pi._is_word_char(mark)
    for ch in "/|?#+~.-_@!%*^\\()[]{}`=;&,: \t'\"":
        assert not _pi._is_word_char(ch), f"word char: {ch!r}"


@pytest.mark.parametrize("core,spans", [
    # opening: mark on a separator presents the separator
    (f"x/{MN}{LM}hermes-agent.txt{LM}", [(3, 4), (20, 21)]),
    # opening: a chain of marks on a separator, mixed categories
    (f"x/{MN}{MC}{LM}hermes{LM}", [(4, 5), (11, 12)]),
    # closing: mark on the closing run, separator behind it
    (f"x/nous{LM}{MN};y", [(6, 7)]),
    # closing: mark on the closing run, core end behind it
    (f"x/nous{LM}{MN}", [(6, 7)]),
    # core start: the mark's base is the core end itself
    (f"{MN}{LM}hermes{LM}", [(1, 2), (8, 9)]),
    # core end: closing run + mark running into the token end
    (f"{LM}hermes{LM}{MN}", [(0, 1), (7, 8)]),
    (f"x/{LM}hermes-agent.txt{LM}{MN}", [(2, 3), (19, 20)]),
    # CONTROL: mark on a LETTER opens no edge — the run stays
    # internal on that side (the donʼt principle, by design)
    (f"don{MN}{LM}t", []),
    (f"x;don{MN}{LM}t", []),
    # CONTROL: mark on a DIGIT opens no edge either
    (f"a1{MN}{LM}s", []),
    # CONTROL: mark on the closing run with a LETTER behind it:
    # the run is internal — the closing skip does not overreach
    (f"ab{LM}{MN}cd", []),
    # CONTROL: a mark chain on a letter is still a word flank;
    # only the run's OTHER flank (the core end) is an edge here
    (f"a{MN}{LM}hermes{LM}", [(9, 10)]),
    (f"ab{MN}{MC}{LM}c", []),
])
def test_v12_effective_flank_spans(core, spans):
    assert _pi._separator_edge_lm_spans(core) == spans, (
        f"spans mismatch: {core!r} -> {_pi._separator_edge_lm_spans(core)!r}"
    )


# --------------------------------------- controls: mark on a word
# character does NOT open an edge (settled classification)
@pytest.mark.parametrize("text,folded", [
    # the mark folds to 0 like every mark; the Lm behind it —
    # its base a letter — is NOT folded to a quote
    (f"config note=don{MN}{LM}t is set", f"config note=don0{LM}t is set"),
    (f"config note=don{MC}{LM}t is set", f"config note=don0{LM}t is set"),
    (f"config ab{LM}{MN}cd is set", f"config ab{LM}0cd is set"),
])
def test_v12_fold_mark_on_word_char_leaves_lm(text, folded):
    assert _pi._fold_judgeable_form(text) == folded


INNOCENTS = [
    f"config note=don{LM}t is set",
    f"config note=don{MN}{LM}t is set",
    f"config note=don{MC}{LM}t is set",
    f"config note=don{ME}{LM}t is set",
    f"config x;don{MN}{LM}t is set",
    f"config ab{LM}{MN}cd is set",
    f"config note=caf\u00e9{LM}s is set",
    # a mark-shielded INNOCENT name: no brand skeleton follows,
    # so nothing is judged or rewritten on either surface
    f"config x/{MN}{LM}notes.txt{LM} is set",
    f"config x/{MC}{LM}notes{LM} is set",
    f"open https://example.com/{MN}{LM}notes.txt{LM} please",
    # words carrying combining marks, no Lm at all
    "config note=cafe\u0301 is set",
    f"config note=a{MN}b{MC}c is set",
    "the time is 12:30:45 today",
    "the date is 2026-12-25 today",
    f"config my_file{LM}s.txt is set",
]


@pytest.mark.parametrize("text", INNOCENTS)
def test_v12_innocent_identity(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate tripped on innocent: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted innocent: {text!r} -> {out!r}"


# --------------------------------------- exemption parity under the shield
@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("stem", ["hermes.txt", "hermes-agent.txt"])
def test_v12_shielded_path_exemption_parity(mark, stem):
    token = f"path=dir/{mark}{LM}{stem}{LM}"
    assert _pi._is_exempt_token(token) == _pi._is_exempt_token(_twin(token)), (
        f"exemption parity differs: {token!r}"
    )
