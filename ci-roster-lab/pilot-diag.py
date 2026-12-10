"""Verify the existing, signed in-app office-only update on an isolated runner."""
import argparse, base64, contextlib, json, os, pathlib, subprocess, sys, tempfile, threading, urllib.request, urllib.error
from lab import OLD, NEW, NAME, FEED, Profile, api, health, opener, ready_port, require, sha, smb, wait

MANIFEST="98e09726a105395a101e3cf06d63a162b21d549d50667b03698d9d2ecd464cad"
REPO="Jorrob98/PROVA2026"
BRANCH="refs/heads/patente-windows-elenco-tablet-lab-20261210"

def publish(key,body,manifest,expected=200):
    req=urllib.request.Request("http://127.0.0.1:18885/api/update/publish?filename="+NAME,data=body,headers={
        "Authorization":"Bearer "+key,"Content-Type":"application/octet-stream","X-Patente-Signed-Manifest":base64.b64encode(manifest).decode()
    })
    try:
        with opener.open(req,timeout=120) as r:
            require(r.status==expected,"Unexpected success of publishing endpoint")
            return json.load(r)
    except urllib.error.HTTPError as e:
        require(e.code==expected,"Unexpected publishing status "+str(e.code))

def prepare(prof, archive):
    prof.start()
    wait("old Windows profile",lambda:health("0.9.13"))
    admin, capture=prof.keys()
    require(api("/api/config",admin,{"export_dir":str(archive)})["ok"],"Local fixture archive config failed")
    return admin,capture

def update_diagnostic(prof):
    # This fixture is isolated. Publish classifications only, never raw logs,
    # customer data, credentials, actual paths, process arguments or nonces.
    paths = [prof.exe,prof.root/"updates"/"PatenteStudio-aggiorna.exe"]
    def ident(x):
        if not x.exists(): return "missing"
        try:
            h=sha(x)
            return "old" if h==OLD else "new" if h==NEW else "other"
        except OSError: return "unreadable"
    state={"exe":ident(paths[0]),"stage":ident(paths[1]),"listener":ready_port(18885)}
    state["backup_count"]=len(list(prof.exe.parent.glob("PatenteStudio.exe.old-*")))
    state["failed_count"]=len(list(prof.exe.parent.glob("PatenteStudio.exe.failed-*")))
    try:
        h=api("/api/health",timeout=1)
        state["service_version"]=h.get("version") if h.get("version") in ["0.9.13","0.9.14"] else "other"
        state["desktop_ready"]=h.get("desktop_window_ready")
    except Exception: state["service_version"]="unavailable"
    log=prof.root/"diagnostica"/"avvio.log"
    tags={
      "apply_not_writable":("programma ancora in esecuzione",),
      "wrong_destination":("destinazione aggiornamento non autorizzata",),
      "confirmed":("avvio aggiornamento confermato",),
      "rollback":("versione precedente ripristinata","ripristino eseguito","riapertura non riuscita"),
      "readiness":("conferma aggiornamento","avvio non confermato","conferma avvio"),
      "desktop_not_found":("finestra non è stata trovata",),
      "startup_error":("errore avvio","panic avvio"),
      "startup_v14":("patente studio 0.9.14 - avvio",),
      "startup_v13":("patente studio 0.9.13 - avvio",)
    }
    try: content=log.read_text(encoding="utf-8",errors="replace").lower()
    except OSError: content=""
    state["log_tags"]={k:sum(content.count(t) for t in tags[k]) for k in tags}
    print("DIAGNOSTIC "+json.dumps(state,sort_keys=True),flush=True)

@contextlib.contextmanager
def trace_update(prof):
    script=pathlib.Path(__file__).with_name("window_trace.py")
    log=prof.root/"diagnostica"/"avvio.log"
    proc=subprocess.Popen([sys.executable,str(script),str(log)],stdout=subprocess.PIPE,text=True)
    ready=threading.Event()
    def drain():
        for line in proc.stdout:
            if line.startswith("TRACE "):
                ready.set()
                print(line.rstrip(),flush=True)
    worker=threading.Thread(target=drain,daemon=True)
    worker.start()
    try:
        require(ready.wait(8),"No first window observation")
        yield
    finally:
        if proc.poll() is None: proc.terminate()
        proc.wait(timeout=10)
        worker.join(timeout=3)
        proc.stdout.close()

def update(prof, keys, expected_folder):
    admin,_=keys
    offered=api("/api/update",admin)
    require(offered["available"] and offered["source"]=="server ufficio" and offered["version"]=="0.9.14","No exact private office-source update")
    require(pathlib.Path(offered["path"])==expected_folder,"Updater looked outside the office share")
    with trace_update(prof):
        response=api("/api/update/install",admin,{},timeout=150)
        require(isinstance(response.get("message"),str),"Update did not acknowledge start")
        print("PASS signed office candidate offered and install accepted",flush=True)
        try:
            wait("LAN update installed and application restarted",lambda:health("0.9.14") and sha(prof.exe)==NEW,135)
        except Exception:
            update_diagnostic(prof)
            raise
    require(prof.keys()==keys,"Credentials unexpectedly changed after installing")

def main(stable,new,manifest):
    require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")==BRANCH,"Isolated approved runner required")
    require(all(not ready_port(p) for p in (18714,18885,18886)),"Lab port occupied")
    require(sha(stable)==OLD and sha(new)==NEW and sha(manifest)==MANIFEST,"Exact fixture input mismatch")
    with tempfile.TemporaryDirectory(prefix="ps-roster-office-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        work=pathlib.Path(tmp)
        with smb(work/"agency","Agency") as agency, smb(work/"other","Other") as other:
            archive=agency/"RINNOVO PATENTE";archive.mkdir()
            other_archive=other/"RINNOVO PATENTE";other_archive.mkdir()
            expected=agency/"PATENTE_STUDIO_AGGIORNAMENTI"
            one,two,third=[Profile(work,n,stable) for n in ("office-one","office-two","unrelated")]
            active=one
            try:
                keys=prepare(one,archive)
                admin,capture=keys
                require(not api("/api/update",admin)["available"],"Unexpected initial update source")
                body=new.read_bytes();m=manifest.read_bytes()
                publish(capture,b"MZ unauthorized tablet probe",m,401)
                corrupt=bytearray(body);corrupt[-1]^=1
                publish(admin,bytes(corrupt),m,400)
                require(not expected.exists(),"Rejected upload changed folder")
                require(publish(admin,body,m)["ok"] and sha(expected/NAME)==NEW and (expected/"update.json").exists(),"Signed office publication failed")
                update(one,keys,expected)
                one.stop();active=two
                keys2=prepare(two,archive)
                require(keys2!=keys,"Profiles unexpectedly identical")
                update(two,keys2,expected)
                two.stop();active=third
                key3,_=prepare(third,other_archive)
                out=api("/api/update",key3)
                require(not out["available"] and sha(third.exe)==OLD,"Unrelated office update visible")
                require(not list(archive.glob("*.jpg")) and not list(other_archive.glob("*.jpg")),"Unexpected documents created")
                print("PASS in-app signed LAN publication, two Windows 0.9.13 profiles updated with restart, unrelated share unaffected, corrupt and tablet uploads denied",flush=True)
            finally:
                try: active.stop()
                except Exception: print("NOTE isolated cleanup reported a process error",flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ("old","new","manifest"): cli.add_argument("--"+key, type=pathlib.Path, required=True)
    p=cli.parse_args()
    main(p.old,p.new,p.manifest)
