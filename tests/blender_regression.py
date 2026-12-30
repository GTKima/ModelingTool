# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

"""Generate independent, small FBX fixtures. Run in background Blender only."""
import bpy, sys, pathlib, json, math
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"pipeline"))
import mesh_qa, qa_common as qa
import delivery
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from delivery_fixture import png
import island_cases
dst=pathlib.Path(sys.argv[sys.argv.index('--')+1]).resolve()
dst.mkdir(parents=True)
def make(case):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts=[(-.5,-.5,-.5),(.5,-.5,-.5),(.5,.5,-.5),(-.5,.5,-.5),(-.5,-.5,.5),(.5,-.5,.5),(.5,.5,.5),(-.5,.5,.5)]
    sides=[[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
    if case=='open': sides=sides[:-1]
    faces=[]; ids=[]
    for k,side in enumerate(sides):
        for indexes in [(0,1,2),(0,2,3)]:
            if case=='inward' or (case=='flip' and k==0): indexes=indexes[::-1]
            faces.append([side[i] for i in indexes])
            ids.append((k,indexes))
    if case=='pinch':
        small=[tuple(a/2-.25 for a in v) for v in verts]
        verts=small+[tuple(a+.5 for a in v) for v in small[1:]]
        faces+=[[6 if vi==0 else (vi+7) for vi in f] for f in list(faces)]
        ids+=[(k+6,local) for k,local in list(ids)]
    if case in ('cage','high','offset','tiny'):
        size={'high':1.04,'cage':1.2,'offset':1.05,'tiny':.3}[case]
        verts=[(x*size+(0.1 if case=='offset' else 0), y*size, z*size) for x,y,z in verts]
    me=bpy.data.meshes.new(case)
    me.from_pydata(verts,[],faces)
    me.update()
    ob=bpy.data.objects.new('SM_'+case,me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    me.materials.append(bpy.data.materials.new('M_cube'))
    for lay in range(3 if case=='uv_extra' else 2):
        uv=me.uv_layers.new(name='UV'+str(lay))
        for f,(k,local) in zip(me.polygons,ids):
            place=0 if lay==0 and case=='overlap' and k==1 else k
            if case=="triple" and lay==0 and k<3: place=0
            x=.165+(place%3)*.335; y=.30+(place//3)*.40
            if lay==1 and case=='uv1_overlap' and k==1:x=.165
            if case=='pinch': x=.15+.23*(k%4); y=.2+.3*(k//4)
            size=.125 if case=='pinch' else .25
            if case=='td_drift' and lay==0: size=[.125,.25*math.sqrt(1.75),.25,.25,.25,.25][k]
            if case=='td_low' and lay==0: size=.125
            if case=='padding' and lay==0 and k==1: x=.165+.25+1/4096
            for li,idx in zip(f.loop_indices,local):
                u,v=[(-1,-1),(1,-1),(1,1),(-1,1)][idx]
                if case=='stretch' and lay==0 and k==0:
                    u*=1.4
                    v/=1.4
                    x=.19
                uv.data[li].uv=(x+u*size/2,y+v*size/2)
    me.uv_layers.active_index=0
    me.uv_layers[0].active_render=True
    if case=='custom':
        for f in me.polygons:f.use_smooth=True
        me.normals_split_custom_set([tuple(-f.normal) for f in me.polygons for li in f.loop_indices])
    me.update()
    if case=='multi':
        second=ob.copy()
        second.data=me.copy()
        second.name="Neighbour"
        second.location.x=2.5
        bpy.context.collection.objects.link(second)
        second.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(dst/(case+'.fbx')),use_selection=True,use_tspace=True,use_triangles=True,bake_anim=False,mesh_smooth_type='FACE')
    spec={'triangle_budget':24 if case=='pinch' else 11 if case=='budget' else 12,'texture_resolution':4096,'texel_density_px_cm':10.24,'overall':{'dims':[1,1,1],'tol':.001}}
    spec.update(mesh=case+'.fbx',asset="Cube",texture_set="M_cube",project="cube.spp",verify_relief=[])
    (dst/(case+'.json')).write_text(json.dumps(spec),encoding='utf-8')

cases = {
    'clean':None, 'budget':'BUDGET', 'open':'NON_MANIFOLD_EDGES',
    'inward':'NONPOSITIVE_COMPONENT_VOLUME', 'flip':'INCONSISTENTLY_WOUND_EDGES',
    'td_drift':'TD_ISLAND', 'td_low':'TD_GLOBAL', 'overlap':'UV_OVERLAP',
    'uv1_overlap':'UV_OVERLAP', 'uv_extra':'UV_CHANNELS', 'custom':'INVERTED_NORMAL',
    'padding':'UV_PADDING', 'pinch':'NON_MANIFOLD_VERTICES', 'stretch':'UV_STRETCH',
    'triple':'UV_OVERLAP',
}
results = {}


def check(name, spec, code):
    inp = dst/(name+".json")
    if not inp.exists():
        qa.write(inp,spec)
    out = dst/(name+".report.json")
    try:
        mesh_qa.main([dst/spec['mesh'],out,inp])
    except RuntimeError:
        if not code:
            raise
    data = qa.read(out)
    observed = [issue['code'] for issue in data['issues']]
    assert code in observed if code else not observed, (name, code, data['findings'])
    expected = "PASS" if not code else "REVIEW" if code in ("UV_STRETCH","TD_VIEW_REVIEW","TD_GLIMPSE") else "FAIL"
    assert data['status']==expected, (name,data['findings'])
    results[name]=dict(status=data['status'], codes=observed)
    if name in ('overlap','triple'):
        assert abs(data["uv"]["UV0"]["overlap_atlas_pct"]-6.25)<1e-4
    if name=="td_drift":
        assert len(data["uv"]["UV0"]["islands"])==6
        assert abs(data["uv"]["UV0"]["overall_density_px_cm"]-10.24)<1e-4
    return data


for case, expected in cases.items():
    make(case)
    spec = qa.read(dst/(case+'.json'))
    data=check(case,spec,expected)
    if case=='overlap':
        rows=data['uv']['UV0']['islands']
        pair={"fingerprints":[r['fingerprint'] for r in rows[:2]], "reason":"Identical repeats"}
        spec['approved_uv0']={"stacks":[pair]}
        accepted = check(case+'_approved',spec,None)
        proof = accepted["bake_copy"]
        assert proof["duplicate_charts"] == 1 and proof["triangles_shifted"] == 2
        assert proof["sha256"] == qa.digest(dst/proof["file"]) != qa.digest(dst/spec["mesh"])
        assert proof["game_sha256"] == qa.digest(dst/spec["mesh"])
        pair['fingerprints'][1]="uv0-v1-"+"0"*64
        check(case+'_stale',spec,'UV_APPROVAL_EXPIRED')
    if case == 'triple':
        rows = data["uv"]["UV0"]["islands"]
        spec["approved_uv0"] = {"stacks":[dict(fingerprints=[rows[a]["fingerprint"], rows[b]["fingerprint"]],
                                                reason="Three identical faces") for a,b in [(0,1),(1,2),(0,2)]]}
        triple = check("triple_approved",spec,None)["bake_copy"]
        assert triple["duplicate_charts"] == 2 and len(triple["representatives"]) == 1
        assert triple["triangles_shifted"] == 4
        spec["approved_uv0"]["stacks"].pop()
        assert "bake_copy" not in check("triple_incomplete",spec,"UV_OVERLAP")
    if case=='td_drift':
        assert [round(r["px_cm"],2) for r in data["uv"]["UV0"]["islands"][:2]]==[5.12,13.55]

island_cases.run(dst,check)

for case in ('cage','high','offset','tiny','multi'):
    make(case)
spec=qa.read(dst/'clean.json')
for case,config,expected in [
        ('valid_cage',dict(high='high.fbx',cage='cage.fbx'),None),
        ('intersecting',dict(high='high.fbx',cage='offset.fbx'),'CAGE_INTERSECTION'),
        ('missed',dict(high='tiny.fbx',cage='cage.fbx'),'PROJECTION_MISS'),
        ('offset_distance',dict(high='high.fbx',front_m=.05),None),
        ('wrong_target',dict(high='multi.fbx',cage='cage.fbx',
                             targets={str(i):'Neighbour' for i in range(12)}),'PROJECTION_NEIGHBOUR'),
        ('wrong_order',dict(high='high.fbx',cage='flip.fbx'),'MESH_ERROR')]:
    check(case,dict(spec,projection=config),expected)
for key,col in [("BaseColor",(120,120,120)),("ORM",(255,127,0)),("Normal_DX",(128,128,255))]:
    png(dst/("T_Cube_"+key+".png"),col,128)
png(dst/"white.png",(255,255,255),128)
png(dst/"black.png",(0,0,0),128)
spec.update(texture_resolution=128, changed_joints=True)
for case,baseline,expect in [('no_mask',None,'JOINT_BASELINE'),('match','T_Cube_ORM.png',None),
                             ('ao_diff','black.png','JOINT_CHANGE'),('normal_diff','T_Cube_ORM.png','JOINT_CHANGE'),
                             ('bad_normal','T_Cube_ORM.png','NORMAL_PIXELS')]:
    if baseline:
        spec['joint_check']=dict(aligned=True,mask='white.png',ORM=baseline,
                                 Normal_DX='black.png' if case=='normal_diff' else 'T_Cube_Normal_DX.png')
    if case=='bad_normal':
        png(dst/'T_Cube_Normal_DX.png',(0,0,0),128)
    data=qa.begin("delivery")
    data['images']={}
    delivery.inspect_maps(spec,dst,dst,data)
    codes=[i["code"] for i in data['issues']]
    assert codes==([expect] if expect else []), (case,codes)
    results[case]=dict(status=qa.finish(data)['status'], codes=codes)
# The changed ORM red channel cannot prove a change in roughness (green).
for test, colour, expected in [("wear_ok",(255,141,0),"PASS"),("wear_ao_only",(128,127,0),"FAIL")]:
    png(dst/"wear_off.png",colour,128)
    config = dict(spec,layers=[dict(name="wear", mask="mask.png", channels={"Roughness":{}})])
    paint = {"isolated":{"wear":{"ORM":{"filename":"wear_off.png"}}}}
    doc = qa.begin("delivery")
    delivery.inspect_layers(config,dst,dst,paint,doc)
    assert qa.finish(doc)["status"] == expected
    results[test] = dict(status=doc["status"], codes=[i["code"] for i in doc["issues"]])
qa.write(dst/'regression.json',results)
print("Verified",len(results),"mesh, projection and pixel cases")
