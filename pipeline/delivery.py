# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Inspect the delivered blend and PNG pixels in a disposable Blender process."""
import hashlib
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa


def pixels(path, size):
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        img.alpha_mode = 'CHANNEL_PACKED'
        img.colorspace_settings.name = 'Non-Color'
        if list(img.size) != [size, size]:
            raise ValueError(f"{path.name}: wrong image dimensions")
        buf = np.empty(size*size*4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        return buf.reshape(size, size, 4)
    finally:
        bpy.data.images.remove(img)


def compare(current, old, mask, key, cfg, result, report):
    # Same UVs, same material setup, approved joint region only. Bottom-left origin.
    threshold = qa.number(cfg.get("delta", 0.1), 0, 1)
    changed, maximum, samples = 0, 0., []
    for i in range(0,len(mask),128):
        s = slice(i,i+128)
        channels = 3 if key=="Normal_DX" else 1
        delta = abs(current[s,:,:channels] - old[s,:,:channels]).max(axis=2)
        region = mask[s]
        maximum = max(maximum,float(delta.max(where=region, initial=0)))
        hits = (delta > threshold) & region
        changed += int(hits.sum())
        if len(samples)<10 and hits.any():
            samples.extend([[int(x),int(y)+i] for y,x in np.argwhere(hits)[:10-len(samples)]])
    result["joint_comparison"] = {"pixels": int(mask.sum()), "changed": changed,
                                  "max_delta": maximum, "examples_xy": samples}
    if changed:
        qa.issue(report,"JOINT_CHANGE",f"{key}: inspect {changed} changed joint pixels","REVIEW")


def inspect_maps(spec, folder, root, report):
    cfg = spec.get("joint_check")
    n = spec["texture_resolution"]
    if spec.get("changed_joints") and not cfg:
        qa.issue(report,"JOINT_BASELINE","Compare changed joints with the original before delivery","REVIEW")
    if cfg:
        if cfg.get("aligned") is not True:
            raise ValueError("Reproject the reference maps onto the final UV layout first")
        mask = pixels(qa.local(root,cfg["mask"],".png"),n)[:,:,0] > 0.5
        if not mask.any():
            raise ValueError("Empty comparison mask")
    for key in qa.MAPS:
        name = f'T_{spec["asset"]}_{key}.png'
        p = folder / name
        im = pixels(p,n)
        row = report["images"][key] = {"sha256": qa.digest(p), "resolution": n}
        if key == "Normal_DX":
            invalid = 0
            samples = []
            for i in range(0,n,128):
                v = im[i:i+128,:,:3]*2-1
                length2 = np.einsum("ijk,ijk->ij", v, v)
                bad = (length2 < .81) | (length2 > 1.21) | (v[:,:,2] < -.01)
                invalid += int(bad.sum())
                if bad.any() and len(samples)<12:
                    samples.extend([[int(x),int(y)+i] for y,x in np.argwhere(bad)[:12-len(samples)]])
            row.update(suspect_pixels=invalid, examples_xy=samples)
            if invalid:
                qa.issue(report,"NORMAL_PIXELS",f"Check {invalid} unusual tangent normals in PNG","REVIEW")
        if cfg and key in ("Normal_DX","ORM"):
            old = pixels(qa.local(root,cfg[key],".png"), n)
            compare(im,old,mask,key,cfg,row,report)
            del old
        del im


def inspect_layers(spec, folder, root, painter, report):
    """Check actual pixel channels, not just different PNG containers."""
    targets = qa.layer_targets(spec)
    size = spec["texture_resolution"]
    effects = report["layer_effects"] = {}
    for key in qa.MAPS:
        layers = [name for name in targets if key in targets[name]]
        if not layers:
            continue
        final = pixels(folder / f'T_{spec["asset"]}_{key}.png', size)
        for name in layers:
            muted = pixels(qa.local(root, painter["isolated"][name][key]["filename"], ".png"), size)
            stats = effects.setdefault(name, {})
            # One code value of Normal drift alone is not proof of real relief.
            for channel in ([targets[name][key]] if key != "ORM" else targets[name][key]):
                indices = slice(0, 3) if channel == "rgb" else "rgb".index(channel)
                maximum = 0.
                count = 0
                for i in range(0, size, 128):
                    tile = (slice(i, i+128), slice(None), indices)
                    delta = np.abs(final[tile] - muted[tile])
                    if delta.ndim == 3:
                        delta = delta.max(axis=2)
                    maximum = max(maximum, float(delta.max()))
                    count += int((delta > (1.5 if key == "Normal_DX" else .5)/255).sum())
                stats[key+"."+channel] = {"changed_pixels":count, "max_delta":maximum}
                if not count:
                    qa.issue(report, "LAYER_EFFECT", f"Check {name}: no clear effect on {key}.{channel}",
                             "REVIEW" if maximum else "FAIL")
            del muted
        del final


def inspect_scene(spec, folder, report):
    blend = folder / (spec["asset"] + ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False, use_scripts=False)
    report["blend_sha256"] = qa.digest(blend)
    by_hash = {v["sha256"]: k for k,v in report["images"].items()}
    found = set()
    materials = {slot.material for o in bpy.context.scene.objects if o.type=="MESH"
                 for slot in o.material_slots if slot.material and slot.material.node_tree}
    for mat in materials:
        todo = [node for node in mat.node_tree.nodes if node.type=="OUTPUT_MATERIAL" and node.is_active_output]
        visited = set()
        while todo:
            node = todo.pop()
            if node in visited:
                continue
            visited.add(node)
            todo.extend(link.from_node for inp in node.inputs for link in inp.links)
            if node.type!="TEX_IMAGE" or not node.image or not node.image.packed_file:
                continue
            image = node.image
            key = by_hash.get(hashlib.sha256(image.packed_file.data).hexdigest())
            if key:
                expected = "sRGB" if key=="BaseColor" else "Non-Color"
                if image.colorspace_settings.name != expected:
                    qa.issue(report, "COLOR_SPACE", f"{key}: expected {expected}")
                found.add(key)
    report["connected_packed_maps"] = sorted(found)
    if found != set(qa.MAPS):
        qa.issue(report, "PACKED_MAPS", "Check packed bytes and material links for " +
                 ", ".join(sorted(set(qa.MAPS)-found)), "REVIEW")


def main(args):
    spec_path, folder, output = map(lambda p: Path(p).resolve(),args[:3])
    report = qa.begin("delivery")
    try:
        spec = qa.read(spec_path)
        report.update(revision=qa.revision(spec_path),images={})
        inspect_maps(spec,folder,spec_path.parent,report)
        if qa.layer_targets(spec):
            inspect_layers(spec, folder, spec_path.parent, qa.read(args[3]), report)
        inspect_scene(spec,folder,report)
    except Exception as exc:
        qa.issue(report,"DELIVERY_ERROR",str(exc))
    qa.write(output,qa.finish(report))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
