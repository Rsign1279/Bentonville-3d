"""Closed, indexed facade charts. NumPy only so Blender can use them too."""
import numpy as np

BAY, COURSE = 3.8, 3.3


def canvas(v,report):
    """Along-wall coordinate for a striped awning and its vertical valance."""
    start=np.array([553.832201,936.380731])
    axis=np.array([553.647750,961.789738])-start
    s=(v[:,:2]-start)@(axis/np.linalg.norm(axis))
    lo,hi=report['awning']['span_m']
    return np.column_stack([np.clip((s-lo)/(hi-lo),0.,1.),np.full(len(v),.5)])


def repeats(lengths):
    """Mirror whole bays at corners so an indexed ring closes with no UV seam.

    Distribute the integer counts on two sides of the balance. Resolve an odd
    total on the run least affected by adding or dropping one bay. Short
    returns use the plain jamb strip instead of a narrow sliced window.
    """
    target = lengths / BAY
    counts = np.where(lengths < 2.4, 0, np.floor(target+.5)).astype('i')
    excess = 0
    for k in np.argsort(-counts,kind='stable'):
        if excess > 0:
            counts[k] *= -1
        excess += int(counts[k])
    while excess:
        sign = 1 if excess>0 else -1
        trial = counts-sign
        penalty = ((np.abs(trial)-target)**2-(np.abs(counts)-target)**2)/target
        penalty[lengths<2.4] = np.inf
        k = penalty.argmin()
        counts[k] -= sign
        excess -= sign
    return counts


def unwrap(length,unit):
    # One start per straight run. The first array entry can lie in the
    # middle of a long wall when the surveyed exterior ring wraps around.
    turn = (unit*np.roll(unit,1,axis=0)).sum(axis=1) < .998
    cut = np.flatnonzero(turn)
    if len(cut)<2:
        # A curved perimeter with no sharp corners still needs two folds.
        cut = np.array([0,np.searchsorted(length.cumsum(),length.sum()/2)+1])
        cut[1] = min(cut[1], len(length)-1)
    origin = cut[0]
    cut -= origin
    path = np.roll(length,-origin)
    widths = np.add.reduceat(path,cut)
    counts = repeats(widths)
    spans = np.diff(np.r_[cut,len(path)])
    run = np.repeat(np.arange(len(cut)),spans)
    s = path.cumsum()-path
    u = (counts.cumsum()-counts)[run]+(s-s[cut][run])*(counts/widths)[run]
    return np.roll(u,origin)


def _walls(v,f):
    # Each wall has the low A, low B, high B / low A, high B, high A
    # triangle convention. Horizontal caps, including relief, are ignored.
    b,c=f[:,1],f[:,2]
    first=np.flatnonzero((v[b,2]<v[c,2])&(v[b,0]==v[c,0])&(v[b,1]==v[c,1]))
    if not len(first):
        return first
    a,b,c=f[first].T
    assert np.array_equal(f[first+1,:2],np.column_stack((a,c)))
    assert np.array_equal(v[a,:2],v[f[first+1,2],:2])
    return first


def _u(v,f,first):
    a,b=f[first,:2].T
    ring_ends=np.flatnonzero(b<a)+1
    assert ring_ends[-1]==len(a)
    delta=v[b,:2].astype('d')-v[a,:2]
    length=np.hypot(*delta.T)
    assert length.min()>0
    unit=delta/length[:,None]
    values=np.zeros(len(v),dtype='f')
    for left,right in zip(np.r_[0,ring_ends[:-1]],ring_ends):
        assert a[left]==b[right-1]
        values[a[left:right]]=unwrap(length[left:right],unit[left:right])
    values[f[first+1,2]]=values[a]
    return values


def chart(v,f,grade=None):
    """glTF UVs per vertex for a batch of oriented wall pairs and optional caps.

    Inputs use the project's east, north, up positions in metres. Grade is a
    scalar or per-vertex array relative to the same elevation origin as v.
    With no grade, assume a foundation sunk 0.50 m under the host chart.
    """
    first=_walls(v,f)
    uv=np.zeros((len(v),2),dtype='f')
    if len(first):
        uv[:,0]=_u(v,f,first)
        if grade is None:
            grade=v[:,2].astype(float).copy()
            low,high=f[first,0],f[first+1,2]
            grade[low]+=0.50
            grade[high]=grade[low]
        uv[:,1]=1-(v[:,2]-np.asarray(grade).reshape(-1))/COURSE
    assert np.isfinite(uv).all()
    return uv


def rechart(v,f,uv,mat,labels,tile_count):
    """In-place update of repeated wall U on structures.npz or standing.npz."""
    first=_walls(v,f)
    u=_u(v,f,first)
    custom=tile_count+np.flatnonzero(np.isin(labels,['courthouse','walmart_museum']))
    select=first[~np.isin(mat[first],custom)]
    for rows in [select,select+1]:
        uv[rows,:,0]=u[f[rows]]
    return uv
