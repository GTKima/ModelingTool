# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Re-import a static single-mesh FBX and verify the agreed asset parameters."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np
from io_scene_fbx.parse_fbx import parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa
from overlap import measure
from projection import check_projection
from uv_intent import triangle_uv_charts, source_markers
import waivers
import bake_copy


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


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
    pairs = np.array(sorted(pairs), dtype=int).reshape(-1, 2)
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


def uv_audit(indices, xyz, uv, resolution, expected_border, policy, layer, exceptions, report, marked):
    if not np.isfinite(uv).all() or uv.min() < -1e-5 or uv.max() > 1.00001:
        raise ValueError(f"{layer}: UVs outside 0..1 or non-finite")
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
    chart_density = resolution * np.sqrt(chart_uv_areas / np.maximum(chart_areas, 1e-30)) / 100
    chart_span = []
    groups = np.split(np.argsort(chart_index, kind="stable"), np.cumsum(np.bincount(chart_index))[:-1])
    for group in groups:
        points = uv[group].reshape(-1, 2)
        _, singular, axes = np.linalg.svd(points - points.mean(axis=0), full_matrices=False)
        chart_span.append(float(np.ptp(points @ axes[1]) * resolution) if len(singular) > 1 else 0.0)

    bad = np.flatnonzero(overlaps)
    target = qa.number(policy["texel_density_px_cm"], 1e-6)
    tolerance = qa.number(policy.get("island_tolerance_pct", 5), 0, 100)
    stretch = qa.number(policy.get("max_stretch", 1.6), 1)
    over = anisotropy > stretch
    worst = np.argsort(-areas * over)[:10]
    ids = np.array([int(g[0]) for g in groups])
    stack = set()
    if layer == "UV0":
        keys, allowed, stack = waivers.resolve(xyz, uv, groups, ids, exceptions, report)
    total, pair_areas, unexpected, examples = measure(
        uv, a[bad], b[bad], ids[chart_index], stack)
    chart_sizes = dict(zip(ids, chart_uv_areas))
    for x, y in stack:
        size = pair_areas.get((x, y), 0)
        if not size or not all(np.isclose(size, chart_sizes[i], atol=1e-12, rtol=1e-5) for i in (x, y)):
            qa.issue(report, "UV_STACK", f"UV0 stack {x}/{y} is missing or only partially shared")
    if unexpected:
        qa.issue(report, "UV_OVERLAP", f"{layer}: {unexpected} unapproved triangle pairs",
                 faces=examples, layer=layer)
    # Exclude only the approved shared footprint from the padding test.
    if stack:
        stacked = np.array([tuple(sorted((int(x), int(y)))) in stack for x, y in
                            zip(ids[chart_index[a[between]]], ids[chart_index[b[between]]])], dtype=bool)
    else:
        stacked = np.zeros(len(distances), dtype=bool)
    short = (~stacked) & (distances * resolution < expected_border * 2 - 0.01)
    gaps = distances[~stacked] * resolution
    border = min(vertex_bounds[0], 1-vertex_bounds[1]) * resolution
    if short.any() or border < expected_border - 0.01:
        pairs = np.stack((a[between][short], b[between][short]), axis=1)[:10]
        qa.issue(report, "UV_PADDING", f"{layer}: insufficient island or border padding",
                 layer=layer, faces=pairs.tolist(), border_px=border,
                 measured_px=float(gaps.min()) if gaps.size else None, required_px=2*expected_border)
    limits = qa.number(policy.get("stretch_area_pct", 1), 0, 100)
    fraction = float(areas[over].sum() / areas.sum())
    if fraction*100 > limits + 1e-8:
        qa.issue(report, "UV_STRETCH", f"{layer}: {fraction:.2%} of area exceeds {stretch:g}x",
                 "REVIEW", layer=layer, faces=[int(i) for i in worst if over[i]])
    delta = (chart_density / target - 1)*100
    chart_rows = []
    for n, group in enumerate(groups):
        row = {"id": int(ids[n]), "triangles": len(group), "area_m2": float(chart_areas[n]),
               "uv_area": float(chart_uv_areas[n]), "px_cm": float(chart_density[n]),
               "centre_m": xyz[group].mean(axis=(0, 1)).tolist()}
        if layer == "UV0":
            row.update(target_px_cm=float(target), delta_pct=float(delta[n]))
        chart_rows.append(row)
    details = {}
    if layer == "UV0":
        report["density_target_px_cm"] = target
        details = waivers.density(chart_rows, groups, xyz, areas, keys, allowed, marked,
                                  report["inspection"], policy, report)
    return {
        **details,
        "bounds": list(vertex_bounds),
        "edge_border_px": min(vertex_bounds[0], 1 - vertex_bounds[1]) * resolution,
        "charts": len(chart_density), "resolution": resolution,
        "required_border_px": expected_border, "island_tolerance_pct": tolerance if layer=="UV0" else None,
        "islands": chart_rows,
        "overlap_uv_area": total,
        "overlap_px2": total*resolution**2,
        "overlap_atlas_pct": total*100,
        "unapproved_pairs": unexpected,
        "approved_stacks": sorted(stack),
        "stretch_limit": stretch, "stretch_limit_area_pct": limits,
        "area_fraction_over_limit": fraction,
        "atlas_area_fraction": projected_areas.sum().item(),
        "degenerate_faces": int((projected_areas <= 1e-13).sum()),
        "candidate_pairs_tested": len(a),
        "area_overlap_pairs": len(bad),
        "same_chart_overlap_pairs": int(np.count_nonzero(overlaps & ~between)),
        "overlap_examples": [{"faces": [int(a[i]), int(b[i])], "centres_m": [xyz[a[i]].mean(axis=0).tolist(), xyz[b[i]].mean(axis=0).tolist()]} for i in bad[:14]],
        "closest_cross_chart_padding_px": float(gaps.min()) if len(gaps) else None,
        "pairs_under_nominal_padding": int(short.sum()),
        "target_nominal_padding_px": expected_border * 2,
        "overall_density_px_cm": float(resolution * np.sqrt(projected_areas.sum() / areas.sum()) / 100),
        "chart_density_min_max_px_cm": [float(chart_density.min()), float(chart_density.max())],
        "face_area_weighted_density_p05_p50_p95_px_cm": weighted_quantile(polygon_density, areas, [0.05, 0.5, 0.95]),
        "face_area_weighted_stretch_p50_p95_p99_max": [*weighted_quantile(anisotropy, areas, [0.5, 0.95, 0.99]), float(anisotropy.max())],
        "area_fraction_stretch_over_1p6": areas[anisotropy > 1.6].sum().item() / areas.sum().item(),
        "largest_stretched_faces": [{"centre_m": xyz[i].mean(axis=0).tolist(), "area_m2": float(areas[i]), "stretch": float(anisotropy[i])} for i in worst if over[i]],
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
        "non_manifold_vertices": sum(not v.is_manifold for v in bm.verts),
        "bad_vertex_examples": [{"id": v.index, "local_m": list(v.co)} for v in bm.verts if not v.is_manifold][:14],
        "non_manifold_edges": sum(not e.is_manifold for e in bm.edges),
        "inconsistently_wound_edges": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
        "loose_vertices": sum(not v.link_edges for v in bm.verts),
        "zero_area_faces": sum(f.calc_area() <= 1e-12 for f in bm.faces),
        "nonpositive_component_volume": [item for item in connected_volumes if item[1] <= 0],
    }
    bm.free()
    return report


def inspect(fbx, manifest, spec, report, bake_path):
    report["inspection"] = waivers.inspection(spec)
    marked = source_markers(spec, manifest.parent)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_custom_normals=True)
    objects = list(bpy.context.scene.objects)
    obj, = (item for item in objects if item.type == "MESH")
    mesh = obj.data
    if not mesh.polygons or any(len(face.vertices) != 3 for face in mesh.polygons):
        raise ValueError("Triangulate the FBX before QA")
    mesh.calc_loop_triangles()
    loops = np.array([list(face.loops) for face in mesh.loop_triangles])
    indices = np.array([list(face.vertices) for face in mesh.loop_triangles])
    coords = np.array([obj.matrix_world @ vertex.co for vertex in mesh.vertices], dtype=np.float64)
    xyz = coords[indices]
    report.update({
        "sha256": qa.digest(fbx),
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
        "fbx_payload": tangent_payload(str(fbx)),
    })
    report["uv"] = {}
    dots = np.array([mesh.corner_normals[i].vector.dot(face.normal)
                     for face in mesh.polygons for i in face.loop_indices])
    if not np.isfinite(dots).all():
        raise ValueError("Non-finite corner normals")
    report["corner_normals"] = {"min_dot": float(dots.min()), "opposed": int((dots < -1e-4).sum())}
    if dots.min() < -1e-4:
        qa.issue(report, "INVERTED_NORMAL", "Corner normals point behind their faces",
                 faces=np.unique(np.flatnonzero(dots < -1e-4)//3)[:14].tolist())
    elif dots.min() < 1e-4:
        qa.issue(report, "GRAZING_NORMAL", "Check near-tangent shading normals", "REVIEW")
    data = report["fbx_payload"]
    if any("vectors" in v and (not v["finite"] or v["minimum_length"] < 1e-6) for v in data["layers"]):
        qa.issue(report, "BAD_VECTOR", "Non-finite or zero normal, tangent or binormal")
    if any(v["handedness_abs_min"] < 0.9 for v in data["tangent_frames"]):
        qa.issue(report, "TANGENT_FRAME", "Degenerate tangent basis")
    if [uv.name for uv in mesh.uv_layers] != ["UV0", "UV1"] or report["render_uv"] != "UV0":
        qa.issue(report, "UV_CHANNELS", "Expected exactly UV0 (active) and UV1")
    settings = ((spec["texture_resolution"], 4), (spec.get("lightmap_resolution", 256), 2))
    approvals = spec.get("approved_uv0", {})
    if not report["topology"]["zero_area_faces"]:
        for layer, (size, border) in zip(mesh.uv_layers, settings):
            qa.number(size, 1, 65536)
            border = qa.number(spec.get("border_px", {}).get(layer.name, border), 0, size/2)
            uv = np.array([item.vector for item in layer.uv], dtype=np.float64)[loops]
            result = uv_audit(indices, xyz, uv, size, border, spec, layer.name, approvals, report, marked)
            report["uv"][layer.name] = result
            if layer.name == "UV0":
                uv0 = uv
            if result["degenerate_faces"]:
                qa.issue(report, "UV_DEGENERATE", f"{layer.name} has degenerate UV triangles")
    report["approved_uv0"] = approvals
    report["limits"] = {k: spec[k] for k in ("triangle_budget","texture_resolution","texel_density_px_cm","overall")}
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
        (len(data["tangent_frames"]) == 2, "Expected exactly two FBX tangent frames"),
    )
    for (okay, message), code in zip(technical_checks,
            ("OBJECTS","UCX","MATERIAL","BUDGET","BOUNDS","PIVOT","ROTATION","SCALE","TANGENTS"), strict=True):
        if not okay:
            qa.issue(report, code, message)
    for key, count in report["topology"].items():
        if count and key not in ("components", "bad_vertex_examples"):
            qa.issue(report, key.upper(), f"{key}: {count if type(count) is int else len(count)}")
    report["projection"] = check_projection(spec, manifest.parent, xyz, indices, report)
    if not report["issues"] and approvals.get("stacks"):
        report["bake_copy"] = bake_copy.build(fbx, bake_path, indices, uv0, report["uv"]["UV0"])


def main(args):
    fbx, report_path, manifest = [Path(x).resolve() for x in args]
    report = qa.begin("mesh")
    try:
        spec = qa.read(manifest)
        qa.number(spec["triangle_budget"], 1)
        qa.number(spec["overall"]["tol"], 0)
        if len(spec["overall"]["dims"]) != 3:
            raise ValueError("Specify three dimensions")
        for axis in spec["overall"]["dims"]:
            qa.number(axis, 0)
        for size in (spec["texture_resolution"],spec.get("lightmap_resolution",256)):
            if type(size) is not int or not (1 <= size <= 65536) or size & (size-1):
                raise ValueError("Texture and lightmap sizes must be powers of two")
        if not isinstance(spec.get("border_px",{}),dict) or set(spec.get("border_px",{}))-{"UV0","UV1"}:
            raise ValueError("Use UV0 and UV1 border_px")
        if "mesh" in spec:
            if qa.local(manifest.parent, spec["mesh"], ".fbx") != fbx:
                raise ValueError("FBX does not match the manifest")
            report["revision"] = qa.revision(manifest)
        else:
            report["revision"] = {"manifest": qa.digest(manifest), "mesh": qa.digest(fbx)}
        inspect(fbx, manifest, spec, report, report_path.with_suffix(".bake.fbx"))
        if "mesh" in spec and report["revision"] != qa.revision(manifest):
            raise ValueError("Inputs changed during validation")
        json.dumps(report, allow_nan=False)
    except Exception as exc:
        report = qa.begin("mesh")
        qa.issue(report, "MESH_ERROR", f"{type(exc).__name__}: {exc}")
    qa.write(report_path, qa.finish(report))
    print(json.dumps({"status": report["status"], "triangles": report.get("triangles"),
                      "density_counts": report.get("uv", {}).get("UV0", {}).get("density_counts"),
                      "findings": report["findings"], "report": str(report_path)}))
    if report["status"] != "PASS":
        raise RuntimeError("See mesh QA report: " + report["status"])


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
