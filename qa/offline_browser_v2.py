import os, json, pathlib, hashlib, base64, urllib.request, concurrent.futures, http.server, threading, functools, time, io, statistics, math, shutil, zipfile
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

manifest=json.load(open("candidate.json",encoding="utf-8"))
root=pathlib.Path("verified-clone"); root.mkdir()
hosts={"site":"https://webinsolito.vercel.app/","download":"https://webinsolito-download.vercel.app/"}
def retrieve(r):
    site,rel=r["path"].split("/",1)
    if rel=="vercel.json": return None
    if "data" in r: data=base64.b64decode(r["data"],validate=True)
    else:
        route=rel[:-10] if rel.endswith("index.html") else rel
        with urllib.request.urlopen(urllib.request.Request(hosts[site]+route,headers={"User-Agent":"WebInsolito-QA/1.0","Accept-Encoding":"identity"}),timeout=30) as resp:
            if resp.status!=200: raise RuntimeError("HTTP "+str(resp.status)+" "+r["path"])
            data=resp.read()
    if hashlib.sha1(data).hexdigest()!=r["sha1"]: raise RuntimeError("Source mismatch "+r["path"])
    path=root/r["path"]; path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    return r["path"]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    fetched=[x for x in pool.map(retrieve,manifest["files"]) if x]
# ZIP roundtrip: render only the extracted exact snapshot, not remote pages.
archive=pathlib.Path("qa-render.zip")
with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for name in fetched:z.write(root/name,name)
    z.writestr("MANIFEST.json",json.dumps([r for r in manifest["files"] if r["path"] in fetched]))
extracted=pathlib.Path("offline-render")
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    z.extractall(extracted)
assert all(hashlib.sha1((extracted/r["path"]).read_bytes()).hexdigest()==r["sha1"] for r in manifest["files"] if r["path"] in fetched)
print("WI_SOURCE_VERIFIED",len(fetched),"files; archive roundtrip OK",flush=True)
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,directory,headers,**kwargs): self.extra=headers;super().__init__(*args,directory=directory,**kwargs)
    def end_headers(self):
        for h in self.extra:self.send_header(h["key"],h["value"])
        super().end_headers()
    def log_message(self,*a):pass
servers={}
for s in hosts:
    headers=manifest[s+"Config"]["headers"][0]["headers"]
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(extracted/s),headers=headers))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    servers[s]=f"http://127.0.0.1:{server.server_port}/"
pages=[r["path"] for r in manifest["files"] if r["path"].endswith(".html")]
sizes=[320,390,768,1024,1440,1920]
issues=[]; measurements=[]; thumbs={"mobile":[],"desktop":[]}
def path_url(p):
    s,rel=p.split("/",1)
    return servers[s]+(rel[:-10] if rel.endswith("index.html") else rel)
def percentile(values,p):
    return round(sorted(values)[max(0,math.ceil(p*len(values))-1)],2) if values else None
init="""window.__wiPerf={lcp:0,cls:0};try{new PerformanceObserver(l=>{for(const e of l.getEntries())window.__wiPerf.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true})}catch{};try{new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__wiPerf.cls+=e.value}).observe({type:'layout-shift',buffered:true})}catch{}"""
with sync_playwright() as pw:
    chrome=shutil.which("google-chrome") or shutil.which("chromium")
    assert chrome,"Chrome missing on runner"
    browser=pw.chromium.launch(executable_path=chrome,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
    for theme in ["light","dark"]:
        context=browser.new_context(color_scheme=theme,viewport={"width":1440,"height":900},device_scale_factor=1)
        context.add_init_script(init)
        context.add_init_script("try{localStorage.setItem('wi-theme-v3','"+theme+"');localStorage.setItem('wi-download-theme','"+theme+"')}catch{}")
        # No network access beyond the local clone during rendering.
        context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(tuple(servers.values())) or route.request.url.startswith(("blob:","data:")) else route.abort())
        page=context.new_page()
        browser_errors=[]; page.on("pageerror",lambda e:browser_errors.append(str(e)))
        page.on("response",lambda r:browser_errors.append("HTTP "+str(r.status)+" "+r.url) if r.status>=400 and r.url.startswith(tuple(servers.values())) else None)
        page.on("console",lambda msg:browser_errors.append(msg.text) if msg.type=="error" and ("Content Security Policy" in msg.text or "Refused to execute" in msg.text) else None)
        for width in sizes:
            page.set_viewport_size({"width":width,"height":900 if width>=768 else 844})
            for name in pages:
                browser_errors.clear()
                response=page.goto(path_url(name),wait_until="load",timeout=12000)
                assert response and response.status==200, name
                page.evaluate("document.fonts.ready")
                page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                result=page.evaluate("""() => {let d=document.documentElement,n=performance.getEntriesByType('navigation')[0],r=performance.getEntriesByType('resource');let visible=e=>e.getClientRects().length>0&&!e.closest('[hidden]');let fieldErrors=[...document.querySelectorAll('input,textarea,select')].filter(e=>visible(e)&&!['hidden','submit','button','reset','image'].includes(e.type)&&!e.labels?.length&&!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby')).map(e=>e.id||e.type);let missingAlt=[...document.images].filter(e=>!e.hasAttribute('alt')||!e.complete||e.naturalWidth===0).length;let badIds=[...document.querySelectorAll('[id]')].map(e=>e.id);return {width:d.scrollWidth,viewport:d.clientWidth,title:document.title,h1:document.querySelectorAll('h1').length,main:document.querySelectorAll('main').length,theme:d.dataset.theme,fields:fieldErrors,missingAlt,duplicateIds:badIds.length-new Set(badIds).size,load:n.loadEventEnd,dom:n.domContentLoadedEventEnd,lcp:window.__wiPerf?.lcp||0,cls:window.__wiPerf?.cls||0,resources:r.length,font:document.fonts.check('400 15px "WebInsolito Inter"')}}""")
                reason=[]
                if result["width"]>result["viewport"]+2:reason.append("overflow "+str(result["width"]-result["viewport"]))
                if result["h1"]!=1 or result["main"]!=1 or not result["title"]:reason.append("document structure")
                if result["fields"]:reason.append("unlabelled "+str(result["fields"]))
                if result["missingAlt"]:reason.append("image "+str(result["missingAlt"]))
                if result["duplicateIds"]:reason.append("duplicate ids")
                if result["theme"]!=theme:reason.append("theme "+str(result["theme"]))
                if browser_errors:reason+=browser_errors[:3]
                if reason:issues.append({"page":name,"width":width,"theme":theme,"errors":reason})
                measurements.append({"page":name,"width":width,"theme":theme,**{k:result[k] for k in ["load","dom","lcp","cls","resources"]}})
                if theme=="light" and width in [390,1440]:
                    img=Image.open(io.BytesIO(page.screenshot(type="jpeg",quality=50,timeout=5000)))
                    group="mobile" if width==390 else "desktop"
                    img.thumbnail((160,235) if group=="mobile" else (250,155))
                    thumbs[group].append((name,img.copy()))
            print("WI_PROGRESS",theme,width,len(measurements),"issues",len(issues),flush=True)
        context.close()
    # Actual print-button event with the CSP enforced; intercept window.print, never open a native dialog.
    p=browser.new_page()
    p.route("**/*",lambda r:r.continue_() if r.request.url.startswith(tuple(servers.values())) else r.abort())
    print_tests=[]
    for name in pages:
        if name.startswith("site/guide/") and name.count("/")>=3 and not name.endswith("/scheda/index.html"):
            p.goto(path_url(name)); buttons=p.locator("[data-print]")
            if buttons.count():
                p.evaluate("window.__printed=0;window.print=()=>window.__printed++")
                buttons.first.click()
                print_tests.append([name,p.evaluate("window.__printed")])
    tool_tests=[]
    for lang,prefix in [("it","strumenti"),("en","en/tools")]:
        p.goto(servers["site"]+prefix+"/text/"); p.locator("#txt").fill("one two\nthree"); result=p.locator("#result").inner_text();tool_tests.append([lang+" text",("Parole: 3" in result or "Words: 3" in result)])
        p.goto(servers["site"]+prefix+"/password/");p.locator("#len").fill("24");p.locator("#run").click();tool_tests.append([lang+" password",len(p.locator("#result").inner_text().strip())==24])
        p.goto(servers["site"]+prefix+"/hash/");p.locator("#file").set_input_files({"name":"abc.txt","mimeType":"text/plain","buffer":b"abc"});p.locator("#run").click();p.wait_for_function("document.querySelector('#result').textContent.includes('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')");tool_tests.append([lang+" hash",True])
        p.goto(servers["site"]+prefix+"/image/");tool_tests.append([lang+" image",p.locator("#format option").count()==3 and p.locator("#run").is_enabled()])
    if not all(x[1] for x in tool_tests): issues.append({"tools":tool_tests})
    print("WI_TOOL_TESTS "+json.dumps(tool_tests),flush=True)
    browser.close()
    if any(n!=1 for _,n in print_tests):issues.append({"print":print_tests})
# Check the actual release via the anonymous public API, not an authenticated view.
api="https://api.github.com/repos/Jorrob98/PROVA2026/releases/tags/webinsolito-patente-studio-0913-1020"
with urllib.request.urlopen(urllib.request.Request(api,headers={"User-Agent":"WebInsolito-QA/1.0","Accept":"application/vnd.github+json"}),timeout=20) as r: release=json.load(r)
assert release["draft"] is False
expected={"PatenteStudio-Originale-LAN-0.9.13-Windows.exe":(43848704,"75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"),"PatenteStudio-Tablet-1.0.20.apk":(1883350,"b60682b8eaec8f332d9a0460fcc6f4b967ae9df69c47735f45eb85985beea736")}
assets=[]
for a in release["assets"]:
    if a["name"] not in expected:continue
    size,hash=expected[a["name"]]
    assert a["size"]==size and a["digest"]=="sha256:"+hash and a["state"]=="uploaded"
    assets.append({"name":a["name"],"id":a["id"],"download_count":a["download_count"],"size":a["size"],"digest":a["digest"],"url":a["browser_download_url"]})
assert len(assets)==2
summary={"worst_cls":sorted(measurements,key=lambda x:x["cls"],reverse=True)[:8],"pages":len(pages),"resolutions":sizes,"themes":2,"renders":len(measurements),"verified_files":len(fetched),"issues":issues,"print":print_tests,"load_median_ms":round(statistics.median([r["load"] for r in measurements]),2),"load_p95_ms":percentile([r["load"] for r in measurements],.95),"lcp_median_ms":round(statistics.median([r["lcp"] for r in measurements if r["lcp"]>0]),2) if any(r["lcp"]>0 for r in measurements) else None,"lcp_samples":sum(r["lcp"]>0 for r in measurements),"cls_max":max(r["cls"] for r in measurements),"release_assets":assets}
print("WI_RESULT "+json.dumps(summary,ensure_ascii=True,separators=(",",":")),flush=True)
# Visual evidence: contact sheets for every page at desktop and mobile, no artifact service.
for group,items in thumbs.items():
    columns=5 if group=="mobile" else 4
    cell=(180,260) if group=="mobile" else (270,180)
    for batch_start in range(0,len(items),20):
        batch=items[batch_start:batch_start+20];rows=math.ceil(len(batch)/columns)
        canvas=Image.new("RGB",(columns*cell[0],rows*cell[1]),"#eceff5"); draw=ImageDraw.Draw(canvas)
        for i,(name,im) in enumerate(batch):
            x=(i%columns)*cell[0];y=(i//columns)*cell[1];canvas.paste(im,(x+(cell[0]-im.width)//2,y+4))
            label=name.replace("/index.html","/").replace("site/","",1)
            draw.text((x+4,y+cell[1]-18),label[:38],fill="#172137")
        buf=io.BytesIO();canvas.save(buf,format="JPEG",quality=55);data=base64.b64encode(buf.getvalue()).decode()
        for i in range(0,len(data),8000): print(f"WI_SCREEN {group}-{batch_start} {i//8000} {data[i:i+8000]}",flush=True)
if issues:raise SystemExit(1)
