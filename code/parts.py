import xml.etree.ElementTree as ET, numpy as np, os
exec(open('/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/analyze2.py').read().split('# render top')[0])
cfg=ET.parse(os.path.join(BASE,'Metadata/model_settings.config')).getroot()
for obj in cfg.findall('object'):
    oid=obj.attrib['id']
    parts=[]
    for p in obj.findall('part'):
        nm=[m.attrib['value'] for m in p.findall('metadata') if m.attrib.get('key')=='name']
        parts.append((p.attrib.get('id'),nm[0] if nm else '?'))
    # corresponding main model object
    mo=main[oid]
    if mo[2]:
        print('=== BUILD OBJ',oid, 'nparts cfg',len(parts),'ncomp',len(mo[2]))
        # build transform
        bitem=[i for i in ET.parse(os.path.join(BASE,'3D/3dmodel.model')).getroot().findall(NS+'build/'+NS+'item') if i.attrib['objectid']==oid][0]
        BM=mat(bitem.attrib.get('transform','1 0 0 0 1 0 0 0 1 0 0 0'))
        for i,(sp,soid,Sm) in enumerate(mo[2]):
            nm=parts[i][1] if i<len(parts) else '?'
            M=BM@Sm
            # load mesh of sp/soid
            verts=get_model(sp)[soid][0]
            V=verts@M[:3,:3].T+M[:3,3]
            ctr=V.mean(0); mn,mx=V.min(0),V.max(0)
            print(f'  {i:2d} id={soid:3s} name={nm:14s} ctr={np.round(ctr,2)} z=[{mn[2]:.2f},{mx[2]:.2f}] x=[{mn[0]:.2f},{mx[0]:.2f}] y=[{mn[1]:.2f},{mx[1]:.2f}]')
