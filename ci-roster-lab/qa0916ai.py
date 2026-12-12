"""LAN-only private candidate gate: signed update, actual model, recovery and rollback."""
import argparse, base64, json, os, pathlib, shutil, socket, subprocess, tempfile, time, urllib.request
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import lab
OLD13="75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"
OLD14="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="4ce3492a90d556092fa1b722f29322e67450ff423b7438b0b961a8580add2deb"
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

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("old","new","manifest","photo"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    args=p.parse_args()
    lab.require(lab.sha(args.new)==NEW,"wrong candidate")
    ai_gate(args)
