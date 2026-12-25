"""Run the exact embedded Painter scripts with a minimal public API double."""
import json
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest

from substance_painter_mcp.operations import PainterOperations


class Remote:
    def execute_python_json(self, code, params=None):
        namespace = {"params": params or {}}
        exec(compile(code, "<test-painter>", "exec"), namespace)
        return {"success": True, "data": namespace["result"]}


@pytest.fixture
def painter(monkeypatch):
    ts = NS(name="Wood", get_resolution=lambda: NS(width=4096, height=4096),
            get_mesh_map_resource=Mock(return_value=NS(url=lambda: "resource://project1/normal")))
    stack = NS(material=lambda: ts, name=lambda: "", all_channels=lambda: [])
    ts.all_stacks = lambda: [stack]
    ts.get_stack = lambda: stack
    def lookup(name):
        if name != ts.name:
            raise ValueError("Wrong Texture Set")
        return ts
    modules = {
        "textureset": NS(
            TextureSet=NS(from_name=lookup), all_texture_sets=lambda: [ts],
            MeshMapUsage=NS(Normal=object()),
            get_active_stack=Mock(side_effect=RuntimeError("No active stack")),
            set_active_stack=Mock(side_effect=AssertionError("must not change selection"))),
        "layerstack": NS(get_root_layer_nodes=Mock(return_value=[])),
        "resource": NS(),
        "project": NS(is_open=lambda: True, is_busy=lambda: False, name=lambda: "Asset",
                      file_path=lambda: "Asset.spp", needs_saving=lambda: False),
        "js": NS(evaluate=Mock(return_value="DataBlendingMode_NM_Combine")),
    }
    api = NS(**modules)
    monkeypatch.setitem(sys.modules, "substance_painter", api)
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, "substance_painter." + name, module)
    return PainterOperations(Remote()), api, ts, stack


def test_context_reads_without_activation(painter):
    ops, api, ts, stack = painter
    ts.name = 'Дерево "A"\\n); unexpected();//'
    result = ops.inspect_paint_context(ts.name)
    assert result["ready"] and result["root_layer_count"] == 0
    assert result["normal_mixing"] == "Combine"
    assert result["normal_mixing_raw"] == "DataBlendingMode_NM_Combine"
    assert result["baked_normal"] == "resource://project1/normal"
    api.js.evaluate.assert_called_once_with(
        "alg.texturesets.structure(" + json.dumps(ts.name) + ").additionalNormalMapBlending || null")
    api.layerstack.get_root_layer_nodes.assert_called_once_with(stack)
    api.textureset.get_active_stack.assert_not_called()


def test_missing_map_and_different_mixing(painter):
    ops, api, ts, _ = painter
    ts.get_mesh_map_resource.return_value = None
    api.js.evaluate.return_value = "DataBlendingMode_NM_Replace"
    result = ops.inspect_paint_context("Wood")
    assert result["normal_mixing"] == "Replace"
    assert result["baked_normal"] is None


@pytest.mark.parametrize("response", [None, "", RuntimeError("unsupported")])
def test_unknown_mixing_is_not_combine(painter, response):
    ops, api, _, _ = painter
    api.js.evaluate.side_effect = [response]
    result = ops.inspect_paint_context("Wood")
    assert result["ready"] and result["normal_mixing"] is None
    assert result["normal_mixing_error"]


def test_closed_busy_unavailable(painter):
    ops, api, _, _ = painter
    api.project.is_open = lambda: False
    assert ops.inspect_paint_context("Wood")["reason"] == "no_project"
    api.project.is_open = api.project.is_busy = lambda: True
    assert ops.inspect_paint_context("Wood")["reason"] == "busy"
    api.js.evaluate.assert_not_called()
    api.project.is_busy = lambda: False
    api.layerstack.get_root_layer_nodes.side_effect = RuntimeError("No active stack")
    info = ops.inspect_paint_context("Wood")
    assert not info["ready"] and info["reason"] == "stack_unavailable"


def test_explicit_and_implicit_reads_after_baking(painter):
    ops, api, _, _ = painter
    assert ops.audit_project("Wood")["layer_texture_set"] == "Wood"
    api.textureset.get_active_stack.assert_not_called()
    assert ops.audit_project()["layer_count"] == 0
    assert ops.snapshot_layer_tree()["texture_set"] == "Wood"
    api.textureset.set_active_stack.assert_not_called()


def test_no_guess_or_write_when_selection_missing(painter):
    ops, api, ts, stack = painter
    other = NS(name="Fabric", all_stacks=lambda: [stack], get_resolution=ts.get_resolution)
    api.textureset.all_texture_sets = lambda: [ts, other]
    with pytest.raises(RuntimeError, match="explicitly"):
        ops.audit_project()
    assert ops.audit_project("Wood")["issues"] == []
    with pytest.raises(ValueError, match="Wrong Texture Set"):
        ops.inspect_paint_context("Chair")
    with pytest.raises(ValueError, match="non-empty"):
        ops.inspect_paint_context("  ")
    with pytest.raises(RuntimeError, match="No active stack"):
        ops.create_group("Unexpected")
    api.textureset.get_active_stack.side_effect = RuntimeError("Disconnected")
    with pytest.raises(RuntimeError, match="Disconnected"):
        ops.list_layers()
    api.textureset.get_active_stack.side_effect = None
    api.textureset.get_active_stack.return_value = stack
    assert ops.list_layers()["texture_set"] == "Wood"
