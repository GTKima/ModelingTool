# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Evidence for layer composition, revision transitions and stacked-UV baking."""
from pathlib import Path
import re

import qa_common as qa

CHANNEL_NAMES = {"Roughness": "SpecularRoughness", "Metallic": "BaseMetalness"}


def resource_key(url):
    # Painter renumbers embedded project libraries whenever a saved project opens.
    return re.sub(r"^resource://project\d+/", "resource://project/", url)


def stack(batch):
    """Compare the real top-first tree with a bottom-first manifest, ignoring UIDs."""
    layers = batch.spec.get("layers", [])
    if not layers:
        return []
    wanted = [entry["name"] for entry in reversed(layers)]
    nodes = [node for node in batch.snapshot() if node["name"] in wanted]
    if [n["name"] for n in nodes] != wanted or len(set(wanted)) != len(wanted):
        raise RuntimeError("Painter stack order differs from the bottom-to-top manifest")
    result = []
    for entry, node in zip(reversed(layers), nodes, strict=True):
        name = entry["name"]
        if not node["visible"]:
            raise RuntimeError(f"Layer hidden: {name}")
        row = {"name": name, "channels": {}}
        channels = entry["channels"]
        children = {v["name"]:v for v in node.get("children", [])}
        if len(channels) > 1 and set(children) != set(channels):
            raise RuntimeError(f"Group contents changed: {name}")
        for ch, config in channels.items():
            layer = children[ch] if len(channels) > 1 else node
            actual = batch.call("get_fill_sources", uid=layer["uid"])["channels"]
            channel = CHANNEL_NAMES.get(ch, ch)
            url = actual.get(channel, {}).get("resource_url")
            expected = batch.resources.get(config["image"])
            if (not layer["visible"] or len(actual) != 1 or not url or
                    (expected and resource_key(url) != resource_key(expected))):
                raise RuntimeError(f"Invalid layer binding: {name}/{ch}")
            row["channels"][ch] = resource_key(url)
        if entry.get("mask"):
            mask = node["mask"]
            fills = [e for e in mask["effects"] if e["type"] == "FillEffectNode" and e["visible"]]
            if not mask["enabled"] or len(fills) != 1:
                raise RuntimeError(f"Missing active mask: {name}")
            url = batch.mask_source(fills[0]["uid"])
            expected = batch.resources.get(entry["mask"])
            if not url or (expected and resource_key(url) != resource_key(expected)):
                raise RuntimeError(f"Invalid mask binding: {name}")
            row["mask"] = resource_key(url)
        result.append(row)
    return result


def isolate(batch, output, reference):
    """Measure individual edits separately from the final saved-state exports."""
    targets = qa.layer_targets(batch.spec)
    if not targets:
        return {}
    roots = {item["name"]: item for item in batch.snapshot()}
    layers = {item["name"]: item for item in batch.spec["layers"]}
    results = {}
    for i, (name, maps) in enumerate(targets.items()):
        layer = roots[name]
        channel = next(iter(layers[name]["channels"]))
        channel = CHANNEL_NAMES.get(channel, channel)
        try:
            batch.call("set_layer_properties", uid=layer["uid"], visible=False, channel=channel)
            muted = batch.export(output / f"isolated_{i:02}")
        finally:
            batch.call("set_layer_properties", uid=layer["uid"], visible=True, channel=channel)
        results[name] = {key: muted[key] for key in maps}
        for key in maps:
            if muted[key]["sha256"] == reference[key]["sha256"]:
                raise RuntimeError(f"Layer has no effect on {key}: {name}")
    return results


def previous(batch, replace, output):
    """Only an explicitly named previous revision in this asset directory may be replaced."""
    path = replace.resolve(strict=True)
    if path == batch.project or not path.is_relative_to(batch.root) or path.suffix.lower() != ".spp":
        raise ValueError("Previous SPP must be a different workspace revision")
    if not batch.previous_report:
        raise ValueError("Supply --previous-report for the approved workspace copy")
    prior = qa.read(batch.previous_report)
    if (prior.get("schema") != qa.FORMAT or prior.get("stage") != "painter" or
            prior.get("status") != "PASS" or not prior.get("success") or prior.get("mock") or
            prior.get("asset") != batch.spec["asset"] or prior.get("texture_set") != batch.texture_set or
            Path(prior["project"]).resolve() != path or qa.digest(path) != prior["project_sha256"]):
        raise RuntimeError("Wrong asset, unverified or modified previous project")
    def state():
        info = batch.call("inspect_paint_context", texture_set=batch.texture_set)
        if not info["ready"] or Path(info["path"]).resolve() != path or info["texture_set"] != batch.texture_set:
            raise RuntimeError("Busy or different Painter session")
        return info
    original = state()
    evidence = dict(previous=str(path), previous_sha256=prior["project_sha256"],
                    previous_report=qa.digest(batch.previous_report), dirty=original["needs_saving"])
    if original["needs_saving"]:
        # Save before any export. The connector also creates its own recovery copy on transition.
        backup = output / "unsaved_session.spp"
        snapshot = batch.snapshot()
        copied = batch.call("save_project_copy", output_path=str(backup), mode="Full")
        if (not copied["original_unchanged"] or not backup.stat().st_size or
                Path(copied["original_project"]).resolve() != path):
            raise RuntimeError("Could not preserve the current session")
        evidence["session_backup"] = {"path": str(backup), "sha256": qa.digest(backup)}
        current = batch.export(output / "previous_session")
        matches = {k:current[k]["sha256"] == prior["exports"]["reopened"][k]["sha256"] for k in qa.MAPS}
        evidence["export_matches"] = matches
        qa.write(output / "preserved.json", evidence)
        if not all(matches.values()) or batch.snapshot() != snapshot:
            raise RuntimeError("Unsaved workspace edits differ from the prior export. Session kept open")
    if state()["needs_saving"] != original["needs_saving"] or qa.digest(path) != prior["project_sha256"]:
        raise RuntimeError("Previous project changed during backup")
    return evidence


def check_mesh(batch, expected):
    current = batch.call("project_info")
    if (not current["open"] or Path(current["path"] or "").resolve() != batch.project or
            current["texture_sets"] != [batch.texture_set]):
        raise RuntimeError("Unexpected Painter project or Texture Set during mesh reload")
    response = batch.remote.execute_python_json("""
import substance_painter.project as project
result = {"busy": project.is_busy(), "mesh": project.last_imported_mesh_path()}
""")
    if (not response["success"] or response["data"]["busy"] or
            Path(response["data"]["mesh"]).resolve() != expected):
        raise RuntimeError("Painter busy or unexpected mesh during reload")


def reload_mesh(batch, before, after):
    check_mesh(batch, before)
    job = batch.call("start_mesh_reload", mesh_file_path=str(after), confirm=True,
                     import_cameras=False, preserve_strokes=True)
    batch.wait_for_job("get_mesh_reload_job", job["job_id"])
    check_mesh(batch, after)


def assigned(batch):
    state = batch.call("inspect_baking", texture_set=batch.texture_set)
    if state.get("busy"):
        raise RuntimeError("Painter still baking")
    row, = state["texture_sets"]
    return {item["usage"]:resource_key(item["resource"]) for item in row["mesh_maps"] if item["resource"]}


def bake_path(root, mesh_report, checked, spec):
    evidence = checked.get("bake_copy")
    if not spec.get("approved_uv0", {}).get("stacks"):
        if evidence:
            raise ValueError("Unexpected bake copy")
        return None
    if not evidence or evidence["game_sha256"] != checked["sha256"] or not evidence["duplicate_charts"]:
        raise ValueError("Missing checked bake copy for stacked UVs")
    file = qa.local(root, mesh_report.resolve().parent / evidence["file"], ".fbx")
    if qa.digest(file) != evidence["sha256"] or file == qa.local(root, spec["mesh"], ".fbx"):
        raise ValueError("Incorrect bake copy")
    return file
