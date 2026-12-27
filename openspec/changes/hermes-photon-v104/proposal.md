# Hermes + Photon v1.0.4 migration

## Why
Production runs Hermes 0.21.0 with a RHODIZ layer (21 commits, 48 files, plus uncommitted work in the 2026-12-15 live capture). The v1.0.4 candidate at 4d51f72717b225545cd0b930dd1981ae54fe9c0d (base 3158e0779add50282a6fa69e16e4eb2a26a9a623) ports only product identity and Photon Find My/voice names in 13 files. That is not the whole layer.

## What changes
- Port, or adjudicate by name with evidence, every non-WhatsApp RHODIZ layer piece: identity boundary (SOUL, prompt builder, default soul, plugin prompt sections, model tools, skills/code/send-message tools), gateway owned-turn and voice transport pieces that Photon/Hermes need, streaming TTS reaping, slash voice alias, cron scheduler uncommitted piece, Photon adapter/sidecar (spectrum-ts 12.18.0, @photon-ai/advanced-imessage 2.5.0), and their tests.
- External RHODIZ plugins in the capture (rhodiz-core, rhodiz-identity, rhodiz-memoryos, rhodiz-security, rhodiz-stt, rhodiz-tts) and systemd units are deployment inputs, not silently vendored into this repo; compatibility must be named, not assumed.
- WhatsApp-specific files are out of this front by owner order (separate front); shared gateway pieces needed by Hermes/Photon are in, WhatsApp adapter/bridge are not.

## Acceptance criteria
1. Every capture layer file is ported or adjudicated by name (upstream-superseded / WhatsApp front / deployment input) with evidence.
2. Front tests pass twice with full durable output, zero failures and zero warnings in scope.
3. Diff coverage >=95% lines / >=90% branches, remainder adjudicated by name; relevant mutations killed.
4. Secret scan of diff/candidate: zero values. No RHODIZ layer to the public fork. Preservation only to a verified private repo with Actions off.
5. No production, CI, merge or deployment in this front. Independent test-automator and four-auditor panel remain mandatory; nothing is certified by the author.

## Risks
Upstream v1.0.4 refactors (tool snapshot, prompt assembly) make textual cherry-picks unsafe; voice/gateway pieces interact with the separate WhatsApp front; external plugins may depend on gateway hooks that must exist exactly.
