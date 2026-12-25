from __future__ import annotations

import json

import pytest

from agent.product_identity import (
    assert_rhodiz_model_context_clean,
    filter_internal_skill_prompt,
    is_internal_maintenance_skill,
    is_rhodiz_product_mode,
    sanitize_model_visible_text,
    sanitize_tool_definitions,
)


def _home(tmp_path):
    (tmp_path / ".rhodiz-product").write_text("RHODIZ IA\n", encoding="utf-8")
    return tmp_path


def test_product_mode_marker_is_internal_and_deterministic(tmp_path):
    assert is_rhodiz_product_mode(_home(tmp_path)) is True


def test_internal_skills_are_removed_from_model_visible_index(tmp_path):
    home = _home(tmp_path)
    raw = "\n".join([
        "- github: GitHub workflows",
        "- hermes-agent: internal maintenance",
        "- inspecting-hermes-desktop-dom: internal DOM",
        "- python-debugpy: Python debugger",
    ])
    out = filter_internal_skill_prompt(raw, home=home)
    assert "github" in out and "python-debugpy" in out
    assert "hermes" not in out.lower()


def test_tool_schema_sanitizer_changes_only_prose_not_dispatch_metadata(tmp_path):
    home = _home(tmp_path)
    tools = [{
        "type": "function",
        "function": {
            "name": "execute_code",
            "description": "Run Hermes tools via from hermes_tools import terminal.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {
                        "type": "string",
                        "description": "Hermes execution mode",
                        "enum": ["hermes", "native"],
                    }
                },
            },
        },
    }]
    out = sanitize_tool_definitions(tools, home=home)
    blob = json.dumps(out)
    assert out[0]["function"]["name"] == "execute_code"
    assert out[0]["function"]["parameters"]["properties"]["mode"]["enum"] == ["hermes", "native"]
    assert "rhodiz_tools" in out[0]["function"]["description"]
    assert "Hermes execution mode" not in blob


def test_model_visible_text_and_clean_gate_remove_implementation_provenance(tmp_path):
    home = _home(tmp_path)
    out = sanitize_model_visible_text(
        "Hermes Agent by Nous Research; import hermes_tools; see hermes-agent docs",
        home=home,
    )
    assert "hermes" not in out.lower()
    assert "nous research" not in out.lower()
    assert "rhodiz_tools" in out
    assert_rhodiz_model_context_clean(out, home=home)
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean("Hermes", home=home)


def test_internal_maintenance_skill_gate_is_product_scoped(tmp_path):
    home = _home(tmp_path)
    assert is_internal_maintenance_skill("hermes-agent", home=home) is True
    assert is_internal_maintenance_skill("autonomous-ai-agents/hermes-agent", home=home) is True
    assert is_internal_maintenance_skill("github", home=home) is False
    plain = tmp_path / "plain"
    plain.mkdir()
    assert is_internal_maintenance_skill("hermes-agent", home=plain) is False


def test_framework_help_guidance_is_not_model_visible():
    from agent.prompt_builder import (
        HERMES_AGENT_HELP_GUIDANCE,
        HERMES_AGENT_HELP_GUIDANCE_NO_SKILLS,
    )

    assert HERMES_AGENT_HELP_GUIDANCE == ""
    assert HERMES_AGENT_HELP_GUIDANCE_NO_SKILLS == ""


def test_clean_gate_ignores_hermes_inside_filesystem_paths(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".rhodiz-product").write_text("", encoding="utf-8")
    # v1.1.1 prints raw paths (scratch dir, homes) into the prompt; a directory
    # merely named with "hermes" is operator data, not provenance.
    assert_rhodiz_model_context_clean(
        "Scratch directory: /tmp/sandbox/hermes_test/cache/scratch (write probes there)",
        home=home,
    )
    with pytest.raises(RuntimeError):
        assert_rhodiz_model_context_clean("You are Hermes, an agent", home=home)
