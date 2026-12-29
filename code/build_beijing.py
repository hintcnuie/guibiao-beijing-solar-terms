import os, re, shutil, zipfile, math, csv, datetime
import numpy as np
import xml.etree.ElementTree as ET

SRC='/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-测量3mf.3mf'
OUT='/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N.3mf'
WORK='/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/edited'
if os.path.exists(WORK): shutil.rmtree(WORK)
os.makedirs(WORK)

with zipfile.ZipFile(SRC,'r') as z:
    for info in z.infolist():
        try:
            name=info.filename.encode('cp437').decode('gbk')
        except Exception:
            name=info.filename
        if name.startswith('Auxiliaries/Model Pictures') or name.startswith('Auxiliaries/Profile Pictures') or name.startswith('Auxiliaries/.thumbnails'):
            continue
        data=z.read(info)
        outpath=os.path.join(WORK,name)
        os.makedirs(os.path.dirname(outpath),exist_ok=True)
        open(outpath,'wb').write(data)

NS='{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P='{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
ET.register_namespace('',NS.strip('{}'))
ET.register_namespace('p',P.strip('{}'))

PHI=39.9042   # Beijing latitude (Tiananmen)
LON=116.4074  # Beijing longitude
EPS=23.4393   # obliquity of ecliptic
H=80.0        # gnomon height above shadow plane (mm)
Y0=70.2       # south face of vertical blade (mm, in 3MF assembly Y)

terms=['夏至','小暑','大暑','立秋','处暑','白露','秋分','寒露','霜降','立冬','小雪','大雪','冬至']
lam=[90+15*k for k in range(13)]
delta=[math.degrees(math.asin(math.sin(math.radians(EPS))*math.sin(math.radians(l)))) for l in lam]
L=[H*math.tan(math.radians(PHI-d)) for d in delta]
YNEW=[Y0+x for x in L]
YOLD=85.4+12.233*np.arange(13)

def match_k(y): return int(np.argmin(np.abs(YOLD-y)))

# ---- 1. Move ticks and labels in 3D/3dmodel.model (object 31 components) ----
mpath=os.path.join(WORK,'3D/3dmodel.model')
tree=ET.parse(mpath); root=tree.getroot()
res=root.find(NS+'resources')
obj31=[o for o in res.findall(NS+'object') if o.attrib['id']=='31'][0]
comps=obj31.find(NS+'components').findall(NS+'component')
cfg=ET.parse(os.path.join(WORK,'Metadata/model_settings.config')).getroot()
obj_cfg=[o for o in cfg.findall('object') if o.attrib['id']=='31'][0]
part_names=[[m.attrib['value'] for m in p.findall('metadata') if m.attrib.get('key')=='name'] for p in obj_cfg.findall('part')]

# verified component index -> solar-term step k (0=夏至 ... 12=冬至)
KMAP={1:0,18:3,19:6,20:9,21:12, 22:0,23:3,24:6,25:9,26:12,
      27:11,28:10,29:8,30:7,31:5,32:4,33:2,34:1,
      35:11,36:10,37:8,38:7,39:5,40:4,41:2,42:1}
# cache mesh vertices of external object files
VERTCACHE={}
def get_verts(path,oid):
    key=(path,oid)
    if key not in VERTCACHE:
        t=ET.parse(os.path.join(WORK,path.lstrip('/'))).getroot()
        o=[x for x in t.findall(NS+'resources/'+NS+'object') if x.attrib['id']==oid][0]
        vs=o.find(NS+'mesh/'+NS+'vertices')
        VERTCACHE[key]=np.array([[float(p.attrib['x']),float(p.attrib['y']),float(p.attrib['z'])] for p in vs.findall(NS+'vertex')])
    return VERTCACHE[key]
def mat4(s):
    v=[float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])
moves=[]
for i,c in enumerate(comps):
    if i not in KMAP: continue
    k=KMAP[i]
    oid=c.attrib['objectid']
    t=[float(x) for x in c.attrib['transform'].split()]
    path=c.attrib[P+'path']
    M=mat4(c.attrib['transform'])
    V=get_verts(path,oid)@M[:3,:3].T+M[:3,3]
    y_world=(V[:,1].min()+V[:,1].max())/2+160.21714
    assert abs(y_world-YOLD[k])<2.0, (i,k,y_world,YOLD[k])
    nm=part_names[i][0] if i<len(part_names) and part_names[i] else ''
    dy=float(YNEW[k]-y_world)
    t[10]+=dy
    c.attrib['transform']=' '.join(f'{v:.9g}' for v in t)
    moves.append((i,oid,nm,round(y_world,2),round(YNEW[k],2),round(dy,2),k))
print('moved components:',len(moves))
for m in moves: print('  ',m)

# update metadata
for m in root.findall(NS+'metadata'):
    if m.attrib.get('name')=='Title':
        m.text='圭表 24节气观察工具（北京版 39.9°N）'
    if m.attrib.get('name')=='Description':
        m.text=('&lt;p&gt;北京版圭表（北纬39.9042°、东经116.4074°）：表高80 mm，24节气刻度按正午真太阳时影长 L = H × tan(φ − δ) 精确排布。&lt;/p&gt;'
                '&lt;p&gt;使用：南北放置，表片竖直且北侧贴紧刻度窗南沿，正午（真太阳时，北京时间约12:14±16分，或转到影长最短时）读取窗内影尖所指节气。&lt;/p&gt;')
tree.write(mpath,encoding='utf-8',xml_declaration=True)

# ---- 2. Bake blade shortening into 3D/Objects/object_4.model ----
bpath=os.path.join(WORK,'3D/Objects/object_4.model')
btree=ET.parse(bpath); broot=btree.getroot()
bobj={o.attrib['id']:o for o in broot.findall(NS+'resources/'+NS+'object')}
s=H/158.1
y_pivot_local=(232.2093702-153.159369)/1.5  # local Y in object 3 coords of blade bottom edge

def mat4(s):
    v=[float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])
def scale_local_y(verts, M):
    # apply M (component transform in object-3 space), scale Y about y_pivot_local, then inverse M
    Vh=np.hstack([verts,np.ones((len(verts),1))])
    W=(Vh@M.T)[:,:3]
    W[:,1]=y_pivot_local+s*(W[:,1]-y_pivot_local)
    Wh=np.hstack([W,np.ones((len(W),1))])
    return (Wh@np.linalg.inv(M).T)[:,:3]

for c in obj_root_comps if False else [o for o in res.findall(NS+'object') if o.attrib['id']=='3'][0].find(NS+'components').findall(NS+'component'):
    oid=c.attrib['objectid']
    M=mat4(c.attrib.get('transform','1 0 0 0 1 0 0 0 1 0 0 0'))
    mesh=bobj[oid].find(NS+'mesh')
    vs=mesh.find(NS+'vertices')
    V=np.array([[float(p.attrib['x']),float(p.attrib['y']),float(p.attrib['z'])] for p in vs.findall(NS+'vertex')])
    V2=scale_local_y(V,M)
    for p,row in zip(vs.findall(NS+'vertex'),V2):
        p.attrib['x']=f'{row[0]:.6f}'; p.attrib['y']=f'{row[1]:.6f}'; p.attrib['z']=f'{row[2]:.6f}'
    print('baked blade scale for object',oid,'factor',round(s,5))
btree.write(bpath,encoding='utf-8',xml_declaration=True)

# ---- 3. Repack 3MF ----
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED) as z:
    for dirpath,_,files in os.walk(WORK):
        for f in sorted(files):
            full=os.path.join(dirpath,f)
            arc=os.path.relpath(full,WORK).replace(os.sep,'/')
            z.write(full,arc)
print('wrote',OUT,os.path.getsize(OUT))

# ---- 4. Calculation table CSV ----
dates=[(6,21),(7,7),(7,22),(8,7),(8,23),(9,7),(9,23),(10,8),(10,23),(11,7),(11,22),(12,7),(12,21)]
def eot(n):
    B=2*math.pi*(n-81)/364
    return 9.87*math.sin(2*B)-7.53*math.cos(B)-1.5*math.sin(B)
csvpath='/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/Beijing_solar_terms.csv'
with open(csvpath,'w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['节气','太阳黄经(°)','赤纬(°)','正午太阳高度(°)','影长L(mm) H=80','距表南面(mm)','3MF_Y坐标(mm)','参考日期','真太阳时(北京时间)'])
    for k in range(13):
        N=datetime.date(2026,*dates[k]).timetuple().tm_yday
        E=eot(N); noon=12+ (120-LON)*4/60 - E/60
        hh=int(noon); mm=int(round((noon-hh)*60))
        if mm==60: hh+=1; mm=0
        w.writerow([terms[k],lam[k],round(delta[k],3),round(90-PHI+delta[k],3),round(L[k],2),round(L[k],2),round(YNEW[k],2),f'约{dates[k][0]}/{dates[k][1]}',f'{hh:02d}:{mm:02d}'])
print('wrote',csvpath)
