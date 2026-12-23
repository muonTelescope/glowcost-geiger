"""Pull between two tiled cases' magnets, for choosing the size: ./ch.sh magnets.py. Chosen: 4 x 2 mm disc, 1.0 to 1.4 mm apart, 1.0 to 1.4 N a pair, two pairs."""
import numpy as np
# pull between two facing N35 magnets (Br 1.19 T), surface-charge model: each face a sheet of points
mu=4e-7*np.pi; Br=1.19
def face(shape,a,b,n=26):
    u=(np.arange(n)+.5)/n-.5; X,Z=np.meshgrid(u*a,u*b); X=X.ravel();Z=Z.ravel()
    if shape=='disc': k=X**2+Z**2<=(a/2)**2; X=X[k];Z=Z[k]; A=np.pi*a*a/4
    else: A=a*b
    return X*1e-3,Z*1e-3,A*1e-6/len(X)
def F(shape,a,b,t,g):
    X,Z,dA=face(shape,a,b); q=Br*dA; dx=X[:,None]-X; dz=Z[:,None]-Z; f=0
    for d,s in ((g,1),(g+t,-2),(g+2*t,1)): r2=dx**2+dz**2+(d*1e-3)**2; f+=s*(d*1e-3/r2**1.5).sum()
    return f*q*q/(4*np.pi*mu)
for n,a in {'disc 4x2':('disc',4,4,2),'disc 5x2':('disc',5,5,2),'disc 4x3':('disc',4,4,3),'block 5x4x2':('b',5,4,2)}.items(): print(n,[(g,round(float(F(*a,g)),2)) for g in (.8,1.0,1.2,1.4,1.8)],'N per pair at gap mm')
