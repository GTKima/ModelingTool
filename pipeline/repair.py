# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Try one isolated pre-bake correction on a generated static mesh."""
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa
from mesh_qa import triangle_uv_charts
import numpy as np


def repair(source, checked, output):
    if output.exists() or qa.digest(source) != checked["revision"]["mesh"]:
        raise ValueError("Refusing to overwrite a mesh or repair an unchecked revision")
    codes = {i["code"] for i in checked["issues"]}
    if not codes or not codes <= qa.REPAIRABLE:
        raise ValueError("No safe built-in repair for this set of issues")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source), use_custom_normals=True)
    obj, = list(bpy.context.scene.objects)
    mesh = obj.data
    if codes & {"TD_GLOBAL","TD_ISLAND"}:
        layer = mesh.uv_layers[0]
        faces = np.array([tuple(f.vertices) for f in mesh.polygons])
        uv = np.array([p.vector for p in layer.uv]).reshape(-1,3,2)
        charts = triangle_uv_charts(faces,uv)
        for row in checked["uv"]["UV0"]["islands"]:
            group = charts==charts[row["id"]]
            pts = uv[group].reshape(-1,2)
            centre = (pts.max(axis=0)+pts.min(axis=0))*0.5
            uv[group] = centre + (uv[group]-centre)*(row["target_px_cm"]/row["px_cm"])
        for point, new in zip(layer.uv,uv.reshape(-1,2)):
            point.vector = new
    if codes & {"INCONSISTENTLY_WOUND_EDGES","NONPOSITIVE_COMPONENT_VOLUME"}:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    if codes - {"TD_ISLAND","TD_GLOBAL"}:
        corrected = []
        for face in mesh.polygons:
            for i in face.loop_indices:
                n = Vector(mesh.corner_normals[i].vector)
                corrected.append(-n if n.dot(face.normal)<0 else n)
        mesh.normals_split_custom_set(corrected)
    mesh.update()
    bpy.ops.export_scene.fbx(filepath=str(output), object_types={"MESH"}, use_tspace=True,
                             use_triangles=True, bake_anim=False, mesh_smooth_type='FACE')


if __name__ == "__main__":
    old, report, new = map(Path,sys.argv[sys.argv.index("--")+1:])
    repair(old,qa.read(report),new)
