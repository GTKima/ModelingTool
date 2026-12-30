# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""UV0 exceptions are scoped to content. Re-evaluate visibility on each imported FBX."""
from collections import Counter, defaultdict
from itertools import product
import re

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import qa_common as qa
from uv_intent import fingerprint

MODES = {"static", "articulated", "carry", "rotate", "inventory", "unknown"}
SIDES = (("left", "right"), ("front", "back"), ("bottom", "top"))
ALL_SIDES = {s for pair in SIDES for s in pair}
VISIBLE_FRACTION = 0.10


def inspection(spec):
    cfg = spec.get("inspection", {})
    if not isinstance(cfg, dict) or set(cfg) - {"interaction", "views", "closest_m", "moving_parts", "glass"}:
        raise ValueError("Invalid inspection parameters")
    mode = cfg.get("interaction", "unknown")
    sides = cfg.get("views", sorted(ALL_SIDES))
    if mode not in MODES or not isinstance(sides, list) or not sides or set(sides) - ALL_SIDES:
        raise ValueError("Check inspection.interaction and inspection.views")
    if any(type(cfg.get(k, False)) is not bool for k in ("moving_parts", "glass")):
        raise ValueError("Inspection flags must be booleans")
    # A movable prop can expose its underside even if placed on a floor initially.
    return dict(interaction=mode, views=sorted(set(sides) if mode == "static" else ALL_SIDES),
                closest_m=qa.number(cfg["closest_m"], 1e-5) if "closest_m" in cfg else None,
                moving_parts=mode == "articulated" or cfg.get("moving_parts", False),
                glass=cfg.get("glass", False))


class Visibility:
    def __init__(self, xyz, profile):
        self.xyz = xyz
        self.tree = BVHTree.FromPolygons(xyz.reshape(-1,3).tolist(),
                                        np.arange(xyz.size//3).reshape(-1,3).tolist(), all_triangles=True)
        points = xyz.reshape(-1,3)
        lo, hi = points.min(axis=0), points.max(axis=0)
        centre = (lo + hi) * .5
        half = (hi - lo) * .5
        distance = profile["closest_m"] or float(np.linalg.norm(half))
        self.cameras = []
        axes = [[0] + [sign for sign, side in zip((-1, 1), pair) if side in profile["views"]]
                for pair in SIDES]
        for axis in product(*axes):
            length = np.linalg.norm(axis)
            if not length:
                continue
            direction = np.array(axis)/length
            # Closest view at the bounding box plus a second, more distant observation.
            for offset in (distance, distance + 2*np.linalg.norm(half)):
                self.cameras.append(centre + half * axis + direction * offset)

    def test(self, members, areas):
        weights = np.array([[1/3]*3, [.8,.1,.1], [.1,.8,.1], [.1,.1,.8]])
        samples = weights @ self.xyz[members]
        fraction = areas[members] / areas[members].sum() / len(weights)
        best, camera, example, hits = 0., None, None, 0
        for eye in self.cameras:
            origin = Vector(eye)
            total, first = 0., None
            for row, index in enumerate(members):
                for point in samples[row]:
                    direction = Vector(point) - origin
                    distance = direction.length
                    hit, _, face, _ = self.tree.ray_cast(origin, direction.normalized(),
                                                        distance + max(1e-6, distance*1e-5))
                    if hit is not None and face == index:
                        hits += 1
                        total += fraction[row]
                        if first is None:
                            first = int(index)
            if total > best:
                best, camera, example = float(total), eye.tolist(), first
        return dict(rays=len(members)*len(weights)*len(self.cameras), hits=hits,
                    cameras=len(self.cameras), max_visible_fraction=min(1., best),
                    fail_fraction=VISIBLE_FRACTION, eye_m=camera, example_face=example)


def lookup(key, index, report):
    if not isinstance(key, str) or not re.fullmatch(r"uv0-v1-[0-9a-f]{64}", key):
        raise ValueError("Supply the island fingerprint from the current UV0 report")
    matches = index.get(key, [])
    if len(matches) != 1:
        state = "ambiguous" if matches else "expired"
        qa.issue(report, "UV_APPROVAL_"+state.upper(), f"{state}: {key}", fingerprint=key)
        return None
    return matches[0]


def resolve(xyz, uv, groups, ids, approvals, report):
    """Resolve both kinds of exceptions without trusting face order or a file-wide waiver."""
    if not isinstance(approvals, dict) or set(approvals) - {"waivers", "stacks"}:
        raise ValueError("Legacy whole-FBX UV approval. Recheck without it and use island fingerprints.")
    keys = [fingerprint(xyz[g], uv[g]) for g in groups]
    index = defaultdict(list)
    for i,key in enumerate(keys):
        index[key].append(i)
    allowed, stack = {}, set()
    for kind in ("waivers", "stacks"):
        entries = approvals.get(kind, [])
        if not isinstance(entries, list):
            raise ValueError(f"{kind} must be a list")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("reason"), str) or not entry["reason"].strip():
                raise ValueError("Each UV approval needs its own reason")
            if kind == "stacks":
                pair = entry.get("fingerprints")
                if set(entry) != {"fingerprints","reason"} or not isinstance(pair,list) or len(pair)!=2:
                    raise ValueError("Each approved stack needs two fingerprints")
                a,b = [lookup(key,index,report) for key in pair]
                if a is None or b is None:
                    continue
                pair_ids = tuple(sorted((int(ids[a]),int(ids[b]))))
                if a==b or pair_ids in stack:
                    raise ValueError("Stack approvals require distinct, unique pairs")
                stack.add(pair_ids)
            else:
                if set(entry) != {"fingerprint","min_px_cm","reason"}:
                    raise ValueError("A density waiver needs fingerprint, reason and min_px_cm")
                qa.number(entry["min_px_cm"], 1e-6)
                i = lookup(entry["fingerprint"],index,report)
                if i is None:
                    continue
                if i in allowed:
                    raise ValueError("Duplicate density waiver")
                allowed[i] = entry
    return keys, allowed, stack


def density(rows, groups, xyz, areas, keys, allowed, marked, profile, policy, report):
    target = qa.number(policy["texel_density_px_cm"], 1e-6)
    tolerance = qa.number(policy.get("island_tolerance_pct", 5), 0, 100)
    tree = Visibility(xyz,profile) if allowed else None
    rejected = []
    waived = []
    for i,row in enumerate(rows):
        key = keys[i]
        delta = row["delta_pct"]
        row.update(fingerprint=key, hidden_lowres=marked[key]==1, density_status="passed")
        if i not in allowed:
            if abs(delta) > tolerance+1e-5:
                row["density_status"] = "failed"
                rejected.append(row)
            continue
        request = allowed[i]
        visibility = tree.test(groups[i],areas)
        row.update(reason=request["reason"], min_px_cm=request["min_px_cm"], visibility=visibility)
        problems = []
        if request["min_px_cm"] > target:
            raise ValueError("Hidden density minimum cannot exceed the nominal target")
        if marked[key] != 1:
            problems.append(("TD_UNMARKED","No unique hidden_lowres mark on the source island","FAIL"))
        if row["px_cm"] + 1e-6 < request["min_px_cm"]:
            problems.append(("TD_MINIMUM","Below the approved minimum","FAIL"))
        if delta > tolerance + 1e-5:
            problems.append(("TD_ISLAND","Low-density waiver cannot excuse excess density","FAIL"))
        if visibility["max_visible_fraction"] + 1e-9 >= VISIBLE_FRACTION:
            problems.append(("TD_VISIBLE","Exposed from an allowed viewpoint","FAIL"))
        elif visibility["hits"]:
            problems.append(("TD_GLIMPSE","Some rays reached the island","REVIEW"))
        if (profile["interaction"]=="unknown" or profile["closest_m"] is None or
                profile["moving_parts"] or profile["glass"]):
            problems.append(("TD_VIEW_REVIEW","Confirm viewing distance, interaction, all poses and transparency","REVIEW"))
        for code, message, severity in problems:
            qa.issue(report,code,f"UV0 island {row['id']}: {message}",severity,
                     fingerprint=key, island=row["id"])
        if problems:
            row["density_status"] = "failed" if any(p[2]=="FAIL" for p in problems) else "review"
        elif delta < -1e-5:
            row["density_status"] = "waived"
            waived.append({k:row[k] for k in ("id","fingerprint","px_cm","min_px_cm","reason","visibility")})
    if rejected:
        qa.issue(report,"TD_ISLAND",f"UV0: {len(rejected)} islands outside ±{tolerance:g}%",
                 islands=rejected[:10])
    # An approved low-density region must not compensate for errors on ordinary surfaces.
    normal = [r for r in rows if r["density_status"] not in ("waived","review")]
    measured = None
    if normal:
        measured = (policy["texture_resolution"]/100 *
                    (sum(r["uv_area"] for r in normal)/sum(r["area_m2"] for r in normal))**.5)
        if abs(measured-target) > qa.number(policy.get("texel_tolerance", .10)) + 1e-6:
            qa.issue(report,"TD_GLOBAL",f"UV0 regular islands: measured {measured:.3f}, expected {target:.3f} px/cm")
    elif len(waived)==len(rows):
        qa.issue(report,"TD_NO_BASELINE","No regular UV0 islands remain", "REVIEW")
    counts = Counter(r["density_status"] for r in rows)
    return {"density_counts":{s:counts[s] for s in ("passed","waived","failed","review")},
            "waived":waived, "regular_density_px_cm":measured}
