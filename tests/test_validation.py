# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Offline tests only. No test is allowed to contact a running Painter."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import asset_qa
import qa_common as qa
import painter_batch


@pytest.fixture
def bundle(tmp_path,monkeypatch):
    folder = tmp_path/"game"
    folder.mkdir()
    spec = {"mesh":"game/SM_Demo.fbx","project":"demo.spp","asset":"Demo","triangle_budget":12,
            "texture_set":"M_Demo","verify_relief":["detail"],"texture_resolution":512}
    path = tmp_path/"asset.json"
    qa.write(path,spec)
    for name in ["SM_Demo.fbx","Demo.blend"]+[f"T_Demo_{key}.png" for key in qa.MAPS]:
        (folder/name).write_bytes(name.encode())
    project=tmp_path/spec["project"]
    project.write_bytes(b"mock")
    rev=qa.revision(path)
    args=SimpleNamespace(manifest=path,delivery=folder,mesh_report=tmp_path/"mesh.json",
                         painter_report=tmp_path/"paint.json",out=tmp_path/"report",blender="unused")
    args.out.mkdir()
    uv=dict(islands=[{}],charts=1,overall_density_px_cm=10.24,chart_density_min_max_px_cm=[10.24,10.24],
            closest_cross_chart_padding_px=8,overlap_atlas_pct=0)
    m=dict(qa.finish(qa.begin("mesh")),revision=rev,sha256=rev["mesh"],triangles=12,
           topology={"components":1},corner_normals={},projection={"mode":"low_as_high"},
           uv={"UV0":uv,"UV1":uv},limits=spec)
    qa.write(args.mesh_report,m)
    maps={k:{"sha256":qa.digest(folder/f"T_Demo_{k}.png")} for k in qa.MAPS}
    p=dict(qa.finish(qa.begin("painter")),revision=rev,asset="Demo",texture_set="M_Demo",command="run",
           project=str(project),project_sha256=qa.digest(project),mesh_report=qa.digest(args.mesh_report),
           success=True,baked_maps=["AO","Normal"],bake_performed=True,normal_mixing_verified=True,
           relief_changes_normal=True,equal_after_reopen={k:True for k in qa.MAPS},exports={"on":maps,"reopened":maps})
    qa.write(args.painter_report,p)
    def blender(exe,script,log,manifest,delivery,out):
        assert script=="delivery.py"
        qa.write(out,dict(qa.finish(qa.begin("delivery")),revision=rev,images=maps,
                          blend_sha256=qa.digest(folder/"Demo.blend")))
        return 0
    monkeypatch.setattr(asset_qa,"blender",blender)
    return args


def test_good_delivery(bundle):
    assert asset_qa.final(bundle)==0
    report=qa.read(bundle.out/"Asset_QA.json")
    assert len(report["files"])==5
    assert report["summary"]["triangles"]=={"actual":12,"budget":12}


@pytest.mark.parametrize("what",["fbx","png","spp","manifest","missing","extra","failed","stale",
                                 "skipped","combine","height","reopen","not_baked","missing_report",
                                 "incomplete","crash"])
def test_no_false_pass(bundle,what,monkeypatch):
    b=bundle
    p=qa.read(b.painter_report)
    if what=="fbx":
        (b.delivery/"SM_Demo.fbx").write_bytes(b"other")
    if what=="png":
        (b.delivery/"T_Demo_ORM.png").write_bytes(b"other")
    if what=="spp":
        (b.manifest.parent/"demo.spp").write_bytes(b"other")
    if what=="manifest":
        b.manifest.write_text(json.dumps(dict(qa.read(b.manifest),triangle_budget=2)))
    if what=="missing":
        (b.delivery/"T_Demo_BaseColor.png").rename(b.out/"removed.png")
    if what=="extra":
        (b.delivery/"unexpected.txt").touch()
    if what=="failed":
        p["success"]=False
    if what=="stale":
        p["revision"]["mesh"]="old"
    if what=="skipped":
        p["command"]="apply"
    if what=="combine":
        p["normal_mixing_verified"]=False
    if what=="height":
        p["relief_changes_normal"]=False
    if what=="reopen":
        p["equal_after_reopen"]["BaseColor"]=False
    if what=="not_baked":
        p["bake_performed"]=False
    if what=="incomplete":
        del p["baked_maps"]
    if what=="crash":
        monkeypatch.setattr(asset_qa,"blender",lambda *args:1)
    b.painter_report.write_text(json.dumps(p))
    if what=="missing_report":
        b.painter_report=b.out/"missing.json"
    assert asset_qa.final(b)==1
    assert qa.read(b.out/"Asset_QA.json")["status"]=="FAIL"


def test_review_remains_pending(bundle):
    p=qa.read(bundle.painter_report)
    p.update(review_required="Combine",status="REVIEW")
    bundle.painter_report.write_text(json.dumps(p))
    assert asset_qa.final(bundle)==2


@pytest.mark.parametrize("mode",["FAIL","REVIEW","stale","missing"])
def test_painter_never_opens_on_bad_mesh(bundle,mode,monkeypatch):
    b=bundle
    m=qa.read(b.mesh_report)
    if mode=="stale":
        m["revision"]["mesh"]="old"
    elif mode=="missing":
        b.mesh_report=b.out/"missing"
    else:
        m["status"]=mode
    if mode!="missing":
        b.mesh_report.write_text(json.dumps(m))
    ctor=Mock()
    monkeypatch.setattr(painter_batch,"PainterBatch",ctor)
    monkeypatch.setattr(sys,"argv",["painter_batch.py","run",str(b.manifest),"paint",
                                    "--mesh-report",str(b.mesh_report)])
    assert painter_batch.main()==1
    ctor.assert_not_called()
    assert qa.read(b.manifest.parent/"paint/report.json")["painter_operations"]==0


def test_external_cage_paths(bundle,monkeypatch):
    path=bundle.manifest
    spec=qa.read(path)
    spec.update(projection={"high":"high.fbx","cage":"cage.fbx"},fresh_bake=True)
    path.write_text(json.dumps(spec))
    for purpose in ("MESH","PROJECT","RESOURCE","EXPORT","BAKE_MESH"):
        monkeypatch.setenv("SP_MCP_"+purpose+"_ROOTS",str(path.parent))
    monkeypatch.setattr(painter_batch,"PainterRemote",Mock())
    batch=painter_batch.PainterBatch(path)
    batch.ops=Mock()
    batch.ops.inspect_baking.return_value={"texture_sets":[{"mesh_maps":[
        {"usage":k,"resource":"a"} for k in ("AO","Normal")]}]}
    batch.ops.preflight_bake.return_value={"ready":True,"texture_sets":[{
        "low_as_high":False,"high_poly_files":[(path.parent/"high.fbx").as_uri()],
        "cage_mode":"Custom file","cage_file":(path.parent/"cage.fbx").as_uri()}]}
    batch.ops.start_bake.return_value={"job_id":"TEST"}
    batch.ops.get_bake_job.return_value={"job":{"status":"success"},"busy":False}
    assert batch.bake()["bake_performed"]
    assert batch.ops.set_baking_mesh_inputs.call_args.kwargs["low_as_high"] is False
    batch.ops.preflight_bake.return_value["texture_sets"][0]["cage_file"]="wrong"
    with pytest.raises(RuntimeError,match="projection sources"):
        batch.bake()
    assert batch.ops.start_bake.call_count==1
