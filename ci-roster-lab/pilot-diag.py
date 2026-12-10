"""Verify the existing, signed in-app office-only update on an isolated runner."""
import argparse, base64, contextlib, json, os, pathlib, subprocess, sys, tempfile, threading, urllib.request, urllib.error, uuid
from lab import OLD, NEW, NAME, FEED, Profile, api, health, opener, ready_port, require, sha, smb, wait, enable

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

PHOTO = 'data:image/jpeg;base64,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'
SIGNATURE = 'data:image/jpeg;base64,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'

def ready(prof,version,keys):
    prof.start()
    wait('isolated re-open',lambda:health(version))
    require(prof.keys()==keys,'Profile credentials changed')

def jobs(admin):
    return {j["id"]:j for j in api("/api/jobs",admin)["jobs"]}

def make_practice(capture):
    data=dict(name="PROVA",surname="FITTIZIA",photo=PHOTO,signature=SIGNATURE,
              icao_confirmed=True,client_request_id=uuid.uuid4().hex)
    return api("/api/jobs",capture,data,expected=201)

def doc_hashes(job,archive):
    names=[job["photo_filename"],job["signature_filename"]]
    require(all(pathlib.Path(n).name==n and n.endswith(".jpg") for n in names),"Unexpected fixture names")
    return {n:sha(archive/n) for n in names}

def beat(capture,fixture):
    require(api("/api/lan/heartbeat",capture,fixture)["ok"],"Original tablet key rejected")

def sees_tablet(admin,fixture):
    rows=api("/api/office/status",admin)["tablets"]
    return len(rows)==1 and rows[0]["id"]==fixture["id"] and rows[0]["online"] and rows[0]["pending"]==0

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
                fixture=dict(id=uuid.uuid4().hex,client="android",version="1.0.20",pending=0)
                job=make_practice(capture)
                before=doc_hashes(job,archive)
                beat(capture,fixture)
                require(sees_tablet(admin,fixture) and jobs(admin).get(job["id"])==job,"Baseline fixture not visible on origin")
                update(one,keys,expected)
                require(jobs(admin).get(job["id"])==job and doc_hashes(job,archive)==before,"Existing record changed after updating origin")
                beat(capture,fixture)
                require(sees_tablet(admin,fixture),"Original simulated tablet could not reconnect after update")
                print("PASS existing fictitious practice and JPEG hashes preserved; original simulated tablet reconnected",flush=True)
                one.stop();active=two
                keys2=prepare(two,archive)
                require(keys2!=keys,"Profiles unexpectedly identical")
                update(two,keys2,expected)
                two.stop();active=one
                ready(one,"0.9.14",keys)
                enable(admin,archive)
                beat(capture,fixture)
                require(sees_tablet(admin,fixture) and jobs(admin).get(job["id"])==job,"Sharing changed the origin fixture")
                one.stop();active=two
                ready(two,"0.9.14",keys2)
                admin2,capture2=keys2
                enable(admin2,archive)
                require(sees_tablet(admin2,fixture),"Second profile did not see the original tablet")
                require(jobs(admin2).get(job["id"])==job and doc_hashes(job,archive)==before,"Second profile did not see the same saved practice")
                require(two.keys()==keys2,"Second profile pairing settings changed")
                print("PASS independent upgraded second profile sees same tablet and existing practice without pairing again",flush=True)
                two.stop();active=third
                key3,_=prepare(third,other_archive)
                out=api("/api/update",key3)
                require(not out["available"] and sha(third.exe)==OLD,"Unrelated office update visible")
                require(not jobs(key3) and not api("/api/office/status",key3)["tablets"],"Unrelated profile sees shared data")
                require(len(list(archive.glob("*.jpg")))==2 and not list(other_archive.glob("*.jpg")),"Unexpected document copy")
                print("PASS no duplicate JPEGs and unrelated profile unchanged",flush=True)
            finally:
                try: active.stop()
                except Exception: print("NOTE isolated cleanup reported a process error",flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ("old","new","manifest"): cli.add_argument("--"+key, type=pathlib.Path, required=True)
    p=cli.parse_args()
    main(p.old,p.new,p.manifest)
