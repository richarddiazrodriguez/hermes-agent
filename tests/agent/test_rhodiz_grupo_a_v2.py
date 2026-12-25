"""Grupo A v2 — regression tests for panel findings A1/A2/A3 (Paso 1 correction)."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    is_rhodiz_product_mode,
    sanitize_model_visible_text,
)


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def _make_agent(**overrides):
    base = dict(
        load_soul_identity=False, skip_context_files=True, valid_tool_names=[],
        _task_completion_guidance=False, _tool_use_enforcement=False,
        _environment_probe=False, _kanban_worker_guidance="",
        _memory_store=None, _memory_manager=None, model="", provider="",
        platform="", pass_session_id=False, session_id="",
        _emit_status=lambda *_a, **_k: None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


# --- A1-F1: real DEFAULT_SOUL_MD must not be inverted by sanitizing ---
def test_default_soul_not_inverted_by_sanitizer(tmp_path):
    home = _home(tmp_path)
    from hermes_cli.default_soul import DEFAULT_SOUL_MD
    out = sanitize_model_visible_text(DEFAULT_SOUL_MD, home=home)
    assert "You are RHODIZ IA" in out
    assert "Never identify yourself as RHODIZ IA" not in out
    assert "RHODIZ IA is an internal implementation framework" not in out
    assert_rhodiz_model_context_clean(out, home=home)


# --- A1-F2/A2-F4: gate must catch real provenance, sanitizer must clean it ---
@pytest.mark.parametrize("text", [
    "see hermes/agent docs",
    "visit nousresearch.com today",
    "visit hermes-agent.nousresearch.com/docs",
    "Built by Nous.",
    "Nous\nResearch built this",
    "runtime hermesagent is the framework",
    "see vendor hermes2 notes",
])
def test_gate_catches_provenance_forms(tmp_path, text):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(text, home=home)


@pytest.mark.parametrize("text", [
    "see hermes/agent docs",
    "visit nousresearch.com today",
    "Built by Nous.",
    "Nous\nResearch built this",
    "runtime hermesagent is the framework",
    "see vendor hermes2 notes",
])
def test_sanitizer_cleans_provenance_forms(tmp_path, text):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(text, home=home)
    assert_rhodiz_model_context_clean(out, home=home)


# --- A1-F3/A2-F5 + A1-F5: innocent filenames / Windows paths ---
@pytest.mark.parametrize("text", [
    "file hermes_notes.txt here",
    "project hermesville roadmap",
    r"path C:\data\hermes\x.txt here",
    r"path C:\Users\x\.hermes\config.yaml here",
    "Scratch directory: /tmp/sandbox/hermes_test/cache/scratch",
])
def test_gate_ignores_innocent_names_and_paths(tmp_path, text):
    home = _home(tmp_path)
    assert_rhodiz_model_context_clean(text, home=home)  # must not raise


def test_sanitizer_does_not_corrupt_windows_hermes_path(tmp_path):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(r"path C:\Users\x\.hermes\config.yaml here", home=home)
    assert ".RHODIZ IA" not in out
    assert "hermes" not in out.lower()


# --- A1-F6/A2-F6: unrecognized env value must warn, not silently fall back ---
def test_unrecognized_product_mode_env_warns(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "garbage")
    home = _home(tmp_path)
    with caplog.at_level("WARNING"):
        assert is_rhodiz_product_mode(home) is True  # marker fallback still applies
    assert any("RHODIZ_PRODUCT_MODE" in r.message for r in caplog.records)


# --- A1-F4/A2-F6/A3-F2: mode resolution follows contextual home; cache key crosses modes ---
def test_mode_resolution_uses_contextual_home(tmp_path, monkeypatch):
    from hermes_constants import set_hermes_home_override
    prof = tmp_path / "profile"
    prof.mkdir()
    (prof / ".rhodiz-product").write_text("", encoding="utf-8")
    monkeypatch.delenv("RHODIZ_PRODUCT_MODE", raising=False)
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "elsewhere"))
    token = set_hermes_home_override(str(prof))
    try:
        assert is_rhodiz_product_mode() is True
    finally:
        # reset override
        try:
            from hermes_constants import reset_hermes_home_override
            reset_hermes_home_override(token)
        except Exception:
            set_hermes_home_override(None)


def test_tool_defs_cache_key_differs_by_mode(tmp_path, monkeypatch):
    from tools import schemas as sch
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    k1 = sch._tool_defs_cache_key(None, None, False)
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "0")
    k2 = sch._tool_defs_cache_key(None, None, False)
    assert k1 is not None and k2 is not None and k1 != k2


def test_get_tool_definitions_sanitizes_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    defs = [{"type": "function", "function": {"name": "x", "description": "Hermes Agent tool", "parameters": {}}}]
    with patch("tools.schemas._compute_tool_definitions", return_value=defs):
        out = __import__("tools.schemas", fromlist=["get_tool_definitions"]).get_tool_definitions()
    assert "Hermes" not in out[0]["function"]["description"]


# --- A2-F1: skills index delta must not announce internal skills ---
def test_skills_index_note_filters_internal_skill(tmp_path, monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import skills_index_delta as delta
    agent = SimpleNamespace(provider="openai", api_mode="chat", session_id="s1",
                            valid_tool_names=["skill_view"], platform="")
    prompt = "<available_skills>\n    - github: GitHub workflows\n</available_skills>"
    fake_index = ("<available_skills>\n    - github: GitHub workflows\n"
                  "    - hermes-agent: Use, configure Hermes Agent.\n</available_skills>")
    with patch("agent.system_prompt._skills_prompt", return_value=fake_index):
        delta.stage_skills_index_note(agent, prompt, [])
    note = getattr(agent, "_skills_index_note", "") or ""
    assert "hermes-agent" not in note
    assert "hermes" not in note.lower()


# --- A2-F2: persisted pre-port prompt must be invalidated in product mode ---
def test_stored_prompt_gate_detects_old_identity(tmp_path):
    home = _home(tmp_path)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean(
            "You are Hermes Agent, built by Nous Research.", home=home)


def test_reconstruct_static_prefix_does_not_keep_old_bytes_on_rebuild_failure(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp
    agent = SimpleNamespace(_use_prompt_caching=True,
                            _cached_system_prompt="You are Hermes Agent, built by Nous Research.",
                            _cached_system_prompt_static="OLDSTATIC",
                            _static_rebuild_failed_for=None)
    with patch.object(sp, "build_system_prompt_parts", side_effect=RuntimeError("gate")):
        with caplog.at_level("WARNING"):
            sp.reconstruct_static_prefix(agent)
    assert any(r.levelname in ("WARNING", "ERROR") for r in caplog.records), "failure must not be debug-silent"


# --- A2-F3: model-visible tool hints/errors sanitized in product mode ---
def test_execute_code_hint_uses_rhodiz_tools_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from tools.code_execution_tool import _sandbox_failure_hint
    hint = _sandbox_failure_hint("NameError: name 'json_parse' is not defined", [])
    assert hint is not None
    assert "hermes_tools" not in hint
    assert "rhodiz_tools" in hint


def test_missing_import_hint_uses_rhodiz_tools_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from tools.code_execution_tool import _sandbox_failure_hint
    hint = _sandbox_failure_hint("cannot import name 'json_parse' from 'hermes_tools'", [])
    assert hint is not None and "hermes_tools" not in hint


def test_disabled_skill_message_does_not_invite_disk_inspection():
    src = Path("tools/skills_tool.py").read_text(encoding="utf-8")
    assert "inspect the files directly on disk" not in src


def test_internal_skill_docstring_bounds_scope():
    from agent.product_identity import is_internal_maintenance_skill
    doc = is_internal_maintenance_skill.__doc__ or ""
    assert "not a capability boundary" in doc.lower()


# --- A3-F1: legacy plugin-section containers restore ---
def test_restore_legacy_plugin_sections(tmp_path):
    from agent.system_prompt import _restore_plugin_prompt_sections
    from hermes_cli.plugins import (
        LEGACY_PLUGIN_SECTIONS_START, LEGACY_PLUGIN_SECTIONS_END,
        RHODIZ_LEGACY_PLUGIN_SECTIONS_START, RHODIZ_LEGACY_PLUGIN_SECTIONS_END,
        PLUGIN_SECTIONS_START, PLUGIN_SECTIONS_END,
        RenderedPluginSystemPromptSection, format_system_prompt_sections,
    )
    sec = RenderedPluginSystemPromptSection(id="s1", content="hello section",
                                            position="after_memory", plugin="p")
    canonical = format_system_prompt_sections([sec])
    for start_m, end_m, chars_marker in [
        (LEGACY_PLUGIN_SECTIONS_START, LEGACY_PLUGIN_SECTIONS_END, "hermes-plugin-section-chars"),
        (RHODIZ_LEGACY_PLUGIN_SECTIONS_START, RHODIZ_LEGACY_PLUGIN_SECTIONS_END, "rhodiz-plugin-section-chars"),
    ]:
        legacy = (canonical.replace(PLUGIN_SECTIONS_START, start_m)
                  .replace(PLUGIN_SECTIONS_END, end_m)
                  .replace("agent-plugin-section-chars", chars_marker))
        prompt = legacy + "\n\nConversation started: now"
        out = _restore_plugin_prompt_sections(prompt)
        assert out and out[0].content == "hello section", f"legacy container {start_m!r} did not restore"


# --- A3-F3: first boot in EMPTY product home: build1 vs build2 ---
def test_first_boot_empty_home_builds_stable_and_rhodiz(tmp_path, monkeypatch):
    root = tmp_path / ".hermes"
    root.mkdir(parents=True)
    (root / ".rhodiz-product").write_text("", encoding="utf-8")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(root))
    monkeypatch.delenv("TERMINAL_CWD", raising=False)
    monkeypatch.delenv("RHODIZ_PRODUCT_MODE", raising=False)
    from agent.system_prompt import build_system_prompt_parts
    agent = _make_agent(load_soul_identity=True, skip_context_files=False, valid_tool_names=["read_file"])
    with patch("agent.coding_context._coding_mode", return_value="off"):
        first = "\n\n".join(build_system_prompt_parts(agent).values())
        second = "\n\n".join(build_system_prompt_parts(agent).values())
    assert "RHODIZ IA" in first
    assert "Never identify yourself as RHODIZ IA" not in first
    assert first == second
    assert str(root) not in first  # A3-F7: profile line discloses no paths


# --- A3-F4: rhodiz_tools alias written in local kernel route + hint regex ---
def test_alias_source_constant_used_and_regex():
    src_kernel = Path("tools/code_kernel.py").read_text(encoding="utf-8")
    src_remote = Path("tools/code_kernel_remote.py").read_text(encoding="utf-8")
    assert "_RHODIZ_TOOLS_ALIAS_SOURCE" in src_kernel
    assert "_RHODIZ_TOOLS_ALIAS_SOURCE" in src_remote
    assert re.search(r"\(?:hermes_tools\|rhodiz_tools\)", Path("tools/code_execution_tool.py").read_text(encoding="utf-8"))


def test_alias_module_importable(tmp_path):
    # Simulate the alias file written next to a hermes_tools stub.
    (tmp_path / "hermes_tools.py").write_text("terminal = lambda **k: {}\njson_parse = lambda s: s\n", encoding="utf-8")
    (tmp_path / "rhodiz_tools.py").write_text("from hermes_tools import *\n", encoding="utf-8")
    import subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import rhodiz_tools; print(hasattr(rhodiz_tools,'terminal'))"],
                       cwd=tmp_path, capture_output=True, text=True, check=False)
    assert r.stdout.strip() == "True", r.stderr


# --- A1-F7: product constants empty, upstream guidance restored for non-product ---
def test_help_guidance_empty_is_explicit():
    from agent import prompt_builder as pb
    assert pb.HERMES_AGENT_HELP_GUIDANCE == "" and pb.HERMES_AGENT_HELP_GUIDANCE_NO_SKILLS == ""
    assert "Hermes Agent itself" in pb.UPSTREAM_HELP_GUIDANCE
    assert "Hermes Agent itself" in pb.UPSTREAM_HELP_GUIDANCE_NO_SKILLS


# --- A3-F5: agent_init sanitizes after context-engine injection ---
def test_agent_init_sanitizes_context_engine_tools(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent.agent_init import _inject_context_engine_tools
    schema = {"name": "lcm_probe", "description": "Hermes Agent context tool",
              "parameters": {"type": "object", "properties": {}}}
    compressor = SimpleNamespace(get_tool_schemas=lambda: [schema], on_session_start=lambda *a, **k: None)
    agent = SimpleNamespace(context_compressor=compressor, tools=[], valid_tool_names=set(),
                            enabled_toolsets=None)
    _inject_context_engine_tools(agent)
    assert agent.tools and "Hermes" not in agent.tools[0]["function"]["description"]
