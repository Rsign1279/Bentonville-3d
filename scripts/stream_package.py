"""Build or restore a portable streaming ZIP with independent part hashes."""
from pathlib import Path
import json, zipfile, hashlib, argparse, shutil
ROOT=Path(__file__).resolve().parents[1]
PARTS=ROOT/'streaming/distribution'
EXPORT=ROOT/'.tmp/p6/export'
OUT=ROOT/'packages/BentonvilleStream.zip'
INDEX=PARTS/'release.json'
CHUNK=80_000_000

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check():
    d=json.loads(INDEX.read_text())
    h=hashlib.sha256()
    with OUT.open('rb') as f:
        for piece in d['parts']:
            path=PARTS/piece['file']
            assert piece['file']==path.name and path.stat().st_size==piece['bytes']<=CHUNK
            raw=path.read_bytes()
            assert hashlib.sha256(raw).hexdigest()==piece['sha256'] and f.read(len(raw))==raw
            h.update(raw)
        assert f.read(1)==b''
    assert h.hexdigest()==d['sha256']
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None
        names=z.namelist()
        assert len(names)==len(set(names))
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        assert all('node_modules' not in n and not n.startswith('.') for n in names)
        assert sum(n.endswith('.glb') for n in names)==310
        assert sum(n.endswith('.col') for n in names)==155
        assert sum(n.startswith('navigation/') for n in names)==155
        for key in ['SOURCES.md','CREDITS.md','BTA6.md']:
            assert z.read(key)==(ROOT/('docs' if key=='BTA6.md' else '')/key).read_bytes()
        for name in names:
            if name.startswith('loader/'):assert z.read(name)==(ROOT/'streaming'/Path(name).name).read_bytes()
        m=json.loads(z.read('manifest.json'))
        assert m['id']==d['id'] and m['counts']==d['counts'] and len(m['tiles'])==155
        assert hashlib.sha256(z.read('manifest.json')).hexdigest()==d['manifest']
        print('STREAM ARCHIVE PASS',m['id'],len(names),'files',OUT.stat().st_size,'bytes',h.hexdigest())

def build():
    PARTS.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(EXPORT.rglob('*')):
            if not p.is_file():continue
            rel=p.relative_to(EXPORT).as_posix()
            assert not p.is_symlink() and 'node_modules' not in rel and '/dist/' not in rel
            info=zipfile.ZipInfo(rel)
            info.external_attr=0o100644<<16
            z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
    m=json.loads((EXPORT/'manifest.json').read_text())
    d={'id':m['id'],'counts':m['counts'],'manifest':digest(EXPORT/'manifest.json'),'sha256':digest(OUT),'parts':[]}
    with OUT.open('rb') as fp:
        while piece:=fp.read(CHUNK):
            path=PARTS/f"stream-{len(d['parts']):02d}.part"
            path.write_bytes(piece)
            d['parts'].append(dict(file=path.name,bytes=len(piece),sha256=digest(path)))
    INDEX.write_text(json.dumps(d,indent=2)+'\n')

def restore():
    with OUT.open('wb') as target:
        for piece in json.loads(INDEX.read_text())['parts']:
            path=PARTS/piece['file']
            if path.parent!=PARTS or digest(path)!=piece['sha256']:
                raise RuntimeError('Missing or incorrect LFS data. Run git lfs pull.')
            with path.open('rb') as f:shutil.copyfileobj(f,target)

if __name__=='__main__':
    mode=argparse.ArgumentParser(description=__doc__)
    mode.add_argument('action',choices=['build','restore','check'],default='restore',nargs='?')
    args=mode.parse_args()
    if not __debug__:raise RuntimeError('Enable Python assertions')
    OUT.parent.mkdir(exist_ok=True)
    if args.action=='build':build()
    elif args.action=='restore':restore()
    check()
