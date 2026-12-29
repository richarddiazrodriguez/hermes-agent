"""Nivel 4-C (2026-11-15): WhatsApp criterion reactions + threaded quotes.

Covers:
- WhatsAppAdapter.add_reaction/remove_reaction — the coroutines the
  send_message tool calls for action='react'/'unreact'. Default target is
  the most recent inbound message in the chat (the message that triggered
  the current turn); an explicit message_id wins; no target -> False and
  no bridge call; a bridge error -> False.
- _build_message_event: a quoted inbound keeps reply_to_message_id /
  reply_to_text, and the adapter records the inbound id as the chat's
  reaction target.
- send(): reply_to reaches the bridge as replyTo on the first chunk only
  (the bridge quotes the first bubble with it).

ADAPTACIÓN A LA CADENA (porte 2026-12-29, asentada por el autor):
``_react_to_message`` crea una sesión aiohttp FRESCA por llamada (esa es
la sustancia del arreglo cross-loop), así que el arnés registra las
llamadas parcheando ``aiohttp.ClientSession`` para que devuelva la
sesión falsa del adaptador bajo test; la sesión falsa acepta además el
kwarg ``headers`` (la cabecera del token de control del porte 3a) y lo
registra. Las aserciones sobre url/json no cambian.
"""

import asyncio
import json
from unittest.mock import MagicMock

import aiohttp
import pytest

from gateway.config import Platform


@pytest.fixture(autouse=True)
def _whatsapp_open_optin(monkeypatch):
    """Opt into WhatsApp allow-all so ``dm_policy: open`` dispatch tests run."""
    monkeypatch.setenv("WHATSAPP_ALLOW_ALL_USERS", "true")


@pytest.fixture(autouse=True)
def _fresh_session_is_fake(monkeypatch):
    """aiohttp.ClientSession() (la sesión fresca de _react_to_message)
    devuelve la sesión falsa registrada por _make_adapter."""
    monkeypatch.setattr(
        aiohttp, "ClientSession", lambda *a, **k: _CURRENT_FAKE["session"]
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _AsyncCM:
    """Minimal async context manager returning a fixed value."""

    def __init__(self, value):
        self.value = value

    async def __aenter__(self):
        return self.value

    async def __aexit__(self, *exc):
        return False


class _FakeResp:
    def __init__(self, status=200, payload=None):
        self.status = status
        self._payload = (
            payload
            if payload is not None
            else {"ok": True, "messageId": "true_226228913090700@lid_3EB0FFF000"}
        )

    async def json(self):
        return self._payload

    async def text(self):
        return json.dumps(self._payload)


class _FakeSession:
    """Records POSTs and answers with a fixed status, aiohttp-style.

    Doubles as the fresh per-call session (async context manager)."""

    def __init__(self, status=200):
        self.calls = []
        self._status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def close(self):
        pass

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append({"url": url, "json": json, "headers": headers})
        return _AsyncCM(_FakeResp(self._status))


_CURRENT_FAKE = {}


def _make_adapter():
    """Create a WhatsAppAdapter with test attributes (bypass __init__)."""
    from plugins.platforms.whatsapp.adapter import WhatsAppAdapter

    adapter = WhatsAppAdapter.__new__(WhatsAppAdapter)
    adapter.platform = Platform.WHATSAPP
    adapter.config = MagicMock()
    adapter.config.extra = {}
    adapter._bridge_port = 3000
    adapter._bridge_script = "/tmp/test-bridge.js"
    adapter._session_path = MagicMock()
    adapter._bridge_log_fh = None
    adapter._bridge_log = None
    adapter._bridge_process = None
    adapter._reply_prefix = None
    adapter._running = True
    adapter._message_handler = None
    adapter._fatal_error_code = None
    adapter._fatal_error_message = None
    adapter._fatal_error_retryable = True
    adapter._fatal_error_handler = None
    adapter._active_sessions = {}
    adapter._pending_messages = {}
    adapter._background_tasks = set()
    adapter._auto_tts_disabled_chats = set()
    adapter._message_queue = asyncio.Queue()
    adapter._http_session = _FakeSession()
    _CURRENT_FAKE["session"] = adapter._http_session
    adapter._mention_patterns = []
    adapter._dm_policy = "open"
    adapter._allow_from = set()
    adapter._group_policy = "open"
    adapter._group_allow_from = set()
    adapter._last_inbound_message_id = {}
    return adapter


CHAT = "226228913090700@lid"
INBOUND_ID = "false_226228913090700@lid_3EB0ABC123"
QUOTED_ID = "true_226228913090700@lid_3EB0DEF456"


def _quoted_inbound():
    """A bridge inbound event: Richard replies quoting one of RHODIZ IA's messages."""
    return {
        "messageId": INBOUND_ID,
        "chatId": CHAT,
        "senderId": CHAT,
        "senderName": "226228913090700",
        "chatName": "226228913090700",
        "isGroup": False,
        "body": "¿y esto otro?",
        "hasMedia": False,
        "mediaType": "chat",
        "mediaUrls": [],
        "hasQuotedMessage": True,
        "quotedText": "mira esta foto",
        "quotedMessageId": QUOTED_ID,
        "quotedParticipant": "13465429187@c.us",
        "botIds": ["13465429187@c.us"],
        "nativeType": "chat",
    }


# ---------------------------------------------------------------------------
# Criterion reactions
# ---------------------------------------------------------------------------

class TestCriterionReactions:
    def test_react_defaults_to_triggering_message(self):
        adapter = _make_adapter()
        adapter._last_inbound_message_id[CHAT] = INBOUND_ID
        ok = asyncio.run(adapter.add_reaction(chat_id=CHAT, emoji="😂"))
        assert ok is True
        (call,) = adapter._http_session.calls
        assert call["url"].endswith("/react")
        assert call["json"] == {
            "chatId": CHAT,
            "messageId": INBOUND_ID,
            "emoji": "😂",
        }

    def test_react_explicit_message_id_wins(self):
        adapter = _make_adapter()
        adapter._last_inbound_message_id[CHAT] = INBOUND_ID
        ok = asyncio.run(
            adapter.add_reaction(chat_id=CHAT, emoji="❤️", message_id=QUOTED_ID)
        )
        assert ok is True
        (call,) = adapter._http_session.calls
        assert call["json"]["messageId"] == QUOTED_ID
        assert call["json"]["emoji"] == "❤️"

    def test_unreact_sends_empty_emoji(self):
        adapter = _make_adapter()
        adapter._last_inbound_message_id[CHAT] = INBOUND_ID
        ok = asyncio.run(adapter.remove_reaction(chat_id=CHAT))
        assert ok is True
        (call,) = adapter._http_session.calls
        assert call["json"]["messageId"] == INBOUND_ID
        assert call["json"]["emoji"] == ""

    def test_react_without_target_is_false_and_silent(self):
        adapter = _make_adapter()
        ok = asyncio.run(adapter.add_reaction(chat_id=CHAT, emoji="👀"))
        assert ok is False
        assert adapter._http_session.calls == []

    def test_react_bridge_error_is_false(self):
        adapter = _make_adapter()
        adapter._http_session = _FakeSession(status=404)
        _CURRENT_FAKE["session"] = adapter._http_session
        adapter._last_inbound_message_id[CHAT] = INBOUND_ID
        ok = asyncio.run(adapter.add_reaction(chat_id=CHAT, emoji="👀"))
        assert ok is False


# ---------------------------------------------------------------------------
# Quoted inbound -> event fields + reaction tracking
# ---------------------------------------------------------------------------

class TestQuotedInbound:
    def test_quoted_fields_and_tracking(self):
        adapter = _make_adapter()
        event = asyncio.run(adapter._build_message_event(_quoted_inbound()))
        assert event is not None
        assert event.reply_to_message_id == QUOTED_ID
        assert event.reply_to_text == "mira esta foto"
        assert event.message_id == INBOUND_ID
        # The triggering message is now the reaction target for this chat.
        assert adapter._last_inbound_message_id[CHAT] == INBOUND_ID


# ---------------------------------------------------------------------------
# send(): replyTo passthrough
# ---------------------------------------------------------------------------

class TestSendReplyTo:
    def test_reply_to_on_first_chunk_only(self):
        adapter = _make_adapter()
        # Chunking itself is base-class machinery covered elsewhere; fix the
        # split so the assertion targets send()'s replyTo placement.
        adapter.truncate_message = lambda text, limit: ["primera parte", "segunda parte"]
        result = asyncio.run(adapter.send(CHAT, "contenido", reply_to=INBOUND_ID))
        assert result.success
        calls = adapter._http_session.calls
        assert len(calls) == 2
        assert calls[0]["json"]["replyTo"] == INBOUND_ID
        assert "replyTo" not in calls[1]["json"]

    def test_no_reply_to_no_field(self):
        adapter = _make_adapter()
        result = asyncio.run(adapter.send(CHAT, "hola"))
        assert result.success
        (call,) = adapter._http_session.calls
        assert "replyTo" not in call["json"]
