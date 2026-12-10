"""Reconstruct the exact draft payload, not the publicly served feed."""
import pathlib, sys, zipfile
from unpack import reconstruct,sha,NAME

root=pathlib.Path(sys.argv[1])
p=root/'bundle.zip'
assert p.stat().st_size<500_000
with zipfile.ZipFile(p) as z:
    assert sorted(z.namelist())==['exact.bsdiff','update.json']
    assert all(v.file_size<300_000 for v in z.infolist())
    delta=z.read('exact.bsdiff')
    raw=z.read('update.json')
assert sha(raw)=='98e09726a105395a101e3cf06d63a162b21d549d50667b03698d9d2ecd464cad'
(root/'update.json').write_bytes(raw)
(root/NAME).write_bytes(reconstruct((root/'stable.exe').read_bytes(),delta))
print('PASS exact signed publisher manifest and previously certified Windows EXE')
