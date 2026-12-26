"""Grupo A v16 — regression tests for the automator-v15 counterexamples (fifteenth correction round).

Automator v15 closed NO PROCEDE acotado with two findings, both
in the frontier the v15 battery itself had declared. This
battery pins each closure BY CLASS / PROPERTY, not by spelling
list:

- F-V15-1 (MEDIO): the split skeleton's construction flexed
  only its FIRST word (the F-V14-2 closure) and still ended in
  the LITERAL suffix: ``her mes ag3nt``, ``no us r3search``,
  the suffix itself split (``her mes a g e n t``), and every
  other partition x substitution composition in the SUFFIX
  crossed the prose whole (gate open, sanitizer identity) while
  skills, which squeezes separators and flexes BOTH words,
  judged it. The unsplit spaced twin was covered only
  incidentally, by the bare-token rule; in the split form no
  bare token exists, so the closure may not lean on that
  incidentality. The split patterns now compose their suffix
  from the SAME single source (``_flex_roles``): the flexed
  suffix (``_flex_word``) or the split suffix
  (``_split_construction``), in gate and sanitizer alike, and
  the sweeps below cross partition x substitution in BOTH
  words of the construction.

- F-V15-2 (BAJO): the v15 battery's declared anchor note,
  adjudicated BY THE AUTOMATOR as a finding: a GENERIC
  substitution at the skeleton's FIRST letter whose noise is
  a non-word character (``'ermes``, ``'er mes agent``,
  ``'ous``, ``'o us research``) stood open on every surface
  whose pattern anchors at ``\\b`` — a match cannot start on
  the apostrophe (no boundary between two non-word
  characters), and starting one letter later misaligns the
  first slot; the digit twin (``3ermes``) is a word character
  and was always caught. The brand patterns now open on the
  SHARED left edge (``_BRAND_LEFT``): a word boundary as
  before, or the generic noise itself when that noise heads
  the token (preceded by a non-word character or the start of
  the string). The only start still refused is INSIDE a word
  (word character on both sides), which is exactly the
  discipline that keeps ``xhermes`` innocent. Standing
  behaviour the union preserves, pinned below: ``a'ermes``
  was ALREADY judged before this round, because ``\\b`` fires
  on the word-to-noise transition after ``a`` — the new edge
  is a union, not a replacement, and loses no judged form.
  On the skills surface the same class is closed on the
  surface's own terms: squeezing deletes separator-class
  noise, so a heading skeleton whose first letter was
  replaced by such noise reaches the flex discipline with
  that slot's noise already gone; the skills constructions
  therefore admit the heading word with its first generic
  substitution rendered empty (``leading_generic_may_vanish``
  — used ONLY there). Bare brand words stay out of the
  skills scope for every spelling, plain included (``hermes``
  alone was never a skills construction).

NOT touched, by instruction: F-D, the settled gate false
positive on ``url=...?next='hermes.txt'``, and G1d (its 150
automator-v12 probes must remain exactly G1d). O-V14-5 and
the panel observation on ``hermes-2024-v2.txt`` stay pinned
at their adjudicated verdicts.
"""
from __future__ import annotations

import itertools

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    filter_internal_skill_prompt,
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


def _partitions(word):
    n = len(word)
    for mask in range(1, 1 << (n - 1)):
        frag = word[0]
        parts = []
        for i in range(1, n):
            if mask & (1 << (i - 1)):
                parts.append(frag)
                frag = word[i]
            else:
                frag += word[i]
        parts.append(frag)
        yield parts


def _split_render(word, subs, mask):
    """``word`` with substitutions {pos: char} applied, split at
    the boundaries in ``mask`` (bit j = boundary after slot j),
    fragments joined by one space."""
    chars = list(word)
    for pos, ch in subs.items():
        chars[pos] = ch
    parts, frag = [], chars[0]
    for i in range(1, len(word)):
        if mask & (1 << (i - 1)):
            parts.append(frag)
            frag = chars[i]
        else:
            frag += chars[i]
    parts.append(frag)
    return " ".join(parts)


def _masks(word, *, fragments=None):
    n = len(word)
    out = []
    for mask in range(1, 1 << (n - 1)):
        if fragments is not None and mask.bit_count() + 1 != fragments:
            continue
        out.append(mask)
    return out


def _sub_render(word, subs):
    chars = list(word)
    for pos, ch in subs.items():
        chars[pos] = ch
    return "".join(chars)


# ------------------------------------------------------- F-V15-1
# The automator's eleven forms, verbatim: split skeleton with a
# substituted — or itself split — suffix.
@pytest.mark.parametrize("text", [
    "the her mes ag3nt framework",
    "the her mes ag'nt framework",
    "the her mes 4g3nt framework",
    "built by no us r3search team",
    "built by no us r3s3arch team",
    "built by no us r'search team",
    "built by n0 us r3search team",
    "the her  mes  ag3nt framework",
    "the her mes a g e n t framework",
    "built by no us r e s e a r c h team",
    "the h3r mes ag3nt framework",
])
def test_v16_fv15_1_automator_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


# The suffix judged with the unsplit flex discipline against
# EVERY partition of the skeleton: plain, one digit or one
# generic substitution at any suffix slot, and the adjudicated
# mixed/pair families, all inside the single ledger.
def _suffix_renderings(word):
    out = {"plain": word}
    for pos in range(len(word)):
        out[f"dig{pos}"] = _sub_render(word, {pos: "3"})
        out[f"gen{pos}"] = _sub_render(word, {pos: "'"})
    out["pair02"] = _sub_render(word, {0: "4", 2: "3"})
    mid = len(word) // 2
    out["mixed"] = _sub_render(word, {0: "4", mid: "'"})
    return out


@pytest.mark.parametrize("parts", list(_partitions("hermes")))
@pytest.mark.parametrize("suffix", list(_suffix_renderings("agent").values()))
def test_v16_fv15_1_hermes_suffix_flex_sweep(tmp_path, parts, suffix):
    home = _home(tmp_path)
    _assert_caught(f"the {' '.join(parts)} {suffix} framework", home)


@pytest.mark.parametrize("parts", list(_partitions("nous")))
@pytest.mark.parametrize("suffix", list(_suffix_renderings("research").values()))
def test_v16_fv15_1_nous_suffix_flex_sweep(tmp_path, parts, suffix):
    home = _home(tmp_path)
    _assert_caught(f"built by {' '.join(parts)} {suffix} team", home)


# The suffix itself split, against every partition of the
# skeleton, both words plain: partition x partition.
@pytest.mark.parametrize("skel_parts", list(_partitions("hermes")))
@pytest.mark.parametrize("suf_parts", list(_partitions("agent")))
def test_v16_fv15_1_hermes_both_split_sweep(tmp_path, skel_parts, suf_parts):
    home = _home(tmp_path)
    _assert_caught(f"the {' '.join(skel_parts)} {' '.join(suf_parts)} framework", home)


@pytest.mark.parametrize("skel_parts", list(_partitions("nous")))
@pytest.mark.parametrize("suf_parts", list(_partitions("research")))
def test_v16_fv15_1_nous_both_split_sweep(tmp_path, skel_parts, suf_parts):
    home = _home(tmp_path)
    _assert_caught(f"built by {' '.join(skel_parts)} {' '.join(suf_parts)} team", home)


# Both words substituted at once, skeleton split: a single
# substitution inside a split skeleton fragment composed with
# a single substitution in the (contiguous or split) suffix.
@pytest.mark.parametrize("mask", _masks("hermes", fragments=2))
@pytest.mark.parametrize("spos", range(6))
@pytest.mark.parametrize("suffix", [
    _sub_render("agent", {2: "3"}), _sub_render("agent", {2: "'"}),
    _sub_render("agent", {0: "3"}), _sub_render("agent", {0: "'"}),
])
def test_v16_fv15_1_hermes_both_substituted(tmp_path, mask, spos, suffix):
    home = _home(tmp_path)
    skel = _split_render("hermes", {spos: "3"}, mask)
    _assert_caught(f"the {skel} {suffix} framework", home)


@pytest.mark.parametrize("mask", _masks("nous", fragments=2))
@pytest.mark.parametrize("spos", range(4))
@pytest.mark.parametrize("suffix", [
    _sub_render("research", {4: "3"}), _sub_render("research", {4: "'"}),
    _sub_render("research", {0: "3"}), _sub_render("research", {0: "'"}),
])
def test_v16_fv15_1_nous_both_substituted(tmp_path, mask, spos, suffix):
    home = _home(tmp_path)
    skel = _split_render("nous", {spos: "0"}, mask)
    _assert_caught(f"built by {skel} {suffix} team", home)


@pytest.mark.parametrize("mask", _masks("agent"))
def test_v16_fv15_1_hermes_sub_skeleton_split_suffix(tmp_path, mask):
    home = _home(tmp_path)
    suffix = _split_render("agent", {}, mask)
    _assert_caught(f"the h3r mes {suffix} framework", home)


@pytest.mark.parametrize("text", [
    # Whitespace runs composed with the flexed suffix.
    "the her  mes  ag3nt framework",
    "built by no  us  r3search team",
    "the her mes  a g e n t framework",
    # The pin twin with a flexed suffix: case is still the
    # only property separating it, and it still separates.
    "built by no US r3search team",
    "built by no US r e s e a r c h team",
])
def test_v16_fv15_1_runs_and_pin(tmp_path, text):
    home = _home(tmp_path)
    if " US " in text:
        _assert_innocent(text, home)
    else:
        _assert_caught(text, home)


@pytest.mark.parametrize("text", [
    # A split neighbour whose suffix does not spell the flex
    # skeleton stays innocent, split or not: ``agenda`` /
    # ``agend`` are not ``agent`` under any admitted
    # substitution (a letter is not noise).
    "the her mes agend framework",
    "the her mes agenda notes",
    "the her mes a genda notes",
    # The single ledger binds the suffix too: three digit
    # substitutions in ``agent`` (budget 2), two GENERIC
    # substitutions in one suffix (the generic cap of one),
    # and a mixed total beyond the budget stay outside.
    "the her mes 4g3n7 framework",
    "the her mes 'g'nt framework",
    "the her mes 4g'n7 framework",
    "built by no us rese'rc' team",
    "built by no us r3s3'57h team",
    # Split skeleton with NO construction suffix at all.
    "the her mes notes from the archive",
    "built by no us team today",
])
def test_v16_fv15_1_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v16_fv15_1_skills_parity(tmp_path):
    home = _home(tmp_path)
    # Skills already judged this composition (it squeezes
    # separators and flexes both words); the prose parity is
    # what this round adds. Both directions pinned.
    assert is_internal_maintenance_skill("her-mes-ag3nt", home=home)
    assert is_internal_maintenance_skill("no-us-r3search", home=home)
    assert not is_internal_maintenance_skill("regular-skill", home=home)


# ------------------------------------------------------- F-V15-2
# A generic substitution at the skeleton's FIRST letter whose
# noise is a non-word character, on every surface. The noise
# class is judged BY CATEGORY through its standing members:
# Po ('), Pf (U+2019), Lm (U+02BC, U+02C8) and Pd (-).
_NOISES = ["'", "\u2019", "\u02bc", "\u02c8", "-"]


@pytest.mark.parametrize("nz", _NOISES)
@pytest.mark.parametrize("form", [
    "the {n}ermes framework",
    "the {n}ermes agent framework",
    "the {n}ermesagent framework",
    "the {n}er mes agent framework",
    "the {n}e r m e s agent framework",
])
def test_v16_fv15_2_hermes_anchor_forms_caught(tmp_path, nz, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=nz), home)


@pytest.mark.parametrize("nz", _NOISES)
@pytest.mark.parametrize("form", [
    "built by {n}ous research team",
    "built by {n}ousresearch team",
    "built by {n}ous team",
    "built by {n}o us research team",
    "built by {n}o u s research team",
])
def test_v16_fv15_2_nous_anchor_forms_caught(tmp_path, nz, form):
    home = _home(tmp_path)
    _assert_caught(form.format(n=nz), home)


@pytest.mark.parametrize("j", range(1, 6))
@pytest.mark.parametrize("nz", ["'", "\u02bc"])
def test_v16_fv15_2_hermes_leading_generic_mixed_caught(tmp_path, nz, j):
    # The family battery v15 had to SKIP by construction
    # (mixed pairs with the generic at slot 0, excluded by the
    # anchor note): with the anchor closed they are judged in
    # prose like every other mixed pair — no skip here.
    home = _home(tmp_path)
    chars = list("hermes")
    chars[0] = nz
    chars[j] = "3"
    _assert_caught(f"the {''.join(chars)} agent framework", home)


@pytest.mark.parametrize("nz", _NOISES)
def test_v16_fv15_2_skills_anchor_forms(tmp_path, nz):
    home = _home(tmp_path)
    # The skills surface judges the squeezed form: separator-
    # class noise is squeezed away, so the noise-headed
    # construction reaches the flex discipline with the first
    # slot's noise gone — judged there by the surface's own
    # declared adaptation (see the module docstring above).
    assert is_internal_maintenance_skill(f"{nz}ermes-agent", home=home)
    assert is_internal_maintenance_skill(f"{nz}ous-research", home=home)
    assert is_internal_maintenance_skill(f"inspecting-{nz}ermes", home=home)
    text = f"- {nz}ermes-agent: internals\n- cooking-basics: recipes"
    out = filter_internal_skill_prompt(text, home=home)
    assert "ermes-agent" not in out
    assert "cooking-basics" in out


def test_v16_fv15_2_skills_squeezed_closure_scope(tmp_path):
    home = _home(tmp_path)
    # The squeezed form of the noise-headed construction is
    # the skeleton with its first letter gone; on THIS
    # surface (unanchored substring judgment over the squeezed
    # form) the two are one form, and it is judged.
    assert is_internal_maintenance_skill("ermes-agent", home=home)
    assert is_internal_maintenance_skill("ous-research", home=home)
    assert is_internal_maintenance_skill("inspecting-ermes", home=home)
    # Bare brand words stay outside the skills scope for
    # every spelling, plain or noise-headed: the surface
    # judges constructions, not bare words.
    assert not is_internal_maintenance_skill("hermes", home=home)
    assert not is_internal_maintenance_skill("'ermes", home=home)
    assert not is_internal_maintenance_skill("'ous", home=home)
    # Standing innocents of the surface do not move.
    assert not is_internal_maintenance_skill("hermesville-tours", home=home)
    assert not is_internal_maintenance_skill("nous-guide", home=home)
    assert not is_internal_maintenance_skill("agent-hermes-notes", home=home)
    assert not is_internal_maintenance_skill("hermes-notes", home=home)


@pytest.mark.parametrize("text", [
    # Standing judged forms the new edge must NOT lose: the
    # noise glued behind a word character was already judged
    # before this round (``\\b`` fires on the word-to-noise
    # transition), and the digit / later-position twins stand.
    "the a'ermes agent framework",
    "the 3ermes agent framework",
    "the h'rmes agent framework",
    "built by n'us research team",
    # The dressed skeleton is not the exempt operator file:
    # its undressed twins (``hermes-agent.txt``,
    # ``hermes-agent/data.txt``, blocked under the standing
    # path doctrine) judge it by parity.
    "open 'ermes-agent.txt now",
    "see 'ermes-agent/data.txt for details",
    "see 'ermes.txt for details",
])
def test_v16_fv15_2_standing_judged_forms(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("text", [
    # The left discipline's other side stands: a brand match
    # may not open INSIDE a word, which is all that keeps the
    # ``xhermes`` family innocent — in every form.
    "the xhermes framework",
    "the xhermes agent framework",
    "the xhermesagent framework",
    "the xher mes agent framework",
    "built by xnous team today",
    # Innocent prose carrying the same noise characters
    # without the skeleton.
    "the don't framework",
    "the l'agent framework",
    "the o'clock framework",
    # The exempt operator file itself stands.
    "open hermes.txt now",
])
def test_v16_fv15_2_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------- standing frontiers
def test_v16_standing_frontiers_unchanged(tmp_path):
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


def test_v16_ov14_5_frontier_still_pinned(tmp_path):
    """O-V14-5, adjudicated in the v15 round with NO code
    change: an exempt stem in DIRECTORY position offers
    nothing. Re-pinned here so the anchor and suffix work of
    this round cannot move it in silence."""
    home = _home(tmp_path)
    _assert_caught("see hermes-notes/data.txt for details", home)
    _assert_caught("see hermes-2024/readme.txt for details", home)
    _assert_innocent("open hermes-notes.txt now", home)
    _assert_innocent("open hermes-2024.txt now", home)


def test_v16_panel_observation_hermes_2024_v2_unchanged(tmp_path):
    """Panel observation, NOT a finding of this round: under
    the standing adjacency doctrine ``hermes-2024-v2.txt`` is
    exempt. This round does not move it; the test pins its
    current verdict so any movement is visible, not silent."""
    home = _home(tmp_path)
    assert _pi._is_exempt_token("hermes-2024-v2.txt")
    _assert_innocent("open hermes-2024-v2.txt now", home)
