# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Blender-side geometry checks for external baking sources, in world metres."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import qa_common as qa


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    triangles, names, faces = [], [], []
    for obj in objects:
        obj.data.calc_loop_triangles()
        pts = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
        face = np.array([tuple(t.vertices) for t in obj.data.loop_triangles])
        faces.extend(face)
        triangles.extend(pts[face])
        names.extend([obj.name] * len(face))
    if not triangles or not np.isfinite(triangles).all():
        raise ValueError(f"Empty or invalid projection source {path.name}")
    return np.asarray(triangles), np.asarray(faces), names


def tree(xyz):
    return BVHTree.FromPolygons(xyz.reshape(-1,3).tolist(),
                                np.arange(xyz.size//3).reshape(-1,3).tolist(), all_triangles=True)


def check_projection(spec, root, xyz, indices, report):
    paths = qa.sources(spec, root)
    if not paths:
        return {"mode": "low_as_high", "external_cage": "not_applicable"}
    cfg = spec["projection"]
    hp, _, names = load(paths["high"])
    high = tree(hp)
    rear = qa.number(cfg.get("rear_m", 0.001))
    limit = qa.number(cfg.get("min_dot", 0), -1, 1)
    normal = np.cross(xyz[:,1]-xyz[:,0], xyz[:,2]-xyz[:,0])
    normal /= np.maximum(1e-20, np.linalg.norm(normal, axis=1)[:,None])
    result = {"rear_m": rear, "objects": sorted(set(names))}
    if "cage" in paths:
        cage, faces, parts = load(paths["cage"])
        if len(set(parts)) != 1 or not np.array_equal(indices, faces):
            raise ValueError("Cage must match low-poly triangle and vertex order")
        result["mode"] = "custom_cage"
        outer = tree(cage)
        for key, other in (("low", tree(xyz)), ("high", high)):
            collisions = outer.overlap(other)
            result[key+"_intersections"] = len(collisions)
            if collisions:
                qa.issue(report, "CAGE_INTERSECTION", "Cage intersects "+key, pairs=collisions[:12])
        crossed = [(i,j) for i,j in outer.overlap(outer)
                   if i < j and not set(faces[i]).intersection(faces[j])]
        if crossed:
            qa.issue(report, "CAGE_SELF", "Cage self-intersects", pairs=crossed[:12])
        if (np.einsum("ijk,ik->ij", cage-xyz, normal) <= 1e-8).any():
            qa.issue(report, "CAGE_OFFSET", "Cage is not outside every low-poly corner")
    else:
        front = qa.number(cfg["front_m"], 1e-8)
        result.update(mode="distance", front_m=front)
        cage = xyz + normal[:,None,:]*front
    targets = cfg.get("targets", {})
    if not isinstance(targets, dict) or any(
            str(k) != str(int(k)) or not 0 <= int(k) < len(xyz) or name not in names for k,name in targets.items()):
        raise ValueError("Expected low triangle IDs mapped to high FBX object names")
    if len(set(names)) > 1 and len(targets) != len(xyz):
        qa.issue(report, "PROJECTION_TARGETS", "Map each low face to its intended high object", "REVIEW")
    weights = [[1/3]*3, [.8,.1,.1], [.1,.8,.1], [.1,.1,.8]]
    count = cfg.get("samples", 4)
    if count not in (1,4):
        raise ValueError("samples must be 1 or 4 per face")
    errors = {"miss": [], "neighbour": [], "backface": []}
    for face,(lo,outer_tri) in enumerate(zip(xyz,cage)):
        for w in weights[:count]:
            start, end = np.dot(w,outer_tri), np.dot(w,lo)
            direction = Vector(end-start)
            length = direction.length
            direction.normalize()
            hit, n, idx, _ = high.ray_cast(Vector(start), direction, length+rear)
            if hit is None:
                key = "miss"
            elif targets.get(str(face), names[idx]) != names[idx]:
                key = "neighbour"
            elif -n.dot(direction) < limit:
                key = "backface"
            else:
                continue
            errors[key].append(dict(face=face, position_m=end.tolist(),
                                    actual=names[idx] if idx is not None else None))
    result["rays"] = len(xyz)*count
    for key, entries in errors.items():
        result[key] = len(entries)
        if entries:
            qa.issue(report, "PROJECTION_"+key.upper(), f"{len(entries)} projection rays: {key}",
                     "REVIEW" if key == "backface" else "FAIL", examples=entries[:12])
    return result
