import xml.etree.ElementTree as ET, numpy as np, os, re
BASE='/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work'
NS='{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P='{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'

def mat(s):
    v=[float(x) for x in s.split()]
    # 3MF column-major 3x4
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]])

def load_model(path):
    r=ET.parse(path).getroot()
    objs={}
    for o in r.findall(NS+'resources/'+NS+'object'):
        oid=o.attrib['id']
        mesh=o.find(NS+'mesh')
        verts=None; tris=None
        if mesh is not None:
            vs=mesh.find(NS+'vertices')
            verts=np.array([[float(p.attrib['x']),float(p.attrib['y']),float(p.attrib['z'])] for p in vs.findall(NS+'vertex')])
            ts=mesh.find(NS+'triangles')
            tris=np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in ts.findall(NS+'triangle')])
        comps=[(c.attrib.get(P+'path'),c.attrib['objectid'],mat(c.attrib['transform']) if 'transform' in c.attrib else np.eye(4)) for c in o.findall(NS+'components/'+NS+'component')]
        objs[oid]=(verts,tris,comps)
    return objs

main=load_model(os.path.join(BASE,'3D/3dmodel.model'))
cache={}

def get_model(path):
    if path not in cache:
        p=os.path.normpath(os.path.join(BASE, path.lstrip('/')))
        cache[path]=load_model(p)
    return cache[path]

all_components=[]
def traverse(path, oid, M, label):
    mods=get_model(path) if path else main
    verts,tris,comps=mods[oid]
    if verts is not None:
        V=verts @ M[:3,:3].T + M[:3,3]
        all_components.append((label,path,oid,V,tris))
    for subpath,soid,Sm in comps:
        p=subpath or path
        traverse(p,soid,M@Sm,label+f'/{soid}')

for item in main['build_items'] if False else ET.parse(os.path.join(BASE,'3D/3dmodel.model')).getroot().findall(NS+'build/'+NS+'item'):
    M=mat(item.attrib.get('transform','1 0 0 0 1 0 0 0 1 0 0 0'))
    traverse(None,item.attrib['objectid'],M,'build/'+item.attrib['objectid'])

# separate by top-level build item
items=['build/3','build/31','build/49']
for it in items:
    sel=[c for c in all_components if c[0].startswith(it)]
    V=np.concatenate([c[3] for c in sel])
    print(it,'parts',len(sel),'verts',len(V),'bbox min',np.round(V.min(0),3),'max',np.round(V.max(0),3),'size',np.round(V.max(0)-V.min(0),3))
print('--- top parts by bbox ---')
for it in items:
    print('==',it)
    sel=[c for c in all_components if c[0].startswith(it)]
    # group by first-level component (path/objectid) - actually print all with > 100 verts sorted by z size
    for label,path,oid,V,tris in sel:
        mn,mx=V.min(0),V.max(0)
        sz=mx-mn
        if len(V)>500:
            print(f'  {label:12s} {path:28s} oid={oid:3s} n={len(V):6d} min={np.round(mn,2)} max={np.round(mx,2)} size={np.round(sz,2)}')
np.save(os.path.join(BASE,'components.npy'), np.array([c[0] for c in all_components],dtype=object), allow_pickle=True)
