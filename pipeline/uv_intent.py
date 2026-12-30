# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Match a Blender FACE attribute to triangulated FBX islands without exporting extra slots."""
import hashlib
from collections import Counter

import bpy
import numpy as np

import qa_common as qa

ATTRIBUTE = "hidden_lowres"


def triangle_uv_charts(indices, uv):
    roots = list(range(len(uv)))

    def find(i):
        while i != roots[i]:
            roots[i] = roots[roots[i]]
            i = roots[i]
        return i

    edges = {}
    for face, corners in enumerate(indices):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if corners[a] > corners[b]:
                a, b = b, a
            key = (corners[a], corners[b], *uv[face, a], *uv[face, b])
            previous = edges.setdefault(key, face)
            roots[find(face)] = find(previous)
    return np.array([find(i) for i in range(len(uv))])


def fingerprint(xyz, uv):
    """Canonical triangles of paired world positions and UV0 corners, independent of indices."""
    values = np.concatenate((xyz, uv), axis=2)
    if not np.isfinite(values).all():
        raise ValueError("Non-finite island coordinates")
    # One grid step is 0.01 mm in world space or 0.000001 in atlas space.
    quantized = np.rint(values * [100000, 100000, 100000, 1000000, 1000000])
    if np.abs(quantized).max() >= 2**62:
        raise ValueError("Island coordinates out of range")
    triangles = sorted(tuple(sorted(map(tuple, tri))) for tri in quantized.astype("<i8").tolist())
    raw = np.asarray(triangles, dtype="<i8").tobytes()
    return "uv0-v1-" + hashlib.sha256(raw).hexdigest()


def source_charts(obj):
    if obj.type != "MESH" or obj.mode != "OBJECT" or obj.modifiers:
        raise ValueError("Use a triangulated export copy in object mode with modifiers applied")
    mesh = obj.data
    if not mesh.polygons or any(len(p.vertices) != 3 for p in mesh.polygons):
        raise ValueError("Triangulate the marked copy before export")
    faces = np.array([tuple(p.vertices) for p in mesh.polygons])
    loops = np.array([tuple(p.loop_indices) for p in mesh.polygons])
    uv = np.array([tuple(item.vector) for item in mesh.uv_layers["UV0"].uv], dtype=float)[loops]
    xyz = np.array([tuple(obj.matrix_world @ v.co) for v in mesh.vertices], dtype=float)[faces]
    return triangle_uv_charts(faces, uv), xyz, uv


def mark_hidden(obj, face_indices, enabled=True):
    """Mark entire connected UV0 islands touched by source faces. Caller saves the working copy."""
    charts, xyz, uv = source_charts(obj)
    indexes = list(face_indices)
    if not indexes or any(type(i) is not int or not 0 <= i < len(charts) for i in indexes):
        raise ValueError("Supply valid source triangle indices")
    if obj.data.users != 1 or type(enabled) is not bool:
        raise ValueError("Mark only a single-user working mesh with a boolean flag")
    attr = obj.data.attributes.get(ATTRIBUTE)
    if attr is None:
        attr = obj.data.attributes.new(name=ATTRIBUTE, type="BOOLEAN", domain="FACE")
    if attr.domain != "FACE" or attr.data_type != "BOOLEAN":
        raise ValueError("hidden_lowres must be a boolean FACE attribute")
    result = []
    for chart in sorted(set(charts[indexes])):
        members = np.flatnonzero(charts == chart)
        for i in members:
            attr.data[int(i)].value = enabled
        result.append(fingerprint(xyz[members], uv[members]))
    return result


def source_markers(spec, root):
    """Read an isolated, saved source snapshot before resetting to the FBX import scene."""
    config = spec.get("uv_intent_source")
    if config is None:
        return Counter()
    if not isinstance(config, dict) or set(config) != {"blend", "object"}:
        raise ValueError("uv_intent_source needs blend and object")
    path = qa.local(root, config["blend"], ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    obj = bpy.context.scene.objects.get(config["object"])
    if obj is None:
        raise ValueError("Marked export object missing from source scene")
    charts, xyz, uv = source_charts(obj)
    attr = obj.data.attributes.get(ATTRIBUTE)
    if attr is None:
        return Counter()
    if attr.domain != "FACE" or attr.data_type != "BOOLEAN":
        raise ValueError("Invalid hidden_lowres attribute")
    flags = np.array([item.value for item in attr.data], dtype=bool)
    marked = Counter()
    for chart in np.unique(charts[flags]):
        members = np.flatnonzero(charts == chart)
        if not flags[members].all():
            raise ValueError("Mark whole UV0 islands only")
        marked[fingerprint(xyz[members], uv[members])] += 1
    return marked
