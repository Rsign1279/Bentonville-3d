"""Mapped streetside details and NAIP vehicle observations, local ENU metres."""
from collections import Counter
from pathlib import Path
import json
import geopandas as gpd
import numpy as np
import osmium
import shapely as sh
from shapely.affinity import rotate, translate
import trimesh

from georef import utm
from ground import ground
from limits import limits, ORIGIN
from paving import routes
from realtime_check import topology
from street_assets import Assembly, tangent, template

STEEL, RED, WHITE, DARK, BLUE, CONCRETE, TIMBER, RUBBER, GLASS, GREY, MAROON, SLATE, INK, YELLOW = range(14)
PALETTE = [
    ('Galvanized posts',[148,154,152]), ('Sign red',[202,34,36]),
    ('Reflector white',[238,237,223]), ('Black enamel',[43,49,48]),
    ('Trail blue',[31,104,133]), ('Site masonry',[155,148,130]),
    ('Fence timber',[139,113,83]), ('Tire rubber',[25,26,25]),
    ('Vehicle glazing',[48,67,77]), ('Vehicle silver',[168,173,170]),
    ('Vehicle cranberry',[144,47,50]), ('Vehicle blue',[51,89,136]),
    ('Vehicle graphite',[59,63,66]), ('Bollard yellow',[230,166,36])]

# Individual, manually read centres in local metres on the project's 2025
# aerial. Within each short row, x and colour are paired in west-to-east order.
# angle = body long axis measured CCW from east; direction is illustrative.
PARKED = [
    # Square, north side and south side. Angled stalls, no moving vehicles.
    (998,120,'ddwsdwdrww',[577.4,580.3,583.9,588,591.9,595,598.2,601.4,604.9,607.9]),
    (984,120,'wdwrrwwwdd',[582,585.3,588.7,592,595,598.3,601.6,605.6,608.3,611.1]),
    (934,120,'dwwdrdwdwd',[582.2,585.8,589.1,592,595.3,598.4,602.1,605,607.9,615.2]),
    (991,0,'wwdsdw',[502.5,508,515.7,522.4,533.3,540.9]),
    (931.4,0,'wwddrs',[513,518.4,524,532,538,546]),
    (921.6,0,'dsbdr',[518,524,532,538.7,544.3]),
    # Downtown lot east of the courthouse.
    (978,90,'wrdws',[733.5,736.2,739.2,741.8,744.6]),
    (964,90,'dddbrrwsddsd',[722,724.8,727.8,730.5,733.2,736,738.9,744.1,746.9,749.4,752.4,757.5]),
    (949.6,90,'wdsdwdsdrbdw',[711,713.6,716.3,719,722,724.3,727.4,741,744,746.9,749.5,752.8]),
    (935,90,'wrwsdwwwrwwr',[722.5,725.3,728,733.6,736.3,739.2,741.9,747,757.2,763.1,765.9,768.6]),
    # 8th Street district
    (213,90,'wwwdswr',[1094.5,1097,1099.5,1102.3,1105.2,1108.4,1113.5]),
    (211,90,'dsdswwd',[1143.2,1146,1148.5,1151.4,1155,1166.1,1171.5]),
    (199,90,'wswww',[1102.5,1105.1,1108.8,1118.6,1121.4]),
    (188,90,'dsdddwsr',[1103,1105.8,1108.5,1111.5,1114.2,1119.6,1136,1139]),
    # South campus
    (-1931,90,'dwsddwdrddw',[1153,1158.6,1161.5,1164,1169.3,1177.5,1180.5,1183.4,1186,1188.9,1194.5]),
    (-1943,90,'dswrwdwwwsdr',[1133.5,1136.3,1141.7,1144.4,1147,1150,1153,1161,1163.5,1166,1169.2,1177.3]),
    (-1963,90,'dsddwsddwwrwr',[1127.3,1130.3,1133,1136,1141.1,1144,1146.8,1149.2,1152.6,1163.2,1174,1177,1180]),
    # Northwest and southwest lots
    (1629,90,'dbssddwd',[ -658,-655.4,-652.4,-649.6,-646.8,-644,-641.6,-639]),
    (1627,90,'dsddwsdrr',[ -631,-628,-625,-621.9,-617,-614.3,-595,-592,-589.2]),
    (1609,90,'wsddswdd',[ -658.4,-656,-653.5,-650.8,-648,-645,-639.6,-631.4]),
    (1585,90,'wrdsdddrdw',[ -657.2,-654.4,-652,-649.3,-646.4,-643.5,-641,-638.2,-635.6,-632.5]),
    (-2568.8,90,'rwdddds',[ -2017.4,-2014.5,-2011.7,-2009,-2006.1,-2003.2,-1998.4]),
    (-2569.4,90,'wwsrsdwwdds',[ -1987,-1984.4,-1981.8,-1979.1,-1976.5,-1973.3,-1968.5,-1962.5,-1959.5,-1956.8,-1954.1]),
    (-2582.5,90,'ddwswwdwrdd',[ -2014.5,-2012.1,-2006.3,-2003.7,-2001.1,-1998.4,-1995.7,-1992.9,-1990.1,-1987.2,-1957.4])
]


def collect():
    city=limits()
    sh.prepare(city)
    lines,points=[],[]
    source=osmium.FileProcessor('raw/arkansas.osm.pbf').with_locations()
    factory=osmium.geom.WKBFactory()
    for obj in source.with_filter(osmium.filter.KeyFilter('barrier','traffic_sign')):
        if obj.is_node():
            is_speed=obj.tags.get('traffic_sign')=='maxspeed'
            if not is_speed and obj.tags.get('barrier')!='bollard':continue
            p=sh.Point(*utm(obj.location.lon,obj.location.lat))
            if not city.contains(p):continue
            points.append(('speed' if is_speed else 'bollard',p,dict(obj.tags)))
        if obj.is_way() and obj.tags.get('barrier') in ('wall','fence','retaining_wall'):
            if not obj.nodes or not -95<obj.nodes[0].lon<-94:continue
            try:
                path=sh.from_wkb(factory.create_linestring(obj))
            except RuntimeError:
                continue
            line=sh.transform(path,utm,interleaved=False)
            if not city.intersects(line):continue
            for part in sh.get_parts(line.intersection(city)):
                if part.geom_type=='LineString' and part.length>.1:
                    lines.append((part,dict(obj.tags)))
    pois=gpd.read_parquet('derived/pois.parquet')
    reserved=set(json.loads(Path('reports/bcc_site.json').read_text())['amenity_ids'])
    for row in pois.itertuples():
        if row.osm_id in reserved:continue
        t=json.loads(row.tags)
        if t.get('indoor')=='yes':continue
        kind=row.highway if row.highway in ('stop','give_way','street_lamp','bus_stop') else row.amenity
        if kind in ('stop','give_way','street_lamp','bus_stop','bicycle_repair_station','drinking_water') or (
                kind=='bicycle_parking' and t.get('bicycle_parking')=='rack'):
            points.append((kind,row.geometry,t))
    return lines,points


class Fixtures(Assembly):
    def emit(self,v,f,m):
        self.vertices.append(v)
        self.faces.append(np.asarray(f)+self.n)
        self.material.append(np.broadcast_to(m,(len(f),)))
        self.n+=len(v)

    def fences(self,lines):
        box,faces=template('box')
        visited=set()
        segments=set()
        metres=0
        for path,t in lines:
            fence=t['barrier']=='fence'
            try:height=float(t.get('height',''))
            except ValueError:height=1.45 if fence else 1.0
            height=np.clip(height,.3,3.5)
            wood=t.get('material')=='wood' or t.get('fence_type')=='wood'
            panel=TIMBER if wood else DARK
            xy=np.asarray(path.segmentize(12.6).coords)
            z=ground(*xy.T,self.pitch)-350
            xy=xy-ORIGIN[:2]
            for a,b,lo,hi in zip(xy,xy[1:],z,z[1:]):
                length=np.linalg.norm(b-a)
                key=tuple(sorted([tuple(a),tuple(b)]))
                if length<.04 or key in segments:continue
                segments.add(key)
                metres+=length
                normal=np.array([a[1]-b[1],b[0]-a[0]])/length
                uv=(a+b)/2+np.outer(box[:,0],b-a)
                gz=(lo+hi)/2+box[:,0]*(hi-lo)
                def bar(bottom,top,width,mat):
                    pos=uv+np.outer(box[:,1]*width,normal)
                    self.emit(np.c_[pos,gz+np.where(box[:,2]>0,top,bottom)],faces,mat)
                if not fence:
                    bar(-.40,height,.28,CONCRETE)
                elif wood:
                    bar(-.34,height,.075,panel)
                else:
                    for level in (.28,.91):
                        bar(level*height-.04,level*height+.04,.065,panel)
                if fence:
                    for p,h in ((a,lo),(b,hi)):
                        if tuple(p) in visited:continue
                        visited.add(tuple(p))
                        self.emit(box*[.115,.115,height+.48]+[*p,h+height/2-.16],faces,panel)
        return round(metres,2)

    def plate(self,n,r,angle,depth,mat):
        # Face toward -Y in the local post basis.
        p=trimesh.creation.cylinder(radius=r,height=.025,sections=n)
        p.apply_transform(trimesh.transformations.rotation_matrix(angle,[0,0,1]))
        v=np.asarray(p.vertices)[:,[0,2,1]]*[1,-1,1]+[0,depth,2.36]
        self.emit(v@self.basis+self.origin-ORIGIN,np.asarray(p.faces),mat)

    def glyphs(self,text,w,h,y,mat):
        # Simple stroke lettering. Separate strokes keep edges manifold.
        strokes=[(0,1,.97,.18),(1,.5,.24,.8),(1,-.5,.24,.8),(0,-1,.97,.18),
                 (-1,-.5,.24,.8),(-1,.5,.24,.8),(0,0,.97,.18),(0,0,.24,1.8),
                 (-1,0,.24,1.8),(1,0,.24,1.8)]
        glyph={'S':'05623','T':'07','O':'0389','P':'0186','0':'0389',
               '2':'01643','3':'0936','4':'569','5':'05623','6':'08623','7':'09'}
        for i,c in enumerate(text):
            for j in glyph[c]:
                a,b,u,v=strokes[int(j)]
                if j=='6' and '8' in glyph[c]:a,u=.23,.78
                if j=='6' and '9' in glyph[c]:a,u=-.23,.78
                self.box(((i-(len(text)-1)/2)*w*1.29+a*w*.42,y,2.36+b*h*.43),
                         (u*w,.013,v*h*.43),mat)

    def sign(self,kind,mph=None):
        self.post(0,0,2.5,(.069,.069),STEEL,'box')
        if kind=='stop':
            self.plate(8,.408,np.pi/8,-.042,WHITE)
            self.plate(8,.38,np.pi/8,-.057,RED)
            self.glyphs('STOP',.114,.204,-.074,WHITE)
        elif kind=='give_way':
            self.plate(3,.535,-np.pi/2,-.042,RED)
            self.plate(3,.38,-np.pi/2,-.057,WHITE)
        elif kind=='speed':
            self.box((0,-.043,2.36),(.624,.024,.79),DARK)
            self.box((0,-.057,2.36),(.59,.017,.75),WHITE)
            self.glyphs(mph,.185,.39,-.070,DARK)
        else:
            self.box((0,-.043,2.36),(.43,.027,.62),BLUE)
            self.box((0,-.057,2.38),(.29,.018,.30),WHITE)
            self.box((0,-.068,2.415),(.25,.012,.135),BLUE)
            for x in (-.095,.095):self.box((x,-.066,2.22),(.052,.016,.073),WHITE)

    def fixture(self,kind):
        if kind=='bollard':
            self.post(0,0,.99,(.115,.115),DARK)
            self.box((0,0,.84),(.12,.12,.093),YELLOW)
        elif kind=='bicycle_parking':
            for x in np.linspace(-.9,.9,7):
                self.post(x,0,.71,(.042,.052),STEEL,'box')
            for z in (.29,.708): self.box((0,0,z),(1.86,.063,.06),DARK)
        elif kind=='drinking_water':
            self.post(0,0,.923,(.26,.26),DARK)
            self.add('cylinder',(0,-.073,.944),(.41,.41,.105),STEEL)
            self.box((0,-.212,1.012),(.06,.073,.07),DARK)
        else:
            self.post(0,0,1.38,(.195,.182),BLUE,'box')
            self.box((0,0,1.387),(.24,.22,.056),STEEL)
            for x in (-.08,.08):
                self.box((x,-.097,1.27),(.044,.65,.052),DARK)
                self.box((x,-.4,1.314),(.04,.052,.056),STEEL)
            self.box((0,-.092,.86),(.082,.022,.26),WHITE)

    def vehicle(self,paint):
        # Chamfered lower body with a narrow roof and slanted glazing.
        rim=np.array([[-.84,-1],[.84,-1],[1,-.74],[1,.74],
                      [.84,1],[-.84,1],[-1,.74],[-1,-.74]])
        rings=[(0,2.10,.835,.18),(0,2.19,.9,.63),(0,2.10,.86,.83),
               (0,1.49,.824,.88),(-.15,1.01,.695,1.375),(-.15,.96,.66,1.435)]
        verts=np.vstack([np.c_[rim*[x,y]+[off,0],np.full(8,z)] for off,x,y,z in rings])
        faces=[];colors=[]
        for i,mat in enumerate([paint,paint,paint,GLASS,paint]):
            for j in range(8):
                a,b=8*i+j,8*i+(j+1)%8
                faces.extend([(a,b,b+8),(b+8,a+8,a)])
                colors.extend([mat]*2)
        for j in range(1,7):
            faces.extend([(0,j+1,j),(40,40+j,41+j)])
            colors.extend([RUBBER,paint])
        self.emit(verts@self.basis+self.origin-ORIGIN,faces,colors)
        wheel=trimesh.creation.cylinder(radius=.321,height=.22,sections=6)
        # Vertical axle cross-section has a flat contact patch.
        for x in (-1.375,1.375):
            for y in (-.807,.807):
                tire=np.asarray(wheel.vertices)[:,[0,2,1]]*[1,-1,1]+[x,y,.264]
                self.emit(tire@self.basis+self.origin-ORIGIN,np.asarray(wheel.faces),RUBBER)
        for x,c in ((-2.17,RED),(2.17,WHITE)):
            for y in (-.54,.54):self.box((x,y,.637),(.086,.235,.106),c)

    def cars(self,buildings,motor):
        paint={'w':WHITE,'s':GREY,'d':INK,'r':MAROON,'b':SLATE}
        # Earlier explicit ADOP observations have priority when a bay
        # changed occupancy between the two flights. Reserve the full BCC
        # site, whose independently modelled vehicles have their own census.
        from markings import PARK
        def envelope(x,y,a,l,w):
            return translate(rotate(sh.box(-l/2,-w/2,l/2,w/2),a),x,y)
        prior=[envelope(x,y,a,l,w+.12) for a,l,w,pts in PARK for x,y,_ in pts]
        bcc=json.loads(Path('reports/bcc_site.json').read_text())
        prior.append(translate(sh.box(*bcc['adop_window_epsg26915']),-ORIGIN[0],-ORIGIN[1]))
        occupied=sh.STRtree(prior)
        with np.load('derived/current_trees.npz') as data:
            trunks=sh.STRtree(sh.points(data['v'][:,:2]))
        kept=[]
        centres=[]
        omitted=Counter()
        for y,angle,colors,xs in PARKED:
            assert len(xs)==len(colors)
            for x,c in zip(xs,colors):
                xyz=np.array((x,y))+ORIGIN[:2]
                pos=sh.Point(xyz)
                zone=envelope(x,y,angle,4.43,1.84)
                if len(occupied.query(zone,predicate='intersects')):
                    omitted['previous_vehicle_or_reserved_site']+=1;continue
                if len(trunks.query(zone,predicate='intersects')):
                    omitted['trunk']+=1;continue
                if len(buildings.query(pos.buffer(2.42),predicate='intersects')):
                    omitted['building']+=1;continue
                if any(zone.intersects(g) for g in kept):
                    omitted['another_car']+=1;continue
                kept.append(zone)
                axis=np.array([np.cos(np.radians(angle)),np.sin(np.radians(angle))])
                self.locate(xyz,axis)
                start=len(self.vertices)
                self.vehicle(paint[c])
                # The raster is a mix of spaces on terrain and ones beside
                # modelled road decks. Match road grade only inside a deck.
                grade=.062 if len(motor.query(pos,predicate='intersects')) else 0
                for v in self.vertices[start:]:
                    v[:,2]+=ground(*(v[:,:2]+ORIGIN[:2]).T,self.pitch)-self.origin[2]+grade
                centres.append([x,y,angle,c])
        assert not occupied.query(kept,predicate='intersects').size
        i,j=sh.STRtree(kept).query(kept,predicate='intersects')
        assert (i==j).all() and len(i)==len(centres)
        return centres,omitted


def build(pitch,lines,points,roads,building):
    mesh=Fixtures(pitch)
    counts=Counter()
    lights=[]
    motor=roads[roads.deck=='road'].reset_index(drop=True)
    decks=sh.STRtree(sh.buffer(motor.geometry.array,motor.width_m.values/2))
    metres=mesh.fences(lines)
    for kind,p,t in points:
        xy=np.array(p.coords[0])
        if kind=='street_lamp':
            centre=np.r_[xy,float(ground(*xy,pitch))+5.34]-ORIGIN
            lights.append(centre.round(4).tolist())
            continue
        if kind in ('stop','give_way'):
            if t.get('direction') not in ('forward','backward'):continue
            candidates=motor.iloc[motor.sindex.query(p,predicate='intersects')]
            if not len(candidates):continue
            vec=np.array([tangent(g,p) for g in candidates.geometry])
            if np.min(vec@vec[0])<.965:continue
            direction=vec[0]*(1 if t['direction']=='forward' else -1)
            axis=direction[::-1]*[1,-1]
            xy+=axis*(candidates.width_m.max()/2+.55)
            if len(decks.query(sh.Point(xy),predicate='intersects')):continue
        elif kind=='speed':
            # Prefer an explicit face bearing. Reject centerline-only or
            # anomalous speed posts where actual placement is unresolved.
            try:bearing=float(t.get('direction',''))
            except ValueError:continue
            if not 0<=bearing<360 or len(decks.query(p,predicate='intersects')):continue
            axis=np.array([-np.cos(np.radians(bearing)),np.sin(np.radians(bearing))])
        else:
            if kind=='bus_stop' and len(decks.query(p,predicate='intersects')):continue
            line=motor.geometry.iloc[motor.sindex.nearest(p,return_all=False)[1,0]]
            axis=tangent(line,p)
            if np.dot(np.array(line.interpolate(line.project(p)).coords[0])-xy,[-axis[1],axis[0]])>0:axis=-axis
        if len(building.query(sh.Point(xy),predicate='intersects')):continue
        mesh.locate(xy,axis)
        if kind in ('stop','give_way','speed','bus_stop'):
            mesh.sign(kind,t.get('maxspeed','').split(' ')[0])
        else:mesh.fixture(kind)
        counts[kind]+=1
    cars,omitted=mesh.cars(building,decks)
    counts['parked_cars']=len(cars)
    v=np.vstack(mesh.vertices).astype('f')
    f=np.vstack(mesh.faces).astype('i')
    mat=np.concatenate(mesh.material).astype('uint8')
    print(pitch,counts,len(f),len(v),flush=True)
    solids=topology(v,f)
    assert solids==len(mesh.faces)
    assert len(f)<=175000
    idv=np.unique(v,axis=0,return_inverse=True)[1].ravel()
    assert len(np.unique(np.sort(idv[f],axis=1),axis=0))==len(f)
    key='streetscape'+('8' if pitch==8 else '')
    names,colors=zip(*PALETTE)
    np.savez_compressed('derived/'+key+'.npz',v=v,f=f,mat=mat,
                        colors=np.asarray(colors,'uint8'),names=np.asarray(names))
    from depth import read
    vv,ff,mm,nn,cc=read(key)
    assert np.array_equal(v,vv) and np.array_equal(f,ff) and np.array_equal(mat,mm)
    return dict(counts=counts,excluded_cars=omitted,barrier_segments=len(lines),barrier_run_m=metres,
                vertices=len(v),faces=len(f),closed_positive_solids=solids,
                estimated_glb_geometry_bytes=len(v)*12+len(f)*6),lights,cars


if __name__=='__main__':
    lines,points=collect()
    roads=routes()
    building=sh.STRtree(gpd.read_parquet('derived/modeled.parquet').geometry.array)
    report={}
    for pitch in (32,8):
        info,lights,cars=build(pitch,lines,points,roads,building)
        report[str(pitch)]=info
        report['lights' if pitch==32 else 'lights8']=lights
        report['vehicles_local_e_n_deg_paint']=cars
    assert report['32']['counts']==report['8']['counts']
    assert len(report['lights'])==len(report['lights8'])
    assert np.array_equal(np.asarray(report['lights'])[:,:2],np.asarray(report['lights8'])[:,:2])
    for lights,pitch in [('lights',32),('lights8',8)]:
        xyz=np.asarray(report[lights])+ORIGIN
        assert np.allclose(ground(*xyz[:,:2].T,pitch)+5.34,xyz[:,2],atol=.0003,rtol=0)
    Path('reports/streetscape.json').write_text(json.dumps(report,indent=2)+'\n')
