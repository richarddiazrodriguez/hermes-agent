"""The home-channel shutdown broadcast stays silent across restart loops, takeovers and supervisor restarts.

RHODIZ no-notice policy (Richard, 2026-11-13): shutdown/restart notices are
never sent to user channels, so every lifetime below ends with zero home
sends, ``_home_shutdown_notice is None`` and no ``.restart_pending.json``
debt. The respawn-loop tests keep exercising the real ``stop()`` cycles
(with and without a running home task, with and without a connected
adapter, and past the stored-history length) that used to drive the
``restart_loop_guard`` cap: the cap's object was the notices themselves,
and with the broadcast suppressed unconditionally there is no slot to
spend and no goodbye to count -- the cycles are the coverage that the
loop stays quiet on both ends.
"""

import asyncio
import signal
from unittest.mock import MagicMock, patch

import pytest

from gateway.config import HomeChannel, Platform
from gateway.restart_notice import planned_restart_marker_path
from tests.gateway.restart_test_helpers import make_restart_runner

HOME_CHAT = "home-42"


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr("gateway.drain_control.drain_notification_suppressed", lambda: False)
    runner, adapter = make_restart_runner()
    runner.config.platforms[Platform.TELEGRAM].home_channel = HomeChannel(
        platform=Platform.TELEGRAM, chat_id=HOME_CHAT, name="Family")
    runner._home_shutdown_notice = None
    runner._planned_takeover_shutdown = False
    return runner, adapter


def _home_sends(adapter) -> int:
    return sum(1 for chat_id, _text, _meta in adapter.sent_calls if chat_id == HOME_CHAT)


async def _stop_cycle(runner, adapter, *, adapters=None) -> None:
    """One process lifetime ending in the real ``stop()`` (a fresh runner state per respawn)."""
    runner._home_shutdown_notice = None
    runner._running = True
    runner._stop_task = None
    runner._shutdown_event = asyncio.Event()
    runner.adapters = {Platform.TELEGRAM: adapter} if adapters is None else adapters
    with patch("gateway.status.remove_pid_file"), patch("gateway.status.publish_runtime_status"):
        await runner.stop()


@pytest.mark.asyncio
async def test_supervisor_restart_sends_no_goodbye_and_owes_no_hello(runner):
    """R1/S-1 (panel 2026-12-29): a supervisor restart sends no goodbye and
    owes no "hello" -- removing the unconditional return in
    ``_notify_active_sessions_of_shutdown`` makes the sends reappear here."""
    runner, adapter = runner
    await _stop_cycle(runner, adapter)

    assert _home_sends(adapter) == 0
    assert runner._home_shutdown_notice is None
    assert not planned_restart_marker_path().exists()

    # A task running IN the home chat gets nothing from the per-session pass either.
    agent = MagicMock()
    agent.interrupt.side_effect = lambda *a, **k: runner._running_agents.clear()
    runner._running_agents = {f"agent:main:telegram:dm:{HOME_CHAT}": agent}
    await _stop_cycle(runner, adapter)
    assert _home_sends(adapter) == 0
    assert runner._home_shutdown_notice is None
    assert not planned_restart_marker_path().exists()

    # Control: with the startup-notice opt-out the outcome is the same -- silence.
    runner.config.platforms[Platform.TELEGRAM].gateway_restart_notification = False
    await _stop_cycle(runner, adapter)
    assert _home_sends(adapter) == 0
    assert not planned_restart_marker_path().exists()


@pytest.mark.asyncio
async def test_planned_replace_takeover_sends_no_home_notice(runner, monkeypatch):
    """The real SIGTERM handler, with the takeover marker naming this PID, then the real ``stop()``."""
    from gateway import run as gateway_run

    runner, adapter = runner
    monkeypatch.setattr("gateway.status.consume_takeover_marker_for_self", lambda: True)
    with patch("gateway.status.remove_pid_file"), patch("gateway.status.publish_runtime_status"):
        before = set(asyncio.all_tasks())
        gateway_run._start_gateway_make_shutdown_signal_handler(runner, [False])(signal.SIGTERM)
        stop_tasks = set(asyncio.all_tasks()) - before
        await asyncio.wait_for(asyncio.gather(*stop_tasks), timeout=30)

    assert runner._shutdown_event.is_set()
    assert _home_sends(adapter) == 0
    assert not planned_restart_marker_path().exists()

@pytest.mark.asyncio
async def test_respawn_loop_sends_no_home_notices_with_running_home_task(runner):
    """Ten respawns with an active task in the home chat: zero notices.

    This is the loop-cap test's surviving object: the cycles that used to
    be capped at ``restart_loop_guard.DEFAULT_MAX_RESTARTS`` delivered
    goodbyes now deliver none at all, in any cycle."""
    runner, adapter = runner
    for _ in range(10):
        agent = MagicMock()
        agent.interrupt.side_effect = lambda *a, **k: runner._running_agents.clear()
        runner._running_agents = {f"agent:main:telegram:dm:{HOME_CHAT}": agent}
        await _stop_cycle(runner, adapter)

    assert _home_sends(adapter) == 0
    assert runner._home_shutdown_notice is None
    assert not planned_restart_marker_path().exists()


@pytest.mark.asyncio
async def test_loop_cycles_without_adapter_spend_and_send_nothing(runner):
    """Alternating dead and live respawns: neither attempts nor deliveries exist to count."""
    runner, adapter = runner
    for _ in range(10):
        await _stop_cycle(runner, adapter, adapters={})  # no adapter connected
        await _stop_cycle(runner, adapter)

    assert _home_sends(adapter) == 0
    assert runner._home_shutdown_notice is None
    assert not planned_restart_marker_path().exists()


@pytest.mark.asyncio
async def test_a_loop_longer_than_the_stored_history_stays_quiet(runner):
    """The notice log keeps only the newest stops. A continuous loop that outruns it must still
    remember the goodbyes it already delivered, or it posts three more every ~50 cycles."""
    from gateway import restart_loop_guard
    runner, adapter = runner
    for _ in range(restart_loop_guard._MAX_STORED_BOOTS * 2 + 10):
        await _stop_cycle(runner, adapter)

    assert _home_sends(adapter) == 0
    assert runner._home_shutdown_notice is None
    # No cycle leaves a "back online" debt behind, so the loop is quiet on both ends.
    assert not planned_restart_marker_path().exists()


class _KilledDuringDrain(Exception):
    """Stands in for the supervisor's SIGKILL at its stop deadline, while the drain is running."""


@pytest.mark.asyncio
async def test_a_process_killed_during_drain_owes_no_hello_and_spends_no_slot(runner, monkeypatch):
    """RHODIZ no-notice policy (Richard, 2026-11-13): no goodbye is ever sent,
    so a lifetime that ends mid-drain owes no "hello" and spends no loop slot.

    Marker semantics, settled by evidence: ``.restart_pending.json`` is only
    written by ``settle_home_online_notice_debt`` when a home goodbye was
    actually DELIVERED (``_home_shutdown_notice == "sent"``). Under the
    policy the outcome stays None, so the suppressed pass creates no marker
    — and no consumer depends on one appearing: the boot replay
    (``_replay_pending_planned_restart_notification``) and the reconnect
    replay (``_schedule_restart_notice_replay``) are existence-gated and
    no-op when it is absent. The marker's other writers (CLI restart,
    in-band restart in ``_stop_persist_exit_state``) are untouched by the
    policy porte. Removing the unconditional return in
    ``_notify_active_sessions_of_shutdown`` makes this test fail (goodbyes
    reappear, the marker is written, loop slots are spent).
    """
    from gateway.run import GatewayRunner
    runner, adapter = runner

    async def _killed(*_a, **_k):
        raise _KilledDuringDrain
    monkeypatch.setattr(GatewayRunner, "_stop_drain_active_work", _killed)
    planned_restart_marker_path().unlink(missing_ok=True)
    for respawn in range(8):
        with pytest.raises(_KilledDuringDrain):
            await _stop_cycle(runner, adapter)
        if respawn == 0:
            # No delivered goodbye -> no "back online" debt is recorded.
            assert not planned_restart_marker_path().exists()

    assert _home_sends(adapter) == 0
    assert not planned_restart_marker_path().exists()
    assert runner._home_shutdown_notice is None
