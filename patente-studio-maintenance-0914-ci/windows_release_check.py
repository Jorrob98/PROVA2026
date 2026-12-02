#!/usr/bin/env python3
"""Windows-only signed upgrade gate. Synthetic practices, isolated scratch profiles.
No signing, production publication, production paths or customer images.
Requires Windows + Edge, Python cryptography/Pillow/playwright, original signed
0.9.13 EXE/manifest and 0.9.14 EXE/loopback test manifest. Use an isolated test VM.
Optional SMB/AI stages are mandatory for a complete pass, never silently skipped.
Unsigned laboratory mode uses an explicitly pinned candidate and never certifies release.
"""
import argparse
import base64
import concurrent.futures
import ctypes
import functools
import hashlib
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import traceback
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from sign_release import REQUIRED_0914_CHECKS, STABLE_0913_SHA256, read_candidate, validate_url

ROOT=pathlib.Path(__file__).resolve().parent
OLD='0.9.13'; NEW='0.9.14'
OLD_SHA=STABLE_0913_SHA256
FEED='http://127.0.0.1:19099/update.json'
DESKTOP='http://127.0.0.1:18885'
KEY_FILE='PatenteStudio-Recovery.key'
LAB_MISSING=frozenset({'actual_signed_in_app_update_and_edge_restart','update_progress_overlay_visible_on_navigation','previous_executable_preserved_no_duplicate_update'})
LAB_REQUIRED=frozenset({'direct_update_and_edge_restart','mocked_ui_progress_overlay','previous_executable_preserved'})


def require(condition, message):
    if not condition: raise RuntimeError(message)


def sha(data): return hashlib.sha256(data).hexdigest()


def hashfile(path):
    with pathlib.Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def read_verified_manifest(exe, manifest, version, public_key, loopback=False):
    data=read_candidate(exe)
    doc=json.loads(manifest.read_text(encoding='utf-8'))
    name=f'PatenteStudio-Originale-LAN-{version}-Windows.exe'
    require(doc['version']==version and doc['file']==name and exe.name==name,'Wrong manifest identity')
    require(sha(data)==doc['sha256'],'EXE digest differs from signed manifest')
    validate_url(doc['url'],name,loopback)
    require(len(doc['notes'].encode())<=3000,'Manifest notes too long')
    msg=('\n'.join([version,name,doc['sha256'].lower(),doc['url'],doc['notes']])+'\n').encode()
    public_key.verify(base64.b64decode(doc['signature'],validate=True),msg)
    return data,doc


def wait(fn,desc,seconds=75):
    end=time.monotonic()+seconds; last=''
    while time.monotonic()<end:
        try:
            value=fn()
            if value: return value
        except (OSError,ValueError,KeyError,urllib.error.URLError,RuntimeError) as e: last=type(e).__name__
        time.sleep(.4)
    raise RuntimeError(f'{desc}: timeout ({last})')


def synthetic_fixture(name,ident):
    from PIL import Image
    photo=Image.new('L',(260,315),190); pix=photo.load()
    for y in range(315):
        for x in range(260):
            if (x-130)**2*3+(y-150)**2<12000: pix[x,y]=60+(x+y+1)%100
    signature=Image.new('L',(236,47),255); pix=signature.load()
    for x in range(20,210):
        y=15+(x+2)%15;pix[x,y]=15;pix[x,y+1]=15
    def uri(im):
        f=io.BytesIO();im.save(f,format='JPEG',quality=90)
        return 'data:image/jpeg;base64,'+base64.b64encode(f.getvalue()).decode()
    return dict(name=name,surname='PROVA',photo=uri(photo),signature=uri(signature),client_request_id=ident,icao_confirmed=True)


class LocalHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    def copyfile(self, source, output):
        # Slow down the exact candidate to make actual percentage observable.
        if self.path.endswith('.exe'):
            while block:=source.read(128*1024):
                output.write(block);time.sleep(.02)
        else: super().copyfile(source,output)


class Runner:
    def __init__(self,out,old,new,manifest,photos,smb,*,unsigned_lab=False):
        self.out=out;self.old=old;self.new=new;self.manifest=manifest;self.photos=photos;self.smb=smb;self.unsigned_lab=unsigned_lab
        self.scratch=out/'synthetic-profiles';self.scratch.mkdir()
        self.feed_dir=out/'loopback-feed';self.feed_dir.mkdir()
        self.candidate=self.feed_dir/f'PatenteStudio-Originale-LAN-{NEW}-Windows.exe'
        self.candidate.write_bytes(new)
        if not unsigned_lab:(self.feed_dir/'update.json').write_text(json.dumps(manifest),encoding='utf-8')
        self.report=dict(platform='windows',source_version=OLD,candidate_version=NEW,
                         previous_sha256=sha(old),candidate_sha256=sha(new),candidate_size=len(new),
                         checks={},passed=False,mode='unsigned_lab' if unsigned_lab else 'signed_release',
                         lab_checks={},lab_passed=False,scope='isolated Windows profiles, synthetic data; not physical agency devices',
                         notes=['Direct updater only; no signed download, no release attestation.' if unsigned_lab else 'Real update uses a signed loopback manifest; UI overlay navigation additionally uses a controlled transport.'])
        self.targets=[];self.children=[];self.completed=False;self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.server=None

    def check(self,key,condition):
        require(key in REQUIRED_0914_CHECKS,'Unknown release check')
        require(not self.unsigned_lab or key not in LAB_MISSING,'Unsigned lab cannot attest a signed update')
        require(condition,key);self.report['checks'][key]=True;self.save()

    def lab_check(self,key,condition):
        require(self.unsigned_lab and key in LAB_REQUIRED,'Invalid lab check')
        require(condition,key);self.report['lab_checks'][key]=True;self.save()

    def save(self):
        self.report['missing_checks']=sorted(REQUIRED_0914_CHECKS-self.report['checks'].keys())
        self.report['passed']=not self.unsigned_lab and self.completed and not self.report['missing_checks'] and not self.report.get('errors')
        self.report['lab_passed']=self.unsigned_lab and self.completed and set(self.report['missing_checks'])==LAB_MISSING and all(self.report['lab_checks'].get(k) is True for k in LAB_REQUIRED) and not self.report.get('errors')
        path=self.out/('windows-lab-report.json' if self.unsigned_lab else 'windows-report.json');tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.report,indent=2,ensure_ascii=False),encoding='utf-8');os.replace(tmp,path)

    def api(self,path,token=None,body=None,timeout=30):
        headers={'Content-Type':'application/json'}
        if token:headers['Authorization']='Bearer '+token
        req=urllib.request.Request(DESKTOP+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
        with self.opener.open(req,timeout=timeout) as r:return json.load(r)

    def expect_failure(self,path,token,body,codes=(409,503,400,500)):
        try:self.api(path,token,body)
        except urllib.error.HTTPError as e:
            require(e.code in codes,'Unexpected HTTP error '+str(e.code));return
        raise RuntimeError('Unexpected success: '+path)

    def health(self,version):
        h=self.api('/api/health',timeout=3)
        return h if h['version']==version and h.get('desktop_window_ready') and not h.get('collaudo') else None

    def stopped(self):
        try:self.api('/api/health',timeout=2);return False
        except OSError:return True

    def profile(self,label,data=None):
        local=self.scratch/label/'local';local.mkdir(parents=True)
        user=self.scratch/label/'user';user.mkdir()
        root=local/'Jorrob'/'PatenteStudioPWA';target=root/'Programma'/'PatenteStudio.exe';target.parent.mkdir(parents=True)
        target.write_bytes(self.old if data is None else data)
        env=dict(os.environ,LOCALAPPDATA=str(local),USERPROFILE=str(user),PATENTE_STUDIO_UPDATE_FEED=FEED)
        env.pop('PATENTE_UPDATE_READY_NONCE',None)
        self.targets.append(target);return env,root,target

    def launch(self,path,env,*args):
        proc=subprocess.Popen([str(path),*map(str,args)],env=env,cwd=str(self.feed_dir))
        self.children.append(proc);return proc

    @staticmethod
    def ps(code):return subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; "+code],check=True,capture_output=True,text=True)

    @staticmethod
    def quote(path):return "'"+str(path).replace("'","''")+"'"

    def stop_process(self,target):
        require(self.scratch in target.parents,'Refusing to stop process outside scratch profile')
        self.ps('$p='+self.quote(target)+"; $matches=@(Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $p }); foreach ($item in $matches) { try { Stop-Process -Id $item.Id -Force -ErrorAction Stop } catch { if (Get-Process -Id $item.Id -ErrorAction SilentlyContinue) { throw } } }; exit 0")

    def stop_edge_profile(self,target):
        require(self.scratch in target.parents,'Refusing to stop Edge outside scratch profile')
        profile=str(target.parent.parent/'DesktopProfile')
        # Chromium may quote the whole argument or only its value. Match an
        # exact argument, not a path substring, and only the scratch profile.
        value=re.escape(profile)
        pattern=r'(?i)(?:^|\s)(?:"--user-data-dir='+value+r'"|--user-data-dir="'+value+r'"|--user-data-dir='+value+r')(?=\s|$)'
        self.ps('$pattern='+self.quote(pattern)+"; $matches=@(Get-CimInstance Win32_Process -Filter \"Name = 'msedge.exe'\" | Where-Object { $_.CommandLine -match $pattern }); foreach ($item in $matches) { try { Stop-Process -Id $item.ProcessId -Force -ErrorAction Stop } catch { if (Get-Process -Id $item.ProcessId -ErrorAction SilentlyContinue) { throw } } }; exit 0")

    def stop(self,target):
        self.stop_process(target)
        wait(self.stopped,'scratch backend stopped',20)
        self.stop_edge_profile(target)

    def stage_failure(self,label,exc):
        self.report.setdefault('errors',[]).append(label+': '+type(exc).__name__+': '+str(exc))
        # Only synthetic scratch profiles; never include config, keys, or JPEGs.
        info={'stage':label,'traceback':traceback.format_exc(limit=12),'profiles':{}}
        for target in self.targets:
            root=target.parent.parent;log=root/'diagnostica'/'avvio.log'
            if log.is_file():
                lines=log.read_text(encoding='utf-8',errors='replace').splitlines()[-60:]
                info['profiles'][str(root.relative_to(self.scratch))]=lines
        info['child_exit_codes']=[p.poll() for p in self.children]
        self.report.setdefault('stage_diagnostics',[]).append(info)
        self.save()

    def cleanup_stage(self):
        for target in self.targets:
            self.stop_process(target)
            self.stop_edge_profile(target)
        for proc in self.children:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
        wait(self.stopped,'stage backend stopped',20)
        # A stale listener must not be used by the next independent profile.
        for port in (18885,18886):
            with socket.socket() as sock:
                sock.settimeout(1)
                require(sock.connect_ex(('127.0.0.1',port))!=0,'Scratch port still occupied: '+str(port))

    def run_stage(self,label,fn):
        self.report['stage']=label;self.save()
        try:fn()
        except Exception as e:self.stage_failure(label,e)
        # Never continue if isolation cleanup fails.
        self.cleanup_stage()

    def cfg(self,root):return json.loads((root/'config.json').read_text(encoding='utf-8'))

    def qr(self,root,token):
        q=self.api('/api/pairing',token);u=urllib.parse.urlparse(q['url']);frag=urllib.parse.parse_qs(u.fragment)
        require(u.port==18886 and frag['pair'][0]==self.cfg(root)['capture_key'],'QR token or port changed')
        pin=frag['pin'][0]
        # Test pinned loopback TLS cert, not public trust or physical Android.
        with socket.create_connection(('127.0.0.1',18886),timeout=10) as c:
            with ssl._create_unverified_context().wrap_socket(c,server_hostname='localhost') as tls:
                require(sha(tls.getpeercert(binary_form=True))==pin,'TLS pin mismatch')
        return pin

    def snapshot(self,backup,n):
        p=backup/'latest.txt'
        if not p.exists():return None
        doc=json.loads((backup/p.read_text().strip()).read_text())
        return doc if len(doc['objects'])>=n else None

    def verify_restore(self,snap,export,restored):
        require(restored!=export and self.scratch in restored.parents,'Restore target outside scratch')
        for name,digest in snap['objects'].items():
            require(pathlib.Path(name).name==name,'Invalid restored filename')
            require(hashfile(restored/name)==digest and hashfile(export/name)==digest,'Restore byte mismatch')

    def core(self):
        env,root,target=self.profile('normal');self.launch(target,env)
        wait(lambda:self.health(OLD),'original Edge window')
        token=self.cfg(root)['admin_key'];export=self.scratch/'normal'/'RINNOVO PATENTE';export.mkdir()
        require(self.api('/api/config',token,{'export_dir':str(export)})['ok'],'export config')
        fixture=synthetic_fixture('PRIMA','a'*32);job=self.api('/api/jobs',token,fixture)
        require(job['photo_bytes']<=35000 and job['signature_bytes']<=20000 and len(list(export.glob('*.jpg')))==2,'original capture')
        pin=self.qr(root,token);self.check('original_0913_capture_and_qr',True)
        cfg=(root/'config.json').read_bytes();archive=(root/'archive.json').read_bytes();images={p.name:hashfile(p) for p in export.glob('*.jpg')}
        progress=[]
        if self.unsigned_lab:
            # This exercises the exact existing updater on scratch data only.
            # No test manifest is created, and no signed-update claim is made.
            self.stop(target)
            process=self.launch(self.candidate,env,'--apply-update',target,0)
            wait(lambda:hashfile(target)==sha(self.new) and self.health(NEW),'direct lab candidate installed',100)
            require(process.wait(timeout=60)==0,'direct lab updater did not exit')
            wait(lambda:'Avvio aggiornamento confermato' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace'),'direct startup acknowledgment',60)
            self.lab_check('direct_update_and_edge_restart',True)
        else:
            require(self.api('/api/update',token)['available'],'old app does not see signed update')
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future=pool.submit(self.api,'/api/update/install',token,{},120)
                while not future.done():
                    try:
                        p=self.api('/api/update/progress',token,timeout=2)
                        if isinstance(p.get('percent'),(int,float)):progress.append(p['percent'])
                    except OSError:pass
                    time.sleep(.15)
                result=future.result();require(NEW in result['message'],'signed upgrade not scheduled')
            wait(lambda:hashfile(target)==sha(self.new) and self.health(NEW),'actual installed candidate',100)
            wait(lambda:'Avvio aggiornamento confermato' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace'),'startup acknowledgment',60)
            self.report['actual_progress_samples']=progress
            self.check('actual_signed_in_app_update_and_edge_restart',True)
        self.check('configuration_archive_images_and_legacy_tablet_pin_preserved',(root/'config.json').read_bytes()==cfg and (root/'archive.json').read_bytes()==archive and {p.name:hashfile(p) for p in export.glob('*.jpg')}==images and self.qr(root,token)==pin)
        preserved=any(hashfile(p)==OLD_SHA for p in target.parent.glob('PatenteStudio.exe.old-*'))
        if self.unsigned_lab:self.lab_check('previous_executable_preserved',preserved)
        else:self.check('previous_executable_preserved_no_duplicate_update',preserved and not self.api('/api/update',token)['available'])
        self.api('/api/editor/save',token,synthetic_fixture('SECONDA','b'*32))
        self.check('production_editor_save_after_update',len(list(export.glob('*.jpg')))==4)
        duplicate=self.launch(target,env);self.check('duplicate_instance_prevented',duplicate.wait(timeout=20)==0 and bool(self.health(NEW)))
        self.stop(target);self.launch(target,env);wait(lambda:self.health(NEW),'reopen after forced stop');self.check('reopen_after_forced_exit',True)
        integrity=self.api('/api/diagnostics',token,{})['archive_integrity']
        self.check('archive_integrity_full_jpeg_decode',integrity['checked']==4 and integrity['valid']==4 and not integrity['invalid'])
        backup=root/'BackupDocumenti';snap=wait(lambda:self.snapshot(backup,4),'automatic document backup',65)
        restored=pathlib.Path(self.api('/api/backup/restore-local',token,{})['directory']);self.verify_restore(snap,export,restored)
        self.check('automatic_document_backup_and_non_destructive_restore',True)
        try:self.browser(root,token,progress)
        except Exception as e:self.report.setdefault("errors",[]).append("Edge/AI stage: "+type(e).__name__+": "+str(e));self.save()
        self.stop(target)

    def candidate_profile(self,label):
        env,root,target=self.profile(label,self.new);self.launch(target,env)
        wait(lambda:self.health(NEW),'candidate '+label+' ready',100)
        require(hashfile(target)==sha(self.new),'candidate digest changed')
        token=self.cfg(root)['admin_key'];export=self.scratch/label/'RINNOVO PATENTE';export.mkdir()
        require(self.api('/api/config',token,{'export_dir':str(export)})['ok'],'candidate export config')
        self.api('/api/jobs',token,synthetic_fixture('PRIMA','a'*32))
        self.api('/api/jobs',token,synthetic_fixture('SECONDA','b'*32))
        require(self.api('/api/jobs',token)['total']==2 and len(list(export.glob('*.jpg')))==4,'candidate seed archive')
        return env,root,target,token,export

    def pending_recovery(self):
        env,root,target,token,export=self.candidate_profile('pending-recovery')
        # Force a real archive commit failure after staging both JPEGs.
        prev=root/'archive.json.previous';hold=root/'archive.previous-test-hold'
        if prev.exists():prev.rename(hold)
        prev.mkdir()
        pending=synthetic_fixture('RECUPERO','c'*32)
        try:
            self.expect_failure('/api/jobs',token,pending)
            require(len(list(export.glob('*.jpg')))==6,'pending pair not preserved')
            require((root/'PairPending'/('c'*32+'.json')).is_file(),'pending journal missing')
            self.stop(target)
        finally:
            if prev.is_dir():prev.rmdir()
            if hold.exists():hold.rename(prev)
        self.launch(target,env);wait(lambda:self.health(NEW),'restart with pending pair')
        wait(lambda:self.api('/api/jobs',token)['total']==3,'automatic pair recovery',70)
        self.check('actual_windows_pending_pair_recovery_after_restart',len(list(export.glob('*.jpg')))==6 and not (root/'PairPending'/('c'*32+'.json')).exists())
        self.stop(target)

    def sealed_backup(self):
        env,root,target,token,export=self.candidate_profile('sealed-backup')
        # Test the real encrypted backup API independently with synthetic data.
        backup=root/'BackupDocumenti'
        keydir=self.scratch/'sealed-key';dest=self.scratch/'sealed-destination';keydir.mkdir();dest.mkdir()
        snap=wait(lambda:self.snapshot(backup,4),'backup including seeded pair',65)
        wait(lambda:self.api('/api/backup/sealed/key',token,{'key_directory':str(keydir)}),'generate test recovery key',40)
        key=(keydir/KEY_FILE).read_bytes();enable=dict(mode='enable',key_directory=str(keydir),destination=str(dest),confirm='chiave-di-emergenza-conservata')
        self.api('/api/backup/sealed/auto',token,enable)
        wait(lambda:self.api('/api/diagnostics',token,{})['sealed_auto']['state']=='verified','daily encrypted backup',80)
        copies=list(dest.glob('*.psbackup'));require(len(copies)==1,'daily duplicate');copy=copies[0];digest=hashfile(copy)
        r=self.api('/api/backup/sealed/restore',token,{'key_directory':str(keydir),'source':str(copy)})
        self.verify_restore(snap,export,pathlib.Path(r['directory']))
        self.stop(target);self.launch(target,env);wait(lambda:self.health(NEW),'encrypted backup restart')
        wait(lambda:self.api('/api/diagnostics',token,{})['sealed_auto']['state']=='verified','daily copy verified after restart',80)
        self.check('actual_windows_sealed_daily_copy_and_restore',len(list(dest.glob('*.psbackup')))==1 and hashfile(copy)==digest and key not in (root/'config.json').read_bytes())
        self.stop(target);(keydir/KEY_FILE).rename(keydir/'test-key-hold')
        self.launch(target,env);wait(lambda:self.health(NEW),'missing key restart')
        wait(lambda:self.api('/api/diagnostics',token,{})['sealed_auto']['state']=='incomplete','missing key rejected',80)
        self.stop(target);(keydir/KEY_FILE).write_bytes(bytes([key[0]^1])+key[1:]);self.launch(target,env);wait(lambda:self.health(NEW),'changed key restart')
        wait(lambda:self.api('/api/diagnostics',token,{})['sealed_auto']['state']=='incomplete','changed key rejected',80)
        self.expect_failure('/api/backup/sealed/restore',token,{'key_directory':str(keydir),'source':str(copy)},(409,))
        self.check('actual_windows_sealed_missing_or_changed_key_rejected',hashfile(copy)==digest)
        self.stop(target)

    def browser(self,root,token,progress):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1280,'height':850});page.set_default_timeout(30000)
            external=[]
            def route(r):
                if r.request.url.startswith(DESKTOP+'/'):r.continue_()
                else:external.append(r.request.url.split('?')[0]);r.abort()
            page.route('http://**/*',route);page.route('https://**/*',route)
            page.goto(DESKTOP+'/?pswin=ci-browser-test#admin='+token,wait_until='domcontentloaded')
            page.locator('#ps-lan-shell-host').wait_for(state='visible')
            self.check('actual_edge_desktop_route',page.evaluate("!document.documentElement.classList.contains('ps-starting')&&!document.documentElement.classList.contains('ps-pc-boot')"))
            if self.photos:
                results=[];seen=set()
                for path in sorted(self.photos.iterdir()):
                    if path.suffix.lower() not in ('.jpg','.jpeg','.png') or not path.is_file():continue
                    data=path.read_bytes();require(len(data)<=10*1024*1024,'Photo too large for controlled test')
                    if sha(data) in seen:continue
                    seen.add(sha(data));uri='data:image/'+('png' if path.suffix.lower()=='.png' else 'jpeg')+';base64,'+base64.b64encode(data).decode()
                    result=page.evaluate('''async(uri)=>{const src=new Image();src.src=uri;await src.decode();const base=document.createElement('canvas');base.width=src.width;base.height=src.height;base.getContext('2d').drawImage(src,0,0);const d=await PSLocalPhoto.detectFace(base);if(d.count!==1||!d.face)return{faces:d.count,engine:'none'};const f=d.face,W=260,H=315,fh=f.h*base.height,fw=f.w*base.width,fx=f.x*base.width,fy=f.y*base.height;const h=Math.min(Math.max(fh*3.05,fw*2.8),base.height,base.width*H/W),w=h*W/H,x=Math.max(0,Math.min(base.width-w,fx+fw*.5-w*.5)),y=Math.max(0,Math.min(base.height-h,fy+fh*.5+h*.07-h*.5));const c=document.createElement('canvas');c.width=W;c.height=H;c.getContext('2d').drawImage(base,x,y,w,h,0,0,W,H);const cropped=await PSLocalPhoto.detectFace(c);if(cropped.count!==1||!cropped.face)return{faces:cropped.count,engine:'none'};const out=await PSLocalPhoto.advanced(c,cropped.face);let blob;for(const q of [.92,.85,.75,.65,.5,.35]){blob=await new Promise(r=>out.canvas.toBlob(r,'image/jpeg',q));if(blob.size<=35000)break}return{faces:cropped.count,engine:out.engine,removed:out.removed,bytes:blob.size,width:out.canvas.width,height:out.canvas.height};}''',uri)
                    results.append(dict(sample=len(results)+1,**result))
                self.report['photo_results']=results
                self.check('offline_ai_inference_independent_photos',len(results)>=3 and not external and all(x['engine']=='ai' and x['faces']==1 and x['width']==260 and x['height']==315 and 0<x['bytes']<=35000 for x in results))
            page.locator('#ps45-sidenav [data-key=settings]').click();page.on('dialog',lambda dialog:dialog.accept())
            page.evaluate('''()=>{const real=window.fetch;window.fetch=async (input,opts)=>{const p=String(input);if(p==='/api/update')return new Response(JSON.stringify({available:true,version:'0.9.15',notes:'Test UI',source:'online',path:'',online_feed:''}),{status:200});if(p==='/api/update/progress')return new Response(JSON.stringify({phase:'downloading',received:370000,total:1000000,percent:37}),{status:200});if(p==='/api/update/install'){await new Promise(r=>setTimeout(r,1800));return new Response(JSON.stringify({message:'Test UI: riavvio'}),{status:200})}return real(input,opts)}}''')
            page.locator('#psLocalCheckUpdate').click();page.locator('#psLocalInstallUpdate').wait_for(state='visible');page.locator('#psLocalInstallUpdate').click()
            page.locator('#ps-update-overlay').wait_for(state='visible')
            wait(lambda:page.locator('#ps-update-overlay progress').evaluate('e=>e.value')==37,'UI 37 percent',10)
            page.locator('#ps45-sidenav [data-key=dashboard]').click();require(page.locator('#ps-update-overlay').is_visible(),'progress overlay hidden on navigation')
            wait(lambda:page.locator('#ps-update-overlay progress').evaluate('e=>e.value')==100,'UI 100 percent',10)
            if self.unsigned_lab:self.lab_check('mocked_ui_progress_overlay',True)
            else:self.check('update_progress_overlay_visible_on_navigation',any(0<p<100 for p in progress))
            browser.close()

    def rollback(self):
        env,root,target=self.profile('rollback');self.launch(target,env);wait(lambda:self.health(OLD),'rollback original');self.stop(target)
        blocker=socket.socket(socket.AF_INET,socket.SOCK_STREAM);blocker.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1);blocker.bind(('127.0.0.1',18885));blocker.listen()
        try:
            process=self.launch(self.candidate,env,'--apply-update',target,0)
            wait(lambda:hashfile(target)==sha(self.new) and 'ERRORE AVVIO' in (root/'diagnostica'/'avvio.log').read_text(encoding='utf-8',errors='replace'),'intentional startup failure',75)
        finally:blocker.close()
        require(process.wait(timeout=90)==0,'updater did not exit');wait(lambda:hashfile(target)==OLD_SHA and self.health(OLD),'rollback restored original',100)
        self.check('actual_windows_failed_start_rollback',any(hashfile(p)==sha(self.new) for p in target.parent.glob('PatenteStudio.exe.failed-*')) and any(hashfile(p)==OLD_SHA for p in target.parent.glob('PatenteStudio.exe.old-*')))
        self.stop(target)

    def smb_checks(self):
        share=self.scratch/'smb-documents';share.mkdir();name='PS0914CI'+uuid.uuid4().hex[:8];account=subprocess.check_output(['whoami'],text=True).strip();unc=pathlib.Path('\\\\localhost\\'+name)
        created=False
        def create():
            nonlocal created
            self.ps('New-SmbShare -Name '+self.quote(name)+' -Path '+self.quote(share)+' -FullAccess '+self.quote(account)+' | Out-Null');created=True
        def remove():
            nonlocal created
            if created:self.ps('Remove-SmbShare -Name '+self.quote(name)+' -Force -Confirm:$false');created=False
        try:
            create();require(unc.is_dir(),'SMB loopback inaccessible');stations=[]
            for label,n,ident in [('smb-a','ALFA','d'*32),('smb-b','BETA','e'*32)]:
                env,root,target=self.profile(label);self.launch(target,env);wait(lambda:self.health(OLD),'old SMB profile');token=self.cfg(root)['admin_key']
                require(self.api('/api/config',token,{'export_dir':str(unc)})['ok'],'SMB config')
                fixture=synthetic_fixture(n,ident);job=self.api('/api/jobs',token,fixture);archive=(root/'archive.json').read_bytes();self.stop(target)
                # Independent profile migration uses same exact candidate (signed
                # in-app upgrade already exercised in core). No production files.
                shutil.copyfile(self.candidate,target);stations.append((env,root,target,token,job,archive,fixture))
            ea,ra,ta,ka,ja,aa,fa=stations[0];eb,rb,tb,kb,jb,ab,fb=stations[1]
            self.launch(ta,ea);wait(lambda:self.health(NEW),'SMB candidate A');require(self.api('/api/shared/enable',ka,{'confirm':'tutte-le-postazioni-aggiornate'})['total']==1,'first migration');self.stop(ta)
            self.launch(tb,eb);wait(lambda:self.health(NEW),'SMB candidate B');self.expect_failure('/api/jobs',kb,synthetic_fixture('BLOCCATA','f'*32),(503,))
            require(self.api('/api/shared/enable',kb,{'confirm':'tutte-le-postazioni-aggiornate'})['total']==2,'second migration')
            self.check('actual_windows_smb_migration_and_cross_profile_retry',self.api('/api/jobs',kb,fa)['id']==ja['id'] and len(list(share.glob('*.jpg')))==4 and (ra/'archive.json').read_bytes()==aa and (rb/'archive.json').read_bytes()==ab)
            from ctypes import wintypes
            kernel=ctypes.WinDLL('kernel32',use_last_error=True);cf=kernel.CreateFileW;cf.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE];cf.restype=wintypes.HANDLE
            close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
            h=cf(str(unc/'.PatenteStudio-Archivio.lock'),0xC0000000,0,None,4,0x80,None);require(h!=ctypes.c_void_p(-1).value,'exclusive SMB lock failed')
            fc=synthetic_fixture('GAMMA','f'*32)
            try:self.expect_failure('/api/jobs',kb,fc,(503,))
            finally:close(h)
            self.api('/api/jobs',kb,fc);remove()
            try:self.expect_failure('/api/jobs',kb,synthetic_fixture('DELTA','1'*32),(503,));require(len(list(share.glob('*.jpg')))==6,'offline mutation')
            finally:create()
            wait(lambda:self.api('/api/jobs',kb)['total']==3,'SMB reconnect');self.stop(tb);self.launch(ta,ea);wait(lambda:self.health(NEW),'SMB A reconnect')
            self.check('actual_windows_smb_exclusive_lock_disconnect_and_reconnect',self.api('/api/jobs',ka)['total']==3)
            single=synthetic_fixture('SINGOLA','2'*32);single['signature']=None
            result=self.api('/api/editor/save',ka,single);n=len(list(share.glob('*.jpg')));self.stop(ta);self.launch(ta,ea);wait(lambda:self.health(NEW),'single receipt restart')
            require(self.api('/api/editor/save',ka,single)['files']==result['files'] and len(list(share.glob('*.jpg')))==n,'single receipt duplicate')
            dest=self.scratch/'separate-backup';dest.mkdir();require(self.api('/api/backup/destination',ka,{'directory':str(dest)})['directory'],'backup destination')
            backup=dest/('PatenteStudio-Backup-'+self.cfg(ra)['id']);snap=wait(lambda:self.snapshot(backup,n),'separate backup',80)
            restored=pathlib.Path(self.api('/api/backup/restore-local',ka,{})['directory']);self.verify_restore(snap,share,restored)
            self.check('windows_smb_single_receipt_and_separate_verified_backup',True);self.stop(ta)
        finally:remove()

    def run(self):
        self.save()
        try:
            self.server=http.server.ThreadingHTTPServer(('127.0.0.1',19099),functools.partial(LocalHandler,directory=str(self.feed_dir)))
            thread=threading.Thread(target=self.server.serve_forever,daemon=True);thread.start()
            # Independent profiles and exact-path cleanup prevent one failure
            # from suppressing evidence for the other mandatory checks.
            self.run_stage('core',self.core)
            self.run_stage('pending_pair_recovery',self.pending_recovery)
            self.run_stage('sealed_daily_backup',self.sealed_backup)
            self.run_stage('rollback',self.rollback)
            if self.smb:self.run_stage('smb',self.smb_checks)
            else:self.report['notes'].append('SMB gate not run (requires isolated Windows host with SMB share privileges).')
            if not self.photos:self.report['notes'].append('Independent AI sample not supplied; AI gate not passed.')
            self.completed=True;self.report['stage']='complete'
        except Exception as e:self.stage_failure(self.report.get('stage','setup'),e)
        finally:
            # Do not stop or alter unrelated processes. The scratch report is
            # kept for review even when the OS prevents cleanup.
            for target in self.targets:
                try:self.stop_process(target);self.stop_edge_profile(target)
                except Exception as e:self.report.setdefault('errors',[]).append('Scratch cleanup: '+type(e).__name__)
            for proc in self.children:
                if proc.poll() is None:
                    try:proc.terminate();proc.wait(timeout=10)
                    except Exception as e:self.report.setdefault('errors',[]).append('Scratch child cleanup: '+type(e).__name__)
            if self.server:self.server.shutdown();self.server.server_close()
            self.save()
        return 0 if (self.report['lab_passed'] if self.unsigned_lab else self.report['passed']) else 1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-exe','old-manifest','candidate','output'):p.add_argument('--'+arg,type=pathlib.Path,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--test-manifest',type=pathlib.Path)
    mode.add_argument('--unsigned-lab-sha256',help='Explicit digest of exact unsigned candidate; never release evidence')
    p.add_argument('--photos',type=pathlib.Path,help='Independent public/consented face photos, no customer documents');p.add_argument('--smb',action='store_true');p.add_argument('--confirm-isolated-windows',action='store_true')
    a=p.parse_args()
    if sys.platform!='win32' or not a.confirm_isolated_windows or not __debug__:p.error('Requires isolated Windows test host; no optimized Python and no production PC')
    # Do not start a second instance on a live workstation or occupied ports.
    for port in (18885,18886,19099):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            try:s.bind(('127.0.0.1',port))
            except OSError:p.error(f'Port {port} already in use: no test started')
    key=Ed25519PublicKey.from_public_bytes(base64.b64decode(re.search(r'const updateSigningKeyB64 = "([^"]+)"',(ROOT/'update_online.go').read_text()).group(1)))
    old,_=read_verified_manifest(a.old_exe,a.old_manifest,OLD,key)
    require(sha(old)==OLD_SHA,'Previous EXE is not the known stable 0.9.13')
    unsigned_lab=a.unsigned_lab_sha256 is not None
    if unsigned_lab:
        new=read_candidate(a.candidate)
        require(a.candidate.name==f'PatenteStudio-Originale-LAN-{NEW}-Windows.exe','Wrong candidate filename')
        require(re.fullmatch(r'[0-9a-f]{64}',a.unsigned_lab_sha256) and sha(new)==a.unsigned_lab_sha256,'Lab candidate digest mismatch')
        manifest=None
    else:new,manifest=read_verified_manifest(a.candidate,a.test_manifest,NEW,key,True)
    out=a.output.resolve();require(out!=ROOT and ROOT not in out.parents,'Output must be outside source tree');out.mkdir(parents=True,exist_ok=False)
    return Runner(out,old,new,manifest,a.photos,a.smb,unsigned_lab=unsigned_lab).run()

if __name__=='__main__':raise SystemExit(main())
