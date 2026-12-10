"""Exact private 0.9.14 Windows updater rollback gate; synthetic data only."""
import argparse, json, os, pathlib, shutil, socket, subprocess, tempfile
import lab

def start_apply(profile, exe):
    env=dict(os.environ, LOCALAPPDATA=str(profile.local), USERPROFILE=str(profile.user), PATENTE_STUDIO_UPDATE_FEED="http://127.0.0.1:18714/update.json")
    env.pop("PATENTE_UPDATE_READY_NONCE", None)
    return subprocess.Popen([str(exe.resolve()), "--apply-update", str(profile.exe), "0"], env=env, cwd=profile.home, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def run(args):
    lab.require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true", "Isolated Windows runner required")
    lab.require(not any(lab.ready_port(p) for p in (18714,18885,18886)), "Ports occupied")
    lab.require(lab.sha(args.old)==lab.OLD and lab.sha(args.new)==lab.NEW, "Wrong exact binaries")
    with tempfile.TemporaryDirectory(prefix="ps-roster-rollback-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp)
        with lab.smb(root/"documents","Rollback") as unc:
            marker=unc/"synthetic-fixture.txt"
            marker.write_bytes(b"synthetic archive only")
            digest=lab.sha(marker)
            preflight=lab.Profile(root,"preflight",args.old)
            try:
                preflight.start()
                lab.wait("stable starts",lambda: lab.health("0.9.13"))
                keys=preflight.keys()
                lab.require(lab.api("/api/config",keys[0],{"export_dir":str(unc)})["ok"],"Archive setup failed")
                preflight.stop()
                updates=preflight.root/"updates"
                if updates.exists(): shutil.rmtree(updates)
                updates.write_text("synthetic readiness conflict")
                process=start_apply(preflight,args.new)
                lab.require(process.wait(timeout=45)==0,"Preflight updater exit failed")
                lab.wait("original restarts after preflight failure",lambda: lab.health("0.9.13") and lab.sha(preflight.exe)==lab.OLD,80)
                lab.require(preflight.keys()==keys and lab.sha(marker)==digest and updates.read_text()=="synthetic readiness conflict","Original profile or data changed")
                print("PASS failed preflight reopens exact original and preserves synthetic archive and credentials")
            finally:
                preflight.stop()
            rollback=lab.Profile(root,"rollback",args.old)
            process=None
            try:
                rollback.start()
                lab.wait("stable starts before rollback",lambda:lab.health("0.9.13"))
                keys=rollback.keys()
                lab.require(lab.api("/api/config",keys[0],{"export_dir":str(unc)})["ok"],"Archive setup failed")
                rollback.stop()
                logfile=rollback.root/"diagnostica"/"avvio.log"
                blocker=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
                blocker.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
                try:
                    blocker.bind(("127.0.0.1",18885))
                    blocker.listen()
                    process=start_apply(rollback,args.new)
                    lab.wait("exact new executable encounters deliberate startup failure", lambda:lab.sha(rollback.exe)==lab.NEW and "ERRORE AVVIO" in logfile.read_text(encoding="utf-8",errors="replace"),65)
                finally:
                    blocker.close()
                lab.require(process.wait(timeout=100)==0,"Updater failed to exit")
                lab.wait("exact original restored and restarted",lambda:lab.sha(rollback.exe)==lab.OLD and lab.health("0.9.13"),100)
                lab.require(any(lab.sha(p)==lab.NEW for p in rollback.exe.parent.glob("PatenteStudio.exe.failed-*")),"Candidate quarantine missing")
                lab.require(rollback.keys()==keys and lab.sha(marker)==digest,"Rollback changed credentials or synthetic archive")
                print("PASS actual Windows failed-start rollback: exact original restarted, candidate quarantined, archive and credentials preserved")
            finally:
                rollback.stop()
                if process is not None and process.poll() is None:
                    process.kill()
                    process.wait()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("old","new","manifest"):p.add_argument("--"+n,type=pathlib.Path,required=True)
    run(p.parse_args())
