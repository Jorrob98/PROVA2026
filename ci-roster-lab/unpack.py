"""Reconstruct the exact candidate from the authenticated test bundle."""
import bz2, hashlib, io, json, pathlib, sys, zipfile

OLD="75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1"
NEW="b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a"
NAME="PatenteStudio-Originale-LAN-0.9.14-Windows.exe"
SIZE=43859968
sha=lambda value: hashlib.sha256(value).hexdigest()

def num(x):
    if len(x)!=8: raise ValueError("Malformed patch integer")
    n=int.from_bytes(x,"little")
    return -(n&((1<<63)-1)) if n>>63 else n

def inflate(data, maxlen):
    reader=bz2.BZ2Decompressor()
    out=reader.decompress(data, max_length=maxlen+1)
    if len(out)>maxlen or not reader.eof or reader.unused_data: raise ValueError("Invalid patch compression")
    return out

def reconstruct(old, delta):
    if sha(old)!=OLD or delta[:8]!=b"BSDIFF40": raise ValueError("Wrong baseline or patch format")
    cs,ds,outsize=(num(delta[p:p+8]) for p in (8,16,24))
    if cs<0 or ds<0 or cs+ds+32>len(delta) or outsize!=SIZE: raise ValueError("Wrong patch bounds")
    controls=inflate(delta[32:32+cs],2_500_000)
    diff=inflate(delta[32+cs:32+cs+ds],SIZE)
    extra=inflate(delta[32+cs+ds:],SIZE)
    pos,dp,ep=0,0,0
    out=bytearray()
    if len(controls)%24: raise ValueError("Unaligned control table")
    for off in range(0,len(controls),24):
        d,e,j=(num(controls[off+k:off+k+8]) for k in (0,8,16))
        if min(d,e)<0 or len(out)+d+e>SIZE or dp+d>len(diff) or ep+e>len(extra):
            raise ValueError("Copy outside patch bounds")
        if pos>=0 and pos+d<=len(old):
            out.extend((a+b)&255 for a,b in zip(old[pos:pos+d],diff[dp:dp+d]))
        else:
            out.extend((v+(old[pos+i] if 0<=pos+i<len(old) else 0))&255 for i,v in enumerate(diff[dp:dp+d]))
        out.extend(extra[ep:ep+e])
        pos,dp,ep=pos+d+j,dp+d,ep+e
    if len(out)!=SIZE or dp!=len(diff) or ep!=len(extra) or sha(out)!=NEW: raise ValueError("Candidate SHA does not match")
    return out

def prepare(root):
    b=root/"bundle.zip"
    if b.stat().st_size>500_000: raise ValueError("Invalid transport size")
    with zipfile.ZipFile(b) as z:
        if sorted(z.namelist())!=["exact.bsdiff","update-lab.json"]: raise ValueError("Unexpected entries")
        for n in z.namelist():
            if z.getinfo(n).file_size>300_000: raise ValueError("Entry too large")
        delta=z.read("exact.bsdiff")
        raw=z.read("update-lab.json")
    manifest=json.loads(raw)
    if (manifest.get("version"),manifest.get("sha256"),manifest.get("url"))!=("0.9.14",NEW,"http://127.0.0.1:18714/"+NAME):
        raise ValueError("Wrong testing manifest")
    (root/NAME).write_bytes(reconstruct((root/"stable.exe").read_bytes(),delta))
    (root/"update-lab.json").write_bytes(raw)
    print("PASS exact official 0.9.13 source binary and exact 0.9.14 candidate bytes")

if __name__=="__main__":
    prepare(pathlib.Path(sys.argv[1]))
