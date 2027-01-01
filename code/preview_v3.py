#!/usr/bin/env python3
"""渲染 v3 基座俯视与侧壁单色微凸文字，核对无多余卡扣且字迹清晰。"""
import zipfile, xml.etree.ElementTree as ET, numpy as np
from PIL import Image, ImageDraw
import generate_v3 as g

P = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v3优化单色基座.3mf'
z = zipfile.ZipFile(P)
NS = g.NS
main = ET.fromstring(z.read('3D/3dmodel.model'))
o6 = ET.fromstring(z.read('3D/Objects/object_6.model'))
builds = {b.attrib['objectid']: g.mat4(b.attrib['transform'])
          for b in main.findall(NS+'build/'+NS+'item')}
objs = {o.attrib['id']: o for o in main.findall(NS+'resources/'+NS+'object')}
def comp_world(build_id, oid):
    for c in objs[build_id].find(NS+'components').findall(NS+'component'):
        if c.attrib['objectid'] == str(oid):
            return builds[build_id] @ g.mat4(c.attrib['transform'])
    raise KeyError((build_id, oid))

def draw_faces(d, mesh, pt, predicate, color, outline=None):
    V, F = mesh.vertices, mesh.faces
    pp = V[F]
    n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0])
    ln = np.linalg.norm(n, axis=1); ln[ln == 0] = 1
    nn = n / ln[:, None]
    keep = predicate(pp, nn)
    for i in np.argsort(pp[:,:,2].mean(1)):
        if not keep[i]: continue
        d.polygon([pt(V[k]) for k in F[i]], fill=color, outline=outline)

base = g.transform_mesh(g.obj_from_xml(o6, '32'), comp_world('49', 32))

# 基座俯视（颜色仅用于区分高度，实际全部白色）
scale=7; x0,x1,y0,y1=74,144,62,258
W=int((y1-y0)*scale); H=int((x1-x0)*scale)
img=Image.new('RGB',(W,H),(250,250,250)); d=ImageDraw.Draw(img)
pt=lambda v: ((v[1]-y0)*scale, H-(v[0]-x0)*scale)
V,F=base.vertices,base.faces; pp=V[F]
n=np.cross(pp[:,1]-pp[:,0],pp[:,2]-pp[:,0]); ln=np.linalg.norm(n,axis=1); ln[ln==0]=1; nn=n/ln[:,None]
for i in np.argsort(pp[:,:,2].mean(1)):
    if nn[i,2] < 0.4: continue
    zz=pp[i,:,2].mean()
    col=(225,230,235) if zz<5 else ((180,200,220) if zz<10 else ((200,170,120) if zz<13 else (90,160,90)))
    d.polygon([pt(V[k]) for k in F[i]], fill=col, outline=(190,195,200))
for oid in ['47','48']:
    m=g.transform_mesh(g.obj_from_xml(o6,oid), comp_world('49',oid))
    draw_faces(d,m,pt,lambda pp,nn:nn[:,2]>0.4,(200,170,120))
img.save('v3_B_top.png'); print('saved v3_B_top.png',img.size)

# 侧壁文字：仅用灰度差展示 0.10mm 凸起，实际同色
for label, xlim in [('right',(138.8,139.3)), ('left',(78.7,79.2))]:
    scale=7; y0,y1,z0,z1=80,240,0,16
    W=int((y1-y0)*scale); H=int((z1-z0)*scale)
    im=Image.new('RGB',(W,H),(250,250,250)); dr=ImageDraw.Draw(im)
    pt2=lambda v: ((v[1]-y0)*scale, H-(v[2]-z0)*scale)
    pred=lambda pp,nn:(np.abs(nn[:,0])>0.9)&(pp[:,:,0].mean(1)>xlim[0])&(pp[:,:,0].mean(1)<xlim[1])
    V,F=base.vertices,base.faces; pp=V[F]
    n=np.cross(pp[:,1]-pp[:,0],pp[:,2]-pp[:,0]); ln=np.linalg.norm(n,axis=1); ln[ln==0]=1; nn=n/ln[:,None]
    for i in np.argsort(pp[:,:,0].mean(1)):
        if not pred(pp[i:i+1],nn[i:i+1])[0]:continue
        xm=pp[i,:,0].mean()
        # 凸起文字面（比壁面更靠外）用深灰显示轮廓，方便核对字形
        col=(70,70,70) if ((label=='right' and xm>139.0) or (label=='left' and xm<78.9)) else (225,230,235)
        dr.polygon([pt2(V[k]) for k in F[i]],fill=col)
    im.save(f'v3_B_{label}.png'); print('saved',f'v3_B_{label}.png',im.size)
