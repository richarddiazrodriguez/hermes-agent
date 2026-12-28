"""Generated capability declaration for the effective tool registry.

Grupo B (RHODIZ IA): the model-facing capability declaration is GENERATED from the
live ``tools.registry.ToolRegistry`` — never maintained by hand — so what RHODIZ
declares it can do is, by construction, what the registry actually registers and
exposes. This module is the single generator plus the drift check that proves the
two still agree:

* :func:`generate_declaration` reads the registry once and produces a
  deterministic :class:`CapabilityDeclaration` (rows sorted by name, per-row
  schema fingerprint, whole-declaration digest, stable ``render_text()``).
* :func:`verify_correspondence` re-reads the registry and compares a declaration
  against it in BOTH directions — declared-but-not-registered,
  registered-but-not-declared, availability flips (permission changes), gate
  changes, schema-fingerprint drift, descriptive-content drift (``description``
  and ``invocation``), duplicated declared names and a declaration digest
  that does not match its own rows. :func:`assert_correspondence` is the
  fail-closed form used as the
  drift test.

Fail-closed contract: there is NO cache and NO fallback in this module. A
registry that is ``None``, raises while being read, or loses a tool mid-read
raises :class:`CapabilityRegistryUnavailable`; a stale declaration can never be
served as current, because serving always goes through ``generate_declaration``
on the live registry.

The declaration is assembled by the host as a prompt section NEXT TO the frozen
v5 core (the v5 text itself is never edited). ``to_dict()`` is the JSON contract
the RHODIZ core consumes; its own drift test compares the served declaration
against this module's output.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Optional

DECLARATION_FORMAT_VERSION = 1


class CapabilityRegistryUnavailable(Exception):
    """The effective registry could not be read; no declaration may be served."""


class CapabilityCorrespondenceError(Exception):
    """A declaration diverged from the effective registry (drift check failed)."""

    def __init__(self, divergences: list[str]):
        self.divergences = list(divergences)
        super().__init__(
            "capability declaration diverged from the effective registry:\n"
            + "\n".join(f"- {d}" for d in self.divergences))


def _canonical_json(value) -> str:
    """Deterministic JSON: sorted keys, tight separators, no ASCII escaping."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _check_fn_label(check_fn) -> Optional[str]:
    """Stable label for a ``check_fn`` (its qualname); None when there is none."""
    if check_fn is None:
        return None
    return (getattr(check_fn, "__qualname__", None)
            or getattr(check_fn, "__name__", None)
            or type(check_fn).__name__)


def _invocation_signature(function_schema: dict) -> str:
    """``name(req: type, opt?: type)`` from the effective definition's parameters."""
    name = function_schema.get("name", "?")
    parameters = function_schema.get("parameters")
    if not isinstance(parameters, dict):
        return f"{name}()"
    properties = parameters.get("properties")
    if not isinstance(properties, dict) or not properties:
        return f"{name}()"
    required = set(parameters.get("required") or [])
    parts = []
    for param in sorted(properties):
        spec = properties[param]
        ptype = spec.get("type") if isinstance(spec, dict) else None
        if not isinstance(ptype, str) or not ptype:
            ptype = "any"
        parts.append(f"{param}: {ptype}" if param in required else f"{param}?: {ptype}")
    return f"{name}({', '.join(parts)})"


@dataclass(frozen=True)
class CapabilityRow:
    """One declared capability, generated from one registry entry."""

    name: str
    toolset: str
    description: str
    invocation: str
    check_fn: Optional[str]
    requires_env: tuple
    available: bool
    schema_fingerprint: str

    @property
    def gates(self) -> tuple:
        """Human-readable gates on this capability; empty tuple = no gate."""
        parts = []
        if self.check_fn:
            parts.append(f"availability check: {self.check_fn}")
        if self.requires_env:
            parts.append("requires env: " + ", ".join(self.requires_env))
        return tuple(parts)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "toolset": self.toolset,
            "description": self.description,
            "invocation": self.invocation,
            "gates": {
                "check_fn": self.check_fn,
                "requires_env": list(self.requires_env),
            },
            "available": self.available,
            "schema_fingerprint": self.schema_fingerprint,
        }


@dataclass(frozen=True)
class CapabilityDeclaration:
    """A whole declaration: the generated rows plus their digest."""

    rows: tuple
    digest: str
    format_version: int = DECLARATION_FORMAT_VERSION

    def to_dict(self) -> dict:
        return {
            "format_version": self.format_version,
            "digest": self.digest,
            "tools": [row.to_dict() for row in self.rows],
        }

    def render_text(self) -> str:
        """Stable host prompt section (assembled next to the frozen v5 core)."""
        lines = [
            "Capacidades efectivas de RHODIZ (declaración generada desde el "
            "registro de herramientas; no es una lista mantenida a mano):",
        ]
        for row in self.rows:
            gates = "; ".join(row.gates) if row.gates else "sin compuerta"
            lines.append(
                f"- {row.name} [{row.toolset}]: {row.description} "
                f"Invocación: {row.invocation}. Compuertas: {gates}. "
                f"Disponible ahora: {'sí' if row.available else 'no'}.")
        return "\n".join(lines)


def _read_entries(registry) -> list:
    """Snapshot the registry's entries, fail-closed on any read failure."""
    if registry is None:
        raise CapabilityRegistryUnavailable("tool registry is None")
    try:
        return list(registry.get_all_entries())
    except Exception as exc:
        raise CapabilityRegistryUnavailable(
            f"tool registry could not be read: {exc!r}") from exc


def generate_declaration(registry, tool_names=None) -> CapabilityDeclaration:
    """Generate the declaration from the LIVE registry (no caching anywhere).

    ``tool_names=None`` declares every registered tool; an explicit iterable
    scopes the declaration to those names (an unregistered name in the scope is
    itself a registry inconsistency and raises). ``available`` is the registry's
    own verdict: the tool appears in ``get_definitions()`` for the scope, i.e.
    it is on the surface actually exposed to the model right now.
    """
    entries = _read_entries(registry)
    by_name = {entry.name: entry for entry in entries}
    if tool_names is None:
        scope = sorted(by_name)
    else:
        scope = sorted(set(tool_names))
        missing = [name for name in scope if name not in by_name]
        if missing:
            raise CapabilityRegistryUnavailable(
                f"tools requested but not registered: {', '.join(missing)}")
    try:
        definitions = registry.get_definitions(set(scope), quiet=True)
    except Exception as exc:
        raise CapabilityRegistryUnavailable(
            f"exposed tool surface could not be read: {exc!r}") from exc
    exposed = {
        d["function"]["name"]
        for d in definitions
        if isinstance(d, dict) and isinstance(d.get("function"), dict)
    }
    rows = []
    for name in scope:
        entry = by_name[name]
        try:
            definition = registry.definition_for(name)
        except Exception as exc:
            raise CapabilityRegistryUnavailable(
                f"definition for tool {name!r} could not be read: {exc!r}") from exc
        function_schema = definition.get("function") if isinstance(definition, dict) else None
        if not isinstance(function_schema, dict):
            raise CapabilityRegistryUnavailable(
                f"tool {name!r} vanished from the registry while being read")
        rows.append(CapabilityRow(
            name=name,
            toolset=entry.toolset,
            description=entry.description or function_schema.get("description", ""),
            invocation=_invocation_signature(function_schema),
            check_fn=_check_fn_label(entry.check_fn),
            requires_env=tuple(entry.requires_env or ()),
            available=name in exposed,
            schema_fingerprint=_sha256_text(_canonical_json(function_schema)),
        ))
    rows = tuple(rows)
    digest = _sha256_text(_canonical_json([row.to_dict() for row in rows]))
    return CapabilityDeclaration(rows=rows, digest=digest)


def verify_correspondence(registry, declaration: CapabilityDeclaration,
                          tool_names=None) -> list[str]:
    """Bidirectional drift check; returns divergences (empty list = agreement).

    Regenerates the declaration from the live registry and compares it against
    *declaration* row by row: declared-but-not-registered,
    registered-but-not-declared, availability flips, gate changes,
    schema-fingerprint drift and descriptive-content drift (``description``
    and ``invocation``). A name declared more than once is itself a
    divergence: the per-name comparison can only keep one row per name,
    so a duplicate row could otherwise hide uncompared content behind
    its twin. It also recomputes the digest of *declaration*'s own
    rows and reports a mismatch: a served declaration whose digest does not
    correspond to its rows is itself a divergence. Propagates
    :class:`CapabilityRegistryUnavailable` when the registry cannot be read —
    an unreadable registry is a failure, never a pass. Pass the same
    ``tool_names`` scope the declaration was generated with (None = the whole
    registry).
    """
    live = generate_declaration(registry, tool_names)
    declared = {row.name: row for row in declaration.rows}
    current = {row.name: row for row in live.rows}
    divergences = []
    declared_counts: dict[str, int] = {}
    for row in declaration.rows:
        declared_counts[row.name] = declared_counts.get(row.name, 0) + 1
    for name in sorted(declared_counts):
        if declared_counts[name] > 1:
            divergences.append(
                f"tool {name!r}: name is declared {declared_counts[name]} "
                f"times in the declaration (duplicate rows are a divergence)")
    for name in sorted(declared):
        if name not in current:
            divergences.append(
                f"declared tool {name!r} is not in the effective registry")
    for name in sorted(current):
        if name not in declared:
            divergences.append(
                f"registered tool {name!r} is missing from the declaration")
    for name in sorted(declared.keys() & current.keys()):
        old, new = declared[name], current[name]
        if old.available != new.available:
            divergences.append(
                f"tool {name!r}: availability changed "
                f"(declared available={old.available}, registry now {new.available})")
        if old.check_fn != new.check_fn or old.requires_env != new.requires_env:
            divergences.append(
                f"tool {name!r}: gates changed "
                f"(declared check_fn={old.check_fn!r}, requires_env={list(old.requires_env)!r}; "
                f"registry now check_fn={new.check_fn!r}, "
                f"requires_env={list(new.requires_env)!r})")
        if old.toolset != new.toolset:
            divergences.append(
                f"tool {name!r}: toolset changed "
                f"(declared {old.toolset!r}, registry now {new.toolset!r})")
        if old.schema_fingerprint != new.schema_fingerprint:
            divergences.append(
                f"tool {name!r}: schema fingerprint changed "
                f"(declared {old.schema_fingerprint}, registry now {new.schema_fingerprint})")
        if old.description != new.description:
            divergences.append(
                f"tool {name!r}: description changed "
                f"(declared {old.description!r}, registry now {new.description!r})")
        if old.invocation != new.invocation:
            divergences.append(
                f"tool {name!r}: invocation changed "
                f"(declared {old.invocation!r}, registry now {new.invocation!r})")
    recomputed_digest = _sha256_text(
        _canonical_json([row.to_dict() for row in declaration.rows]))
    if declaration.digest != recomputed_digest:
        divergences.append(
            f"declaration digest does not match its rows "
            f"(declared {declaration.digest}, recomputed {recomputed_digest})")
    return divergences


def assert_correspondence(registry, declaration: CapabilityDeclaration,
                          tool_names=None) -> None:
    """Fail-closed drift check: raise on ANY divergence from the live registry."""
    divergences = verify_correspondence(registry, declaration, tool_names)
    if divergences:
        raise CapabilityCorrespondenceError(divergences)
