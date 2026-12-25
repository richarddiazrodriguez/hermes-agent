"""Parada de typing al cierre del turno — camino sin texto (reacción sola).

Incidente 2026-11-16 12:30 CST (REACCIONES-20261116/typing-sin-liberar):
el primer turno de producción cuya respuesta completa fue una reacción
(«Jajaj» → 😂 aplicada, sin texto ni voz) dejó la presencia «escribiendo…»
de WhatsApp viva 9 min 36 s tras cerrar el turno, y ningún log del gateway
registró nada: todas las rutas de parada de typing de
``gateway/platforms/base.py`` tragaban sus excepciones en silencio, así que
una parada fallida —o vacía— no dejaba rastro.

Estos tests ejercitan el código REAL de ``BasePlatformAdapter``
(``_process_message_background`` y el embudo ``_stop_typing_with_metadata``,
por el que pasan TODAS las paradas: cierre de turno, limpieza del bucle de
refresco, interrupt de sesión, /stop):

1. Turno de SOLO reacción (el handler aplica la reacción y devuelve ""):
   la parada de typing se emite al cerrar el turno.
2. Turno con texto: la parada sigue llegando DESPUÉS de la entrega.
3. Parada que FALLA (stop_typing lanza): queda un WARNING «stop_typing
   failed» en el log — nunca silencio. **Este es el test con dientes**:
   contra el base.py desplegado el 2026-11-16 FALLA (la excepción se traga
   sin log); con el arreglo del embudo pasa.
4. Nivel unidad: ``_stop_typing_with_metadata`` propaga la excepción (la
   contención sigue siendo del llamante, como hoy) PERO la registra en
   WARNING antes de propagar. También falla sin el arreglo.
5. Caracterización WhatsApp: un adaptador con ``send_typing`` real pero
   SIN ``stop_typing`` propio (la forma exacta del adaptador WhatsApp
   desplegado: hereda el no-op de la base) — el gateway SÍ emite la llamada
   de parada al cerrar por el camino único (espía sobre el embudo); que la
   presencia caiga de verdad depende de la primitiva de la plataforma. En
   WhatsApp esa primitiva no existe y el puente no expone ruta de parada:
   su sesión de typing solo cae con /send, /send-media o su tope de 600 s
   (verificado en bridge.js desplegado, hash 75f68da5b3473631). Este test
   documenta la frontera; no la disfraza de arreglo.
"""

import asyncio
import logging
from unittest.mock import AsyncMock

import pytest

from gateway.config import Platform, PlatformConfig
from gateway.platforms.base import (
    BasePlatformAdapter,
    MessageEvent,
    MessageType,
    SendResult,
)
from gateway.session import SessionSource, build_session_key

CHAT = "chat-typing-stop"


class _StopAdapter(BasePlatformAdapter):
    """Adaptador con primitiva de parada real (clase Photon)."""

    def __init__(self):
        super().__init__(
            PlatformConfig(enabled=True, token="<redacted>"), Platform.SLACK
        )
        self.order = []
        self.stop_calls = []
        self.sent = []

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        return True

    async def disconnect(self) -> None:
        pass

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        self.sent.append(content)
        self.order.append("send")
        return SendResult(success=True, message_id="m1")

    async def get_chat_info(self, chat_id):
        return {"id": chat_id, "type": "dm"}

    async def send_typing(self, chat_id, metadata=None) -> None:
        self.order.append("typing")

    async def stop_typing(self, chat_id) -> None:
        self.stop_calls.append(chat_id)
        self.order.append("stop")


class _FailingStopAdapter(_StopAdapter):
    """La parada de plataforma falla siempre (sidecar/puente caído)."""

    async def stop_typing(self, chat_id) -> None:
        self.stop_calls.append(chat_id)
        raise RuntimeError("platform stop endpoint down")


class _NoStopAdapter(BasePlatformAdapter):
    """Clase WhatsApp: send_typing real, stop_typing heredado (no-op)."""

    def __init__(self):
        super().__init__(
            PlatformConfig(enabled=True, token="<redacted>"), Platform.SLACK
        )
        self.typing_calls = []

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        return True

    async def disconnect(self) -> None:
        pass

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        return SendResult(success=True, message_id="m1")

    async def get_chat_info(self, chat_id):
        return {"id": chat_id, "type": "dm"}

    async def send_typing(self, chat_id, metadata=None) -> None:
        self.typing_calls.append(chat_id)


def _event(chat_id=CHAT):
    return MessageEvent(
        text="Jajaj",
        message_type=MessageType.TEXT,
        source=SessionSource(
            platform=Platform.SLACK, chat_id=chat_id, chat_type="dm"
        ),
    )


def _sk(chat_id=CHAT):
    return build_session_key(
        SessionSource(platform=Platform.SLACK, chat_id=chat_id, chat_type="dm")
    )


def _wire(adapter, handler):
    """Prepara el adaptador como lo deja handle_message() antes del turno."""

    async def _fake_send_with_retry(**kwargs):
        adapter.sent.append(kwargs.get("content"))
        adapter.order.append("send")
        return SendResult(success=True, message_id="m1")

    adapter._message_handler = handler
    adapter._send_with_retry = AsyncMock(side_effect=_fake_send_with_retry)
    sk = _sk()
    adapter._active_sessions[sk] = asyncio.Event()
    return sk


@pytest.mark.asyncio
async def test_reaction_only_turn_emits_typing_stop_at_close():
    """Escenario exacto del incidente: el handler aplica la reacción como
    efecto lateral y devuelve "" — no hay texto que entregar. La parada de
    typing debe emitirse igualmente al cerrar el turno."""
    adapter = _StopAdapter()
    reactions = []

    async def handler(_event):
        reactions.append("😂")
        return ""

    sk = _wire(adapter, handler)
    await adapter._process_message_background(_event(), sk)

    assert reactions == ["😂"]
    assert adapter.sent == []  # nada entregado: no hubo /send que pare el typing
    assert adapter.stop_calls, "la parada de typing no se emitió al cerrar el turno"
    assert all(c == CHAT for c in adapter.stop_calls)


@pytest.mark.asyncio
async def test_text_turn_stop_arrives_after_delivery():
    """Con texto, la parada sigue llegando tras la entrega (sin regresión)."""
    adapter = _StopAdapter()

    async def handler(_event):
        return "hola"

    sk = _wire(adapter, handler)
    await adapter._process_message_background(_event(), sk)

    assert adapter.sent == ["hola"]
    assert adapter.stop_calls, "sin parada de typing en un turno con texto"
    first_stop = adapter.order.index("stop")
    assert adapter.order.index("send") < first_stop, (
        f"la parada llegó antes de la entrega: {adapter.order}"
    )


@pytest.mark.asyncio
async def test_failed_stop_leaves_warning_trace_reaction_only_turn(caplog):
    """DIENTES: turno de solo reacción cuya parada FALLA. Sin el arreglo,
    todas las rutas la tragan en silencio (cero WARNING); con el arreglo,
    el embudo deja un WARNING «stop_typing failed» por intento."""
    adapter = _FailingStopAdapter()

    async def handler(_event):
        return ""

    sk = _wire(adapter, handler)
    with caplog.at_level(logging.WARNING, logger="gateway.platforms.base"):
        await adapter._process_message_background(_event(), sk)

    assert adapter.stop_calls, "la parada ni siquiera se intentó"
    warnings = [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and "stop_typing failed" in r.getMessage()
    ]
    assert warnings, (
        "una parada de typing fallida quedó en silencio: ningún WARNING "
        "«stop_typing failed» en el log del gateway"
    )


@pytest.mark.asyncio
async def test_stop_chokepoint_logs_warning_and_reraises(caplog):
    """DIENTES (unidad): _stop_typing_with_metadata es el embudo de todas
    las paradas. Debe registrar el fallo en WARNING y propagar — la
    contención la decide el llamante, como hoy; el silencio, no."""
    adapter = _FailingStopAdapter()
    with caplog.at_level(logging.WARNING, logger="gateway.platforms.base"):
        with pytest.raises(RuntimeError, match="platform stop endpoint down"):
            await adapter._stop_typing_with_metadata(CHAT)
    warnings = [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and "stop_typing failed" in r.getMessage()
    ]
    assert warnings, "el embudo tragó el fallo sin dejar rastro"


@pytest.mark.asyncio
async def test_stop_is_idempotent_across_close_paths():
    """Parar dos veces no rompe nada: el cierre llama a la parada por más
    de un camino (refresh + finally) y todas son seguras."""
    adapter = _StopAdapter()
    await adapter._stop_typing_refresh(CHAT, None)
    await adapter._stop_typing_refresh(CHAT, None, stop_attempts=1)
    await adapter._stop_typing_with_metadata(CHAT)
    assert len(adapter.stop_calls) >= 3


@pytest.mark.asyncio
async def test_reaction_only_turn_whatsapp_class_emits_stop_call():
    """Caracterización (ver docstring, punto 5): con la forma del
    adaptador WhatsApp desplegado (send_typing sí, stop_typing no-op
    heredado), el cierre del turno SÍ emite la llamada de parada por el
    camino único — la emisión del gateway es por construcción; la caída de
    la presencia depende de la primitiva de la plataforma."""
    adapter = _NoStopAdapter()
    chokepoint_calls = []
    original = BasePlatformAdapter._stop_typing_with_metadata

    async def spy(self, chat_id, metadata=None):
        chokepoint_calls.append(chat_id)
        return await original(self, chat_id, metadata=metadata)

    adapter._stop_typing_with_metadata = spy.__get__(adapter, _NoStopAdapter)

    async def handler(_event):
        return ""

    sk = _wire(adapter, handler)
    await adapter._process_message_background(_event(), sk)

    assert chokepoint_calls, (
        "el cierre del turno no emitió ninguna llamada de parada por el embudo"
    )
    assert all(c == CHAT for c in chokepoint_calls)
