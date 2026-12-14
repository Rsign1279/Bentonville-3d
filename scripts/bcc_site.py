"""Construct the mapped grounds surrounding Bentonville Community Center.

All hand traces are image coordinates from the BCC window in the 2023 ADOP
mosaic. See docs/bcc_site.md for the source, interpretation and limitations.
"""
from collections import Counter
import json
from pathlib import Path
import geopandas as gpd
import numpy as np
import shapely as sh
from scipy.spatial import cKDTree
from ground import ground
from limits import ORIGIN as REFERENCE
ORIGIN=np.asarray(REFERENCE)
from markings import Builder, COLORS, NAMES
from paving import triangulate, load_surface
from realtime_check import topology

# West, south, east, north bounds in EPSG 26915. Image size 1063 by 1500.
WINDOW = (389840, 4021080, 390180, 4021560)
FINISH = {
    'Parking surface': '50535a', 'Plaza concrete': 'cfc7b4',
    'Curb edge': 'd2cdbb', 'Island soil': 'a39477', 'Grass bed': '7b9658',
    'Dark steel': '323f46', 'Stainless steel': 'bcc2c6', 'Tennis net': '28362e',
    'Tennis blue': '4c7693', 'Tennis green': '7f9d73', 'Ball court screen': '234237',
    'Wood': '9c7552', 'Hydration station': '24758c', 'Bike station': 'cf5f2e',
    'Bark': '72543e', 'Shade green': '3b572e', 'Leaf green': '567d3a', 'Tip green':'76914b',
    'Topiary': '36583f', 'Bus stop blue':'305582', 'Sign face':'e2eadf', 'Book return':'2c6d6d',
}
LABELS = NAMES + list(FINISH)
PALETTE = np.vstack([COLORS, [list(bytes.fromhex(v)) for v in FINISH.values()]]).astype('uint8')


def mapxy(points):
    """ADOP image edge coordinates to world X,Y relative to the Blender origin."""
    return np.array([389840,4021560])-ORIGIN[:2]+np.asarray(points)*[340/1063,-.32]


def unit(delta):
    return delta / np.linalg.norm(delta)


def sidestep(v):
    return np.array([-v[1], v[0]])


def material(name):
    return LABELS.index(name) if isinstance(name,str) else name


def plate(a,b,width):
    axis=unit(b-a)
    v=sidestep(axis)*width*.5
    return sh.Polygon([a+v,a-v,b-v,b+v])


# Tread outlines and island ends, traced from the registered aerial.
PARKING = [
    [(684,439),(706,392),(722,344),(757,350),(793,369),(827,394),
     (859,440),(883,484),(901,520),(917,565),(928,607),(932,639),
     (808,647),(802,596),(784,554),(761,518),(731,476)],
    [(809,709),(931,722),(927,771),(911,827),(888,875),(858,921),(814,964),
     (769,1004),(718,1030),(665,1048),(615,1061),(563,1066),(516,1065),
     (458,1059),(402,1048),(360,1031),(316,1004),(276,971),(239,927),
     (214,883),(275,845),(310,826),(344,864),(388,904),(443,925),(502,937),
     (559,937),(614,931),(678,910),(726,880),(765,837),(792,783),(804,743)],
    [(812,1053),(898,956),(935,983),(961,1011),(962,1051),(933,1083),
     (868,1140),(825,1124),(799,1137),(777,1098)],
    [(596,235),(602,207),(618,192),(649,198),(656,181),(726,207),
     (720,225),(747,247),(748,272),(729,292),(713,277),(655,247),(632,244)],
]
ISLANDS = [
    ((267,892),(295,875),6.5), ((287,932),(306,913),6.5),
    ((330,917),(338,906),6), ((346,942),(352,931),5.5),
    ((474,1011),(477,991),8.0), ((533,1017),(534,988),7),
    ((536,1053),(538,1044),7), ((496,960),(497,946),6),
    ((661,978),(668,999),6), ((643,931),(646,938),6),
    ((815,950),(831,961),8), ((858,887),(880,908),7),
    ((919,1011),(945,1032),8), ((836,1099),(842,1113),6),
    ((830,844),(857,859),6), ((893,850),(909,857),7),
    ((837,492),(852,483),6), ((856,529),(872,519),6),
    ((818,441),(828,434),6), ((806,497),(817,488),6),
    ((709,387),(714,371),5.5), ((740,347),(749,351),5),
    ((717,255),(712,270),6), ((630,225),(627,237),5.8),
]
MEDIAN = [(720,676),(730,663),(746,658),(807,655),(810,702),(746,695),(732,691)]
BED = [(777,542),(798,588),(805,643),(736,651),(721,660),(705,660),(707,630),
       (717,603),(732,580),(749,560)]
BED_S = [(704,692),(722,690),(749,700),(798,707),(789,754),(767,807),(751,829),
         (735,807),(716,770),(704,726)]
FORECOURT = [(649,615),(691,619),(684,653),(683,686),(688,737),(655,736),
             (655,725),(666,723),(667,659),(659,653),(661,631),(649,627)]
# Each chord along a visible rank, its adjacent observed stripe endpoints and count.
RANKS = [
    ((347,993),(390,1017),(-9,15),6), ((401,1021),(464,1038),(-5,17),9),
    ((365,940),(408,962),(-9,16),7),((408,962),(474,983),(-5,17),8),
    ((352,983),(403,1007),(8,-16),7), ((407,1008),(470,1025),(5,-16),8),
    ((381,900),(425,920),(-7,16),6),((433,924),(480,937),(-5,17),7),
    ((540,947),(625,939),(2,16),11), ((544,990),(635,978),(2,17),11),
    ((545,1021),(641,1007),(-2,-16),12), ((550,1040),(641,1029),(2,17),11),
    ((660,930),(710,902),(8,15),8), ((675,969),(741,930),(8,15),9),
    ((687,1001),(759,959),(-9,-15),10), ((711,1012),(769,981),(8,13),8),
    ((229,873),(281,841),(9,14),8),((239,915),(285,887),(9,14),7),
    ((781,1100),(809,1131),(13,-10),6),((859,1131),(938,1062),(-12,-12),13),
    ((792,1074),(858,1014),(12,13),11),((882,970),(924,1005),(-12,12),8),
    ((659,184),(719,204),(-6,17),8),((647,242),(704,260),(5,-16),8),
]
# Individual vehicle centers from the 2023 ADOP, grouped by common bearing.
# Finish codes use the palette in markings.py.
CARS=[
    (-3,[(814,628,3),(813,616,2),(809,590,2),(805,580,3),(802,571,2),
         (874,620,2),(873,611,3),(872,602,2),(870,591,4),(869,580,2),(866,569,5),
         (861,551,6),(860,543,5),(918,624,2),(911,593,2),(908,575,4),(904,557,3)]),
    (23,[(853,510,2),(848,496,3),(843,490,2),(838,478,3),(832,466,2),(827,458,2),
         (804,472,3),(797,462,2),(792,454,5),(786,445,3),(776,434,2),(769,425,3),
         (882,500,2),(877,489,2),(873,474,3),(868,465,3),(858,450,4),(850,434,2)]),
    (55,[(737,456,3),(730,451,2),(721,446,5),(711,441,2),(699,432,3),
         (710,398,2),(719,401,3),(745,391,2),(759,401,4),(827,409,3),
         (811,395,4),(787,380,2),(776,372,2),(765,364,4)]),
    (1,[(818,717,3),(820,731,2),(820,741,2),(816,752,2),
        (813,763,3),(811,774,2),(807,784,2),(804,795,4),
        (856,742,2),(855,752,3),(853,764,2),(850,774,3),(846,784,2),(841,793,3),
        (879,725,2),(875,737,2),(872,751,3),(868,764,2),(865,777,2),(860,789,5),
        (920,730,2),(917,744,2),(912,759,2),(909,772,4),(907,788,2)]),
    (-30,[(794,812,3),(790,821,2),(784,830,2),(779,840,2),(773,849,3),
          (828,819,4),(822,832,2),(818,839,2),(812,847,2),
          (852,810,3),(847,822,2),(840,833,2),(835,841,2),
          (902,818,3),(897,830,2),(892,843,2),(888,856,2),(876,884,2),
          (868,898,2),(856,904,2)]),
    (-53,[(742,889,3),(736,895,2),(728,901,2),(719,906,2),(711,910,2),
          (702,914,3),(695,918,3),(686,921,2),(679,925,2),(670,929,3),
          (773,916,2),(764,925,2),(754,932,2),(747,938,3),(737,944,2),
          (781,937,2),(767,947,2),(757,954,2),(746,963,2),(737,969,3)]),
]


class Site(Builder):
    def __init__(self,pitch):
        super().__init__(pitch)
        self.features=Counter()
        self.surface_errors=[]
        self.columns=[]
        self.spaces={}
        self.car_count=0

    def z(self,xy):
        return ground(*(xy+ORIGIN[:2]).T,self.pitch)-ORIGIN[2]

    def patch(self,polygon,top,bottom,color,kind):
        """Extrude the exact piecewise terrain drape, with closed sidewalls."""
        from shapely.affinity import translate
        polygon=sh.set_precision(sh.make_valid(polygon),.002)
        shapes=[p for p in sh.get_parts(polygon) if p.area>.002]
        if not shapes:return
        poly=translate(sh.multipolygons(shapes),*ORIGIN[:2])
        x,y=np.floor(np.asarray(poly.bounds[:2])/self.pitch)*self.pitch
        tri=triangulate(poly,x,y,self.lines)
        q,f,i,j,area,removed,_=load_surface([np.rint((tri-ORIGIN[:2])*1000)])
        n=len(q)
        h=self.z(q)
        v=np.vstack((np.c_[q,h+top],np.c_[q,h+bottom]))
        walls=np.column_stack((i,i+n,j+n,i,j+n,j)).reshape(-1,3)
        self.add(v,np.vstack((f,f[:,::-1]+n,walls)),material(color))
        sampled=v.astype('f')[f].astype(float).mean(1)
        self.surface_errors.append(float(np.max(np.abs(sampled[:,2]-self.z(sampled[:,:2])-top))))
        self.features[kind]+=len(shapes)
        self.spaces[kind]=round(self.spaces.get(kind,0.)+float(area),3)

    def pillar(self,xy,sizes,lo,hi,color,kind,angle=0,n=4,upper=1,base=None):
        """Capped shafts, planar boxes and tapered polyhedral branches."""
        if n==4:
            ring=np.array([[-1,-1],[1,-1],[1,1],[-1,1]],float)
        else:
            t=np.arange(n)*np.pi*2/n
            ring=np.c_[np.cos(t),np.sin(t)]
        c,s=np.cos(angle),np.sin(angle)
        delta=ring*sizes*.5 @ np.array([[c,s],[-s,c]])
        if base is None:base=float(self.z(xy))
        v=np.vstack((np.c_[xy+delta,np.full(n,base+lo)],np.c_[xy+delta*upper,np.full(n,base+hi)]))
        i=np.arange(n)
        j=(i+1)%n
        cap=np.array([[0,k,k+1] for k in range(1,n-1)])
        wall=np.column_stack([i,j,j+n,i,j+n,i+n]).reshape(-1,3)
        self.add(v,np.vstack([cap[:,::-1],wall,cap+n]),material(color))
        self.features[kind]+=1
        if lo<0:self.columns.append(float(np.min(self.z(v[:n,:2])-v[:n,2])))

    def rod(self,a,b,width,lo,hi,color,kind,base):
        d=b-a
        self.pillar((a+b)/2,[np.linalg.norm(d),width],lo,hi,color,kind,
                    angle=np.arctan2(d[1],d[0]),base=base)

    def save_site(self):
        suffix='8' if self.pitch==8 else ''
        path=Path('derived/bcc_site'+suffix+'.npz')
        v=np.concatenate(self.v).astype('f')
        f=np.concatenate(self.f).astype('i')
        used,mat=np.unique(np.concatenate(self.mat),return_inverse=True)
        out=dict(v=v,f=f,mat=mat.astype('i'),colors=PALETTE[used],names=np.asarray(LABELS)[used])
        np.savez_compressed(path,**out)
        dims=[]
        with np.load(path) as check:
            for k in out:assert np.array_equal(check[k],out[k])
            count=topology(check['v'],check['f'],dimensions=dims)
        assert min(self.columns)>0 and max(self.surface_errors)<.005
        assert max(self.contacts)<0
        return dict(posting_m=self.pitch,solids=count,triangles=len(f),vertices=len(v),
                    minimum_xyz_span_m=np.vstack(dims).min(0).tolist(),
                    maximum_surface_drape_error_m=max(self.surface_errors),
                    minimum_footing_embedment_m=min(self.columns),
                    wheel_count=len(self.contacts),highest_wheel_above_support_m=max(self.contacts),
                    features=dict(self.features),projected_areas_m2=self.spaces)


def courts(b,land):
    # Eight doubles courts. Their outer aprons are OSM polygons. Visible
    # center marks are traced separately on the blue portion of each court.
    centers=[(622.5,107),(680.5,107),(766.5,119.5),(823,118.5),
             (909,117.5),(966,117.5),(911,254.5),(968,254.5)]
    from shapely.affinity import translate
    for i,p in enumerate(centers):
        site=land.loc['w'+str(751973523+i)].geometry
        apron=translate(site,*-ORIGIN[:2])
        center=mapxy(p)
        assert apron.contains(sh.Point(center))
        b.patch(apron.buffer(-.035,join_style='mitre'),.037,-.095,'Tennis green','tennis aprons')
        a=np.array([.99996,.009]);u=unit(a)
        w=sidestep(u)
        def xy(x,y):return center+x*u+y*w
        footprint=plate(xy(0,-11.89),xy(0,11.89),10.97)
        assert apron.contains(footprint)
        b.patch(footprint,.056,.022,'Tennis blue','tennis courts')
        paint=[]
        for j in [-1,1]:
            for x in (j*5.46,j*4.11):paint.append(plate(xy(x,-11.88),xy(x,11.88),.068))
            paint.append(plate(xy(-5.48,j*11.85),xy(5.48,j*11.85),.082))
            paint.append(plate(xy(-4.11,j*6.40),xy(4.11,j*6.40),.065))
        paint.append(plate(xy(0,-6.4),xy(0,6.4),.06))
        b.patch(sh.union_all(paint),.063,.049,0,'tennis markings')
        base=float(b.z(center))
        for j in [-1,1]:
            b.pillar(xy(6.4*j,0),.105,-.48,1.22,'Dark steel','net posts',n=8,base=base)
        b.rod(xy(-6.46,0),xy(6.46,0),.033,1.065,1.12,0,'net tape',base)
        for h in np.arange(.185,1.04,.119):
            b.rod(xy(-6.42,0),xy(6.42,0),.016,h,h+.013,'Tennis net','net strands',base)
        for x in np.linspace(-6.24,6.24,79):
            b.pillar(xy(x,0),.014,.177,1.09,'Tennis net','net strands',base=base)


def parking(b,building,trees):
    import rasterio as rio
    from shapely.affinity import translate
    bb=translate(building,*-ORIGIN[:2]).buffer(-.12)
    decks=sh.union_all([sh.Polygon(mapxy(p)) for p in PARKING])
    b.patch(decks,.078,-.12,'Parking surface','parking decks')
    rims=[]
    for p,q,r in ISLANDS:
        shape=sh.LineString(mapxy([p,q])).buffer(r*.32,quad_segs=5)
        b.patch(shape,.225,-.14,'Curb edge','island curbs')
        b.patch(shape.buffer(-.22),.242,.198,'Island soil','island beds')
        rims.append(shape)
    for points in [MEDIAN,BED,BED_S]:
        shape=sh.Polygon(mapxy(points))
        assert shape.is_valid
        b.patch(shape,.213,-.17,'Curb edge','landscape curbs')
        b.patch(shape.buffer(-.185),.228,.192,'Grass bed','landscaped medians')
        rims.append(shape)
    plaza=sh.Polygon(mapxy(FORECOURT)).difference(bb)
    b.patch(plaza,.167,-.16,'Plaza concrete','entry plaza')
    # Broad median paths and curved bypass around the main entrance.
    bypass=sh.LineString(mapxy([(768,528),(752,541),(731,564),(711,594),(696,633),
                              (691,673),(694,712),(703,748),(721,789),(754,835)]))
    b.patch(bypass.buffer(2.10,quad_segs=4),.10,-.175,'Parking surface','curved loading lane')
    for points in [[(667,677),(720,676),(733,655),(805,650),(945,641)],
                   [(721,677),(730,695),(800,703),(933,716)]]:
        b.patch(sh.LineString(mapxy(points)).buffer(1.24,quad_segs=4),
                .173 if len(points)==5 else .177,-.12,'Plaza concrete','plaza footways')
    barrier=sh.union_all(rims)
    canvas=decks.buffer(-.065).difference(barrier.buffer(.035))
    stripes=[]
    for p,q,off,count in RANKS:
        for start in np.linspace(p,q,count):
            stripe=plate(mapxy(start),mapxy(start+off),.105)
            for sub in sh.get_parts(stripe.intersection(canvas)):
                if sub.area>.29:stripes.append(sub)
    b.patch(sh.union_all(stripes),.088,.072,0,'parking stripes')
    with rio.open('derived/ortho.tif') as img:
        w=rio.windows.from_bounds(*WINDOW,img.transform)
        rgb=img.read(window=w,out_shape=(3,1500,1063)).transpose(1,2,0)
    ht=json.loads(Path('reports/markings.json').read_text())['height_m']
    zones=[]
    for angle,row in CARS:
        theta=np.radians(angle)
        u=np.array([np.cos(theta),np.sin(theta)])
        for x,y,color in row:
            p=mapxy([x,y])
            patch=rgb[y-3:y+4,x-4:x+5].astype(float)
            # Require a local dark/light vehicle signature or strong body color.
            bright=patch.mean(2)
            if (bright.min()>59 and bright.max()<178 and np.ptp(patch,axis=2).max()<57):continue
            env=plate(p-u*2.36,p+u*2.36,1.995)
            if not canvas.covers(env) or any(z.intersects(env) for z in zones):continue
            if trees.query(sh.Point(p),predicate='dwithin',distance=2.6).size:continue
            zones.append(env)
            b.vehicle(*p,angle,4.72,1.83,ht,color,lambda q:np.full(len(q),.078))
            b.features['observed parked vehicles']+=1
    return barrier


def amenities(b,poi,building):
    ids=[]
    def location(ident):
        key='n'+str(ident)
        ids.append(key)
        return np.asarray(poi.loc[key].geometry.coords)[0]-ORIGIN[:2]
    # Three mapped flagpoles at the median terminus. The aerial does
    # not resolve the flag designs, so only the fixed hardware is modeled.
    for ident in [8818391357,8818391358,8818391359]:
        p=location(ident)
        b.pillar(p,1.01,-.25,.265,'Plaza concrete','flagpole footing',n=16)
        b.pillar(p,.36,.225,.56,'Stainless steel','flagpole base',n=10,upper=.65)
        b.pillar(p,.175,.5,8.45,'Stainless steel','flagpole shaft',n=10,upper=.52)
        b.pillar(p,.18,8.43,8.56,'Stainless steel','flagpole finial',n=8,upper=.4)
    for ident in [12550738367,12550738368]:
        p=location(ident)
        b.pillar(p,.084,-.25,2.68,'Stainless steel','bus stop post',n=6)
        b.pillar(p+[0,.055],[.48,.04],2.04,2.74,'Bus stop blue','bus stop marker')
        b.pillar(p+[0,.078],[.411,.015],2.12,2.43,'Sign face','bus stop panel')
    for ident in [7850355420,8818391381,9520405553]:
        p=location(ident)
        b.pillar(p,.42,-.16,1.15,'Hydration station','water station',n=10,upper=.78)
        b.pillar(p,.56,1.12,1.19,'Stainless steel','water station bowl',n=12)
        b.pillar(p+[.205,0],.044,1.18,1.28,'Stainless steel','water station faucet',n=7)
        b.pillar(p+[.13,0],[.175,.04],1.25,1.29,'Stainless steel','water station spout')
    for ident in [8458722042,8458722043,8818391371,8818391372]:
        p=location(ident)
        base=float(b.z(p))
        for sign in (-1,1):
            b.pillar(p+[sign*.64,0],[.09,.53],-.215,.84,'Dark steel','picnic table legs',base=base)
            b.pillar(p+[sign*.64,0],[.11,1.67],.425,.51,'Dark steel','picnic seat frame',base=base)
            b.pillar(p+[0,sign*.687],[1.88,.32],.49,.579,'Wood','picnic bench',base=base)
        for step in np.arange(-2,3):
            b.pillar(p+[0,step*.158],[1.89,.147],.826,.896,'Wood','picnic table slats',base=base)
    p=location(13978503951)
    b.pillar(p,.38,-.17,.226,'Dark steel','cycle repair base',n=10)
    b.pillar(p,.146,.2,1.62,'Bike station','cycle repair column',n=10)
    b.pillar(p,[.12,.45],1.56,1.665,'Bike station','cycle repair beam')
    for sign in [-1,1]:
        b.pillar(p+[.16,.18*sign],[.43,.065],1.59,1.66,'Dark steel','cycle repair fork')
    # The public-library node falls on the registered exterior edge.
    # Offset by half the casing thickness toward the plaza.
    p=location(9251999989)+[.36,0]
    b.pillar(p,[.60,.98],-.134,1.3,'Book return','book return case')
    b.pillar(p,[.69,1.05],1.255,1.351,'Stainless steel','book return canopy')
    b.pillar(p+[.301,0],[.04,.77],.92,1.062,'Dark steel','book return slot')
    return ids


def site_cloud():
    import laspy
    import rasterio as rio
    # Reduce the two BCC point tiles to the site, in metre units. Keep
    # above-ground elevations only and avoid caching the raw returns.
    pts=[]
    with rio.open('derived/dem.tif') as src:
        dem=src.read(1,window=rio.windows.from_bounds(*WINDOW,src.transform))
    for x0 in [389000,390000]:
        path=Path('raw/bcc')/f'{x0}_4021000.laz'
        if not path.exists() or path.stat().st_size<1:
            raise FileNotFoundError(f"Run the BCC LiDAR acquisition first. Missing {path}")
        with laspy.open(path) as cloud:
            for batch in cloud.chunk_iterator(500000):
                x,y,z=map(np.asarray,(batch.x,batch.y,batch.z))
                mask=((x>=WINDOW[0])&(x<WINDOW[2])&(y>WINDOW[1])&(y<=WINDOW[3])&
                      ~np.isin(batch.classification,[7,18])&~np.asarray(batch.withheld,dtype=bool))
                if not mask.any():continue
                x,y,z=x[mask],y[mask],z[mask]
                heights=z-dem[(WINDOW[3]-y).astype(int),(x-WINDOW[0]).astype(int)]
                keep=heights>1.5
                pts.append(np.c_[x[keep]-ORIGIN[0],y[keep]-ORIGIN[1],heights[keep]])
    return np.vstack(pts)



def boundary_screens(b):
    # Windscreens at the north and south ends and court dividers. Cap
    # height and section thickness are representative construction details.
    for west,east,north,south in [(594,708,51,163),(736,850,62,175),
                                  (881,993,62,174),(882,993,199,312)]:
        for y in (north,south):
            p,q=mapxy([[west,y],[east,y]])
            b.patch(plate(p,q,.064),3.04,-.10,'Ball court screen','court end screens')
            for x in np.linspace(west,east,13):
                b.pillar(mapxy([x,y]),.098,-.19,3.12,'Dark steel','screen posts',n=6)
        for x in (west,(west+east)/2,east):
            for y,dy in [(north,1),(south,-1)]:
                p,q=mapxy([[x,y],[x,y+dy*37.]])
                b.patch(plate(p,q,.051),3.018,-.12,'Ball court screen','court side screens')

def play_area(b,land,points):
    from shapely.affinity import translate
    area=translate(land.loc['w751973532'].geometry,*-ORIGIN[:2])
    b.patch(area,.074,-.21,'Grass bed','playground turf')
    # Match four elevated features recognizable in the two orthoimages.
    # Their supports extend through the playground surface and enter terrain.
    cloud=cKDTree(points[:,:2])
    heights=[]
    for x,y,width,theta,material_name in [(95,927,4.4,.76,'Hydration station'),
          (103,936,4.1,.78,'Hydration station'),(130,943,3.50,.14,'Bus stop blue'),
          (151,949,3.68,.16,'Bus stop blue')]:
        p=mapxy([x,y])
        nearby=points[cloud.query_ball_point(p,width*.63)]
        nearby=nearby[(nearby[:,2]>2)&(nearby[:,2]<9)]
        if len(nearby)<6:continue
        h=float(np.quantile(nearby[:,2],.91))
        b.pillar(p,.186,-.32,h-.04,'Dark steel','playground canopy support',n=8)
        b.pillar(p,width,h-.52,h,material_name,'playground canopy',angle=theta,upper=.11)
        heights.append(round(h,2))
    return heights


def planting_candidates(buildings,points):
    """Associate municipal inventory trees with visible leaf-on canopy or shadows."""
    import rasterio as rio
    trees=gpd.read_parquet('derived/trees.parquet')
    rows=trees[trees.geometry.within(sh.box(*WINDOW))]
    observations=sh.get_coordinates(rows.geometry)
    centers=observations-ORIGIN[:2]
    # Estimate leaf-on crown radii from contiguous dark or green pixels in the July mosaic.
    with rio.open('derived/community_2025.tif') as src:
        assert src.crs.to_epsg()==26915 and src.res==(.6,.6)
        x,y=rio.transform.rowcol(src.transform,*observations.T)
        rgb=src.read().transpose(1,2,0).astype('i2')
    with rio.open('derived/dsm2015.tif') as cloud, rio.open('derived/dem.tif') as dem:
        assert cloud.transform==dem.transform
        win=rio.windows.from_bounds(*WINDOW,dem.transform).round_offsets().round_lengths()
        heights=cloud.read(1,window=win)-dem.read(1,window=win)
    base=np.load('derived/trees.npz')
    existing=cKDTree(base['v'][:,:2])
    # Estimate the fallback height/radius ratio from nearby modeled crowns.
    r,h=base['r'].ravel(),base['h'].ravel()
    sel=(np.linalg.norm(base['v'][:,:2]-[-993,-3685],axis=1)<900)&(r>1.5)&(r<4)
    ratio=np.median(h[sel]/r[sel])
    cloud=cKDTree(points[:,:2])
    radii=[]
    for r0,c0 in zip(x,y):
        crop=rgb[r0-5:r0+6,c0-5:c0+6]
        light=crop.mean(2)
        red,green,blue=crop.transpose(2,0,1)
        veg=(light<119)&(green>red-8)&(green>blue-6)
        bright=(green>red+2)&(green>blue+31)&(green<165)
        pixels=veg|bright
        if pixels[3:8,3:8].sum()<4 or light.std()<9:radii.append(0);continue
        radii.append(np.sqrt(pixels.sum()*.36/np.pi))
    trees_out=[]
    nearest=cKDTree(centers).query(centers,k=2)[0][:,1]
    for k,(xy,radius) in enumerate(zip(centers,radii)):
        if radius<1 or existing.query(xy)[0]<3.5:continue
        distance=buildings.distance(sh.Point(xy))
        radius=min(radius,nearest[k]*.45,distance-.18)
        if radius<.72:continue
        i=int(WINDOW[3]-observations[k,1])
        j=int(observations[k,0]-WINDOW[0])
        arr=heights[max(i-3,0):i+3,max(j-3,0):j+3]
        elev=arr[(arr>2.3)&(arr<16)]
        nearby=points[cloud.query_ball_point(xy,min(radius,2.55))]
        valid=nearby[(nearby[:,2]>1.6)&(nearby[:,2]<16)]
        if len(valid)>=5 and np.ptp(valid[:,2])>.42:
            height=float(np.quantile(valid[:,2],.96));source='USGS B24 returns'
        elif elev.size>=2 and np.ptp(elev)<5:
            height=np.percentile(elev,85); source='2015 returns'
        else:
            # Urban crown estimates based on aerial extent and the project
            # height/radius relationship. Disclose them as proxies.
            height=float(radius*ratio)
            source='canopy proxy'
        trees_out.append((xy,radius,height,source,int(rows.iloc[k].OBJECTID)))
    return trees_out


def landscaping(b,trees):
    from trimesh.creation import icosphere
    shell=icosphere(subdivisions=2 if b.pitch==8 else 1)
    branch=np.array(shell.vertices)
    tri=np.array(shell.faces)
    tree_ids=[]
    for pos,r,h,source,ident in trees:
        assert np.isfinite(h)
        b.pillar(pos,max(.13,r*.12),-.25,h*.68,'Bark','tree trunk',n=7,upper=.61)
        z=b.z(pos)
        for j in range(4):
            theta=j*np.pi*2/3+ident*.754
            dx,dy=np.array([np.cos(theta),np.sin(theta)])*r*(0 if j==3 else .332)
            rh=r*(.65 if j<3 else .57)
            half=h*(.236 if j<3 else .228)
            level=h*(.592 if j<3 else .772)
            delta=np.random.default_rng(ident*4+j).uniform(.79,1.13,(len(branch),1))
            tuft=branch*delta
            shape=tuft*np.array([rh,rh,half/tuft[:,2].max()])
            color='Tip green' if j==3 else ('Shade green' if j==0 else 'Leaf green')
            b.add(shape+[pos[0]+dx,pos[1]+dy,z+level],tri,material(color))
            b.features['tree crown lobes']+=1
        tree_ids.append(ident)
    return tree_ids


def main():
    from shapely.affinity import translate
    land=gpd.read_parquet('derived/landuse.parquet').set_index('osm_id')
    poi=gpd.read_parquet('derived/pois.parquet').set_index('osm_id')
    modeled=gpd.read_parquet('derived/modeled.parquet').set_index('identifier')
    building=modeled.loc['w751973534'].geometry
    geoms=modeled[modeled.geometry.intersects(sh.box(*WINDOW))].geometry
    points=site_cloud()
    trees=planting_candidates(translate(geoms.union_all(),*-ORIGIN[:2]),points)
    tree_index=sh.STRtree([sh.Point(p) for p,*_ in trees])
    stats=[]
    for pitch in [32,8]:
        b=Site(pitch)
        courts(b,land)
        boundary_screens(b)
        heights=play_area(b,land,points)
        parking(b,building,tree_index)
        ids=amenities(b,poi,building)
        municipal=landscaping(b,trees)
        stats.append(b.save_site())
        print(pitch,stats[-1]['triangles'],stats[-1]['solids'])
    report=dict(adop_window_epsg26915=WINDOW,adop_sample_pixels=[1063,1500],
                bcc_id='w751973534',court_ids=['w'+str(k) for k in range(751973523,751973531)],
                amenity_ids=ids,tree_object_ids=municipal,tree_height_sources=dict(Counter(t[3] for t in trees)),
                geometry=stats,playground_canopies_m=heights,cloud_returns_over_1_5m=len(points))
    print(report['tree_height_sources'],heights)
    Path('reports/bcc_site.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
