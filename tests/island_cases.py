# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Use real BLEND and FBX snapshots. The higher cube covers the upper face of the lower one."""
from copy import deepcopy

import bpy
import numpy as np

from uv_intent import mark_hidden, fingerprint
from waivers import density, inspection
import qa_common as qa


def fixture(dst, name, *, cover=True, reorder=False, shift_uv=False, shift_body=False,
            marked=True, low=(0, 1), tiny=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sides = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    vertices, faces = [], []
    for z in ([0, .65 if reorder else .6] if cover else [0]):
        x0 = .8 if shift_body and not z else 0.
        vertices.extend((x0+x*.25,y*.25,z+s*.25) for s in (-1,1)
                        for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)))
    for k in range(12 if cover else 6):
        for tri in ((0,1,2),(0,2,3)):
            faces.append((k, tri, [sides[k%6][j]+8*(k//6) for j in tri]))
    if reorder:
        vertices.reverse()
        faces = [(k,t,[len(vertices)-1-i for i in f]) for k,t,f in reversed(faces)]
    mesh=bpy.data.meshes.new("Marked")
    mesh.from_pydata(vertices,[],[f for k,t,f in faces])
    obj=bpy.data.objects.new("SM_Crate",mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    mesh.materials.append(bpy.data.materials.new("M_Crate"))
    for channel in ("UV0","UV1"):
        uv=mesh.uv_layers.new(name=channel)
        for poly,(idx,tri,_) in zip(mesh.polygons,faces):
            size=.125
            x=.125+.25*(idx%4)
            y=.125+.25*(idx//4)
            if channel=="UV0" and idx in low:
                size=.03125 if tiny else .0625
                if idx==0 and shift_uv:
                    x+=.01
            for li,j in zip(poly.loop_indices,tri):
                u,v=((-1,-1),(1,-1),(1,1),(-1,1))[j]
                uv.data[li].uv=(x+u*size/2,y+v*size/2)
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True
    mesh.update()
    bpy.context.view_layer.update()
    marks = {}
    if marked:
        for k in low:
            index=next(i for i,(idx,t,f) in enumerate(faces) if idx==k)
            key,=mark_hidden(obj,[index])
            marks[k]=key
        assert sum(item.value for item in mesh.attributes["hidden_lowres"].data)==2*len(low)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/(name+".blend")))
    bpy.ops.export_scene.fbx(filepath=str(dst/(name+".fbx")),use_selection=True,use_tspace=True,
                             use_triangles=True,bake_anim=False,mesh_smooth_type="FACE")
    dims=np.ptp(vertices, axis=0).tolist()
    return dict(asset="Crate", mesh=name+".fbx", texture_resolution=4096,triangle_budget=24,
                texture_set="M_Crate",project="Crate.spp",verify_relief=[],
                uv_intent_source=dict(blend=name+".blend",object="SM_Crate"),
                overall=dict(dims=dims,tol=.001),texel_density_px_cm=10.24,
                inspection=dict(interaction="static",views=["top"],closest_m=1.5),
                approved_uv0=dict(waivers=[dict(fingerprint=key,reason=("Underside" if i==0 else "Under lid"),
                                                min_px_cm=4.0) for i,key in marks.items()]))


def run(dst,check):
    # The fingerprint is invariant to ordering and sub-grid export noise.
    xyz=np.array([[[0.,0,0],[1,0,0],[0,1,0]],[[1,0,0],[1,1,0],[0,1,0]]])
    uv=xyz[:,:,:2]/4
    fp=fingerprint(xyz,uv)
    assert fp==fingerprint(xyz[::-1,::-1]+1e-8,uv[::-1,::-1]+1e-8)
    assert fp!=fingerprint(xyz,uv[:,::-1])
    assert fp!=fingerprint(xyz+.001,uv)
    base=fixture(dst,"covered")
    passed=check("covered",base,None)
    assert len(passed["materials"])==1
    uv0=passed["uv"]["UV0"]
    assert uv0["density_counts"]==dict(passed=10,waived=2,review=0,failed=0)
    assert len(uv0["waived"])==2
    assert all(i["visibility"]["rays"] and not i["visibility"]["hits"] and
               abs(i["px_cm"]-5.12)<.001 and i["min_px_cm"]==4 for i in uv0["waived"])
    assert abs(uv0["regular_density_px_cm"]-10.24)<.001 and uv0["overall_density_px_cm"]<10
    changed=fixture(dst,"reordered",reorder=True)
    changed["approved_uv0"]=base["approved_uv0"]
    new=check("reordered",changed,None)
    assert new["sha256"]!=passed["sha256"]
    assert {i["id"] for i in new["uv"]["UV0"]["waived"]}.isdisjoint({0,2})
    # A real edit to one island only expires that one.
    shifted=fixture(dst,"uv_changed",shift_uv=True)
    shifted["approved_uv0"]=base["approved_uv0"]
    data=check("uv_changed",shifted,"UV_APPROVAL_EXPIRED")
    assert [r["reason"] for r in data["uv"]["UV0"]["waived"]]==["Under lid"]
    # Identical island geometry and UVs. Only the external blocker disappeared.
    opened=fixture(dst,"uncovered",cover=False)
    opened["approved_uv0"]=base["approved_uv0"]
    data=check("uncovered",opened,"TD_VISIBLE")
    rows=data["uv"]["UV0"]["islands"]
    assert rows[0]["density_status"]=="waived" and rows[1]["density_status"]=="failed"
    assert rows[1]["visibility"]["max_visible_fraction"]>.99
    assert not any(i["code"]=="UV_APPROVAL_EXPIRED" for i in data["issues"])
    # Moving the actual geometry invalidates its old approval. Even a fresh mark is insufficient.
    moved=fixture(dst,"moved",shift_body=True)
    check("moved_stale",dict(moved,approved_uv0=base["approved_uv0"]),"UV_APPROVAL_EXPIRED")
    check("moved_visible",moved,"TD_VISIBLE")
    unmarked=fixture(dst,"unmarked",marked=False)
    check("unmarked",dict(unmarked,approved_uv0=base["approved_uv0"]),"TD_UNMARKED")
    check("too_low",fixture(dst,"below_floor",tiny=True),"TD_MINIMUM")
    for mode in ("carry","rotate","inventory"):
        spec=deepcopy(base)
        spec["inspection"]["interaction"]=mode
        doc=check("mode_"+mode,spec,"TD_VISIBLE")
        assert len(doc["inspection"]["views"])==6
    for key in ("moving_parts","glass"):
        spec=deepcopy(base)
        spec["inspection"][key]=True
        assert check(key,spec,"TD_VIEW_REVIEW")["uv"]["UV0"]["density_counts"]["review"]==2
    for field in ("reason","min_px_cm"):
        spec=deepcopy(base)
        del spec["approved_uv0"]["waivers"][0][field]
        check("missing_"+field,spec,"MESH_ERROR")
    check("legacy",dict(base,approved_uv0={"sha256":passed["sha256"],"density":{"0":5.12}}),"MESH_ERROR")
    # Signed view axes. The same downward-facing underside is exposed from below.
    below=deepcopy(base)
    below["inspection"]["views"]=["bottom"]
    check("bottom_allowed",below,"TD_VISIBLE")
    no_profile=deepcopy(base)
    del no_profile["inspection"]["closest_m"]
    check("unset_distance",no_profile,"TD_VIEW_REVIEW")
    dup=deepcopy(base)
    dup["approved_uv0"]["waivers"]*=2
    check("duplicates",dup,"MESH_ERROR")
    # One small visible triangle is less than 10% of the claimed area. Require human review.
    tri=np.array([[[0,0,0],[1,0,0],[0,1,0]],[[2,0,0],[2.1,0,0],[2,.1,0]],
                  [[-1,-1,.2],[3,-1,.2],[-1,3,.2]]],dtype=float)
    tri[2]=[[-1,-1,.2],[1.8,-1,.2],[-1,2.9,.2]]
    rows=[dict(id=0,px_cm=5,area_m2=.505,uv_area=.01,delta_pct=-50),
          dict(id=2,px_cm=10,area_m2=1.,uv_area=.0625,delta_pct=0)]
    report=qa.begin("mesh")
    details=density(rows,[np.array([0,1]),np.array([2])],tri,np.array([.5,.005,1.]),
                    ["test","other"],{0:dict(reason="Small gap",min_px_cm=4)},
                    {"test":1,"other":0},inspection(dict(inspection=dict(
                        interaction="static",views=["top"],closest_m=12.0))),
                    dict(texel_density_px_cm=10.,texture_resolution=4000),report)
    assert any(i["code"]=="TD_GLIMPSE" for i in report["issues"]), (report,rows)
    assert details["density_counts"]["review"]==1
    return base
