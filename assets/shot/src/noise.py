import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
n=160
rng=np.random.default_rng(413507)
def normalize(a):
    return (a-a.mean())/a.std()
def perlin(side):
    q=rng.normal(0,1,(side,)*3).astype('f4')
    b=np.indices((n,)*3,dtype='f4')*(side/n)
    return normalize(ndimage.map_coordinates(q,b,order=3,mode='grid-wrap'))
def billow(side):
    # wrapped cellular ridges
    p=(np.indices((side,)*3).reshape(3,-1).T+rng.uniform(.08,.92,(side**3,3)))/side
    tree=cKDTree(p,boxsize=1.)
    a=[]
    for i in range(0,n,16):
        pos=np.indices((16,n,n),dtype='f4')
        pos[0]+=i
        d=tree.query(pos.reshape(3,-1).T/n,workers=6)[0]
        a.append(d.reshape(16,n,n))
    return normalize(-np.concatenate(a).astype('f4'))
def octaves(s,o,f,p=.53):
    return normalize(sum(p**i*f(s*2**i) for i in range(o)))
fields=[octaves(5,5,perlin), octaves(7,4,billow,.58),octaves(6,5,perlin,.62),octaves(11,4,perlin,.49)]
np.clip(np.stack(fields,-1)*40+128,0,255).astype('u1').tofile('build/noise.vol')
