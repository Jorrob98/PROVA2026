"""Verify the existing, signed in-app office-only update on an isolated runner."""
import base64, json, os, pathlib, shutil, tempfile, urllib.request, urllib.error
from lab import OLD, NEW, NAME, FEED, Profile, api, health, opener, ready_port, require, sha, smb, wait

MANIFEST="98e09726a105395a101e3cf06d63a162b21d549d50667b03698d9d2ecd464cad"
REPO="Jorrob98/PROVA2026"
STABLE="https://raw.githubusercontent.com/"+REPO+"/ca49f02e6b23eebbbff970bf081854beec2f2c83/patente-studio-maintenance-0913-ci/verified/PatenteStudio-Originale-LAN-0.9.13-Windows.exe"
API="https://api.github.com/repos/"+REPO
BRANCH="refs/heads/patente-windows-elenco-tablet-lab-20261210"
DRAFT=476660222

def download(url, accept=None, limit=64<<20):
    headers={"User-Agent":"PatenteStudio-Pilot-Lab"}
    if accept: headers["Accept"]=accept
    req=urllib.request.Request(url,headers=headers)
    if accept:
        require(url.startswith(API+"/releases/"),"Unexpected authenticated API destination")
        req.add_unredirected_header("Authorization","Bearer "+os.environ["GH_TOKEN"])
    with urllib.request.urlopen(req,timeout=60) as r:
        data=r.read(limit+1)
        require(len(data)<=limit,"Unexpected download size")
        return data

def fetch(work):
    d=json.loads(download(API+f"/releases/{DRAFT}","application/vnd.github+json",262144))
    require(d["id"]==DRAFT and d["draft"] and not d["published_at"],"Draft no longer private")
    expected={NAME:(NEW,43859968),"update.json":(MANIFEST,534)}
    require({v["name"] for v in d["assets"]}==expected.keys(),"Unexpected draft assets")
    for v in d["assets"]:
        h,size=expected[v["name"]]
        require(v["size"]==size and v.get("digest")=="sha256:"+h,"Unexpected asset metadata")
        require(isinstance(v["id"],int),"Unexpected asset id")
        dest=work/v["name"]
        dest.write_bytes(download(API+f'/releases/assets/{v["id"]}',"application/octet-stream",size))
        require(sha(dest)==h,"Draft asset digest mismatch")
    old=work/"stable.exe";old.write_bytes(download(STABLE));require(sha(old)==OLD,"Stable digest mismatch")
    print("PASS private draft exact bytes read back",flush=True)
    return old,work/NAME,work/"update.json"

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

def update(prof, keys, expected_folder):
    admin,_=keys
    offered=api("/api/update",admin)
    require(offered["available"] and offered["source"]=="server ufficio" and offered["version"]=="0.9.14","No exact private office-source update")
    require(pathlib.Path(offered["path"])==expected_folder,"Updater looked outside the office share")
    api("/api/update/install",admin,{},timeout=150)
    wait("LAN update installed and application restarted",lambda:health("0.9.14") and sha(prof.exe)==NEW,125)
    require(prof.keys()==keys,"Credentials unexpectedly changed after installing")

def main():
    require(os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF")==BRANCH,"Isolated approved runner required")
    require(all(not ready_port(p) for p in (18714,18885,18886)),"Lab port occupied")
    with tempfile.TemporaryDirectory(prefix="ps-roster-office-",dir=os.environ["RUNNER_TEMP"],ignore_cleanup_errors=True) as tmp:
        work=pathlib.Path(tmp)
        stable,new,manifest=fetch(work)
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
                publish(capture,body,m,403)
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
            finally: active.stop()

if __name__=="__main__":
    main()
