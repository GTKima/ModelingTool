# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Offline regressions for Painter revisions. No application connection."""
from pathlib import Path
from unittest.mock import Mock

import pytest

import painter_batch as pb
import painter_checks as checks
import qa_common as qa


@pytest.fixture
def batch(tmp_path, monkeypatch):
    manifest = tmp_path / "asset.json"
    qa.write(manifest, dict(asset="Desk", texture_set="M_Desk", project="new.spp",
                            mesh="game.fbx", texture_resolution=2048, fresh_bake=True,
                            verify_relief=[], layers=[
                                dict(name="base", channels={"BaseColor":{"image":"a.png"}}),
                                dict(name="wear", channels={"BaseColor":{"image":"b.png"}},
                                     mask="m.png")]))
    for purpose in ("MESH", "PROJECT", "RESOURCE", "EXPORT"):
        monkeypatch.setenv("SP_MCP_"+purpose+"_ROOTS", str(tmp_path))
    monkeypatch.setattr(pb, "PainterRemote", Mock())
    b = pb.PainterBatch(manifest)
    b.ops = Mock(spec=pb.PainterOperations)
    b.ops.inspect_paint_context.return_value = dict(ready=True, path=str(b.project),
                                                     texture_set=b.texture_set, needs_saving=False)
    b.ops.open_project.return_value = dict(texture_sets=[b.texture_set],
                                          mesh_file_path=str(tmp_path/"game.fbx"))
    b.ops.create_layer_recipe.return_value = {"nodes":[dict(name="wear",uid=2),dict(name="base",uid=1)]}
    b.resource = lambda key: key
    b.ops.get_fill_sources.side_effect = lambda uid: {"channels":{
        "BaseColor":{"resource_url":{1:"a.png",2:"b.png"}[uid]}}}
    b.ops.insert_mask_effect.return_value = dict(effects=[dict(uid=3)])
    b.mask_source = Mock(return_value="m.png")
    b.tree = [dict(name="wear",uid=2,visible=True,mask=dict(enabled=True,
              effects=[dict(uid=3,visible=True,type="FillEffectNode")])),
              dict(name="base",uid=1,visible=True)]
    b.snapshot = Mock(return_value=b.tree)
    return b


def test_manifest_to_connector_order(batch):
    batch.snapshot.side_effect = [[],batch.tree]
    assert batch.apply()["layers_authored"] == ["base","wear"]
    recipe = batch.ops.create_layer_recipe.call_args.kwargs["recipe"]
    assert [item["name"] for item in recipe] == ["wear","base"]


@pytest.mark.parametrize("problem", ["order","mask","resource","hidden"])
def test_stack_mismatch_blocks_save(batch,problem):
    if problem == "order":
        batch.tree.reverse()
    elif problem == "mask":
        batch.tree[0]["mask"]["enabled"] = False
    elif problem == "resource":
        batch.resources["a.png"] = "other.png"
    else:
        batch.tree[0]["visible"] = False
    with pytest.raises(RuntimeError):
        batch.verify(batch.root)
    batch.ops.save_project.assert_not_called()


def test_no_wear_or_export_failure_restores_layer(batch):
    batch.export = Mock(return_value={"BaseColor":{"sha256":"same"}})
    with pytest.raises(RuntimeError, match="no effect"):
        batch.verify(batch.root)
    assert [c.kwargs["visible"] for c in batch.ops.set_layer_properties.call_args_list] == [False,True]
    batch.ops.save_project.assert_not_called()


@pytest.mark.parametrize("drift", [False,True])
def test_saved_references_are_strict(batch,drift):
    batch.project.write_bytes(b"saved")
    def export(path):
        if path.name in ("diagnostic","on","reopened"):
            assert batch.ops.open_project.call_count == ["diagnostic","on","reopened"].index(path.name)+1
            if path.name == "reopened":
                assert batch.context_checks[-1]["stage"] == "after_reopen"
                assert batch.ops.save_project.call_count == 1
        return {k:{"sha256":"different" if (path.name=="isolated_00" or
                (drift and path.name=="reopened" and k=="Normal_DX")) else "same"} for k in qa.MAPS}
    batch.export = export
    result = batch.verify(batch.root)
    assert result["equal_after_reopen"]["Normal_DX"] is (not drift)
    assert result["stack_order_verified"] and result["reference_mode"] == "two_saved_loads"
    assert list(result["isolated"]) == ["wear"]
    batch.ops.save_project.assert_called_once()


def test_temporary_bake_hash_is_required(batch):
    spec = {**batch.spec, "approved_uv0":{"stacks":[{"reason":"approved"}]}}
    fbx = batch.root/"copy.fbx"
    fbx.write_bytes(b"bake")
    report = batch.root/"mesh.json"
    record = dict(sha256="game",bake_copy=dict(file=fbx.name,sha256=qa.digest(fbx),
                                               game_sha256="game",duplicate_charts=1))
    assert checks.bake_path(batch.root,report,record,spec)==fbx
    fbx.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Incorrect bake"):
        checks.bake_path(batch.root,report,record,spec)
    with pytest.raises(ValueError, match="Missing checked"):
        checks.bake_path(batch.root,report,{},spec)


@pytest.mark.parametrize("problem", ["bake","lost","ok"])
def test_restore_after_stack_bake(batch,monkeypatch,problem):
    game = batch.root/"game.fbx"
    game.write_bytes(b"game")
    batch.bake_mesh = batch.root/"temp.fbx"
    batch.bake_mesh.write_bytes(b"temporary")
    batch.bake_record = dict(game_sha256=qa.digest(game),sha256=qa.digest(batch.bake_mesh))
    reload = Mock()
    monkeypatch.setattr(checks,"reload_mesh",reload)
    maps = {k:k for k in ["Normal","WorldSpaceNormal","AO","Curvature","Position","Thickness"]}
    monkeypatch.setattr(checks,"assigned",Mock(side_effect=[maps,{} if problem=="lost" else maps]))
    batch.bake = Mock(return_value={"bake_performed":True})
    if problem=="bake":
        batch.bake.side_effect = RuntimeError("failed bake")
    if problem=="ok":
        assert batch.bake_stacked(game)["restored_mesh"] == str(game)
        batch.ops.save_project.assert_called_once()
    else:
        with pytest.raises(RuntimeError):
            batch.bake_stacked(game)
        batch.ops.save_project.assert_not_called()
    batch.bake.assert_called_once_with(temporary=True)
    assert [c.args[1:] for c in reload.call_args_list] == [(game,batch.bake_mesh),(batch.bake_mesh,game)]


@pytest.mark.parametrize("problem", ["wrong_path","bad_hash","busy","bad_report","no_report","diff","ok"])
def test_protect_previous_session(batch,problem):
    path = batch.root/"old.spp"
    path.write_bytes(b"original")
    previous = batch.root/"prior.json"
    maps = {k:{"sha256":"same"} for k in qa.MAPS}
    qa.write(previous,dict(qa.finish(qa.begin("painter")),project=str(path),
                           project_sha256=qa.digest(path),asset="Desk",texture_set=batch.texture_set,
                           success=problem!="bad_report",exports={"reopened":maps}))
    batch.previous_report = None if problem=="no_report" else previous
    if problem=="bad_hash":
        path.write_bytes(b"new")
    batch.ops.inspect_paint_context.return_value = dict(path="other.spp" if problem=="wrong_path" else str(path),
                     ready=problem!="busy",needs_saving=True,texture_set=batch.texture_set)
    def backup(output_path,mode):
        assert mode=="Full"
        Path(output_path).write_bytes(b"unsaved")
        return dict(original_unchanged=True,original_project=str(path))
    batch.ops.save_project_copy.side_effect = backup
    batch.export = Mock(return_value=maps if problem!="diff" else {**maps,"ORM":{"sha256":"other"}})
    if problem == "ok":
        result = checks.previous(batch,path,batch.root)
        assert all(result["export_matches"].values()) and result["dirty"]
    else:
        with pytest.raises((ValueError,RuntimeError)):
            checks.previous(batch,path,batch.root)
    if problem in ("ok","diff"):
        assert (batch.root/"unsaved_session.spp").read_bytes() == b"unsaved"
        assert qa.read(batch.root/"preserved.json")["export_matches"]["ORM"] == (problem=="ok")
    else:
        batch.ops.save_project_copy.assert_not_called()
    batch.ops.create_project.assert_not_called()
    batch.ops.save_project.assert_not_called()
