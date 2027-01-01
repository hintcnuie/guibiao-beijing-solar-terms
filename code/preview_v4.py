#!/usr/bin/env python3
"""渲染 v4 关键部位预览：底面齐平说明文字（镜像核对）、舌槽接缝、螺栓、表片底轴。"""
import zipfile, xml.etree.ElementTree as ET, numpy as np
from PIL import Image, ImageDraw
import generate_v4 as g

P = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v4完整锁紧版.3mf'
z = zipfile.ZipFile(P)
NS = g.NS
PP = g.P
main = ET.fromstring(z.read('3D/3dmodel.model'))
res = {o.attrib['id']: o for o in main.findall(NS+'resources/'+NS+'object')}
builds = {b.attrib['objectid']: g.mat4(b.attrib['transform'])
          for b in main.findall(NS+'build/'+NS+'item')}

def getm(path, oid):
    return g.obj_from_xml(ET.fromstring(z.read(path.lstrip('/'))), oid)

def mesh_of(bid, path, oid):
    c = [x for x in res[bid].find(NS+'components') if x.attrib['objectid'] == oid][0]
    return g.transform_mesh(getm(path, oid), builds[bid] @ g.mat4(c.attrib['transform']))

def draw_top_faces(d, m, pt, color_fn, zsort=True):
    V, F = m.vertices, m.faces
    pp = V[F]
    n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0])
    ln = np.linalg.norm(n, axis=1); ln[ln == 0] = 1
    nn = n / ln[:, None]
    order = np.argsort(pp[:,:,2].mean(1)) if zsort else range(len(F))
    for i in order:
        if nn[i,2] < 0.4: continue
        d.polygon([pt(V[k]) for k in F[i]], fill=color_fn(pp[i,:,2].mean()))

# 1) B 板底面视图（从 -Z 朝 +Z 看：屏幕右 = +Y，屏幕上 = +X）
B = mesh_of('49', '/3D/Objects/object_6.model', '32')
inlayB = mesh_of('49', '/3D/Objects/v4_inlay.model', '101')
scale = 6; y0, y1, x0, x1 = 62, 258, 74, 144
W, H = int((y1-y0)*scale), int((x1-x0)*scale)
img = Image.new('RGB', (W, H), (250,250,250)); d = ImageDraw.Draw(img)
pt = lambda v: ((v[1]-y0)*scale, H-(v[0]-x0)*scale)
V, F = B.vertices, B.faces; pp = V[F]
n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0]); ln = np.linalg.norm(n,axis=1); ln[ln==0]=1; nn = n/ln[:,None]
for i in np.argsort(-pp[:,:,2].mean(1)):
    if nn[i,2] > -0.4: continue   # 朝下（-Z）的面
    d.polygon([pt(V[k]) for k in F[i]], fill=(222,228,234), outline=(205,210,215))
V, F = inlayB.vertices, inlayB.faces; pp = V[F]
n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0]); ln = np.linalg.norm(n,axis=1); ln[ln==0]=1; nn = n/ln[:,None]
for i in range(len(F)):
    if nn[i,2] > -0.4: continue
    d.polygon([pt(V[k]) for k in F[i]], fill=(40,80,224))
img.save('v4_B_bottom.png'); print('saved v4_B_bottom.png', img.size)

# 2) 装配后接缝侧剖（B 蓝、A 红，DX/DY/DZ 精确对齐）
A = mesh_of('31', '/3D/Objects/object_7.model', '4')
DX, DY, DZ = g.DX, g.DY, g.DZ
A2 = g.transform_mesh(A, np.array([[1,0,0,-DX],[0,1,0,-DY],[0,0,1,-DZ],[0,0,0,1]], float))
scale = 12; x0, x1, z0, z1 = 76.5, 91.5, 8.5, 15.5
W, H = int((x1-x0)*scale), int((z1-z0)*scale)
img = Image.new('RGB', (W, H), (250,250,250)); d = ImageDraw.Draw(img)
pt2 = lambda x, zz: ((x-x0)*scale, H-(zz-z0)*scale)
for m, col in [(B, (70,120,210)), (A2, (225,80,80))]:
    V, F = m.vertices, m.faces; pp = V[F]
    ok = (pp[:,:,1].mean(1) >= 150) & (pp[:,:,1].mean(1) <= 170)
    for i in np.where(ok)[0]:
        d.polygon([pt2(v[0], v[2]) for v in pp[i]], fill=col, outline=(170,170,170))
img.save('v4_seam_section.png'); print('saved v4_seam_section.png', img.size)

# 3) 螺栓侧视
screw = getm('3D/3dmodel.model', '60')
scale = 18; x0, x1, z0, z1 = -5, 5, -1, 16
W, H = int((x1-x0)*scale), int((z1-z0)*scale)
img = Image.new('RGB', (W, H), (250,250,250)); d = ImageDraw.Draw(img)
pt3 = lambda x, zz: ((x-x0)*scale, H-(zz-z0)*scale)
V, F = screw.vertices, screw.faces; pp = V[F]
for i in np.argsort(pp[:,:,0].mean(1))[::-1]:
    d.polygon([pt3(v[0], v[2]) for v in pp[i]], fill=(235,238,242), outline=(120,130,140))
img.save('v4_screw.png'); print('saved v4_screw.png', img.size)

# 4) 表片南端加粗底轴俯视
gn = mesh_of('3', '/3D/Objects/object_4.model', '1')
scale = 12; x0, x1, y0, y1 = 224, 236, 147, 156
W, H = int((y1-y0)*scale), int((x1-x0)*scale)
img = Image.new('RGB', (W, H), (250,250,250)); d = ImageDraw.Draw(img)
pt4 = lambda v: ((v[1]-y0)*scale, H-(v[0]-x0)*scale)
V, F = gn.vertices, gn.faces; pp = V[F]
n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0]); ln = np.linalg.norm(n,axis=1); ln[ln==0]=1; nn = n/ln[:,None]
for i in np.argsort(pp[:,:,2].mean(1)):
    if nn[i,2] < 0.3: continue
    d.polygon([pt4(V[k]) for k in F[i]], fill=(210,225,240), outline=(150,160,170))
img.save('v4_gnomon_peg.png'); print('saved v4_gnomon_peg.png', img.size)
