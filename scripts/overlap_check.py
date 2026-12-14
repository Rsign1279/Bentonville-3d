"""Evaluate exposure to coplanar geometry between distinct structure meshes."""
import json
from coverage import complete_model
from pathlib import Path
import geopandas as gpd
import shapely as sh
import numpy as np

df=complete_model()
g=df.geometry.array
a,b=sh.STRtree(g).query(g,predicate='intersects')
a,b=a[a<b],b[a<b]
inter=sh.intersection(g[a],g[b])
edge=sh.length(sh.intersection(sh.boundary(g[a]),sh.boundary(g[b])))
area=sh.area(inter)
top=np.abs(df.top_z.values[a]-df.top_z.values[b])
base=np.abs(df.base_z.values[a]-df.base_z.values[b])
shared=(edge>.05)&(df.top_z.values[a]>df.base_z.values[b])&(df.top_z.values[b]>df.base_z.values[a])
positive=area>.001
report=dict(intersecting_pairs=len(a),shared_wall_pairs=int(shared.sum()),
            shared_wall_m=float(edge[shared].sum()),positive_area_pairs=int(positive.sum()),
            sum_area_m2=float(area.sum()),same_nominal_top_within_1cm=int((positive&(top<.01)).sum()),
            same_nominal_base_within_1cm=int((positive&(base<.01)).sum()),
            overlap_pairs=[dict(a=df.identifier.iloc[i],b=df.identifier.iloc[j],m2=round(float(k),3))
                         for i,j,k in zip(a[positive],b[positive],area[positive])])
Path('reports/overlap.json').write_text(json.dumps(report,indent=2)+'\n')
print({k:v for k,v in report.items() if k!='overlap_pairs'})
