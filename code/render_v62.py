"""v6.2 验证渲染：A 板顶面 / B 板东西壁(白色凸字) / 南北字区域 / 整板。"""
import numpy as np, trimesh, zipfile
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

P = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v6修订版.3mf'
z = zipfile.ZipFile(P)
NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
def mat4(s):
    v = [float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])
root = ET.fromstring(z.read('3D/3dmodel.model'))
items = {it.attrib.get('objectid'): mat4(it.attrib['transform']) for it in root.iter(NS+'item') if it.attrib.get('transform')}
B31, B49 = items['31'], items['49']
def comp_transform(objel, oid):
    for c in objel.find(NS+'components').findall(NS+'component'):
        if c.attrib['objectid'] == oid: return mat4(c.attrib['transform'])
obj31 = [o for o in root.find(NS+'resources').findall(NS+'object') if o.attrib.get('id')=='31'][0]
obj49 = [o for o in root.find(NS+'resources').findall(NS+'object') if o.attrib.get('id')=='49'][0]
def mesh_of(r, oid, T):
    for obj in r.iter(NS+'object'):
        if obj.attrib.get('id') == oid:
            om = obj.find(NS+'mesh')
            vs = np.array([[float(v.attrib['x']),float(v.attrib['y']),float(v.attrib['z'])] for v in om.iter(NS+'vertex')])
            fs = np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in om.iter(NS+'triangle')])
            m = trimesh.Trimesh(vs, fs, process=False); m.apply_transform(T)
            return m
r6 = ET.fromstring(z.read('3D/Objects/object_6.model'))
r7 = ET.fromstring(z.read('3D/Objects/object_7.model'))
A  = mesh_of(r7, '4',  B31 @ comp_transform(obj31, '4'))
B  = mesh_of(r6, '32', B49 @ comp_transform(obj49, '32'))
N47 = mesh_of(r6, '47', B49 @ comp_transform(obj49, '47'))
N48 = mesh_of(r6, '48', B49 @ comp_transform(obj49, '48'))
IL = None
r4 = ET.fromstring(z.read('3D/Objects/v6_inlay.model'))
for obj in r4.iter(NS+'object'):
    if obj.attrib.get('id') == '100':
        om = obj.find(NS+'mesh')
        vs = np.array([[float(v.attrib['x']),float(v.attrib['y']),float(v.attrib['z'])] for v in om.iter(NS+'vertex')])
        fs = np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in om.iter(NS+'triangle')])
        IL = trimesh.Trimesh(vs, fs, process=False)

WHITE=(245,245,245); BLUE=(40,80,200); GREY=(210,212,218); DARK=(70,72,80)
def normals(m):
    cent = m.vertices[m.faces].mean(1)
    n = m.face_normals
    return cent, n

# ---- A 板顶面 ----
S=6.0; x0,x1,y0,y1 = 140,212,60,260
img=Image.new('RGB',(int((x1-x0)*S),int((y1-y0)*S)),(250,250,252)); d=ImageDraw.Draw(img)
def pT(v): return ((v[0]-x0)*S, (y1-v[1])*S)
pp,nn = normals(IL)
for i in range(len(pp)): d.polygon([pT(v) for v in IL.vertices[IL.faces[i]]], fill=BLUE)
pp,nn = normals(A)
for i in np.argsort(pp[:,2]):
    if nn[i,2] < -0.5: continue
    col = GREY if nn[i,2] > 0.5 else DARK
    d.polygon([pT(v) for v in A.vertices[A.faces[i]]], fill=col, outline=(200,202,208))
img.save('v62_A_top.png'); print('saved v62_A_top.png')

# ---- B 东壁 (从 +X 看: 屏幕右=+Y北上? 用 右=+Y, 上=+Z) ----
S=4.5; yy0,yy1,zz0,zz1 = 60,260,-0.5,12
img=Image.new('RGB',(int((yy1-yy0)*S),int((zz1-zz0)*S)),(248,248,250)); d=ImageDraw.Draw(img)
def pE(v): return ((v[1]-yy0)*S, (zz1-v[2])*S)
pp,nn = normals(B)
for i in np.argsort(-pp[:,1]):
    if nn[i,0] < 0.2: continue
    col = DARK if pp[i,0] > 138.96 else GREY   # 凸出笔画深色
    d.polygon([pE(v) for v in B.vertices[B.faces[i]]], fill=col, outline=(190,192,198))
img.save('v62_B_east.png'); print('saved v62_B_east.png')

# ---- B 西壁 (从 -X 看: 屏幕右=-Y) ----
img=Image.new('RGB',(int((yy1-yy0)*S),int((zz1-zz0)*S)),(248,248,250)); d=ImageDraw.Draw(img)
def pW(v): return ((yy1-v[1])*S, (zz1-v[2])*S)
for i in np.argsort(-pp[:,1]):
    if nn[i,0] > -0.2: continue
    col = DARK if pp[i,0] < 78.60 else GREY
    d.polygon([pW(v) for v in B.vertices[B.faces[i]]], fill=col, outline=(190,192,198))
img.save('v62_B_west.png'); print('saved v62_B_west.png')

# ---- 凹窗区域俯视(南北字+影带) ----
S=7.0; x0,x1,y0,y1 = 80,140,70,255
img=Image.new('RGB',(int((x1-x0)*S),int((y1-y0)*S)),(252,252,254)); d=ImageDraw.Draw(img)
def pW2(v): return ((v[0]-x0)*S, (y1-v[1])*S)
pp,nn = normals(B)
for i in np.argsort(pp[:,2]):
    if nn[i,2] < 0.2: continue   # 只画朝上的面
    col = WHITE
    if pp[i,2] > 7.55 and 86 < pp[i,0] < 132: col = DARK   # 窗底板凸起=南北字
    d.polygon([pW2(v) for v in B.vertices[B.faces[i]]], fill=col, outline=(215,217,223))
for m in (N47,N48):
    ppn,_ = normals(m)
    for i in range(len(ppn)):
        if m.face_normals[i,2] < 0.2: continue
        d.polygon([pW2(v) for v in m.vertices[m.faces[i]]], fill=(90,90,95), outline=(60,60,65))
img.save('v62_window.png'); print('saved v62_window.png')

# ---- 整板俯视 ----
S=2.6; x0,x1,y0,y1 = 30,240,30,290
img=Image.new('RGB',(int((x1-x0)*S),int((y1-y0)*S)),(252,252,254)); d=ImageDraw.Draw(img)
def pP(v): return ((v[0]-x0)*S, (y1-v[1])*S)
for m,col in [(B,GREY),(A,WHITE),(IL,BLUE)]:
    ppm,nnm = normals(m)
    for i in np.argsort(ppm[:,2]):
        if nnm[i,2] < 0.2: continue
        d.polygon([pP(v) for v in m.vertices[m.faces[i]]], fill=col, outline=(205,207,213) if col!=BLUE else (25,50,160))
img.save('v62_plate.png'); print('saved v62_plate.png')
