"""LAN-only private candidate gate: signed update, actual model, recovery and rollback."""
import argparse, base64, json, os, pathlib, shutil, socket, subprocess, tempfile, time, urllib.request
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import lab
OLD13="75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"
OLD14="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100"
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
                    if idx==0:actual_model(admin,capture,args.photo)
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
