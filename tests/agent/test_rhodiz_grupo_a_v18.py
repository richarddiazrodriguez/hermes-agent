"""Grupo A v18 — regression tests for the automator-v17 counterexample (seventeenth correction round).

Automator v17 closed NO PROCEDE acotado with a single finding,
BAJO — the same enumeration species, one level further in
(F-V14-2 -> F-V15-1 -> F-V15-2 -> F-V16-1 -> here). This
battery pins the closure BY PROPERTY, not by spelling list:

- F-V17-1 (BAJO): the shared gap class of the split
  construction (``_BRAND_GAP_CLASS`` = ``_NOUS_GAP_CLASS``,
  the one discipline the v17 round declared for both brands)
  carried its modifier letters BY GLYPH — U+02BC and U+02C8,
  two members of category Lm — while every other family the
  class touches is judged by category on the judgeable form
  (digits Nd/No behind ``\\d``, the quote family folded to
  the straight quote). An Lm inside a token stands as itself
  in the judgeable form (the fold folds an Lm only at a
  token edge, to that same straight quote), so an unlisted
  Lm sitting in the gap was judged by nothing: U+02BB
  crossed the gap of Hermes and Nous alike, and U+02B9
  crossed the Nous gap — while U+02B9 in the Hermes gap was
  caught by the suffix-flex machinery instead, so the SAME
  glyph was judged differently by brand inside the class
  the round had declared shared. The closure derives the
  class's Lm members from the category itself
  (``_GAP_LM_FRAGMENT``, built from
  ``unicodedata.category`` at import time, in the style of
  ``_QUOTE_FOLD_EXCEPTIONS``): the category is the class and
  no glyph is enumerated. The sweeps below are generated
  from ``unicodedata.category`` at collection time and
  assert that EVERY member of Lm is caught in the gap of
  both brands, in the split and the glued constructions,
  doubled and interleaved with the class's other members —
  and that the innocent side does not move: an Lm inside an
  ordinary word (the ʻokina of Hawaiʻi, the apostrophe of
  donʼt) is a letter of that word, judged exactly as before,
  because the closure is the gap class, not a new fold.

NOT touched, by instruction: the one open owner decision of
the product surface (it appears nowhere in this round's
diff, in code or in name), the settled gate false positive
on ``url=...?next='hermes.txt'``, and G1d (its 150
automator-v12 probes must remain exactly G1d). O-V14-5 and
the panel observation on ``hermes-2024-v2.txt`` stay pinned
at their adjudicated verdicts.
"""
from __future__ import annotations

import re
import unicodedata

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    is_internal_maintenance_skill,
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


def _assert_caught(text, home):
    assert gate_blocks(text, home), f"gate evaded: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out != text, f"sanitizer identity: {text!r}"
    assert not gate_blocks(out, home), f"sanitizer output still blocked: {out!r}"


def _assert_innocent(text, home):
    assert not gate_blocks(text, home), f"gate tripped on innocent: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted innocent: {text!r} -> {out!r}"


def _category_members(categories):
    """Every codepoint whose Unicode category is in
    ``categories``, derived from the unicodedata table at
    collection time. The category is the class; no glyph is
    enumerated anywhere in this battery."""
    return [
        cp
        for cp in range(0x110000)
        if unicodedata.category(chr(cp)) in categories
    ]


def _cp_id(cp):
    return f"U+{cp:04X}"


_LM_CPS = _category_members({"Lm"})

# The gap forms of both brands: the split construction (a
# whitespace boundary inside the skeleton, the gap class
# between skeleton and suffix) and the glued construction
# (the whole skeleton, the gap class, the suffix).
_GAP_FORMS = [
    "the her mes{g}agent framework",
    "the hermes{g}agent framework",
    "built by no us{g}research team",
    "built by nous{g}research team",
]


# ------------------------------------------------------- F-V17-1
# The automator's three crossing forms, verbatim
# (AUTOMATOR-V17-probes.py, section S2).
@pytest.mark.parametrize("text", [
    "the her mes\u02bbagent framework",
    "built by no us\u02b9research team",
    "built by no us\u02bbresearch team",
])
def test_v18_fv17_1_automator_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


# The category sweep proper: EVERY member of Lm, generated
# from the category table, in the gap of both brands and
# both constructions.
@pytest.mark.parametrize("cp", _LM_CPS, ids=_cp_id)
@pytest.mark.parametrize("form", _GAP_FORMS)
def test_v18_fv17_1_lm_gap_sweep(tmp_path, cp, form):
    home = _home(tmp_path)
    _assert_caught(form.format(g=chr(cp)), home)


# The gap is a starred class: its members interleave. The
# whole category again, doubled in the gap, behind a digit
# of the class, and behind the class's whitespace.
@pytest.mark.parametrize("cp", _LM_CPS, ids=_cp_id)
@pytest.mark.parametrize("form", [
    "the her mes{g}{g}agent framework",
    "built by no us2{g}research team",
    "the her mes {g}agent framework",
])
def test_v18_fv17_1_lm_gap_interleaved(tmp_path, cp, form):
    home = _home(tmp_path)
    _assert_caught(form.format(g=chr(cp)), home)


# The class itself, pinned at its declared property: one
# class for both brands (the v17 parity), and the compiled
# class matches every member of the category it derives
# from — and still matches each member it carried before
# the derivation.
def test_v18_fv17_1_gap_class_is_the_category():
    assert _pi._BRAND_GAP_CLASS == _pi._NOUS_GAP_CLASS
    pattern = re.compile(_pi._BRAND_GAP_CLASS)
    for cp in _LM_CPS:
        assert pattern.fullmatch(chr(cp)), f"class misses {_cp_id(cp)}"
    for member in [" ", "-", "_", "2", ".", "'", "\u2019"]:
        assert pattern.fullmatch(member), f"class lost {member!r}"


# The fold does not move: an Lm inside a token stands in
# the judgeable form exactly as before — the closure is
# the gap class, not a new fold — and an edge Lm still
# folds to the straight quote.
@pytest.mark.parametrize("raw,folded", [
    ("the her mes\u02bbagent framework", "the her mes\u02bbagent framework"),
    ("built by no us\u02b9research team", "built by no us\u02b9research team"),
    ("don\u02bct", "don\u02bct"),
    ("x=\u02bchermes", "x='hermes"),
])
def test_v18_fv17_1_fold_form_pins(raw, folded):
    assert _pi._fold_judgeable_form(raw) == folded


# The innocent side: an Lm inside an ordinary word is a
# letter of that word. None of these carries a brand
# skeleton; all stay byte-for-byte identical, on the old
# head and the new alike.
@pytest.mark.parametrize("text", [
    "the meeting moved to 12:30, bring don\u02bct lists",
    "the \u02bbokina of Hawai\u02bbi is a letter of the word",
    "ka \u02bb\u014dlelo Hawai\u02bbi class starts at noon",
    "see \u02bb\u014dlelo.txt for the notes",
    "rock\u02bcn\u02bcroll night at the hall",
])
def test_v18_fv17_1_innocent_lm_identity(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# The standing pins the gap class has always carried do not
# move either: the pronoun's fragment is separated from the
# country's by case alone, dot or no dot, Lm or no Lm.
def test_v18_fv17_1_standing_pins(tmp_path):
    home = _home(tmp_path)
    _assert_innocent("built by no US. research team", home)
    _assert_innocent("at noon, plain prose: nothing here", home)
    _assert_innocent("see hermes.txt for details", home)
    assert is_internal_maintenance_skill("hermes-agent", home=home)
