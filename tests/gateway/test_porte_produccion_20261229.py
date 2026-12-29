"""Tests nuevos del porte de parches de producción (2026-12-29).

(i) Política sin-aviso (Richard, 2026-11-13): el método que envía las
notificaciones de apagado/reinicio a sesiones activas y canales home
retorna incondicionalmente — con sesiones activas simuladas no emite
ninguna notificación ni toca los canales.

(ii) Cliente del token de control del bridge (adjudicación 3a): con el
fichero ``.bridge-control-token`` presente en el directorio de sesión,
la cabecera ``X-Hermes-Bridge-Token`` viaja en una llamada de control
del adaptador de WhatsApp; sin fichero no viaja cabecera y el lector
devuelve "".
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from gateway.run_shutdown import GatewayShutdownMixin
from plugins.platforms.whatsapp.adapter import WhatsAppAdapter


def _token_helpers():
    # Importados dentro de los tests: sobre la cadena sin el porte los
    # nombres no existen y cada test del token falla en su cuerpo (rojo
    # por test, no error de colección del fichero entero).
    from plugins.platforms.whatsapp.adapter import (
        _bridge_control_headers,
        _read_bridge_control_token,
    )

    return _read_bridge_control_token, _bridge_control_headers


# ---------------------------------------------------------------------------
# (i) Supresión sin-aviso
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_shutdown_notice_suppressed_unconditionally():
    runner = object.__new__(GatewayShutdownMixin)
    runner._restart_requested = False
    runner._restart_command_source = None
    runner._home_shutdown_notice = "always"
    runner._snapshot_running_agents = lambda: {"agent:main:whatsapp:dm:123": object()}
    source = MagicMock()
    source.platform.value = "whatsapp"
    source.chat_id = "123"
    source.thread_id = None
    source.message_id = "m1"
    runner._shutdown_notification_target = AsyncMock(
        return_value=(source, "whatsapp", "123", None, None)
    )
    runner._home_shutdown_broadcast_skip_reason = lambda: None
    runner._send_shutdown_notice = AsyncMock(return_value=True)
    runner._notify_home_channels_of_shutdown = AsyncMock()

    result = await runner._notify_active_sessions_of_shutdown()

    assert result is None
    runner._send_shutdown_notice.assert_not_called()
    runner._notify_home_channels_of_shutdown.assert_not_called()


# ---------------------------------------------------------------------------
# (ii) Cliente del token de control del bridge
# ---------------------------------------------------------------------------

class _AsyncCM:
    def __init__(self, value):
        self.value = value

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, *exc):
        return False


class _FakeResp:
    status = 200

    async def json(self):
        return {"success": True}

    async def text(self):
        return json.dumps({"success": True})


class _RecordingSession:
    def __init__(self):
        self.calls = []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append({"url": url, "json": json, "headers": headers})
        return _AsyncCM(_FakeResp())

    def get(self, url, headers=None, timeout=None):
        self.calls.append({"url": url, "headers": headers})
        return _AsyncCM(_FakeResp())


def _adapter(session_path):
    adapter = WhatsAppAdapter.__new__(WhatsAppAdapter)
    adapter._running = True
    adapter._bridge_port = 3000
    adapter._bridge_process = None
    adapter._shutting_down = False
    adapter._session_path = session_path
    adapter._http_session = _RecordingSession()
    return adapter


@pytest.mark.asyncio
async def test_bridge_control_token_header_travels_on_control_call(tmp_path):
    (tmp_path / ".bridge-control-token").write_text("tok-control-123\n", encoding="utf-8")
    adapter = _adapter(tmp_path)

    result = await adapter.edit_message("15551234567", "m1", "hola")

    assert result.success
    (call,) = adapter._http_session.calls
    assert call["url"].endswith("/edit")
    assert call["headers"]["X-Hermes-Bridge-Token"] == "tok-control-123"


@pytest.mark.asyncio
async def test_bridge_control_token_absent_no_header(tmp_path):
    adapter = _adapter(tmp_path)

    result = await adapter.edit_message("15551234567", "m1", "hola")

    assert result.success
    (call,) = adapter._http_session.calls
    assert "X-Hermes-Bridge-Token" not in (call["headers"] or {})
    _read, _headers = _token_helpers()
    assert _read(str(tmp_path)) == ""
    assert _headers(str(tmp_path)) == {}


# ---------------------------------------------------------------------------
# (iii) Photon: el fallo de stop_typing deja traza en WARNING (2026-11-16)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_photon_stop_typing_failure_logs_warning(caplog):
    import logging

    from plugins.platforms.photon.adapter import PhotonAdapter

    adapter = PhotonAdapter.__new__(PhotonAdapter)
    adapter._typing_last_sent = {}
    adapter._sidecar_call = AsyncMock(side_effect=RuntimeError("sidecar down"))

    with caplog.at_level(logging.WARNING):
        await adapter.stop_typing("space-1")

    warnings = [
        r for r in caplog.records
        if r.levelno >= logging.WARNING and "[photon] stop_typing failed" in r.getMessage()
    ]
    assert warnings, "el fallo de stop_typing de Photon quedó sin traza WARNING"


def test_bridge_control_token_reader_roundtrip(tmp_path):
    _read, _headers = _token_helpers()
    (tmp_path / ".bridge-control-token").write_text("tok-abc", encoding="utf-8")
    assert _read(str(tmp_path)) == "tok-abc"
    assert _headers(str(tmp_path)) == {
        "X-Hermes-Bridge-Token": "tok-abc"
    }
    assert _read("") == ""
