import xml.etree.ElementTree as ET, numpy as np, os
from PIL import Image, ImageDraw
BASE='/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work'
NS='{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P='{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
def mat(s):
    v=[float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])
def load_model(path):
    r=ET.parse(path).getroot(); objs={}
    for o in r.findall(NS+'resources/'+NS+'object'):
        oid=o.attrib['id']; mesh=o.find(NS+'mesh'); verts=None; tris=None
        if mesh is not None:
            vs=mesh.find(NS+'vertices')
            verts=np.array([[float(p.attrib['x']),float(p.attrib['y']),float(p.attrib['z'])] for p in vs.findall(NS+'vertex')])
            ts=mesh.find(NS+'triangles')
            tris=np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in ts.findall(NS+'triangle')])
        comps=[(c.attrib.get(P+'path'),c.attrib['objectid'],mat(c.attrib['transform']) if 'transform' in c.attrib else np.eye(4)) for c in o.findall(NS+'components/'+NS+'component')]
        objs[oid]=(verts,tris,comps)
    return objs
main=load_model(os.path.join(BASE,'3D/3dmodel.model')); cache={}
def get_model(path):
    if path not in cache: cache[path]=load_model(os.path.normpath(os.path.join(BASE,path.lstrip('/'))))
    return cache[path]
comps=[]
def traverse(path,oid,M,label,top):
    mods=get_model(path) if path else main
    verts,tris,cs=mods[oid]
    if verts is not None:
        V=verts@M[:3,:3].T+M[:3,3]
        comps.append((top,label,path,oid,V,tris))
    for sp,soid,Sm in cs: traverse(sp or path,soid,M@Sm,label+'/'+soid,top)
for item in ET.parse(os.path.join(BASE,'3D/3dmodel.model')).getroot().findall(NS+'build/'+NS+'item'):
    top='build/'+item.attrib['objectid']
    traverse(None,item.attrib['objectid'],mat(item.attrib.get('transform','1 0 0 0 1 0 0 0 1 0 0 0')),top,top)
for top in ['build/3','build/31','build/49']:
    sel=[c for c in comps if c[0]==top]
    V=np.concatenate([c[4] for c in sel])
    print(top,'parts',len(sel),'bbox',np.round(V.min(0),2),np.round(V.max(0),2),'size',np.round(V.max(0)-V.min(0),2))
    for t,l,p,oid,v,tri in sel:
        if len(v)>1000:
            print('   MAIN',l,p,oid,len(v),np.round(v.min(0),2),np.round(v.max(0),2))

# render top and side views of main meshes
def render(V,tris,ax1,ax2,out,scale=2.5):
    # ax1 horizontal, ax2 vertical
    a,b=V[:,ax1],V[:,ax2]; z=V[:,2]
    mn1,mx1=a.min(),a.max(); mn2,mx2=b.min(),b.max()
    W=int((mx1-mn1)*scale)+40; H=int((mx2-mn2)*scale)+40
    img=Image.new('RGB',(W,H),(30,30,30)); d=ImageDraw.Draw(img)
    def pt(x,y): return (int(20+(x-mn1)*scale), int(H-20-(y-mn2)*scale))
    # draw triangles sorted by mean z
    order=np.argsort(z[tris].mean(axis=1))
    for idx in order:
        t=tris[idx]; pts=[pt(a[k],b[k]) for k in t]
        zz=z[t].mean()
        col=(int(60+min(zz,12)*14), int(150+min(zz,12)*6), 220)
        d.polygon(pts,fill=col)
    img.save(out)
    print('saved',out,W,H,'range',np.round([mn1,mx1,mn2,mx2],2))

for top,label,path,oid in [('build/3','top_plate','/3D/Objects/object_4.model','1'),('build/31','lower_A','/3D/Objects/object_7.model','4'),('build/49','lower_B','/3D/Objects/object_6.model','32')]:
    c=[x for x in comps if x[0]==top and x[3]==oid and x[2]==path][0]
    V,tris=c[4],c[5]
    render(V,tris,0,1,f'{BASE}/{label}_xy.png')
    render(V,tris,1,2,f'{BASE}/{label}_yz.png',scale=3)
    render(V,tris,0,2,f'{BASE}/{label}_xz.png',scale=3)
