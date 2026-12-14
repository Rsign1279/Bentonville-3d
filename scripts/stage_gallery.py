"""Add all seven galleries and their sources to an existing built web sandbox."""
from filecmp import cmp
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'.tmp/sandbox-public'


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    assert (PUBLIC/'index.html').is_file(), 'First run npm run build --prefix sandbox'
    files=[ROOT/name for name in ('CREDITS.md','SOURCES.md','reports/registration.csv',
                                  'gallery/index.html','gallery/pass1.html','gallery/interiors.html','gallery/tide.html',
                                  'gallery/campuses.html','gallery/world.html','gallery/entries.html',
                                  'docs/entries-comparison.jpg')]
    for directory, expected in [('gallery',69),('docs/realism',31),('docs/inside',66),('docs/tide',19),('docs/campuses',21),
                                ('docs/world',16),('docs/entries',19)]:
        images=sorted((ROOT/directory).rglob('*.jpg'))
        assert len(images)==expected
        files.extend(images)
    for file in files:
        dest=PUBLIC/file.relative_to(ROOT)
        assert file.is_file() and not file.is_symlink()
        assert dest.resolve().is_relative_to(PUBLIC.resolve())
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(file,dest)
        assert cmp(file,dest,shallow=False)
    print('Verified',len(files),'gallery files in the web preview')


if __name__=='__main__':
    main()
