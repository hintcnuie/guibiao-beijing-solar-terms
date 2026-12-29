import xml.etree.ElementTree as ET, numpy as np, os
from PIL import Image, ImageDraw
exec(open('/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/analyze2.py').read().split('# render top')[0])

def project(V,tris,ax1,ax2,normal_axis,out,scale=4):
    a,b=V[:,ax1],V[:,ax2]
    # triangle normals in 3D
    p=V[tris]
    n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    ln=np.linalg.norm(n,axis=1); ln[ln==0]=1; n=n/ln[:,None]
    # keep triangles facing camera along normal_axis (positive), plus near-horizontal for side view
    keep=np.abs(n[:,normal_axis])>0.25
    order=np.argsort(V[tris][:,:,normal_axis].mean(axis=1))
    mn1,mx1=a.min(),a.max(); mn2,mx2=b.min(),b.max()
    W=int((mx1-mn1)*scale)+40; H=int((mx2-mn2)*scale)+40
    img=Image.new('RGB',(W*2,H*2),(25,25,28)); d=ImageDraw.Draw(img)
    def pt(x,y): return (int(2*(20+(x-mn1)*scale)), int(2*(H-20-(y-mn2)*scale)))
    for idx in order:
        if not keep[idx]: continue
        t=tris[idx]; pts=[pt(a[k],b[k]) for k in t]
        h=float(V[t][:,2].mean()); nz=float(abs(n[idx,normal_axis]))
        shade=0.45+0.45*abs(nz)
        col=(int(70*shade+25),int(160*shade+35),int(230*shade+25))
        d.polygon(pts,fill=col)
    img=img.resize((W,H),Image.LANCZOS)
    img.save(out); print('saved',out,W,H)

for top in ['build/3','build/31','build/49']:
    sel=[c for c in comps if c[0]==top]
    V=np.concatenate([c[4] for c in sel])
    tris=np.concatenate([c[5]+sum(len(x[4]) for x in sel[:i]) for i,c in enumerate(sel)])
    project(V,tris,0,1,2,f'{BASE}/{top.replace("/","_")}_top.png',scale=4)
    project(V,tris,1,2,0,f'{BASE}/{top.replace("/","_")}_side_yz.png',scale=3)
