"""Measure exact 0.9.15 capture writes to real Windows loopback SMB; no production data."""
import argparse, base64, io, json, os, pathlib, statistics, tempfile, time, uuid
from PIL import Image, ImageDraw
import psutil
import lab
OLD14="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="4ce3492a90d556092fa1b722f29322e67450ff423b7438b0b961a8580add2deb"
def p95(values):
    return round(sorted(values)[max(0,(95*len(values)+99)//100-1)],2)
def jpeg(im):
    b=io.BytesIO();im.save(b,format="JPEG",quality=90)
    return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
def process(path):
    for p in psutil.process_iter(["exe"]):
        try:
            if p.info["exe"] and os.path.normcase(p.info["exe"])==os.path.normcase(str(path)):return p
        except (psutil.Error,OSError):pass
    return None
def run(args):
    lab.require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true","isolated Windows only")
    lab.require(lab.sha(args.old)==OLD14 and lab.sha(args.stable)=="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100" and lab.sha(args.new)==NEW,"wrong binaries")
    lab.require(not any(lab.ready_port(p) for p in (18714,18885,18886)),"occupied ports")
    lab.FEED="http://127.0.0.1:18714/update.json"
    photo=Image.new("RGB",(260,315),(245,245,245))
    ImageDraw.Draw(photo).ellipse((50,25,210,270),fill=(160,120,100))
    sign=Image.new("RGB",(236,47),"white")
    ImageDraw.Draw(sign).line([(12,28),(45,7),(73,34),(110,8),(165,30),(215,11)],fill="black",width=3)
    a,b=jpeg(photo),jpeg(sign)
    with tempfile.TemporaryDirectory(prefix="ps-0915-bench-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp)
        for label,exe,ver in (("signed-baseline",args.stable,"0.9.15"),("candidate",args.new,"0.9.16")):
            with lab.smb(root/label,label) as unc:
                profile=lab.Profile(root,label+"profile",exe)
                try:
                    profile.start();lab.wait("start exact version",lambda:lab.health(ver))
                    admin,capture=profile.keys();lab.enable(admin,unc)
                    proc=lab.wait("exact process",lambda:process(profile.exe))
                    lat=[];retries=[];hashes=[];records=[];rss=[]
                    cpu0=proc.cpu_times();start=time.perf_counter()
                    for i in range(40):
                        body=dict(name="TEST",surname="BENCH",client_request_id=uuid.uuid4().hex,photo=a,signature=b,icao_confirmed=True)
                        t=time.perf_counter();job=lab.api("/api/jobs",capture,body,expected=201,timeout=30);lat.append((time.perf_counter()-t)*1000)
                        p=unc/job["photo_filename"];s=unc/job["signature_filename"]
                        lab.require(0<p.stat().st_size<=35000 and 0<s.stat().st_size<=20000,"JPEG size")
                        with Image.open(p) as im:lab.require(im.size==(260,315) and im.format=="JPEG","JPEG geometry")
                        hashes.append((lab.sha(p),lab.sha(s)));records.append((body,job,p,s));rss.append(proc.memory_info().rss)
                    elapsed=time.perf_counter()-start;cpu1=proc.cpu_times()
                    for i in (0,9,19,29,39):
                        body,job,p,s=records[i]
                        t=time.perf_counter();r=lab.api("/api/jobs",capture,body,expected=201,timeout=30);retries.append((time.perf_counter()-t)*1000)
                        lab.require(r["id"]==job["id"] and (lab.sha(p),lab.sha(s))==hashes[i],"retry modified saved images")
                    lab.require(len({j["photo_filename"] for _,j,_,_ in records})==40,"homonym collision")
                    profile.stop();profile.start();lab.wait("restart",lambda:lab.health(ver))
                    admin2,capture2=profile.keys();lab.require((admin2,capture2)==(admin,capture),"changed keys")
                    for i,(body,job,p,s) in enumerate(records):lab.require((lab.sha(p),lab.sha(s))==hashes[i],"archive changed on restart")
                    summary=dict(build=label,version=ver,writes=len(lat),median_ms=round(statistics.median(lat),2),p95_ms=p95(lat),max_ms=round(max(lat),2),retry_median_ms=round(statistics.median(retries),2),sampled_max_rss_mib=round(max(rss)/1048576,2),backend_cpu_seconds=round((cpu1.user+cpu1.system)-(cpu0.user+cpu0.system),3),wall_seconds=round(elapsed,3))
                    print("SMB BENCHMARK "+json.dumps(summary),flush=True)
                finally:profile.stop()
        print("PASS 80 real Windows SMB photo/signature saves, 10 identical retries, homonyms and restart integrity; loopback lab only",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("old","stable","new","manifest","photo"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    run(p.parse_args())
