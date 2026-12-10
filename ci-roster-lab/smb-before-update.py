"""Diagnostic control: signed loopback HTTP update with the SMB directory set before restart."""
import argparse, http.server, json, os, pathlib, shutil, tempfile, threading
from lab import OLD, NEW, NAME, FEED, Profile, api, health, ready_port, require, sha, smb, wait

def main(args):
    require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
            and os.environ.get("GITHUB_REPOSITORY")=="Jorrob98/PROVA2026"
            and os.environ.get("GITHUB_REF")=="refs/heads/patente-windows-elenco-tablet-lab-20261210",
            "Isolated Windows lab required")
    require(all(not ready_port(p) for p in (18714,18885,18886)), "Ports occupied")
    require(sha(args.old)==OLD and sha(args.new)==NEW, "Not the two exact versions")
    doc=json.loads(args.manifest.read_bytes())
    require((doc["version"],doc["sha256"],doc["url"])==("0.9.14",NEW,FEED.replace("update.json",NAME)), "Wrong signed test feed")
    with tempfile.TemporaryDirectory(prefix="ps-roster-smb-control-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        work=pathlib.Path(tmp)
        stage=work/"feed";stage.mkdir()
        shutil.copyfile(args.manifest,stage/"update.json")
        shutil.copyfile(args.new,stage/NAME)
        getter=lambda *a,**k:http.server.SimpleHTTPRequestHandler(*a,directory=str(stage),**k)
        with http.server.ThreadingHTTPServer(("127.0.0.1",18714),getter) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with smb(work/"agency","Agency") as agency:
                    archive=agency/"RINNOVO PATENTE";archive.mkdir()
                    marker=archive/"prova-fittizia.txt";marker.write_text("KEEP",encoding="utf-8")
                    p=Profile(work,"office-one",args.old)
                    try:
                        p.start()
                        wait("base visible",lambda:health("0.9.13"))
                        keys=p.keys()
                        require(api("/api/config",keys[0],{"export_dir":str(archive)})["ok"],"SMB config failed")
                        cfg=lambda:json.loads((p.root/"config.json").read_bytes())
                        require(cfg()["export_dir"]==str(archive),"SMB not configured before update")
                        offer=api("/api/update",keys[0])
                        require(offer["available"] and offer["source"]=="online" and offer["version"]=="0.9.14","Wrong control channel")
                        api("/api/update/install",keys[0],{},timeout=150)
                        print("PASS SMB preconfigured; exact signed update offered via loopback HTTP and accepted",flush=True)
                        try:
                            wait("new Windows window",lambda:health("0.9.14") and sha(p.exe)==NEW,125)
                        except Exception:
                            import runpy
                            runpy.run_path(str(pathlib.Path(__file__).with_name('pilot-diag.py')))['update_diagnostic'](p)
                            raise
                        require(p.keys()==keys and cfg()["export_dir"]==str(archive),"Existing settings changed")
                        require(marker.read_text(encoding="utf-8")=="KEEP","Fictitious archive changed")
                        print("PASS exact Windows launch, same credentials and SMB setting, test archive unchanged",flush=True)
                    finally:
                        try:p.stop()
                        except Exception:print("NOTE isolated cleanup reported a process error",flush=True)
            finally:srv.shutdown()
if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for n in ("old","new","manifest"):cli.add_argument("--"+n,type=pathlib.Path,required=True)
    main(cli.parse_args())
