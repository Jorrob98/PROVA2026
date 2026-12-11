"""Non-publishing Windows runner gate for the exact tablet-only release."""
import argparse, contextlib, hashlib, http.server, json, os, pathlib, shutil, socket, base64, io
from PIL import Image, ImageDraw
import subprocess, tempfile, threading, time, urllib.error, urllib.request, uuid

OLD = "b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW = "0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100"
NAME = "PatenteStudio-Originale-LAN-0.9.15-Windows.exe"
FEED = "http://127.0.0.1:18714/update.json"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def require(value, reason):
    if not value:
        raise RuntimeError(reason)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def quote(path):
    return "'" + str(path).replace("'", "''") + "'"

def ps(code):
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                             "$ErrorActionPreference='Stop';" + code], capture_output=True, timeout=30)
    require(result.returncode == 0, "PowerShell operation did not succeed")
    return result.stdout.decode(errors="replace").strip()

def ready_port(port):
    with socket.socket() as s:
        s.settimeout(.3)
        return s.connect_ex(("127.0.0.1", port)) == 0

def api(path, key=None, data=None, expected=200, timeout=10):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request("http://127.0.0.1:18885" + path, headers=headers,
                                 data=None if data is None else json.dumps(data).encode())
    try:
        with opener.open(req, timeout=timeout) as response:
            require(response.status == expected, "Unexpected API success status: " + path)
            return json.load(response)
    except urllib.error.HTTPError as error:
        require(error.code == expected, "Unexpected HTTP error: " + path + " / " + str(error.code))
        return None

def wait(label, predicate, limit=65):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        try:
            if value := predicate():
                return value
        except (OSError, ValueError):
            pass
        time.sleep(.25)
    raise RuntimeError("Timeout: " + label)

def health(version):
    info = api("/api/health", timeout=2)
    return info.get("version") == version and info.get("desktop_window_ready") and not info.get("collaudo")

class Profile:
    def __init__(self, lab, label, package):
        self.home = lab / label
        self.local = self.home / "local"
        self.root = self.local / "Jorrob" / "PatenteStudioPWA"
        self.exe = self.root / "Programma" / "PatenteStudio.exe"
        self.exe.parent.mkdir(parents=True)
        self.user = self.home / "user"
        self.user.mkdir()
        shutil.copyfile(package, self.exe)
    def start(self):
        env = dict(os.environ, LOCALAPPDATA=str(self.local), USERPROFILE=str(self.user), PATENTE_STUDIO_UPDATE_FEED=FEED)
        env.pop("PATENTE_UPDATE_READY_NONCE", None)
        subprocess.Popen([str(self.exe)], env=env, cwd=self.home, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def keys(self):
        config = json.loads((self.root / "config.json").read_text(encoding="utf-8"))
        return config["admin_key"], config["capture_key"]
    def stop(self):
        ps("$exe=" + quote(self.exe) + "; Get-Process -Name PatenteStudio -ErrorAction SilentlyContinue | "
           "Where-Object {$_.Path -eq $exe} | Stop-Process -Force")
        wait("isolated listeners close", lambda: not ready_port(18885) and not ready_port(18886), 20)

@contextlib.contextmanager
def smb(directory, label):
    name = "PSRoster" + uuid.uuid4().hex[:8] + label
    directory.mkdir()
    who = subprocess.check_output(["whoami"], text=True).strip()
    ps("New-SmbShare -Name " + quote(name) + " -Path " + quote(directory) + " -FullAccess " + quote(who) + " | Out-Null")
    try:
        unc = pathlib.Path("\\\\localhost\\" + name)
        require(unc.is_dir(), "Private loopback SMB share not accessible")
        yield unc
    finally:
        ps("Remove-SmbShare -Name " + quote(name) + " -Force -Confirm:$false")

def enable(admin, unc):
    require(api("/api/config", admin, {"export_dir": str(unc)})["ok"], "Export config failed")
    api("/api/shared/enable", admin, {"confirm": "tutte-le-postazioni-aggiornate"})
    require(api("/api/office/status", admin)["tablet_scope"] == "shared", "Archive not in shared mode")

def run(args):
    require(os.name == "nt" and os.environ.get("GITHUB_ACTIONS") == "true", "Only run on an isolated Windows Actions runner")
    require(all(not ready_port(p) for p in (18714, 18885, 18886)), "Ports occupied; cannot run about existing software")
    require(sha(args.old) == OLD and sha(args.new) == NEW, "Unexpected binary; exact release required")
    manifest = json.loads(args.manifest.read_text())
    require(manifest.get("sha256") == NEW and manifest.get("file") == NAME
            and manifest.get("url") == FEED.replace("update.json", NAME)
            and manifest.get("version") == "0.9.15", "Incorrect loopback manifest")
    with tempfile.TemporaryDirectory(prefix="ps-roster-", dir=os.environ["RUNNER_TEMP"], ignore_cleanup_errors=True) as tmp:
        lab = pathlib.Path(tmp)
        stage = lab / "feed"
        stage.mkdir()
        shutil.copyfile(args.manifest, stage / "update.json")
        shutil.copyfile(args.new, stage / NAME)
        handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(stage), **k)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 18714), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with smb(lab / "documents", "A") as shared, smb(lab / "other", "B") as unrelated:
                    one = Profile(lab, "one", args.old)
                    two = Profile(lab, "two", args.new)
                    separate = Profile(lab, "separate", args.new)
                    current = one
                    try:
                        one.start()
                        wait("0.9.14 ready", lambda: health("0.9.14"))
                        a, capture = one.keys()
                        require(api("/api/update", a)["available"], "Installed application does not offer update")
                        api("/api/update/install", a, {}, timeout=150)
                        wait("signed update installed and application restarted",
                             lambda: health("0.9.15") and sha(one.exe) == NEW, 125)
                        require(one.keys() == (a, capture), "Association credentials changed")
                        enable(a, shared)
                        fixture = dict(id=uuid.uuid4().hex, client="android", version="1.0.33", pending=1)
                        api("/api/lan/heartbeat", a, fixture, expected=403)
                        api("/api/lan/heartbeat", capture, fixture)
                        source = api("/api/office/status", a)["tablets"]
                        require(len(source) == 1 and source[0]["id"] == fixture["id"], "Original workstation did not see heartbeat")
                        photo=Image.new("RGB",(260,315),(245,245,245))
                        ImageDraw.Draw(photo).ellipse((50,25,210,270),fill=(160,120,100))
                        sign=Image.new("RGB",(236,47),"white")
                        ImageDraw.Draw(sign).line([(12,28),(45,7),(73,34),(110,8),(165,30),(215,11)],fill="black",width=3)
                        def jpeg(im):
                            b=io.BytesIO();im.save(b,format="JPEG",quality=90)
                            return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
                        request={"name":"TEST","surname":"RECUPERO","client_request_id":uuid.uuid4().hex,"photo":jpeg(photo),"signature":jpeg(sign),"icao_confirmed":True}
                        job=api("/api/jobs",capture,request,expected=201)
                        p=shared/job["photo_filename"];s=shared/job["signature_filename"]
                        require(0<p.stat().st_size<=35000 and 0<s.stat().st_size<=20000,"Actual JPEG limit failed")
                        with Image.open(p) as im: require(im.size==(260,315) and im.format=="JPEG","Incorrect final photograph")
                        hashes=(sha(p),sha(s))
                        invalid=dict(request,client_request_id=uuid.uuid4().hex,photo=jpeg(Image.new("RGB",(2000,2000),"white")))
                        api("/api/jobs",capture,invalid,expected=400)
                        one.stop()
                        one.start()
                        wait("restart after forced process stop",lambda:health("0.9.15"))
                        replay=api("/api/jobs",capture,request,expected=201)
                        require(replay["id"]==job["id"] and (sha(p),sha(s))==hashes,"Capture retry not preserved")
                        changed=dict(request,photo=jpeg(Image.new("RGB",(260,315),"gray")))
                        api("/api/jobs",capture,changed,expected=409)
                        print("PASS exact saved JPEG and size, rejection of wrong geometry, forced restart, idempotent retry and conflict rejection")
                        one.stop()
                        current = two
                        two.start()
                        wait("second independent profile ready", lambda: health("0.9.15"))
                        b, b_capture = two.keys()
                        require(b != a and b_capture != capture, "Profiles are not independent")
                        api("/api/lan/heartbeat", capture, fixture, expected=401)
                        enable(b, shared)
                        dest = api("/api/office/status", b)["tablets"]
                        require(len(dest) == 1 and dest[0]["id"] == fixture["id"] and dest[0]["pending"] == 1,
                                "Second profile did not see tablet from shared archive")
                        require(two.keys() == (b, b_capture), "Second profile pairing settings changed")
                        two.stop()
                        current = separate
                        separate.start()
                        wait("unrelated profile ready", lambda: health("0.9.15"))
                        c, _ = separate.keys()
                        enable(c, unrelated)
                        require(not api("/api/office/status", c)["tablets"], "Unrelated share exposes tablet")
                        print("PASS signed update, restart, original pairing, independent second profile, SMB visibility and isolation")
                    finally:
                        current.stop()
            finally:
                server.shutdown()

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("old", "new", "manifest"):
        p.add_argument("--" + n, type=pathlib.Path, required=True)
    run(p.parse_args())
