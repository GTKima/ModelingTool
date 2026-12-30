# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Build the portable kit from an explicit allowlist. Python 3.10+."""
from pathlib import Path
import zipfile
import hashlib
ROOT = Path(__file__).resolve().parents[1]
FILES = ("en/AGENTS.md", "ru/AGENTS.md", "pipeline/README.md",
         "pipeline/asset.example.json", "pipeline/mesh_qa.py",
         "pipeline/uv_intent.py", "pipeline/waivers.py", "pipeline/bake_copy.py",
         "pipeline/asset_qa.py", "pipeline/qa_common.py", "pipeline/overlap.py",
         "pipeline/projection.py", "pipeline/repair.py", "pipeline/delivery.py",
         "pipeline/validation.md", "pipeline/painter_batch.py", "pipeline/painter_checks.py",
         "LICENSE", "NOTICE.md",
         "LICENSES/GPL-3.0-or-later.txt", "SubstancePainterMCP.zip")
VERSION = "v7.1"

def main():
    # The supplied MCP remains byte-identical to the v5 connector.
    with zipfile.ZipFile(ROOT / FILES[-1]) as z:
        for member in z.infolist():
            if member.is_dir():
                continue
            assert member.filename.startswith("SubstancePainterMCP/")
            p = ROOT / member.filename
            assert p.resolve().is_relative_to(ROOT / "SubstancePainterMCP")
            def normalized(b):
                return b.replace(b"\r\n", b"\n")
            if normalized(z.read(member)) != normalized(p.read_bytes()):
                raise ValueError(f"Bundled MCP differs from {member.filename}")
    dest = ROOT / "dist" / (VERSION + ".zip")
    dest.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dest, "w") as out:
        for name in FILES:
            data = (ROOT / name).read_bytes()
            if name.endswith("AGENTS.md") and VERSION.encode() not in data:
                raise ValueError("Instruction version does not match the package")
            item = zipfile.ZipInfo(VERSION + "/" + name, date_time=(2026, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(item, data)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None and len(z.namelist()) == len(FILES)
    print(dest.name, hashlib.sha256(dest.read_bytes()).hexdigest())

if __name__ == "__main__":
    main()
