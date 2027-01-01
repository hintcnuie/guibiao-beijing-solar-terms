#!/usr/bin/env python3
"""渲染 v2 版 A 板俯视与 B 板侧视，核对蓝色嵌字位置与可读性。"""
import zipfile, xml.etree.ElementTree as ET, numpy as np
from PIL import Image, ImageDraw
import generate_v2 as g

P = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v2彩色加固.3mf'
z = zipfile.ZipFile(P)
NS = g.NS
main = ET.fromstring(z.read('3D/3dmodel.model'))
o7 = ET.fromstring(z.read('3D/Objects/object_7.model'))
o6 = ET.fromstring(z.read('3D/Objects/object_6.model'))
oin = ET.fromstring(z.read('3D/Objects/v2_inlay.model'))
builds = {b.attrib['objectid']: g.mat4(b.attrib['transform'])
          for b in main.findall(NS+'build/'+NS+'item')}
objs = {o.attrib['id']: o for o in main.findall(NS+'resources/'+NS+'object')}

def comp_world(build_id, oid):
    for c in objs[build_id].find(NS+'components').findall(NS+'component'):
        if c.attrib['objectid'] == str(oid):
            return builds[build_id] @ g.mat4(c.attrib['transform'])
    raise KeyError((build_id, oid))

def draw_faces(img, d, mesh, pt, predicate, color):
    V, F = mesh.vertices, mesh.faces
    pp = V[F]
    n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0])
    ln = np.linalg.norm(n, axis=1); ln[ln == 0] = 1
    nn = n / ln[:, None]
    keep = predicate(pp, nn)
    order = np.argsort(pp[:,:,2].mean(1))
    for i in order:
        if not keep[i]: continue
        t = F[i]
        d.polygon([pt(V[k]) for k in t], fill=color)

# ---- A 板俯视 ----
board = g.transform_mesh(g.obj_from_xml(o7, '4'), comp_world('31', 4))
inlay = g.transform_mesh(g.obj_from_xml(oin, '100'), comp_world('31', 100))
scale=7; x0,x1,y0,y1=143,207,75,240
W=int((x1-x0)*scale); H=int((y1-y0)*scale)
img=Image.new('RGB',(W,H),(250,250,250)); d=ImageDraw.Draw(img)
pt=lambda v: ((v[0]-x0)*scale, H-(v[1]-y0)*scale)
draw_faces(img,d,board,pt,lambda pp,nn:(nn[:,2]>0.9)&(pp[:,:,2].mean(1)>3.9),(225,230,235))
draw_faces(img,d,inlay,pt,lambda pp,nn:(nn[:,2]>0.9)&(pp[:,:,2].mean(1)>3.9),(20,95,205))
for k,y in enumerate(g.YNEW):
    d.line([pt(np.array([145,y,4.1])),pt(np.array([205,y,4.1]))],fill=(255,150,80),width=1)
    d.text(pt(np.array([206,y,4.1])),str(k),fill=(200,60,30))
img.save('v2_A_top.png'); print('A top',img.size)

# ---- B 板右侧壁 (+X) 与左侧壁 (-X) ----
base = g.transform_mesh(g.obj_from_xml(o6, '32'), comp_world('49', 32))
sb = g.transform_mesh(g.obj_from_xml(oin, '101'), comp_world('49', 101))
for label, xlim, sign in [('right',(136,142),1), ('left',(76,82),-1)]:
    scale=7; y0,y1,z0,z1=80,240,0,16
    W=int((y1-y0)*scale); H=int((z1-z0)*scale)
    im=Image.new('RGB',(W,H),(250,250,250)); dr=ImageDraw.Draw(im)
    pt2=lambda v: ((v[1]-y0)*scale, H-(v[2]-z0)*scale)
    pred=lambda pp,nn:(np.abs(nn[:,0])>0.9)&(pp[:,:,0].mean(1)>xlim[0])&(pp[:,:,0].mean(1)<xlim[1])
    draw_faces(im,dr,base,pt2,pred,(225,230,235))
    draw_faces(im,dr,sb,pt2,pred,(20,95,205))
    im.save(f'v2_B_{label}.png'); print('B',label,im.size)
