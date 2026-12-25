# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Re-import a static single-mesh FBX and verify the agreed asset parameters."""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np
from io_scene_fbx.parse_fbx import parse


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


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


def nearby_triangles(uv, radius):
    bins = defaultdict(list)
    lo, hi = uv.min(axis=1), uv.max(axis=1)
    subdivisions = 64
    lower = np.floor((lo - radius) * subdivisions).astype(int)
    upper = np.floor((hi + radius) * subdivisions).astype(int)
    pairs = set()
    for i, ((lx, ly), (hx, hy)) in enumerate(zip(lower, upper)):
        for x in range(lx, hx + 1):
            for y in range(ly, hy + 1):
                current = bins[x, y]
                pairs.update((j, i) for j in current)
                current.append(i)
    pairs = np.array(list(pairs), dtype=int)
    a, b = pairs.T
    keep = np.all((lo[a] <= hi[b] + radius) & (lo[b] <= hi[a] + radius), axis=1)
    return a[keep], b[keep]


def positive_overlap(a, b):
    r"""A strictly positive interval on all six separating axes implies area."""
    edges = np.concatenate((np.roll(a, -1, axis=1) - a, np.roll(b, -1, axis=1) - b), axis=1)
    lengths = np.linalg.norm(edges, axis=2)
    perp = np.stack((-edges[..., 1], edges[..., 0]), axis=2)
    perp /= np.maximum(lengths[..., None], 1e-30)
    pa = np.einsum("pvd,ped->pve", a, perp)
    pb = np.einsum("pvd,ped->pve", b, perp)
    intersection = np.minimum(pa.max(axis=1), pb.max(axis=1)) - np.maximum(pa.min(axis=1), pb.min(axis=1))
    return np.all(intersection > 3e-8, axis=1)


def min_point_edge_distance(points, triangle):
    starts = triangle[:, None, :, :]
    edges = np.roll(triangle, -1, axis=1)[:, None, :, :] - starts
    delta = points[:, :, None, :] - starts
    along = (delta * edges).sum(axis=-1) / np.maximum((edges * edges).sum(axis=-1), 1e-30)
    gap = delta - np.clip(along, 0, 1)[..., None] * edges
    return np.sqrt((gap * gap).sum(axis=-1).min(axis=(1, 2)))


def weighted_quantile(values, weights, quantiles):
    sorted_indices = np.argsort(values)
    steps = np.cumsum(weights[sorted_indices]) / weights.sum()
    return np.interp(quantiles, steps, values[sorted_indices]).tolist()


def uv_audit(indices, xyz, uv, resolution, expected_border):
    shapes = triangle_uv_charts(indices, uv)
    projected_areas = abs(cross2(uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0])) / 2
    v1, v2 = xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]
    areas = np.linalg.norm(np.cross(v1, v2), axis=1) / 2
    a, b = nearby_triangles(uv, (expected_border * 2 + 0.25) / resolution)
    overlaps = positive_overlap(uv[a], uv[b])
    between = shapes[a] != shapes[b]
    ca, cb = uv[a[between]], uv[b[between]]
    distances = np.minimum(min_point_edge_distance(ca, cb), min_point_edge_distance(cb, ca))
    if len(distances):
        distances[overlaps[between]] = 0
    vertex_bounds = (uv.min().item(), uv.max().item())
    longest = np.linalg.norm(np.roll(uv, -1, axis=1) - uv, axis=2).max(axis=1)
    altitude = 2 * projected_areas / np.maximum(longest, 1e-30) * resolution

    first = np.linalg.norm(v1, axis=1)
    along = np.sum(v1 * v2, axis=1) / np.maximum(first, 1e-30)
    height = 2 * areas / np.maximum(first, 1e-30)
    first_uv = uv[:, 1] - uv[:, 0]
    second_uv = uv[:, 2] - uv[:, 0]
    matrix_x = first_uv / np.maximum(first[:, None], 1e-30)
    matrix_y = (second_uv - matrix_x * along[:, None]) / np.maximum(height[:, None], 1e-30)
    stretches = np.linalg.svd(np.stack((matrix_x, matrix_y), axis=2), compute_uv=False)
    anisotropy = stretches[:, 0] / np.maximum(stretches[:, 1], 1e-30)
    polygon_density = resolution * np.sqrt(projected_areas / np.maximum(areas, 1e-30)) / 100

    _, chart_index = np.unique(shapes, return_inverse=True)
    chart_uv_areas = np.bincount(chart_index, weights=projected_areas)
    chart_areas = np.bincount(chart_index, weights=areas)
    chart_density = resolution * np.sqrt(chart_uv_areas / chart_areas) / 100
    chart_span = []
    for index in range(len(chart_density)):
        points = uv[chart_index == index].reshape(-1, 2)
        _, singular, axes = np.linalg.svd(points - points.mean(axis=0), full_matrices=False)
        chart_span.append(float(np.ptp(points @ axes[1]) * resolution) if len(singular) > 1 else 0.0)

    bad = np.flatnonzero(overlaps)
    worst = np.argsort(-areas * (anisotropy > 1.6))[:10]
    return {
        "bounds": list(vertex_bounds),
        "edge_border_px": min(vertex_bounds[0], 1 - vertex_bounds[1]) * resolution,
        "charts": len(chart_density),
        "atlas_area_fraction": projected_areas.sum().item(),
        "degenerate_faces": int((projected_areas <= 1e-13).sum()),
        "candidate_pairs_tested": len(a),
        "area_overlap_pairs": len(bad),
        "same_chart_overlap_pairs": int(np.count_nonzero(overlaps & ~between)),
        "overlap_examples": [{"faces": [int(a[i]), int(b[i])], "centres_m": [xyz[a[i]].mean(axis=0).tolist(), xyz[b[i]].mean(axis=0).tolist()]} for i in bad[:14]],
        "closest_cross_chart_padding_px": float(distances.min() * resolution) if len(distances) else None,
        "pairs_under_nominal_padding": int(np.count_nonzero(distances * resolution < expected_border * 2 - 0.1)),
        "target_nominal_padding_px": expected_border * 2,
        "overall_density_px_cm": float(resolution * np.sqrt(projected_areas.sum() / areas.sum()) / 100),
        "chart_density_min_max_px_cm": [float(chart_density.min()), float(chart_density.max())],
        "face_area_weighted_density_p05_p50_p95_px_cm": weighted_quantile(polygon_density, areas, [0.05, 0.5, 0.95]),
        "face_area_weighted_stretch_p50_p95_p99_max": [*weighted_quantile(anisotropy, areas, [0.5, 0.95, 0.99]), float(anisotropy.max())],
        "area_fraction_stretch_over_1p6": areas[anisotropy > 1.6].sum().item() / areas.sum().item(),
        "largest_stretched_faces": [{"centre_m": xyz[i].mean(axis=0).tolist(), "area_m2": float(areas[i]), "stretch": float(anisotropy[i])} for i in worst if anisotropy[i] > 1.6],
        "faces_subpixel_altitude": int((altitude < 1).sum()),
        "charts_under_2px_pca_width": sum(width < 2 for width in chart_span),
        "charts_under_4px_pca_width": sum(width < 4 for width in chart_span),
        "min_chart_pca_width_px": min(chart_span),
    }


def tangent_payload(fbx):
    tree, version = parse(fbx)
    object_branch = next(n for n in tree.elems if n.id == b"Objects")
    geometry = [n for n in object_branch.elems if n.id == b"Geometry"]
    layers = []
    frames = []
    for geo in geometry:
        vectors_by_layer = {}
        normal_indices = None
        for node in geo.elems:
            if node.id not in {b"LayerElementTangent", b"LayerElementBinormal", b"LayerElementNormal", b"LayerElementUV"}:
                continue
            info = {"type": node.id.decode(), "index": node.props[0]}
            for item in node.elems:
                key = item.id.decode()
                if key in ("Name", "MappingInformationType", "ReferenceInformationType"):
                    info[key] = item.props[0].decode() if isinstance(item.props[0], bytes) else item.props[0]
                if key in ("Tangents", "Binormals", "Normals"):
                    vectors = np.asarray(item.props[0], dtype=float).reshape(-1, 3)
                    vectors_by_layer[(key, node.props[0])] = vectors
                    lengths = np.linalg.norm(vectors, axis=1)
                    info["vectors"] = len(vectors)
                    info["finite"] = bool(np.isfinite(vectors).all())
                    info["minimum_length"] = lengths.min().item()
                    info["maximum_length"] = lengths.max().item()
                if key == "NormalsIndex":
                    normal_indices = np.asarray(item.props[0], dtype=int)
            layers.append(info)
        normals = vectors_by_layer["Normals", 0][normal_indices]
        for field, index in list(vectors_by_layer):
            if field != "Tangents":
                continue
            tangents = vectors_by_layer["Tangents", index]
            bitangents = vectors_by_layer["Binormals", index]
            frames.append({
                "uv_index": index,
                "dot_abs_max_nt": float(abs((normals * tangents).sum(axis=1)).max()),
                "dot_abs_max_nb": float(abs((normals * bitangents).sum(axis=1)).max()),
                "dot_abs_max_tb": float(abs((tangents * bitangents).sum(axis=1)).max()),
                "handedness_abs_min": float(abs((np.cross(normals, tangents) * bitangents).sum(axis=1)).min()),
            })
    return {"version": version, "geometries": len(geometry), "layers": layers, "tangent_frames": frames}


def topology(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    seen = set()
    connected_volumes = []
    for face in bm.faces:
        if face in seen:
            continue
        stack = [face]
        seen.add(face)
        volume = 0.0
        count = 0
        while stack:
            current = stack.pop()
            count += 1
            a, b, c = (v.co for v in current.verts)
            volume += a.dot(b.cross(c)) / 6
            for edge in current.edges:
                for neighbor in edge.link_faces:
                    if neighbor not in seen:
                        stack.append(neighbor)
                        seen.add(neighbor)
        connected_volumes.append((count, volume))
    report = {
        "components": len(connected_volumes),
        "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
        "inconsistently_wound_edges": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
        "loose_vertices": sum(not v.link_edges for v in bm.verts),
        "zero_area_faces": sum(f.calc_area() <= 1e-12 for f in bm.faces),
        "nonpositive_component_volume": [item for item in connected_volumes if item[1] <= 0],
    }
    bm.free()
    return report


def inspect(fbx, report_path, spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_custom_normals=True)
    objects = list(bpy.context.scene.objects)
    obj, = (item for item in objects if item.type == "MESH")
    mesh = obj.data
    mesh.calc_loop_triangles()
    loops = np.array([list(face.loops) for face in mesh.loop_triangles])
    indices = np.array([list(face.vertices) for face in mesh.loop_triangles])
    coords = np.array([obj.matrix_world @ vertex.co for vertex in mesh.vertices], dtype=np.float64)
    xyz = coords[indices]
    report = {
        "sha256": hashlib.sha256(fbx.read_bytes()).hexdigest(),
        "objects": [(item.name, item.type) for item in objects],
        "materials": [material.name if material else None for material in mesh.materials],
        "triangles": len(loops),
        "bounds_m": [coords.min(axis=0).tolist(), coords.max(axis=0).tolist()],
        "dimensions_m": np.ptp(coords, axis=0).tolist(),
        "pivot_m": list(obj.location),
        "rotation_degrees": np.degrees(obj.rotation_euler).tolist(),
        "scale": list(obj.scale),
        "topology": topology(mesh),
        "render_uv": next((layer.name for layer in mesh.uv_layers if layer.active_render), None),
        "fbx_payload": tangent_payload(fbx),
    }
    report["uv"] = {}
    settings = ((spec["texture_resolution"], 4), (spec.get("lightmap_resolution", 256), 2))
    for layer, (size, nominal_border) in zip(mesh.uv_layers, settings):
        uv = np.array([item.vector for item in layer.uv], dtype=np.float64)[loops]
        report["uv"][layer.name] = uv_audit(indices, xyz, uv, size, nominal_border)
    findings = []
    technical_checks = (
        (len(objects) == 1, "Expected a single static mesh in the FBX"),
        (obj.name.startswith("UCX_") is False, "Unexpected collision mesh"),
        (len(report["materials"]) == 1 and report["materials"][0], "Expected one assigned material"),
        (report["triangles"] <= spec["triangle_budget"], "Triangle budget exceeded"),
        (np.allclose(report["dimensions_m"], spec["overall"]["dims"], atol=spec["overall"]["tol"], rtol=0),
         "Bounds differ from the approved drawing"),
        (np.allclose(report["pivot_m"], spec.get("pivot_m", [0, 0, 0]), atol=1e-5), "Unexpected pivot"),
        (np.allclose(report["rotation_degrees"], [0, 0, 0], atol=1e-3), "Unapplied rotation"),
        (np.allclose(report["scale"], [1, 1, 1]), "Unapplied scale"),
        (not any(value for name, value in report["topology"].items() if name != "components"),
         "Nonmanifold, invalid or reversed geometry"),
        (list(report["uv"]) == ["UV0", "UV1"] and report["render_uv"] == "UV0", "Expected UV0 and UV1"),
        (len(report["fbx_payload"]["tangent_frames"]) == 2, "Missing FBX tangent frame"),
    )
    findings.extend(message for okay, message in technical_checks if not okay)
    for name, result in report["uv"].items():
        if result["bounds"][0] < -1e-5 or result["bounds"][1] > 1+1e-5 or result["degenerate_faces"]:
            findings.append(f"{name} has invalid coordinates")
        if result["area_overlap_pairs"]:
            findings.append(f"{name} has {result['area_overlap_pairs']} overlaps to review")
    texel_density = report["uv"].get("UV0", {}).get("overall_density_px_cm")
    if texel_density is None or abs(texel_density-spec["texel_density_px_cm"]) > spec.get("texel_tolerance", .10):
        findings.append("UV0 texel density differs from the agreed target")
    report["findings"] = findings
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"triangles": report["triangles"], "dimensions_m": report["dimensions_m"],
                      "uv0_density_px_cm": texel_density, "findings": findings, "report": str(report_path)}))
    if findings:
        raise RuntimeError("FBX QA found issues; see the report")


if __name__ == "__main__":
    path, report, spec_path = map(Path, sys.argv[sys.argv.index("--") + 1:])
    inspect(path, report, json.loads(spec_path.read_text(encoding="utf-8")))
