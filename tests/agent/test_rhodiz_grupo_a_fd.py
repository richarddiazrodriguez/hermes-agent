"""Grupo A — F-D closure battery (fail-closed static-prefix reconstruction).

F-D (documented since round v3, EVIDENCIA-FD.log): in RHODIZ product mode,
``reconstruct_static_prefix`` invalidated the cached prompt only when the
parts builder *crashed*.  When the rebuild *succeeded* but its stable tier
was not a prefix of the stored prompt (the mismatch path), the old stored
bytes survived untouched and kept being served — fail-open, and without
even the WARNING the exception path emits.

This battery pins the closure: in product mode a mismatch now behaves
exactly like the exception path — a WARNING is emitted, the static tier
stays None, the failure is memoized per stored prompt, and the cached
prompt is invalidated (``_cached_system_prompt is None``) so no consumer
serves the stale bytes; the next consumer rebuilds fresh through the
product gate.  Outside product mode the legacy upstream contract stands
(stored bytes remain authoritative on mismatch), and the concordant path
is byte-identical in both modes.
"""

import logging
from types import SimpleNamespace
from unittest.mock import patch

import pytest

STORED = "You are Hermes Agent, built by Nous Research."


def _mk_agent(stored):
    return SimpleNamespace(
        _use_prompt_caching=True,
        _cached_system_prompt=stored,
        _cached_system_prompt_static="OLDSTATIC",
        _static_rebuild_failed_for=None,
    )


def _run(agent, sp, **parts_kwargs):
    with patch.object(sp, "build_system_prompt_parts", **parts_kwargs) as build:
        sp.reconstruct_static_prefix(agent)
    return build


# ------------------------------------------------------- mismatch: fail-closed in product mode
@pytest.mark.parametrize(
    "stable",
    [
        "COMPLETELY DIFFERENT STATIC",
        "",
        STORED + " EXTRA TAIL THAT IS NOT IN THE STORED PROMPT",
        "You are Hermes Agent, built by Nous Research!",
        "You are Hermes Agent, built by Nous ResearXh.",
        "STATIC IDENTITY AND GUIDANCE",
    ],
)
def test_fd_mismatch_invalidates_cached_prompt_in_product_mode(monkeypatch, stable):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    _run(agent, sp, return_value={"stable": stable})
    assert agent._cached_system_prompt is None, (
        f"F-D open: stale bytes survived a prefix mismatch: {agent._cached_system_prompt!r}"
    )
    assert agent._cached_system_prompt_static is None
    assert agent._static_rebuild_failed_for == STORED


def test_fd_mismatch_emits_warning_in_product_mode(monkeypatch, caplog):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    with caplog.at_level(logging.WARNING, logger="agent.system_prompt"):
        _run(agent, sp, return_value={"stable": "COMPLETELY DIFFERENT STATIC"})
    assert any("mismatch" in record.getMessage() for record in caplog.records), (
        "F-D open: mismatch path emitted no WARNING"
    )


def test_fd_mismatch_is_memoized_after_invalidation_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    build = _run(agent, sp, return_value={"stable": "COMPLETELY DIFFERENT STATIC"})
    # The cached prompt is invalidated, so a second call early-returns on
    # the absent stored prompt instead of re-running the parts builder.
    _run(agent, sp, return_value={"stable": "COMPLETELY DIFFERENT STATIC"})
    assert build.call_count == 1


# ------------------------------------------------------- mismatch: legacy contract outside product mode
def test_fd_mismatch_keeps_stored_bytes_outside_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "0")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    _run(agent, sp, return_value={"stable": "COMPLETELY DIFFERENT STATIC"})
    assert agent._cached_system_prompt == STORED
    assert agent._cached_system_prompt_static is None
    assert agent._static_rebuild_failed_for == STORED


# ------------------------------------------------------- concordant path: byte-identical in both modes
@pytest.mark.parametrize("product_mode", ["1", "0"])
def test_fd_concordant_prefix_reconstructs_and_keeps_bytes(monkeypatch, product_mode):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", product_mode)
    from agent import system_prompt as sp

    stable = "STATIC IDENTITY AND GUIDANCE"
    stored = stable + "\n\nper-session context\n\nvolatile tail"
    agent = _mk_agent(stored)
    build = _run(agent, sp, return_value={"stable": stable})
    assert agent._cached_system_prompt == stored
    assert agent._cached_system_prompt_static == stable
    assert agent._static_rebuild_failed_for is None
    # Second call early-returns on the already-valid static prefix.
    _run(agent, sp, return_value={"stable": stable})
    assert build.call_count == 1


# ------------------------------------------------------- exception path: unchanged class behaviour
def test_fd_exception_still_invalidates_in_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "1")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    _run(agent, sp, side_effect=RuntimeError("gate"))
    assert agent._cached_system_prompt is None
    assert agent._cached_system_prompt_static is None


def test_fd_exception_still_keeps_bytes_outside_product_mode(monkeypatch):
    monkeypatch.setenv("RHODIZ_PRODUCT_MODE", "0")
    from agent import system_prompt as sp

    agent = _mk_agent(STORED)
    _run(agent, sp, side_effect=RuntimeError("boom"))
    assert agent._cached_system_prompt == STORED
    assert agent._cached_system_prompt_static is None
