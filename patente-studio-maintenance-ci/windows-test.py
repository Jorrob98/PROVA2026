import base64, hashlib, lzma, struct, pathlib, os, subprocess, time, json, threading, functools, http.server, urllib.request, shutil, tempfile, ssl, socket, urllib.parse
R=pathlib.Path.cwd()
D=R/'patente-studio-maintenance-ci'
WORK=D/'work'
WORK.mkdir(exist_ok=True)
info=json.loads((D/'delta-info.json').read_text())
OLD_SHA='cfd2b2443503b0230d0f48ac3fb7a63c4232db5ec6f920c6c43bddd5d438f679'
NEW_SHA='26461bfbe5445a4248632fef1e49ed245ce52caba225f781d0f89402e3bf9f72'
NAME='PatenteStudio-Originale-LAN-0.9.10-Windows.exe'
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(old,packed,expected):
    p=lzma.decompress(packed);assert p[:4]==b'PSD1'
    i=4;new=bytearray()
    while p[i:i+1]!=b'E':
        kind=p[i:i+1];i+=1
        if kind==b'C':
            off,n=struct.unpack_from('<II',p,i);i+=8;assert off+n<=len(old);new.extend(old[off:off+n])
        else:
            assert kind==b'R';n=struct.unpack_from('<I',p,i)[0];i+=4;assert i+n<=len(p);new.extend(p[i:i+n]);i+=n
        assert len(new)<=64*1024*1024
    assert i==len(p)-1 and sha(new)==expected
    return bytes(new)
old=(R/'patente-studio-updates'/'PatenteStudio-Originale-LAN-0.9.2-Windows.exe').read_bytes()
assert sha(old)==OLD_SHA
delta=base64.b64decode(''.join(f.read_text() for f in sorted(D.glob('part-*.txt'))))
assert sha(delta)==info['delta_sha256']
new=patch(old,delta,NEW_SHA);assert len(new)==info['size'];(WORK/NAME).write_bytes(new)
shutil.copyfile(D/'test-manifest.json',WORK/'update.json')
assert json.loads((WORK/'update.json').read_text())['sha256']==NEW_SHA
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',19099),functools.partial(Handler,directory=str(WORK)))
threading.Thread(target=server.serve_forever,daemon=True).start()
scratch=pathlib.Path(tempfile.mkdtemp(prefix='ps-maintenance-windows-'))
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(path,token=None,body=None):
    data=None if body is None else json.dumps(body).encode()
    headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'} if token else {}
    req=urllib.request.Request('http://127.0.0.1:18885'+path,data=data,headers=headers)
    with opener.open(req,timeout=20) as res:return json.load(res)
def wait(fn,desc,sec=70):
    end=time.time()+sec;error=None
    while time.time()<end:
        try:
            v=fn()
            if v:return v
        except Exception as e:error=str(e)
        time.sleep(.4)
    raise RuntimeError(desc+' failed: '+str(error))
def health(version):
    h=request('/api/health')
    return h if h['version']==version and h.get('desktop_window_ready') else None
def cfg(root):return json.loads((root/'config.json').read_text())
def stop(path):
    script="$p='"+str(path).replace("'","''")+"'; Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p } | Stop-Process -Force -ErrorAction SilentlyContinue; for ($i=0; $i -lt 50; $i++) { if (-not (Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p })) { exit 0 }; Start-Sleep -Milliseconds 200 }; exit 1"
    subprocess.run(['powershell','-NoProfile','-Command',script],check=True)
    time.sleep(2)
def launch(path,env,*args):return subprocess.Popen([str(path),*map(str,args)],env=env,cwd=str(WORK))
def hashpath(path):return sha(path.read_bytes())
def stopped():
    try:request('/api/health');return False
    except Exception:return True
targets=[]
def profile(label):
    local=scratch/label/'local';local.mkdir(parents=True)
    user=scratch/label/'user';user.mkdir()
    env=dict(os.environ,LOCALAPPDATA=str(local),USERPROFILE=str(user),PATENTE_STUDIO_UPDATE_FEED='http://127.0.0.1:19099/update.json')
    env.pop('PATENTE_UPDATE_READY_NONCE',None)
    root=local/'Jorrob'/'PatenteStudioPWA'
    target=root/'Programma'/'PatenteStudio.exe'
    target.parent.mkdir(parents=True);target.write_bytes(old);targets.append(target)
    return env,root,target
def stop_wait(target):
    stop(target);wait(stopped,'port released')
def qr(root,token):
    v=request('/api/pairing',token)
    url=urllib.parse.urlparse(v['url'])
    fragment=urllib.parse.parse_qs(url.fragment)
    assert url.port==18886
    assert fragment['pair'][0]==cfg(root)['capture_key']
    pin=fragment['pin'][0]
    with socket.create_connection(('127.0.0.1',18886),timeout=10) as conn:
        with ssl._create_unverified_context().wrap_socket(conn,server_hostname='localhost') as tls:
            assert sha(tls.getpeercert(binary_form=True))==pin
    return pin
checks={}
report={'candidate_sha256':NEW_SHA,'candidate_size':len(new),'checks':checks,'passed':False}
try:
    env,root,target=profile('normal')
    launch(target,env);wait(lambda:health('0.9.2'),'original 0.9.2 window')
    assert hashpath(target)==OLD_SHA
    c=cfg(root);token=c['admin_key']
    export=scratch/'normal'/'RINNOVO PATENTE';export.mkdir()
    assert request('/api/config',token,{'export_dir':str(export)})['ok']
    fixture=json.loads((D/'fixture.json').read_text())
    job=request('/api/jobs',token,fixture)
    assert job['photo_bytes']<=35000 and job['signature_bytes']<=35000
    assert len(list(export.glob('*.jpg')))==2
    pin=qr(root,token)
    config_before=(root/'config.json').read_bytes()
    archive_before=(root/'archive.json').read_bytes()
    images_before={p.name:hashpath(p) for p in export.glob('*.jpg')}
    checks['original_092_capture_and_qr']=True
    assert request('/api/update',token)['available']
    response=request('/api/update/install',token,{})
    assert '0.9.10' in response['message']
    wait(lambda:hashpath(target)==NEW_SHA and health('0.9.10'),'installed maintenance update',100)
    wait(lambda:'Avvio aggiornamento confermato' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace'),'acknowledgment')
    checks['actual_signed_in_app_update_and_edge_restart']=True
    assert (root/'config.json').read_bytes()==config_before
    assert (root/'archive.json').read_bytes()==archive_before
    assert {p.name:hashpath(p) for p in export.glob('*.jpg')}==images_before
    assert qr(root,token)==pin
    assert not request('/api/config',token)['collaudo']
    checks['configuration_archive_images_and_legacy_tablet_pin_preserved']=True
    assert any(hashpath(p)==OLD_SHA for p in target.parent.glob('PatenteStudio.exe.old-*'))
    assert not request('/api/update',token)['available']
    checks['previous_executable_preserved_no_duplicate_update']=True
    newjob=dict(fixture,name='SECONDA',client_request_id='b'*32)
    assert request('/api/editor/save',token,newjob)
    assert len(list(export.glob('*.jpg')))==4
    checks['production_editor_save_after_update']=True
    dup=launch(target,env);assert dup.wait(timeout=15)==0
    assert health('0.9.10')
    assert 'nessuna seconda istanza' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    checks['duplicate_instance_prevented']=True
    stop_wait(target);launch(target,env);wait(lambda:health('0.9.10'),'reopen after forced stop')
    checks['reopen_after_forced_exit']=True
    stop_wait(target)
    # Exact missing-directory failure from user's log. The updater is invoked
    # directly on a scratch install, not on any live office profile.
    env2,root2,target2=profile('missing')
    launch(target2,env2);wait(lambda:health('0.9.2'),'fixture before direct update');stop_wait(target2)
    assert not (root2/'updates').exists()
    process=launch(WORK/NAME,env2,'--apply-update',target2,0)
    wait(lambda:hashpath(target2)==NEW_SHA and health('0.9.10'),'direct update without updates directory',100)
    assert process.wait(timeout=60)==0
    assert (root2/'updates').is_dir()
    log=(root2/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    assert 'Avvio aggiornamento confermato' in log and 'Conferma avvio aggiornamento fallita' not in log
    checks['missing_readiness_directory_real_windows']=True
    stop_wait(target2)
    # A conflict at the readiness path must not alter the previous EXE.
    env3,root3,target3=profile('conflict')
    launch(target3,env3);wait(lambda:health('0.9.2'),'fixture before conflict');stop_wait(target3)
    (root3/'updates').write_text('preserve')
    process=launch(WORK/NAME,env3,'--apply-update',target3,0)
    assert process.wait(timeout=30)==0
    wait(lambda:health('0.9.2'),'old app reopened after failed preflight')
    assert hashpath(target3)==OLD_SHA and (root3/'updates').read_text()=='preserve'
    checks['preflight_failure_keeps_and_reopens_original']=True
    stop_wait(target3)
    # Force an exact Windows kernel lock collision on the new executable.
    # The original 0.9.2 predates this lock and can be reopened while held.
    import ctypes
    from ctypes import wintypes
    env4,root4,target4=profile('rollback')
    launch(target4,env4);wait(lambda:health('0.9.2'),'rollback original');stop_wait(target4)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=kernel.CloseHandle
    close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    handle=create(str(root4/'production-instance.lock'),0xC0000000,0,None,4,0x80,None)
    if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        process=launch(WORK/NAME,env4,'--apply-update',target4,0)
        assert process.wait(timeout=90)==0
        wait(lambda:hashpath(target4)==OLD_SHA and health('0.9.2'),'rollback restored and reopened original',100)
        assert any(hashpath(p)==NEW_SHA for p in target4.parent.glob('PatenteStudio.exe.failed-*'))
        assert 'nessuna seconda istanza' in (root4/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    finally:
        close(handle)
    checks['actual_windows_failed_start_rollback']=True
    report['passed']=all(checks.values()) and len(checks)==10
    assert report['passed']
finally:
    (D/'windows-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    for target in targets:stop(target)
    server.shutdown()
