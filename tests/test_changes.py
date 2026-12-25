# SPDX-FileCopyrightText: 2026 GodTierStudio
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import json
from pathlib import Path
from unittest.mock import Mock
import pytest
import painter_batch as runner


def make_batch(tmp_path,monkeypatch,flag):
    for key in ("MESH","PROJECT","RESOURCE","EXPORT"):
        monkeypatch.setenv("SP_MCP_"+key+"_ROOTS",str(tmp_path))
    example=Path(runner.__file__).parent/"asset.example.json"
    spec=json.loads(example.read_text('utf8'))
    assert spec['fresh_bake'] is True
    if flag is None:
        spec.pop('fresh_bake')
    else:
        spec['fresh_bake']=flag
    path=tmp_path/'test.json'
    path.write_text(json.dumps(spec),'utf8')
    mesh=tmp_path/spec['mesh']
    mesh.parent.mkdir()
    mesh.write_bytes(b'FBX test')
    b=runner.PainterBatch(path)
    b.remote=None
    b.ops=Mock(spec=runner.PainterOperations)
    b.ops.project_info.side_effect=[dict(open=False),dict(open=True,texture_sets=[b.texture_set])]
    b.ops.create_project.return_value=dict(job_id='create')
    b.ops.inspect_baking.return_value=maps('Normal','AO')
    b.ops.get_project_creation_job.return_value=b.ops.get_bake_job.return_value=dict(job={'status':'success'},busy=False)
    b.ops.preflight_bake.return_value={'ready':True}
    b.ops.start_bake.return_value={'job_id':'bake'}
    return b


def maps(*names):
    return dict(texture_sets=[dict(mesh_maps=[dict(usage=k,resource='resource://project1/'+k) for k in names])])


def test_fresh_blocks_existing_project_before_connection(tmp_path,monkeypatch):
    b=make_batch(tmp_path,monkeypatch,True)
    b.project.write_bytes(b"original")
    with pytest.raises(FileExistsError,match='fresh_bake'):
        b.prepare(None,tmp_path)
    assert b.project.read_bytes()==b'original'
    assert b.ops.mock_calls==[]


def test_forced_bake_even_when_maps_assigned(tmp_path,monkeypatch):
    b=make_batch(tmp_path,monkeypatch,True)
    result=b.prepare(None,tmp_path)
    assert result['bake_performed'] and b.calls.count('start_bake')==1
    b.ops.save_project.assert_called_once()
    assert b.calls.index('get_bake_job')<b.calls.index('save_project')


@pytest.mark.parametrize("flag",[None,False])
def test_existing_verified_project_can_resume(tmp_path,monkeypatch,flag):
    b=make_batch(tmp_path,monkeypatch,flag)
    b.project.write_bytes(b'original')
    b.ops.open_project.return_value={'mesh_file_path':str(tmp_path/b.spec["mesh"]), 'texture_sets':[b.texture_set]}
    assert not b.prepare(None,tmp_path)['bake_performed']
    b.ops.start_bake.assert_not_called()


def test_preflight_failure_does_not_use_old_maps(tmp_path,monkeypatch):
    b=make_batch(tmp_path,monkeypatch,True)
    b.ops.preflight_bake.return_value={'ready':False,'errors':['UV']}
    with pytest.raises(RuntimeError,match="preflight"):
        b.prepare(None,tmp_path)
    b.ops.start_bake.assert_not_called()
    b.ops.save_project.assert_not_called()


def test_missing_normal_blocks_save(tmp_path,monkeypatch):
    b=make_batch(tmp_path,monkeypatch,True)
    b.ops.inspect_baking.side_effect=[maps("AO","Normal"),maps("AO")]
    with pytest.raises(RuntimeError,match="did not assign"):
        b.prepare(None,tmp_path)
    b.ops.save_project.assert_not_called()


def test_invalid_flag(tmp_path,monkeypatch):
    with pytest.raises(ValueError,match="JSON boolean"):
        make_batch(tmp_path,monkeypatch,"false")
