# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Drive isolated Blender QA and bind the reports to one five-file delivery."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import qa_common as qa

HERE = Path(__file__).resolve().parent


def blender(executable, script, log, *params):
    cmd = [str(executable), "--background", "--factory-startup", "--disable-autoexec",
           "--python-exit-code", "1", "--python", str(HERE / script), "--", *map(str, params)]
    with log.open("xb") as handle:
        return subprocess.run(cmd,stdout=handle,stderr=subprocess.STDOUT,timeout=900).returncode


def summary(report, path):
    print(json.dumps({"status": report["status"], "findings": report["findings"],
                      "report": str(path), "manifest": report.get("manifest"),
                      "next": report.get("next"), "metrics":report.get("summary"), "fixture":report.get("test_fixture")}, ensure_ascii=True))
    return qa.CODES[report["status"]]


def mesh(args):
    root, manifest, out = args.manifest.parent, args.manifest, args.out
    attempts = []
    report = qa.begin("mesh")
    try:
        for n in (1,2):
            spec = qa.read(manifest)
            source = qa.local(root, spec["mesh"], ".fbx")
            path = out / f"attempt-{n}.json"
            rc = blender(args.blender, "mesh_qa.py", out/f"attempt-{n}.log",source,path,manifest)
            report = qa.read(path)
            if (report["status"]=="PASS") != (rc==0):
                raise RuntimeError("Blender exit and mesh report disagree")
            codes = {item["code"] for item in report["issues"]}
            attempts.append(dict(attempt=n,status=report["status"],codes=sorted(codes),
                                 manifest=str(manifest),report=path.name))
            if (n==2 or not args.repair or not codes or not codes <= qa.REPAIRABLE or
                    spec.get("approved_uv0") or spec.get("uv_intent_source") or spec.get("projection") or spec.get("changed_joints")
                    or spec.get("preserve_source") or spec.get("joint_check")
                    or (spec.get("project") and qa.local(root,spec["project"],".spp").exists())):
                break
            candidate = out / source.name
            if candidate.exists() or blender(args.blender,"repair.py",out/"repair.log",source,path,candidate):
                raise RuntimeError("Correction failed, see repair.log")
            # Keep resource paths relative to the original workspace.
            spec["mesh"] = candidate.relative_to(root).as_posix()
            manifest = root / (args.manifest.stem + "." + out.name + ".candidate.json")
            qa.write(manifest, spec)
    except Exception as exc:
        qa.issue(report, "MESH_RUNNER", str(exc))
    report.update(manifest=str(manifest), attempts=attempts)
    if "UV0" in report.get("uv", {}):
        report["summary"] = {"density_counts":report["uv"]["UV0"]["density_counts"]}
    qa.finish(report)
    report["next"] = {"FAIL":"repair_source_and_recheck","REVIEW":"technical_review",
                      "PASS":"painter"}[report["status"]]
    qa.write(out/"mesh.json", report)
    return summary(report,out/"mesh.json")


def validate_inputs(spec, revision, m, p, mesh_path, root):
    qa.require_pass(m,"mesh",revision)
    qa.require_pass(p,"painter",revision)
    if p.get("review_required") or p.get("success") is not True or p["command"] not in ("run","verify"):
        raise ValueError("Unfinished Painter export")
    if (m["sha256"]!=revision["mesh"] or p["mesh_report"]!=qa.digest(mesh_path)
            or p["asset"]!=spec["asset"] or p["texture_set"]!=spec["texture_set"]):
        raise ValueError("Reports refer to a different mesh, asset or Texture Set")
    if (m["triangles"]>spec["triangle_budget"] or not m["topology"] or not m["projection"]
            or set(m["uv"])!={"UV0","UV1"} or not m["uv"]["UV0"]["islands"]):
        raise ValueError("Incomplete mesh checks")
    project = qa.local(root,spec["project"],".spp")
    if (project.stat().st_size==0 or qa.digest(project)!=p["project_sha256"]
            or Path(p["project"]).resolve()!=project):
        raise ValueError("Painter project changed or missing")
    if not {"AO","Normal"}<=set(p["baked_maps"]) or not (p.get("bake_performed") or p.get("prior_bake")):
        raise ValueError("Missing bake evidence")
    if spec.get("approved_uv0", {}).get("stacks"):
        if (not m.get("bake_copy") or m["bake_copy"] != p.get("bake_copy") or
                p.get("game_mesh_verified") is not True or
                Path(p["restored_mesh"]).resolve() != qa.local(root, spec["mesh"], ".fbx")):
            raise ValueError("Missing stacked bake or restored game mesh evidence")
    if spec.get("layers"):
        expected = [v["name"] for v in reversed(spec["layers"])]
        if (p.get("stack_order_verified") is not True or p.get("reference_mode") != "two_saved_loads"
                or [v["name"] for v in p["verified_stack"]] != expected):
            raise ValueError("Unverified layer order or export reference")
        if any(p["exports"]["diagnostic"][k]["sha256"] != p["exports"]["on"][k]["sha256"]
               for k in qa.MAPS):
            raise ValueError("Layer isolation changed exported maps")
        for name, targets in qa.layer_targets(spec).items():
            for key in targets:
                row = p["isolated"][name][key]
                if (qa.digest(qa.local(root, row["filename"], ".png")) != row["sha256"] or
                        row["sha256"] == p["exports"]["reopened"][key]["sha256"]):
                    raise ValueError(f"Missing or ineffective isolated layer: {name} / {key}")
    if spec["verify_relief"] and (p.get("normal_mixing_verified") is not True
                                  or p.get("relief_changes_normal") is not True):
        raise ValueError("Unverified relief or Normal Mixing")
    for k in qa.MAPS:
        if (p["equal_after_reopen"][k] is not True or
                p["exports"]["on"][k]["sha256"] != p["exports"]["reopened"][k]["sha256"]):
            raise ValueError(f"{k} changed on reopen")


def collect(args, report):
    manifest = args.manifest
    spec = qa.read(manifest)
    rev = qa.revision(manifest)
    report.update(asset=spec["asset"],revision=rev,stages={})
    for stage, path in [("mesh", args.mesh_report), ("painter",args.painter_report)]:
        data = qa.read(path)
        report["stages"][stage] = {"file":str(path.resolve()),"sha256":qa.digest(path),
                                   "status":data["status"]}
        if data.get("revision") != rev or data.get("schema")!=qa.FORMAT or data.get("stage")!=stage:
            raise ValueError(f"Stale or invalid {stage} report")
        if data["status"]!="PASS" or data.get("review_required"):
            qa.issue(report,stage.upper()+"_BLOCKED",f"{stage}: {data.get('findings')}",
                     "REVIEW" if data["status"]=="REVIEW" or data["status"]=="PASS" else "FAIL")
    if report["issues"]:
        return
    m, p = qa.read(args.mesh_report), qa.read(args.painter_report)
    if p.get("mock"):
        report["test_fixture"] = "SIMULATED PAINTER. Not a production bake."
    validate_inputs(spec,rev,m,p,args.mesh_report,manifest.parent)
    report.update(triangles={"actual":m["triangles"],"budget":spec["triangle_budget"]},
                  topology=m["topology"],corner_normals=m["corner_normals"],
                  uv=m["uv"], limits=m["limits"], projection=m["projection"],
                  inspection=m.get("inspection"), approved_uv0=m.get("approved_uv0",{}),
                  painter={k:p.get(k) for k in ("baked_maps","normal_mixing_verified","relief_changes_normal",
                                                "project_sha256","equal_after_reopen","bake_performed",
                                                "stack_order_verified","reference_mode","bake_copy",
                                                "game_mesh_verified","previous_revision")})
    asset, folder = spec["asset"], args.delivery
    expected = {f"SM_{asset}.fbx":rev["mesh"], asset+".blend":None}
    for key in qa.MAPS:
        expected[f"T_{asset}_{key}.png"] = p["exports"]["reopened"][key]["sha256"]
    if set(expected) != {f.name for f in folder.iterdir()}:
        raise ValueError("Delivery must contain exactly the five named game files")
    for name, sha in expected.items():
        if sha and qa.digest(folder/name)!=sha:
            raise ValueError(f"Delivery revision mismatch: {name}")
    path = args.out/"delivery.json"
    extra = [args.painter_report.resolve()] if qa.layer_targets(spec) else []
    if blender(args.blender,"delivery.py",args.out/"delivery.log",manifest,folder,path,*extra):
        raise RuntimeError("Delivery check failed, see delivery.log")
    check = qa.read(path)
    if check.get("revision")!=rev or qa.revision(manifest)!=rev:
        raise ValueError("Delivery inputs changed")
    report["stages"]["delivery"] = check
    if set(check.get("layer_effects", {})) != set(qa.layer_targets(spec)):
        raise ValueError("Missing per-layer pixel checks")
    report["issues"].extend(check["issues"])
    if check["status"]!="PASS":
        if not check["issues"]:
            raise ValueError("Incomplete inspection")
        return
    qa.require_pass(check,"delivery",rev)
    expected[asset+".blend"]=check["blend_sha256"]
    for key in qa.MAPS:
        if expected[f"T_{asset}_{key}.png"]!=check["images"][key]["sha256"]:
            raise ValueError("Checked maps changed")
    if {f.name:qa.digest(f) for f in folder.iterdir()} != expected:
        raise ValueError("Delivery changed during inspection")
    validate_inputs(spec,rev,m,p,args.mesh_report,manifest.parent)
    if any(qa.digest(Path(row["file"])) != row["sha256"]
           for row in (report["stages"]["mesh"],report["stages"]["painter"])):
        raise ValueError("QA inputs changed during delivery inspection")
    report["files"] = expected


def final(args):
    report = qa.begin("asset")
    report["manifest"] = str(args.manifest)
    try:
        collect(args,report)
    except Exception as exc:
        qa.issue(report,"INCOMPLETE",f"{type(exc).__name__}: {exc}")
    qa.finish(report)
    report["next"] = {"FAIL":"fix_and_recheck","REVIEW":"technical_review",
                      "PASS":"visual_acceptance"}[report["status"]]
    if "uv" in report:
        uv = report["uv"]
        report["summary"] = {
            "triangles": report["triangles"],
            "resolution": report["limits"]["texture_resolution"],
            "density_px_cm": uv["UV0"]["overall_density_px_cm"],
            "regular_density_px_cm": uv["UV0"].get("regular_density_px_cm"),
            "density_counts": uv["UV0"].get("density_counts"),
            "waived": uv["UV0"].get("waived",[]),
            "island_range_px_cm": uv["UV0"]["chart_density_min_max_px_cm"],
            "charts": {k:row["charts"] for k,row in uv.items()},
            "overlap_pct": {k:row["overlap_atlas_pct"] for k,row in uv.items()},
            "min_gap_px": {k:row["closest_cross_chart_padding_px"] for k,row in uv.items()},
            "topology_valid": not any(v for k,v in report["topology"].items() if k!="components"),
            "projection": report["projection"]["mode"],
        }
    target = args.out/"Asset_QA.json"
    qa.write(target, report)
    return summary(report,target)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="mode",required=True)
    for cmd in ("mesh","final"):
        parser = commands.add_parser(cmd)
        parser.add_argument("manifest",type=Path)
        parser.add_argument("out",type=Path,help="Unused report directory under asset workspace")
        parser.add_argument("--blender",default="blender")
        if cmd=="mesh":
            parser.add_argument("--repair",action="store_true",help="One pre-bake copy for generated assets")
        else:
            for key in ("mesh-report","painter-report","delivery"):
                parser.add_argument("--"+key,required=True,type=Path)
    args = cli.parse_args()
    args.manifest = args.manifest.resolve()
    args.out = args.out.resolve()
    if not args.out.is_relative_to(args.manifest.parent):
        cli.error("Reports must remain in the asset workspace")
    if args.mode=="final":
        args.delivery = args.delivery.resolve()
        if args.out.is_relative_to(args.delivery):
            cli.error("Keep reports outside the game folder")
    args.out.mkdir(parents=True,exist_ok=False)
    return mesh(args) if args.mode=="mesh" else final(args)


if __name__=="__main__":
    sys.exit(main())
