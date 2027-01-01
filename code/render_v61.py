#!/usr/bin/env python3
"""v6.1 验证渲染（PIL 正交投影，画家算法）：A 顶面 / B 东西壁嵌字 / 整板 / 装配南视。"""
import zipfile, xml.etree.ElementTree as ET, numpy as np
from PIL import Image, ImageDraw

P = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v6修订版.3mf'
z = zipfile.ZipFile(P)
NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
BLUE = (40, 80, 224); WHITE = (225, 228, 233); GREY = (238, 239, 242)

def mat4(s):
    v = [float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])

def load_mesh(path, oid=None, name=None):
    r = ET.fromstring(z.read(path.lstrip('/')))
    for obj in r.iter(NS+'object'):
        if oid and obj.attrib.get('id') != oid: continue
        if name and obj.attrib.get('name') != name: continue
        om = obj.find(NS+'mesh')
        if om is None: continue
        vs = np.array([[float(v.attrib['x']),float(v.attrib['y']),float(v.attrib['z'])] for v in om.iter(NS+'vertex')])
        fs = np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in om.iter(NS+'triangle')])
        return trimesh_fix(vs, fs)
    return None

def trimesh_fix(vs, fs):
    import trimesh
    return trimesh.Trimesh(vs, fs, process=False)

root = ET.fromstring(z.read('3D/3dmodel.model'))
items = {it.attrib.get('objectid'): mat4(it.attrib['transform'])
         for it in root.iter(NS+'item') if it.attrib.get('transform')}
B31, B49 = items['31'], items['49']
C32 = mat4('1.5 0 0 0 1.5 0 0 0 1.5 0 0 -2.030684')
C4  = mat4('1.5 0 0 0 1.5 0 0 0 1.5 0 0 5.469316')
B  = B49 @ C32; A_T = B31 @ C4

Bm = load_mesh('/3D/Objects/object_6.model', '32');  Bm.apply_transform(B)
Am = load_mesh('/3D/Objects/object_7.model', '4');   Am.apply_transform(A_T)
iA = load_mesh('/3D/Objects/v6_inlay.model', '100')
iB = load_mesh('/3D/Objects/v6_inlay.model', '101')
iS = load_mesh('/3D/Objects/v6_inlay.model', '102')
screws = [load_mesh('/3D/3dmodel.model', oid) for oid in ('60','61','62','63','64')]
for s, oid in zip(screws, ('60','61','62','63','64')):
    if s is not None: s.apply_transform(items[oid])

def normals(m):
    pp = m.vertices[m.faces]
    n = np.cross(pp[:,1]-pp[:,0], pp[:,2]-pp[:,0])
    ln = np.linalg.norm(n, axis=1); ln[ln==0]=1
    return pp, n/ln[:,None]

def render_view(meshes, proj, depth_key, cull, size, bg=(248,248,250)):
    """meshes: [(mesh, color)]；proj: (W,H,scale,x0,y0) -> 屏幕坐标; depth_key: 排序键（远->近绘制）"""
    W, H, scale, x0, y0 = size
    img = Image.new('RGB', (W,H), bg); d = ImageDraw.Draw(img)
    for m, col in meshes:
        pp, nn = normals(m)
        order = np.argsort(depth_key(pp))
        for i in order:
            if cull is not None and cull(nn[i]): continue
            pts = [proj(v) for v in pp[i]]
            d.polygon(pts, fill=col, outline=max(col, key=sum) if col!=BLUE else (20,50,180))
    return img

# 1) A 板顶面（从 +Z 俯视，屏幕上=+Y）
def top_proj(v): return ((v[1]-60)*4.6, (205.46-v[0]+60)*0 + (212-v[0])*4.6 + 700)
img = Image.new('RGB', (int(198*4.6), int(152*4.6)), (248,248,250))
d = ImageDraw.Draw(img)
def pA(v): return ((v[1]-60)*4.6, (212-v[0])*4.6)
for m, col in [(Am, WHITE), (iA, BLUE)]:
    pp, nn = normals(m)
    for i in np.argsort(pp[:,:,2].mean(1)):
        if nn[i,2] < 0.25: continue
        d.polygon([pA(v) for v in pp[i]], fill=col, outline=(215,218,224) if col==WHITE else (20,50,180))
img.save('v61_A_top.png'); print('saved v61_A_top.png', img.size)

# 侧壁嵌字按面质心拆成东/西两部分，避免对侧文字背面穿透绘制
def split_mesh(m, axis=0, th=100.0, below=False):
    import trimesh
    cent = m.vertices[m.faces].mean(axis=1)
    keep = (cent[:,axis] < th) if below else (cent[:,axis] > th)
    f_keep = m.faces[keep]
    return trimesh.Trimesh(m.vertices, f_keep, process=False)
iS_e = split_mesh(iS, 0, 100.0)
iS_w = split_mesh(iS, 0, 100.0, below=True)

# 2) B 板东壁（从 +X 向 -X 看，屏幕右=+Y，屏幕上=+Z）
s = 8.0
W, H = int(198*s), int(13.5*s)
img = Image.new('RGB', (W,H), (248,248,250)); d = ImageDraw.Draw(img)
def pE(v): return ((v[1]-58)*s, H-(v[2]+1.0)*s)
for m, col in [(Bm, WHITE), (iS_e, BLUE)]:
    pp, nn = normals(m)
    for i in np.argsort(pp[:,:,0].mean(1)):
        if nn[i,0] < 0.2: continue
        d.polygon([pE(v) for v in pp[i]], fill=col, outline=(215,218,224) if col==WHITE else (20,50,180))
img.save('v61_B_east.png'); print('saved v61_B_east.png', img.size)

# 3) B 板西壁（从 -X 向 +X 看，屏幕右=-Y）
img = Image.new('RGB', (W,H), (248,248,250)); d = ImageDraw.Draw(img)
def pW(v): return ((258-v[1])*s, H-(v[2]+1.0)*s)
for m, col in [(Bm, WHITE), (iS_w, BLUE)]:
    pp, nn = normals(m)
    for i in np.argsort(-pp[:,:,0].mean(1)):
        if nn[i,0] > -0.2: continue
        d.polygon([pW(v) for v in pp[i]], fill=col, outline=(215,218,224) if col==WHITE else (20,50,180))
img.save('v61_B_west.png'); print('saved v61_B_west.png', img.size)

# 4) 整板俯视（B + A + 嵌字 + 5 螺栓）
s2 = 4.0
W2, H2 = int(230*s2), int(200*s2)
img = Image.new('RGB', (W2,H2), (248,248,250)); d = ImageDraw.Draw(img)
def pP(v): return ((v[1]-25)*s2, (258-v[0])*s2)
for m, col in [(Bm, GREY)] + [(sc, (200,205,212)) for sc in screws if sc is not None] + \
              [(Am, WHITE), (iS, BLUE), (iB, BLUE), (iA, BLUE)]:
    pp, nn = normals(m)
    for i in np.argsort(pp[:,:,2].mean(1)):
        if nn[i,2] < 0.2: continue
        d.polygon([pP(v) for v in pp[i]], fill=col, outline=(210,214,220) if col!=BLUE else (20,50,180))
img.save('v61_plate.png'); print('saved v61_plate.png', img.size)

# 5) 装配南向视图（A 叠 B 上，观察者从南看：屏幕右=+X，深度=+Y）
T_asm = np.eye(4); T_asm[:3,3] = [-66.52, 0.44, 10.94]
Aa = Am.copy(); Aa.apply_transform(T_asm)
iAa = iA.copy(); iAa.apply_transform(T_asm)
s3 = 10.0
W3, H3 = int(80*s3), int(18*s3)
img = Image.new('RGB', (W3,H3), (248,248,250)); d = ImageDraw.Draw(img)
def pS(v): return ((v[0]-75)*s3, H3-(v[2]+1.0)*s3)
for m, col in [(Bm, GREY), (iS_e, BLUE), (iS_w, BLUE), (iB, BLUE), (Aa, WHITE), (iAa, BLUE)]:
    pp, nn = normals(m)
    for i in np.argsort(pp[:,:,1].mean(1))[::-1]:   # 远(y大)先画
        d.polygon([pS(v) for v in pp[i]], fill=col, outline=(210,214,220) if col!=BLUE else (20,50,180))
img.save('v61_assembled.png'); print('saved v61_assembled.png', img.size)
