"""LAN-only private candidate gate: signed update, actual model, recovery and rollback."""
import argparse, base64, json, os, pathlib, shutil, socket, subprocess, tempfile, time, urllib.request
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import lab
OLD13="75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"
OLD14="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="a6b9ef1f6e07a54c0a77c60a55383ed5a3ec1dcc482679d6ebd500281b8cdbdb"
NAME="PatenteStudio-Originale-LAN-0.9.15-Windows.exe"
lab.FEED="http://127.0.0.1:18714/update.json"  # intentionally unreachable

def actual_model(admin,capture,photo):
    blocked=[]
    data="data:image/jpeg;base64,"+base64.b64encode(photo.read_bytes()).decode()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True,args=["--disable-background-networking","--enable-unsafe-swiftshader"])
        try:
            page=browser.new_page(service_workers="block")
            def route(r):
                u=urlparse(r.request.url)
                if u.scheme in ("http","https") and u.netloc!="127.0.0.1:18885":
                    blocked.append(u.netloc);r.abort();return
                if u.path=="/qa-offline-model":
                    r.fulfill(status=200,content_type="text/html",body="<html><script src='/local-photo.js'></script><script src='/photo-offload.js'></script><body></body></html>");return
                r.continue_()
            page.route("**/*",route)
            page.goto("http://127.0.0.1:18885/qa-offline-model",timeout=20000)
            res=page.evaluate("""async ({data,admin,capture})=>{
              const img=new Image();img.src=data;await img.decode();
              const c=document.createElement('canvas');c.width=780;c.height=945;c.getContext('2d').drawImage(img,0,0);
              const original=c.toDataURL(),t=performance.now();
              const direct=await PSLocalPhoto.advanced(c,null,'standard');const first=performance.now()-t;
              await PSPhotoOffload.poll(admin);
              const timer=setInterval(()=>PSPhotoOffload.poll(admin),300);
              let remote;
              const start=performance.now();
              try{remote=await PSPhotoOffload.request(c,capture)}finally{clearInterval(timer)}
              return {engine:direct.engine,removed:direct.removed,unchanged:c.toDataURL()===original,firstMs:Math.round(first),offloadMs:Math.round(performance.now()-start),remote:remote?.engine,remoteWidth:remote?.canvas.width,remoteHeight:remote?.canvas.height,processedOnPC:remote?.processedOnPC};
            }""",{"data":data,"admin":admin,"capture":capture})
            lab.require(res["engine"]=="ai" and res["unchanged"] and res.get("remote")=="ai" and res.get("processedOnPC") and res.get("remoteWidth")==780 and res.get("remoteHeight")==945 and not blocked,"Real offline AI/offload not verified: "+str(res))
            print("PASS actual Edge offline model and capture-to-PC offload, original retained, zero external requests; single sample timing "+json.dumps({k:res[k] for k in ("firstMs","offloadMs")}),flush=True)
        finally:browser.close()


def persistent_queue(root):
    # Actual executable serves the tested scripts; only responses to fictitious
    # captures are intercepted. No real records are submitted or exposed.
    from playwright.sync_api import sync_playwright
    origin="http://127.0.0.1:18885"
    posts=[];accept=False
    names=['queuedCount','queuedBanner','queuedDetail','captureRetry','captureRecoveryStatus']
    html='<html><body>'+''.join('<div id="'+n+'"></div>' for n in names)+'</body></html>'
    with sync_playwright() as pw:
        def launch():
            context=pw.chromium.launch_persistent_context(str(root/"edge-vault-fixture"),channel="msedge",headless=True,service_workers="block",args=["--disable-background-networking"])
            def route(r):
                u=urlparse(r.request.url)
                if u.scheme in ("http","https") and u.netloc!="127.0.0.1:18885":r.abort();return
                if u.path=="/qa-capture-vault":
                    r.fulfill(status=200,content_type="text/html",body=html);return
                if u.path=="/api/jobs" and r.request.method=="POST":
                    data=r.request.post_data_json;posts.append(data["client_request_id"])
                    if accept:r.fulfill(status=201,json={"id":"synthetic","client_request_id":data["client_request_id"],"name":data["name"],"surname":data["surname"],"photo_filename":"FOTO TEST FITTIZIO.jpg","signature_filename":"FIRMA TEST FITTIZIO.jpg","photo_bytes":2000,"signature_bytes":1000})
                    else:r.fulfill(status=409,json={"error":"Conflitto identificativo acquisizione"})
                    return
                r.continue_()
            context.route("**/*",route)
            page=context.pages[0];page.goto(origin+"/qa-capture-vault",timeout=20000)
            for name in ("draft-vault.js","capture-vault.js","capture-receipt.js"):
                page.add_script_tag(url=origin+"/"+name)
            code=page.evaluate("async()=>{const r=await fetch('/app.js');if(!r.ok)throw Error('Missing app');return r.text()}")
            queue=code[code.index('  function pendingBanner()'):code.index('  function handlers()')]
            harness="""let state={role:'capture',token:'synthetic-local-token',pending:[],queueReady:true,queueBlocked:false,queuePaused:false,submitting:false,syncInProgress:false,page:0,lastQueueError:''};
const el=id=>document.getElementById(id),show=(id,v)=>{el(id).hidden=!v},toast=()=>{},friendlyError=e=>e.message,loadJobs=()=>{},setPage=i=>state.page=i;
async function api(path,options){const res=await fetch(path,{...options,headers:{'Content-Type':'application/json','Authorization':'Bearer '+state.token}});if(!res.ok){const e=Error((await res.json()).error);e.status=res.status;throw e;}return res;}
"""+queue+"""
window.openQueue=async()=>{state.queueVault=await PSCaptureVault.create();const restored=await state.queueVault.restore(state.token);state.pending=restored.pending;state.queuePaused=restored.paused;pendingBanner();};
window.addFixture=async()=>{state.pending=await state.queueVault.add(state.token,{client_request_id:'ab'.repeat(16),name:'TEST',surname:'FITTIZIO',photo:'data:image/jpeg;base64,photo',signature:'data:image/jpeg;base64,sign',icao_confirmed:true});pendingBanner();};
window.retry=force=>syncPending(force);
window.statusQueue=()=>({ids:state.pending.map(x=>x.client_request_id),paused:state.queuePaused});"""
            page.add_script_tag(content=harness)
            page.evaluate("openQueue()");return context,page
        context,page=launch()
        try:
            page.evaluate("addFixture()");page.evaluate("retry(false)")
            lab.require(page.evaluate("statusQueue()")=={"ids":["ab"*16],"paused":True} and len(posts)==1,"Review state missing")
        finally:context.close()
        context,page=launch()
        try:
            lab.require(page.evaluate("statusQueue()")=={"ids":["ab"*16],"paused":True},"Review lost across Edge restart")
            page.evaluate("retry(false)");lab.require(len(posts)==1,"Unexpected automatic retry")
            accept=True;page.evaluate("retry(true)")
            lab.require(page.evaluate("statusQueue()")=={"ids":[],"paused":False} and posts==["ab"*16,"ab"*16],"Invalid retry or acknowledgement")
        finally:context.close()
        context,page=launch()
        try:lab.require(page.evaluate("statusQueue()")=={"ids":[],"paused":False},"Cleared queue reappeared")
        finally:context.close()
    print("PASS exact running Windows executable served Edge IndexedDB/WebCrypto persistent queue, hard-conflict pause survived restart, manual same-ID retry, valid ACK and clean reopen",flush=True)

def run(args):
    lab.require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true","Isolated Windows runner required")
    lab.require(lab.sha(args.old)==OLD14 and lab.sha(args.new)==NEW,"Wrong candidate or baseline")
    lab.require(not any(lab.ready_port(p) for p in (18714,18885,18886)),"Ports occupied")
    raw=args.manifest.read_bytes()
    with tempfile.TemporaryDirectory(prefix="ps-0915-lan-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp)
        stable=root/"stable13.exe"
        subprocess.run(["curl.exe","--fail","--location","--silent","--show-error","--output",str(stable),"https://raw.githubusercontent.com/Jorrob98/PROVA2026/ca49f02e6b23eebbbff970bf081854beec2f2c83/patente-studio-maintenance-0913-ci/verified/PatenteStudio-Originale-LAN-0.9.13-Windows.exe"],check=True,timeout=90)
        lab.require(lab.sha(stable)==OLD13,"Wrong stable 0.9.13")
        with lab.smb(root/"documents","PrivateLAN") as unc:
            archive=unc/"RINNOVO PATENTE";archive.mkdir()
            marker=archive/"synthetic-integrity.txt";marker.write_bytes(b"synthetic only")
            digest=lab.sha(marker)
            feed=unc/"PATENTE_STUDIO_AGGIORNAMENTI"
            for idx,(base,version,oldhash) in enumerate(((stable,"0.9.13",OLD13),(args.old,"0.9.14",OLD14))):
                p=lab.Profile(root,"upgrade"+str(idx),base)
                try:
                    p.start();lab.wait("stable starts",lambda:lab.health(version))
                    admin,capture=p.keys()
                    lab.require(lab.api("/api/config",admin,{"export_dir":str(archive)})["ok"],"Archive setup failed")
                    if idx==0:
                        lab.require(not lab.api("/api/update",admin)["available"],"Unexpected initial update")
                        req=urllib.request.Request("http://127.0.0.1:18885/api/update/publish?filename="+NAME,data=args.new.read_bytes(),headers={"Authorization":"Bearer "+admin,"Content-Type":"application/octet-stream","X-Patente-Signed-Manifest":base64.b64encode(raw).decode()})
                        with lab.opener.open(req,timeout=120) as response:
                            lab.require(json.load(response)["ok"],"Local publication rejected")
                        lab.require(lab.sha(feed/NAME)==NEW,"Published candidate hash mismatch")
                    offer=lab.api("/api/update",admin)
                    lab.require(offer["available"] and offer["version"]=="0.9.15","Exact LAN update not offered")
                    lab.api("/api/update/install",admin,{},timeout=150)
                    lab.wait("LAN update installed and restarted",lambda:lab.health("0.9.15") and lab.sha(p.exe)==NEW,125)
                    lab.require(p.keys()==(admin,capture) and lab.sha(marker)==digest,"Archive or credentials changed")
                    lab.wait("exact old executable retained",lambda:any(lab.sha(x)==oldhash for x in p.exe.parent.glob(p.exe.name+".old-*")),20)
                    print("PASS signed SMB LAN publication/offer and in-app "+version+" to 0.9.15, restart, exact previous executable and data preserved",flush=True)
                    if idx==0:
                        persistent_queue(root)
                        actual_model(admin,capture,args.photo)
                finally:p.stop()
            # Deliberately fail the real new executable's startup and verify
            # rollback, not simply the presence of a backup.
            p=lab.Profile(root,"rollback",args.old);proc=None
            try:
                p.start();lab.wait("old starts",lambda:lab.health("0.9.14"))
                keys=p.keys()
                lab.require(lab.api("/api/config",keys[0],{"export_dir":str(archive)})["ok"],"Rollback archive setup failed")
                p.stop()
                logfile=p.root/"diagnostica"/"avvio.log"
                blocker=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
                blocker.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                try:
                    blocker.bind(("127.0.0.1",18885));blocker.listen()
                    env=dict(os.environ,LOCALAPPDATA=str(p.local),USERPROFILE=str(p.user),PATENTE_STUDIO_UPDATE_FEED=lab.FEED)
                    env.pop("PATENTE_UPDATE_READY_NONCE",None)
                    proc=subprocess.Popen([str(args.new.resolve()),"--apply-update",str(p.exe),"0"],cwd=p.home,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    lab.wait("new executable reaches deliberate startup error",lambda:lab.sha(p.exe)==NEW and "ERRORE AVVIO" in logfile.read_text(encoding="utf-8",errors="replace"),65)
                finally:blocker.close()
                lab.require(proc.wait(timeout=100)==0,"Updater failed to exit")
                lab.wait("previous exact binary reopened",lambda:lab.sha(p.exe)==OLD14 and lab.health("0.9.14"),100)
                lab.require(any(lab.sha(x)==NEW for x in p.exe.parent.glob("PatenteStudio.exe.failed-*")),"Candidate quarantine missing")
                lab.require(p.keys()==keys and lab.sha(marker)==digest,"Rollback changed archive or keys")
                print("PASS actual Windows failed-start rollback to 0.9.14, candidate quarantined and synthetic archive preserved",flush=True)
            finally:
                p.stop()
                if proc is not None and proc.poll() is None:proc.kill();proc.wait()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("old","new","manifest","photo"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    run(p.parse_args())
