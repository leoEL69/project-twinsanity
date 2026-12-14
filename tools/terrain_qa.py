from pathlib import Path
from functools import lru_cache
import numpy as np
@lru_cache(None)
def data(name):
 p=next(Path('analysis/campaign-drive').rglob(name+'.obj'))
 v=[];idx=[];s=[]
 for l in p.read_text().splitlines():
  a=l.split()
  if a[0]=='v':v.append([float(x) for x in a[1:4]])
  if a[0]=='f':
   idx.append([int(x)-1 for x in a[1:4]])
   s.append(int(a[-1][1:]))
 mesh=np.array(v)[idx]
 o=mesh[:,0];u=mesh[:,2]-o;w=mesh[:,1]-o
 n=np.cross(u,w)
 ok=n[:,1]>.39*np.linalg.norm(n,axis=1)
 return o[ok],u[ok],w[ok],n[ok,1],np.asarray(s)[ok]
def floor(name,x,z):
 o,u,w,d,s=data(name)
 dx=x-o[:,0];dz=z-o[:,2]
 h=w[:,0]*dz-w[:,2]*dx
 k=u[:,2]*dx-u[:,0]*dz
 m=(h>=-1e-4)&(k>=-1e-4)&(h+k<=d+1e-4)
 y=o[m,1]+(h[m]*u[m,1]+k[m]*w[m,1])/d[m]
 return sorted(set(zip(y.round(1).tolist(),s[m].tolist())),reverse=True)
def view(name,a,b,c,d,step=2,limit=1e6,hide=(),surface=False):
 X=range(a,b+1,step)
 print(' z/x',' '.join('%3d'%x for x in X))
 for z in range(c,d+1,step):
  row=[]
  for x in X:
   candidates=[(y,s) for y,s in floor(name,x,z) if y<limit and s not in hide]
   if not candidates:row.append('   ')
   else:
    y,s=candidates[0];row.append('%3d'%(s if surface else round(y)))
  print('%4d'%z,' '.join(row))

