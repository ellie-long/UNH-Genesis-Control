import csv
from importlib import import_module
from datetime import datetime,timezone
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as E
import pytest
import numpy as np
from archive_2.run import load_package


ROOT = Path(__file__).resolve().parents[1] / 'archive_2'


@pytest.fixture
def module():
    package = load_package()
    return lambda name: import_module(f'{package}.{name}')


def test_settings_are_independent(module,tmp_path):
    cfg=module('tools.config')
    configs=[cfg.load(name,data_root=tmp_path) for name in cfg.SUBSYSTEMS]
    assert len({c['server_port'] for c in configs})==4
    assert len({c['control_prefix'] for c in configs})==4
    assert len({c['output'] for c in configs})==4
    assert all(c['save_interval_s']==60 for c in configs)   # Ells, 2026-12-14 (question 106)
    assert configs[0]['magnet_fill']['enabled'] is False


def test_csv_scalar_missing_nonfinite(module,tmp_path):
    w=module('tools.writers').CSVWriter(tmp_path,'cryo',['A','B'])
    w.append({'A':2,'B':float('nan')});w.append({});w.close()
    with w.path.open() as f:rows=list(csv.reader(f))
    assert rows[0]==['timestamp_utc','A','B']
    assert rows[1][1:]==['2',''];assert rows[2][1:]==['','']
    assert 'cryo_' in w.path.name


def test_fill_sampling_future_option(module):
    Sampling=module('cryo.sampling').Sampling
    clock=[0.0]
    s=Sampling(5,dict(enabled=True,active_pv='TEST:FILL',interval_s=.5,settling_time_s=10),now=lambda:clock[0])
    assert s.effective==.5 # configured unknown-status fallback
    s.update(0);assert s.effective==5
    s.update(1);assert s.effective==.5
    clock[0]=1;s.update(0);assert s.effective==.5
    clock[0]=11;assert s.effective==5
    s.normal=.1;s.update(1);assert s.effective==.1 # fill never slows a faster normal rate
    s.update(None);assert s.effective==.1
    with pytest.raises(ValueError):Sampling(5,dict(enabled=True))


def test_burns_capture_immutable_parameters_and_embed_waveform(module,tmp_path):
    BurnLogger=module('ssrf.event_logger').BurnLogger
    params={'FM_PERIOD_S':.1,'FM_REPEATS':2,'VLOW_V':-1,'VHIGH_V':1}
    root=tmp_path/'sessions'
    for session in ('S1','S2'):
        folder=root/session;folder.mkdir(parents=True)
        np.savez(folder/'waveform_data.npz',normalized_samples=np.linspace(-1,1,32),physical_voltage_v=np.linspace(-1,1,32),period_s=[.1])
    log=BurnLogger(tmp_path,sample_count=32,session_data_root=root)
    log.transition('IDLE',params)
    log.transition('RUNNING',params,session_id='S1')
    params['VHIGH_V']=99
    log.transition('RUNNING',params)
    log.transition('COMPLETE',params)
    log.transition('COMPLETE',params)
    log.transition('RUNNING',params,session_id='S2')
    log.transition('ABORTED',params)
    log.close()
    rows=[json.loads(line) for line in log.writer.path.read_text().splitlines()]
    assert len(rows)==4
    assert rows[0]['burn_id']==rows[1]['burn_id']!=rows[2]['burn_id']
    assert rows[1]['parameters']['VHIGH_V']==1
    assert rows[1]['outcome']=='completed'
    assert rows[3]['outcome']=='aborted'
    assert len(rows[1]['waveform']['values'])==32
    assert rows[1]['waveform']['sample_interval_s']==pytest.approx(.1/32)
    assert rows[1]['waveform']['repeats']==2
    assert rows[1]['waveform']==rows[0]['waveform']
    assert 'placeholder' not in log.writer.path.read_text()
    history=module('tools.history')
    assert history.read_burn(tmp_path,0)['burn_id']==rows[2]['burn_id']
    assert history.read_burn(tmp_path,1)['burn_id']==rows[0]['burn_id']


def test_failure_and_interruption_are_not_success(module,tmp_path):
    def broken(*args):raise ValueError('bad reconstruction')
    b=module('ssrf.event_logger').BurnLogger(tmp_path,reconstruction=broken)
    b.transition('RUNNING',{});b.transition(None,{})
    b.close()
    rows=[json.loads(x) for x in b.writer.path.read_text().splitlines()]
    assert rows[-1]['outcome']=='interrupted'
    assert rows[-1]['waveform'] is None
    assert rows[-1]['waveform_error']=='bad reconstruction'


def test_recipe_event_api_preserved(module,tmp_path):
    logger=module('ssrf.event_logger').JsonlEventLogger(directory=tmp_path)
    event=logger.append(event_type='recipe_requested',source='test',session_id='session',data={'p':2})
    rows=module('ssrf.event_logger').read_jsonl(next(tmp_path.glob('*.jsonl')))
    assert rows[0]['event_id']==event.event_id
    assert rows[0]['data']=={'p':2}


def test_history_csv_and_empty_window(module,tmp_path):
    path=tmp_path/'cryo_20260101.csv'
    path.write_text('timestamp_utc,A\n2026-01-01T01:00:00Z,1\n2026-01-01T01:30:00Z,\n')
    h=module('tools.history');now=datetime(2026,1,1,2,tzinfo=timezone.utc)
    x,y,n,_,_=h.read_csv(tmp_path,'cryo','A',1,0,now)
    assert x==[-1,-.5] and n==2 and math.isnan(y[1])
    assert h.read_csv(tmp_path,'cryo','B',1,0,now)[2]==0


def test_ownership_lock(module,tmp_path):
    Lease=module('tools.lifecycle').Lease
    a=Lease(tmp_path)
    try:
        with pytest.raises(RuntimeError):Lease(tmp_path)
        a.ready();assert module('tools.lifecycle').active(tmp_path)
    finally:a.close()
    assert module('tools.lifecycle').active(tmp_path) is None


def test_package_can_be_renamed(tmp_path):
    target=tmp_path/'a_completely_different_name'
    shutil.copytree(ROOT,target,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache'))
    for name in ('cryo','microwave','magnet','ssrf'):
        result=subprocess.run([sys.executable,str(target/'run.py'),name,'list','--data-root',str(tmp_path/'data')],cwd=tmp_path,capture_output=True,text=True)
        assert result.returncode==0,result.stderr
        assert str(tmp_path/'data'/name) in result.stdout


def test_gui_references_existing_files_and_only_controls(module):
    for p in (ROOT/'gui').glob('*.bob'):
        tree=E.parse(p)
        for a in tree.findall('.//action[@type="open_display"]'):
            assert (p.parent/a.findtext('file')).exists()
        for a in tree.findall('.//action[@type="write_pv"]'):
            target=a.findtext('pv_name')
            macro=target.split('$(',1)[1].split(')',1)[0]
            assert tree.findtext('./macros/'+macro) in {
                module('tools.config').load(name)['control_prefix']
                for name in module('tools.config').SUBSYSTEMS
            }
            assert target.rsplit(':',1)[-1] in {'HistoryPV','HistoryLoad','BurnLoad'}
        for embedded in tree.findall('.//widget[@type="embedded"]'):
            assert (p.parent/embedded.findtext('file')).exists()
    assert len(list((ROOT/'gui').glob('*_channels.bob')))==4


@pytest.mark.parametrize('material', ['ND3', 'Butanol'])
@pytest.mark.parametrize('case', ['Enhancement', 'Suppression', 'Zero'])
@pytest.mark.parametrize('mode', ['fit', 'operator'])
def test_burn_embeds_repository_generated_waveform(module, tmp_path, material, case, mode):
    from ssrf_analysis.waveform_planner import FitSnapshot, build_waveform_plan
    from ssrf_analysis.operator_waveform import build_operator_waveform_plan
    from ssrf_analysis.session_data import SessionDataWriter
    manifest=json.loads((ROOT.parent/'tests/fixtures/ssrf_waveform_legacy_reference.json').read_text())
    fixture=manifest['materials'][material]
    if mode=='fit':
        snapshot=FitSnapshot.from_message(dict(material=fixture['wire_material'],model=fixture['model'],constants_good=True,constants=fixture['constants']))
        plan=build_waveform_plan(snapshot,case=case,polarization=.30,high_polarization=.30,v_edge_v=.5)
    else:
        plan=build_operator_waveform_plan(material=material,case=case,polarization=.30)
    root=tmp_path/'sessions'
    SessionDataWriter(root=root).write_waveform_data(session_id='generated-session',plan=plan)
    logger=module('ssrf.event_logger').BurnLogger(tmp_path/'burns',session_data_root=root)
    logger.start({'FM_PERIOD_S':plan.period_s,'FM_REPEATS':10},session_id='generated-session')
    logger.finish('completed');logger.close()
    rows=[json.loads(line) for line in logger.writer.path.read_text().splitlines()]
    wave=rows[0]['waveform']
    assert 'waveform_error' not in rows[0]
    np.testing.assert_array_equal(wave['values'],plan.physical_voltage_v)
    np.testing.assert_array_equal(wave['normalized_samples'],plan.normalized_samples)
    assert wave['sample_interval_s']==plan.period_s/8192
    assert wave['repeats']==10
    assert rows[1]['waveform']==wave


@pytest.mark.parametrize('failure', ['missing_session','missing_file','nonfinite','wrong_count','wrong_period'])
def test_unavailable_generated_waveform_logs_attempt_without_fallback(module,tmp_path,failure):
    root=tmp_path/'sessions';folder=root/'session';folder.mkdir(parents=True)
    values=np.linspace(-1,1,8192)
    if failure=='nonfinite':values[10]=np.nan
    if failure=='wrong_count':values=values[:10]
    if failure!='missing_file':
        np.savez(folder/'waveform_data.npz',normalized_samples=values,physical_voltage_v=values,period_s=[.02 if failure=='wrong_period' else .01])
    logger=module('ssrf.event_logger').BurnLogger(tmp_path/'burns',session_data_root=root)
    logger.start({'FM_PERIOD_S':.01,'FM_REPEATS':10},session_id=None if failure=='missing_session' else 'session')
    logger.finish('completed');logger.close()
    rows=[json.loads(line) for line in logger.writer.path.read_text().splitlines()]
    assert len(rows)==2
    assert rows[0]['waveform'] is None
    assert rows[0]['waveform_error']
    assert rows[1]['outcome']=='completed'
    assert rows[1]['waveform_error']==rows[0]['waveform_error']


def test_legacy_generator_product_without_period_is_supported(module,tmp_path):
    root=tmp_path/'sessions';folder=root/'session';folder.mkdir(parents=True)
    values=np.linspace(-1,1,8192)
    np.savez(folder/'waveform_data.npz',normalized_samples=values,physical_voltage_v=values)
    wave=module('ssrf.waveform_reconstruction').reconstruct(
        {'SESSION_ID':'session','FM_PERIOD_S':.01,'FM_REPEATS':2},session_data_root=root)
    np.testing.assert_array_equal(wave['values'],values)
    assert wave['sample_interval_s']==.01/8192


@pytest.mark.parametrize('session_id', [None, '', 'invalid/session'])
def test_wavegen_capture_saves_generated_samples_without_recipe_session(module,tmp_path,session_id):
    import asyncio
    from ssrf_analysis.operator_waveform import build_operator_waveform_plan
    plan=build_operator_waveform_plan(material='ND3',case='Enhancement')
    capture=module('ssrf.waveform_capture').capture
    pvs={name:name for name in ('samples','waveform_id','stage_id','ready','prepared_id','period_s','vlow_v','vhigh_v')}
    data=dict(samples=plan.normalized_samples,waveform_id=4,stage_id=7,ready=1,prepared_id=4,
              period_s=plan.period_s,vlow_v=plan.vlow_v,vhigh_v=plan.vhigh_v)
    reads=[]
    async def read(pv):
        reads.append(pv)
        return data[pv]
    snapshot=asyncio.run(capture(read,pvs,8192))
    logger=module('ssrf.event_logger').BurnLogger(tmp_path)
    logger.transition('RUNNING',{'FM_REPEATS':10,'_WAVEFORM_SNAPSHOT':snapshot},session_id=session_id)
    logger.transition('COMPLETE',{});logger.close()
    rows=[json.loads(line) for line in logger.writer.path.read_text().splitlines()]
    wave=rows[0]['waveform']
    assert 'waveform_error' not in rows[0]
    np.testing.assert_array_equal(wave['normalized_samples'],plan.normalized_samples)
    np.testing.assert_allclose(wave['values'],plan.physical_voltage_v,atol=1e-8)
    assert wave['waveform_id']==wave['prepared_waveform_id']==4
    assert wave['sample_interval_s']==plan.period_s/8192
    assert '_WAVEFORM_SNAPSHOT' not in rows[0]['parameters']
    assert rows[1]['waveform']==wave
    assert reads.count('waveform_id')==2


@pytest.mark.parametrize('problem', ['changed_stage','bad_samples','no_stage'])
def test_wavegen_capture_rejects_unconfirmed_or_changing_waveform(module,problem):
    import asyncio
    capture=module('ssrf.waveform_capture').capture
    pvs={name:name for name in ('samples','waveform_id','stage_id','ready','prepared_id','period_s','vlow_v','vhigh_v')}
    data=dict(samples=np.linspace(-1,1,32),waveform_id=4,stage_id=7,ready=1,prepared_id=4,
              period_s=.01,vlow_v=-.5,vhigh_v=.5)
    if problem=='no_stage':data['stage_id']=0
    if problem=='bad_samples':data['samples'][5]=np.nan
    async def read(pv):
        if problem=='changed_stage' and pv=='samples':data['stage_id']=8
        return data[pv]
    with pytest.raises(ValueError):asyncio.run(capture(read,pvs,32))



def test_unified_archive_has_all_recorders_and_burns_without_subsystem_navigation(module):
    tree=E.parse(ROOT/'gui/overview.bob')
    cfg=module('tools.config')
    for name in cfg.SUBSYSTEMS:
        macro=name.upper()
        assert tree.findtext('./macros/'+macro)==cfg.load(name)['control_prefix']
        pvs={node.text for node in tree.findall('.//pv_name')}
        for field in ('SaveInterval','EffectiveInterval','HistoryPV','HistoryHours','HistoryOffsetHours','HistoryLoad','HistoryStatus','HistoryStartUTC','HistoryEndUTC'):
            assert f'ca://$({macro}):{field}' in pvs
        selector=next(w for w in tree.findall('./widget[@type="combo"]')
                      if w.findtext('pv_name')==f'ca://$({macro}):HistoryPV')
        assert [item.text for item in selector.findall('./items/item')]==cfg.load(name)['pvs']
        assert f'ca://$({macro}):HistoryX' in {n.text for n in tree.findall('.//x_pv')}
        assert f'ca://$({macro}):HistoryY' in {n.text for n in tree.findall('.//y_pv')}
    assert tree.find('.//action[@type="open_display"]') is None
    for field in ('BurnIndex','BurnLoad','BurnID','BurnStartUTC','BurnStatus'):
        assert f'ca://$(SSRF):{field}' in {n.text for n in tree.findall('.//pv_name')}
    assert 'ca://$(SSRF):BurnY' in {n.text for n in tree.findall('.//y_pv')}
    for name in (*cfg.SUBSYSTEMS,'ssrf_burns'):
        alias=E.parse(ROOT/'gui'/f'{name}.bob')
        assert alias.findtext('.//widget[@type="embedded"]/file')=='overview.bob'


def test_displays_load_with_installed_phoebus_model_reader():
    home=Path(os.environ.get('PHOEBUS_HOME','/Applications/CSS_Phoebus.app/phoebus-4.7.4-SNAPSHOT'))
    if not (home/'lib').is_dir() or not shutil.which('java'):
        pytest.skip('Set PHOEBUS_HOME to validate with the installed Phoebus model reader')
    result=subprocess.run(['java','-cp',str(home/'lib'/'*'),str(ROOT/'gui/ValidateModels.java'),
                           *(str(p) for p in sorted((ROOT/'gui').glob('*.bob')))],
                          capture_output=True,text=True,timeout=60)
    assert result.returncode==0,result.stdout+result.stderr
    assert result.stdout.count(': 0 widget errors')==len(list((ROOT/'gui').glob('*.bob')))



def test_gui_connection_settings_cover_recorder_servers_for_both_ca_clients(module):
    settings=dict(line.split('=',1) for line in (ROOT/'gui/phoebus.properties').read_text().splitlines()
                  if line and not line.startswith('#'))
    ports={'127.0.0.1:'+str(module('tools.config').load(name)['server_port'])
           for name in module('tools.config').SUBSYSTEMS}
    assert set(settings['org.phoebus.pv.ca/addr_list'].split())==ports
    assert set(settings['org.phoebus.pv.jackie/ca_address_list'].split())==ports
    assert settings['org.phoebus.pv.jackie/use_env']=='false'


def test_archive_launcher_loads_settings_in_a_fresh_profile(tmp_path):
    home=tmp_path/'Phoebus installation';home.mkdir()
    (home/'product-test.jar').touch()
    env={**os.environ,'PHOEBUS_HOME':str(home)}
    result=subprocess.run(['bash',str(ROOT/'gui/open_archive.sh'),'--dry-run'],
                          env=env,capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
    import shlex
    command=shlex.split(result.stdout)
    assert command[command.index('-settings')+1]==str(ROOT/'gui/phoebus.properties')
    assert command[command.index('-resource')+1]==str(ROOT/'gui/overview.bob')
    assert command[command.index('-jar')+1]==str(home/'product-test.jar')
    assert any(arg.startswith('-Dphoebus.user=') for arg in command)
    assert '-Djca.use_env=false' in command
    assert '-server' not in command


@pytest.mark.parametrize('prepared', [False, True])
def test_staged_and_prepared_burns_preserve_the_generated_waveform(module,tmp_path,prepared):
    import asyncio
    from cooldown_sim.autopilot.ssrf import stage_waveform
    samples=np.asarray(stage_waveform(),dtype=np.float32)
    pvs={name:name for name in ('samples','waveform_id','stage_id','ready','prepared_id','period_s','vlow_v','vhigh_v')}
    data=dict(samples=samples,waveform_id=4 if prepared else 0,stage_id=7,
              ready=1 if prepared else 0,prepared_id=4 if prepared else 0,
              period_s=.01 if prepared else .5,vlow_v=-.5 if prepared else -2,vhigh_v=.5 if prepared else 2)
    async def read(pv):return data[pv]
    capture=module('ssrf.waveform_capture').capture
    snapshot=asyncio.run(capture(read,pvs,8192))
    logger=module('ssrf.event_logger').BurnLogger(tmp_path)
    params={'FM_REPEATS':10,'FM_PERIOD_S':.01,'VLOW_V':-.5,'VHIGH_V':.5}
    logger.transition('RUNNING',{**params,'_WAVEFORM_SNAPSHOT':snapshot},session_id='')
    assert logger.active['waveform']['load_confirmed']==prepared
    # Actual inline load happens after RUNNING; the prepared ID stays zero.
    data.update(waveform_id=4,ready=1,period_s=.01,vlow_v=-.5,vhigh_v=.5)
    final=asyncio.run(capture(read,pvs,8192))
    logger.transition('COMPLETE',{'_WAVEFORM_SNAPSHOT':final});logger.close()
    rows=[json.loads(line) for line in logger.writer.path.read_text().splitlines()]
    assert len(rows)==2
    for row in rows:
        assert 'waveform_error' not in row
        np.testing.assert_array_equal(row['waveform']['normalized_samples'],samples)
        np.testing.assert_array_equal(row['waveform']['values'],samples*.5)
        assert row['waveform']['period_s']==.01
    assert rows[-1]['waveform']['load_confirmed'] is True
    assert rows[-1]['waveform']['prepared_waveform_id']==(4 if prepared else 0)
    assert rows[-1]['waveform']['waveform_id']==4


@pytest.mark.parametrize('finish', ['failed','next_stage','wrong_prepared_id'])
def test_unloaded_or_later_waveform_does_not_erase_staged_burn(module,tmp_path,finish):
    import asyncio
    pvs={name:name for name in ('samples','waveform_id','stage_id','ready','prepared_id','period_s','vlow_v','vhigh_v')}
    samples=np.linspace(-1,1,32,dtype=np.float32)
    data=dict(samples=samples,waveform_id=0,stage_id=7,ready=0,prepared_id=0,
              period_s=.01,vlow_v=-.5,vhigh_v=.5)
    async def read(pv):return data[pv]
    capture=module('ssrf.waveform_capture').capture
    logger=module('ssrf.event_logger').BurnLogger(tmp_path,sample_count=32)
    snapshot=asyncio.run(capture(read,pvs,32))
    logger.start({'FM_REPEATS':1,'FM_PERIOD_S':.01,'VLOW_V':-.5,'VHIGH_V':.5,'_WAVEFORM_SNAPSHOT':snapshot})
    if finish=='next_stage':data.update(stage_id=8,waveform_id=5,ready=1,samples=-samples)
    if finish=='wrong_prepared_id':data.update(waveform_id=4,ready=1,prepared_id=3)
    snapshot=asyncio.run(capture(read,pvs,32))
    logger.transition('FAILED' if finish=='failed' else 'COMPLETE',{'_WAVEFORM_SNAPSHOT':snapshot})
    logger.close()
    row=json.loads(logger.writer.path.read_text().splitlines()[-1])
    assert 'waveform_error' not in row
    assert row['waveform']['load_confirmed'] is False
    np.testing.assert_array_equal(row['waveform']['normalized_samples'],samples)
    assert row['waveform']['representation']=='staged_arb_period'
    if finish=='next_stage':assert 'different staged waveform' in row['waveform_capture_warning']


def test_recordings_go_to_the_genesis_data_folder(module, tmp_path, monkeypatch):
    """Elena Long (2026-12-08): archive_2 saves in the Genesis data folder
    ($GENESIS_DATA_ROOT, else <checkout>-local_data), like the rest of Genesis;
    --data-root still overrides it."""
    cfg = module('tools.config')
    from archive.data_paths import data_root
    monkeypatch.delenv('GENESIS_DATA_ROOT', raising=False)
    for name in cfg.SUBSYSTEMS:
        assert cfg.load(name)['data_root'] == str(data_root().resolve())
        assert cfg.load(name)['output'] == data_root().resolve()/name
    # the ssRF recipe's waveform products: the Genesis sessions folder
    from archive.data_paths import ssrf_session_dir
    ssrf = cfg.load('ssrf')
    assert (Path(ssrf['data_root'])/ssrf['burn_logging']['session_data_root']).resolve() == \
        ssrf_session_dir().resolve()
    monkeypatch.setenv('GENESIS_DATA_ROOT', str(tmp_path/'env'))
    assert cfg.load('magnet')['output'] == (tmp_path/'env'/'magnet').resolve()
    assert cfg.load('magnet', data_root=tmp_path/'cli')['output'] == (tmp_path/'cli'/'magnet').resolve()
    # nothing outside Genesis's own folders at the top of its data root
    assert not set(cfg.SUBSYSTEMS) & {'archive', 'logs', 'runtime'}


def test_a_copy_outside_genesis_needs_a_data_root(tmp_path):
    target = tmp_path/'standalone'
    shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    env = {k: v for k, v in os.environ.items() if k != 'GENESIS_DATA_ROOT'}
    result = subprocess.run([sys.executable, str(target/'run.py'), 'magnet', 'list'], cwd=tmp_path,
                            capture_output=True, text=True, env=env)
    assert result.returncode != 0 and 'data_root: genesis needs' in result.stderr + result.stdout


# ---------------------------------------------------------------------------
# archive_2 never overwrites, truncates or deletes recorded data (Elena Long,
# 2026-12-08: "I would like it kept true").  It shares the Genesis data folder,
# so these guard everything else there as well as its own recordings.

def test_each_writer_gets_a_new_file_and_leaves_others_alone(module, tmp_path):
    writers = module('tools.writers')
    first = writers.CSVWriter(tmp_path, 'magnet', ['A'])
    first.append({'A': 1.0})
    second = writers.CSVWriter(tmp_path, 'magnet', ['A'])      # same folder, same moment
    second.append({'A': 2.0})
    burns = [writers.JSONLWriter(tmp_path, 'ssrf_burns') for _ in range(2)]
    for b in burns:
        b.append({'n': 1})
    for w in (first, second, *burns):
        w.close()
    paths = {first.path, second.path, *(b.path for b in burns)}
    assert len(paths) == 4 and all(p.parent == tmp_path for p in paths)
    assert first.path.read_text().splitlines()[1].endswith(',1.0')    # the first file kept its row
    assert second.path.read_text().splitlines()[1].endswith(',2.0')


def test_a_name_collision_refuses_instead_of_overwriting(module, tmp_path, monkeypatch):
    writers = module('tools.writers')
    existing = tmp_path / 'magnet_taken.csv'
    existing.write_text('recorded data\n')
    jsonl = tmp_path / 'ssrf_burns_taken.jsonl'
    jsonl.write_text('{"recorded":1}\n')
    monkeypatch.setattr(writers, 'new_file', lambda d, label, ext: existing if ext == 'csv' else jsonl)
    with pytest.raises(FileExistsError):
        writers.CSVWriter(tmp_path, 'magnet', ['A'])
    with pytest.raises(FileExistsError):
        writers.JSONLWriter(tmp_path, 'ssrf_burns')
    assert existing.read_text() == 'recorded data\n' and jsonl.read_text() == '{"recorded":1}\n'


#: the only places archive_2's code may write a file other than by appending
#: or creating it new: (file, what), each checked to be its own non-data file
ALLOWED_WRITES = {
    ('gui/build_displays.py', "(ROOT/'gui/phoebus.properties').write_text("),     # generated GUI settings
    ('tools/lifecycle.py', 'temporary.write_text('),                              # .runtime/recorder.tmp
    ('tools/lifecycle.py', 'temporary.replace(self.state)'),                      # -> .runtime/recorder.json
    ('tools/lifecycle.py', 'self.state.unlink('),                                 # removed at stop
}


def test_no_code_path_overwrites_truncates_or_deletes_files():
    import re
    opens = re.compile(r"""\.open\(\s*(['"])([^'"]*)\1|open\([^)]*?,\s*(['"])([^'"]*)\3""")
    risky = re.compile(r"write_text\(|write_bytes\(|\.unlink\(|rmtree\(|os\.remove\(|os\.unlink\(|"
                       r"\.truncate\(|shutil\.move\(|os\.rename\(|os\.replace\(|\.rename\(|"
                       r"[A-Za-z_]\.replace\(\s*self\.|np\.save|savez")
    found = set()
    for path in sorted(ROOT.rglob('*.py')):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith('tests/'):
            continue
        text = path.read_text(encoding='utf-8')
        # file modes: read, append ('a', 'a+') or exclusive create ('x') only
        for m in opens.finditer(text):
            mode = m.group(2) if m.group(2) is not None else m.group(4)
            assert mode in ('r', 'rb', 'a', 'a+', 'x', 'xb'), (rel, m.group(0))
        for m in risky.finditer(text):
            line = text[text.rfind('\n', 0, m.start()) + 1:text.find('\n', m.end())].strip()
            hits = [a for f, a in ALLOWED_WRITES if f == rel and a.replace(' ', '') in line.replace(' ', '')]
            assert hits, (rel, line)
            found.add((rel, hits[0]))
    assert found == ALLOWED_WRITES        # the allowed ones are still the only ones


def test_lifecycle_only_replaces_its_own_runtime_marker(module, tmp_path):
    lifecycle = module('tools.lifecycle')
    lease = lifecycle.Lease(tmp_path / 'magnet')
    lease.ready()
    runtime = tmp_path / 'magnet' / '.runtime'
    assert lease.state == runtime / 'recorder.json' and lease.state.exists()
    lease.close()
    assert not lease.state.exists() and (runtime / 'recorder.lock').exists()


def test_archive_2_folders_never_share_a_name_with_genesis(module, tmp_path, monkeypatch):
    """Whatever Genesis creates at the top of its data folder, archive_2's
    subsystem folders and its GUI log are different names."""
    cfg = module('tools.config')
    monkeypatch.setenv('GENESIS_DATA_ROOT', str(tmp_path))
    from archive.data_paths import ensure_data_directories
    ensure_data_directories()
    genesis = {p.name for p in tmp_path.iterdir()}
    assert genesis >= {'archive', 'logs', 'runtime'}
    for name in cfg.SUBSYSTEMS:
        out = cfg.load(name)['output']
        assert out.parent == tmp_path.resolve() and out.name not in genesis
    assert 'archive_gui.log' not in genesis
