"""Create fully expanded and restorable Git deliveries from a clean checkout."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess as sp
import sys
import zipfile
import json

OUT=Path('packages')


def git(*args):
    return sp.check_output(['git',*args]).decode().strip()


def digest(file):
    h=sha256()
    with open(file,'rb') as f:
        for data in iter(lambda:f.read(1048576),b''):
            h.update(data)
    return h.hexdigest()


def check_world_model():
    # A single-file download may exceed the Git object limit. Keep it
    # outside version control and verify it against the seven linked buffers.
    model=OUT/'BentonvilleWorld.glb'
    env=Path('.venv/bin/python')
    cmd=[str(env) if env.is_file() else sys.executable,'scripts/world_glb.py','--check','--pack']
    if not model.is_file():
        raise FileNotFoundError('Run scripts/world_glb.py --pack before packaging the release')
    sp.run(cmd,check=True)
    return model


def main():
    if not __debug__:raise RuntimeError('Enable assertions')
    assert not git('status','--porcelain')
    assert shutil.disk_usage('.').free>3e9
    OUT.mkdir(exist_ok=True)
    model=check_world_model()
    entries=OUT/'BentonvilleEntries.glb'
    py=Path('.venv/bin/python')
    sp.run([str(py) if py.is_file() else sys.executable,'scripts/entries_glb.py','--check','--pack'],check=True)
    sp.run([sys.executable,'scripts/stream_package.py','check'],check=True)
    git('lfs','fsck')
    oid=git('rev-parse','main')
    assert git('rev-parse','HEAD')==oid
    paths=list(map(Path,git('ls-files').splitlines()))
    assert all(p.parts[0] not in ('raw','derived','packages','.tmp','.cache','.venv','.git') for p in paths)
    assert all(p.is_file() and p.stat().st_size<100000000 and not p.is_symlink() for p in paths)
    work=OUT/'BentonvilleReplica.zip'
    backup=OUT/'BentonvilleHistory.zip'
    with zipfile.ZipFile(work,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for path in paths:
            z.write(path,'BentonvilleReplica/'+str(path))
    gallery=OUT/'BentonvilleGallery.zip'
    archive=OUT/'BentonvilleSandbox.zip'
    bundled=Path('sandbox')/archive.name
    if not archive.exists():
        shutil.copyfile(bundled,archive)
    assert digest(archive)==digest(bundled), 'Stale offline ZIP. Check the rebuilt and committed versions before packaging.'
    with zipfile.ZipFile(gallery,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for path in paths:
            if path.parts[0] in ('gallery','docs','reports','scripts') or str(path) in (
                'SOURCES.md','CREDITS.md','VALIDATION.md','BLOCKERS.md','PROGRESS.md',
                'requirements.txt','master/finishes/walmart_museum.png','master/finishes/canvas.png'):
                z.write(path,'Bentonville/'+str(path))
        z.writestr('Bentonville/START.txt',
            'Open gallery/entries.html to see six newly modeled buildings outside and inside.\n'
            'Open gallery/world.html for six street and landscape comparisons and four Blender renders.\n'
            'Open gallery/campuses.html for seven landmark views, render comparisons and local photo review.\n'
            'Open gallery/tide.html for swimming, the underwater scenes and comparisons.\n'
            'Open gallery/interiors.html for the furnished room studies and interactive comparisons.\n'
            'Open gallery/pass1.html in your browser for the district tours, night views and six comparisons.\n'
            'Open gallery/index.html for the 37 renders and source maps. All six galleries work offline.\n'
            'See CREDITS.md, SOURCES.md and docs/reference_review.md. The 3D files and viewer ship separately.\n'
            'https://github.com/Rsign1279/Bentonville-3d/tree/'+oid+'\n')
    # A bundle preserves commit IDs and parentage. The LFS transfer store
    # is added separately since bundles contain only the small pointers.
    bundle=OUT/'main.bundle'
    sp.run(['git','bundle','create',str(bundle),'refs/heads/main'],check=True)
    git('bundle','verify',str(bundle.resolve()))
    hashes=set(line.split()[0] for line in git('lfs','ls-files','--all','--long').splitlines())
    with zipfile.ZipFile(backup,'w',compression=zipfile.ZIP_STORED) as z:
        z.write(bundle,'History/main.bundle')
        for h in sorted(hashes):
            key=h[:2]+'/'+h[2:4]+'/'+h
            obj=Path('.git/lfs/objects')/key
            assert len(h)==64 and digest(obj)==h,h
            z.write(obj,'History/objects/'+key)
        z.write('scripts/restore.py','History/restore.py')
        z.writestr('History/HEAD.txt',oid+'\n')
    stats=dict(head=oid,files=len(paths),objects=len(hashes),packages={})
    for p in [work,backup,archive,gallery,OUT/'BentonvilleStream.zip']:
        with zipfile.ZipFile(p) as z:assert z.testzip() is None
        stats['packages'][p.name]={'size':p.stat().st_size,'sha256':digest(p)}
    stats['packages'][model.name]={'size':model.stat().st_size,'sha256':digest(model)}
    stats['packages'][entries.name]=dict(size=entries.stat().st_size,sha256=digest(entries))
    (OUT/'checksums.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    main()
