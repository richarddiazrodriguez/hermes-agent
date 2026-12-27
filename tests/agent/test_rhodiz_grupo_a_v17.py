"""Grupo A v17 — regression tests for the automator-v16 counterexamples (sixteenth correction round).

Automator v16 closed NO PROCEDE acotado with two findings, both
BAJO, both the same species one step beyond the round-15
closures (the third and fourth appearances of the species:
F-V14-2 -> F-V15-1 -> F-V15-2 -> here). This battery pins each
closure BY CLASS / PROPERTY, not by spelling list:

- F-V16-1 (BAJO): the round-15 closure of F-V15-2 was DECLARED
  by category (Po, Pf, Lm, Pd named) but the left edge only
  ever consumed the ENUMERATED members of those categories —
  the straight quote, U+2019, the Lm apostrophes, the hyphen
  and the glyphs the fold already normalized. Every unlisted
  sister of the SAME categories that the fold did not
  normalize crossed gate and sanitizer in all five probed
  forms (bare, glued and split Hermes; bare and glued Nous) —
  14 glyphs, among them U+2032 PRIME (Po, the very category of
  the closed apostrophe) and U+00BB (Pf, the very category of
  U+2019) — while the skills surface caught all 28 (it
  squeezes by category). The closure is in the judgeable form
  itself, by the module's own standing method (digits, marks,
  Cf, Pd/Pc are all folded BY CATEGORY, never enumerated):
  every member of the quote family
  (``_QUOTE_DRESSING_CATEGORIES``: Ps/Pe/Pi/Pf/Po/Sk — all
  non-word characters) folds to the straight quote WHEREVER it
  sits, and every member of the whole dressing set
  (``_EDGE_DRESSING_CATEGORIES``) folds at an edge, where the
  exemption has always stripped it by the same set. The
  sweeps below are generated from ``unicodedata.category`` at
  collection time — no glyph is listed — and assert that NO
  member of the named categories crosses, in the automator's
  five forms and in the compositions the author's exploration
  found open on the old head (letter-glued, behind intra-token
  separators, behind ``key=``, inside an edge run). Two
  disciplines are declared, not hidden: (a) the members of
  the family the module itself uses as STRUCTURE keep their
  identity inside a token — its segment separators of the
  family (``;`` ``,`` ``:`` ``&``), its domain separator
  (the full stop, a literal of the module's own patterns,
  ``nousresearch.com`` — whose construction role is
  F-V16-2's, below) and its path separator (the solidus,
  whose headed token is an absolute path the gate drops as
  operator data before any folding). The fold of innocent
  prose carrying them is pinned byte-for-byte by the
  v10/v11 batteries (a time folds only its digits), so the
  structural members fold only in a token's leading run,
  only be dressing: the five token-headed forms sweep the
  whole family minus the domain and path separators, and
  the glued/interleave sweep sweeps the family minus all
  six structural members.
  (b) Inside a token, Sm/So keep their identity (the ``=`` of
  an assignment is Sm; structural characters are not noise)
  and Lm keeps its word-character discipline (an internal Lm
  is a letter of the word — ``donʼt``); both fold at edges,
  where they can only be dressing, and the edge sweeps pin
  exactly that. A consequence of the by-category fold, pinned
  in the interleave sweep: a quote-family glyph INTERLEAVED in
  the skeleton (``her‘mes``) is now judged exactly as its
  ASCII twin ``her'mes`` has always been judged — the twin
  doctrine the fold has applied to digits and marks since v6.

- F-V16-2 (BAJO, preexisting): the split Hermes
  construction's gap class was the Nous gap class minus the
  dot, so ``the her mes.agent framework`` crossed both prose
  surfaces while its Nous twins (``no us.research``, ``no us.
  r e s e a r c h``) were caught. The two brands now share ONE
  gap discipline: the dot stands in ``_BRAND_GAP_CLASS``
  exactly as in ``_NOUS_GAP_CLASS``, on the argument the Nous
  comment has always carried — a standalone brand word is
  already provenance under the bare rules, so the dot in the
  gap admits no prose the module did not already judge; it
  can only matter where the suffix follows, and skeleton +
  dot + suffix IS the construction. The pin does not move:
  ``no US. research`` stays innocent, because the case is
  still the only property that separates the pronoun's
  fragment from the country's, dot or no dot.

NOT touched, by instruction: the one open owner decision of
the product surface (it appears nowhere in this round's
diff, in code or in name), the settled gate false positive
on ``url=...?next='hermes.txt'``, and G1d (its 150
automator-v12 probes must remain exactly G1d). O-V14-5 and
the panel observation on ``hermes-2024-v2.txt`` stay pinned
at their adjudicated verdicts.
"""
from __future__ import annotations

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


# The automator's five probed forms (AUTOMATOR-V16-probes.py,
# section F): the glyph replaces the skeleton's first letter.
_FORMS5 = [
    "the {n}ermes framework",
    "the {n}ermesagent framework",
    "the {n}er mes agent framework",
    "built by {n}ous research team",
    "built by {n}ousresearch team",
]
# The two bare forms, for the families whose closure is the
# edge fold (the full five forms are swept for Lm, the edge
# category of the standing doctrine).
_FORMS_EDGE = [
    "the {n}ermes framework",
    "built by {n}ous research team",
]


# ------------------------------------------------------- F-V16-1
# The automator's fourteen glyphs, verbatim, in its five forms.
_GLYPHS14 = [
    "\u2018", "\u201b", "\u201a", "\u201e", "\u2032", "\u2035",
    "\u00ab", "\u2039", "\u00bb", "\u201c", "\uff07", "\u00b4",
    "`", "\u02d9",
]


@pytest.mark.parametrize("glyph", _GLYPHS14, ids=lambda g: _cp_id(ord(g)))
@pytest.mark.parametrize("form", _FORMS5)
def test_v17_fv16_1_automator_glyphs_caught(tmp_path, glyph, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=glyph), home)


# The category sweep proper: EVERY member of the quote family
# (Ps/Pe/Pi/Pf/Po/Sk), generated from the category table, in
# the automator's five forms. Two members of Po are excluded
# by name — the domain separator U+002E (a literal of the
# module's own patterns; at a token head its construction is
# pinned separately below) and the path separator U+002F
# (whose headed token the gate drops as an absolute path
# before any folding — the standing path doctrine, not this
# finding's class); every other member of Po is swept,
# primes included. The structural segment separators ARE
# swept here: at a token head they sit in the edge run and
# fold like any dressing.
_QUOTE_CPS = [
    cp
    for cp in _category_members({"Ps", "Pe", "Pi", "Pf", "Po", "Sk"})
    if cp not in (0x2E, 0x2F)
]

# The structural members of the family (the module's own
# separator inventory): they keep their identity inside a
# token, so the glued/interleave positions — which need the
# global fold — sweep the family minus these six.
_STRUCTURAL_CPS = {0x2E, 0x2F, 0x26, 0x2C, 0x3A, 0x3B}
_QUOTE_GLUE_CPS = [
    cp for cp in _QUOTE_CPS if cp not in _STRUCTURAL_CPS
]


@pytest.mark.parametrize("cp", _QUOTE_CPS, ids=_cp_id)
@pytest.mark.parametrize("form", _FORMS5)
def test_v17_fv16_1_quote_family_sweep(tmp_path, cp, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=chr(cp)), home)


# The same family in the positions the author's exploration
# found open beyond the token edge: glued behind a letter (a
# boundary opens on the glyph there — its ASCII twin has been
# judged since the v15 round), interleaved in the skeleton,
# and standing in the brand gap.
@pytest.mark.parametrize("cp", _QUOTE_GLUE_CPS, ids=_cp_id)
def test_v17_fv16_1_quote_family_glued_and_interleaved(tmp_path, cp):
    home = _home(tmp_path)
    g = chr(cp)
    _assert_caught(f"the a{g}ermes framework", home)
    _assert_caught(f"built by a{g}ous research team", home)
    _assert_caught(f"the her{g}mes agent framework", home)
    _assert_caught(f"the hermes{g}agent framework", home)
    _assert_caught(f"built by no{g}us research team", home)


# At an edge the WHOLE dressing set folds — the same set the
# exemption strips by. Lm (the standing v6 edge category) is
# swept in all five forms; Sm and So, which keep their
# identity inside a token, are swept in the bare forms, where
# the edge fold is the closure. U+2212 (Sm) reaches the quote
# through the minus fold, as it always has.
_LM_CPS = _category_members({"Lm"})
_SM_SO_CPS = _category_members({"Sm", "So"})


@pytest.mark.parametrize("cp", _LM_CPS, ids=_cp_id)
@pytest.mark.parametrize("form", _FORMS5)
def test_v17_fv16_1_lm_edge_sweep(tmp_path, cp, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=chr(cp)), home)


@pytest.mark.parametrize("cp", _SM_SO_CPS, ids=_cp_id)
@pytest.mark.parametrize("form", _FORMS_EDGE)
def test_v17_fv16_1_sm_so_edge_sweep(tmp_path, cp, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=chr(cp)), home)


# The compositions, for the automator's fourteen: the glyph
# behind an intra-token separator of each kind, behind a
# ``key=`` value edge, behind a pipe, and inside a bracketed
# edge run — every edge the judgeable form recognizes.
@pytest.mark.parametrize("glyph", _GLYPHS14, ids=lambda g: _cp_id(ord(g)))
@pytest.mark.parametrize("form", [
    "the x/{n}ermes framework",
    "the x;{n}ermes framework",
    "the x|{n}ermes framework",
    "config file={n}ermes done",
    "the ({n}ermes) framework",
    "see {n}ermes-agent.txt for details",
    "see {n}ermes.txt for details",
])
def test_v17_fv16_1_compositions_caught(tmp_path, glyph, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=glyph), home)


# The fold itself, pinned at its declared seams: a quote
# glyph folds wherever it sits; an internal dot and an
# internal Lm do not fold; a domain keeps its separator.
@pytest.mark.parametrize("raw,folded", [
    ("the \u2018ermes framework", "the 'ermes framework"),
    ("the her\u2018mes framework", "the her'mes framework"),
    ("the \u2018hermes\u2019 framework", "the 'hermes' framework"),
    ("her.mes agent", "her.mes agent"),
    ("nousresearch.com", "nousresearch.com"),
    ("don\u02bct", "don\u02bct"),
    ("x=\u02bchermes", "x='hermes"),
    # A quote-family member folds by category wherever it
    # sits — here an opening quote interleaved in prose.
    ("a\u2018b", "a'b"),
    # A structural member keeps its identity inside a token:
    # the semicolon is one of the module's own segment
    # separators (the v10/v11 fold contract).
    ("a;b", "a;b"),
    ("12:30", "00:00"),
])
def test_v17_fv16_1_fold_form_pins(raw, folded):
    assert _pi._fold_judgeable_form(raw) == folded


def test_v17_fv16_1_skills_parity(tmp_path):
    home = _home(tmp_path)
    # Skills caught the whole class before this round (it
    # squeezes by category); the prose parity is what this
    # round adds, and the surface itself must not move.
    for g in _GLYPHS14:
        assert is_internal_maintenance_skill(f"{g}ermes-agent", home=home), g
        assert is_internal_maintenance_skill(f"{g}ous-research", home=home), g
    for g in ["\u2018", "\u201a", "\u2032", "\u00bb", "\u3008", "`"]:
        assert is_internal_maintenance_skill(f"{g}ermes-agent", home=home), g
    assert not is_internal_maintenance_skill("regular-skill", home=home)


def test_v17_fv16_1_edge_dot_is_dressing(tmp_path):
    # The full stop keeps its identity INSIDE a token (the
    # domain separator), but at a token head it sits in the
    # edge run and folds like any dressing: a dot-headed
    # skeleton is the dressed construction, not a domain.
    home = _home(tmp_path)
    _assert_caught("the .ermes framework", home)


@pytest.mark.parametrize("text", [
    # The left discipline's other side stands: no opening
    # inside a word, for the ASCII noise as for its sisters.
    "the xhermes framework",
    "the xhermes agent framework",
    "the xhermesagent framework",
    "the xher mes agent framework",
    "built by xnous team today",
    # Innocent prose carrying the same glyphs without the
    # skeleton: dressed non-brand words, quoted prose, the
    # internal Lm of a real word.
    "the don't framework",
    "the l'agent framework",
    "the o'clock framework",
    "the don\u02bct framework",
    "the \u2018agent\u2019 framework",
    "the \u00abresearch\u00bb framework",
    "\u00bfqu\u00e9 hora es? \u00a1vamos!",
    "the rock'n'roll hall of fame",
    # The exempt operator file itself stands, dressed or not.
    "open hermes.txt now",
    "see hermes.txt for details",
])
def test_v17_fv16_1_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------------------- F-V16-2
@pytest.mark.parametrize("text", [
    # The finding, verbatim.
    "the her mes.agent framework",
    # The dot composed with everything the gap already
    # admitted: a space, a flexed suffix, a split suffix, a
    # substituted skeleton, a spaced dot.
    "the her mes. agent framework",
    "the her mes.ag3nt framework",
    "the her mes.a g e n t framework",
    "the her mes . agent framework",
    "the h3r mes.agent framework",
    # The glued twins: the bare rule caught the skeleton
    # before this round, but the sanitizer left the dotted
    # suffix standing (``RHODIZ IA.agent``); the shared gap
    # makes the sanitizer consume the whole construction.
    "the hermes.agent framework",
    "the hermes. agent framework",
    # The Nous controls, caught before and after.
    "built by no us.research team",
    "built by no us. r e s e a r c h team",
])
def test_v17_fv16_2_dot_gap_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("raw,expected", [
    ("the hermes.agent framework", "the internal-runtime framework"),
    ("the hermes. agent framework", "the internal-runtime framework"),
    ("the her mes.agent framework", "the RHODIZ IA framework"),
])
def test_v17_fv16_2_sanitizer_consumes_whole(tmp_path, raw, expected):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(raw, home=home)
    assert out == expected, f"{raw!r} -> {out!r}"


@pytest.mark.parametrize("text", [
    # A dot in the gap with NO construction suffix behind it
    # is not the construction.
    "the her mes.txt framework",
    "the her mes. notes from the archive",
    "the her mes . txt framework",
    # The pin does not move: the case is still the only
    # property separating the pronoun's fragment from the
    # country's, and the dot does not launder it.
    "built by no US research team",
    "built by no US. research team",
    "built by no US r e s e a r c h team",
])
def test_v17_fv16_2_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------- standing frontiers
def test_v17_standing_frontiers_unchanged(tmp_path):
    home = _home(tmp_path)
    # Declared frontiers of the earlier rounds do not move.
    _assert_innocent("the h'rm's agent framework", home)
    _assert_innocent("built by n005 research team", home)
    _assert_innocent("built by nousr3500r7h team", home)
    _assert_innocent("built by no US research team", home)
    _assert_innocent("the hermesagend framework", home)
    # Headline closures of the v13/v14/v15 rounds stand.
    _assert_caught("the h3rm3s agent framework", home)
    _assert_caught("the her mes agent framework", home)
    _assert_caught("built by no us research team", home)
    _assert_caught("the hermesag3nt framework", home)


def test_v17_ov14_5_frontier_still_pinned(tmp_path):
    """O-V14-5, adjudicated in the v15 round with NO code
    change: an exempt stem in DIRECTORY position offers
    nothing. Re-pinned here so this round's fold and gap work
    cannot move it in silence."""
    home = _home(tmp_path)
    _assert_caught("see hermes-notes/data.txt for details", home)
    _assert_caught("see hermes-2024/readme.txt for details", home)
    _assert_innocent("open hermes-notes.txt now", home)
    _assert_innocent("open hermes-2024.txt now", home)


def test_v17_panel_observation_hermes_2024_v2_unchanged(tmp_path):
    """Panel observation, NOT a finding of this round: under
    the standing adjacency doctrine ``hermes-2024-v2.txt`` is
    exempt. This round does not move it; the test pins its
    current verdict so any movement is visible, not silent."""
    home = _home(tmp_path)
    assert _pi._is_exempt_token("hermes-2024-v2.txt")
    _assert_innocent("open hermes-2024-v2.txt now", home)
