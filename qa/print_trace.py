import json, pathlib, hashlib, base64, urllib.request, http.server, threading, functools, shutil
from playwright.sync_api import sync_playwright
m=json.load(open("candidate.json")); root=pathlib.Path("clone"); root.mkdir()
targets=["site/guide/"+name+"/index.html" for name in ["backup","download","password-guide"]]
for r in m["files"]:
    if r["path"] not in targets and not r["path"].startswith("site/assets/"): continue
    path=r["path"]; rel=path[5:]
    if "data" in r:b=base64.b64decode(r["data"],validate=True)
    else:
        with urllib.request.urlopen("https://webinsolito.vercel.app/"+rel,timeout=20) as response:b=response.read()
    assert hashlib.sha1(b).hexdigest()==r["sha1"],path
    out=root/rel;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(b)
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        for h in m["siteConfig"]["headers"][0]["headers"]:self.send_header(h["key"],h["value"])
        super().end_headers()
    def log_message(self,*a):pass
s=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(H,directory=str(root)))
threading.Thread(target=s.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{s.server_port}/"
results=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"),headless=True,args=["--no-sandbox"])
    for target in targets:
        p=browser.new_page()
        p.add_init_script("""window.__prints=[];window.print=function(){window.__prints.push({t:performance.now(),stack:new Error().stack});};window.__events=[];document.addEventListener('click',e=>{if(e.target.closest('[data-print]'))window.__events.push({t:performance.now(),trusted:e.isTrusted,detail:e.detail})},true);""")
        p.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base) else r.abort())
        p.goto(base+target[5:-10]);b=p.locator("[data-print]")
        assert b.count()==1
        cd=p.context.new_cdp_session(p)
        listeners=cd.send("Runtime.evaluate",{"expression":"getEventListeners(document.querySelector('[data-print]')).click?.map(x=>({type:x.type,useCapture:x.useCapture,handler:String(x.listener)}))","includeCommandLineAPI":True,"returnByValue":True})["result"].get("value")
        b.click();p.wait_for_timeout(650)
        mouse=p.evaluate("({prints:window.__prints,events:window.__events})")
        p.evaluate("window.__prints=[];window.__events=[]")
        b.focus();b.press("Enter");p.wait_for_timeout(650)
        keyboard=p.evaluate("({prints:window.__prints,events:window.__events})")
        results.append({"page":target,"listeners":listeners,"mouse":mouse,"keyboard":keyboard})
        p.close()
    browser.close()
print("WI_PRINT_TRACE "+json.dumps(results,separators=(",",":")),flush=True)
assert all(len(r["mouse"]["prints"])==1 and len(r["keyboard"]["prints"])==1 for r in results)
