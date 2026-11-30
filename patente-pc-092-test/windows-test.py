import http.client, base64, hashlib, json, pathlib, zlib, os, shutil, subprocess, time, urllib.request, urllib.error, ssl, socket, re, threading, functools, http.server, tempfile, uuid, io
from PIL import Image, ImageDraw

workspace=pathlib.Path.cwd()
stage=workspace/'patente-pc-092-test'
recovery=workspace/'recovery'
m=json.loads((stage/'skeleton.json').read_text())
raw=bytearray(zlib.decompress(base64.b64decode(''.join(f.read_text().strip() for f in sorted(stage.glob('part-*.b64'))),validate=True)))
assert len(raw)==m['size']
for x in m['ops']:
    b=(recovery/x['path']).read_bytes()
    assert len(b)==x['size'] and hashlib.sha256(b).hexdigest()==x['sha256']
    assert not any(raw[x['offset']:x['offset']+x['size']])
    raw[x['offset']:x['offset']+x['size']]=b
assert hashlib.sha256(raw).hexdigest()==m['sha256']
manifest=json.loads((stage/'test-update.json').read_text())
report={'candidate_sha256':m['sha256'],'candidate_size':len(raw),'checks':{}}
def mark(k,v=True):
    report['checks'][k]=v
    print(k,v,flush=True)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
sandbox=pathlib.Path(tempfile.mkdtemp(prefix='patente-ci-'))
feed=sandbox/'feed';feed.mkdir()
(feed/manifest['file']).write_bytes(raw)
(feed/'update.json').write_text(json.dumps(manifest),encoding='utf-8')
old=workspace/'patente-studio-updates'/'PatenteStudio-Originale-LAN-0.9.1-Windows.exe'
assert digest(old)=='c7884056a0261888fb1c01271034e04da6ba7032caf3c52819cb96ceaf3cdda0'
root=sandbox/'local'/'Jorrob'/'PatenteStudioPWA'
target=root/'Programma'/'PatenteStudio.exe'
target.parent.mkdir(parents=True)
shutil.copyfile(old,target)
env=os.environ.copy()
env['LOCALAPPDATA']=str(sandbox/'local')
env['PATENTE_STUDIO_UPDATE_FEED']='http://127.0.0.1:18889/update.json'
env['PATENTE_STUDIO_LAN_IP']='192.168.10.25'
env['NO_PROXY']='127.0.0.1,localhost'
export=sandbox/'RINNOVO PATENTE FITTIZIO';export.mkdir()
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',18889),functools.partial(QuietHandler,directory=str(feed)))
threading.Thread(target=server.serve_forever,daemon=True).start()
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(path,token=None,body=None,timeout=10):
    headers={}
    if token:headers['Authorization']='Bearer '+token
    if body is not None:headers['Content-Type']='application/json'
    req=urllib.request.Request('http://127.0.0.1:18885'+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
    with opener.open(req,timeout=timeout) as r:return json.load(r)
def wait_health(version,seconds=65,ready=False):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            h=call('/api/health',timeout=2)
            if h.get('version')==version and (not ready or h.get('desktop_window_ready') is True):return h
        except Exception:pass
        time.sleep(.5)
    raise RuntimeError('No verified health for '+version)
def jpeg(img):
    buf=io.BytesIO();img.save(buf,format='JPEG',quality=90);return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
def pinned_peer(pin):
    # Local synthetic fixture only: check DER pin exactly; real Android also verifies IP SAN and validity.
    c=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);c.check_hostname=False;c.verify_mode=ssl.CERT_NONE
    with socket.create_connection(('127.0.0.1',18886),timeout=5) as raw:
        with c.wrap_socket(raw,server_hostname='192.168.10.25') as tls:
            assert hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()==pin
def tablet_request(path,token=None,body=None):
    # Same certificate and origin as the actual native 1.0.2 QR contract.
    # Connect to the loopback test runner but use the advertised IP for SAN validation.
    ctx=ssl.create_default_context(cafile=str(root/'certs'/'ca-per-tablet.crt'))
    class LocalPinnedConnection(http.client.HTTPSConnection):
        def connect(self):
            raw=socket.create_connection(('127.0.0.1',18886),timeout=10)
            self.sock=self._context.wrap_socket(raw,server_hostname='192.168.10.25')
            assert hashlib.sha256(self.sock.getpeercert(binary_form=True)).hexdigest()==pin0
    conn=LocalPinnedConnection('192.168.10.25',18886,context=ctx,timeout=10)
    headers={'Origin':'https://192.168.10.25:18886'}
    if token:headers['Authorization']='Bearer '+token
    if body is not None:headers['Content-Type']='application/json'
    try:
        conn.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body).encode(),headers=headers)
        resp=conn.getresponse();data=resp.read()
        return resp.status,json.loads(data)
    finally:conn.close()
def pin_of(q):return re.search(r'&pin=([a-f0-9]{64})$',q['url']).group(1)
def make_job():
    p=Image.new('RGB',(260,315),(240,240,240));d=ImageDraw.Draw(p);d.ellipse((64,45,196,250),fill=(160,120,100));d.ellipse((92,110,110,128),fill='black');d.ellipse((148,110,166,128),fill='black')
    s=Image.new('RGB',(236,47),'white');d=ImageDraw.Draw(s);d.line([(15,30),(38,8),(60,35),(90,12),(115,32),(145,9),(185,28),(220,20)],fill='black',width=3)
    return dict(name='FITTIZIO',surname='COLLAUDO',photo=jpeg(p),signature=jpeg(s),icao_confirmed=True,client_request_id=str(uuid.uuid4()))
proc=None
try:
    proc=subprocess.Popen([str(target),'--installed'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    wait_health('0.9.1')
    config=json.loads((root/'config.json').read_text())
    admin=config['admin_key'];capture=config['capture_key'];assert admin and capture
    call('/api/config',admin,{'export_dir':str(export)})
    config0=(root/'config.json').read_bytes()
    q0=call('/api/pairing',admin)
    pin0=pin_of(q0);pinned_peer(pin0)
    assert capture in q0['url']
    job=make_job()
    created=call('/api/jobs',capture,job)
    oldfiles={p.name:digest(p) for p in export.glob('*.jpg')}
    assert len(oldfiles)==2
    archive0=(root/'archive.json').read_bytes()
    mark('original_091_config_archive_qr_and_capture')
    update=call('/api/update',admin)
    assert update.get('available') and update.get('version')=='0.9.2',str(update.get('reason','unavailable'))
    mark('original_091_sees_signed_092')
    install=call('/api/update/install',admin,{},timeout=45)
    mark('original_091_installer_requested')
    wait_health('0.9.2',seconds=100,ready=True)
    time.sleep(3)
    wait_health('0.9.2',seconds=10,ready=True)
    assert digest(target)==m['sha256']
    mark('actual_windows_update_and_edge_window')
    assert (root/'config.json').read_bytes()==config0
    assert (root/'archive.json').read_bytes()==archive0
    assert {p.name:digest(p) for p in export.glob('*.jpg')}==oldfiles
    cfg=call('/api/config',admin);assert cfg['export_dir']==str(export) and cfg['version']=='0.9.2' and not cfg.get('collaudo')
    q=call('/api/pairing',admin);assert q['url']==q0['url'];pinned_peer(pin0)
    mark('configuration_archive_files_and_tablet_pin_preserved')
    # Existing credentials still work; exercise acquisition path after migration.
    job2=make_job();job2['name']='SECONDO'
    assert tablet_request('/api/session',capture)[0]==200
    assert tablet_request('/api/session','invalid-token')[0]==401
    assert tablet_request('/api/config',capture)[0] in (401,403,404)
    code=call('/api/lan/practice',admin,{'name':'SECONDO','surname':'COLLAUDO'})['code']
    status,claimed=tablet_request('/api/lan/claim',capture,{'code':code})
    assert status==200 and claimed['name']=='SECONDO' and claimed['surname']=='COLLAUDO'
    assert tablet_request('/api/lan/claim',capture,{'code':code})[0]==400
    device=uuid.uuid4().hex
    assert tablet_request('/api/lan/heartbeat',capture,{'device':device})[0]==200
    status,received=tablet_request('/api/jobs',capture,job2)
    assert status==201
    assert tablet_request('/api/jobs',capture,job2)[0] in (200,201)
    assert len(list(export.glob('*.jpg')))==4
    mark('android_102_tls_pin_san_capture_claim_retry_and_access_control')
    mark('capture_after_update')
    opened=call('/api/open-folder',admin,{})
    mark('folder_open_response',opened)
    assert opened.get('ok') is True
    mark('folder_open_success')
    assert any(digest(p)==digest(old) for p in target.parent.glob('PatenteStudio.exe.old-*'))
    mark('rollback_executable_preserved')
    latest=call('/api/update',admin)
    assert not latest.get('available')
    mark('no_duplicate_update')

    # Actual upgraded app on a separate headless Edge instance, no office data.
    from playwright.sync_api import sync_playwright
    external=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1253,'height':836})
        def guard(r):
            if r.request.url.startswith('http://127.0.0.1:18885/'):r.continue_()
            else:external.append(r.request.url.split('?')[0]);r.abort()
        page.route('**/*',guard)
        page.goto('http://127.0.0.1:18885/#admin='+admin)
        page.locator('#ps44-import').wait_for(timeout=20000)
        page.locator('#ps45-sidenav [data-key=settings]').click()
        tech=page.locator('#ps-ui-diagnostics')
        assert not tech.is_visible()
        assert not page.locator('[data-pc-diagnostic]').is_visible()
        assert not page.locator('.ps-office-tools').is_visible()
        for theme in ['dark','light']:
            page.locator('#ps43-ux-essential').click()
            assert tech.is_visible()
            tech.locator('summary').click()
            assert page.locator('[data-pc-diagnostic]').is_visible()
            assert page.locator('.ps-office-tools').is_visible()
            assert page.locator('#psLocalAI').is_visible()
            page.locator('[data-pc-diagnostic] button').click()
            from playwright.sync_api import expect
            expect(page.locator('.ps-tech-result li').first).to_be_visible(timeout=20000)
            assert page.locator('.ps-tech-result li').count()>=5
            page.locator('#ps43-ux-essential').click()
            assert not tech.is_visible() and not tech.evaluate('d=>d.open')
            assert not page.locator('#psLocalAI').is_visible()
            if theme=='dark':page.locator('#ps43-ux-theme').click()
        page.locator('#ps43-ux-theme').click()
        mark('diagnostics_hidden_and_advanced_both_themes')
        for id in ['psLocalCheckUpdate','psLocalSaveFolder']:
            assert page.locator('#'+id).evaluate('(b)=>parseInt(getComputedStyle(b).minHeight)>=40&&["flex","inline-flex"].includes(getComputedStyle(b).display)')
        page.locator('#ps45-sidenav [data-key=dashboard]').click()
        page.locator('#ps44-import').click()
        assert page.locator('#ps-lan-new').evaluate('d=>getComputedStyle(d).backgroundColor')=='rgb(28, 45, 66)'
        page.locator('#ps-lan-new-close').click()
        page.locator('#ps-ui-import').click()
        page.locator('#pspi-dialog').wait_for()
        assert page.locator('#pspi-clean').is_visible()
        assert page.locator('.ps43-options').is_visible()
        assert page.locator('.ps42-brushbar').is_visible()
        assert page.locator('.ps43-options [data-profile]').count()==3
        assert page.locator('#pspi-photo').evaluate('e=>Math.abs(e.getBoundingClientRect().width/e.getBoundingClientRect().height-260/315)<.01')
        mark('actual_edge_settings_dialog_and_background_controls')
        # A public, downloaded test portrait is loaded from a local file; offline inference.
        page.locator('#pspi-photo-file').set_input_files(str(workspace/'portrait.jpg'))
        from playwright.sync_api import expect
        expect(page.locator('#pspi-photo-status')).to_have_text(re.compile('Ritaglio proposto|Volto non rilevato|Volto non trovato'),timeout=30000)
        page.locator('#pspi-clean').click()
        expect(page.locator('#pspi-photo-status')).to_have_text(re.compile('Sfondo AI rimosso|pulizia conservativa proposta|Rimozione non riuscita'),timeout=120000)
        expect(page.locator('#pspi-clean')).to_be_enabled(timeout=10000)
        result=page.locator('#pspi-photo-status').inner_text()
        mark('photo_editor_result',result)
        # A failed face gate may legitimately reject this portrait. Validate model initialization
        # independently; don't treat rejection as successful AI segmentation.
        assert page.evaluate("async()=>{const s=await PSLocalPhoto.segmenter();return !!s}")
        mark('offline_ai_model_initialized')
        if 'Sfondo AI rimosso' in result: mark('photo_editor_ai_success')
        # Manual editing must remain available even after a safe AI rejection.
        page.locator('.ps42-brushbar button').filter(has_text='Cancella sfondo').click()
        assert page.locator('.ps42-brushbar button.ps42-active').inner_text()=='Cancella sfondo'
        assert not external,external
        mark('manual_background_control_and_no_external_requests')
        browser.close()
    report['passed']=True
finally:
    report.setdefault('passed',False)
    (workspace/'windows-update-report.json').write_text(json.dumps(report,indent=2))
    server.shutdown()
    # Hosted test runner only: no user processes/data.
    if proc and proc.poll() is None:proc.kill()
    subprocess.run(['taskkill','/F','/IM','PatenteStudio.exe'],capture_output=True,check=False)
