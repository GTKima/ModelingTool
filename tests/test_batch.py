# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import sys
from pathlib import Path
from unittest.mock import Mock
import pytest
import painter_batch as runner


@pytest.fixture
def batch(tmp_path, monkeypatch):
    # No Painter connection in this suite. Fail if any MCP call escapes the fixture.
    for name in ("MESH", "PROJECT", "RESOURCE", "EXPORT"):
        monkeypatch.setenv("SP_MCP_"+name+"_ROOTS", str(tmp_path))
    spec = {"asset": "Chair", "project": "Chair.spp", "texture_set": "M_Chair",
            "texture_resolution": 4096, "verify_relief": ["carving"]}
    filename = tmp_path / "asset.json"
    filename.write_text(json.dumps(spec), "utf8")
    b = runner.PainterBatch(filename)
    b.ops = Mock(spec=runner.PainterOperations)
    b.remote = None
    b.state = dict(path=str(b.project), ready=True, texture_set="M_Chair", baked_normal="resource://norm",
                   normal_mixing="Combine", normal_mixing_raw="DataBlendingMode_NM_Combine")
    b.ops.inspect_paint_context.return_value = b.state
    b.ops.open_project.return_value = {"texture_sets": ["M_Chair"], "path": str(b.project)}
    b.regions = Mock(return_value=[dict(uid=2, name="carving", height="h", mask="m")])
    b.export = Mock(side_effect=lambda loc: {
        key: {"sha256": "diff" if key == "Normal_DX" and loc.name == "off" else "same"}
        for key in runner.MAP_SUFFIXES})
    return b


def test_restore_from_cube(batch):
    batch.texture_set = "Wood"
    batch.reopen()
    assert batch.texture_set == "M_Chair"
    batch.ops.open_project.return_value = {"texture_sets": ["Wood"]}
    with pytest.raises(ValueError, match="M_Chair"):
        batch.reopen()


def test_recheck_only_reads(batch, monkeypatch):
    batch.ops.inspect_paint_context.side_effect = [
        {"ready":False, "reason":"busy"}, {"ready":False, "reason":"stack_unavailable"}, batch.state]
    monkeypatch.setattr(runner.time, "sleep", lambda _:None)
    assert batch.check_context("after_bake")["ready"]
    assert batch.calls == ["inspect_paint_context"]*3
    batch.ops.inspect_paint_context.assert_called_with(texture_set="M_Chair")


@pytest.mark.parametrize("override,match", [
    (dict(normal_mixing="Replace", normal_mixing_raw="DataBlendingMode_NM_Replace"),"Combine"),
    (dict(baked_normal=None), "baked Normal"), (dict(path="Other.spp"), "differs"),
    (dict(texture_set="Wood"), "differs"), (dict(ready=False,reason="no_project"),"no_project")])
def test_block_wrong_context_before_writes(batch,override,match):
    batch.state.update(override)
    with pytest.raises(RuntimeError, match=match):
        batch.apply()
    assert batch.calls == ["inspect_paint_context"]


def test_unavailable_stack_times_out_without_ui(batch, monkeypatch):
    batch.state.update(ready=False,reason="stack_unavailable")
    monkeypatch.setattr(runner.time, 'monotonic', Mock(side_effect=[0,16]))
    with pytest.raises(RuntimeError,match="stack_unavailable"):
        batch.verify(batch.root)
    assert batch.calls == ["inspect_paint_context"]


@pytest.mark.parametrize("mode",["Combine",None])
def test_report_keeps_mixing_distinct_from_relief(batch,monkeypatch,mode):
    batch.state.update(normal_mixing=mode,normal_mixing_raw=mode)
    batch.open = Mock()
    monkeypatch.setattr(runner, "PainterBatch", lambda _:batch)
    monkeypatch.setattr(sys, "argv", ["painter_batch.py","verify",str(batch.root/"asset.json"), "report"])
    assert runner.main()==0
    r=json.loads((batch.root/"report"/"report.json").read_text("utf8"))
    assert r["relief_changes_normal"] and all(r["equal_after_reopen"].values())
    assert [i["stage"] for i in r["paint_context"]]==["before_verify","after_reopen"]
    assert r["normal_mixing_verified"] == bool(mode)
    assert ("review_required" in r) == (mode is None)


def test_mode_change_after_reopen(batch):
    batch.ops.inspect_paint_context.side_effect = [
        batch.state, {**batch.state,"normal_mixing":"Replace","normal_mixing_raw":"Replace"}]
    with pytest.raises(RuntimeError, match="Replace"):
        batch.verify(batch.root)
    assert batch.export.call_count == 2


def test_off_export_failure_restores_visibility(batch):
    batch.export.side_effect = [{},RuntimeError("Export failed")]
    with pytest.raises(RuntimeError, match="Export failed"):
        batch.verify(batch.root)
    assert [c.kwargs["visible"] for c in batch.ops.set_layer_properties.call_args_list]==[False,True]
    batch.ops.save_project.assert_not_called()
