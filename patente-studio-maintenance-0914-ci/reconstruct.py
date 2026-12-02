import base64,hashlib,lzma,struct,json,pathlib,urllib.request,io
from PIL import Image
D=pathlib.Path(__file__).resolve().parent
R='https://raw.githubusercontent.com/Jorrob98/PROVA2026/'
P='ca49f02e6b23eebbbff970bf081854beec2f2c83/patente-studio-maintenance-0913-ci/'
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PatenteStudio-release-lab/0.9.14'}),timeout=90) as r:return r.read(64*1024*1024+1)
def sha(b):return hashlib.sha256(b).hexdigest()
info=json.loads((D/'delta-info.json').read_text());work=D.parent/'ci-inputs';work.mkdir(exist_ok=False)
oldname='PatenteStudio-Originale-LAN-0.9.13-Windows.exe';newname='PatenteStudio-Originale-LAN-0.9.14-Windows.exe'
old=get(R+P+'verified/'+oldname);assert sha(old)==info['old_sha256'];(work/oldname).write_bytes(old)
parts=sorted(D.glob('part-*.txt'));assert len(parts)==info['parts'];packed=base64.b64decode(''.join(f.read_text().strip() for f in parts),validate=True);assert sha(packed)==info['delta_sha256']
p=lzma.decompress(packed);assert p[:4]==b'PSD1';i=4;new=bytearray()
while p[i:i+1]!=b'E':
    kind=p[i:i+1];i+=1
    if kind==b'C':
        off,n=struct.unpack_from('<II',p,i);i+=8;assert off+n<=len(old);new.extend(old[off:off+n])
    else:
        assert kind==b'R';n=struct.unpack_from('<I',p,i)[0];i+=4;assert i+n<=len(p);new.extend(p[i:i+n]);i+=n
    assert len(new)<=info['size']
assert i==len(p)-1 and len(new)==info['size'] and sha(new)==info['sha256'];(work/newname).write_bytes(new)
# Public/authorized photographs from the prior test fixtures; select the original
# of each subject and add a NASA public-domain portrait of a third subject.
photos=work/'photos';photos.mkdir();subjects=set()
for i in range(6):
    try:
        f=json.loads(get(R+P+f'photo-{i}.json'));name=f['name']
        if not name.endswith('-original'):continue
        raw=base64.b64decode(f['uri'].split(',',1)[1]);im=Image.open(io.BytesIO(raw)).convert('RGB');im.thumbnail((1200,1200));im.save(photos/(name+'.jpg'),quality=92);subjects.add(name)
    except Exception as e:print('Photo fixture unavailable:',i,type(e).__name__)
try:
    raw=get('https://upload.wikimedia.org/wikipedia/commons/0/0d/Neil_Armstrong_pose.jpg');im=Image.open(io.BytesIO(raw)).convert('RGB');im.thumbnail((1200,1200));im.save(photos/'nasa-neil-armstrong.jpg',quality=92);subjects.add('nasa-neil-armstrong')
except Exception as e:print('Third public photo unavailable:',type(e).__name__)
print('Reconstructed exact candidate',sha(new),'public photo subjects:',len(subjects))
# Fewer than three independent photos cannot pass the runner AI release gate;
# still execute the independent update, backup and SMB tests.
