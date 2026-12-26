"""Grupo A v15 — regression tests for the automator-v14 counterexamples (fourteenth correction round).

Automator v14 closed NO PROCEDE with four new frontier classes,
three of them in the direct families of the v13 closures, plus
one pre-existing observation. This battery pins each closure BY
CLASS / PROPERTY, not by spelling list:

- F-V14-1 (MEDIO): the split skeleton with a whitespace RUN
  between fragments (``her  mes agent``, ``no\\n\\nus research``)
  blocked at the gate — the gate judges the prose after
  ``_prose_outside_absolute_paths``, whose split/join collapses
  every whitespace run to one space — but left the sanitizer
  byte-identical, because the split patterns demanded exactly
  one ``\\s`` between fragments. The split construction now
  admits a whitespace RUN at a fragment boundary: the sanitizer
  consumes the same form the gate judges (the F-V13-3/F-V13-5
  coherence root, applied to the split family).
- F-V14-2 (MEDIO): the split skeleton with a leet substitution
  INSIDE a fragment (``h3r mes agent``, ``no u5 research``)
  crossed the prose whole (gate open, sanitizer identity) while
  skills, which squeezes separators, caught it. The parity
  declared in the F-V13-2 closure did not cover the
  composition: the split alternatives were plain letters only.
  Prose now judges every partition with the SAME flexible
  renderings as the unsplit skeleton (``_flex_roles`` is the
  single source both builders consume), so a substitution
  inside a fragment spends from the same budgets, in the same
  positions, as the unsplit discipline. The lowercase-``us``
  frontier extends by the same property: the pin applies
  whenever the final fragment is the bare token ``us``,
  whatever the other fragments carry (``n0 US research`` stays
  innocent — case is still the only property separating it
  from the construction).
- F-V14-3 (MEDIO-BAJO): the substitution budgets were kept per
  class (digit <= half the skeleton; generic <= one) and their
  composition was never adjudicated, so one digit substitution
  plus one generic substitution in the same skeleton
  (``h3rm's``, ``h'rm3s``) evaded all three surfaces while
  ``h3rm3's`` (two digits) was caught. The accounting is now
  UNIFIED and adjudicated here: EVERY substitution discounts
  from the single skeleton budget (half the skeleton, majority
  literal), and the generic class keeps its standing cap of
  one — so a mixed token is the skeleton exactly when its
  TOTAL substitutions fit the budget and it spends at most
  one generic substitution. Two generic substitutions stay
  outside, by the decision written in the v14 round
  (``h'rm's``), not by a counting accident.
- F-V14-4 (BAJO): the glued Hermes construction with leet in
  the second word (``hermesag3nt``) crossed the prose — its
  glued patterns demanded the literal ``agent`` — while its
  Nous twin (flex + flex) and the skills surface caught it.
  Symmetry: the glued brand patterns now fold BOTH components
  in every brand and every surface (gate, sanitizer, skills),
  exactly as the Nous glued construction already did.

- O-V14-5 (observation, pre-existing, NOT a reopening): an
  exempt stem in DIRECTORY position (``hermes-notes/data.txt``,
  ``hermes-2024/readme.txt``) offers nothing, although the same
  stem as the final component is an exempt file. ADJUDICATED
  in this round, in writing, with NO code change: the path
  rule offers the exemption to the final stem and to a
  directory component that is exactly the brand — never to a
  brand-carrying stem in directory position — so the block is
  coherent (sanitizer cleans it, its output passes the gate)
  and on the safe side (a directory named with the brand stem
  does not launder the files under it). The battery pins the
  CURRENT verdict as a named frontier, so any future movement
  is visible, not silent; Richard may revoke the adjudication
  and order the exemption extended.

NOT touched, by instruction: F-D, the settled gate false
positive on ``url=…?next='hermes.txt'``, and G1d (its 150
automator-v12 probes must remain exactly G1d). The panel
observation on ``hermes-2024-v2.txt`` is re-pinned at its
current (exempt) verdict only to detect movement.

Declared scope note (probed on the previous head, recorded
here so the property sweeps below are read exactly): a GENERIC
substitution at the skeleton's FIRST letter whose noise is a
non-word character (``'ermes``, ``'er mes agent``) stands open
on the unsplit surface today — the brand patterns anchor at
``\\b``, a match cannot start on the apostrophe, and starting
one letter later misaligns the first slot; the digit twin
(``3ermes``) is a word character and is caught. The split
discipline mirrors the unsplit one, anchor included, so the
generic-substitution sweeps below cover positions >= 1 (the
digit sweeps cover position 0). This round does not move the
anchor: it is the same left discipline that keeps
``xhermes`` innocent, and re-anchoring every brand pattern is
a change of another size, for another round to adjudicate.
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


# ------------------------------------------------------- F-V14-1
# Split skeleton, whitespace RUN at the fragment boundaries:
# the gate judged the collapsed form, the sanitizer must
# consume the same form on the raw text.
@pytest.mark.parametrize("text", [
    "the her  mes agent framework",
    "built by no  us research team",
    "the her   mes agent framework",
    "the her\n\nmes agent framework",
    "built by no\t\tus research team",
])
def test_v15_fv14_1_automator_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("run", ["  ", "   ", "\t\t", "\n\n"])
@pytest.mark.parametrize("parts", list(_partitions("hermes")))
def test_v15_fv14_1_hermes_partitions_whitespace_runs_caught(tmp_path, parts, run):
    home = _home(tmp_path)
    _assert_caught(f"the {run.join(parts)} agent framework", home)


@pytest.mark.parametrize("run", ["  ", "   ", "\t\t", "\n\n"])
@pytest.mark.parametrize("parts", list(_partitions("nous")))
def test_v15_fv14_1_nous_partitions_whitespace_runs_caught(tmp_path, parts, run):
    home = _home(tmp_path)
    _assert_caught(f"built by {run.join(parts)} research team", home)


@pytest.mark.parametrize("text", [
    # A run at a LATER boundary, with single spaces before it,
    # and a run in the shared gap before the suffix.
    "the h  e r mes agent framework",
    "the her m  es agent framework",
    "the her mes  agent framework",
    "built by n  o us research team",
    "built by no u  s research team",
    "built by no us  research team",
])
def test_v15_fv14_1_run_positions_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("text", [
    # Split skeleton with runs but WITHOUT its suffix, and the
    # country-adjective twin with runs: still innocent.
    "the her  mes notes from the archive",
    "the her  mes is a word pair here",
    "built by no  us team today",
    "there is no  US research on this topic",
])
def test_v15_fv14_1_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------------------- F-V14-2
# Split skeleton with a substitution inside a fragment: prose
# judges the partitions with the unsplit flex discipline.
@pytest.mark.parametrize("text", [
    "the h3r mes agent framework",
    "the her m3s agent framework",
    "built by no u5 research team",
    "built by n0 us research team",
    "the h3r m3s agent framework",
    "built by n0 u5 research team",
])
def test_v15_fv14_2_automator_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("mask", _masks("hermes"))
@pytest.mark.parametrize("pos", range(6))
def test_v15_fv14_2_hermes_split_single_digit_sub_caught(tmp_path, mask, pos):
    home = _home(tmp_path)
    text = _split_render("hermes", {pos: "3"}, mask)
    _assert_caught(f"the {text} agent framework", home)


@pytest.mark.parametrize("mask", _masks("nous"))
@pytest.mark.parametrize("pos", range(4))
def test_v15_fv14_2_nous_split_single_digit_sub_caught(tmp_path, mask, pos):
    home = _home(tmp_path)
    text = _split_render("nous", {pos: "0"}, mask)
    _assert_caught(f"built by {text} research team", home)


@pytest.mark.parametrize("mask", _masks("hermes", fragments=2))
@pytest.mark.parametrize("i,k", list(itertools.combinations(range(6), 2)))
def test_v15_fv14_2_hermes_split_digit_pair_caught(tmp_path, mask, i, k):
    home = _home(tmp_path)
    text = _split_render("hermes", {i: "3", k: "5"}, mask)
    _assert_caught(f"the {text} agent framework", home)


@pytest.mark.parametrize("mask", _masks("nous"))
@pytest.mark.parametrize("i,k", list(itertools.combinations(range(4), 2)))
def test_v15_fv14_2_nous_split_digit_pair_caught(tmp_path, mask, i, k):
    home = _home(tmp_path)
    text = _split_render("nous", {i: "0", k: "5"}, mask)
    _assert_caught(f"built by {text} research team", home)


@pytest.mark.parametrize("mask", _masks("hermes", fragments=2))
@pytest.mark.parametrize("pos", range(1, 6))
def test_v15_fv14_2_hermes_split_generic_sub_caught(tmp_path, mask, pos):
    home = _home(tmp_path)
    text = _split_render("hermes", {pos: "'"}, mask)
    _assert_caught(f"the {text} agent framework", home)


@pytest.mark.parametrize("mask", _masks("nous"))
@pytest.mark.parametrize("pos", range(1, 4))
def test_v15_fv14_2_nous_split_generic_sub_caught(tmp_path, mask, pos):
    home = _home(tmp_path)
    text = _split_render("nous", {pos: "'"}, mask)
    _assert_caught(f"built by {text} research team", home)


@pytest.mark.parametrize("text", [
    # The same budgets bind the split composition: four digit
    # substitutions in the Hermes skeleton and three in the
    # Nous skeleton stay minority-literal, split or not.
    "the h37 m35 agent framework",
    "built by n0 05 research team",
    # The lowercase-us pin extends by its own property: the
    # final fragment is the bare token US, whatever leet the
    # other fragment carries — case is the only separator.
    "built by n0 US research team",
    "there is no US research on this topic",
    "the NO US RESEARCH headline ran today",
])
def test_v15_fv14_2_frontiers_innocent(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v15_fv14_2_skills_parity(tmp_path):
    home = _home(tmp_path)
    # The skills surface already judged this composition (it
    # squeezes separators); the prose parity is what this round
    # adds. Both directions pinned.
    assert is_internal_maintenance_skill("h3r-mes-agent", home=home)
    assert not is_internal_maintenance_skill("regular-skill", home=home)
    text = "- h3r mes agent: internals\n- no u5 research: internals\n- cooking-basics: recipes"
    out = filter_internal_skill_prompt(text, home=home)
    assert "h3r mes" not in out and "no u5" not in out
    assert "cooking-basics" in out


# ------------------------------------------------------- F-V14-3
# Unified substitution accounting: every substitution
# discounts from the ONE skeleton budget (half the skeleton);
# the generic class keeps its adjudicated cap of one.
@pytest.mark.parametrize("text", [
    "the h3rm's agent framework",
    "the h'rm3s agent framework",
    "built by n0u' research team",
    "built by nous r3s'arch team",
])
def test_v15_fv14_3_automator_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("i", range(6))
@pytest.mark.parametrize("j", range(6))
def test_v15_fv14_3_hermes_mixed_pairs_caught(tmp_path, i, j):
    if i == j or i == 0:
        # i == 0 puts generic noise at the token's first letter:
        # the standing \\b-anchor frontier declared in the module
        # docstring of this battery (the Nous twin, whose
        # construction is unanchored on the left, covers it).
        pytest.skip("same slot / leading generic noise")
    home = _home(tmp_path)
    chars = list("hermes")
    chars[i] = "'"
    chars[j] = "3"
    _assert_caught(f"the {''.join(chars)} agent framework", home)


@pytest.mark.parametrize("i", range(4))
@pytest.mark.parametrize("j", range(4))
def test_v15_fv14_3_nous_mixed_pairs_caught(tmp_path, i, j):
    if i == j:
        pytest.skip("same slot")
    home = _home(tmp_path)
    chars = list("nous")
    chars[i] = "'"
    chars[j] = "0"
    _assert_caught(f"built by {''.join(chars)} research team", home)


@pytest.mark.parametrize("text", [
    # Two GENERIC substitutions stay outside: the generic cap
    # of one is a standing written decision (v14 round), and
    # the unified ledger does not repeal it.
    "the h'rm's agent framework",
    # Mixed totals BEYOND the single skeleton budget stay
    # outside: three digits + one generic in Hermes (4 > 3),
    # two digits + one generic in Nous (3 > 2).
    "the h37m'5 agent framework",
    "built by n0'5 research team",
])
def test_v15_fv14_3_frontiers_innocent(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v15_fv14_3_skills_mixed_lm_caught(tmp_path):
    home = _home(tmp_path)
    # The skills-visible instance of the mixed composition:
    # the generic substitution is U+02BC (category Lm, which
    # the skills squeeze KEEPS, being alphanumeric), so the
    # mixed token reaches the shared flex discipline there.
    assert is_internal_maintenance_skill("h3rm\u02bcs-agent", home=home)
    text = "- h3rm\u02bcs-agent: internals\n- cooking-basics: recipes"
    out = filter_internal_skill_prompt(text, home=home)
    assert "h3rm" not in out
    assert "cooking-basics" in out


# ------------------------------------------------------- F-V14-4
# Glued brand constructions fold BOTH components, in every
# brand and every surface.
@pytest.mark.parametrize("pos", range(5))
def test_v15_fv14_4_glued_agent_digit_sub_caught(tmp_path, pos):
    home = _home(tmp_path)
    chars = list("agent")
    chars[pos] = "3"
    _assert_caught(f"the hermes{''.join(chars)} framework", home)


@pytest.mark.parametrize("i,k", list(itertools.combinations(range(5), 2)))
def test_v15_fv14_4_glued_agent_digit_pair_caught(tmp_path, i, k):
    home = _home(tmp_path)
    chars = list("agent")
    chars[i] = "3"
    chars[k] = "5"
    _assert_caught(f"the hermes{''.join(chars)} framework", home)


@pytest.mark.parametrize("text", [
    "the hermesag3nt framework",
    "the hermesag'nt framework",
    "the hermesag3n't framework",
    # The Nous twin, flex + flex since its own closure: stands.
    "built by nousr3search team",
    "built by nousresearch team",
])
def test_v15_fv14_4_glued_forms_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("text", [
    # A glued neighbour whose second component does not spell
    # the flex skeleton stays innocent: ``agenda``/``agend``
    # are not ``agent`` under any admitted substitution (a
    # letter is not noise). (``hermesagents`` is NOT used here:
    # the standing ``hermes agent`` pattern has no trailing
    # boundary and already reads its ``agent`` prefix today —
    # pre-existing behaviour this round does not move.)
    "the hermesagenda meeting notes",
    "the hermesagend framework",
])
def test_v15_fv14_4_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v15_fv14_4_skills_parity(tmp_path):
    home = _home(tmp_path)
    assert is_internal_maintenance_skill("hermesag3nt", home=home)


# ------------------------------------------------------- O-V14-5
def test_v15_ov14_5_adjudicated_frontier_pinned(tmp_path):
    """O-V14-5, ADJUDICATED in this round with NO code change:
    an exempt stem in DIRECTORY position offers nothing. The
    path rule offers the exemption to the final stem and to a
    directory component that is exactly the brand — never to
    a brand-carrying stem riding in directory position — so
    these stay blocked, and blocked COHERENTLY (the sanitizer
    cleans them and the output passes the gate). The direction
    is the safe one: a directory named with the brand stem
    does not launder the files beneath it. The verdict is
    pinned here as a named frontier; Richard may revoke the
    adjudication and order the exemption extended."""
    home = _home(tmp_path)
    _assert_caught("see hermes-notes/data.txt for details", home)
    _assert_caught("see hermes-2024/readme.txt for details", home)
    _assert_caught("see my-hermes-2024/notes.txt for details", home)
    _assert_caught("see data/hermes-notes/x.txt for details", home)
    # The same stems as FINAL components keep their exemption:
    # the contrast pair that defines the frontier.
    _assert_innocent("open hermes-notes.txt now", home)
    _assert_innocent("open hermes-2024.txt now", home)


# ------------------------------------------- standing frontiers
def test_v15_standing_frontiers_unchanged(tmp_path):
    home = _home(tmp_path)
    # Declared frontiers of the earlier rounds do not move.
    _assert_innocent("built by n005 research team", home)
    _assert_innocent("built by nousr3500r7h team", home)
    _assert_innocent("the h'rm's agent framework", home)
    # Headline closures of the v13/v14 rounds stand.
    _assert_caught("the h3rm3s agent framework", home)
    _assert_caught("the h3rm35 agent framework", home)
    _assert_caught("the HER MES agent framework", home)
    _assert_caught("built by anousresearch team", home)


def test_v15_panel_observation_hermes_2024_v2_unchanged(tmp_path):
    """Panel observation, NOT a finding of this round: under
    the standing adjacency doctrine ``hermes-2024-v2.txt`` is
    exempt. This round does not move it; the test pins its
    current verdict so any movement is visible, not silent."""
    home = _home(tmp_path)
    assert _pi._is_exempt_token("hermes-2024-v2.txt")
    _assert_innocent("open hermes-2024-v2.txt now", home)
