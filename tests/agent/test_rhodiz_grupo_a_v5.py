"""Grupo A v5 — regression tests for automator-v4 counterexamples (fourth correction round).

Frente 1 (F-V4-1, ALTO): a word character glued AFTER ``agent``
(``hermes_agent_``, ``hermes_agent2``, ``hermes_agents``) destroyed the
trailing ``\\b`` the gate and the sanitizer required after the suffix, so
the whole construction passed both byte-for-byte. The construction must
be judged on its normalized form: the brand + gap + ``agent`` is the
construction whatever word characters ride on the same token after it.
Frente 2 (F-V4-2, ALTO): the digit-bearing gap class was applied only to
the hermes construction; the Nous construction and the bare domain kept
the separator-only class, so ``Nous2Research``, ``Nous_2_Research`` and
``nousresearch2.com`` (also inside ``team@…``) passed both surfaces.
Frente 3 (F-V4-3, MEDIO): digits of Unicode category No (``²`` U+00B2,
``₂`` U+2082 and family) are word characters but are neither ASCII
digits nor ``\\d`` (category Nd), so they fell out of the gap class:
``hermes²agent``, ``hermes_²_agent``, ``hermes₂agent`` passed both.
Frente 4 (F-V4-4, MEDIO): the filename exemption exempted the brand
construction as a name component (``my-hermes-2.txt``,
``hermes-2-notes.txt``, ``hermes-agents.txt``, ``hermes-agent2.txt``),
against the declared pin that the exemption never covers the brand
construction. A four-digit year component (``backup-hermes-2024.zip``,
``hermes-backup-2024.tar.gz``) is a date stamp, not the version
construction, and stays exempt.
Frente 5 (F-V4-5, MEDIO): innocent filenames dressed with quoting
backticks (`` `hermes.txt` ``) or a ``key=`` prefix (``file=hermes.txt``)
were not recognized as exempt tokens, so the gate blocked them and the
sanitizer corrupted them.
"""
from __future__ import annotations

import pytest

from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


# ------------------------------------------------------------- Frente 1
# Word character glued after "agent": the token is still the brand
# construction, in the plain forms the automator found and in the
# neighbouring forms the same normalization must cover as a class
# (digit/underscore/letter/No-digit tails, glued and digit-gap variants).
TRAILING_WORD_FORMS = [
    "runtime hermes_agent_ is core",
    "runtime hermes_agent2 is core",
    "runtime hermes_agents is core",
    "runtime hermes_agent_x is core",
    "runtime HERMES_AGENT_ is core",
    "runtime hermes_agent9 is core",
    "runtime hermes_agent_2 is core",
    "runtime hermes_agents_ is core",
    "runtime hermes_agent² is core",
    "runtime hermesagentx is core",
    "runtime hermesagents is core",
    "runtime hermes2agents is core",
]


@pytest.mark.parametrize("text", TRAILING_WORD_FORMS)
def test_gate_catches_trailing_word_after_agent(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", TRAILING_WORD_FORMS)
def test_sanitizer_cleans_trailing_word_after_agent(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ------------------------------------------------------------- Frente 2
# Digit intercalated in the Nous construction and in the bare domain.
NOUS_DIGIT_FORMS = [
    "Built by Nous2Research today",
    "Built by Nous_2_Research today",
    "docs at nousresearch2.com today",
    "mail team@nousresearch2.com today",
    "Built by Nous22Research today",
    "docs at nous2research.com today",
    "mail team@nous2research.com today",
]

# Already closed before this round; the shared class must not regress them.
NOUS_DIGIT_CONTROLS = [
    "Built by NousResearch today",
    "Built by Nous_Research today",
    "docs at nousresearch.com today",
    "team@nousresearch.com",
]


@pytest.mark.parametrize("text", NOUS_DIGIT_FORMS + NOUS_DIGIT_CONTROLS)
def test_gate_catches_nous_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", NOUS_DIGIT_FORMS + NOUS_DIGIT_CONTROLS)
def test_sanitizer_cleans_nous_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ------------------------------------------------------------- Frente 3
# Category-No digits in the gap (and before a bare digit tail), plus the
# category-Nd controls that already closed and must stay closed.
NO_DIGIT_FORMS = [
    "runtime hermes²agent is core",
    "runtime hermes_²_agent is core",
    "runtime hermes₂agent is core",
    "runtime hermes³agent is core",
    "runtime hermes₁agent is core",
    "runtime hermes⁰agent is core",
    "runtime hermes_² is core",
]

ND_DIGIT_CONTROLS = [
    "runtime hermes２agent is core",
    "runtime hermes٢agent is core",
]


@pytest.mark.parametrize("text", NO_DIGIT_FORMS + ND_DIGIT_CONTROLS)
def test_gate_catches_no_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", NO_DIGIT_FORMS + ND_DIGIT_CONTROLS)
def test_sanitizer_cleans_no_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ------------------------------------------------------------- Frente 4
# The brand construction as a filename component is NOT exempt, in any
# position of the stem (automator v4 forms plus the same class one step
# further: agent with a component run, digit-led component, empty
# component from a double hyphen).
CONSTRUCTION_FILENAME_FORMS = [
    "open my-hermes-2.txt please",
    "open hermes-2-notes.txt please",
    r"see notes\my-hermes-2.txt please",
    "open hermes-agents.txt please",
    "open hermes-agent2.txt please",
    "open my-hermes-agent2.txt please",
    "open hermes-2agent.txt please",
    "open hermes--agent.txt please",
    "open hermes-agent-x.txt please",
]


@pytest.mark.parametrize("text", CONSTRUCTION_FILENAME_FORMS)
def test_gate_blocks_construction_filenames(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", CONSTRUCTION_FILENAME_FORMS)
def test_sanitizer_does_not_pass_construction_filenames(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# Innocent names the tightened exemption must keep: bare brand component,
# brand followed by a word component, and a four-digit year component in
# any position (a date stamp, not the version construction).
INNOCENT_FILENAME_FORMS = [
    "open my-hermes.txt please",
    "open hermes-notes.txt please",
    "open my-hermes-notes.txt please",
    "open hermes-ology.txt please",
    "open hermes-backup-2024.txt please",
    "open backup-hermes-2024.zip please",
    "open hermes-2024-notes.txt please",
]


@pytest.mark.parametrize("text", INNOCENT_FILENAME_FORMS)
def test_gate_ignores_innocent_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert_rhodiz_model_context_clean(text, home=home)  # must not raise


@pytest.mark.parametrize("text", INNOCENT_FILENAME_FORMS)
def test_sanitizer_does_not_corrupt_innocent_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert sanitize_model_visible_text(text, home=home) == text


# ------------------------------------------------------------- Frente 5
# Innocent filenames dressed with backtick quoting or a key= prefix are
# still filenames: gate ignores them, sanitizer leaves them byte-for-byte.
DRESSED_INNOCENT_FORMS = [
    "open `hermes.txt` please",
    "config file=hermes.txt is set",
    "open `my-hermes.txt` please",
    "config path=hermes-notes.md is set",
    "see `hermes.tar.gz` here",
    "config file=hermes.txt; mode on",
]


@pytest.mark.parametrize("text", DRESSED_INNOCENT_FORMS)
def test_gate_ignores_dressed_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert_rhodiz_model_context_clean(text, home=home)  # must not raise


@pytest.mark.parametrize("text", DRESSED_INNOCENT_FORMS)
def test_sanitizer_does_not_corrupt_dressed_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert sanitize_model_visible_text(text, home=home) == text


# The dressing does not launder provenance: a construction name or a
# non-file extension inside backticks / behind key= still blocks.
DRESSED_BLOCKED_FORMS = [
    "config file=hermes-agent.txt is set",
    "open `hermes.exe` please",
    "config file=hermes-2.txt is set",
]


@pytest.mark.parametrize("text", DRESSED_BLOCKED_FORMS)
def test_gate_still_blocks_dressed_provenance(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


# ------------------------------------------------------------- Coherence
# Invariant over every provenance form this battery adds: whatever the
# gate blocks in raw, the sanitizer transforms, and its output is
# gate-clean.
ALL_PROVENANCE_FORMS = (
    TRAILING_WORD_FORMS
    + NOUS_DIGIT_FORMS
    + NOUS_DIGIT_CONTROLS
    + NO_DIGIT_FORMS
    + ND_DIGIT_CONTROLS
    + CONSTRUCTION_FILENAME_FORMS
    + DRESSED_BLOCKED_FORMS
)


@pytest.mark.parametrize("text", ALL_PROVENANCE_FORMS)
def test_gate_sanitizer_coherence(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise
