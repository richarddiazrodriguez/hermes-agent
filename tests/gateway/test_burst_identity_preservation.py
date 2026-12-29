"""Preservación de identidad en la fusión de ráfagas de texto.

Incidente 2026-11-19 (diagnóstico en
``~/workspace/hermes-v0225/work/reaccion-tercero/DIAGNOSTICO.md``): dos
ráfagas de 3 mensajes rápidos del dueño — una por WhatsApp (11:47 CST)
y otra por iMessage/Photon (11:53 CST) — colapsaron a 2 turnos cada
una. El tercer mensaje nunca existió como turno: la capa de plataforma
fusiona los textos de una ráfaga en un solo evento concatenando con
"\\n" y descartaba su ``message_id`` EN SILENCIO (sin una sola línea de
log), así que no pudo recibir reacción, ni cita, ni respuesta propia,
y en la memoria del núcleo quedó como la segunda línea del mensaje 2.

Tres sitios de fusión comparten el patrón:

1. El debounce propio del adaptador de WhatsApp
   (``WhatsAppAdapter._enqueue_text_event`` / ``_flush_text_batch``).
2. El debounce de texto con la sesión ocupada de la base compartida
   (``BasePlatformAdapter._queue_text_debounce``), que vuelca al slot
   pendiente vía ``merge_pending_message_event(..., merge_text=True)``
   — la vía que fusionó en iMessage, cuyo adaptador no agrupa.
3. El agregador compartido ``TextBatchAggregator``
   (``gateway/platforms/helpers.py``), usado por otros adaptadores.

Contrato tras el parche (hermes-gateway-rafaga-identidad-20261119,
portado B-2 P-10): el evento superviviente conserva en
``merged_message_ids`` TODOS los ids de la ráfaga en orden de llegada;
su ``message_id`` (el ancla de cita/reacción) es el ÚLTIMO mensaje de
la ráfaga en TODOS los sitios de fusión de texto; y cada fusión deja
una línea de log INFO con los ids. Sin fusión, ``merged_message_ids``
queda vacío y el comportamiento es el de siempre.

Estos tests ejercitan el código REAL de los tres sitios. Contra el
árbol sin el parche FALLAN: el campo no existe, el ancla de WhatsApp y
del agregador se queda en el primer mensaje, y no hay log de fusión.

ADAPTACIÓN A LA CADENA (porte 2026-12-29, asentada por el autor):
la cadena ea820aae eliminó ``TextBatchAggregator`` de helpers.py y el
batcher propio del adaptador de WhatsApp; ambos viven hoy en el
mecanismo compartido ``BasePlatformAdapter._enqueue_text_event`` (con
la sub-clave por remitente de ``_text_batch_key``/``text_batch_slot``,
sucesora de la sub-clave (plataforma, remitente) del agregador). Los
tests del sitio 3 ejercitan ese sucesor a través de un adaptador base
con handler capturado, sin cambiar la sustancia de las aserciones; la
línea de log del sitio unificado es
``burst merge (text batch): key %r fused ids %s; anchor %r`` y la clave
nombrada es la clave efectiva de la cadena (sesión + sufijo de
remitente), no la sub-clave ``\\x1f`` del agregador retirado.
"""

import asyncio
import logging
from typing import Any, Dict

from gateway.config import Platform, PlatformConfig
from gateway.platforms.base import (
    BasePlatformAdapter,
    MessageEvent,
    MessageType,
    SendResult,
    merge_pending_message_event,
)
from gateway.session import SessionSource

CHAT = "226228913090700@lid"
ID1 = "false_226228913090700@lid_3A000000000000000001"
ID2 = "false_226228913090700@lid_3A000000000000000002"
ID3 = "false_226228913090700@lid_3A000000000000000003"


def _source(platform: Platform = Platform.WHATSAPP) -> SessionSource:
    return SessionSource(
        platform=platform,
        chat_id=CHAT,
        chat_type="dm",
        user_id="owner-1",
        user_name="Richard",
    )


def _event(text: str, message_id: str, platform: Platform = Platform.WHATSAPP) -> MessageEvent:
    return MessageEvent(
        text=text,
        message_type=MessageType.TEXT,
        source=_source(platform),
        user_id="owner-1",
        user_name="Richard",
        message_id=message_id,
    )


class _BaseAdapter(BasePlatformAdapter):
    """Adaptador concreto mínimo para ejercitar la base compartida."""

    def __init__(self, platform: Platform = Platform.WHATSAPP):
        super().__init__(PlatformConfig(enabled=True, token="test-token"), platform)
        self._busy_text_debounce_seconds = 0.05
        self._busy_text_hard_cap_seconds = 1.0

    async def connect(self, *, is_reconnect: bool = False) -> bool:
        return True

    async def disconnect(self) -> None:
        pass

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        return SendResult(success=True)

    async def get_chat_info(self, chat_id: str) -> dict[str, Any]:
        return {}


# ---------------------------------------------------------------------------
# 1. Adaptador de WhatsApp: debounce propio.
# ---------------------------------------------------------------------------

def _whatsapp_adapter():
    from plugins.platforms.whatsapp.adapter import WhatsAppAdapter

    adapter = WhatsAppAdapter.__new__(WhatsAppAdapter)
    adapter.platform = Platform.WHATSAPP
    adapter.config = PlatformConfig(enabled=True, token="test-token")
    adapter._pending_text_batches = {}
    adapter._pending_text_batch_tasks = {}
    adapter._text_batch_delay_seconds = 0.05
    adapter._text_batch_split_delay_seconds = 0.05
    return adapter


def test_whatsapp_batcher_preserva_los_tres_ids_y_ancla_al_ultimo(caplog):
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture

    async def _burst():
        adapter._enqueue_text_event(_event("Ok gracias", ID1))
        adapter._enqueue_text_event(_event("Eres un pro", ID2))
        adapter._enqueue_text_event(_event("Lo mejor de lo mejor", ID3))
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_burst())

    assert len(dispatched) == 1
    fused = dispatched[0]
    assert fused.text == "Ok gracias\nEres un pro\nLo mejor de lo mejor"
    assert fused.merged_message_ids == [ID1, ID2, ID3]
    assert fused.message_id == ID3
    assert "burst merge" in caplog.text
    for mid in (ID1, ID2, ID3):
        assert mid in caplog.text


def test_whatsapp_batcher_reply_to_sigue_al_ancla():
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture
    primero = _event("Ok gracias", ID1)
    primero.reply_to_message_id = "quoted-0"

    async def _burst():
        adapter._enqueue_text_event(primero)
        adapter._enqueue_text_event(_event("Eres un pro", ID2))
        adapter._enqueue_text_event(_event("Lo mejor de lo mejor", ID3))
        await asyncio.sleep(0.3)

    asyncio.run(_burst())
    assert len(dispatched) == 1
    # Coherencia reply_to (panel P-10): en un texto fusionado el
    # destino de respuesta sigue al ancla, la misma regla que el
    # debounce de ocupado de la base; no se queda en el primer mensaje.
    assert dispatched[0].reply_to_message_id == ID3


def test_whatsapp_batcher_mensaje_unico_queda_intacto():
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture

    async def _single():
        adapter._enqueue_text_event(_event("Hola", ID1))
        await asyncio.sleep(0.3)

    asyncio.run(_single())
    assert len(dispatched) == 1
    assert dispatched[0].text == "Hola"
    assert dispatched[0].merged_message_ids == []
    assert dispatched[0].message_id == ID1


# ---------------------------------------------------------------------------
# 2. Base compartida: debounce de ocupado + fusión en el slot pendiente.
# ---------------------------------------------------------------------------

def test_busy_debounce_preserva_los_tres_ids_y_ancla_al_ultimo(caplog):
    # La vía base es agnóstica de plataforma: es la que fusionó en
    # iMessage porque el adaptador de Photon no agrupa por su cuenta.
    # Se ejercita con un miembro del enum sin agrupador propio.
    adapter = _BaseAdapter(Platform.SLACK)
    session_key = "imessage:owner"

    async def _burst():
        await adapter._queue_text_debounce(
            session_key, _event("Como vas?", ID1, Platform.SLACK)
        )
        await adapter._queue_text_debounce(
            session_key, _event("Todo bien??", ID2, Platform.SLACK)
        )
        await adapter._queue_text_debounce(
            session_key, _event("Hey bro?", ID3, Platform.SLACK)
        )
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_burst())

    fused = adapter._pending_messages[session_key]
    assert fused.text == "Como vas?\nTodo bien??\nHey bro?"
    assert fused.merged_message_ids == [ID1, ID2, ID3]
    assert fused.message_id == ID3
    assert fused.reply_to_message_id == ID3
    assert "burst merge" in caplog.text
    for mid in (ID1, ID2, ID3):
        assert mid in caplog.text


def test_busy_debounce_log_nombra_el_ancla_adoptada_no_la_cruda(caplog):
    # El log del debounce se emite DESPUÉS de mover el ancla y nombra
    # la del superviviente: con un entrante exótico la traza no puede
    # atribuir un ancla que el superviviente no adoptó.
    adapter = _BaseAdapter(Platform.SLACK)
    session_key = "imessage:owner"

    async def _burst():
        await adapter._queue_text_debounce(
            session_key, _event("Como vas?", ID1, Platform.SLACK)
        )
        await adapter._queue_text_debounce(
            session_key, _event("Segundo", True, Platform.SLACK)
        )
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_burst())

    fused = adapter._pending_messages[session_key]
    assert fused.message_id == ID1
    assert fused.merged_message_ids == [ID1]
    assert f"anchor {ID1!r}" in caplog.text
    assert "anchor True" not in caplog.text


def _event_de(user: str, chat: str, message_id: str, text: str,
              platform: Platform = Platform.SLACK) -> MessageEvent:
    return MessageEvent(
        text=text,
        message_type=MessageType.TEXT,
        source=SessionSource(
            platform=platform, chat_id=chat, chat_type="group",
            user_id=user, user_name=user,
        ),
        user_id=user,
        user_name=user,
        message_id=message_id,
    )


def test_can_merge_solo_acepta_el_mismo_remitente():
    # La guardia de identidad de la vía base: la fusión de ocupado
    # solo combina eventos del MISMO (plataforma, remitente).
    adapter = _BaseAdapter(Platform.SLACK)
    a1 = _event_de("user-a", "chat-1", "A1", "hola")
    a2 = _event_de("user-a", "chat-1", "A2", "sigo yo")
    b1 = _event_de("user-b", "chat-1", "B1", "soy otro")
    assert adapter._can_merge_text_debounce_events(a1, a2) is True
    assert adapter._can_merge_text_debounce_events(a1, b1) is False


def test_busy_debounce_dos_remitentes_no_se_fusionan():
    # Dos remitentes en la misma sesión compartida: la ráfaga de A se
    # vuelca sola y la de B NO entra en su lista (la guardia actúa en
    # la fusión y en el volcado al slot pendiente).
    adapter = _BaseAdapter(Platform.SLACK)
    session_key = "grupo:chat-1"

    async def _run():
        await adapter._queue_text_debounce(session_key, _event_de("user-a", "chat-1", "A1", "uno de A"))
        await adapter._queue_text_debounce(session_key, _event_de("user-a", "chat-1", "A2", "dos de A"))
        await asyncio.sleep(0.3)
        await adapter._queue_text_debounce(session_key, _event_de("user-b", "chat-1", "B1", "uno de B"))
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    fused = adapter._pending_messages[session_key]
    assert fused.merged_message_ids == ["A1", "A2"]
    assert fused.message_id == "A2"
    # B no se perdió ni se mezcló: sigue en su propio buffer de
    # debounce, sin ningún id de A.
    state = adapter._text_debounce_store().get(session_key)
    assert state is not None
    assert state.event.message_id == "B1"
    assert not getattr(state.event, "merged_message_ids", [])


def test_busy_debounce_rafaga_de_30_preserva_los_30_ids():
    # Acumulación al límite práctico de la ventana: 30 textos del
    # mismo remitente dentro de la ventana de debounce forman UN
    # turno con los 30 ids en orden (la cota de acumulación de esta
    # vía es temporal: debounce + hard cap, no un descarte de ids).
    adapter = _BaseAdapter(Platform.SLACK)
    session_key = "imessage:owner"
    ids = [f"false_chat_3A{i:028d}" for i in range(1, 31)]

    async def _burst():
        for i, mid in enumerate(ids):
            await adapter._queue_text_debounce(
                session_key, _event(f"mensaje {i + 1}", mid, Platform.SLACK)
            )
        await asyncio.sleep(0.3)

    asyncio.run(_burst())
    fused = adapter._pending_messages[session_key]
    assert fused.merged_message_ids == ids
    assert fused.message_id == ids[-1]


def test_whatsapp_batcher_dos_chats_no_se_fusionan():
    # La clave del agrupador de WhatsApp es la clave de sesión
    # (build_session_key): dos chats distintos nunca comparten lote.
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture
    otro = MessageEvent(
        text="Otro chat",
        message_type=MessageType.TEXT,
        source=SessionSource(
            platform=Platform.WHATSAPP, chat_id="999999999@lid",
            chat_type="dm", user_id="owner-1", user_name="Richard",
        ),
        user_id="owner-1",
        user_name="Richard",
        message_id="false_999999999@lid_3A000000000000000009",
    )

    async def _run():
        adapter._enqueue_text_event(_event("Hola", ID1))
        adapter._enqueue_text_event(otro)
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    assert len(dispatched) == 2
    por_id = {e.message_id: e for e in dispatched}
    assert por_id[ID1].merged_message_ids == []
    assert por_id["false_999999999@lid_3A000000000000000009"].merged_message_ids == []


def test_merge_pending_message_event_preserva_ids_y_unifica_ancla(caplog):
    pending: dict[str, MessageEvent] = {}
    first = _event("Primero", ID1)
    pending["s"] = first
    second = _event("Segundo", ID2)
    second.merged_message_ids = [ID2, ID3]
    second.message_id = ID3

    with caplog.at_level(logging.INFO):
        merge_pending_message_event(pending, "s", second, merge_text=True)

    fused = pending["s"]
    assert fused.text == "Primero\nSegundo"
    assert fused.merged_message_ids == [ID1, ID2, ID3]
    assert fused.message_id == ID3
    assert "burst merge" in caplog.text


def test_merge_pending_anexa_el_ancla_entrante_si_su_lista_la_omite():
    # Un productor inconsistente entrega un evento fusionado cuya
    # lista omite su propio ancla: el registro la cierra al final
    # (es su último mensaje), no la pierde.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Primero", ID1)
    second = _event("Segundo", ID3)
    second.merged_message_ids = [ID2]

    merge_pending_message_event(pending, "s", second, merge_text=True)

    assert pending["s"].merged_message_ids == [ID1, ID2, ID3]
    assert pending["s"].message_id == ID3


def _photo_event(text: str, message_id: str, media: str) -> MessageEvent:
    return MessageEvent(
        text=text,
        message_type=MessageType.PHOTO,
        source=_source(),
        user_id="owner-1",
        user_name="Richard",
        message_id=message_id,
        media_urls=[media],
        media_types=["image/jpeg"],
    )


def test_merge_pending_album_de_fotos_registra_ids_y_conserva_el_ancla(caplog):
    # Rama foto+foto del slot pendiente: los ids se registran igual
    # que en texto; el ancla NO se mueve (excepción deliberada de los
    # álbumes con media, declarada en el comentario del campo).
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _photo_event("Primera", ID1, "a.jpg")

    with caplog.at_level(logging.INFO):
        merge_pending_message_event(pending, "s", _photo_event("Segunda", ID2, "b.jpg"))

    fused = pending["s"]
    assert fused.media_urls == ["a.jpg", "b.jpg"]
    assert fused.merged_message_ids == [ID1, ID2]
    assert fused.message_id == ID1
    assert "burst merge (pending slot)" in caplog.text


def test_merge_pending_rama_con_media_registra_ids_y_conserva_el_ancla(caplog):
    # Rama «hay media» (texto existente + foto entrante): también
    # registra los ids y conserva el ancla. Su línea de log es una
    # línea DISTINTA de la del álbum y de la de texto: su %r (ancla
    # y sesión) se fija aquí con un ancla con salto de línea.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Mira esto", "M\nFALSA")

    with caplog.at_level(logging.INFO):
        merge_pending_message_event(pending, "s", _photo_event("", ID2, "b.jpg"))

    fused = pending["s"]
    assert fused.message_type == MessageType.PHOTO
    assert fused.media_urls == ["b.jpg"]
    assert fused.merged_message_ids == ["M\nFALSA", ID2]
    assert fused.message_id == "M\nFALSA"
    assert "anchor 'M\\nFALSA'" in caplog.text
    assert "session 's'" in caplog.text
    assert not any(
        linea.startswith("FALSA") for linea in caplog.text.splitlines()
    )


def test_merge_pending_log_escapa_el_ancla_con_repr(caplog):
    # Las líneas nuevas imprimen clave y ancla con %r (lente de
    # seguridad): un id con salto de línea NO puede falsificar una
    # línea de log nueva — queda escapado dentro de la línea de la
    # fusión. Con %s este test falla: el ancla se partiría en dos
    # líneas y la forma escapada no aparecería.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Primero", ID1)
    entrante = _event("Segundo", "X\nLINEA-FALSA")

    with caplog.at_level(logging.INFO):
        merge_pending_message_event(pending, "s", entrante, merge_text=True)

    assert "anchor 'X\\nLINEA-FALSA'" in caplog.text
    # La sesión también va con %r: su forma citada ('s') solo aparece
    # con repr; con %s saldría sin comillas.
    assert "session 's'" in caplog.text
    assert not any(
        linea.startswith("LINEA-FALSA") for linea in caplog.text.splitlines()
    )


def test_merge_pending_lista_entrante_con_el_id_propio_no_lo_duplica():
    # La lista entrante ya contiene el id propio del superviviente:
    # el registro con conjunto no lo duplica ni lo mueve.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Segundo", ID2)
    entrante = _event("Tercero", ID3)
    entrante.merged_message_ids = [ID2, ID3]

    merge_pending_message_event(pending, "s", entrante, merge_text=True)

    assert pending["s"].merged_message_ids == [ID2, ID3]
    assert pending["s"].message_id == ID3


def test_merge_pending_album_log_escapa_el_ancla_con_repr(caplog):
    # La rama foto+foto imprime la MISMA línea con %r: su ancla
    # tampoco puede falsificar líneas (mutante por sitio cazado).
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _photo_event("Primera", "P\nFALSA", "a.jpg")

    with caplog.at_level(logging.INFO):
        merge_pending_message_event(pending, "s", _photo_event("Segunda", ID2, "b.jpg"))

    assert "anchor 'P\\nFALSA'" in caplog.text
    assert "session 's'" in caplog.text
    assert not any(
        linea.startswith("FALSA") for linea in caplog.text.splitlines()
    )


def test_whatsapp_batcher_log_escapa_el_ancla_con_repr(caplog):
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture

    async def _run():
        adapter._enqueue_text_event(_event("Uno", ID1))
        adapter._enqueue_text_event(_event("Dos", "W\nFALSA"))
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_run())
    assert len(dispatched) == 1
    assert "anchor 'W\\nFALSA'" in caplog.text
    # La clave de sesión también va con %r (forma citada exacta).
    clave = adapter._text_batch_key(_event("Uno", ID1))
    assert f"key {clave!r}" in caplog.text
    assert not any(
        linea.startswith("FALSA") for linea in caplog.text.splitlines()
    )


def test_busy_debounce_log_escapa_el_ancla_con_repr(caplog):
    adapter = _BaseAdapter(Platform.SLACK)
    session_key = "imessage:owner"

    async def _run():
        await adapter._queue_text_debounce(session_key, _event("Uno", ID1, Platform.SLACK))
        await adapter._queue_text_debounce(session_key, _event("Dos", "D\nFALSA", Platform.SLACK))
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_run())
    assert "anchor 'D\\nFALSA'" in caplog.text
    assert f"session {session_key!r}" in caplog.text
    assert not any(
        linea.startswith("FALSA") for linea in caplog.text.splitlines()
    )


def test_text_batch_aggregator_log_escapa_el_ancla_con_repr(caplog):
    # Sitio 3 en la cadena: el mecanismo compartido de batching de la
    # base (sucesor del TextBatchAggregator retirado). La línea de log
    # nombra la clave efectiva de la cadena (sesión + remitente).
    aggregator, dispatched = _make_aggregator()

    async def _run():
        aggregator.enqueue(_event("Uno", ID1), "k")
        aggregator.enqueue(_event("Dos", "A\nFALSA"), "k")
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_run())
    assert len(dispatched) == 1
    assert "anchor 'A\\nFALSA'" in caplog.text
    clave = aggregator.adapter._text_batch_key(_event("Uno", ID1))
    assert f"key {clave!r}" in caplog.text
    assert ":from:owner-1" in clave
    assert not any(
        linea.startswith("FALSA") for linea in caplog.text.splitlines()
    )


def test_politica_de_ids_del_gateway_cero_bool_float_dict_bytes():
    # La política de normalización es UNA y vive también en el
    # productor (lente de corrección, repetición): el registro del
    # gateway aplica la misma política que el consumidor del plugin
    # — solo str/int son ids, bool excluido, la conversión precede
    # al descarte (el 0 es válido en cualquier posición), un dict o
    # unos bytes como valor completo NO se iteran.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Cero", 0)
    entrante = _event("Bee", "B")
    entrante.merged_message_ids = [True, 1.5, "B"]
    merge_pending_message_event(pending, "s", entrante, merge_text=True)
    assert pending["s"].merged_message_ids == ["0", "B"]
    assert pending["s"].message_id == "B"

    pending2: dict[str, MessageEvent] = {}
    pending2["s"] = _event("Uno", ID1)
    dictante = _event("Dos", ID2)
    dictante.merged_message_ids = {"k": "v"}
    merge_pending_message_event(pending2, "s", dictante, merge_text=True)
    assert pending2["s"].merged_message_ids == [ID1, ID2]

    pending3: dict[str, MessageEvent] = {}
    pending3["s"] = _event("Uno", ID1)
    bytante = _event("Dos", ID2)
    bytante.merged_message_ids = b"AB"
    merge_pending_message_event(pending3, "s", bytante, merge_text=True)
    assert pending3["s"].merged_message_ids == [ID1, ID2]


def test_whatsapp_batcher_cero_como_primer_id_sobrevive():
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture

    async def _run():
        adapter._enqueue_text_event(_event("Cero", 0))
        adapter._enqueue_text_event(_event("Bee", "B"))
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    assert len(dispatched) == 1
    assert dispatched[0].merged_message_ids == ["0", "B"]
    assert dispatched[0].message_id == "B"


def test_ancla_entrante_exotica_no_se_lava_a_string():
    # La política cubre también la posición de ANCLA (lente de
    # corrección, segunda repetición): un message_id entrante bool,
    # float, bytes o dict NO se convierte con str() a un ancla de
    # aspecto válido — el ancla superviviente no se mueve y ningún
    # id fabricado entra en la lista.
    for exotico in (True, 1.5, b"AB", {"k": "v"}):
        pending: dict[str, MessageEvent] = {}
        pending["s"] = _event("Primero", ID1)
        entrante = _event("Segundo", exotico)
        merge_pending_message_event(pending, "s", entrante, merge_text=True)
        fused = pending["s"]
        assert fused.message_id == ID1, exotico
        assert fused.merged_message_ids == [ID1], exotico
        assert fused.text == "Primero\nSegundo", exotico


def test_ancla_propia_bool_queda_fuera_y_el_ancla_valida_manda():
    pending: dict[str, MessageEvent] = {}
    raro = _event("Raro", True)
    pending["s"] = raro
    merge_pending_message_event(pending, "s", _event("Dos", ID2), merge_text=True)
    fused = pending["s"]
    assert fused.merged_message_ids == [ID2]
    assert fused.message_id == ID2


def test_lista_existente_que_omite_el_id_propio_lo_anexa_en_orden():
    # El id propio del superviviente es el ÚLTIMO de su sub-ráfaga:
    # si su lista ya trae ids y lo omite, se anexa AL FINAL de su
    # segmento, no al frente (que invertiría la llegada).
    pending: dict[str, MessageEvent] = {}
    existing = _event("Bee", "B")
    existing.merged_message_ids = ["A", "X"]
    pending["s"] = existing
    merge_pending_message_event(pending, "s", _event("Cee", "C"), merge_text=True)
    assert pending["s"].merged_message_ids == ["A", "X", "B", "C"]
    assert pending["s"].message_id == "C"


def test_reply_to_sigue_al_ancla_cero():
    # Con el ancla normalizada, "0" es una cadena no vacía: el
    # reply_to la sigue (antes el atajo `or` sobre el entero 0 lo
    # trataba como ausente).
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("Primero", ID1)
    merge_pending_message_event(pending, "s", _event("Cero", 0), merge_text=True)
    fused = pending["s"]
    assert fused.message_id == "0"
    assert fused.reply_to_message_id == "0"
    assert fused.merged_message_ids == [ID1, "0"]


def test_set_como_valor_completo_del_existente_se_ignora():
    pending: dict[str, MessageEvent] = {}
    existing = _event("Uno", ID1)
    existing.merged_message_ids = {"A"}
    pending["s"] = existing
    merge_pending_message_event(pending, "s", _event("Dos", ID2), merge_text=True)
    assert pending["s"].merged_message_ids == [ID1, ID2]


def test_whatsapp_ancla_entrante_bool_no_se_lava():
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture

    async def _run():
        adapter._enqueue_text_event(_event("Primero", ID1))
        adapter._enqueue_text_event(_event("Segundo", True))
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    assert len(dispatched) == 1
    assert dispatched[0].message_id == ID1
    assert dispatched[0].merged_message_ids == [ID1]


def test_merge_pending_sin_fusion_no_toca_el_evento():
    pending: dict[str, MessageEvent] = {}
    event = _event("Solo", ID1)
    merge_pending_message_event(pending, "s", event, merge_text=True)
    assert pending["s"] is event
    assert event.merged_message_ids == []
    assert event.message_id == ID1


# ---------------------------------------------------------------------------
# 3. Agregador compartido (en la cadena: batching compartido de la base,
#    sucesor de helpers.TextBatchAggregator — ver docstring del módulo).
# ---------------------------------------------------------------------------

class _AggregatorShim:
    """Fachada con la forma del agregador retirado sobre el mecanismo
    compartido de la cadena: ``enqueue(event, key)`` delega en
    ``_enqueue_text_event`` (la clave efectiva la deriva la base de la
    sesión y el remitente, como hacía la sub-clave del agregador)."""

    def __init__(self, adapter, dispatched):
        self.adapter = adapter
        self.dispatched = dispatched

    def enqueue(self, event, key=None):
        self.adapter._enqueue_text_event(event)


def _make_aggregator(platform: Platform = Platform.WHATSAPP):
    adapter = _BaseAdapter(platform)
    adapter._text_batch_delay_seconds = 0.05
    adapter._text_batch_split_delay_seconds = 0.05
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter._dispatch_text_batch = _capture
    return _AggregatorShim(adapter, dispatched), dispatched


def test_text_batch_aggregator_preserva_los_tres_ids_y_ancla_al_ultimo(caplog):
    aggregator, dispatched = _make_aggregator()

    async def _burst():
        aggregator.enqueue(_event("Uno", ID1), "k")
        aggregator.enqueue(_event("Dos", ID2), "k")
        aggregator.enqueue(_event("Tres", ID3), "k")
        await asyncio.sleep(0.3)

    with caplog.at_level(logging.INFO):
        asyncio.run(_burst())

    assert len(dispatched) == 1
    fused = dispatched[0]
    assert fused.text == "Uno\nDos\nTres"
    assert fused.merged_message_ids == [ID1, ID2, ID3]
    assert fused.message_id == ID3
    assert "burst merge" in caplog.text


def test_text_batch_aggregator_reply_to_sigue_al_ancla():
    aggregator, dispatched = _make_aggregator()
    primero = _event("Uno", ID1)
    primero.reply_to_message_id = "quoted-0"

    async def _burst():
        aggregator.enqueue(primero, "k")
        aggregator.enqueue(_event("Dos", ID2), "k")
        aggregator.enqueue(_event("Tres", ID3), "k")
        await asyncio.sleep(0.3)

    asyncio.run(_burst())
    assert len(dispatched) == 1
    assert dispatched[0].reply_to_message_id == ID3


def test_whatsapp_batcher_reply_to_sin_message_id_usa_el_reply_del_entrante():
    # Regla del ancla completa (la misma de la base): si el entrante
    # no trae message_id pero sí reply_to_message_id, el reply_to del
    # superviviente toma ese valor y el ancla no se mueve.
    adapter = _whatsapp_adapter()
    dispatched = []

    async def _capture(event):
        dispatched.append(event)

    adapter.handle_message = _capture
    sin_id = _event("Sin id propio", None)
    sin_id.reply_to_message_id = "R-9"

    async def _run():
        adapter._enqueue_text_event(_event("Primero", ID1))
        adapter._enqueue_text_event(sin_id)
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    assert len(dispatched) == 1
    assert dispatched[0].message_id == ID1
    assert dispatched[0].reply_to_message_id == "R-9"
    assert dispatched[0].merged_message_ids == [ID1]


def test_text_batch_aggregator_reply_to_sin_message_id_usa_el_reply_del_entrante():
    aggregator, dispatched = _make_aggregator()
    sin_id = _event("Sin id propio", None)
    sin_id.reply_to_message_id = "R-9"

    async def _run():
        aggregator.enqueue(_event("Primero", ID1), "k")
        aggregator.enqueue(sin_id, "k")
        await asyncio.sleep(0.3)

    asyncio.run(_run())
    assert len(dispatched) == 1
    assert dispatched[0].message_id == ID1
    assert dispatched[0].reply_to_message_id == "R-9"
    assert dispatched[0].merged_message_ids == [ID1]


def test_text_batch_aggregator_mensaje_unico_queda_intacto():
    aggregator, dispatched = _make_aggregator()

    async def _single():
        aggregator.enqueue(_event("Solo", ID1), "k")
        await asyncio.sleep(0.3)

    asyncio.run(_single())
    assert len(dispatched) == 1
    assert dispatched[0].merged_message_ids == []
    assert dispatched[0].message_id == ID1


# ---------------------------------------------------------------------------
# 6. Tope de conteo y aislamiento del agregador (lente de seguridad).
# ---------------------------------------------------------------------------

def test_tope_de_ids_por_turno_en_el_productor(caplog):
    # Las ventanas de fusión son temporales y no acotan el conteo:
    # el productor corta la lista a 50 ids y REGISTRA el recorte.
    pending: dict[str, MessageEvent] = {}
    pending["s"] = _event("M00", "m00")
    with caplog.at_level(logging.WARNING):
        for i in range(1, 60):
            merge_pending_message_event(
                pending, "s", _event(f"M{i:02d}", f"m{i:02d}"), merge_text=True
            )
    fused = pending["s"]
    assert len(fused.merged_message_ids) == 50
    assert fused.merged_message_ids[0] == "m00"
    assert fused.merged_message_ids[-1] == "m49"
    assert "truncated" in caplog.text


def test_agregador_dos_remitentes_misma_clave_no_fusionan():
    # Aislamiento DENTRO del agregador: la clave del llamador es de
    # sesión (un grupo compartido daría la misma), y aun así dos
    # remitentes nunca se fusionan — la sub-clave es (plataforma,
    # remitente), como la guardia del slot pendiente. En la cadena la
    # sub-clave vive en ``_text_batch_key``/``text_batch_slot``.
    aggregator, dispatched = _make_aggregator()

    async def _burst():
        aggregator.enqueue(_event_de("alice", "grupo", ID1, "De Alice", Platform.WHATSAPP), "k")
        aggregator.enqueue(_event_de("bob", "grupo", ID2, "De Bob", Platform.WHATSAPP), "k")
        await asyncio.sleep(0.3)

    asyncio.run(_burst())
    assert len(dispatched) == 2
    textos = sorted(e.text for e in dispatched)
    assert textos == ["De Alice", "De Bob"]
    for e in dispatched:
        assert e.merged_message_ids == []


def test_agregador_dos_claves_mismo_remitente_no_fusionan():
    aggregator, dispatched = _make_aggregator()

    async def _burst():
        aggregator.enqueue(_event_de("alice", "chat-1", ID1, "En uno", Platform.WHATSAPP), "k1")
        aggregator.enqueue(_event_de("alice", "chat-2", ID2, "En dos", Platform.WHATSAPP), "k2")
        await asyncio.sleep(0.3)

    asyncio.run(_burst())
    assert len(dispatched) == 2
    for e in dispatched:
        assert e.merged_message_ids == []


def test_escalar_como_valor_completo_en_el_helper_del_gateway():
    # La rama escalar de _as_id_list en el productor: un
    # merged_message_ids escalar (str o int) del superviviente
    # cuenta como UN id, nunca como caracteres ni como dígitos.
    pending: dict[str, MessageEvent] = {}
    existing = _event("Uno", ID1)
    existing.merged_message_ids = "A"
    pending["s"] = existing
    merge_pending_message_event(pending, "s", _event("Dos", ID2), merge_text=True)
    assert pending["s"].merged_message_ids == ["A", ID1, ID2]

    pending2: dict[str, MessageEvent] = {}
    existing2 = _event("Uno", ID1)
    existing2.merged_message_ids = 7
    pending2["s"] = existing2
    merge_pending_message_event(pending2, "s", _event("Dos", ID2), merge_text=True)
    assert pending2["s"].merged_message_ids == ["7", ID1, ID2]
