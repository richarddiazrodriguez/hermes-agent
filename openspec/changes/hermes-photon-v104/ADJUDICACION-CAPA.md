# Layer adjudication, 2026-12-16 (author pass, not certification)

Capture: 21 commits / 48 files (capa21) + uncommitted work (10 modified, untracked tests) + external plugins + systemd. Candidate 4d51f727 ports 13 files.

## Ported in candidate (adapted, not textual)
agent/agent_init.py, agent/product_identity.py (new), agent/system_prompt.py, agent/tool_snapshot.py (v1.0.4 home of the old model_tools.py sanitize), plugins/platforms/photon/adapter.py, sidecar findmy-location.mjs/index.mjs/package.json/package-lock.json/test, sidecar_paths.py, tests/agent/test_rhodiz_product_identity.py, tests/plugins/platforms/photon/test_rhodiz_location_voice.py.

## Missing, in scope, NOT ported yet (exact)
- Identity: SOUL.md, agent/prompt_builder.py (137-line patch), hermes_cli/default_soul.py, hermes_cli/plugins.py hooks/constants (now split: constants in hermes_cli/plugins_dispatch.py, MAX 4000 vs RHODIZ 8000, section markers still hermes-*; gateway_turn_handler hook absent), tools/code_execution_tool.py, tools/code_kernel.py, tools/code_kernel_remote.py, tools/send_message_tool.py, tools/skills_tool.py, pyproject.toml asyncio fixture loop scope.
- Gateway/voice shared: gateway/run.py (264 + 88 wip lines: owned turns, voice output, native delivery log), gateway/platforms/base.py (47 + 271 wip), gateway/platforms/helpers.py (62 wip), gateway/slash_commands.py, gateway/streaming_tts_consumer.py, cron/scheduler.py (wip), Photon adapter wip hunk (17 lines).
- Tests for the above: test_gateway_turn_handler, test_photon_location (candidate has a different location/voice test), prompt_builder, phantom_tool_references, conftest, platform_commands, wire_voice_media, startup_connect_parallel, streaming_tts x2, tts_media_routing, voice_command, hermes_cli config/plugin_prompt_sections, photon outbound_media/spectrum_patch deltas, send_message_target_parse, skills_tool, cron scheduler, untracked burst_identity/typing_stop tests.

## Out of this front by owner order
WhatsApp adapter/bridge/common and their tests (separate front). Shared gateway pieces above must be coordinated with that front, not duplicated.

## Deployment inputs, not vendored
External plugins rhodiz-core, rhodiz-identity, rhodiz-memoryos, rhodiz-security, rhodiz-stt, rhodiz-tts (+ rollback copy) and systemd hermes-gateway units. Their hook contracts (especially gateway_turn_handler) do not exist in the candidate yet, so compatibility is currently BROKEN/UNPROVEN, not assumed.

## Verdict
Candidate is NOT complete and NOT ready as a closed candidate for an independent automator. Porting the missing gateway/identity pieces textually is unsafe: v1.0.4 moved plugin constants, tool snapshot and prompt assembly, and product mode is detected from the deployed SOUL. Each piece needs red tests first in VM105.
