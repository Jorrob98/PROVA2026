from pathlib import Path
from zipfile import ZipFile
from hashlib import file_digest
import sys
dir=Path(sys.argv[1])
expected={'app/index.html','app/main.cjs','app/package.json','app/stampa.ico','installer/prepare.py','installer/setup.nsi','installer/stampa.ico','fixture.pdf'}
with ZipFile(dir/'bundle.zip') as z:
 assert {e.filename for e in z.infolist()}==expected and len(z.infolist())==len(expected)
 assert all(e.file_size<200_000 for e in z.infolist())
 z.extractall(dir)
with (dir/'app'/'index.html').open('rb') as f:
 assert file_digest(f,'sha256').hexdigest()=='fddd80d1aca34135d6d9f8a0606e6c37177f06743f745b5d13a72f98aaa811c1'
