"""Tests con dientes: ``send_voice`` del adaptador WhatsApp llamado desde
un loop de eventos AJENO al del gateway (frente voz-espejo-duplicado,
2026-11-16).

El defecto de producción (2026-11-16 16:17 CST, ruta real del dueño): la
nota de voz de Richard recibió respuesta en voz **y** un mensaje de texto
duplicado con el mismo contenido, contra la modalidad espejo (voz→SOLO
voz). La cadena probada en logs y código:

1. El plugin ``rhodiz-core`` entrega la voz del espejo llamando a
   ``adapter.send_voice`` a través de ``model_tools._run_async`` — la
   corrutina corre en un loop que NO es el del gateway.
2. ``send_voice`` → ``_send_media_to_bridge`` usaba la
   ``_http_session`` persistente del adaptador, creada en el loop del
   gateway: aiohttp lanza ``RuntimeError: Timeout context manager
   should be used inside a task`` antes de cualquier E/S, y el
   ``except`` de ``_send_media_to_bridge`` lo convierte en
   ``SendResult(success=False)``.
3. El plugin, sin éxito, no pone la marca ``_tts_only_voice_delivered``
   (fail-open por diseño) y la ruta base —que sí corre en el loop del
   gateway— entrega su propio auto-TTS (la voz que Richard oyó) **más**
   la burbuja de texto de siempre: el duplicado.

Estos tests ejercitan el ``WhatsAppAdapter`` REAL contra un puente HTTP
falso en loopback, con la sesión persistente creada en un «loop del
gateway» y la llamada hecha (a) desde ese mismo loop —el camino de la
ruta base— y (b) desde un hilo con su propio loop —el camino exacto del
plugin vía ``_run_async``—:

1. ``test_send_voice_desde_el_loop_del_gateway`` — control: pasa antes
   y después del arreglo; guarda el arnés y el camino de la ruta base.
2. ``test_send_voice_desde_loop_ajeno`` — **el test con dientes**: contra
   el adaptador desplegado el 2026-11-16 FALLA (``success=False`` con el
   RuntimeError de aiohttp en ``error`` y el puente falso sin recibir
   nada); con el arreglo (sesión nueva por llamada en ``send_voice``,
   el mismo patrón que ``_react_to_message`` recibió esa mañana) pasa:
   la voz llega al puente como nota de voz.

ADAPTACIÓN A LA CADENA (porte 2026-12-29, asentada por el autor): en la
cadena el tipo de media de una nota de voz es ``"audio"`` (su bridge.js
convierte todo envío ``audio`` en nota de voz ptt); en producción era
``"voice"``. Las aserciones de ``mediaType`` usan el valor de la cadena;
la sustancia (sesión por llamada, llegada al puente desde un loop ajeno)
no cambia.
"""

import asyncio
import socket
import threading

import aiohttp
from aiohttp import web

from tests.gateway._plugin_adapter_loader import load_plugin_adapter

WhatsAppAdapter = load_plugin_adapter("whatsapp").WhatsAppAdapter

CHAT_ID = "226228913090700@lid"


class _PuenteFalso:
    """Puente WhatsApp mínimo: acepta POST /send-media y registra la carga."""

    def __init__(self):
        self.payloads = []
        self.port = self._puerto_libre()
        self._loop = asyncio.new_event_loop()
        self._listo = threading.Event()
        self._hilo = threading.Thread(target=self._correr, daemon=True)

    @staticmethod
    def _puerto_libre():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    async def _al_recibir(self, request):
        self.payloads.append(await request.json())
        return web.json_response({"messageId": "falso-123"})

    def _correr(self):
        asyncio.set_event_loop(self._loop)
        app = web.Application()
        app.router.add_post("/send-media", self._al_recibir)
        runner = web.AppRunner(app)
        self._loop.run_until_complete(runner.setup())
        self._loop.run_until_complete(
            web.TCPSite(runner, "127.0.0.1", self.port).start()
        )
        self._listo.set()
        self._loop.run_forever()

    def __enter__(self):
        self._hilo.start()
        assert self._listo.wait(timeout=10), "el puente falso no arrancó"
        return self

    def __exit__(self, *exc):
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._hilo.join(timeout=10)


def _adaptador_con_sesion_del_gateway(puerto):
    """Adaptador real (sin __init__) cuya _http_session persistente nace
    en un loop que hace las veces del loop del gateway. Devuelve
    (adaptador, loop_gateway, sesion)."""
    loop_gateway = asyncio.new_event_loop()

    async def _crear_sesion():
        return aiohttp.ClientSession()

    sesion = loop_gateway.run_until_complete(_crear_sesion())
    adapter = WhatsAppAdapter.__new__(WhatsAppAdapter)
    adapter._running = True
    adapter._http_session = sesion
    adapter._bridge_process = None  # _check_managed_bridge_exit → None
    adapter._bridge_port = puerto
    adapter._shutting_down = False
    return adapter, loop_gateway, sesion


def _cerrar(loop_gateway, sesion):
    loop_gateway.run_until_complete(sesion.close())
    loop_gateway.close()


def _llamar_desde_loop_ajeno(adapter, audio_path):
    """Ejecuta send_voice en un hilo con su propio loop: el patrón de
    model_tools._run_async cuando el llamante ya vive en un contexto
    con loop (el plugin rhodiz-core en el turno del gateway)."""
    caja = {}

    def _en_hilo():
        try:
            caja["resultado"] = asyncio.run(
                adapter.send_voice(chat_id=CHAT_ID, audio_path=str(audio_path))
            )
        except Exception as exc:  # noqa: BLE001 — el test lo quiere ver
            caja["excepcion"] = exc

    hilo = threading.Thread(target=_en_hilo)
    hilo.start()
    hilo.join(timeout=30)
    assert not hilo.is_alive(), "send_voice colgó en el loop ajeno"
    assert "excepcion" not in caja, f"send_voice lanzó: {caja.get('excepcion')!r}"
    return caja["resultado"]


def test_send_voice_desde_el_loop_del_gateway(tmp_path):
    """Control: desde el loop dueño de la sesión, la voz siempre llegó."""
    audio = tmp_path / "respuesta.ogg"
    audio.write_bytes(b"OggS-falso")
    with _PuenteFalso() as puente:
        adapter, loop_gateway, sesion = _adaptador_con_sesion_del_gateway(puente.port)
        try:
            resultado = loop_gateway.run_until_complete(
                adapter.send_voice(chat_id=CHAT_ID, audio_path=str(audio))
            )
        finally:
            _cerrar(loop_gateway, sesion)
    assert resultado.success is True, f"control falló: {resultado!r}"
    assert resultado.message_id == "falso-123"
    assert len(puente.payloads) == 1
    assert puente.payloads[0]["mediaType"] == "audio"
    assert puente.payloads[0]["filePath"] == str(audio)


def test_send_voice_desde_loop_ajeno(tmp_path):
    """DIENTES: desde un loop ajeno (el camino del plugin), la voz debe
    llegar igual. Sin el arreglo, aiohttp rechaza la sesión persistente
    antes de cualquier E/S y el puente no recibe nada."""
    audio = tmp_path / "respuesta.ogg"
    audio.write_bytes(b"OggS-falso")
    with _PuenteFalso() as puente:
        adapter, loop_gateway, sesion = _adaptador_con_sesion_del_gateway(puente.port)
        try:
            resultado = _llamar_desde_loop_ajeno(adapter, audio)
        finally:
            _cerrar(loop_gateway, sesion)
    assert resultado.success is True, (
        "send_voice rechazado desde un loop ajeno "
        f"(error={getattr(resultado, 'error', None)!r}): la sesión "
        "persistente del adaptador no es usable fuera del loop del "
        "gateway; send_voice debe enviar con sesión por llamada"
    )
    assert resultado.message_id == "falso-123"
    assert len(puente.payloads) == 1
    assert puente.payloads[0]["mediaType"] == "audio"
    assert puente.payloads[0]["filePath"] == str(audio)
