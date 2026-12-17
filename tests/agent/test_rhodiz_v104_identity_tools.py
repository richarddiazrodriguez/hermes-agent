from __future__ import annotations

import asyncio
import json
import logging
import tomllib
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]


def test_soul_and_default_soul_are_rhodiz_and_upstream_default_is_legacy():
    from hermes_cli.default_soul import DEFAULT_SOUL_MD, is_legacy_template_soul

    assert (ROOT / "SOUL.md").read_text(encoding="utf-8").startswith("You are RHODIZ IA")
    assert DEFAULT_SOUL_MD.startswith("You are RHODIZ IA")
    assert "created by RHODIZ IT LLC" in DEFAULT_SOUL_MD
    upstream = (
        "You are Hermes Agent, built by Nous Research. Be direct: match the length of your reply to the weight of "
        "the ask — a one-line question gets a one-line answer, and finished work gets a short report of what "
        "changed, what's verified, and what's left, never a replay of the process. No filler (\"Great question,\" "
        "\"I'd be happy to\"), no restating the request back, no re-summarizing what you already said, no narrating "
        "tool calls the user can see. Plain claims over adjectives; when unsure, say so plainly. Agree because it's "
        "right, not because the user said it. Depth is earned — give it when the user asks for detail, teaches, or "
        "the stakes demand it, not by default."
    )
    assert is_legacy_template_soul(upstream)
    assert is_legacy_template_soul(upstream.replace("—", "--"))
    assert not is_legacy_template_soul(DEFAULT_SOUL_MD)
    assert not is_legacy_template_soul("A persona the user wrote.")


def test_product_mode_default_identity_without_soul(monkeypatch):
    from agent.system_prompt import _identity_parts

    agent = SimpleNamespace(load_soul_identity=False, skip_context_files=True)
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    parts, loaded = _identity_parts(agent, None)
    assert loaded is False
    assert parts[0].startswith("You are RHODIZ IA")
    assert "Hermes" not in parts[0]
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "0")
    assert _identity_parts(agent, None)[0][0].startswith("You are Hermes Agent")


def test_framework_help_absent_only_in_product_mode():
    from agent.prompt_builder import framework_help_guidance

    assert framework_help_guidance(True) == ""
    assert framework_help_guidance(True, skill_variant=True) == ""
    assert "Hermes Agent" in framework_help_guidance(False)
    assert "skill_view" in framework_help_guidance(False, skill_variant=True)


def test_plugin_section_budget_and_neutral_markers():
    from hermes_cli import plugins_dispatch as d

    assert d.MAX_SYSTEM_PROMPT_SECTION_CHARS == 8_000
    assert d.MAX_SYSTEM_PROMPT_SECTIONS_TOTAL_CHARS == 16_000
    assert d.DEFAULT_SYSTEM_PROMPT_SECTION_MAX_CHARS == 4_000
    rendered = d.format_system_prompt_section("rhodiz.personality", "RHODIZ IA")
    assert "hermes" not in (d.PLUGIN_SECTIONS_START + d.PLUGIN_SECTIONS_END + rendered).lower()
    assert "agent-plugin-section-chars:9" in rendered


def test_plugin_section_recovery_accepts_current_and_legacy_frames():
    from agent.system_prompt import _restore_plugin_prompt_sections
    from hermes_cli.plugins_dispatch import RenderedPluginSystemPromptSection, format_system_prompt_sections

    section = RenderedPluginSystemPromptSection(
        id="rhodiz.personality", content="R" * 8_000, position="after_memory", plugin="x")
    current = format_system_prompt_sections([section])
    suffix = "\n\nConversation started: today"
    assert _restore_plugin_prompt_sections(current + suffix)[0].content == "R" * 8_000
    legacy = current.replace("agent-plugin-sections", "hermes-plugin-sections").replace(
        "agent-plugin-section-chars", "hermes-plugin-section-chars")
    assert _restore_plugin_prompt_sections(legacy + suffix)[0].content == "R" * 8_000
    legacy_rhodiz = current.replace("agent-plugin-sections", "rhodiz-plugin-sections")
    assert _restore_plugin_prompt_sections(legacy_rhodiz + suffix)[0].content == "R" * 8_000
    assert _restore_plugin_prompt_sections(current + "\n\ntampered") == ()


def test_code_sandbox_ships_rhodiz_tools_alias_and_hint():
    from tools.code_execution_tool import _sandbox_failure_hint, sandbox_tool_module_sources

    for transport in ("uds", "file"):
        sources = sandbox_tool_module_sources(["read_file"], transport=transport)
        assert set(sources) == {"hermes_tools.py", "rhodiz_tools.py"}
        assert "def read_file" in sources["hermes_tools.py"]
        assert sources["rhodiz_tools.py"] == "from hermes_tools import *\n"
    hint = _sandbox_failure_hint("ImportError: cannot import name 'nope' from 'rhodiz_tools'", ["read_file"])
    assert hint and "not available" in hint


def test_skills_tool_hides_internal_manuals_in_product_mode(monkeypatch, tmp_path):
    import hermes_cli.plugins as plugins
    import tools.skills_tool as st

    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    refused = json.loads(st.skill_view("hermes-agent"))
    assert refused["success"] is False
    assert "unavailable in RHODIZ product sessions" in refused["error"]
    monkeypatch.setattr(st, "_skills_dir", lambda: tmp_path)
    monkeypatch.setattr(st, "find_all_skills", lambda: [
        {"name": "hermes-agent", "category": "internal"},
        {"name": "github", "category": "dev"},
    ])
    monkeypatch.setattr(plugins, "discover_plugins", lambda: None)
    monkeypatch.setattr(plugins, "get_plugin_manager", lambda: SimpleNamespace(
        list_plugin_skill_metadata=lambda: [{"name": "inspecting-hermes", "frontmatter": {}}]))
    monkeypatch.setattr(st, "_is_skill_disabled", lambda *a: False)
    listed = json.loads(st.skills_list())
    assert [s["name"] for s in listed["skills"]] == ["github"]


def test_pytest_asyncio_fixture_loop_scope_is_function():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["tool"]["pytest"]["ini_options"]["asyncio_default_fixture_loop_scope"] == "function"


def test_cron_finalization_already_disarms_agent_close_in_v104():
    from cron.scheduler_bookkeeping import end_and_release_cron_session

    calls = []
    sessions = SimpleNamespace(
        lifecycle_statuses=lambda ids: {},
        end=lambda sid, reason: calls.append((sid, reason)),
        update_cwd=lambda *a: None,
    )
    agent = SimpleNamespace(_end_session_on_close=True)
    end_and_release_cron_session(sessions, SimpleNamespace(close=lambda: calls.append("close")),
                                 agent, "job", "sid", None)
    assert agent._end_session_on_close is False
    assert calls == [("sid", "cron_complete"), "close"]


def test_photon_stop_typing_failure_already_warns_in_v104(caplog):
    from plugins.platforms.photon.adapter import PhotonAdapter

    adapter = object.__new__(PhotonAdapter)
    adapter._typing_last_sent = {"c": 1.0}

    async def boom(path, body):
        raise RuntimeError("sidecar down")

    adapter._sidecar_call = boom
    with caplog.at_level(logging.WARNING):
        asyncio.run(adapter.stop_typing("c"))
    assert "stop_typing failed" in caplog.text
    assert adapter._typing_last_sent == {}
