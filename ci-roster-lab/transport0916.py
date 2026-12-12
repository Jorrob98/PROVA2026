"""Private Windows test; transfer candidate only under a single-run ephemeral key."""
import base64, hashlib, io, json, os, pathlib, shutil, subprocess, tempfile, time, urllib.error, urllib.request, uuid, zipfile
import zstandard as zstd
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REPO="Jorrob98/PROVA2026"
BRANCH="patente-pc-0916-multitablet-qa-20261212"
OLD="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NEW="4ce3492a90d556092fa1b722f29322e67450ff423b7438b0b961a8580add2deb"
NAME="PatenteStudio-Originale-LAN-0.9.16-Windows.exe"
SHA=lambda b:hashlib.sha256(b).hexdigest()
def require(value,msg):
    if not value: raise RuntimeError(msg)
def gh(*args, data=None):
    p=subprocess.run(["gh","api",*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
    require(p.returncode==0,"GitHub request failed")
    return p.stdout
def main():
    require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")=="refs/heads/"+BRANCH,"Isolated runner only")
    run=os.environ["GITHUB_RUN_ID"]; attempt=os.environ["GITHUB_RUN_ATTEMPT"]; nonce=uuid.uuid4().hex
    require(run.isdecimal() and attempt.isdecimal(),"Invalid run scope")
    release=json.loads(gh("repos/"+REPO+"/releases/476660222"))
    require(release["draft"] and not release["published_at"],"Expected private baseline")
    with tempfile.TemporaryDirectory(prefix="ps-0915-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        root=pathlib.Path(tmp)
        old=root/"stable.exe"
        meta=[a for a in release["assets"] if a["id"]==860361076 and a["digest"]=="sha256:"+OLD]
        require(len(meta)==1,"Wrong exact baseline")
        subprocess.run(["curl.exe","--fail","--location","--silent","--show-error","--header","Authorization: Bearer "+os.environ["GH_TOKEN"],"--header","Accept: application/octet-stream","--output",str(old),"https://api.github.com/repos/"+REPO+"/releases/assets/860361076"],check=True,timeout=90)
        require(SHA(old.read_bytes())==OLD,"Baseline digest mismatch")
        key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        public=base64.b64encode(key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
        scope={"run":run,"attempt":attempt,"nonce":nonce,"sha":os.environ["GITHUB_SHA"],"public":public}
        handoff="ci-0916-handoff/"+run+".json"
        payload=json.dumps({"message":"Record ephemeral public Windows test handoff","branch":BRANCH,"content":base64.b64encode(json.dumps(scope).encode()).decode()}).encode()
        gh("--method","PUT","repos/"+REPO+"/contents/"+handoff,"--input","-",data=payload)
        print("PASS exact private baseline, ephemeral handoff ready",flush=True)
        path="ci-0916-payload/"+run+"-"+nonce
        stop=time.monotonic()+360
        sealed=None
        while time.monotonic()<stop:
            try:
                raw=b"".join(urllib.request.urlopen("https://raw.githubusercontent.com/"+REPO+"/"+BRANCH+"/"+path+"-"+str(i)+".txt?v="+str(time.time_ns()),timeout=15).read(950000) for i in range(2))
                sealed=json.loads(raw)
                break
            except (OSError,ValueError):
                time.sleep(4)
        require(sealed is not None,"Encrypted candidate not delivered")
        aeskey=key.decrypt(base64.b64decode(sealed["key"],validate=True),padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        aad=("ps-0915/"+run+"/"+attempt+"/"+nonce).encode()
        bundle=AESGCM(aeskey).decrypt(base64.b64decode(sealed["iv"],validate=True),base64.b64decode(sealed["cipher"],validate=True),aad)
        require(len(bundle)<1600000,"Invalid bundle size")
        with zipfile.ZipFile(io.BytesIO(bundle)) as z:
            require(sorted(z.namelist())==["delta.zst","photo.jpg","stable.zst","update-lab.json"],"Unexpected test inputs")
            require(all(i.file_size<750000 for i in z.infolist()),"Oversized input")
            delta=z.read("delta.zst"); stable_delta=z.read("stable.zst")
            manifest=z.read("update-lab.json")
            (root/"photo.jpg").write_bytes(z.read("photo.jpg"))
        oldbytes=old.read_bytes()
        dic=zstd.ZstdCompressionDict(oldbytes,dict_type=zstd.DICT_TYPE_RAWCONTENT)
        newbytes=zstd.ZstdDecompressor(dict_data=dic,max_window_size=65536).decompress(delta,max_output_size=44005376)
        require(len(newbytes)==44005376 and SHA(newbytes)==NEW,"Exact candidate reconstruction failed")
        new=root/NAME;new.write_bytes(newbytes)
        stable=root/"signed-baseline.exe";stable.write_bytes(zstd.ZstdDecompressor(dict_data=dic,max_window_size=65536).decompress(stable_delta,max_output_size=43978240))
        require(stable.stat().st_size==43978240 and SHA(stable.read_bytes())=="0709f78389549eb57cedd1fe6b5b12bc9c626a41e18e03431087fe4bd8734100","Signed baseline mismatch")
        man=root/"update-lab.json";man.write_bytes(manifest)
        doc=json.loads(manifest)
        require(doc["sha256"]==NEW and doc["version"]=="0.9.16" and doc["file"]==NAME and doc["url"]=="https://patente-studio-collaudo.invalid/"+NAME,"Wrong LAN-only trial manifest")
        print("PASS exact unreleased candidate reconstructed, LAN-only trial manifest",flush=True)
        subprocess.run(["python",str(pathlib.Path(__file__).with_name("qa0916bench.py")),"--old",str(old),"--stable",str(stable),"--new",str(new),"--manifest",str(man),"--photo",str(root/"photo.jpg")],check=True)
        subprocess.run(["python",str(pathlib.Path(__file__).with_name("qa0916local.py")),"--old",str(old),"--stable",str(stable),"--new",str(new),"--manifest",str(man),"--photo",str(root/"photo.jpg")],check=True)
if __name__=="__main__":main()
