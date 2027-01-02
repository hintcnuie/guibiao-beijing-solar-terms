#!/usr/bin/env python3
"""用 v6.5 3MF 实物模型核实互动页各节气影长：
- 从 3MF 读入立起表片（B 装配系）与 A 板嵌字/刻线，投影表片全部三角形到圭面 z=7.5 得影子轮廓与影尖；
- 与理论 L=H_FLOOR·tan(φ−δ) 及页面默认（H=80, Y0=70.2）逐项对比。"""
import os, zipfile, numpy as np, trimesh, xml.etree.ElementTree as ET

def footprint(V, F, cot, z0, x0, x1, y0, y1, res=0.25):
    """把网格三角形沿正午光线投影到 z=z0 平面并栅格化（阴影轮廓）。"""
    nx = int(round((x1-x0)/res)); ny = int(round((y1-y0)/res))
    M = np.zeros((ny, nx), dtype=bool)
    P = np.c_[V[:,0], V[:,1] + (V[:,2]-z0)*cot]
    for f in F:
        a,b,c = P[f[0]], P[f[1]], P[f[2]]
        xs = [a[0],b[0],c[0]]; ys=[a[1],b[1],c[1]]
        i0=max(0,int((min(xs)-x0)/res)); i1=min(nx,int((max(xs)-x0)/res)+2)
        j0=max(0,int((min(ys)-y0)/res)); j1=min(ny,int((max(ys)-y0)/res)+2)
        if i1<=i0 or j1<=j0: continue
        gx = x0+(np.arange(i0,i1)+0.5)*res; gy = y0+(np.arange(j0,j1)+0.5)*res
        GX, GY = np.meshgrid(gx, gy)
        den = (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
        if abs(den) < 1e-12: continue
        w1 = ((GX-a[0])*(c[1]-a[1]) - (GY-a[1])*(c[0]-a[0]))/den
        w2 = ((b[0]-a[0])*(GY-a[1]) - (b[1]-a[1])*(GX-a[0]))/den
        m = (w1>=-1e-9)&(w2>=-1e-9)&(w1+w2<=1+1e-9)
        M[j0:j1, i0:i1] |= m
    return M, (x0,x1,y0,y1,res)
MF = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v6修订版.3mf'
NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
def mat4(s):
    v=[float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],[v[1],v[4],v[7],v[10]],[v[2],v[5],v[8],v[11]],[0,0,0,1]],float)
def mesh_of(root, oid):
    for o in root.iter(NS+'object'):
        if o.attrib.get('id')==str(oid):
            m=o.find(NS+'mesh'); V=np.array([[float(v.attrib['x']),float(v.attrib['y']),float(v.attrib['z'])] for v in m.iter(NS+'vertex')])
            F=np.array([[int(t.attrib['v1']),int(t.attrib['v2']),int(t.attrib['v3'])] for t in m.iter(NS+'triangle')])
            return trimesh.Trimesh(V,F,process=False)
z=zipfile.ZipFile(MF); main=ET.fromstring(z.read('3D/3dmodel.model')); res=main.find(NS+'resources')
items={it.attrib['objectid']:mat4(it.attrib['transform']) for it in main.find(NS+'build').findall(NS+'item')}
o4=ET.fromstring(z.read('3D/Objects/object_4.model')); o7=ET.fromstring(z.read('3D/Objects/object_7.model')); vin=ET.fromstring(z.read('3D/Objects/v6_inlay.model'))
obj={o.attrib['id']:o for o in res.findall(NS+'object')}
def comp_T(o,oid):
    for c in o.find(NS+'components').findall(NS+'component'):
        if c.attrib['objectid']==str(oid): return mat4(c.attrib['transform'])
SHIFT_A=np.array([-66.52,0.44,10.939])
G=mesh_of(o4,'1'); G.apply_transform(items['3']@comp_T(obj['3'],'1'))
IA=mesh_of(vin,'100'); IA.apply_transform(items['31']@comp_T(obj['31'],'100')); IA.apply_translation(SHIFT_A)
# 立起变换（印刷姿态 → B 装配系），dz=-1.0341（v6.5 挂孔落位）
dz=-1.0341
Vg=np.c_[G.vertices[:,0]-121.111, 80.7327+(3.75-G.vertices[:,2]), 11.2498+dz+(G.vertices[:,1]-154.3875)]
G2=G.copy(); G2.vertices=Vg
print('立起表片 bounds(B系): x %.3f–%.3f y %.3f–%.3f z %.3f–%.3f'%(Vg[:,0].min(),Vg[:,0].max(),Vg[:,1].min(),Vg[:,1].max(),Vg[:,2].min(),Vg[:,2].max()))
print('表片顶点数', len(Vg), '面', len(G2.faces))
# 圭面范围（B 系，从 verify_v65 实测：x 93.38–124.38，y 至 233.76；窗口南沿 76.73）
FLOOR_X0, FLOOR_X1, FLOOR_YMAX = 93.38, 124.38, 233.76
# 新刻线（v6.5）：从 IA 顶面 z>15 顶点按 x 区间分左右列，按 y 聚类求中心
Vt=IA.vertices[IA.vertices[:,2]>15.0]
def centers(xlo,xhi):
    ys=np.sort(Vt[(Vt[:,0]>xlo)&(Vt[:,0]<xhi)][:,1])
    # 按 2mm 间隔分簇
    cl=[]; s=[ys[0]]
    for v in ys[1:]:
        if v-s[-1]>2.0: cl.append(s); s=[]
        s.append(v)
    cl.append(s)
    return [round((min(c)+max(c))/2,2) for c in cl]
cL=centers(91.7,93.8); cR=centers(124.2,126.95)
print('刻线中心(左列 B系):', cL); print('刻线中心(右列 B系):', cR)
ticks_sorted = sorted([(v,'?' ) for v in cL+cR])
TERMS=['夏至','小暑','大暑','立秋','处暑','白露','秋分','寒露','霜降','立冬','小雪','大雪','冬至']
EPS=np.radians(23.4393); PHI=39.9042; H_MODEL=74.698; Y0_MODEL=84.043; Y0_PAGE=70.2; H_PAGE=80.0
rows=[]
print('\n%-4s %8s %7s %8s %9s %9s %9s %9s %8s %10s %10s' % ('节气','δ°','α°','cotα','理论L','投影L','模型刻线Y','页面L','页面Y','L误差','Y误差'))
for k,t in enumerate(TERMS):
    lam=90+15*k
    dec=np.degrees(np.arcsin(np.sin(EPS)*np.sin(np.radians(lam))))
    alpha=90-(PHI-dec); cot=np.tan(np.radians(PHI-dec))
    L_th=H_MODEL*cot
    # 投影表片全部三角形到圭面 z=7.5（装配系）
    M,(x0,x1,y0,y1,res)=footprint(Vg, G2.faces, cot, 7.5, 92.0, 126.0, 96.0, 236.0, res=0.02)
    xs=x0+(np.arange(M.shape[1])+0.5)*res; ys=y0+(np.arange(M.shape[0])+0.5)*res
    inx=(xs>=FLOOR_X0)&(xs<=FLOOR_X1)
    ys_sh=ys[np.any(M[:,inx],axis=1)]
    tip_asm=ys_sh.max()
    tip_A=tip_asm-0.44
    L_proj=tip_A-Y0_MODEL
    # 刻线（B系 → A系 −0.44）
    tick_asm=min((v for v in cL+cR), key=lambda v: abs(v-tip_asm))
    tick_A=tick_asm-0.44
    L_page=H_PAGE*cot; Y_page=Y0_PAGE+L_page
    rows.append(dict(term=t, lam=lam, dec=dec, alpha=alpha, cot=cot, L_th=L_th, L_proj=L_proj, tip_A=tip_A, tick_A=tick_A, L_page=L_page, Y_page=Y_page, dL=L_page-L_proj, dY=Y_page-tip_A))
    print('%-4s %8.3f %7.3f %8.4f %9.2f %9.2f %9.2f %9.2f %8.2f %+10.2f %+10.2f' % (t,dec,alpha,cot,L_th,L_proj,tick_A,L_page,Y_page,L_page-L_proj,Y_page-tip_A))
# 影子右侧（y）影子是否落在圭面内：检查投影在圭面内最大 y / 是否越界
print('\n越界检查: ', [(r['term'], round(float(r['tip_A']),2)) for r in rows if r['tip_A']>FLOOR_YMAX] or '无（全部影尖落在圭面北沿 233.76 内）')
# 检查光线从表顶到影尖是否穿过 A 板窗口（是否被 A 板遮挡）
print('\n遮挡检查（表顶北缘→影尖直线在 A 板高度 z=10.94~15 是否都在窗口内）:')
for k,t in enumerate(TERMS):
    cot=rows[k]['cot']; ok=True
    zs=np.linspace(10.94,15.0,10)
    ys_ray=84.483+(82.2-zs)*cot
    # 窗口装配系 y 范围 76.73–233.76, x 93.38–124.38
    inwin=np.all((ys_ray>76.73)&(ys_ray<233.76))
    print('  %-4s 窗口内 y(z=15)=%.2f y(z=10.94)=%.2f %s'%(t, ys_ray[-1], ys_ray[0], 'OK' if inwin else '!! 穿出窗口'))
import csv
OUT_CSV=os.path.join(os.path.dirname(os.path.abspath(__file__)),'html_vs_model_v65.csv')
with open(OUT_CSV,'w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['节气','黄经','赤纬','正午高度','cot α','模型理论L(mm)','模型投影L(mm)','模型刻线Y_印刷系','页面默认L(H=80)','页面3MF Y(70.2+L)','页面L误差','页面Y误差'])
    for r in rows: w.writerow([r['term'],r['lam'],round(r['dec'],4),round(r['alpha'],4),round(r['cot'],5),round(r['L_th'],3),round(r['L_proj'],3),round(r['tick_A'],2),round(r['L_page'],3),round(r['Y_page'],3),round(r['dL'],3),round(r['dY'],3)])
print('\nsaved', OUT_CSV)