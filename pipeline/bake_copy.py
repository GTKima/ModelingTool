# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Create a temporary binary FBX for Painter without re-exporting the mesh."""
from itertools import combinations
from collections import defaultdict

import numpy as np
from io_scene_fbx import data_types, encode_bin
from io_scene_fbx.parse_fbx import parse

import qa_common as qa
from uv_intent import triangle_uv_charts


def representatives(pairs, rows):
    # Require a full clique. Never infer a missing approval by transitivity.
    neighbours = defaultdict(set)
    for a, b in pairs:
        neighbours[a].add(b)
        neighbours[b].add(a)
    keys = {r["id"]: r["fingerprint"] for r in rows}
    skipped, keep, visited = set(), [], set()
    for island in sorted(neighbours):
        if island in visited:
            continue
        group = neighbours[island] | {island}
        visited.update(group)
        if any(b not in neighbours[a] for a, b in combinations(group, 2)):
            raise ValueError("Incomplete stack approvals")
        # The same geometry should win even after reordering faces.
        primary = min(group, key=keys.__getitem__)
        keep.append(keys[primary])
        skipped.update(group - {primary})
    return skipped, sorted(set(keep))


def child(node, name):
    result, = [n for n in node.elems if n.id == name]
    return result


def geometry(tree):
    return child(child(tree, b"Objects"), b"Geometry")


def uv_nodes(geo):
    layer, = [n for n in geo.elems if n.id == b"LayerElementUV"
              and child(n, b"Name").props[0] == b"UV0"]
    if (child(layer, b"MappingInformationType").props[0] != b"ByPolygonVertex" or
            child(layer, b"ReferenceInformationType").props[0] != b"IndexToDirect"):
        raise ValueError("Stacked UV0 requires indexed per-corner UVs")
    return child(layer, b"UV").props[0], child(layer, b"UVIndex").props[0]


WRITERS = {getattr(data_types, name): "add_" + name.lower()
           for name in ("BOOL", "CHAR", "INT8", "INT16", "INT32", "INT64", "FLOAT32",
                        "FLOAT64", "BYTES", "STRING", "INT32_ARRAY", "INT64_ARRAY",
                        "FLOAT32_ARRAY", "FLOAT64_ARRAY", "BOOL_ARRAY", "BYTE_ARRAY")}


def encode(node):
    out = encode_bin.FBXElem(node.id)
    for kind, value in zip(node.props_type, node.props, strict=True):
        getattr(out, WRITERS[kind])(value)
    out.elems.extend(encode(n) for n in node.elems)
    return out


def build(source, dest, indices, uv, audit):
    skip, primary = representatives(audit["approved_stacks"], audit["islands"])
    shapes = triangle_uv_charts(indices, uv)
    _, first, inverse = np.unique(shapes, return_index=True, return_inverse=True)
    shifted = np.isin(first[inverse], list(skip))
    if not shifted.any() or shifted.all() or dest.exists():
        raise ValueError("Bad stack selection or bake destination already used")
    tree, version = parse(str(source))
    geo = geometry(tree)
    raw = np.array(child(geo, b"PolygonVertexIndex").props[0]).reshape(-1, 3)
    if (raw[:, 2] >= 0).any():
        raise ValueError("Expected triangulated FBX")
    raw[:, 2] ^= -1
    points, corners = uv_nodes(geo)
    base = np.array(points).reshape(-1, 2)[list(corners)]
    if not np.array_equal(raw, indices) or not np.allclose(
            base, uv.reshape(-1, 2), rtol=0, atol=1e-7):
        raise ValueError("FBX corner order differs from Blender QA")
    # Shared UV indices can straddle several islands. Split only the shifted uses.
    moved = {}
    for corner in np.flatnonzero(np.repeat(shifted, 3)):
        old = corners[corner]
        if old not in moved:
            moved[old] = len(points) // 2
            points.extend([points[2*old] + 1., points[2*old+1]])
        corners[corner] = moved[old]
    encode_bin.write(str(dest), encode(tree), version)
    saved, saved_version = parse(str(dest))
    # Compare the entire expected mesh payload including indices, normals, both
    # tangent frames, materials and UV1. Only UV0 was changed in memory above.
    if saved_version != version or geometry(saved) != geo:
        raise ValueError("Bake FBX changed unexpected geometry data")
    points, corners = uv_nodes(geometry(saved))
    actual = np.array(points).reshape(-1, 2)[list(corners)]
    base[np.repeat(shifted, 3), 0] += 1.
    if not np.allclose(base, actual, rtol=0, atol=1e-7):
        raise ValueError("Bake UV0 must change by exactly one tile on repeats only")
    return dict(file=dest.name, sha256=qa.digest(dest), game_sha256=qa.digest(source),
                representatives=primary, duplicate_charts=len(skip),
                triangles_shifted=int(shifted.sum()), triangles_primary=int((~shifted).sum()))
