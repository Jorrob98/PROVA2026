"""Non-publishing gate for the already-certified draft. No customer data."""
import argparse, base64, json, os, pathlib, shutil, subprocess, tempfile, urllib.request
import lab

DRAFT_MANIFEST = "98e09726a105395a101e3cf06d63a162b21d549d50667b03698d9d2ecd464cad"
lab.FEED = "http://127.0.0.1:18714/update.json"  # deliberately no server
def run(args):
    lab.require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true", "Runner only")
    lab.require(not any(lab.ready_port(p) for p in (18714, 18885, 18886)), "Ports occupied")
    lab.require(lab.sha(args.old) == lab.OLD and lab.sha(args.new) == lab.NEW, "Wrong binaries")
    lab.require(lab.sha(args.manifest) == DRAFT_MANIFEST, "Wrong publisher manifest")
    raw = args.manifest.read_bytes()
    manifest = json.loads(raw)
    lab.require(manifest.get("sha256") == lab.NEW and manifest.get("file") == lab.NAME and manifest.get("version") == "0.9.14", "Wrong manifest fields")
    with tempfile.TemporaryDirectory(prefix="ps-roster-install-", dir=os.environ["RUNNER_TEMP"], ignore_cleanup_errors=True) as tmp:
        root = pathlib.Path(tmp)
        clean = lab.Profile(root, "clean", args.new)
        clean.exe.unlink()
        env = dict(os.environ, LOCALAPPDATA=str(clean.local), USERPROFILE=str(clean.user), PATENTE_STUDIO_UPDATE_FEED=lab.FEED)
        env.pop("PATENTE_UPDATE_READY_NONCE", None)
        launcher = subprocess.Popen([str(args.new.resolve())], env=env, cwd=clean.home, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            lab.wait("clean downloaded executable starts", lambda: lab.health("0.9.14") and clean.exe.exists() and lab.sha(clean.exe) == lab.NEW, 100)
            lab.require(clean.keys()[0] != clean.keys()[1], "Invalid first-run credentials")
            print("PASS clean self-install, first-run desktop readiness, exact installed executable")
        finally:
            clean.stop()
            if launcher.poll() is None:
                launcher.kill()
                launcher.wait()
        with lab.smb(root / "share", "Install") as unc:
            archive = unc / "RINNOVO PATENTE"
            archive.mkdir()
            marker = archive / "synthetic-integrity.txt"
            marker.write_bytes(b"fixture only - no personal data")
            before = lab.sha(marker)
            one = lab.Profile(root, "upgrade", args.old)
            try:
                one.start()
                lab.wait("stable desktop ready", lambda: lab.health("0.9.13"))
                admin, capture = one.keys()
                lab.require(lab.api("/api/config", admin, {"export_dir":str(archive)})["ok"], "Archive configuration failed")
                lab.require(not lab.api("/api/update", admin)["available"], "Unexpected initial update")
                req = urllib.request.Request("http://127.0.0.1:18885/api/update/publish?filename=" + lab.NAME,
                    data=args.new.read_bytes(), headers={"Authorization":"Bearer "+admin,
                    "Content-Type":"application/octet-stream","X-Patente-Signed-Manifest":base64.b64encode(raw).decode()})
                with lab.opener.open(req, timeout=100) as response:
                    lab.require(json.load(response)["ok"], "Signed local publication failed")
                feed = unc / "PATENTE_STUDIO_AGGIORNAMENTI"
                lab.require(lab.sha(feed / lab.NAME) == lab.NEW, "Local payload mismatch")
                offer = lab.api("/api/update", admin)
                lab.require(offer["available"] and offer["version"] == "0.9.14", "Local update not offered")
                lab.api("/api/update/install", admin, {}, timeout=150)
                lab.wait("offline in-app update and restart", lambda: lab.health("0.9.14") and lab.sha(one.exe) == lab.NEW, 125)
                lab.require(one.keys() == (admin,capture), "Credentials changed")
                lab.require(lab.sha(marker) == before, "Archive data changed")
                config = lab.api("/api/config", admin)
                lab.require(str(config["export_dir"]).casefold() == str(archive).casefold(), "Archive location changed")
                lab.wait("exact old executable retained", lambda: any(lab.sha(p) == lab.OLD for p in one.exe.parent.glob(one.exe.name+".old-*")), 20)
                print("PASS signed local SMB publication, offline in-app upgrade, restart, preserved credentials and archive marker, exact rollback backup retained")
            finally:
                one.stop()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("old", "new", "manifest"):
        p.add_argument("--"+n, type=pathlib.Path, required=True)
    run(p.parse_args())
