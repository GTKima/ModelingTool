# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Local Blender integration fixture. Painter evidence is synthetic and labelled."""
import json
import shutil
import struct
import sys
import zlib
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"pipeline"))
import qa_common as qa


def chunk(tag,data):
    return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))


def png(file,colour,size=512):
    pixels = (bytes([0])+bytes(colour)*size)*size
    file.write_bytes(b"\x89PNG\r\n\x1a\n"+
                     chunk(b'IHDR',struct.pack(">IIBBBBB",size,size,8,2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))


def mock_outputs(root, spec):
    # Stand in only for the SPP and exports. Never open a real Painter session.
    project=root/spec['project']
    project.write_bytes(b'MOCK TEST PROJECT')
    folder=root/"mock_maps"
    folder.mkdir()
    maps={}
    for key,colour in zip(qa.MAPS,[(190,130,80),(255,128,0),(128,128,255)]):
        path=folder/(key+".png")
        png(path,colour)
        maps[key]=dict(filename=str(path),sha256=qa.digest(path))
    path=root/"preflight"/"mesh.json"
    p=qa.finish(qa.begin("painter"))
    p.update(mock=True, command="run", success=True, project=str(project),project_sha256=qa.digest(project),
             asset=spec["asset"], texture_set=spec["texture_set"], mesh_report=qa.digest(path),
             revision=qa.read(path)["revision"], baked_maps=["AO","Normal"],bake_performed=True,
             exports=dict(on=maps,reopened=maps),equal_after_reopen={k:True for k in qa.MAPS})
    qa.write(root/"mock-painter.json",p)
    return p


def pack(root, spec, exported):
    folder = root/"delivery"
    folder.mkdir()
    asset=spec["asset"]
    mesh=folder/f"SM_{asset}.fbx"
    shutil.copyfile(root/spec["mesh"],mesh)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(mesh))
    mat = bpy.context.selected_objects[0].data.materials[0]
    mat.use_nodes=True
    graph=mat.node_tree
    graph.nodes.clear()
    output=graph.nodes.new("ShaderNodeOutputMaterial")
    shader=graph.nodes.new("ShaderNodeBsdfPrincipled")
    graph.links.new(shader.outputs[0],output.inputs[0])
    for key in qa.MAPS:
        path=folder/f"T_{asset}_{key}.png"
        shutil.copyfile(exported[key]["filename"],path)
        tex=graph.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(path))
        tex.image.colorspace_settings.name="sRGB" if key=="BaseColor" else "Non-Color"
        tex.image.pack()
        if key=="BaseColor":
            graph.links.new(tex.outputs[0],shader.inputs["Base Color"])
        elif key=="ORM":
            sep=graph.nodes.new("ShaderNodeSeparateColor")
            graph.links.new(tex.outputs[0],sep.inputs[0])
            graph.links.new(sep.outputs[1],shader.inputs["Roughness"])
            graph.links.new(sep.outputs[2],shader.inputs["Metallic"])
        else:
            norm=graph.nodes.new("ShaderNodeNormalMap")
            inv=graph.nodes.new("ShaderNodeVectorMath")
            inv.operation='MULTIPLY_ADD'
            inv.inputs[1].default_value=(1,-1,1)
            inv.inputs[2].default_value=(0,1,0)
            graph.links.new(tex.outputs[0],inv.inputs[0])
            graph.links.new(inv.outputs[0],norm.inputs["Color"])
            graph.links.new(norm.outputs[0],shader.inputs["Normal"])
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/(asset+".blend")))


if __name__=="__main__":
    root=Path(sys.argv[sys.argv.index("--")+1]).resolve()
    spec=qa.read(root/"asset.json")
    report=mock_outputs(root,spec)
    pack(root,spec,report['exports']['reopened'])
