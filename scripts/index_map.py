"""Draw a municipal vector index for the field checks."""
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from limits import limits
from matplotlib.ticker import FuncFormatter

city = limits()
roads = gpd.read_parquet('derived/centerlines.parquet').clip(city)
paths = gpd.read_parquet('derived/trails.parquet').clip(city)
trails = paths[paths.trltyptxt.str.contains('Trail',na=False)]
fig, ax = plt.subplots(figsize=(7.2,8.8))
fig.patch.set_facecolor('#f6f3eb')
ax.set_facecolor('#f6f3eb')
gpd.GeoSeries([city]).plot(ax=ax,color='#dfe7df',edgecolor='#344d49',linewidth=0.8)
roads.plot(ax=ax,color='#496469',linewidth=0.36)
trails.plot(ax=ax,color='#a94a21',linewidth=0.48)
ax.set_xlim(380400,397000)
ax.set_ylim(4012700,4033800)
ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_: f'{x/1000:g}'))
ax.yaxis.set_major_formatter(FuncFormatter(lambda y,_: f'{y/1000:g}'))
ax.tick_params(labelsize=8,colors='#526262',length=0,pad=6)
for spine in ax.spines.values(): spine.set_visible(False)
ax.grid(True,color='#78897b',alpha=0.24,lw=0.45)
ax.set_title('Bentonville   /   Arkansas',loc='left',fontweight='bold',color='#1c383c',fontsize=20,pad=24)
ax.text(0,1.013,'CITY LIMITS     +     STREETS     +     TRAILS',transform=ax.transAxes,color='#a94a21',fontsize=8)
ax.text(0,-.061,'City of Bentonville GIS      /      NAD83 · UTM 15N      /      grid in kilometres',transform=ax.transAxes,color='#344d49',fontsize=8)
ax.plot([381000,383000],[4032700]*2,lw=2,color='#344d49')
ax.text(382000,4032900,'2 km',ha='center',color='#344d49',fontsize=9)
fig.savefig('reports/index.png',bbox_inches='tight',dpi=160,pad_inches=.32)
