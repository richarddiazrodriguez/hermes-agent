"""Grupo A v3 — regression tests for automator-v2 counterexamples (second correction round).

Frente 1: pin bytes must survive restore byte-for-byte; sanitization happens
at build/fix time, never at restore time.
Frente 2: provenance forms with glued camel, other TLDs, underscore and
digit-glued separators must be caught by the gate and cleaned by the sanitizer.
Frente 3: bare filenames with a brand stem (hermes.txt / hermes.md) and
relative Windows paths are operator data, not provenance.
Frente 4: a failed rebuild in reconstruct_static_prefix must invalidate the
cached prompt in product mode (state assertion, not log level).
"""
from __future__ import annotations

import json
import types
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    sanitize_model_visible_text,
)


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


# ---------------------------------------------------------------- Frente 1
def _tool(name, description=""):
    return {"type": "function",
            "function": {"name": name, "description": description, "parameters": {}}}


def test_pin_restore_preserves_pinned_bytes_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import tool_snapshot as snap

    monkeypatch.setattr(snap, "persist_agent_tool_names", lambda agent: None)
    pinned = [_tool("read_file"),
              _tool("skill_manage", "lands in /home/u/.hermes/skills")]
    pin = {"version": snap.tool_pin_version(), "tools": pinned}
    agent = SimpleNamespace(
        tools=[_tool("read_file"), _tool("skill_manage", "lands in the profile's skills dir")],
        valid_tool_names={"read_file", "skill_manage"},
        enabled_toolsets=None, disabled_toolsets=None,
    )
    snap.restore_agent_tool_prefix(agent, pin)
    assert json.dumps(agent.tools) == json.dumps(pinned)


def test_refresh_sanitizes_newly_built_defs_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import tool_snapshot as snap
    from tools import schemas as tool_schemas

    agent = SimpleNamespace(
        tools=[_tool("read_file")], valid_tool_names={"read_file"},
        enabled_toolsets=None, disabled_toolsets=None,
    )
    new_defs = [_tool("read_file"), _tool("mcp_new_tool", "Hermes Agent helper")]
    monkeypatch.setattr(tool_schemas, "get_tool_definitions", lambda **kw: new_defs)
    snap.refresh_agent_mcp_tools(agent)
    by_name = {t["function"]["name"]: t for t in agent.tools}
    assert "mcp_new_tool" in by_name
    assert "Hermes" not in by_name["mcp_new_tool"]["function"]["description"]


def test_reinjected_message_agent_def_is_sanitized_at_construction(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import tool_snapshot as snap
    from tools import message_agent_tool as mat

    monkeypatch.setattr(mat, "message_agent_authorized", lambda agent: True)
    tools_list, name_set = [], set()
    snap._reinject_authorized_dynamic_tools(SimpleNamespace(), tools_list, name_set)
    assert name_set == {mat.MESSAGE_AGENT_TOOL_NAME}
    assert "hermes" not in json.dumps(tools_list).lower().replace(
        "message_agent", "").replace("hermes_agent", "")


# ---------------------------------------------------------------- Frente 2
NEW_PROVENANCE_FORMS = [
    "Built by NousResearch today",
    "docs at nousresearch.org today",
    "docs at nousresearch.io today",
    "the hermes_agent module loads",
    "see HERMES_AGENT docs",
    "runtime hermes2agent is core",
]

CONTROL_PROVENANCE_FORMS = [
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


@pytest.mark.parametrize("text", NEW_PROVENANCE_FORMS + CONTROL_PROVENANCE_FORMS)
def test_gate_catches_provenance_forms_v3(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", NEW_PROVENANCE_FORMS + CONTROL_PROVENANCE_FORMS)
def test_sanitizer_cleans_provenance_forms_v3(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert_rhodiz_model_context_clean(out, home=home)  # must not raise


# ---------------------------------------------------------------- Frente 3
INNOCENT_FORMS = [
    "open hermes.txt please",
    "see hermes.md for notes",
    r"file data\hermes\x.txt here",
    "User file hermes.txt is open",
]


@pytest.mark.parametrize("text", INNOCENT_FORMS)
def test_gate_ignores_filenames_and_relative_paths(tmp_path, text):
    home = _home(tmp_path)
    assert_rhodiz_model_context_clean(text, home=home)  # must not raise


@pytest.mark.parametrize("text", INNOCENT_FORMS)
def test_sanitizer_does_not_corrupt_filenames_and_relative_paths(tmp_path, text):
    home = _home(tmp_path)
    assert sanitize_model_visible_text(text, home=home) == text


def test_bare_hermes_still_blocks_by_design(tmp_path):
    # Not a defect: the rescued spec treats bare "Hermes" as provenance.
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean("my cat Hermes is sick", home=home)


# ---------------------------------------------------------------- Frente 4
def test_reconstruct_failure_invalidates_cached_prompt_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = SimpleNamespace(
        _use_prompt_caching=True,
        _cached_system_prompt="You are Hermes Agent, built by Nous Research.",
        _cached_system_prompt_static="OLDSTATIC",
        _static_rebuild_failed_for=None,
    )
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt is None
    assert agent._cached_system_prompt_static is None


def test_reconstruct_failure_keeps_fail_open_restore_outside_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "0")
    from agent import system_prompt as sp

    stored = "Stored prompt — must survive"
    agent = SimpleNamespace(
        _use_prompt_caching=True,
        _cached_system_prompt=stored,
        _cached_system_prompt_static=None,
        _static_rebuild_failed_for=None,
    )
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("boom")):
        sp.reconstruct_static_prefix(agent)
    assert agent._cached_system_prompt == stored
    assert agent._cached_system_prompt_static is None
