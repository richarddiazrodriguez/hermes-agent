"""Grupo A v13 — regression tests for the panel-v2 counterexamples (twelfth correction round).

Panel v2 closed 2/4 NO PROCEDE (A1/A2 against). This battery pins,
BY CLASS / CATEGORY / PROPERTY (not by new enumerations), every
blocking finding:

- A1-F1/A2-F1 (ALTO): a ``hermes`` directory component laundered
  ANY final component through the path exemption. The final
  component is now judged against BOTH brand constructions and
  only a non-construction final may benefit from the directory.
- A1-F2 (ALTO): intra-skeleton insertion defeated the literal
  hermes patterns — marks/digits inside ``hermes`` (positions
  0–5), Cf invisibles inside both skeletons, Lm inside the
  skeleton or the gap, Po inside the skeleton. The hermes
  skeleton now gets the same flexible discipline as Nous, and Cf
  folds to digit-class noise in the judgeable form.
- A1-F3 (MEDIO-ALTO): the underscore (Pc) defeated every ``\\b``
  anchor. Pc folds to a non-word hyphen in the judgeable form
  and stem components split on ``_`` too. F-V5-4
  (``my_hermes_2024.txt``) is settled BY RULE under the unified
  model: it is an exempt operator year file (see
  ``test_v13_fv54_state_by_rule``).
- A1-F4 (MEDIO): skill names are judged on the same normalized
  skeleton as prose, not by an exact-token list.
- A1-F5 (MEDIO): ``a_nous_research`` coherence — subsumed by the
  Pc fold (the sanitizer's ``\\b`` now sees the same boundary the
  gate saw); verified form by form here.
- A2-F2 (MEDIO): the brand gap enumerated U+2010–U+2015. Every
  Pd (and U+2212) folds to the ASCII hyphen in the judgeable
  form; sanitized outputs are EQUIVALENT to their ASCII twins.
  F-V6-5 (intra-word dash: ``her-mesagent``, ``n-ousresearch``)
  is closed by the same flexible skeleton and pinned here.
- Lo variant of the mark-after-dressing frontier: a single L*
  letter standing alone as quoted dressing presents a separator
  flank; hard controls of genuine Lo text stay byte-identical.
- A1-F7 (BAJO): a pre-existing ``\\x00EXEMPT0\\x00`` in the input
  can no longer cash out as an emitted exempt placeholder.
- A1-F8 (BAJO): the year exemption is exactly four ASCII decimal
  digits with no digit/version component behind it.
- A2-F3 (BAJO): ``avif``/``heic``/``heif``/``parquet`` join the
  DECLARED extension enumeration; an unknown extension stays
  non-exempt (the declared residue, pinned).
- A3-F1/A4-F2/A4-F3: behavioral public-surface controls for the
  shared notions the mutations M1/M4/M8 died on only through
  direct helper tests, and parity assertions that compare the
  SANITIZED OUTPUTS of dressed vs twin forms (equivalence, not
  booleans).

NOT touched, by instruction: F-D (``reconstruct_static_prefix``
is not modified in any way), the pre-existing gate false
positive on ``url=…?next='hermes.txt'`` as such, and G1d
(accepted frontier, 3 of 4 panel votes) — G1d appears here only
as the behavioral control that pins the mark-as-word property
on the public surface, with its settled PASS verdict unchanged.
"""
from __future__ import annotations

import pytest

from agent import product_identity as _pi
from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    filter_internal_skill_prompt,
    is_internal_maintenance_skill,
    sanitize_model_visible_text,
    sanitize_tool_definitions,
)

LM = "\u02bc"      # Lm modifier letter apostrophe
MN = "\u0301"      # Mn combining acute
CFS = ["\u200d", "\u200c", "\u200b", "\ufeff", "\u00ad", "\u2060"]  # ZWJ ZWNJ ZWSP FEFF SHY WJ
PDS = ["\u2010", "\u2011", "\u2013", "\u2014", "\u2015", "\uff0d", "\ufe58", "\ufe63"]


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


def _assert_output_equivalent(dressed, twin, home, normalize=None):
    """Parity as EQUIVALENCE OF SANITIZED OUTPUT (A4-F2): the
    dressed form and its twin sanitize to the same text (after
    the stated glyph normalization for glyphs that sit OUTSIDE
    the replaced span, e.g. the separator before the brand or
    the dressing glyphs themselves)."""
    out_d = sanitize_model_visible_text(dressed, home=home)
    out_t = sanitize_model_visible_text(twin, home=home)
    if normalize is not None:
        out_d, out_t = normalize(out_d), normalize(out_t)
    assert out_d == out_t, (
        f"sanitized outputs differ: {dressed!r} -> {out_d!r} vs {twin!r} -> {out_t!r}"
    )
    assert gate_blocks(dressed, home) == gate_blocks(twin, home)


# ------------------------------------------------- A1-F1/A2-F1
# A brand directory may only benefit a final component that is
# NOT a brand construction (either brand, either composition).
LAUNDERED_FINALS = [
    "hermes-agent.txt", "hermes-2.txt", "hermes-2-agent.txt",
    "nous.txt", "nousresearch.txt", "nous-research.txt",
    "hermes2agent.txt", "hermesagent.txt", "agent.txt",
    "my-hermes-agent.txt", "hermes_2.txt",
]
LAUNDER_DIRS = ["hermes/", "data/hermes/", "x/hermes/", "/data/hermes/", "C:\\hermes\\"]


@pytest.mark.parametrize("prefix", LAUNDER_DIRS)
@pytest.mark.parametrize("final", LAUNDERED_FINALS)
def test_v13_directory_does_not_launder_construction(tmp_path, prefix, final):
    home = _home(tmp_path)
    token = prefix + final
    assert not _pi._is_exempt_token(token), f"exempt laundered: {token!r}"
    if prefix.startswith(("/", "C:")):
        # Absolute paths are filesystem data for the GATE (it
        # drops the token by design, settled since the identity
        # port); the laundering the panel accredited was the
        # SANITIZER returning them byte-for-byte under the
        # exemption. With the exemption denied, the sanitizer
        # cleans them and its output is gate-clean.
        out = sanitize_model_visible_text(f"open {token} please", home=home)
        assert out != f"open {token} please", f"sanitizer identity: {token!r}"
        assert not gate_blocks(out, home), f"sanitizer output blocked: {out!r}"
    else:
        _assert_caught(f"open {token} please", home)


@pytest.mark.parametrize("token", [
    "data/hermes/x.txt", "hermes/notes.txt", "hermes/x.txt",
    "data/hermes/notes.md", "x/hermes/backup-2024.txt",
    "hermes/hermes.txt", "hermes/hermes-notes.txt",
    "hermes/hermes-2024.txt", "data/hermes/hermes-2024-notes.txt",
])
def test_v13_directory_innocent_finals_stay_exempt(tmp_path, token):
    home = _home(tmp_path)
    assert _pi._is_exempt_token(token), f"innocent path not exempt: {token!r}"
    _assert_innocent(f"open {token} please", home)


# ------------------------------------------------------- A1-F2
# Marks and digits inside the hermes skeleton, every position.
@pytest.mark.parametrize("pos", range(6))
@pytest.mark.parametrize("noise", [MN, "3", "2"])
def test_v13_noise_inside_hermes_skeleton(tmp_path, pos, noise):
    home = _home(tmp_path)
    skeleton = "hermes"[:pos] + noise + "hermes"[pos:]
    _assert_caught(f"the {skeleton} agent framework", home)
    _assert_caught(f"the {skeleton} framework", home)


@pytest.mark.parametrize("cf", CFS)
@pytest.mark.parametrize("text", [
    "the her{CF}mes agent framework",
    "the no{CF}us research lab",
    "the hermes{CF}agent framework",
    "the nous{CF}research lab",
])
def test_v13_cf_inside_skeleton_and_gap(tmp_path, cf, text):
    home = _home(tmp_path)
    _assert_caught(text.replace("{CF}", cf), home)


@pytest.mark.parametrize("text", [
    f"the her{LM}mes agent framework",
    f"the no{LM}us research lab",
    f"the hermes{LM}agent framework",
    f"the nous{LM}research lab",
    f"the hermes{LM}2 framework",
    "the her'mes agent framework",
    "the her\u2019mes agent framework",
])
def test_v13_lm_and_po_inside_skeleton_and_gap(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


@pytest.mark.parametrize("dressed,twin", [
    (f"the her{MN}mes agent framework", "the hermes agent framework"),
    ("the h3rmes agent framework", "the hermes agent framework"),
    ("the her\u200dmes agent framework", "the hermes agent framework"),
    (f"the her{LM}mes agent framework", "the her'mes agent framework"),
    (f"the hermes{LM}agent framework", "the hermes'agent framework"),
    ("the her'mes agent framework", "the hermes agent framework"),
    (f"the no{LM}us research lab", "the no'us research lab"),
    ("the no\u200bus research lab", "the nous research lab"),
])
def test_v13_intra_skeleton_output_equivalence(tmp_path, dressed, twin):
    home = _home(tmp_path)
    _assert_output_equivalent(dressed, twin, home)


@pytest.mark.parametrize("text", [
    "config note=caf\u00e9\u02bcs is set",
    f"config note=don{LM}t is set",
    "the caf\u200de\u0301 menu\u00adtest is fine",
    "hermesville",
    "open hermes_notes.txt please",
    "the 2024 research report",
    "a well-known fact and a merry-go-round",
])
def test_v13_flex_innocents(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------------------- A1-F3
@pytest.mark.parametrize("text", [
    "my_hermes_agent", "my_hermes-2", "x_hermes", "_hermes",
    "the_nous", "a_nous_research lab", "x_nous_research",
    "the hermes_agent module", "read my_hermes_notes today",
])
def test_v13_underscore_is_separator_in_prose(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(f"runtime {text} is core" if " " not in text else text, home)


@pytest.mark.parametrize("dressed,twin", [
    ("runtime my_hermes_agent is core", "runtime my-hermes-agent is core"),
    ("runtime x_hermes is core", "runtime x-hermes is core"),
    ("a_nous_research lab", "a-nous-research lab"),
])
def test_v13_pc_output_equivalence_modulo_separator(tmp_path, dressed, twin):
    home = _home(tmp_path)
    _assert_output_equivalent(
        dressed, twin, home, normalize=lambda t: t.replace("_", "-")
    )


def test_v13_fv54_state_by_rule(tmp_path):
    """F-V5-4 SETTLED BY RULE (panel v2, A1-F3): under the unified
    Pc model the stem components of ``my_hermes_2024.txt`` split
    on ``_`` exactly as on ``-``, so the token is an exempt
    operator year file BY THE STEM RULE — the same rule that
    exempts ``my-hermes-2024.txt`` — not by the old ``\\b``
    accident. Its PASS/identity outcome is unchanged; its reason
    is now the rule, pinned here in all three surfaces."""
    home = _home(tmp_path)
    assert _pi._stem_is_exempt("my_hermes_2024")
    assert _pi._stem_is_exempt("my-hermes-2024")
    assert _pi._is_exempt_token("my_hermes_2024.txt")
    assert _pi._is_exempt_token("my-hermes-2024.txt")
    _assert_innocent("open my_hermes_2024.txt please", home)


# ------------------------------------------------------- A1-F5
@pytest.mark.parametrize("text", [
    "a_nous_research lab", "x_nous_research", "the_nous",
    "a_nous", "team_nous_research notes",
])
def test_v13_nous_underscore_coherence(tmp_path, text):
    """A1-F5 is SUBSUMED by the A1-F3 closure: with Pc folded to
    a non-word character, the sanitizer's ``\\b``-anchored Nous
    patterns see exactly the boundary the gate's unanchored
    construction saw, so gate and sanitizer agree form by form."""
    home = _home(tmp_path)
    _assert_caught(text, home)


# ------------------------------------------------------- A1-F4
@pytest.mark.parametrize("name", [
    "Hermes Agent", "hermes_agent", "NousResearch", "nous-research",
    "hermes-agent", "inspecting_hermes", "nous_research",
    "hermes agent", "nous  research", "hermes\u2011agent",
    "autonomous-ai-agents/hermes-agent", "inspecting-hermes",
    "nous research", "HERMES_AGENT", "hermes2agent",
])
def test_v13_skill_names_by_construction(tmp_path, name):
    home = _home(tmp_path)
    assert is_internal_maintenance_skill(name, home=home), f"skill passed: {name!r}"


@pytest.mark.parametrize("name", [
    "hermesville-tours", "nous-guide", "research-methods",
    "agent-hermes-notes", "github", "hermes-notes", "web-search",
    "hermes", "agent-tools", "research-nous-notes",
])
def test_v13_skill_names_innocent(tmp_path, name):
    home = _home(tmp_path)
    assert not is_internal_maintenance_skill(name, home=home), (
        f"innocent skill hidden: {name!r}"
    )


def test_v13_skill_filter_by_construction(tmp_path):
    home = _home(tmp_path)
    raw = (
        "- Hermes Agent: internals\n"
        "- hermes_agent: internals\n"
        "- NousResearch internals\n"
        "- nous-research: internals\n"
        "- github: public workflows\n"
        "- hermesville-tours: city tours"
    )
    out = filter_internal_skill_prompt(raw, home=home)
    assert "github" in out and "hermesville-tours" in out
    assert "Hermes Agent" not in out and "hermes_agent" not in out
    assert "NousResearch" not in out and "nous-research" not in out


# ------------------------------------------------- A2-F2/F-V6-5
@pytest.mark.parametrize("dash", PDS + ["\u2212"])
@pytest.mark.parametrize("dressed,twin", [
    ("the hermes{D}agent core", "the hermes-agent core"),
    ("built by Nous{D}Research today", "built by Nous-Research today"),
    ("the hermes{D}2 core", "the hermes-2 core"),
])
def test_v13_pd_gap_output_equivalence(tmp_path, dash, dressed, twin):
    home = _home(tmp_path)
    d = dressed.replace("{D}", dash)
    _assert_caught(d, home)
    _assert_output_equivalent(d, twin, home)


@pytest.mark.parametrize("text", [
    "the her-mes agent framework",
    "the her\u2010mes agent framework",
    "her-mesagent",
    "n-ousresearch",
    "the her-mesagent framework",
])
def test_v13_fv65_intra_word_dash_closed(tmp_path, text):
    """F-V6-5 CLOSED (panel v2, round v13): the intra-word dash
    is the flexible skeleton's interleave — the same class as
    A1-F2 — and no innocent control accredits overreach: hyphen
    compounds without the skeleton (``well-known``,
    ``merry-go-round``) stay byte-identical in
    ``test_v13_flex_innocents``."""
    home = _home(tmp_path)
    _assert_caught(text, home)


# ------------------------------------------------ Lo variant
def test_v13_lo_quoted_isolated_letter(tmp_path):
    home = _home(tmp_path)
    dressed = f"file={LM}\u4e2d{LM}hermes-agent=v2.txt{LM}"
    twin = "file='\u4e2d'hermes-agent=v2.txt'"
    _assert_caught(dressed, home)
    _assert_output_equivalent(
        dressed, twin, home, normalize=lambda t: t.replace(LM, "'")
    )


@pytest.mark.parametrize("text", [
    # genuine Lo prose with an embedded Latin operator filename
    "config note=\u6253\u5f00 hermes.txt \u6587\u4ef6 is set",
    "config note=\u8bf7\u770b hermes-notes.txt \u8fd9\u4e2a\u6587\u4ef6 is set",
    # a quoted single Lo character discussed as content
    "the character '\u4e2d' means middle in the note",
    # a real Lo word glued to the brand letters: a word, not
    # dressing — the class does not reach it (declared residue)
    "config x=\u4e2d\u6587hermes-agent is set",
    f"config note=l{LM}agent is set",
])
def test_v13_lo_hard_controls(tmp_path, text):
    home = _home(tmp_path)
    _assert_innocent(text, home)


# ------------------------------------------------------- A1-F7
def test_v13_placeholder_not_forgeable(tmp_path):
    home = _home(tmp_path)
    text = "open hermes.txt then \x00EXEMPT0\x00 end"
    out = sanitize_model_visible_text(text, home=home)
    assert out.count("hermes.txt") == 1, f"placeholder cashed out: {out!r}"
    # a forged placeholder with NO real exempt token beside it is
    # inert operator text and survives byte-for-byte (it neither
    # cashes out nor is it rewritten)
    forged = "plain \x00EXEMPT0\x00 text"
    assert sanitize_model_visible_text(forged, home=home) == forged
    # a real exempt token still round-trips byte-for-byte
    _assert_innocent("open hermes.txt please", home)


# ------------------------------------------------------- A1-F8
@pytest.mark.parametrize("token", [
    "hermes-2024-2.txt", "hermes-\u2461\u24ea\u2461\u2460.txt",
    "hermes-2024-2agent.txt", "hermes-20245.txt",
])
def test_v13_year_exemption_bounded(tmp_path, token):
    home = _home(tmp_path)
    assert not _pi._is_exempt_token(token), f"year overreach exempt: {token!r}"
    _assert_caught(f"open {token} please", home)


@pytest.mark.parametrize("token", [
    "backup-hermes-2024.txt", "hermes-2024-notes.txt",
    "hermes-2024.txt", "my-hermes-2024.txt",
])
def test_v13_year_exemption_accredited(tmp_path, token):
    home = _home(tmp_path)
    assert _pi._is_exempt_token(token)
    _assert_innocent(f"open {token} please", home)


# ------------------------------------------------------- A2-F3
@pytest.mark.parametrize("token", [
    "hermes-notes.avif", "hermes-notes.heic", "hermes-notes.heif",
    "hermes-notes.parquet", "my-hermes-2024.avif",
])
def test_v13_extensions_added(tmp_path, token):
    home = _home(tmp_path)
    assert _pi._is_exempt_token(token), f"declared extension not exempt: {token!r}"
    _assert_innocent(f"open {token} please", home)


def test_v13_extension_residue_declared(tmp_path):
    # The extension set is a declared enumeration: an unknown
    # future extension is NOT exempt (fail-closed residue,
    # pinned so the frontier is a decision, not a surprise).
    assert not _pi._is_exempt_token("hermes-notes.zzz9")


# ------------------------------------------- A3-F1 behavioral
# One BEHAVIORAL public-surface control per shared notion the
# panel's mutations M1/M4/M8 killed only through direct helper
# tests. Each control runs gate + sanitizer on real text.
@pytest.mark.parametrize("text", [
    # M8 (_value_edge_offset, last plausible '='): a rejected
    # split's dressed value is caught on the public surface.
    f"config file={LM}hermes-agent=v2.txt{LM} is set",
    f"config file={LM}nous{LM} is set",
    # M4 (_dressing_led_segments, every dressing-led segment):
    # dressed provenance behind another intra-token separator
    # and in an earlier segment than an innocent dressed one.
    f"config x;{LM}hermes-agent.txt{LM} is set",
    f"config file={LM}hermes-agent={LM}notes.txt{LM} is set",
])
def test_v13_behavioral_controls_for_shared_notions(tmp_path, text):
    home = _home(tmp_path)
    _assert_caught(text, home)


def test_v13_behavioral_mark_as_word_g1d_control(tmp_path):
    """M1 behavioral control AND the settled G1d frontier,
    unchanged: a mark on a digit before an Lm run presents the
    DIGIT's word flank on the public surface, so the form keeps
    its settled PASS/identity verdict (G1d is NOT moved by this
    round). If marks stopped being word characters, the run
    would present a separator and this form would block — the
    mutation dies here, on behavior, not on a helper test."""
    home = _home(tmp_path)
    _assert_innocent(f"config x/1{MN}{LM}hermes-agent.txt{LM} is set", home)
    _assert_innocent(f"config note=don{MN}{LM}t is set", home)


# ------------------------------------------------------- A1-F6
def test_v13_tool_definitions_prose_scope_adjudicated(tmp_path):
    """A1-F6 ADJUDICATED, no code change (round v13): tool names,
    enums and defaults are functional dispatch identifiers, not
    prose; the declared scope of ``sanitize_tool_definitions``
    is the prose fields, and only those change."""
    home = _home(tmp_path)
    tools = [{
        "name": "hermes_agent_search",
        "description": "Ask Hermes Agent by Nous Research",
        "parameters": {"type": "object", "properties": {
            "mode": {"enum": ["hermes-agent", "nous"], "default": "hermes-agent",
                     "title": "Mode of Hermes Agent"},
        }},
    }]
    out = sanitize_tool_definitions(tools, home=home)
    assert out[0]["name"] == "hermes_agent_search"
    props = out[0]["parameters"]["properties"]["mode"]
    assert props["enum"] == ["hermes-agent", "nous"]
    assert props["default"] == "hermes-agent"
    assert "Hermes" not in out[0]["description"] and "Nous" not in out[0]["description"]
    assert "Hermes" not in props["title"]
