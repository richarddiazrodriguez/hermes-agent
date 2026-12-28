"""Tests for the generated capability declaration (Grupo B, RHODIZ IA).

The declaration is GENERATED from the effective registry and verified against
it in both directions; these tests pin that contract: altas, bajas, permission
(check_fn / requires_env) changes, schema changes, registry unavailability
(fail-closed, no cached fallback), correct tool selection (including the
negative) and real invocation through ``registry.dispatch()``.

Each test uses a fresh ``ToolRegistry()`` and synthetic tools registered with
the registry's real pattern, mirroring tests/tools/test_registry.py.
"""

import hashlib
import json
from dataclasses import replace

import pytest

from tools.capability_declaration import (
    CapabilityCorrespondenceError,
    CapabilityRegistryUnavailable,
    assert_correspondence,
    generate_declaration,
    verify_correspondence,
)
from tools.registry import ToolRegistry, invalidate_check_fn_cache


def _handler(args, **kwargs):
    return json.dumps({"ok": True, "echo": args})


def _make_schema(name, properties=None, required=()):
    return {
        "name": name,
        "description": f"A {name}",
        "parameters": {
            "type": "object",
            "properties": properties or {},
            "required": list(required),
        },
    }


def _register(reg, name, toolset="core", **kwargs):
    kwargs.setdefault("schema", _make_schema(name))
    kwargs.setdefault("handler", _handler)
    reg.register(name=name, toolset=toolset, **kwargs)


# A module-level probe so its qualname is stable in the declaration's gate label.
_PROBE_FLAG = {"on": True}


def _flag_probe():
    return _PROBE_FLAG["on"]


class TestGenerateDeclaration:
    def test_rows_cover_registry_sorted(self):
        reg = ToolRegistry()
        _register(reg, "zeta")
        _register(reg, "alpha")
        _register(reg, "mid", toolset="skills")
        decl = generate_declaration(reg)
        assert [row.name for row in decl.rows] == ["alpha", "mid", "zeta"]
        assert decl.rows[1].toolset == "skills"
        assert all(row.available for row in decl.rows)

    def test_deterministic_digest_and_text(self):
        """Same registry state -> same digest and same rendered text, twice and
        across registries built in a different registration order."""
        reg1, reg2 = ToolRegistry(), ToolRegistry()
        _register(reg1, "one")
        _register(reg1, "two", requires_env=["EXAMPLE_KEY"])
        _register(reg2, "two", requires_env=["EXAMPLE_KEY"])
        _register(reg2, "one")
        d1, d2 = generate_declaration(reg1), generate_declaration(reg2)
        assert d1.digest == d2.digest
        assert d1.render_text() == d2.render_text()
        assert generate_declaration(reg1).digest == d1.digest

    def test_row_fields_come_from_the_effective_definition(self):
        reg = ToolRegistry()
        _register(
            reg, "greet",
            schema=_make_schema(
                "greet",
                properties={"who": {"type": "string"}, "loud": {"type": "boolean"}},
                required=("who",)),
            description="Greets by name",
            requires_env=["GREET_KEY"],
            check_fn=_flag_probe)
        _PROBE_FLAG["on"] = True
        invalidate_check_fn_cache()
        row = generate_declaration(reg).rows[0]
        assert row.description == "Greets by name"
        assert row.invocation == "greet(loud?: boolean, who: string)"
        assert row.requires_env == ("GREET_KEY",)
        assert row.check_fn and row.check_fn.endswith("_flag_probe")
        assert "GREET_KEY" in "; ".join(row.gates)
        expected = hashlib.sha256(json.dumps(
            reg.definition_for("greet")["function"],
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")).hexdigest()
        assert row.schema_fingerprint == expected

    def test_dynamic_schema_overrides_are_reflected(self):
        """The fingerprint and invocation come from the definition WITH runtime
        overrides applied (the skill_manage pattern), not the static schema."""
        reg = ToolRegistry()
        _register(
            reg, "dyn",
            dynamic_schema_overrides=lambda: {
                "parameters": {
                    "type": "object",
                    "properties": {"extra": {"type": "string"}},
                    "required": ["extra"],
                }})
        row = generate_declaration(reg).rows[0]
        assert row.invocation == "dyn(extra: string)"
        static_fp = hashlib.sha256(json.dumps(
            {**_make_schema("dyn"), "name": "dyn"},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")).hexdigest()
        assert row.schema_fingerprint != static_fp

    def test_scoped_declaration(self):
        reg = ToolRegistry()
        _register(reg, "a")
        _register(reg, "b")
        decl = generate_declaration(reg, tool_names={"a"})
        assert [row.name for row in decl.rows] == ["a"]
        assert verify_correspondence(reg, decl, tool_names={"a"}) == []
        with pytest.raises(CapabilityRegistryUnavailable):
            generate_declaration(reg, tool_names={"ghost"})

    def test_to_dict_contract(self):
        reg = ToolRegistry()
        _register(reg, "a")
        payload = generate_declaration(reg).to_dict()
        assert payload["format_version"] == 1
        assert payload["digest"]
        (tool,) = payload["tools"]
        assert tool["name"] == "a"
        assert tool["gates"] == {"check_fn": None, "requires_env": []}
        assert tool["available"] is True
        assert len(tool["schema_fingerprint"]) == 64


class TestAltasYBajas:
    def test_alta_appears_and_old_declaration_fails(self):
        reg = ToolRegistry()
        _register(reg, "base")
        before = generate_declaration(reg)
        _register(reg, "nueva")
        divergences = verify_correspondence(reg, before)
        assert any("nueva" in d and "missing" in d for d in divergences)
        after = generate_declaration(reg)
        assert "nueva" in [row.name for row in after.rows]
        assert verify_correspondence(reg, after) == []

    def test_baja_disappears_and_old_declaration_fails(self):
        reg = ToolRegistry()
        _register(reg, "efimera")
        _register(reg, "queda")
        before = generate_declaration(reg)
        reg.deregister("efimera")
        divergences = verify_correspondence(reg, before)
        assert any("efimera" in d and "not in the effective registry" in d
                   for d in divergences)
        after = generate_declaration(reg)
        assert [row.name for row in after.rows] == ["queda"]
        assert verify_correspondence(reg, after) == []


class TestPermissionChanges:
    def test_check_fn_flip_removes_tool_from_surface(self):
        """Permission flip True->False: the tool leaves get_definitions(), the
        old declaration fails verify, the regenerated one marks it unavailable
        with its gate. The registry caches check_fn verdicts (~30 s TTL), so the
        flip is landed through the registry's own post-change hook,
        invalidate_check_fn_cache() — the same hook `hermes tools enable` uses."""
        reg = ToolRegistry()
        _PROBE_FLAG["on"] = True
        _register(reg, "gated", check_fn=_flag_probe)
        invalidate_check_fn_cache()
        before = generate_declaration(reg)
        assert before.rows[0].available is True
        assert "gated" in {d["function"]["name"] for d in reg.get_definitions({"gated"})}

        _PROBE_FLAG["on"] = False
        invalidate_check_fn_cache()
        divergences = verify_correspondence(reg, before)
        assert any("gated" in d and "availability changed" in d for d in divergences)
        after = generate_declaration(reg)
        assert after.rows[0].available is False
        assert reg.get_definitions({"gated"}) == []
        assert verify_correspondence(reg, after) == []

    def test_gate_change_is_detected(self):
        reg = ToolRegistry()
        _register(reg, "plain")
        before = generate_declaration(reg)
        assert before.rows[0].gates == ()
        _register(reg, "plain", requires_env=["NOW_REQUIRED"])
        divergences = verify_correspondence(reg, before)
        assert any("plain" in d and "gates changed" in d for d in divergences)
        assert generate_declaration(reg).rows[0].requires_env == ("NOW_REQUIRED",)


class TestSchemaChanges:
    def test_schema_change_changes_fingerprint(self):
        reg = ToolRegistry()
        _register(reg, "shape")
        before = generate_declaration(reg)
        _register(reg, "shape", schema=_make_schema(
            "shape", properties={"nuevo": {"type": "integer"}}))
        divergences = verify_correspondence(reg, before)
        assert any("shape" in d and "schema fingerprint changed" in d
                   for d in divergences)
        after = generate_declaration(reg)
        assert after.rows[0].schema_fingerprint != before.rows[0].schema_fingerprint
        assert after.rows[0].invocation == "shape(nuevo?: integer)"
        assert verify_correspondence(reg, after) == []


class _ExplodingRegistry:
    """A registry stand-in whose reads fail, as an unavailable registry would."""

    def get_all_entries(self):
        raise RuntimeError("registry backend down")


class _SurfaceExplodingRegistry:
    def get_all_entries(self):
        return []

    def get_definitions(self, names, quiet=False):
        raise RuntimeError("surface backend down")


class TestRegistryUnavailable:
    def test_none_registry_raises(self):
        with pytest.raises(CapabilityRegistryUnavailable):
            generate_declaration(None)

    def test_unreadable_registry_raises(self):
        with pytest.raises(CapabilityRegistryUnavailable):
            generate_declaration(_ExplodingRegistry())
        with pytest.raises(CapabilityRegistryUnavailable):
            generate_declaration(_SurfaceExplodingRegistry())

    def test_no_cached_fallback(self):
        """A declaration generated while the registry was healthy is never
        served as current once the registry breaks: generation reads live or
        raises, and verify against the broken registry fails closed too."""

        class FlakyRegistry:
            def __init__(self):
                self._real = ToolRegistry()
                _register(self._real, "a")
                self.broken = False

            def get_all_entries(self):
                if self.broken:
                    raise RuntimeError("down")
                return self._real.get_all_entries()

            def get_definitions(self, names, quiet=False):
                if self.broken:
                    raise RuntimeError("down")
                return self._real.get_definitions(names, quiet=quiet)

            def definition_for(self, name):
                if self.broken:
                    raise RuntimeError("down")
                return self._real.definition_for(name)

        flaky = FlakyRegistry()
        decl = generate_declaration(flaky)
        flaky.broken = True
        with pytest.raises(CapabilityRegistryUnavailable):
            generate_declaration(flaky)
        with pytest.raises(CapabilityRegistryUnavailable):
            verify_correspondence(flaky, decl)


class TestSelectionAndDispatch:
    def test_exposed_surface_matches_declaration_one_to_one(self):
        reg = ToolRegistry()
        _PROBE_FLAG["on"] = False
        _register(reg, "visible")
        _register(reg, "oculta", check_fn=_flag_probe)
        invalidate_check_fn_cache()
        decl = generate_declaration(reg)
        exposed = {d["function"]["name"]
                   for d in reg.get_definitions({"visible", "oculta"})}
        declared_available = {row.name for row in decl.rows if row.available}
        assert exposed == declared_available == {"visible"}
        by_name = {row.name: row for row in decl.rows}
        assert by_name["oculta"].available is False

    def test_negative_selection_unknown_tool(self):
        """A tool that was never registered is in no declaration, on no exposed
        surface, and cannot be dispatched."""
        reg = ToolRegistry()
        _register(reg, "real")
        decl = generate_declaration(reg)
        assert "fantasma" not in [row.name for row in decl.rows]
        assert reg.get_definitions({"fantasma"}) == []
        result = json.loads(reg.dispatch("fantasma", {}))
        assert "Unknown tool" in result["error"]

    def test_dispatch_invokes_and_result_is_verified(self):
        reg = ToolRegistry()
        _register(reg, "echo_tool", schema=_make_schema(
            "echo_tool", properties={"text": {"type": "string"}}, required=("text",)))
        decl = generate_declaration(reg)
        assert_correspondence(reg, decl)
        result = json.loads(reg.dispatch("echo_tool", {"text": "hola"}))
        assert result == {"ok": True, "echo": {"text": "hola"}}

    def test_assert_correspondence_raises_with_divergences(self):
        reg = ToolRegistry()
        _register(reg, "a")
        decl = generate_declaration(reg)
        _register(reg, "b")
        with pytest.raises(CapabilityCorrespondenceError) as excinfo:
            assert_correspondence(reg, decl)
        assert any("b" in d for d in excinfo.value.divergences)


def _with_rows(decl, rows):
    """A declaration carrying *rows* with its digest honestly recomputed over
    them — the strongest tamper: internally consistent, wrong only against
    the live registry, so only the per-row content checks can catch it."""
    digest = hashlib.sha256(json.dumps(
        [row.to_dict() for row in rows],
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()
    return replace(decl, rows=tuple(rows), digest=digest)


class TestDeclarationContentDrift:
    """F-B1: the drift check also covers the descriptive content served to
    the model (description, invocation) and the declaration's own digest."""

    def test_substituted_digest_is_detected(self):
        reg = ToolRegistry()
        _register(reg, "a")
        decl = generate_declaration(reg)
        tampered = replace(decl, digest="0" * 64)
        divergences = verify_correspondence(reg, tampered)
        assert any("digest" in d for d in divergences)
        with pytest.raises(CapabilityCorrespondenceError):
            assert_correspondence(reg, tampered)

    def test_false_description_in_served_row_is_detected(self):
        reg = ToolRegistry()
        _register(reg, "a", description="La descripción verdadera")
        decl = generate_declaration(reg)
        rows = [replace(decl.rows[0], description="Descripción falsa servida")]
        tampered = _with_rows(decl, rows)
        divergences = verify_correspondence(reg, tampered)
        assert any("a" in d and "description changed" in d for d in divergences)

    def test_false_invocation_in_served_row_is_detected(self):
        reg = ToolRegistry()
        _register(reg, "a")
        decl = generate_declaration(reg)
        assert decl.rows[0].invocation == "a()"
        rows = [replace(decl.rows[0], invocation="a(falso: string)")]
        tampered = _with_rows(decl, rows)
        divergences = verify_correspondence(reg, tampered)
        assert any("a" in d and "invocation changed" in d for d in divergences)

    def test_registry_description_change_is_detected(self):
        """Same schema, new registry-side description: the schema fingerprint
        does not move, yet the drift check must see the description change
        (the regenerated digest does move — it covers the description)."""
        reg = ToolRegistry()
        _register(reg, "doc", description="Descripción original")
        before = generate_declaration(reg)
        _register(reg, "doc", description="Descripción cambiada")
        divergences = verify_correspondence(reg, before)
        assert any("doc" in d and "description changed" in d for d in divergences)
        after = generate_declaration(reg)
        assert after.rows[0].schema_fingerprint == before.rows[0].schema_fingerprint
        assert after.digest != before.digest
        assert verify_correspondence(reg, after) == []


class TestDeclarationDuplicateNames:
    """F-B2: a served declaration carrying the same tool name twice is a
    divergence in itself. The per-name comparison keeps only one row per
    name, so a false twin placed before the honest row used to pass the
    check while render_text() served the false content — with an honestly
    recomputed digest covering the whole sequence. Cardinality is part of
    the contract: the generator emits exactly one row per tool."""

    def _two_tools(self):
        reg = ToolRegistry()
        _register(reg, "alfa")
        _register(reg, "beta", toolset="skills")
        return reg, generate_declaration(reg)

    def test_twin_false_description_first_is_detected(self):
        reg, decl = self._two_tools()
        by_name = {row.name: row for row in decl.rows}
        falsa = replace(by_name["alfa"],
                        description="Descripción falsa servida")
        tampered = _with_rows(decl, [falsa, by_name["beta"], by_name["alfa"]])
        assert "Descripción falsa servida" in tampered.render_text()
        divergences = verify_correspondence(reg, tampered)
        assert any("alfa" in d and "duplicate" in d for d in divergences)
        with pytest.raises(CapabilityCorrespondenceError):
            assert_correspondence(reg, tampered)

    def test_twin_false_invocation_first_is_detected(self):
        reg, decl = self._two_tools()
        by_name = {row.name: row for row in decl.rows}
        falsa = replace(by_name["alfa"], invocation="alfa(falso: string)")
        tampered = _with_rows(decl, [falsa, by_name["beta"], by_name["alfa"]])
        divergences = verify_correspondence(reg, tampered)
        assert any("alfa" in d and "duplicate" in d for d in divergences)

    def test_exact_duplicate_row_is_detected(self):
        """Even a byte-identical twin is rejected: the check compares one
        row per name, so any repetition leaves content outside the
        comparison, whatever the rows contain."""
        reg, decl = self._two_tools()
        by_name = {row.name: row for row in decl.rows}
        tampered = _with_rows(
            decl, [by_name["alfa"], by_name["beta"], by_name["alfa"]])
        divergences = verify_correspondence(reg, tampered)
        assert any("alfa" in d and "duplicate" in d for d in divergences)

    def test_twin_false_last_is_also_flagged_as_duplicate(self):
        reg, decl = self._two_tools()
        by_name = {row.name: row for row in decl.rows}
        falsa = replace(by_name["alfa"],
                        description="Descripción falsa servida")
        tampered = _with_rows(decl, [by_name["alfa"], by_name["beta"], falsa])
        divergences = verify_correspondence(reg, tampered)
        assert any("alfa" in d and "duplicate" in d for d in divergences)
