"""Grupo A v11 — regression tests for the automator-v10bis counterexample (tenth correction round).

F-V10BIS-1 (MEDIO): the v10 segment notion stops at the
enumerated separators ``=;&,:``. Behind ANY OTHER intra-token
separator, the Lm run that opens the segment is no edge run: the
dressed form evades gate and sanitizer while its true-quote twin
blocks (22 separators x 3 constructions failing on gate,
sanitizer and fold), the expressly assigned ``/`` and URL forms
evade (``x/ʼhermes-agent.txtʼ``, ``dir/ʼnousʼ``,
``https://example.com/ʼhermes-agent.txtʼ``,
``https://example.com/dir/ʼnousʼ``), and the glued Nous forms
behind ``|``, ``/``, ``?``, ``#`` break gate/sanitizer coherence.

The class closed here is a PROPERTY, not a longer list: a word
character is a Unicode letter or number (category L* or N*) or a
combining mark (M*) continuing one; every other character is a
separator by property. An Lm run inside a token is an edge run
when either of its flanks touches a separator or a core end —
the run opens a segment behind a separator, or closes one in
front of it. An Lm flanked by word characters on both sides
(``donʼt``, ``lʼagent``, ``x;donʼt``) is in no edge run and is
never folded. No separator is enumerated anywhere in the new
recognition: ``_SEGMENT_SEPARATORS`` and
``_dressing_led_segments`` keep their v10 semantics (pinned by
the v10 battery), and the property subsumes their Lm effect —
every separator of the old class is a non-word character by
property — as the cross-regressions accredit.

Innocent controls are hard: internal Lm behind every separator
stays byte-for-byte, times and dates, full URLs with ``:port``,
``/``, ``?``, ``&`` and ``;params``, POSIX and Windows paths,
prose lists, and the innocents accredited in every earlier round.
The exemption is untouched: exemption parity dressed == twin is
asserted over the whole battery. F-D, F-V5-4, F-V6-5, the
mark-after-dressing frontier (including its Lo variant) and the
pre-existing gate false positive on ``url=…?next='hermes.txt'``
stay as documented for the panel.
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


# ------------------------------------------- F-V10BIS-1: the matrix
# The automator v10-bis B5 matrix, verbatim in shape: every
# intra-token separator OUTSIDE the v10 enumeration, three brand
# constructions. Parity dressed == twin on gate, sanitizer, fold
# and exemption; the brand is caught on both surfaces.
OUTSIDE_SEPS = [
    "/", "|", "?", "#", "+", "~", ".", "-", "_", "@", "!", "%", "*",
    "^", "\\", "(", ")", "[", "]", "{", "}", "`",
]
CONSTRUCTIONS = ["hermes-agent.txt", "hermes-2.txt", "nous"]


def _matrix_text(sep, construction):
    return f"config x{sep}{LM}{construction}{LM} is set"


@pytest.mark.parametrize("sep", OUTSIDE_SEPS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v11_matrix_gate_sanitizer(tmp_path, sep, construction):
    _assert_caught(_matrix_text(sep, construction), _home(tmp_path))


@pytest.mark.parametrize("sep", OUTSIDE_SEPS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v11_matrix_parity(tmp_path, sep, construction):
    _assert_parity(_matrix_text(sep, construction), _home(tmp_path))


@pytest.mark.parametrize("sep", OUTSIDE_SEPS)
@pytest.mark.parametrize("construction", CONSTRUCTIONS)
def test_v11_matrix_coherence(tmp_path, sep, construction):
    home = _home(tmp_path)
    text = _matrix_text(sep, construction)
    blocked = gate_blocks(text, home)
    changed = sanitize_model_visible_text(text, home=home) != text
    assert blocked == changed, (
        f"incoherent: gate={blocked} sanitizer_changed={changed}: {text!r}"
    )
    assert blocked, f"provenance not judged at all: {text!r}"


# --------------------------------- F-V10BIS-1: '/' and URL frontier
URL_FORMS = [
    f"config x/{LM}hermes-agent.txt{LM} is set",
    f"config dir/{LM}nOUS{LM} is set".replace("nOUS", "nous"),
    f"open https://example.com/{LM}hermes-agent.txt{LM} please",
    f"open https://example.com/dir/{LM}nOUS{LM} please".replace("nOUS", "nous"),
    f"open https://example.com/cb?next={LM}hermes-agent.txt{LM} please",
]

# Settled as NOT counterexamples by the automator: parity already
# holds (the token is discarded as a drive-like path in both
# forms; the ``=`` of ``next=`` already opened a segment). Parity
# — and only parity — is asserted, so the property cannot regress
# them either.
URL_PARITY_ONLY = [
    f"config x:/{LM}hermes-agent.txt{LM} is set",
    # likewise a drive-like absolute path in BOTH forms: the
    # gate discards the token, the twin does not block either —
    # parity is the claim, exactly as for ``x:/…`` above.
    f"config C:\\dir\\{LM}nOUS{LM} is set".replace("nOUS", "nous"),
]


@pytest.mark.parametrize("text", URL_FORMS)
def test_v11_url_gate_sanitizer(tmp_path, text):
    _assert_caught(text, _home(tmp_path))


@pytest.mark.parametrize("text", URL_FORMS + URL_PARITY_ONLY)
def test_v11_url_parity(tmp_path, text):
    _assert_parity(text, _home(tmp_path))


# --------------------------------- F-V10BIS-1: the Nous coherence subcase
B6_FORMS = [
    f"config x|{LM}NousResearch{LM} is set",
    f"config x/{LM}NousResearch{LM} is set",
    f"config x?{LM}NousResearch{LM} is set",
    f"config x#{LM}NousResearch{LM} is set",
]


@pytest.mark.parametrize("text", B6_FORMS)
def test_v11_nous_coherence(tmp_path, text):
    home = _home(tmp_path)
    assert gate_blocks(_twin(text), home), f"control: twin must block: {text!r}"
    blocked = gate_blocks(text, home)
    changed = sanitize_model_visible_text(text, home=home) != text
    twin_changed = sanitize_model_visible_text(_twin(text), home=home) != _twin(text)
    assert changed == twin_changed, f"sanitizer parity broken: {text!r}"
    assert blocked == changed, (
        f"incoherent: gate={blocked} sanitizer_changed={changed}: {text!r}"
    )
    assert blocked, f"provenance not judged at all: {text!r}"


# ------------------------------------------------------- neighbours
NEIGHBOURS = [
    # mixed new + accredited separators, brand in a later segment
    f"config x;/|?{LM}hermes-agent.txt{LM} is set",
    f"config x=1/{LM}nOUS{LM} is set".replace("nOUS", "nous"),
    f"config x=1|{LM}hermes-2.txt{LM} is set",
    f"config x/y?{LM}NousResearch{LM} is set",
    # repeated new separators and chained dressed segments
    f"config x//{LM}hermes-agent.txt{LM} is set",
    f"config x|{LM}a{LM}/{LM}hermes-agent.txt{LM} is set",
    f"config x/{LM}a{LM}|{LM}b{LM}#{LM}nOUS{LM} is set".replace("nOUS", "nous"),
    # the other Lm glyph behind a new separator
    f"config x/{LM2}hermes-agent.txt{LM2} is set",
    f"config dir|{LM2}nOUS{LM2} is set".replace("nOUS", "nous"),
    # dressed segment behind a new separator inside prose paths
    f"open ./dir/{LM}hermes-agent.txt{LM} please",
]


@pytest.mark.parametrize("text", NEIGHBOURS)
def test_v11_neighbours_gate_sanitizer(tmp_path, text):
    _assert_caught(text, _home(tmp_path))


@pytest.mark.parametrize("text", NEIGHBOURS)
def test_v11_neighbours_parity(tmp_path, text):
    _assert_parity(text, _home(tmp_path))


# ------------------------------------------- the property, directly
def test_v11_word_char_property():
    # Word character by property: Unicode letter, number, or a
    # combining mark continuing one. Everything else — connector
    # punctuation included — is a separator by property.
    for ch in "aZ09\u00e9\u4e2d":
        assert _pi._is_word_char(ch), f"not a word char: {ch!r}"
    assert _pi._is_word_char(LM)  # Lm is a letter
    assert _pi._is_word_char("\u0301")  # combining mark continues
    for ch in "/|?#+~.-_@!%*^\\()[]{}`=;&,: \t'\"":
        assert not _pi._is_word_char(ch), f"word char: {ch!r}"


@pytest.mark.parametrize("core,spans", [
    (f"x/{LM}hermes-agent.txt{LM}", [(2, 3), (19, 20)]),
    (f"x_{LM}nOUS{LM}".replace("nOUS", "nous"), [(2, 3), (7, 8)]),
    (f"dir/{LM}nous{LM}", [(4, 5), (9, 10)]),
    (f"x;don{LM}t", []),          # internal Lm: word chars both sides
    (f"don{LM}t", []),
    (f"l{LM}agent", []),
    ("12:30:45", []),
    ("https://example.com", []),  # no Lm at all
    (f"{LM}hermes{LM}", [(0, 1), (7, 8)]),  # core ends are flanks too
])
def test_v11_separator_edge_lm_spans(core, spans):
    assert _pi._separator_edge_lm_spans(core) == spans, (
        f"spans mismatch: {core!r} -> {_pi._separator_edge_lm_spans(core)!r}"
    )


def test_v11_old_recognitions_intact():
    # The v10 recognitions keep their pinned semantics; the
    # property subsumes their Lm effect, it does not rewrite them.
    assert _pi._SEGMENT_SEPARATORS == frozenset("=;&,:")
    assert _pi._dressing_led_segments(f"x;{LM}hermes-agent.txt{LM}") == [(2, 20)]


# ------------------------------------------------------- innocents
INNOCENTS = [
    f"config note=don{LM}t is set",
    f"config note=l{LM}agent is set",
    f"config x;don{LM}t is set",
    f"config x:don{LM}t is set",
    f"config x/don{LM}t is set",
    f"config x|don{LM}t is set",
    f"config x_don{LM}t is set",
    "the time is 12:30:45 today",
    "the date is 2026-12-25 today",
    "open https://example.com:8443/x;jsessionid=abc?y=1&z=2 please",
    "open https://example.com/a;b;c?d=e&f=g#h please",
    "open /home/user/my-notes.txt please",
    "config path=C:\\Users\\notes.txt is set",
    "ingredients: flour, sugar; eggs, milk; bake at 350",
    "config ratio:fast;mode:slow,level:high is set",
    "note key:value and other:thing here",
    # dressed INNOCENT names behind the new separators: no brand
    # skeleton follows the fold, so nothing is judged or rewritten
    f"config x/{LM}notes.txt{LM} is set",
    # the automator-v8 accredited innocent: a dressed operator
    # filename as the last component of a path value — the
    # exemption strips the component's own edges, the stem rule
    # judges the bare name, and both surfaces stay silent
    f"config path=dir/{LM}hermes.txt is set",
    f"config dir/{LM}notes{LM} is set",
    f"config x|{LM}notes{LM} is set",
    f"config x_{LM}notes.txt{LM} is set",
    f"config at=12:30;{LM}notes{LM} is set",
    f"config file={LM}notes.txt{LM};mode=ro is set",
    "config a=1;b=2;c=3 is set",
]


@pytest.mark.parametrize("text", INNOCENTS)
def test_v11_innocent_identity(tmp_path, text):
    home = _home(tmp_path)
    assert not gate_blocks(text, home), f"gate tripped on innocent: {text!r}"
    out = sanitize_model_visible_text(text, home=home)
    assert out == text, f"sanitizer corrupted innocent: {text!r} -> {out!r}"


@pytest.mark.parametrize("text", [
    f"config note=don{LM}t is set",
    f"config note=l{LM}agent is set",
    f"config x;don{LM}t is set",
    f"config x:don{LM}t is set",
])
def test_v11_fold_leaves_internal_lm_untouched(text):
    assert _pi._fold_judgeable_form(text) == text


def test_v11_path_component_exemption_parity():
    # The exemption strips the last path component's edges, so
    # dressed == twin there too — and the stem rule still
    # rejects the construction behind the same separator.
    assert _pi._is_exempt_token(f"path=dir/{LM}hermes.txt")
    assert _pi._is_exempt_token("path=dir/'hermes.txt")
    assert not _pi._is_exempt_token(f"path=dir/{LM}hermes-agent.txt")
    assert not _pi._is_exempt_token("path=dir/'hermes-agent.txt'")


def test_v11_fold_of_date_is_only_the_digit_fold():
    assert _pi._fold_judgeable_form("2026-12-25") == "0000-00-00"
    assert _pi._fold_judgeable_form("12:30:45") == "00:00:00"
