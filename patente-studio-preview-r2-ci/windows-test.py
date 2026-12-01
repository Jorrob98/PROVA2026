import base64, hashlib, lzma, struct, pathlib, os, subprocess, time, json, threading, functools, http.server, urllib.request, shutil, tempfile
R=pathlib.Path.cwd()
D=R/'patente-studio-preview-r2-ci'
WORK=D/'work'
WORK.mkdir(exist_ok=True)
STABLE_SHA='cfd2b2443503b0230d0f48ac3fb7a63c4232db5ec6f920c6c43bddd5d438f679'
R1_SHA='917887380ced7949284a7c55eb41cce1f987e0b56eae639762a82e97fc3691dc'
R2_SHA='3a95011dbefe8afe0c9c2a0342a1cf428121be65f870765025ac8c085d188235'
R2_NAME='PatenteStudio-Anteprima-0.9.9-r2-Windows.exe'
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
stable=(R/'patente-studio-updates'/'PatenteStudio-Originale-LAN-0.9.2-Windows.exe').read_bytes()
assert sha(stable)==STABLE_SHA
r1=(R/'patente-studio-preview'/'PatenteStudio-Anteprima-0.9.9-r1-Windows.exe').read_bytes()
assert sha(r1)==R1_SHA
delta=base64.b64decode(''.join(f.read_text() for f in sorted(D.glob('part-*.txt'))))
assert sha(delta)=='46fabcc91b6c88f20da8b4f66acafb9e750b299a268cd61e128c93bfd4ea05d1'
r2=patch(r1,delta,R2_SHA);(WORK/R2_NAME).write_bytes(r2)
(WORK/'r1.exe').write_bytes(r1);(WORK/'stable.exe').write_bytes(stable)
shutil.copyfile(D/'test-manifest.json',WORK/'update.json')
assert json.loads((WORK/'update.json').read_text())['sha256']==R2_SHA
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',19099),functools.partial(Handler,directory=str(WORK)))
threading.Thread(target=server.serve_forever,daemon=True).start()
scratch=pathlib.Path(tempfile.mkdtemp(prefix='ps-preview-r2-windows-'))
local=scratch/'local';local.mkdir();user=scratch/'user';user.mkdir()
env=dict(os.environ,LOCALAPPDATA=str(local),USERPROFILE=str(user))
stable_path=local/'Jorrob'/'PatenteStudioPWA'/'Programma'/'PatenteStudio.exe'
preview_path=local/'Jorrob'/'PatenteStudioAnteprima'/'Programma'/'PatenteStudio.exe'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(port,path,token=None,post=False):
    req=urllib.request.Request('http://127.0.0.1:'+str(port)+path,data=b'{}' if post else None,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'} if token else {})
    with opener.open(req,timeout=10) as res:return json.load(res)
def wait(fn,desc,sec=70):
    end=time.time()+sec;error=None
    while time.time()<end:
        try:
            v=fn()
            if v:return v
        except Exception as e:error=str(e)
        time.sleep(.4)
    raise RuntimeError(desc+' failed: '+str(error))
def health(port,version):
    h=request(port,'/api/health')
    return h if h['version']==version and h.get('desktop_window_ready') else None
def cfg(root):return json.loads((root/'config.json').read_text())
def stop(path):
    script="$p='"+str(path).replace("'","''")+"'; Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p } | Stop-Process -Force -ErrorAction SilentlyContinue; for ($i=0; $i -lt 50; $i++) { if (-not (Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p })) { exit 0 }; Start-Sleep -Milliseconds 200 }; exit 1"
    subprocess.run(['powershell','-NoProfile','-Command',script],check=True)
    time.sleep(2)
def launch(path,e):return subprocess.Popen([str(path)],env=e,cwd=str(WORK))
def hashpath(path):return sha(path.read_bytes())
def stopped(port):
    try:request(port,'/api/health');return False
    except Exception:return True
checks={}
report={'candidate_sha256':R2_SHA,'candidate_size':len(r2),'source_manifest_sha256':'3e0aeece644e746f37ab63f8d18c4aca6e679f50c2b753ea3fd3230eeba1eb84','checks':checks,'passed':False}
try:
    launch(WORK/'stable.exe',env)
    wait(lambda:health(18885,'0.9.2'),'original 0.9.2 Edge startup')
    assert hashpath(stable_path)==STABLE_SHA
    stable_root=stable_path.parent.parent
    cfg_before=(stable_root/'config.json').read_bytes()
    archive=stable_root/'archive.json'
    archive_before=archive.read_bytes() if archive.exists() else None
    stop(stable_path);wait(lambda:stopped(18885),'stable stopped')
    testenv=dict(env,PATENTE_STUDIO_PREVIEW_TEST='1',PATENTE_STUDIO_PREVIEW_TEST_FEED='http://127.0.0.1:19099/update.json',PATENTE_STUDIO_PREVIEW_TEST_FAIL_READY='2')
    launch(WORK/'r1.exe',testenv)
    wait(lambda:health(18885,'0.9.9-anteprima-r1'),'exact r1 Edge')
    assert hashpath(preview_path)==R1_SHA
    preview_root=preview_path.parent.parent
    c=cfg(preview_root);token=c['admin_key']
    assert pathlib.Path(c['export_dir'])==preview_root/'FITTIZIO'
    assert request(18885,'/api/config',token)['channel']=='anteprima'
    checks['preview_fictitious_folder_only']=True
    result=request(18885,'/api/update',token)
    assert result['available'] and result['revision']==2 and result['channel']=='anteprima'
    checks['manifest_channel_isolation']=True
    result=request(18885,'/api/update/install',token,True)
    assert 'Anteprima verificata' in result['message']
    wait(lambda: any(preview_path.parent.glob('PatenteStudio.exe.failed-*')) and hashpath(preview_path)==R1_SHA and health(18885,'0.9.9-anteprima-r1'),'failed-start rollback',100)
    checks['windows_rollback_on_failed_start']=True
    stop(preview_path);wait(lambda:stopped(18885),'r1 stopped')
    testenv.pop('PATENTE_STUDIO_PREVIEW_TEST_FAIL_READY')
    launch(preview_path,testenv)
    wait(lambda:health(18885,'0.9.9-anteprima-r1'),'r1 reopened')
    token=cfg(preview_root)['admin_key']
    result=request(18885,'/api/update/install',token,True)
    assert 'Anteprima verificata' in result['message']
    wait(lambda:hashpath(preview_path)==R2_SHA and health(18985,'0.9.9-anteprima-r2'),'verified r2 restart',100)
    checks['windows_edge_startup']=True
    checks['windows_install_and_restart']=True
    assert any(hashpath(p)==R1_SHA for p in preview_path.parent.glob('PatenteStudio.exe.old-*'))
    assert not request(18985,'/api/update',cfg(preview_root)['admin_key'])['available']
    checks['signature_and_payload_verified']=True
    launch(stable_path,env)
    wait(lambda:health(18885,'0.9.2'),'stable while r2 open')
    assert health(18985,'0.9.9-anteprima-r2')
    # Both tablet listeners must also coexist. No Android execution.
    import ssl,socket
    for port in (18886,18986):
        with socket.create_connection(('127.0.0.1',port),timeout=5) as conn:
            with ssl._create_unverified_context().wrap_socket(conn,server_hostname='localhost') as tls: assert tls.version()
    checks['parallel_stable_preview']=True
    dup=launch(preview_path,testenv)
    assert dup.wait(timeout=15)==0
    assert health(18885,'0.9.2') and health(18985,'0.9.9-anteprima-r2')
    assert 'nessuna seconda istanza' in (preview_root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    checks['duplicate_instance_rejected']=True
    stop(preview_path);wait(lambda:stopped(18985),'r2 forced stop')
    launch(preview_path,testenv)
    wait(lambda:health(18985,'0.9.9-anteprima-r2'),'r2 reopened after forced stop')
    assert health(18885,'0.9.2')
    checks['preview_reopened_after_forced_exit']=True
    # Repair exact r1 binary while stable is open, using signed loopback manifest.
    stop(preview_path);wait(lambda:stopped(18985),'r2 stopped before repair')
    shutil.copyfile(WORK/'r1.exe',preview_path)
    assert hashpath(preview_path)==R1_SHA and health(18885,'0.9.2')
    launch(WORK/R2_NAME,testenv)
    wait(lambda:hashpath(preview_path)==R2_SHA and health(18985,'0.9.9-anteprima-r2'),'signed r1 repair while stable open',100)
    checks['signed_r1_repair_with_stable_open']=True
    assert hashpath(stable_path)==STABLE_SHA and (stable_root/'config.json').read_bytes()==cfg_before
    assert (archive.read_bytes() if archive.exists() else None)==archive_before
    assert health(18885,'0.9.2') and health(18985,'0.9.9-anteprima-r2')
    checks['stable_exe_and_config_unchanged']=True
    report['passed']=all(checks.values()) and len(checks)==11
    assert report['passed']
finally:
    (D/'windows-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    stop(preview_path);stop(stable_path)
    server.shutdown()
