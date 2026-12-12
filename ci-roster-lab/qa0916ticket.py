"""LAN-only private candidate gate: signed update, actual model, recovery and rollback."""
import argparse, base64, json, os, pathlib, shutil, socket, subprocess, tempfile, time, urllib.request
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import lab
OLD13="75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"
OLD14="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="a99d49124f95135c596b59b81baff078e8ed97f1ec80e11dbf452a885290cf3e"
NAME="PatenteStudio-Originale-LAN-0.9.16-Windows.exe"
lab.FEED="http://127.0.0.1:18714/update.json"  # intentionally unreachable

def actual_model(admin,capture,photo):
    blocked=[];http=[];failed=[]
    data="data:image/jpeg;base64,"+base64.b64encode(photo.read_bytes()).decode()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True,args=["--disable-background-networking","--enable-unsafe-swiftshader"])
        try:
            page=browser.new_page(service_workers="block")
            def route(r):
                u=urlparse(r.request.url)
                if u.scheme in ("http","https") and u.netloc!="127.0.0.1:18885":blocked.append(u.netloc);r.abort();return
                if u.path=="/qa-offline-model":
                    r.fulfill(status=200,content_type="text/html",body="<html><script src='/photo-offload.js'></script><body></body></html>");return
                r.continue_()
            page.route("**/*",route)
            page.on("response",lambda r:http.append(r.status) if urlparse(r.url).path=="/api/photo/offload" and r.request.method=="POST" else None)
            page.on("requestfailed",lambda r:failed.append({"path":urlparse(r.url).path,"failure":r.failure}) if urlparse(r.url).path.startswith("/api/photo") else None)
            page.goto("http://127.0.0.1:18885/qa-offline-model",timeout=20000)
            res=page.evaluate("""async ({data,admin,capture})=>{
              const img=new Image();img.src=data;await img.decode();
              const c=document.createElement('canvas');c.width=780;c.height=945;c.getContext('2d').drawImage(img,0,0);
              const original=c.toDataURL(),body=await new Promise(r=>c.toBlob(r,'image/png'));
              const stat=async()=>{const r=await fetch('/api/photo-worker/status',{headers:{Authorization:'Bearer '+admin}});if(!r.ok)throw Error('missing worker status');return r.json()};
              const ready=async()=>{for(let i=0;i<80;i++){const s=await stat();if(s.available)return s;await new Promise(r=>setTimeout(r,150))}throw Error('actual desktop worker never ready')};
              const before=await ready(),t=performance.now();
              const results=await Promise.all(Array.from({length:4},async(_,i)=>{
                const start=performance.now(),messages=[];
                try{
                  const r=await PSPhotoOffload.request(c,capture,m=>messages.push(m));
                  const row={i,ms:Math.round(performance.now()-start),messages,processedOnPC:r?.processedOnPC===true};
                  if(r){row.engine=r.engine;row.width=r.canvas.width;row.height=r.canvas.height;r.canvas.width=0;r.canvas.height=0;}
                  return row;
                }catch(e){return {i,error:e.name,ms:Math.round(performance.now()-start)};}
              }));
              const mid=await stat(),totalMs=Math.round(performance.now()-t);
              await ready();
              const start=performance.now(),next=await PSPhotoOffload.request(c,capture),nextMs=Math.round(performance.now()-start);
              const after=await stat();
              return {before,mid,after,results,totalMs,nextMs,next:next?.engine,processedOnPC:next?.processedOnPC,unchanged:c.toDataURL()===original};
            }""",{"data":data,"admin":admin,"capture":capture})
            print("AI MULTITABLET "+json.dumps({"result":res,"postStatuses":http,"external":len(blocked),"failedRequests":failed}),flush=True)
            wins=[x for x in res["results"] if x.get("processedOnPC")]
            rejects=[x for x in res["results"] if not x.get("processedOnPC") and not x.get("error")]
            lab.require(len(wins)==1 and len(rejects)==3,"Expected exactly one accepted and three bounded fallbacks")
            lab.require(wins[0]["engine"]=="ai" and wins[0]["width"]==780 and wins[0]["height"]==945,"Invalid model output")
            lab.require(res["next"]=="ai" and res["processedOnPC"] and res["unchanged"] and not blocked,"Next request failed or original changed")
            lab.require(res["after"]["completed"]-res["before"]["completed"]==2 and 0<=res["after"]["busy_rejected"]-res["before"]["busy_rejected"]<=3,"Missing worker accounting")
            lab.require(not failed and http==[200,200],"Rejected or interrupted image upload; reservation did not prevent contention")
            print("PASS actual desktop AI worker, four concurrent application clients isolated, subsequent offload works, original unchanged",flush=True)
        finally:browser.close()

def ai_gate(args):
    with tempfile.TemporaryDirectory(prefix="ps-worker-standalone-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp);p=lab.Profile(root,"worker",args.new)
        try:
            p.start();lab.wait("candidate ready",lambda:lab.health("0.9.16"))
            admin,capture=p.keys()
            actual_model(admin,capture,args.photo)
        finally:
            if lab.ready_port(18885):p.stop()

def update_gate(args):
    lab.require(lab.sha(args.stable)=="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100","wrong 0.9.15 baseline")
    lab.require(lab.sha(args.new)==NEW,"wrong candidate")
    raw=args.manifest.read_bytes()
    with tempfile.TemporaryDirectory(prefix="ps-0916-lan-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp)
        with lab.smb(root/"documents","PrivateLAN16") as unc:
            archive=unc/"RINNOVO PATENTE";archive.mkdir()
            marker=archive/"synthetic-integrity.txt";marker.write_bytes(b"synthetic only")
            digest=lab.sha(marker)
            feed=unc/"PATENTE_STUDIO_AGGIORNAMENTI"
            p=lab.Profile(root,"upgrade",args.stable)
            try:
                p.start();lab.wait("baseline starts",lambda:lab.health("0.9.15"))
                admin,capture=p.keys()
                lab.require(lab.api("/api/config",admin,{"export_dir":str(archive)})["ok"],"Archive setup failed")
                req=urllib.request.Request("http://127.0.0.1:18885/api/update/publish?filename="+NAME,data=args.new.read_bytes(),headers={"Authorization":"Bearer "+admin,"Content-Type":"application/octet-stream","X-Patente-Signed-Manifest":base64.b64encode(raw).decode()})
                with lab.opener.open(req,timeout=120) as response:
                    lab.require(json.load(response)["ok"],"Local publication rejected")
                lab.require(lab.sha(feed/NAME)==NEW,"Published candidate hash mismatch")
                offer=lab.api("/api/update",admin)
                lab.require(offer["available"] and offer["version"]=="0.9.16","Exact LAN update not offered")
                lab.api("/api/update/install",admin,{},timeout=150)
                lab.wait("LAN update installed and restarted",lambda:lab.health("0.9.16") and lab.sha(p.exe)==NEW,125)
                lab.require(p.keys()==(admin,capture) and lab.sha(marker)==digest,"Archive or credentials changed")
                lab.wait("exact old executable retained",lambda:any(lab.sha(x)=="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100" for x in p.exe.parent.glob(p.exe.name+".old-*")),20)
                print("PASS signed LAN 0.9.15 to 0.9.16 in-app upgrade, restart, exact previous executable and data preserved",flush=True)
            finally:p.stop()
            p=lab.Profile(root,"rollback",args.stable);proc=None
            try:
                p.start();lab.wait("old starts",lambda:lab.health("0.9.15"))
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
                lab.wait("previous exact binary reopened",lambda:lab.sha(p.exe)=="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100" and lab.health("0.9.15"),100)
                lab.require(any(lab.sha(x)==NEW for x in p.exe.parent.glob("PatenteStudio.exe.failed-*")),"Candidate quarantine missing")
                lab.require(p.keys()==keys and lab.sha(marker)==digest,"Rollback changed archive or keys")
                print("PASS actual Windows failed-start rollback to 0.9.15, candidate quarantined and synthetic archive preserved",flush=True)
            finally:
                p.stop()
                if proc is not None and proc.poll() is None:proc.kill();proc.wait()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("old","stable","new","manifest","photo"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    args=p.parse_args()
    errors=[]
    for label,check in (("AI",ai_gate),("update and rollback",update_gate)):
        try:check(args)
        except Exception as e:
            errors.append(label);print("FAIL "+label+": "+str(e),flush=True)
    if errors:raise RuntimeError("Failed gates: "+", ".join(errors))
    print("PASS all independent gates",flush=True)
