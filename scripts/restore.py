"""After unzipping the history backup, run python History/restore.py NEW_DIRECTORY."""
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

src=Path(__file__).resolve().parent
dest=Path(sys.argv[1]).resolve()
if dest.exists():
    raise SystemExit('Choose a new, empty destination path that does not exist yet.')
if shutil.disk_usage(dest.parent).free<2e9:
    raise SystemExit('Allow at least 2 GB free space.')
sp.run(['git','clone','--branch','main',str(src/'main.bundle'),str(dest)],
       env=dict(os.environ,GIT_LFS_SKIP_SMUDGE='1'),check=True)
shutil.copytree(src/'objects',dest/'.git/lfs/objects',dirs_exist_ok=True)
def git(*args):
    return sp.check_output(['git',*args],cwd=dest).decode().strip()
git('lfs','install','--local')
git('lfs','checkout')
git('lfs','fsck')
git('fsck','--full')
assert git('rev-parse','HEAD')==(src/'HEAD.txt').read_text().strip()
assert not git('status','--porcelain')
git('remote','set-url','origin','https://github.com/Rsign1279/Bentonville-3d.git')
print('Restored',git('rev-parse','HEAD'),'in',dest)
