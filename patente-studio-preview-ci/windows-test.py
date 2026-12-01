import base64, hashlib, lzma, struct, pathlib, os, subprocess, time, json, threading, functools, http.server, urllib.request, shutil, tempfile
R=pathlib.Path.cwd()
D=R/'patente-studio-preview-ci'
WORK=D/'work'
WORK.mkdir(exist_ok=True)
STABLE_SHA='cfd2b2443503b0230d0f48ac3fb7a63c4232db5ec6f920c6c43bddd5d438f679'
R1_SHA='917887380ced7949284a7c55eb41cce1f987e0b56eae639762a82e97fc3691dc'
R0_SHA='2a3ddda53af040b94d1f982935068638a4638cd1abca7078d7fe1c5f7987d71a'
R1_NAME='PatenteStudio-Anteprima-0.9.9-r1-Windows.exe'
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
delta=base64.b64decode(''.join(f.read_text() for f in sorted(D.glob('part-*.txt'))))
assert sha(delta)=='2e4571f159da64ceb74dc16a8c3b09c1c147f9f165cf52a57630d23f419b10cc'
r1=patch(stable,delta,R1_SHA);(WORK/R1_NAME).write_bytes(r1)
d0=base64.b64decode((D/'r0-delta.txt').read_text());assert sha(d0)=='692ec9881db40ccf809c479e4ec16a2d460d64f3541f667f44ec7d3ea9c79872'
r0=patch(r1,d0,R0_SHA);(WORK/'r0-fixture.exe').write_bytes(r0)
(WORK/'stable.exe').write_bytes(stable)
shutil.copyfile(D/'test-manifest.json',WORK/'update.json')
assert json.loads((WORK/'update.json').read_text())['sha256']==R1_SHA
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',19099),functools.partial(Handler,directory=str(WORK)))
threading.Thread(target=server.serve_forever,daemon=True).start()
scratch=pathlib.Path(tempfile.mkdtemp(prefix='ps-preview-windows-'))
local=scratch/'local';local.mkdir();user=scratch/'user';user.mkdir()
env=dict(os.environ,LOCALAPPDATA=str(local),USERPROFILE=str(user))
stable_path=local/'Jorrob'/'PatenteStudioPWA'/'Programma'/'PatenteStudio.exe'
preview_path=local/'Jorrob'/'PatenteStudioAnteprima'/'Programma'/'PatenteStudio.exe'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def request(path,token=None,post=False):
    req=urllib.request.Request('http://127.0.0.1:18885'+path,data=b'{}' if post else None,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'} if token else {})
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
def health(version):
    h=request('/api/health')
    return h if h['version']==version and h.get('desktop_window_ready') else None
def cfg(root):return json.loads((root/'config.json').read_text())
def stop(path):
    script="$p='"+str(path).replace("'","''")+"'; Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p } | Stop-Process -Force -ErrorAction SilentlyContinue; if (Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p }) { exit 1 }; exit 0"
    subprocess.run(['powershell','-NoProfile','-Command',script],check=True)
    time.sleep(2)
def launch(path,e):return subprocess.Popen([str(path)],env=e,cwd=str(WORK))
def hashpath(path):return sha(path.read_bytes())
def stopped():
    try:request('/api/health');return False
    except Exception:return True
checks={}
report={'candidate_sha256':R1_SHA,'candidate_size':len(r1),'source_manifest_sha256':'719376e1a5ff603c0fc3d63723bc79a6e1248a9848d7923cbb1a0791db2251b9','checks':checks,'passed':False}
try:
    launch(WORK/'stable.exe',env)
    wait(lambda:health('0.9.2'),'original 0.9.2 Edge startup')
    assert hashpath(stable_path)==STABLE_SHA
    stable_root=stable_path.parent.parent
    cfg_before=(stable_root/'config.json').read_bytes()
    archive=stable_root/'archive.json'
    archive_before=archive.read_bytes() if archive.exists() else None
    stop(stable_path);wait(stopped,'stable stopped')
    testenv=dict(env,PATENTE_STUDIO_PREVIEW_TEST='1',PATENTE_STUDIO_PREVIEW_TEST_FEED='http://127.0.0.1:19099/update.json',PATENTE_STUDIO_PREVIEW_TEST_FAIL_READY='1')
    launch(WORK/'r0-fixture.exe',testenv)
    wait(lambda:health('0.9.9-anteprima-r0'),'isolated preview fixture Edge')
    assert hashpath(preview_path)==R0_SHA
    preview_root=preview_path.parent.parent
    c=cfg(preview_root);token=c['admin_key']
    assert pathlib.Path(c['export_dir'])==preview_root/'FITTIZIO'
    assert request('/api/config',token)['channel']=='anteprima'
    checks['preview_fictitious_folder_only']=True
    assert hashpath(stable_path)==STABLE_SHA and (stable_root/'config.json').read_bytes()==cfg_before
    result=request('/api/update',token)
    assert result['available'] and result['revision']==1 and result['channel']=='anteprima'
    checks['manifest_channel_isolation']=True
    result=request('/api/update/install',token,True)
    assert 'Anteprima verificata' in result['message']
    wait(lambda: any(preview_path.parent.glob('PatenteStudio.exe.failed-*')) and hashpath(preview_path)==R0_SHA and health('0.9.9-anteprima-r0'),'failed-start rollback',100)
    checks['windows_rollback_on_failed_start']=True
    stop(preview_path);wait(stopped,'fixture stopped')
    testenv.pop('PATENTE_STUDIO_PREVIEW_TEST_FAIL_READY')
    launch(preview_path,testenv)
    wait(lambda:health('0.9.9-anteprima-r0'),'fixture reopened')
    token=cfg(preview_root)['admin_key']
    result=request('/api/update/install',token,True)
    assert 'Anteprima verificata' in result['message']
    wait(lambda:hashpath(preview_path)==R1_SHA and health('0.9.9-anteprima-r1'),'verified r1 restart',100)
    checks['windows_edge_startup']=True
    checks['windows_install_and_restart']=True
    assert any(hashpath(p)==R0_SHA for p in preview_path.parent.glob('PatenteStudio.exe.old-*'))
    assert not request('/api/update',cfg(preview_root)['admin_key'])['available']
    checks['signature_and_payload_verified']=True
    assert hashpath(stable_path)==STABLE_SHA and (stable_root/'config.json').read_bytes()==cfg_before
    assert (archive.read_bytes() if archive.exists() else None)==archive_before
    checks['stable_exe_and_config_unchanged']=True
    report['passed']=all(checks.values()) and len(checks)==7
    assert report['passed']
finally:
    (D/'windows-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    stop(preview_path);stop(stable_path)
    server.shutdown()
