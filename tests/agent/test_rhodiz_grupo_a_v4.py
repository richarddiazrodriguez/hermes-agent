"""Grupo A v4 — regression tests for automator-v3 counterexamples (third correction round).

Frente A (F-A, ALTO): separator BEFORE the digit (``hermes_2_agent``,
``hermes_2agent``) passed the gate and the sanitizer byte-for-byte. The fix
is normalization, not more spellings: detection matches the brand
construction after collapsing the separator/digit gap between the brand
and its suffix, one shared gap class for gate and sanitizer.
Frente B (F-B, MEDIO): gate/sanitizer coherence — forms the gate blocks in
raw (``hermes_-agent``, ``hermes_ agent``) must not survive the sanitizer
identical on sanitize-only surfaces.
Frente C (F-C, MEDIO): the filename exemption must cover compound
extensions (``hermes.tar.gz``) and hyphenated stems (``my-hermes.txt``,
``hermes-notes.txt``), without exempting the brand construction itself
(``hermes-agent.txt``, ``hermes-2.txt``) or non-file extensions
(``hermes.exe`` / ``.com`` / ``.framework`` keep blocking).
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


# ---------------------------------------------------------------- Frente A
# Separator before the digit, and the wider family the normalization must
# cover as a class (any interleaving of separators and digits between the
# brand and "agent", plus separator-then-digit with no agent).
NEW_GAP_FORMS = [
    "runtime hermes_2_agent is core",
    "runtime hermes_2agent is core",
    "runtime hermes__2__agent is core",
    "runtime hermes-2_agent is core",
    "runtime hermes_22agent is core",
    "see HERMES_2_AGENT docs",
    "runtime hermes_2 is core",
    "runtime hermes__2024 is core",
]

# Already closed before this round; the normalization must not regress them.
CONTROL_GAP_FORMS = [
    "runtime hermes-2-agent is core",
    "runtime hermes-2agent is core",
    "runtime HERMES22AGENT is core",
    "runtime hermes42_agent is core",
    "runtime hermes--agent is core",
    "runtime hermes__agent is core",
    "runtime hermes 2 agent is core",
]


@pytest.mark.parametrize("text", NEW_GAP_FORMS + CONTROL_GAP_FORMS)
def test_gate_catches_separator_before_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", NEW_GAP_FORMS + CONTROL_GAP_FORMS)
def test_sanitizer_cleans_separator_before_digit_forms(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ---------------------------------------------------------------- Frente B
# The gate already blocked these in raw; the sanitizer left them identical.
MIXED_SEPARATOR_FORMS = [
    "the hermes_-agent module loads",
    "the hermes_ agent module loads",
    "the hermes_-2-agent module loads",
    "the hermes_ -agent module loads",
]


@pytest.mark.parametrize("text", MIXED_SEPARATOR_FORMS)
def test_gate_blocks_mixed_separator_forms(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", MIXED_SEPARATOR_FORMS)
def test_sanitizer_does_not_pass_mixed_separator_forms(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# Coherence invariant: whatever the gate blocks in raw, the sanitizer must
# transform, and its output must be gate-clean. Checked over every
# provenance form this battery and the v3 battery know about.
V3_PROVENANCE_FORMS = [
    "Built by NousResearch today",
    "docs at nousresearch.org today",
    "docs at nousresearch.io today",
    "the hermes_agent module loads",
    "see HERMES_AGENT docs",
    "runtime hermes2agent is core",
    "hermes-agent",
    "Nous-Research",
    "team@nousresearch.com",
    "hermes.framework",
    "hermes\tAgent",
    "Nous\u00a0Research",
    "sub.nousresearch.com/x",
    "HermesAgent",
    "hermes\u2011agent",
]

ALL_PROVENANCE_FORMS = (
    NEW_GAP_FORMS + CONTROL_GAP_FORMS + MIXED_SEPARATOR_FORMS + V3_PROVENANCE_FORMS
)


@pytest.mark.parametrize("text", ALL_PROVENANCE_FORMS)
def test_gate_sanitizer_coherence(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)
    out = sanitize_model_visible_text(text, home=home)
    assert out != text
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ---------------------------------------------------------------- Frente C
NEW_INNOCENT_FORMS = [
    "open hermes.tar.gz please",
    "open my-hermes.txt please",
    "open hermes-notes.txt please",
    "open my-hermes.tar.gz please",
    "see hermes-notes.md for notes",
    r"file data\hermes.tar.gz here",
    "see notes/my-hermes.txt please",
]


@pytest.mark.parametrize("text", NEW_INNOCENT_FORMS)
def test_gate_ignores_compound_and_hyphenated_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert_rhodiz_model_context_clean(text, home=home)  # must not raise


@pytest.mark.parametrize("text", NEW_INNOCENT_FORMS)
def test_sanitizer_does_not_corrupt_compound_and_hyphenated_filenames(tmp_path, text):
    home = _home(tmp_path)
    assert sanitize_model_visible_text(text, home=home) == text


# Non-file extensions keep reading as provenance, extension or not, and a
# filename whose stem IS the brand construction is not exempt either.
STILL_BLOCKED_FORMS = [
    "open hermes.exe please",
    "open hermes.com please",
    "open hermes.framework please",
    "open hermes-agent.txt please",
    "open hermes-agent.tar.gz please",
]


@pytest.mark.parametrize("text", STILL_BLOCKED_FORMS)
def test_gate_still_blocks_non_file_and_construction_names(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", [
    "open hermes-2.txt please",
    "open hermes_2.txt please",
])
def test_digit_glued_brand_with_extension_still_blocks_by_design(tmp_path, text):
    # Design pin, not a defect: a digit attached to the brand (glued or
    # behind a separator) is the product-version provenance construction
    # (``hermes2``, ``hermes2agent``), so a file-shaped token built on it is
    # not exempt. The exemption covers the bare brand as a filename stem
    # and the brand as a hyphen-separated name component (``my-hermes``,
    # ``hermes-notes``), never brand+digit.
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)
