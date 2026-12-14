"""Plot an annotated USGS/USDA reference map for each camera target."""
from pathlib import Path
import json
from coverage import complete_model
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import geopandas as gpd
import shapely as sh
from PIL import Image

from limits import ORIGIN

BASE=Path('derived/references')
OUT=Path('gallery/maps')
OUT.mkdir(parents=True,exist_ok=True)

def main():
    references={r['id']:r for r in json.loads((BASE/'index.json').read_text())}
    df=gpd.read_parquet('derived/buildings.parquet')
    model=complete_model()
    gaps=df[~df.identifier.isin(model.identifier)]
    sites={s['id']:s for s in json.loads(Path('derived/landmarks.json').read_text())}
    for key,ref in references.items():
        x0,y0,x1,y1=ref['bounds']
        x,y=sites[key]['x'],sites[key]['y']
        assert x0<x<x1 and y0<y<y1
        fig=plt.figure(figsize=(6.4,6.4),dpi=100)
        ax=fig.add_axes([0,0,1,1])
        ax.set_axis_off()
        with Image.open(BASE/(key+'.jpg')) as im:
            ax.imshow(im,extent=(x0,x1,y0,y1))
        for layer,color in [(model,'#75f5ee'),(gaps,'#ff9e50')]:
            area=layer.geometry.iloc[layer.sindex.query(sh.box(x0,y0,x1,y1),predicate='intersects')]
            if len(area)>0:area.boundary.plot(ax=ax,color=color,alpha=.87,lw=.68)
        stroke=[pe.withStroke(linewidth=3,foreground='#132621')]
        ax.scatter([x],[y],s=300,edgecolor='white',facecolors='none',linewidth=1.5,path_effects=stroke)
        ax.scatter([x],[y],s=6,c='white',path_effects=stroke)
        ax.plot([x0+15,x0+65],[y0+17]*2,color='white',lw=2,path_effects=stroke)
        ax.text(x0+40,y0+22,'50 m',color='white',size=10,va='bottom',ha='center',path_effects=stroke)
        ax.text(x1-20,y1-17,'N',color='white',size=10,ha='center',va='top',path_effects=stroke)
        ax.annotate('',(x1-20,y1-7),(x1-20,y1-17),arrowprops=dict(facecolor='white',edgecolor='#152723',width=2,headwidth=8,headlength=7))
        ax.text(x1-16,y0+16,'USDA · USGS   NAIP 2023',color='white',size=8,ha='right',path_effects=stroke)
        ax.set_xlim(x0,x1)
        ax.set_ylim(y0,y1)
        fig.savefig(OUT/(key+'.jpg'),pil_kwargs={'quality':93})
        plt.close(fig)
    print('REFERENCE MAPS',len(references))

if __name__=='__main__': main()
