# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Apply and verify approved Painter layers through the bundled connector."""

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import time
from pathlib import Path

from substance_painter_mcp.client import PainterRemote
from substance_painter_mcp.operations import PainterOperations


MAP_SUFFIXES = {"BaseColor": "_BaseColor.png", "ORM": "_OcclusionRoughnessMetallic.png",
                "Normal_DX": "_Normal.png"}
CHANNEL_NAMES = {"Roughness": "SpecularRoughness", "Metallic": "BaseMetalness"}
MASK_SOURCE = """
import substance_painter.layerstack as layerstack
import substance_painter.resource as resource

effect = layerstack.get_node_by_uid(params["uid"])
if not isinstance(effect, layerstack.FillEffectNode):
    raise TypeError("Expected a mask Fill effect")
if params.get("url"):
    effect.set_source(None, resource.ResourceID.from_url(params["url"]))
current = getattr(effect.get_source(None), "resource_id", None)
result = current.url() if current else None
"""


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def png_size(path):
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Expected a PNG export: {path.name}")
    return struct.unpack(">2I", header[16:24])


def resource_key(url):
    # Painter renumbers embedded project libraries whenever a saved project opens.
    return re.sub(r"^resource://project\d+/", "resource://project/", url)


def stage_path(root, filename, suffix):
    path = (root / filename).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != suffix:
        raise ValueError(f"Expected a {suffix} path inside the asset workspace: {filename}")
    return path


class PainterBatch:
    def __init__(self, manifest_path):
        self.root = manifest_path.parent
        self.spec = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        self.project = stage_path(self.root, self.spec["project"], ".spp")
        self.fresh_bake = self.spec.get("fresh_bake", False)
        if not isinstance(self.fresh_bake, bool):
            raise ValueError("fresh_bake must be a JSON boolean")
        self.texture_set = self.spec["texture_set"]
        self.resolution = self.spec["texture_resolution"]
        if self.resolution < 128 or self.resolution & (self.resolution - 1):
            raise ValueError("Texture resolution must be a power of two")
        for purpose in ("MESH", "PROJECT", "RESOURCE", "EXPORT"):
            os.environ[f"SP_MCP_{purpose}_ROOTS"] = str(self.root)
        self.remote = PainterRemote()
        self.ops = PainterOperations(self.remote)
        if not hasattr(self.ops, "inspect_paint_context"):
            raise RuntimeError("This Python environment needs the updated v5-bugfix Painter MCP")
        self.calls = []
        self.resources = {}
        self.context_checks = []

    def call(self, operation, **kwargs):
        self.calls.append(operation)
        try:
            return getattr(self.ops, operation)(**kwargs)
        except Exception as error:
            raise RuntimeError(f"{operation}: {error}") from error

    def open(self):
        if not self.project.is_file():
            raise FileNotFoundError(self.project)
        current = self.call("project_info")
        if current["open"] and Path(current["path"] or "").resolve() != self.project:
            raise RuntimeError("Painter is already open on a different project")
        self.reopen()

    def reopen(self):
        opened = self.call("open_project", project_path=str(self.project), confirm=True)
        # A temporary material preview may have used a different Texture Set.
        expected = self.spec["texture_set"]
        if expected not in opened["texture_sets"]:
            raise ValueError(f"Texture set {expected!r} is missing")
        if "mesh" in self.spec:
            mesh = stage_path(self.root, self.spec["mesh"], ".fbx")
            if Path(opened["mesh_file_path"]).resolve() != mesh:
                raise RuntimeError("Painter opened a project on a different mesh revision")
        self.texture_set = expected

    def check_context(self, stage):
        """Read only. Never select a stack, change window focus or repeat a write."""
        deadline = time.monotonic() + 15
        while True:
            state = self.call("inspect_paint_context", texture_set=self.texture_set)
            if state.get("reason") not in {"busy", "stack_unavailable"} or time.monotonic() >= deadline:
                break
            time.sleep(1)
        self.context_checks.append({"stage": stage, **state})
        if not state["ready"]:
            raise RuntimeError(f"Painter context unavailable: {state.get('reason')}, {state.get('stack_error', '')}")
        if (not state.get("path") or Path(state["path"]).resolve() != self.project
                or state["texture_set"] != self.spec["texture_set"]):
            raise RuntimeError("Project or Texture Set differs from the manifest")
        if self.spec.get("verify_relief"):
            if not state["baked_normal"]:
                raise RuntimeError("No baked Normal assigned to the target Texture Set")
            if state["normal_mixing"] not in (None, "Combine"):
                raise RuntimeError(f"Expected Normal Mixing = Combine, got {state['normal_mixing_raw']!r}")
        return state

    def wait_for_job(self, operation, job_id):
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            response = self.call(operation, job_id=job_id)
            job = response.get("job")
            if job is None:
                raise RuntimeError(f"Painter lost job {job_id}")
            status = job["status"]
            if status == "success" and not response.get("busy"):
                return
            if status not in {"starting", "running", "success"}:
                raise RuntimeError(f"{operation}: {status}, {job.get('error')}")
            time.sleep(1)
        raise TimeoutError(f"{operation} did not finish in 300 seconds")

    def prepare(self, replace, output):
        mesh = stage_path(self.root, self.spec["mesh"], ".fbx")
        if self.fresh_bake and self.project.exists():
            raise FileExistsError("fresh_bake requires an unused .spp path. Preserve the previous revision.")
        if self.project.is_file():
            self.open()
            return self.bake()
        current = self.call("project_info")
        transition = {}
        if current["open"]:
            opened = Path(current["path"] or "").resolve()
            if replace is None or opened != replace.resolve() or not opened.is_relative_to(self.root.parent):
                raise RuntimeError("Close the current Painter project or specify the approved workspace copy")
            transition = {"replace_current": True,
                          "backup_current_path": str(output / "previous_project_backup.spp")}
        created = self.call("create_project", mesh_file_path=str(mesh), output_path=str(self.project),
                            settings={"normal_map_format": "DirectX", "project_workflow": "Default",
                                      "default_texture_resolution": min(self.resolution, 2048)},
                            confirm=True, **transition)
        self.wait_for_job("get_project_creation_job", created["job_id"])
        if self.texture_set not in self.call("project_info")["texture_sets"]:
            raise RuntimeError(f"New project has no Texture Set {self.texture_set}")
        return self.bake()

    def bake(self):
        state = self.call("inspect_baking", texture_set=self.texture_set)["texture_sets"][0]
        baked = [item["usage"] for item in state["mesh_maps"] if item["resource"]]
        if not self.fresh_bake and {"AO", "Normal"} <= set(baked):
            return {"baked_maps": baked, "bake_performed": False}
        self.call("configure_baking", texture_set=self.texture_set,
                  enabled_bakers=["Normal", "WorldSpaceNormal", "AO", "Curvature", "Position", "Thickness"],
                  common_values={"LowAsHigh": True}, confirm=True)
        preflight = self.call("preflight_bake", texture_sets=[self.texture_set])
        if not preflight["ready"]:
            raise RuntimeError(f"Bake preflight failed: {preflight['errors']}")
        bake = self.call("start_bake", texture_set=self.texture_set, confirm=True)
        self.wait_for_job("get_bake_job", bake["job_id"])
        state = self.call("inspect_baking", texture_set=self.texture_set)["texture_sets"][0]
        baked = [item["usage"] for item in state["mesh_maps"] if item["resource"]]
        if not {"AO", "Normal"} <= set(baked):
            raise RuntimeError("Painter finished but did not assign AO and Normal")
        self.call("save_project", mode="Incremental", confirm=True)
        return {"baked_maps": baked, "bake_performed": True}

    def resource(self, image):
        if image not in self.resources:
            path = stage_path(self.root, image, ".png")
            item = self.call("import_project_resource", file_path=str(path), usage="TEXTURE",
                             name=path.stem, group="Approved asset layers", confirm=True)
            self.resources[image] = item["url"]
        return self.resources[image]

    def snapshot(self):
        return self.call("snapshot_layer_tree", texture_set=self.texture_set)["layers"]

    def mask_source(self, effect, url=None):
        self.calls.append("mask_fill_source")
        response = self.remote.execute_python_json(MASK_SOURCE, {"uid": effect, "url": url})
        if not response["success"]:
            raise RuntimeError(f"Read/write failed for mask Fill {effect}: {response['error']}")
        return response["data"]

    def apply(self):
        self.check_context("before_apply")
        layers = self.spec["layers"]
        names = [entry["name"] for entry in layers]
        if not layers or len(set(names)) != len(names):
            raise ValueError("Expected one or more uniquely named layers")
        existing = {item["name"] for item in self.snapshot()}
        if conflicts := existing.intersection(names):
            raise ValueError(f"Layers already exist: {', '.join(sorted(conflicts))}")

        for entry in layers:
            for value in entry["channels"].values():
                self.resource(value["image"])
            if entry.get("mask"):
                self.resource(entry["mask"])

        # Painter inserts each recipe entry at the top. The manifest lists bottom to top.
        recipe = []
        for entry in layers:
            channels = list(entry["channels"])
            if len(channels) == 1:
                item = {"type": "fill", "name": entry["name"], "active_channels": channels}
            else:
                children = [{"type": "fill", "name": ch, "active_channels": [ch]} for ch in channels]
                item = {"type": "group", "name": entry["name"], "children": children}
            if entry.get("mask"):
                item["mask"] = {"background": "Black", "enabled": True}
            recipe.append(item)

        summary = self.call("create_layer_recipe", texture_set=self.texture_set, recipe=recipe)
        nodes = {item["name"]: item for item in summary["nodes"]}
        for entry in layers:
            root = nodes[entry["name"]]
            children = {item["name"]: item["uid"] for item in root.get("children", [])}
            for channel, conf in entry["channels"].items():
                uid = children[channel] if children else root["uid"]
                url = self.resource(conf["image"])
                self.call("set_fill_resource", uid=uid, channel=channel, resource_url=url)
                if "opacity" in conf:
                    self.call("set_layer_properties", uid=uid, channel=channel, opacity=conf["opacity"])
                actual = self.call("get_fill_sources", uid=uid)["channels"]
                source = actual.get(CHANNEL_NAMES.get(channel, channel), {})
                if len(actual) != 1 or source.get("resource_url") != url:
                    raise RuntimeError(f"Resource mismatch for {entry['name']} / {channel}")
            if entry.get("mask"):
                url = self.resource(entry["mask"])
                result = self.call("insert_mask_effect", uid=root["uid"], effect_type="fill",
                                   name=Path(entry["mask"]).stem)
                uid = result["effects"][0]["uid"]
                if self.mask_source(uid, url) != url:
                    raise RuntimeError(f"Mask source mismatch for {entry['name']}")
        self.call("save_project", mode="Incremental", confirm=True)
        return {"layers_authored": names}

    def regions(self):
        names = self.spec["verify_relief"]
        regions = []
        snapshot = self.snapshot()
        for name in names:
            matches = [item for item in snapshot if item["name"] == name]
            if len(matches) != 1:
                raise ValueError(f"Expected one relief layer named {name!r}")
            item = matches[0]
            if not item["visible"] or item["active_channels"] != ["Height"] or not item["mask"]["enabled"]:
                raise ValueError(f"Relief must be visible, editable and masked: {name}")
            effects = [effect for effect in item["mask"]["effects"]
                       if effect["type"] == "FillEffectNode" and effect["visible"]]
            if len(effects) != 1:
                raise ValueError(f"Expected one visible Fill mask effect: {name}")
            height = self.call("get_fill_sources", uid=item["uid"])["channels"]["Height"]["resource_url"]
            mask = self.mask_source(effects[0]["uid"])
            if not (height and mask):
                raise ValueError(f"Missing height or mask source: {name}")
            regions.append({"name": name, "uid": item["uid"], "height": height, "mask": mask})
        if not regions or len({item["uid"] for item in regions}) != len(regions):
            raise ValueError("Expected one or more distinct relief layers")
        return regions

    def export(self, location):
        location.mkdir()
        result = self.call("export_with_profile", output_directory=str(location), profile="unreal-engine",
                           texture_sets=[self.texture_set], size_log2=self.resolution.bit_length() - 1)
        files = [Path(file) for group in result["groups"] for file in group["files"]]
        maps = {}
        for channel, suffix in MAP_SUFFIXES.items():
            matches = [file for file in files if file.name.endswith(suffix)]
            if len(matches) != 1 or png_size(matches[0]) != (self.resolution, self.resolution):
                raise RuntimeError(f"Invalid export for {channel} at {location.name}")
            maps[channel] = {"filename": str(matches[0]), "sha256": sha256(matches[0])}
        return maps

    def verify(self, output):
        self.check_context("before_verify")
        before = self.regions()
        on = self.export(output / "on")
        toggled = []
        try:
            for region in before:
                self.call("set_layer_properties", uid=region["uid"], visible=False, channel="Height")
                toggled.append(region["uid"])
            off = self.export(output / "off")
        finally:
            for uid in toggled:
                self.call("set_layer_properties", uid=uid, visible=True, channel="Height")
        self.call("save_project", mode="Incremental", confirm=True)
        self.reopen()
        self.check_context("after_reopen")
        after = self.regions()
        reopened = self.export(output / "reopened")
        bindings = ("name", "height", "mask")
        if [[resource_key(r[k]) for k in bindings] for r in before] != [
            [resource_key(r[k]) for k in bindings] for r in after
        ]:
            raise RuntimeError("One or more relief bindings changed on reopen")
        same = {key: on[key]["sha256"] == reopened[key]["sha256"] for key in on}
        changed = on["Normal_DX"]["sha256"] != off["Normal_DX"]["sha256"]
        if not (same["Normal_DX"] and changed):
            raise RuntimeError("Normal export did not reproduce or relief had no effect")
        return {"relief_layers": after, "exports": {"on": on, "off": off, "reopened": reopened},
                "equal_after_reopen": same, "relief_changes_normal": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("apply", "verify", "run"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("result", help="New directory for the report inside the asset workspace")
    parser.add_argument("--replace-workspace-copy", type=Path)
    args = parser.parse_args()
    manifest = args.manifest.resolve(strict=True)
    batch = PainterBatch(manifest)
    target = (batch.root / args.result).resolve()
    if target == batch.root or not target.is_relative_to(batch.root):
        raise ValueError("The report directory must be inside the asset workspace")
    target.mkdir()
    started = time.monotonic()
    report = {"command": args.command, "asset": batch.spec["asset"], "success": False}
    try:
        if args.command == "run":
            report["fresh_bake"] = batch.fresh_bake
            report.update(batch.prepare(args.replace_workspace_copy, target))
            report.update(batch.apply())
            report.update(batch.verify(target))
        else:
            batch.open()
            report.update(batch.apply() if args.command == "apply" else batch.verify(target))
        report["success"] = True
    except Exception as error:
        report["error"] = str(error)
    finally:
        report["paint_context"] = batch.context_checks
        if batch.spec.get("verify_relief") and batch.context_checks:
            report["normal_mixing_verified"] = all(
                item["normal_mixing"] == "Combine" for item in batch.context_checks)
            if not report["normal_mixing_verified"]:
                report["review_required"] = "Normal Mixing = Combine not confirmed. Do not take UI control."
        report.update(painter_operations=len(batch.calls), elapsed_seconds=round(time.monotonic()-started, 2),
                      operations=batch.calls)
        (target / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        short = {key: value for key, value in report.items()
                 if key in {"asset", "command", "success", "error", "painter_operations", "elapsed_seconds",
                            "normal_mixing_verified", "review_required"}}
        short["report"] = str(target / "report.json")
        print(json.dumps(short))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
