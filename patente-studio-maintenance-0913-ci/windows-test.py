import base64, hashlib, lzma, struct, pathlib, os, subprocess, time, json, threading, functools, http.server, urllib.request, shutil, tempfile, ssl, socket, urllib.parse
R=pathlib.Path.cwd()
D=R/'patente-studio-maintenance-0913-ci'
WORK=D/'work'
WORK.mkdir(exist_ok=True)
info=json.loads((D/'delta-info.json').read_text())
OLD_SHA='5a984c6200867f8ec7aab0d9b8bd04eee5975d33f4ee71127c2c91ece9c6cfb9'
NEW_SHA='75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1'
NAME='PatenteStudio-Originale-LAN-0.9.13-Windows.exe'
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
old=(R/'patente-studio-updates'/'PatenteStudio-Originale-LAN-0.9.12-Windows.exe').read_bytes()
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
    launch(target,env);wait(lambda:health('0.9.12'),'original 0.9.12 window')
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
    checks['original_0912_capture_and_qr']=True
    assert request('/api/update',token)['available']
    response=request('/api/update/install',token,{})
    assert '0.9.13' in response['message']
    wait(lambda:hashpath(target)==NEW_SHA and health('0.9.13'),'installed maintenance update',100)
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
    assert health('0.9.13')
    assert 'nessuna seconda istanza' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    checks['duplicate_instance_prevented']=True
    stop_wait(target);launch(target,env);wait(lambda:health('0.9.13'),'reopen after forced stop')
    checks['reopen_after_forced_exit']=True
    # On a genuine Windows Edge engine, exercise production web assets and
    # embedded AI without a real customer's data. Only the progress display
    # is tested using controlled mocked transport, not a second actual update.
    from playwright.sync_api import sync_playwright
    diagnostics=request('/api/diagnostics',token,{})
    integrity=diagnostics['archive_integrity']
    assert integrity['checked']==4 and integrity['valid']==4 and not integrity['invalid']
    checks['archive_integrity_full_jpeg_decode']=True
    assert (root/'archive.json.previous').exists()
    checks['local_previous_archive_backup']=True
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1280,'height':850})
        page.set_default_timeout(30000)
        page.goto('http://127.0.0.1:18885/?pswin=ci-browser-test#admin='+token,wait_until='domcontentloaded')
        page.locator('#ps-lan-shell-host').wait_for(state='visible')
        assert page.evaluate("!document.documentElement.classList.contains('ps-starting')&&!document.documentElement.classList.contains('ps-pc-boot')")
        checks['actual_edge_desktop_route']=True
        photo_results=[]
        for file in sorted(D.glob('photo-*.json')):
            fixture_photo=json.loads(file.read_text())
            result=page.evaluate("""async (uri)=>{const src=new Image();src.src=uri;await src.decode();const base=document.createElement('canvas');base.width=src.width;base.height=src.height;base.getContext('2d').drawImage(src,0,0);const detection=await PSLocalPhoto.detectFace(base);if(detection.count!==1||!detection.face)return{faces:detection.count,engine:'none'};const f=detection.face,W=260,H=315;const fh=f.h*base.height,fw=f.w*base.width,fx=f.x*base.width,fy=f.y*base.height;const h=Math.min(Math.max(fh*3.05,fw*2.8),base.height,base.width*H/W),w=h*W/H;const x=Math.max(0,Math.min(base.width-w,fx+fw*.5-w*.5)),y=Math.max(0,Math.min(base.height-h,fy+fh*.5+h*.07-h*.5));const c=document.createElement('canvas');c.width=W;c.height=H;c.getContext('2d').drawImage(base,x,y,w,h,0,0,W,H);const cropped=await PSLocalPhoto.detectFace(c);if(cropped.count!==1||!cropped.face)return{faces:cropped.count,engine:'none'};const out=await PSLocalPhoto.advanced(c,cropped.face);let blob;for(const q of [.92,.85,.75,.65,.5,.35]){blob=await new Promise(r=>out.canvas.toBlob(r,'image/jpeg',q));if(blob.size<=35000)break}return{faces:cropped.count,engine:out.engine,removed:out.removed,bytes:blob.size,width:out.canvas.width,height:out.canvas.height};}""",fixture_photo['uri'])
            photo_results.append({'name':fixture_photo['name'],**result})
        report['photo_results']=photo_results
        assert len(photo_results)==6 and all(x['engine']=='ai' and x['faces']==1 and x['width']==260 and x['height']==315 and x['bytes']<=35000 for x in photo_results),photo_results
        checks['offline_ai_inference_two_real_photos_six_variants']=True
        page.locator('#ps45-sidenav [data-key=settings]').click()
        # Explicitly simulate a slow transport in this isolated UI test only.
        page.evaluate("""()=>{const real=window.fetch;window.fetch=async (input,opts)=>{const p=String(input);if(p==='/api/update')return new Response(JSON.stringify({available:true,version:'0.9.13',notes:'Test UI',source:'online',path:'',online_feed:''}),{status:200});if(p==='/api/update/progress')return new Response(JSON.stringify({phase:'downloading',received:370000,total:1000000,percent:37}),{status:200});if(p==='/api/update/install'){await new Promise(r=>setTimeout(r,1800));return new Response(JSON.stringify({message:'Test UI: riavvio'}),{status:200})}return real(input,opts)}}""")
        page.on('dialog',lambda dialog:dialog.accept())
        page.locator('#psLocalCheckUpdate').click()
        page.locator('#psLocalInstallUpdate').wait_for(state='visible')
        page.locator('#psLocalInstallUpdate').click()
        page.locator('#ps-update-overlay').wait_for(state='visible')
        wait(lambda:page.locator('#ps-update-overlay progress').evaluate('e=>e.value')==37,'visible 37 percent',10)
        page.locator('#ps45-sidenav [data-key=dashboard]').click()
        assert page.locator('#ps-update-overlay').is_visible()
        wait(lambda:page.locator('#ps-update-overlay progress').evaluate('e=>e.value')==100,'visible 100 percent',10)
        checks['update_progress_overlay_visible_on_navigation']=True
        browser.close()
    # Actual automatic backup, independently verify each restored byte.
    backup=root/'BackupDocumenti'
    def backup_complete():
        p=backup/'latest.txt'
        if not p.exists():return False
        m=json.loads((backup/p.read_text()).read_text())
        return m if len(m['objects'])>=4 else False
    try: snap=wait(backup_complete,'automatic backup on Windows',50)
    except Exception:
        try: report['backup_diagnostic']=request('/api/diagnostics',token,{})['document_backup']
        except Exception as err: report['backup_diagnostic_error']=str(err)
        report['backup_folder_present']=backup.is_dir()
        report['backup_manifest_count']=len(list(backup.glob('snapshot-*.json')))
        report['backup_jpeg_count']=len(list((backup/'objects').glob('*.jpg')))
        raise
    # Close and reopen the desktop backend explicitly after closing the
    # separate headless Edge instance, then restore the already created backup.
    stop_wait(target);launch(target,env);wait(lambda:health('0.9.13'),'desktop restart before backup restore')
    restored=pathlib.Path(request('/api/backup/restore-local',token,{})['directory'])
    assert restored!=export and restored.parent==root
    for name,digest in snap['objects'].items():
        assert hashpath(restored/name)==digest and hashpath(export/name)==digest
    assert len(json.loads((restored/'archive.json').read_text()))==2
    checks['automatic_document_backup_and_non_destructive_restore']=True
    # Actual persistent IndexedDB in a dedicated Edge profile. Simulate a lost
    # response AFTER the real editor HTTP save committed. Restart browser, then
    # resend the exact persisted payload and ensure no extra JPEG is created.
    with sync_playwright() as pw:
        profile_dir=str(scratch/'persistent-edge-queue')
        ctx=pw.chromium.launch_persistent_context(profile_dir,channel='msedge',headless=True,viewport={'width':1280,'height':850})
        page=ctx.pages[0]
        page.goto('http://127.0.0.1:18885/?pswin=ci-browser-test#admin='+token,wait_until='domcontentloaded')
        page.locator('#ps-lan-shell-host').wait_for(state='visible')
        queued=page.evaluate("""async fixture=>{const img=async(uri,w,h)=>{const a=new Image();a.src=uri;await a.decode();const c=document.createElement('canvas');c.width=w;c.height=h;c.getContext('2d').drawImage(a,0,0,w,h);return c};const st={mode:'original',photoBase:await img(fixture.photo,260,315),signFinal:await img(fixture.signature,236,47)};const orig=window.fetch;let lost=false;window.fetch=async (url,opts)=>{const r=await orig(url,opts);if(String(url)==='/api/editor/save'&&!lost){if(!r.ok)throw Error('real save failed '+r.status);lost=true;throw Error('intentional lost response')}return r};try{await PSLANBridge.save(['photo','sign'],st,id=>({value:id==='pspi-first'?'RECUPERO':'TEST'}),c=>new Promise(r=>c.toBlob(r,'image/jpeg',.65)),()=>{});return {error:'expected failure not seen'}}catch(e){if(!lost)throw e;const rows=await PSLANBridge.pending(localStorage.getItem('ps-device-token'));return {count:rows.length,id:rows[0]?.client_request_id}}finally{window.fetch=orig}}""",fixture)
        assert queued.get('count')==1,queued
        assert len(list(export.glob('*.jpg')))==6
        ctx.close()
        stop_wait(target);launch(target,env);wait(lambda:health('0.9.13'),'desktop restart before recovering durable editor submission')
        ctx=pw.chromium.launch_persistent_context(profile_dir,channel='msedge',headless=True,viewport={'width':1280,'height':850})
        page=ctx.pages[0]
        page.goto('http://127.0.0.1:18885/?pswin=ci-browser-test#admin='+token,wait_until='domcontentloaded')
        page.locator('#ps-lan-shell-host').wait_for(state='visible')
        result=page.evaluate("""async()=>{const token=localStorage.getItem('ps-device-token'),before=await PSLANBridge.pending(token);const n=await PSLANBridge.recover(token);return {count:before.length,id:before[0]?.client_request_id,recovered:n,remaining:(await PSLANBridge.pending(token)).length}}""")
        assert result=={'count':1,'id':queued['id'],'recovered':1,'remaining':0},result
        assert len(list(export.glob('*.jpg')))==6
        ctx.close()
    checks['real_edge_persistent_encrypted_editor_retry_without_duplicates']=True
    stop_wait(target)
    # Exact missing-directory failure from user's log. The updater is invoked
    # directly on a scratch install, not on any live office profile.
    env2,root2,target2=profile('missing')
    launch(target2,env2);wait(lambda:health('0.9.12'),'fixture before direct update');stop_wait(target2)
    if (root2/'updates').exists(): shutil.rmtree(root2/'updates')
    assert not (root2/'updates').exists()
    process=launch(WORK/NAME,env2,'--apply-update',target2,0)
    wait(lambda:hashpath(target2)==NEW_SHA and health('0.9.13'),'direct update without updates directory',100)
    assert process.wait(timeout=60)==0
    assert (root2/'updates').is_dir()
    log=(root2/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace')
    assert 'Avvio aggiornamento confermato' in log and 'Conferma avvio aggiornamento fallita' not in log
    checks['missing_readiness_directory_real_windows']=True
    stop_wait(target2)
    # A conflict at the readiness path must not alter the previous EXE.
    env3,root3,target3=profile('conflict')
    launch(target3,env3);wait(lambda:health('0.9.12'),'fixture before conflict');stop_wait(target3)
    if (root3/'updates').exists(): shutil.rmtree(root3/'updates')
    (root3/'updates').write_text('preserve')
    process=launch(WORK/NAME,env3,'--apply-update',target3,0)
    assert process.wait(timeout=30)==0
    wait(lambda:health('0.9.12'),'old app reopened after failed preflight')
    assert hashpath(target3)==OLD_SHA and (root3/'updates').read_text()=='preserve'
    checks['preflight_failure_keeps_and_reopens_original']=True
    stop_wait(target3)
    # Use an exclusive Windows socket, not a reusable bind. Release once
    # the exact new binary has reached its genuine startup error.
    env4,root4,target4=profile('rollback')
    launch(target4,env4);wait(lambda:health('0.9.12'),'rollback original');stop_wait(target4)
    blocker=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    blocker.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    blocker.bind(('127.0.0.1',18885));blocker.listen()
    try:
        process=launch(WORK/NAME,env4,'--apply-update',target4,0)
        wait(lambda:hashpath(target4)==NEW_SHA and 'ERRORE AVVIO' in (root4/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace'),'intentional startup failure')
    finally:
        blocker.close()
    assert process.wait(timeout=90)==0
    wait(lambda:hashpath(target4)==OLD_SHA and health('0.9.12'),'rollback restored and reopened original',100)
    assert any(hashpath(p)==NEW_SHA for p in target4.parent.glob('PatenteStudio.exe.failed-*'))
    checks['actual_windows_failed_start_rollback']=True
    stop_wait(target4)
    # Genuine Windows SMB loopback share. Separate desktop profiles represent
    # upgraded workstations, not distinct physical computers.
    share=scratch/'smb-documents';share.mkdir()
    share_name='PS0913CI'
    account=subprocess.check_output(['whoami'],text=True).strip()
    def ps(cmd):return subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; "+cmd],check=True,capture_output=True,text=True)
    def quote(s):return "'"+str(s).replace("'","''")+"'"
    def create_share():ps("Start-Service LanmanServer; New-SmbShare -Name "+quote(share_name)+" -Path "+quote(share)+" -FullAccess "+quote(account)+" | Out-Null")
    def remove_share():ps("Remove-SmbShare -Name "+quote(share_name)+" -Force -Confirm:$false")
    create_share()
    unc=pathlib.Path(r'\\localhost\PS0913CI')
    try:
        assert unc.is_dir()
        stations=[]
        for label,n,ident in [('smb-a','ALFA','a'*32),('smb-b','BETA','b'*32)]:
            se,sr,st=profile(label);launch(st,se);wait(lambda:health('0.9.12'),'old station startup')
            tok=cfg(sr)['admin_key']
            assert request('/api/config',tok,{'export_dir':str(unc)})['ok']
            f=dict(fixture,name=n,client_request_id=ident)
            j=request('/api/jobs',tok,f)
            local_archive=(sr/'archive.json').read_bytes()
            stop_wait(st)
            shutil.copyfile(WORK/NAME,st)
            stations.append((se,sr,st,tok,j,local_archive,f))
        sa,sra,sta,ta,ja,oldA,fa=stations[0];sb,srb,stb,tb,jb,oldB,fb=stations[1]
        launch(sta,sa);wait(lambda:health('0.9.13'),'new station A')
        assert request('/api/shared/enable',ta,{'confirm':'tutte-le-postazioni-aggiornate'})['total']==1
        stop_wait(sta)
        launch(stb,sb);wait(lambda:health('0.9.13'),'new station B')
        try:request('/api/jobs',tb,dict(fixture,name='BLOCCATA',client_request_id='c'*32));raise AssertionError('unmigrated workstation wrote')
        except urllib.error.HTTPError as e:assert e.code==503
        assert request('/api/shared/enable',tb,{'confirm':'tutte-le-postazioni-aggiornate'})['total']==2
        assert request('/api/jobs',tb,fa)['id']==ja['id']
        assert len(list(share.glob('*.jpg')))==4
        assert (sra/'archive.json').read_bytes()==oldA and (srb/'archive.json').read_bytes()==oldB
        checks['actual_windows_smb_migration_and_cross_profile_retry']=True
        # A separate Windows handle excludes the backend through UNC.
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        create=kernel.CreateFileW
        create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        create.restype=wintypes.HANDLE
        close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
        h=create(str(unc/'.PatenteStudio-Archivio.lock'),0xC0000000,0,None,4,0x80,None)
        assert h!=ctypes.c_void_p(-1).value
        fc=dict(fixture,name='GAMMA',client_request_id='c'*32)
        try:
            try:request('/api/jobs',tb,fc);raise AssertionError('shared lock bypassed')
            except urllib.error.HTTPError as e:assert e.code==503
        finally:close(h)
        jc=request('/api/jobs',tb,fc)
        assert request('/api/jobs',tb)['total']==3
        remove_share()
        try:
            try:request('/api/jobs',tb,dict(fixture,name='DELTA',client_request_id='d'*32));raise AssertionError('offline write accepted')
            except urllib.error.HTTPError as e:assert e.code==503
            assert len(list(share.glob('*.jpg')))==6
        finally:create_share()
        wait(lambda:request('/api/jobs',tb)['total']==3,'SMB reconnect',60)
        stop_wait(stb)
        launch(sta,sa);wait(lambda:health('0.9.13'),'A reconnect')
        assert request('/api/jobs',ta)['total']==3
        checks['actual_windows_smb_exclusive_lock_disconnect_and_reconnect']=True
        # Single file durable receipt survives program restart, with no overwrite.
        single=dict(fixture,name='SINGOLA',signature=None,client_request_id='e'*32)
        result=request('/api/editor/save',ta,single)
        assert result['client_request_id']=='e'*32 and len(result['files'])==1
        n=len(list(share.glob('*.jpg')))
        stop_wait(sta);launch(sta,sa);wait(lambda:health('0.9.13'),'single receipt restart')
        assert request('/api/editor/save',ta,single)['files']==result['files']
        assert len(list(share.glob('*.jpg')))==n
        dest=scratch/'separate-backup';dest.mkdir()
        assert request('/api/backup/destination',ta,{'directory':str(dest)})['directory']
        backup=dest/('PatenteStudio-Backup-'+cfg(sra)['id'])
        def complete():
            p=backup/'latest.txt'
            if not p.exists():return False
            m=json.loads((backup/p.read_text()).read_text())
            return m if len(m['objects'])>=n else False
        snap=wait(complete,'separate destination backup',60)
        restore=pathlib.Path(request('/api/backup/restore-local',ta,{})['directory'])
        assert restore.parent==sra
        for name,digest in snap['objects'].items():assert hashpath(share/name)==digest and hashpath(restore/name)==digest
        checks['windows_smb_single_receipt_and_separate_verified_backup']=True
        stop_wait(sta)
    finally:
        try:remove_share()
        except Exception:pass
    report['passed']=all(checks.values()) and len(checks)==20
    assert report['passed']
finally:
    (D/'windows-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    for target in targets:stop(target)
    server.shutdown()
