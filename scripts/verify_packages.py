"""Verify all four delivery archives after scripts/package.py."""
import subprocess as sp, zipfile,hashlib,json
from package import digest
if not __debug__: raise RuntimeError("Enable assertions")
from pathlib import Path
def git(*args):return sp.check_output(['git',*args],text=True).strip()

root=Path('packages')
head=git('rev-parse','main')
stats=json.loads((root/'checksums.json').read_text())
assert stats['head']==head
names=git('ls-files').splitlines()
assert stats['files']==len(names)
print('Project',head)
with zipfile.ZipFile(root/'BentonvilleReplica.zip') as z:
 assert set(z.namelist())=={'BentonvilleReplica/'+p for p in names}
 for p in names:
  data=z.read('BentonvilleReplica/'+p)
  assert data==Path(p).read_bytes(),p
  assert not data.startswith(b'version https://git-lfs.github.com/spec/v1\n')
print(len(names),'expanded ZIP files identical to the working project')
print('Maximum file',max((Path(p).stat().st_size,p) for p in names))
with zipfile.ZipFile(root/'BentonvilleHistory.zip') as z:
 assert z.read('History/HEAD.txt').decode().strip()==head
 assert len(z.namelist())==stats['objects']+3
 print('History contains',stats['objects'],'LFS objects and the current main bundle')
checks={r[67:]:r[:64] for r in git('lfs','ls-files','--long').splitlines()}
for p,expected in checks.items(): assert digest(p)==expected, p
print(len(checks),'current LFS files have matching digests')
with zipfile.ZipFile(root/'BentonvilleGallery.zip') as z:
 assert z.testzip() is None
 assert len([n for n in z.namelist() if n.startswith('Bentonville/gallery/') and n.endswith('.jpg')])==69
 assert z.read('Bentonville/gallery/index.html')==Path('gallery/index.html').read_bytes()
 assert len([n for n in z.namelist() if n.startswith('Bentonville/docs/realism/') and n.endswith('.jpg')])==31
 assert len([n for n in z.namelist() if n.startswith('Bentonville/docs/inside/') and n.endswith('.jpg')])==66
 assert len([n for n in z.namelist() if n.startswith('Bentonville/docs/tide/') and n.endswith('.jpg')])==19
 assert len([n for n in z.namelist() if n.startswith('Bentonville/docs/campuses/') and n.endswith('.jpg')])==21
 for file in ['gallery/campuses.html','gallery/tide.html','gallery/interiors.html','gallery/pass1.html','CREDITS.md','SOURCES.md','VALIDATION.md','docs/reference_review.md']:
  assert z.read('Bentonville/'+file)==Path(file).read_bytes()
print('Gallery archive passed')
with zipfile.ZipFile(root/'BentonvilleSandbox.zip') as z:
 assert z.testzip() is None
 for file in ['CREDITS.md','SOURCES.md']:
  assert z.read(file)==Path(file).read_bytes()
 assert json.loads(Path('reports/indoor_before.json').read_text())['html_sha256']==json.loads(Path('reports/benchmark_after.json').read_text())['html_sha256']
 assert json.loads(Path('reports/campus_before.json').read_text())['html_sha256']==json.loads(Path('reports/tide_after.json').read_text())['html_sha256']
 assert hashlib.sha256(z.read('BentonvilleWalk.html')).hexdigest()==json.loads(Path('reports/campus_after.json').read_text())['html_sha256']
 assert json.loads(Path('reports/tide_before.json').read_text())['html_sha256']==json.loads(Path('reports/indoor_after.json').read_text())['html_sha256']==json.loads(Path('reports/exterior_after.json').read_text())['html_sha256']
print('Sandbox archive passed')
for name in ('BentonvilleSandbox.zip','BentonvilleGallery.zip','BentonvilleReplica.zip','BentonvilleHistory.zip'):
 f=root/name
 identity=digest(f)
 assert identity==stats['packages'][name]['sha256']
 print(name,f.stat().st_size,'bytes',identity)
