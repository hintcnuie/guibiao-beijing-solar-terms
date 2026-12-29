import numpy as np
from PIL import Image
exec(open('/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/analyze2.py').read().split('# render top')[0])
for top,path,oid in [('build/31','/3D/Objects/object_7.model','4'),('build/49','/3D/Objects/object_6.model','32'),('build/3','/3D/Objects/object_4.model','1')]:
    c=[x for x in comps if x[0]==top and x[3]==oid and x[2]==path][0]
    V,tris=c[4],c[5]
    res=0.5 # mm per pixel
    xmn,ymn=V[:,:2].min(0); xmx,ymx=V[:,:2].max(0)
    W=int((xmx-xmn)/res)+1; H=int((ymx-ymn)/res)+1
    zbuf=np.full((H,W),-1.0)
    p=V[tris]
    # rasterize triangles bounding boxes with barycentric test (vectorized per triangle)
    for t in tris:
        x0,y0,z0=V[t[0]]; x1,y1,z1=V[t[1]]; x2,y2,z2=V[t[2]]
        # only near-horizontal or all (take max z)
        ix0=max(0,int((min(x0,x1,x2)-xmn)/res)); ix1=min(W-1,int((max(x0,x1,x2)-xmn)/res))
        iy0=max(0,int((min(y0,y1,y2)-ymn)/res)); iy1=min(H-1,int((max(y0,y1,y2)-ymn)/res))
        if ix1<ix0 or iy1<iy0: continue
        xs=xmn+(np.arange(ix0,ix1+1)+0.5)*res; ys=ymn+(np.arange(iy0,iy1+1)+0.5)*res
        X,Y=np.meshgrid(xs,ys)
        d=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(d)<1e-9: continue
        a=((y1-y2)*(X-x2)+(x2-x1)*(Y-y2))/d
        b=((y2-y0)*(X-x2)+(x0-x2)*(Y-y2))/d
        cc=1-a-b
        mask=(a>=-1e-6)&(b>=-1e-6)&(cc>=-1e-6)
        if mask.any():
            Z=a*z0+b*z1+cc*z2
            sub=zbuf[iy0:iy1+1,ix0:ix1+1]
            sub[mask]=np.maximum(sub[mask],Z[mask])
    # color map
    valid=zbuf>=0
    zmax=float(zbuf[valid].max()) if valid.any() else 1
    arr=np.zeros((H,W,3),dtype=np.uint8)+25
    norm=np.clip(zbuf/zmax,0,1)
    arr[valid,0]=(40+140*(1-norm[valid])).astype(np.uint8)
    arr[valid,1]=(180*norm[valid]).astype(np.uint8)
    arr[valid,2]=(220*norm[valid]).astype(np.uint8)
    img=Image.fromarray(arr[::-1]) # y up
    img=img.resize((W*2,H*2),Image.NEAREST)
    img.save(f'{BASE}/{top.replace("/","_")}_height.png')
    print(top,'zmax',zmax,'size',W,H,'origin',xmn,ymn)
    # print z values along centerline x = center
    cx=W//2
    print('  center x=',xmn+(cx+0.5)*res,'z at y samples')
    for y in np.linspace(ymn,ymx,20):
        iy=int((y-ymn)/res); print(f'   y={y:7.2f} z={zbuf[min(iy,H-1),cx]:.2f}')
