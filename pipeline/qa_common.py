# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Shared report, revision and file checks. No dependency on Blender or Painter."""
import hashlib
import json
import math
from pathlib import Path

FORMAT = "v7.1"
CODES = {"PASS": 0, "FAIL": 1, "REVIEW": 2}
REPAIRABLE = {"INVERTED_NORMAL", "INCONSISTENTLY_WOUND_EDGES", "NONPOSITIVE_COMPONENT_VOLUME",
              "TD_ISLAND", "TD_GLOBAL"}
MAPS = ("BaseColor", "ORM", "Normal_DX")


def layer_targets(spec):
    """Expected exported channels for relief and masked material overlays."""
    targets = {}
    for layer in spec.get("layers", []):
        if not layer.get("mask") and layer["name"] not in spec.get("verify_relief", []):
            continue
        checks = {}
        for channel in layer["channels"]:
            binding = {"Height": ("Normal_DX", "rgb"), "BaseColor": ("BaseColor", "rgb"),
                       "Roughness": ("ORM", "g"), "Metallic": ("ORM", "b")}.get(channel)
            if binding:
                key, swizzle = binding
                checks[key] = checks.get(key, "") + swizzle
        if checks:
            targets[layer["name"]] = checks
    return targets


def digest(path):
    with Path(path).open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
        return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    # Never replace a previous report. Use one directory per attempt.
    payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    with Path(path).open("x", encoding="utf-8") as f:
        f.write(payload + "\n")


def local(root, name, suffix):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or path.suffix.lower() != suffix:
        raise ValueError(f"Expected {suffix} under the asset workspace: {name}")
    return path


def sources(spec, root):
    projection = spec.get("projection", {})
    if not isinstance(projection, dict) or set(projection) - {
        "high", "cage", "rear_m", "front_m", "targets", "min_dot", "samples"
    }:
        raise ValueError("Invalid projection settings")
    if projection and not projection.get("high"):
        raise ValueError("External projection needs a high FBX")
    return {k: local(root, projection[k], ".fbx") for k in ("high", "cage") if k in projection}


def revision(manifest):
    spec = read(manifest)
    root = manifest.parent
    inputs = sources(spec, root)
    inputs["mesh"] = local(root, spec["mesh"], ".fbx")
    if spec.get("uv_intent_source") is not None:
        inputs["uv_intent_source"] = local(root, spec["uv_intent_source"]["blend"], ".blend")
    if spec.get("joint_check"):
        for k in ("mask","Normal_DX","ORM"):
            inputs["joint_"+k] = local(root,spec["joint_check"][k],".png")
    return {"uv_policy":"islands-v1", "manifest": digest(manifest), **{k: digest(p) for k, p in inputs.items()}}


def number(value, minimum=0, maximum=1e12):
    if (type(value) not in (int, float) or not math.isfinite(value)
            or not minimum <= value <= maximum):
        raise ValueError(f"Expected a finite number in [{minimum}, {maximum}], got {value!r}")
    return value


def begin(stage):
    return {"schema": FORMAT, "stage": stage, "status": "FAIL", "issues": []}


def issue(report, code, message, severity="FAIL", **detail):
    report["issues"].append(dict(code=code, severity=severity, message=message, **detail))


def finish(report):
    flags = {i["severity"] for i in report["issues"]}
    report["status"] = "FAIL" if "FAIL" in flags else "REVIEW" if "REVIEW" in flags else "PASS"
    report["findings"] = [i["message"] for i in report["issues"]]
    return report


def require_pass(report, stage, expected):
    if (report.get("schema") != FORMAT or report.get("stage") != stage
            or report.get("status") != "PASS" or report.get("issues") != []
            or report.get("review_required") or report.get("revision") != expected):
        raise ValueError(f"{stage}: missing PASS, pending checks or different revision")
