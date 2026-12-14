"""Cache the point cloud that covers the adjoining West High campus in Centerton."""
import hashlib
from pathlib import Path
import shutil
from usgs_laz import fetch_tile

def west_cloud():
    assert shutil.disk_usage('.').free>2_000_000_000
    url=next(u for u in Path('raw/lidar-index.txt').read_text().splitlines() if u.endswith('15SUA830260.laz'))
    filename=Path('raw/west/383000_4026000.laz')
    filename.parent.mkdir(parents=True,exist_ok=True)
    if not filename.exists():
        filename.write_bytes(fetch_tile(url,workers=4))
    assert hashlib.sha256(filename.read_bytes()).hexdigest()=='f762f3eb09f10707c59d2b16983c805a7cd1564e0f30517edd299201cd273f26'
    print(url,hashlib.sha256(filename.read_bytes()).hexdigest())
    return filename

if __name__=='__main__':west_cloud()
