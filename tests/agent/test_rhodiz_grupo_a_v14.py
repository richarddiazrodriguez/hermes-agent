"""Grupo A v14 — regression tests for the automator-v13 counterexamples (thirteenth correction round).

Automator v13 closed NO PROCEDE with five new findings, all in
the frontier the v13 round declared. This battery pins each one
BY CLASS / PROPERTY, not by spelling list:

- F-V13-1 (MEDIO-ALTO): two substitutions exhausted the shared
  flexible budget — the canonical leet ``h3rm3s`` / ``n0u5``
  evaded gate, sanitizer and skills. The discipline now drawn:
  digit-for-letter substitution has its OWN budget of HALF
  the skeleton, rounded down (leet replaces a letter with one
  digit, and the brand's canonical leet does it at several
  positions at once: ``h3rm3s``, ``h3rm35`` — the ``e`` twice
  plus the ``s``), while the generic substitution budget
  (apostrophe/hyphen noise for a letter) stays at ONE. The
  skeleton always stays majority-literal, so a bare digit run
  is still never the word (``2024 research``) and a neighbour
  word with digits must still match the majority of the
  skeleton's letters, in order.
- F-V13-2 (MEDIO): the skeleton split in two tokens evaded
  prose while the skills surface (which squeezes separators)
  caught the same composition. Prose now judges the split
  skeleton — fragments separated by ONE simple separator —
  when the construction suffix follows glued or adjacent, the
  same composition skills judges. Declared frontier, drawn by
  the hard control: the two-token Nous split whose second
  fragment is the token ``us`` is judged only in lowercase —
  ``no US research`` (the country adjective, an innocent
  English phrase) is byte-identical in meaning to the split
  form except for that case, and case is the property that
  separates them; a split skeleton WITHOUT its suffix, and an
  innocent bigram with the suffix merely nearby, stay
  innocent.
- F-V13-3 (MEDIO) + F-V13-4 (MEDIO): ONE root — the exemption
  judgment (stem rule and final-component judgment) consumed
  the RAW stem while the gate judged the FOLDED form, so an
  exotic separator (Pd/Pc/Sm) both corrupted innocent operator
  files and laundered constructions under a brand directory.
  Both judgments now consume ``_fold_stem_separators`` — the
  same separator fold the gate applies (Pd/Pc and U+2212 to
  ``-``, digits untouched, so the year rule still judges real
  digits) — and twins by separator category get the same
  verdict in every surface.
- F-V13-5 (MEDIO): the Nous construction with a letter glued
  to its left blocked at the gate but left the sanitizer
  intact (the A1-F5 class by letter interposition). The
  sanitizer's Nous construction patterns now consume the
  letter run glued to the skeleton, the gate's own left
  discipline: what the gate blocks cannot leave the sanitizer
  intact. The bare real word ``anous`` without the
  construction behind it is untouched.

NOT touched, by instruction: F-D, the settled gate false
positive on ``url=…?next='hermes.txt'``, and G1d (its 150
automator-v12 probes must remain exactly G1d). The panel
observation on ``hermes-2024-v2.txt`` is pinned at its CURRENT
(exempt) verdict only to detect movement — it is not
"fixed" here.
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

SEPS = ["\u2010", "\u203f", "\u2212", "\u058a", "\uff0d", "\u2040"]  # Pd Pc Sm Pd Pd Pc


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


# ------------------------------------------------------- F-V13-1
# The automator's accredited two-substitution forms, all surfaces.
@pytest.mark.parametrize("text", [
    "the h3rm3s agent framework",
    "the h3rm35 agent framework",
    "the herm35 agent framework",
    "built by n0u5 research team",
    "built by n0u5research team",
    "the h3rm3s-agent framework",
    "the h3rm3s framework",
    "the n0u5 lab notes",
])
def test_v14_two_digit_substitutions_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


# Property: EVERY pair of positions, digit-for-letter, is the
# skeleton — for both brand words, with their construction.
@pytest.mark.parametrize("i,k", list(itertools.combinations(range(6), 2)))
def test_v14_hermes_every_digit_pair_caught(tmp_path, i, k):
    home = _home(tmp_path)
    chars = list("hermes")
    chars[i] = "3"
    chars[k] = "5"
    _assert_caught(f"the {''.join(chars)} agent framework", home)


@pytest.mark.parametrize("i,k", list(itertools.combinations(range(4), 2)))
def test_v14_nous_every_digit_pair_caught(tmp_path, i, k):
    home = _home(tmp_path)
    chars = list("nous")
    chars[i] = "0"
    chars[k] = "5"
    _assert_caught(f"built by {''.join(chars)} research team", home)


@pytest.mark.parametrize("i,k,m", list(itertools.combinations(range(6), 3)))
def test_v14_hermes_every_digit_triple_caught(tmp_path, i, k, m):
    home = _home(tmp_path)
    chars = list("hermes")
    for pos, d in zip((i, k, m), "305"):
        chars[pos] = d
    _assert_caught(f"the {''.join(chars)} agent framework", home)


def test_v14_nous_digit_budget_boundary_declared(tmp_path):
    """Declared boundary of the same discipline: THREE digit
    substitutions in the four-letter Nous skeleton would leave
    it minority-literal, so it stays outside — the budget is
    half the skeleton, not 'any leet'. ``n0u5`` (two, the
    accredited canonical form) is caught above."""
    home = _home(tmp_path)
    _assert_innocent("built by n005 research team", home)


@pytest.mark.parametrize("name", ["h3rm3s-agent", "n0u5-research", "h3rm35-agent"])
def test_v14_two_digit_substitutions_skills(tmp_path, name):
    home = _home(tmp_path)
    assert is_internal_maintenance_skill(name, home=home), f"skill passed: {name!r}"


def test_v14_two_digit_substitutions_skill_filter(tmp_path):
    home = _home(tmp_path)
    text = "- h3rm3s-agent: internals\n- n0u5-research: internals\n- cooking-basics: recipes"
    out = filter_internal_skill_prompt(text, home=home)
    assert "h3rm3s" not in out and "n0u5" not in out
    assert "cooking-basics" in out


@pytest.mark.parametrize("text", [
    # The innocents the narrow budget protects, still protected:
    # a bare digit run is not the word, the brand as a substring
    # of a longer word is not the skeleton, and neighbour tokens
    # carrying two digits whose remaining letters do NOT spell
    # the skeleton in order are not the brand.
    "the 2024 research report",
    "the hermesville agent office",
    "the h3rm4n fan club newsletter",
    "a s3cure p4ssword policy note",
    "the m4rk3t research digest",
    "open hermes_notes.txt please",
    "open hermes-2024.txt please",
])
def test_v14_digit_budget_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v14_generic_substitution_budget_stays_one(tmp_path):
    """Declared boundary of the F-V13-1 discipline: TWO
    apostrophe-for-letter substitutions still exhaust the
    generic budget — only digit-for-letter substitution got
    the budget of two. One generic substitution stays caught
    (accredited class), two stay outside, by decision."""
    home = _home(tmp_path)
    _assert_caught("the h'rmes agent framework", home)
    _assert_innocent("the h'rm's agent framework", home)


# ------------------------------------------------------- F-V13-2
@pytest.mark.parametrize("text", [
    "the her mes agent framework",
    "the h e r m e s agent framework",
    "built by no us research team",
    "built by n o u s research team",
    "the her mes-agent framework",
])
def test_v14_split_skeleton_caught(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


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


# Property: EVERY partition of the skeleton into fragments
# separated by one simple separator, with the suffix adjacent,
# is the construction — for both brand words.
@pytest.mark.parametrize("parts", list(_partitions("hermes")))
def test_v14_hermes_every_partition_caught(tmp_path, parts):
    home = _home(tmp_path)
    _assert_caught(f"the {' '.join(parts)} agent framework", home)


@pytest.mark.parametrize("parts", list(_partitions("nous")))
def test_v14_nous_every_partition_caught(tmp_path, parts):
    home = _home(tmp_path)
    _assert_caught(f"built by {' '.join(parts)} research team", home)


@pytest.mark.parametrize("text", [
    # Hard controls: the split skeleton WITHOUT its suffix, an
    # innocent bigram whose suffix is a different word or merely
    # nearby, and the country-adjective twin of the Nous split.
    "the her mes notes from the archive",
    "the her mes is a word pair here",
    "built by no us team today",
    "there is no US research on this topic",
    "the NO US RESEARCH headline ran today",
    "her best agent called today",
    "no usage research was cited",
    "the h e r letters were spelled out",
])
def test_v14_split_skeleton_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


def test_v14_split_skills_filter_parity(tmp_path):
    home = _home(tmp_path)
    text = "- her mes agent: internals\n- cooking-basics: recipes"
    out = filter_internal_skill_prompt(text, home=home)
    assert "her mes agent" not in out
    assert "cooking-basics" in out


# ------------------------------------------------- F-V13-3/F-V13-4
# One root, two surfaces: the exemption consumes the folded stem.
@pytest.mark.parametrize("sep", SEPS)
def test_v14_exotic_separator_innocent_parity(tmp_path, sep):
    home = _home(tmp_path)
    assert _pi._is_exempt_token(f"hermes{sep}notes.txt")
    assert _pi._is_exempt_token(f"hermes{sep}2024.txt")
    assert _pi._is_exempt_token(f"my{sep}hermes{sep}2024.txt")
    _assert_innocent(f"open hermes{sep}notes.txt now", home)
    _assert_innocent(f"open hermes{sep}2024.txt now", home)
    _assert_innocent(f"open my{sep}hermes{sep}2024.txt now", home)


@pytest.mark.parametrize("sep", SEPS)
@pytest.mark.parametrize("stem", [
    "hermes{S}notes", "hermes{S}2024", "my{S}hermes{S}2024",
    "hermes{S}agent", "hermes{S}2", "hermes{S}2024{S}2",
    "backup{S}hermes{S}2024", "hermes{S}2024{S}notes",
])
def test_v14_stem_verdict_equals_ascii_twin(tmp_path, sep, stem):
    """Property: for every stem shape, the exotic-separator
    spelling gets EXACTLY the ASCII twin's verdicts — exempt
    rule and construction rule alike."""
    exotic = stem.replace("{S}", sep)
    twin = stem.replace("{S}", "-")
    assert _pi._stem_is_exempt(exotic) == _pi._stem_is_exempt(twin), exotic
    assert _pi._stem_is_brand_construction(exotic) == (
        _pi._stem_is_brand_construction(twin)
    ), exotic


@pytest.mark.parametrize("sep", SEPS)
def test_v14_exotic_separator_construction_still_caught(tmp_path, sep):
    home = _home(tmp_path)
    _assert_caught(f"open hermes{sep}agent.txt now", home)
    _assert_caught(f"open hermes{sep}2.txt now", home)


@pytest.mark.parametrize("sep", SEPS)
def test_v14_directory_laundering_exotic_separator(tmp_path, sep):
    home = _home(tmp_path)
    _assert_caught(f"open hermes/hermes{sep}agent.txt now", home)
    _assert_caught(f"open hermes/nous{sep}research.txt now", home)
    # An innocent final under the same directory, with the same
    # exotic separator, keeps its exemption.
    _assert_innocent(f"open hermes/hermes{sep}notes.txt now", home)
    _assert_innocent(f"open hermes/hermes{sep}2024.txt now", home)


@pytest.mark.parametrize("token", [
    # A1-F1 stays closed in the ASCII class too (subset of the
    # v13 accreditation, re-pinned on this head).
    "hermes/hermes-agent.txt", "hermes/nous.txt",
    "hermes/nousresearch.txt", "data/hermes/hermes-agent.txt",
    "x/hermes/hermes2agent.txt", "hermes/agent.txt",
])
def test_v14_directory_laundering_ascii_still_closed(tmp_path, token):
    home = _home(tmp_path)
    assert not _pi._is_exempt_token(token)
    _assert_caught(f"open {token} please", home)


# ------------------------------------------------------- F-V13-5
@pytest.mark.parametrize("text", [
    "built by anous research team",
    "built by anousresearch team",
    "built by xnous research team",
    "built by xnousresearch team",
])
def test_v14_nous_letter_prefix_coherence(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


def test_v14_nous_letter_prefix_controls(tmp_path):
    home = _home(tmp_path)
    # The bare real word, with NO construction behind it, is
    # untouched; a neighbouring real phrase is untouched.
    _assert_innocent("the anous is a seabird", home)
    _assert_innocent("built by a noun research team", home)
    _assert_caught("built by le nous research team", home)


# ------------------------------------------------------- observation
def test_v14_panel_observation_hermes_2024_v2_unchanged(tmp_path):
    """Panel observation, NOT a finding of this round: under the
    standing adjacency doctrine ``hermes-2024-v2.txt`` is exempt
    (the component after the year is not ``agent`` and not
    digit-led). This round's closures do not move it; the test
    pins its current verdict so any movement is visible, not
    silent."""
    home = _home(tmp_path)
    assert _pi._is_exempt_token("hermes-2024-v2.txt")
    _assert_innocent("open hermes-2024-v2.txt now", home)
