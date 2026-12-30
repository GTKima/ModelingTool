# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Apply and verify approved Painter layers through the bundled connector."""

import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

import qa_common as qa
import painter_checks as checks
from painter_checks import resource_key, CHANNEL_NAMES

from substance_painter_mcp.client import PainterRemote
from substance_painter_mcp.operations import PainterOperations


MAP_SUFFIXES = {"BaseColor": "_BaseColor.png", "ORM": "_OcclusionRoughnessMetallic.png",
                "Normal_DX": "_Normal.png"}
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
    return qa.digest(path)


def png_size(path):
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Expected a PNG export: {path.name}")
    return struct.unpack(">2I", header[16:24])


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
        self.sources = qa.sources(self.spec, self.root)
        if self.sources:
            os.environ["SP_MCP_BAKE_MESH_ROOTS"] = str(self.root)
        self.remote = PainterRemote()
        self.ops = PainterOperations(self.remote)
        if not hasattr(self.ops, "inspect_paint_context"):
            raise RuntimeError("This Python environment needs the bundled Painter MCP")
        self.calls = []
        self.resources = {}
        self.context_checks = []
        self.previous_report = None
        self.bake_mesh = None
        self.bake_record = None
        self.transition = None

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
            if self.bake_mesh:
                raise ValueError("Stacked bake needs a new SPP. Use verify for a saved revision")
            self.open()
            return self.bake()
        current = self.call("project_info")
        transition = {}
        if current["open"]:
            opened = Path(current["path"] or "").resolve()
            if replace is None or opened != replace.resolve() or not opened.is_relative_to(self.root):
                raise RuntimeError("Close the current Painter project or specify the approved workspace copy")
            self.transition = checks.previous(self, replace, output)
            transition = {"replace_current": True,
                          "backup_current_path": str(output / "previous_project_backup.spp"),
                          "backup_mode": "Full"}
        elif replace is not None:
            raise RuntimeError("Expected previous workspace project is no longer open")
        created = self.call("create_project", mesh_file_path=str(mesh), output_path=str(self.project),
                            settings={"normal_map_format": "DirectX", "project_workflow": "Default",
                                      "default_texture_resolution": min(self.resolution, 2048)},
                            confirm=True, **transition)
        self.wait_for_job("get_project_creation_job", created["job_id"])
        if self.transition:
            backup = Path(transition["backup_current_path"])
            if not backup.stat().st_size or qa.digest(replace) != self.transition["previous_sha256"]:
                raise RuntimeError("Project transition backup verification failed")
            self.transition.update(backup=str(backup), backup_sha256=qa.digest(backup))
        if self.texture_set not in self.call("project_info")["texture_sets"]:
            raise RuntimeError(f"New project has no Texture Set {self.texture_set}")
        if self.bake_mesh:
            return self.bake_stacked(mesh)
        return self.bake()

    def bake_stacked(self, game):
        proof = self.bake_record
        if qa.digest(game) != proof["game_sha256"] or qa.digest(self.bake_mesh) != proof["sha256"]:
            raise RuntimeError("Stacked bake input changed")
        checks.reload_mesh(self, game, self.bake_mesh)
        try:
            result = self.bake(temporary=True)
            maps = checks.assigned(self)
        finally:
            # Never save the project while the temporary UV layout is active.
            if qa.digest(game) != proof["game_sha256"]:
                raise RuntimeError("Game mesh changed. Reopen the saved project before continuing")
            checks.reload_mesh(self, self.bake_mesh, game)
        if (checks.assigned(self) != maps or qa.digest(self.bake_mesh) != proof["sha256"] or
                not {"Normal", "WorldSpaceNormal", "AO", "Curvature", "Position", "Thickness"} <= maps.keys()):
            raise RuntimeError("Baked maps missing or changed after restoring game mesh")
        self.call("save_project", mode="Incremental", confirm=True)
        return dict(result, bake_copy=proof, restored_mesh=str(game), assigned_after_reload=maps)

    def bake(self, temporary=False):
        state = self.call("inspect_baking", texture_set=self.texture_set)["texture_sets"][0]
        baked = [item["usage"] for item in state["mesh_maps"] if item["resource"]]
        if not temporary and not self.fresh_bake and {"AO", "Normal"} <= set(baked):
            return {"baked_maps": baked, "bake_performed": False}
        if self.sources:
            cage = self.sources.get("cage")
            self.call("set_baking_mesh_inputs", texture_set=self.texture_set,
                      high_poly_files=[str(self.sources["high"])], cage_file=str(cage) if cage else "",
                      low_as_high=False, cage_mode="Custom file" if cage else "Distance-based", confirm=True)
        self.call("configure_baking", texture_set=self.texture_set,
                  enabled_bakers=["Normal", "WorldSpaceNormal", "AO", "Curvature", "Position", "Thickness"],
                  common_values={"LowAsHigh": not self.sources}, confirm=True)
        preflight = self.call("preflight_bake", texture_sets=[self.texture_set])
        if not preflight["ready"]:
            raise RuntimeError(f"Bake preflight failed: {preflight['errors']}")
        if self.sources:
            entry, = preflight["texture_sets"]
            expected = [self.sources["high"].as_uri()]
            cage_url = self.sources["cage"].as_uri() if "cage" in self.sources else ""
            if (entry["high_poly_files"] != expected or entry["low_as_high"] or
                    (entry["cage_file"] or "") != cage_url or
                    entry["cage_mode"] != ("Custom file" if cage_url else "Distance-based")):
                raise RuntimeError("Painter projection sources differ from Blender QA")
        bake = self.call("start_bake", texture_set=self.texture_set, confirm=True)
        self.wait_for_job("get_bake_job", bake["job_id"])
        state = self.call("inspect_baking", texture_set=self.texture_set)["texture_sets"][0]
        baked = [item["usage"] for item in state["mesh_maps"] if item["resource"]]
        if not {"AO", "Normal"} <= set(baked):
            raise RuntimeError("Painter finished but did not assign AO and Normal")
        if not temporary:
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

        # The connector expects top-first and reverses internally when inserting.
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

        summary = self.call("create_layer_recipe", texture_set=self.texture_set, recipe=recipe[::-1])
        nodes = {item["name"]: item for item in summary["nodes"]}
        for entry in layers:
            root = nodes[entry["name"]]
            children = {item["name"]: item["uid"] for item in root.get("children", [])}
            for channel, conf in entry["channels"].items():
                uid = children[channel] if children else root["uid"]
                url = self.resource(conf["image"])
                self.call("set_fill_resource", uid=uid, channel=channel, resource_url=url)
                if "opacity" in conf:
                    self.call("set_layer_properties", uid=uid, channel=CHANNEL_NAMES.get(channel, channel),
                              opacity=conf["opacity"])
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
        bindings = checks.stack(self)
        self.call("save_project", mode="Incremental", confirm=True)
        return {"layers_authored": names, "authored_stack": bindings}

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
        stack = checks.stack(self)
        if stack:
            # Start isolation from the serialized project, not the transient
            # compositor state left by resource imports and opacity changes.
            self.reopen()
            self.check_context("isolation_load")
            if checks.stack(self) != stack:
                raise RuntimeError("Authored layer bindings changed on first load")
        relief = bool(self.spec["verify_relief"])
        before = self.regions() if relief else []
        diagnostic = self.export(output / "diagnostic") if stack else None
        isolated = checks.isolate(self, output, diagnostic)
        if not stack:
            on = self.export(output / "on")
        toggled = []
        try:
            for region in before:
                self.call("set_layer_properties", uid=region["uid"], visible=False, channel="Height")
                toggled.append(region["uid"])
            off = self.export(output / "off") if relief else {}
        finally:
            for uid in toggled:
                self.call("set_layer_properties", uid=uid, visible=True, channel="Height")
        if checks.stack(self) != stack:
            raise RuntimeError("Layer bindings changed during isolation")
        self.call("save_project", mode="Incremental", confirm=True)
        if stack:
            # GPU compositing after toggles can differ from a saved SPP by 1 LSB.
            # Compare two clean loads of the same bytes, with no intervening writes.
            self.reopen()
            self.check_context("reference_load")
            if checks.stack(self) != stack:
                raise RuntimeError("Layer stack changed on reference load")
            on = self.export(output / "on")
            saved_hash = qa.digest(self.project)
        self.reopen()
        self.check_context("after_reopen")
        after = self.regions() if relief else []
        reopened = self.export(output / "reopened")
        if stack and (checks.stack(self) != stack or qa.digest(self.project) != saved_hash):
            raise RuntimeError("Saved Painter project or layer bindings changed across loads")
        bindings = ("name", "height", "mask")
        if [[resource_key(r[k]) for k in bindings] for r in before] != [
            [resource_key(r[k]) for k in bindings] for r in after
        ]:
            raise RuntimeError("One or more relief bindings changed on reopen")
        same = {key: on[key]["sha256"] == reopened[key]["sha256"] for key in on}
        changed = on["Normal_DX"]["sha256"] != off["Normal_DX"]["sha256"] if relief else None
        if changed is False:
            raise RuntimeError("Relief had no effect on Normal")
        return {"relief_layers": after, "exports": {"on": on, "off": off, "reopened": reopened,
                                                    "diagnostic": diagnostic},
                "stack_order_verified": bool(stack), "verified_stack": stack, "isolated": isolated,
                "reference_mode": "two_saved_loads" if stack else "before_after",
                "equal_after_reopen": same, "relief_changes_normal": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("apply", "verify", "run"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("result", help="New directory for the report inside the asset workspace")
    parser.add_argument("--replace-workspace-copy", type=Path)
    parser.add_argument("--previous-report", type=Path, help="Verified report for the open previous SPP")
    parser.add_argument("--mesh-report", type=Path, required=True)
    parser.add_argument("--bake-report", type=Path, help="Prior run that baked this mesh for this project")
    args = parser.parse_args()
    manifest = args.manifest.resolve(strict=True)
    root = manifest.parent
    target = (root / args.result).resolve()
    if target == root or not target.is_relative_to(root):
        raise ValueError("The report directory must be inside the asset workspace")
    target.mkdir()
    started = time.monotonic()
    batch = None
    report = qa.begin("painter")
    report.update(command=args.command, success=False)
    try:
        report["revision"] = qa.revision(manifest)
        checked = qa.read(args.mesh_report)
        qa.require_pass(checked, "mesh", report["revision"])
        if checked.get("sha256") != report["revision"]["mesh"] or not checked.get("projection"):
            raise ValueError("Incomplete mesh checks")
        batch = PainterBatch(manifest)
        batch.previous_report = args.previous_report
        batch.bake_record = checked.get("bake_copy")
        batch.bake_mesh = checks.bake_path(root, args.mesh_report, checked, batch.spec)
        report.update(asset=batch.spec["asset"], texture_set=batch.texture_set,
                      mesh_report=qa.digest(args.mesh_report), project=str(batch.project))
        if args.bake_report:
            prior = qa.read(args.bake_report)
            if (not (prior.get("bake_performed") or prior.get("prior_bake")) or
                    prior.get("revision") != report["revision"] or not prior.get("success") or
                    prior.get("schema") != qa.FORMAT or prior.get("command") not in ("run", "apply", "verify") or
                    prior.get("texture_set") != batch.texture_set or
                    prior.get("project") != str(batch.project) or prior.get("stage") != "painter" or
                    prior.get("project_sha256") != qa.digest(batch.project)):
                raise ValueError("No matching recorded bake")
            report["prior_bake"] = qa.digest(args.bake_report)
            if batch.bake_mesh:
                if prior.get("bake_copy") != batch.bake_record:
                    raise ValueError("Stacked bake report differs from this mesh check")
                for key in ("bake_copy", "restored_mesh", "assigned_after_reload"):
                    report[key] = prior[key]
        if args.command == "run":
            report["fresh_bake"] = batch.fresh_bake
            report.update(batch.prepare(args.replace_workspace_copy, target))
            report.update(batch.apply())
            report.update(batch.verify(target))
        else:
            batch.open()
            report.update(batch.apply() if args.command == "apply" else batch.verify(target))
        if report["revision"] != qa.revision(manifest):
            raise RuntimeError("Input revision changed during Painter run")
        if args.command != "apply":
            assigned = batch.call("inspect_baking", texture_set=batch.texture_set)["texture_sets"][0]
            maps = [m["usage"] for m in assigned["mesh_maps"] if m["resource"]]
            report["baked_maps"] = maps
            if batch.bake_mesh:
                if checks.assigned(batch) != report.get("assigned_after_reload"):
                    raise RuntimeError("Stacked bake assignments changed on reopen")
                checks.check_mesh(batch, qa.local(root, batch.spec["mesh"], ".fbx"))
                report["game_mesh_verified"] = True
            if not {"AO", "Normal"} <= set(maps):
                raise RuntimeError("Missing baked AO or Normal after reopening")
            if not report.get("bake_performed") and not report.get("prior_bake"):
                qa.issue(report, "BAKE_REVISION", "Verify the original bake revision", "REVIEW")
            mismatches = [k for k, same in report["equal_after_reopen"].items() if not same]
            if mismatches:
                qa.issue(report, "REOPEN_DIFF", "Changed exports: " + ", ".join(mismatches))
            diagnostic = report["exports"].get("diagnostic")
            if diagnostic:
                changed = [k for k in qa.MAPS if diagnostic[k]["sha256"] != report["exports"]["on"][k]["sha256"]]
                if changed:
                    qa.issue(report, "ISOLATION_DIFF", "Changed after layer isolation: " + ", ".join(changed))
            if batch.sources and "cage" not in batch.sources:
                qa.issue(report, "RAY_SETTINGS", "Confirm distance settings against Painter", "REVIEW")
        else:
            qa.issue(report, "APPLY_ONLY", "Run verify to validate the export", "REVIEW")
        report["project_sha256"] = qa.digest(batch.project)
        report["success"] = not any(i["severity"]=="FAIL" for i in report["issues"])
    except Exception as error:
        report["error"] = str(error)
        qa.issue(report, "PAINTER_ERROR", str(error))
    finally:
        if batch and batch.transition:
            report["previous_revision"] = batch.transition
        report["paint_context"] = batch.context_checks if batch else []
        if batch and batch.spec.get("verify_relief") and batch.context_checks:
            report["normal_mixing_verified"] = all(
                item["normal_mixing"] == "Combine" for item in batch.context_checks)
            if not report["normal_mixing_verified"]:
                report["review_required"] = "Normal Mixing = Combine not confirmed. Do not take UI control."
                qa.issue(report, "COMBINE_UNKNOWN", report["review_required"], "REVIEW")
        calls = batch.calls if batch else []
        report.update(painter_operations=len(calls), elapsed_seconds=round(time.monotonic()-started, 2),
                      operations=calls)
        qa.write(target / "report.json", qa.finish(report))
        short = {key: value for key, value in report.items()
                 if key in {"asset", "command", "status", "findings", "success", "error", "painter_operations", "elapsed_seconds",
                            "normal_mixing_verified", "review_required"}}
        short["report"] = str(target / "report.json")
        print(json.dumps(short))
    return qa.CODES[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
