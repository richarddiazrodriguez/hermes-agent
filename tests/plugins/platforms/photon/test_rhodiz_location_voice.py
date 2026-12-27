"""RHODIZ Photon port: Find My locations, playable voice names, typing traces."""
from __future__ import annotations

import logging
import math
from typing import Any

import pytest

from gateway.config import PlatformConfig
from gateway.platforms.event import MessageType
from plugins.platforms.photon.adapter import (
    PhotonAdapter,
    _attachment_body,
    _format_location_content,
    _normalize_content,
)


def _adapter(monkeypatch: pytest.MonkeyPatch) -> PhotonAdapter:
    monkeypatch.setenv("PHOTON_PROJECT_ID", "test-project-id")
    monkeypatch.setenv("PHOTON_PROJECT_SECRET", "test-project-secret")
    return PhotonAdapter(PlatformConfig(enabled=True, token="", extra={}))


def test_format_location_is_model_readable() -> None:
    assert _format_location_content(
        {"latitude": 29.7, "longitude": -95.4, "accuracy": 8, "shortAddress": "Houston"}
    ) == "[Location shared] Houston (29.700000, -95.400000; accuracy ~8 m)"


@pytest.mark.parametrize("lat", [None, "x", math.inf, math.nan, 91, True])
def test_format_location_rejects_invalid_coordinates(lat: Any) -> None:
    assert "invalid coordinates" in _format_location_content({"latitude": lat, "longitude": -95.4})


def test_normalize_location_and_group() -> None:
    content = {"type": "location", "latitude": 29.7, "longitude": -95.4, "name": "Casa"}
    text, mtype, urls, types = _normalize_content(content)
    assert mtype is MessageType.LOCATION and "Casa" in text and urls == [] and types == []
    text, mtype, _, _ = _normalize_content({"type": "group", "items": [{"content": content}]})
    assert mtype is MessageType.LOCATION and "Casa" in text


def test_voice_body_always_names_normalized_m4a() -> None:
    body = _attachment_body("chat", "/tmp/reply.ogg", kind="voice", name="reply.ogg", mime_type="audio/ogg")
    assert body["name"] == "voice.m4a" and body["mimeType"] == "audio/ogg" and body["kind"] == "voice"
    plain = _attachment_body("chat", "/tmp/reply.ogg", kind="attachment", name="reply.ogg")
    assert plain["name"] == "reply.ogg"


@pytest.mark.asyncio
async def test_dispatch_findmy_location(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    captured = []

    async def fake_handle(event):
        captured.append(event)

    monkeypatch.setattr(adapter, "handle_message", fake_handle)
    await adapter._dispatch_inbound({
        "messageId": "location-1",
        "space": {"id": "+15551234567", "type": "dm", "phone": "+15551234567"},
        "sender": {"id": "+15551234567"},
        "content": {"type": "location", "latitude": 29.7, "longitude": -95.4,
                    "accuracy": 8, "shortAddress": "Houston"},
        "timestamp": "2026-09-03T20:27:30Z",
    })
    assert len(captured) == 1
    assert captured[0].message_type is MessageType.LOCATION
    assert captured[0].message_id == "location-1" and "Houston" in captured[0].text


@pytest.mark.asyncio
async def test_stop_typing_failure_is_warning(monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    adapter = _adapter(monkeypatch)

    async def boom(path, body):
        raise RuntimeError("sidecar down")

    monkeypatch.setattr(adapter, "_sidecar_call", boom)
    with caplog.at_level(logging.WARNING):
        await adapter.stop_typing("chat")
    assert any("stop_typing failed" in r.message for r in caplog.records)
