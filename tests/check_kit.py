# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Run on the assembled ZIP in an unused folder. Does not connect to Painter."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from package import FILES, VERSION


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def run(cmd, expected=0):
    result = subprocess.run(list(map(str,cmd)),timeout=900)
    if result.returncode!=expected:
        raise RuntimeError(f"Expected code {expected}, got {result.returncode} for {cmd}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--blender",default="blender")
    args=parser.parse_args()
    work=args.out.resolve()
    work.mkdir(parents=True)
    archive=HERE.parent/"dist"/(VERSION+".zip")
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == [VERSION + "/" + name for name in FILES]
        for member in z.namelist():
            if (not member.startswith(VERSION+"/") or
                    not (work/member).resolve().is_relative_to(work/VERSION)):
                raise ValueError(member)
            assert z.read(member)==(HERE.parent/member.split("/",1)[1]).read_bytes()
        z.extractall(work)
    driver=[sys.executable,work/VERSION/"pipeline/asset_qa.py"]
    blender=[args.blender,"--background","--factory-startup","--disable-autoexec",
             "--python-exit-code","1","--python"]
    models=work/"models"
    run([*blender,HERE/"blender_regression.py","--",models])
    for case in ("custom","td_drift","flip","inward","td_low","pinch","stretch"):
        check=models/(case+"_run")
        original=models/(case+".fbx")
        digest=hashlib.sha256(original.read_bytes()).digest()
        expected={"pinch":1,"stretch":2}.get(case,0)
        run([*driver,"mesh",models/(case+".json"),check,"--repair","--blender",args.blender],expected)
        result=read(check/"mesh.json")
        assert hashlib.sha256(original.read_bytes()).digest()==digest
        if not expected:
            assert [item["status"] for item in result["attempts"]]==["FAIL","PASS"]
            assert result["sha256"]!=digest.hex()
        else:
            assert len(result["attempts"])==1
    root=work/"mock_delivery"
    root.mkdir()
    for source in ("covered.fbx","covered.blend"):
        shutil.copyfile(models/source,root/source)
    spec=read(models/"covered.json")
    spec.update(texture_resolution=512,texel_density_px_cm=1.28)
    for item in spec["approved_uv0"]["waivers"]:
        item["min_px_cm"]=0.5
    manifest=root/"asset.json"
    manifest.write_text(json.dumps(spec),encoding="utf8")
    run([*driver,"mesh",manifest,root/"preflight","--blender",args.blender])
    run([*blender,HERE/"delivery_fixture.py","--",root])
    cmd=["--blender",args.blender,"--delivery",root/"delivery","--mesh-report",
         root/"preflight/mesh.json","--painter-report",root/"mock-painter.json"]
    run([*driver,"final",manifest,root/"ok",*cmd])
    verdict=read(root/"ok/Asset_QA.json")
    assert verdict["status"]=="PASS" and verdict["test_fixture"]
    counts=verdict["summary"]["density_counts"]
    assert counts==dict(passed=10,waived=2,review=0,failed=0)
    assert len(verdict["summary"]["waived"])==2
    assert all(row["min_px_cm"]==.5 and abs(row["px_cm"]-.64)<.001
               for row in verdict["summary"]["waived"])
    (root/"delivery/T_Crate_ORM.png").rename(root/"held_out.png")
    run([*driver,"final",manifest,root/"missing",*cmd],1)
    assert read(root/"missing/Asset_QA.json")["status"]=="FAIL"
    print("Offline ZIP integration passed. Painter project and export evidence simulated.")


if __name__=="__main__":
    main()
