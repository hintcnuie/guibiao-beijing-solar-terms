#!/usr/bin/env python3
"""北京版圭表 v2：竖排放大蓝色齐平嵌字 + 大尺寸加固连接结构。

基于「圭表-北京版-39.9N.3mf」生成新 3MF，保留原有三个打印件的排布与北京节气刻度。
"""
import os, sys, math, zipfile, copy, json
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
import mapbox_earcut
from shapely.geometry import Polygon, Point, box, polygon as shp_polygon
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glyphs
glyphs.set_font('/System/Library/Fonts/STHeiti Light.ttc', 1)  # Heiti SC Light，细笔画适合小字
glyph_polygon = glyphs.glyph_polygon

SRC = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N.3mf'
OUT = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v2彩色加固.3mf'
NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
R = '{http://schemas.openxmlformats.org/package/2006/relationships}'
BBL = '{http://schemas.bambulab.com/package/2021}'
ET.register_namespace('', NS.strip('{}'))
ET.register_namespace('p', P.strip('{}'))
ET.register_namespace('BambuStudio', BBL.strip('{}'))

TERMS = ['夏至','小暑','大暑','立秋','处暑','白露','秋分','寒露','霜降','立冬','小雪','大雪','冬至']
YNEW = [93.84, 95.13, 98.93, 105.10, 113.51, 124.15, 137.10, 152.50, 170.33, 189.88, 209.07, 223.88, 229.56]
CH = 0.50          # 嵌字深度 / 厚度 (mm)
Z_TOP_A = 4.06     # A 板顶面
Z_BOT_A = Z_TOP_A - CH

# ---------- 基础工具 ----------
def mat4(s):
    v = [float(x) for x in s.split()]
    return np.array([[v[0],v[3],v[6],v[9]],
                     [v[1],v[4],v[7],v[10]],
                     [v[2],v[5],v[8],v[11]],
                     [0,0,0,1]], dtype=float)

def str4(M):
    v = [M[0,0],M[1,0],M[2,0], M[0,1],M[1,1],M[2,1], M[0,2],M[1,2],M[2,2], M[0,3],M[1,3],M[2,3]]
    return ' '.join(f'{x:.9g}' for x in v)

def transform_mesh(m, T):
    out = m.copy()
    out.apply_transform(T)
    return out

def poly_extrude(geom, z0, z1):
    """2D Shapely 多边形（可带洞、可 MultiPolygon）挤出为封闭 3D 网格。"""
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    V, F = [], []
    for poly in polys:
        if poly.is_empty or poly.area < 1e-6: continue
        poly = shp_polygon.orient(poly.buffer(0).simplify(0.004, preserve_topology=True), sign=1.0)
        if poly.is_empty or poly.area < 1e-6: continue
        exterior = np.array(poly.exterior.coords)[:-1]
        holes = [np.array(r.coords)[:-1] for r in poly.interiors if r.area > 1e-5]
        rings = [exterior] + holes
        coords = np.vstack(rings).astype(np.float64)
        lengths = np.array([len(r) for r in rings], dtype=np.uint32)
        tri = mapbox_earcut.triangulate_float64(coords, np.cumsum(lengths)).reshape(-1, 3)
        expected = len(coords) + 2*len(holes) - 2
        if len(tri) < expected:
            # 退化环导致 earcut 漏三角，用轻微简化重试
            poly = shp_polygon.orient(poly.simplify(0.015, preserve_topology=True), sign=1.0)
            exterior = np.array(poly.exterior.coords)[:-1]
            holes = [np.array(r.coords)[:-1] for r in poly.interiors if r.area > 1e-5]
            rings = [exterior] + holes
            coords = np.vstack(rings).astype(np.float64)
            lengths = np.array([len(r) for r in rings], dtype=np.uint32)
            tri = mapbox_earcut.triangulate_float64(coords, np.cumsum(lengths)).reshape(-1, 3)
        base = len(V); n = len(coords)
        V.extend([[x, y, z0] for x, y in coords])
        V.extend([[x, y, z1] for x, y in coords])
        for a, b, c in tri:
            F.append([base+n+a, base+n+b, base+n+c])   # 顶面 +Z
            F.append([base+c, base+b, base+a])         # 底面 -Z
        off = 0
        for rl in lengths:
            for i in range(rl):
                j = (i+1) % rl
                a, b = base+off+i, base+off+j
                F.append([a, b, n+b])
                F.append([a, n+b, n+a])
            off += rl
    if not F: return None
    return trimesh.Trimesh(vertices=np.array(V), faces=np.array(F), process=False)

def merge_meshes(ms):
    ms = [m for m in ms if m is not None and len(m.faces) > 0]
    return trimesh.util.concatenate(ms)

def mesh_to_xml_obj(mesh, obj_id, name='mesh'):
    """输出 <object> XML 元素，顶点与三角形直接写入。"""
    o = ET.Element(NS+'object', {'id': str(obj_id), 'type': 'model', 'name': name})
    mesh_el = ET.SubElement(o, NS+'mesh')
    vs = ET.SubElement(mesh_el, NS+'vertices')
    for x, y, z in mesh.vertices:
        ET.SubElement(vs, NS+'vertex', {'x': f'{x:.6f}', 'y': f'{y:.6f}', 'z': f'{z:.6f}'})
    ts = ET.SubElement(mesh_el, NS+'triangles')
    for a, b, c in mesh.faces:
        ET.SubElement(ts, NS+'triangle', {'v1': str(int(a)), 'v2': str(int(b)), 'v3': str(int(c))})
    return o

def obj_from_xml(xmlroot, oid):
    o = [x for x in xmlroot.findall(NS+'resources/'+NS+'object') if x.attrib['id'] == str(oid)][0]
    vs = o.find(NS+'mesh/'+NS+'vertices'); ts = o.find(NS+'mesh/'+NS+'triangles')
    V = np.array([[float(p.attrib['x']), float(p.attrib['y']), float(p.attrib['z'])] for p in vs.findall(NS+'vertex')])
    F = np.array([[int(t.attrib['v1']), int(t.attrib['v2']), int(t.attrib['v3'])] for t in ts.findall(NS+'triangle')])
    return trimesh.Trimesh(vertices=V, faces=F, process=False)

def set_obj_mesh(xmlroot, oid, mesh):
    o = [x for x in xmlroot.findall(NS+'resources/'+NS+'object') if x.attrib['id'] == str(oid)][0]
    old = o.find(NS+'mesh')
    o.remove(old)
    new = mesh_to_xml_obj(mesh, oid)
    o.append(new.find(NS+'mesh'))

# ---------- 字形放置 ----------
# 在照片视角：水平 = 模型 Y（板长），垂直 = 模型 X（板宽）。
# 竖排 = 两字沿 X 上下叠放，每字在照片中保持正立（字形局部 up = +X，阅读方向 = -X）。
def vertical_term_polygon(term, center_y, x_top, ch=5.8, bold=0.14):
    """返回模型 XY 平面中的两字竖排多边形；x_top 为上方（较大 X）那字的中心 X。"""
    parts = []
    for idx, c in enumerate(term):
        g = glyph_polygon(c, scale=ch, bold=bold)
        # 字形局部坐标 (u 右, v 上) -> 照片坐标 (u 右沿 Y, v 上沿 X)
        # 模型坐标: X = v + x_top - idx*(ch+0.35) - ch/2, Y = -u + center_y + ch/2
        def map_pt(x, y):
            return (x_top - idx*(ch+0.35) - ch/2 + y,
                    center_y + ch/2 - x)
        polys = list(g.geoms) if hasattr(g, 'geoms') else [g]
        for p in polys:
            parts.append(Polygon([map_pt(x, y) for x, y in p.exterior.coords],
                                 [[map_pt(x, y) for x, y in r.coords] for r in p.interiors]))
    out = unary_union(parts)
    return out

def horizontal_side_polygon(term, center_y, z_center, ch=7.0, bold=0.14, flip_y=False):
    """返回底座侧面 YZ 平面中的横排双字多边形（坐标 (Y, Z)）。"""
    parts = []
    total = 2*ch + 0.5
    for idx, c in enumerate(term):
        g = glyph_polygon(c, scale=ch, bold=bold)
        u0 = idx*(ch+0.5)
        def map_pt(x, y):
            u = u0 + x
            # 从 -X 侧观察时屏幕右方为 -Y，整体沿 Y 镜像后从外侧阅读为正立
            if flip_y: u = total - u
            return (center_y - total/2 + u, z_center - ch/2 + y)
        polys = list(g.geoms) if hasattr(g, 'geoms') else [g]
        for p in polys:
            parts.append(Polygon([map_pt(x, y) for x, y in p.exterior.coords],
                                 [[map_pt(x, y) for x, y in r.coords] for r in p.interiors]))
    return unary_union(parts)

# ---------- 新布局 ----------
# 13 节气分左右两列，仅「小暑」需错位并用引线指向真实刻度
LEFT_K  = [0, 3, 5, 7, 9, 11]      # 夏至 立秋 白露 寒露 立冬 大雪
RIGHT_K = [2, 4, 6, 8, 10, 12]     # 大暑 处暑 秋分 霜降 小雪 冬至
TEXT_Y_OFFSET = {1: 88.0}          # 小暑文字错位到 y=88，引线连到 y=95.13
TEXT_SIDE = {1: 'R'}
for k in LEFT_K:  TEXT_SIDE[k] = 'L'
for k in RIGHT_K: TEXT_SIDE[k] = 'R'

def build_blue_inlay_A():
    """返回 A 板蓝色文字 + 刻线 + 错位引线（世界坐标 3D 网格）及用于挖槽的 2D 集合。"""
    geoms = []
    # 每个节气：竖排双字 + 短刻线（刻线位于文字与中央窗之间）
    for k, term in enumerate(TERMS):
        y = YNEW[k]
        side = TEXT_SIDE[k]
        ty = TEXT_Y_OFFSET.get(k, y)
        if side == 'L':
            x_top = 155.2
            tick = box(158.4, y-0.55, 160.24, y+0.55)
        else:
            x_top = 202.2
            tick = box(190.84, y-0.55, 193.4, y+0.55)
        txt = vertical_term_polygon(term, ty, x_top, ch=5.4, bold=0.10)
        geoms.append(txt); geoms.append(tick)
        if k in TEXT_Y_OFFSET:
            # 引线：从小暑文字连到其真实刻度
            if side == 'L': leader = box(157.0, min(ty,y)-0.3, 157.6, max(ty,y)+0.3)
            else:           leader = box(191.5, min(ty,y)-0.3, 192.1, max(ty,y)+0.3)
            geoms.append(leader)
    geom = unary_union(geoms)
    solid = poly_extrude(geom, Z_BOT_A, Z_TOP_A + 0.02)  # 顶面与板面几乎齐平，微凸 0.02mm 避免共面刀路冲突
    return geom, solid

# 底座侧面 8 个清晰蓝色嵌字（其余 8 个非夏至-冬至节气）
SIDE_LABELS = [
    ('雨水', 103.0, 139.0, 'R'),
    ('惊蛰', 140.0, 139.0, 'R'),
    ('小满', 177.0, 139.0, 'R'),
    ('芒种', 214.0, 139.0, 'R'),
    ('春分', 215.0,  78.94, 'L'),
    ('清明', 177.0,  78.94, 'L'),
    ('谷雨', 140.0,  78.94, 'L'),
    ('立夏', 103.0,  78.94, 'L'),
]

def build_blue_inlay_B():
    """返回底座侧壁蓝色嵌字（世界坐标）。"""
    meshes = []
    for term, cy, xwall, side in SIDE_LABELS:
        p2 = horizontal_side_polygon(term, cy, 7.0, ch=7.0, bold=0.10, flip_y=(side=='L'))
        if side == 'R':  # 右壁 +X：嵌入槽内并微凸 0.06mm，避免与壁面共面刀路
            x0, x1 = xwall - CH + 0.01, xwall + 0.06
        else:            # 左壁 -X
            x0, x1 = xwall - 0.06, xwall + CH - 0.01
        # 2D 坐标 (y,z) -> 3D，沿 X 挤出
        m = poly_extrude(p2, 0, CH)
        m.apply_transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]], float))
        meshes.append(m)
    return merge_meshes(meshes)

# ---------- 大尺寸加固连接结构 ----------
# B 板顶面 z=10.94，A 板底面 z=0；装配偏移 A = B + (66.76, -0.45, -10.94)
DX, DY, DZ = 66.76, -0.45, -10.94
PIN_XY_B = [(86.0, 74.0), (132.0, 74.0), (86.0, 246.0), (132.0, 246.0)]
BOLT_XY_B = [(86.0, 160.0), (132.0, 160.0)]
LATCH_XY_B = [(109.0, 118.0), (109.0, 202.0)]

def build_connectors_B():
    """B 板上的 4 个大定位销 + 2 个大卡扣（与主体一体成型）。"""
    parts = []
    for x, y in PIN_XY_B:
        parts.append(trimesh.creation.cylinder(radius=4.0, height=5.0, sections=48).apply_translation([x, y, 10.94+2.5]))
    for x, y in LATCH_XY_B:
        # 大卡扣：宽 10mm(Y) × 长 6mm(X) × 高 4.2mm，带导入斜面
        poly = Polygon([(x-3.0, y-5.0), (x+3.0, y-5.0), (x+3.0, y+5.0), (x-3.0, y+5.0)])
        parts.append(poly_extrude(poly, 10.94, 15.14))
        # 顶部倒角/凸唇（加宽 1.2mm 增加咬合）
        lip = Polygon([(x-3.0, y-6.0), (x+3.6, y-6.0), (x+3.6, y+6.0), (x-3.0, y+6.0)])
        parts.append(poly_extrude(lip, 13.6, 15.14))
    return merge_meshes(parts)

def build_cutters_A():
    """A 板需切除：嵌字槽、4 个定位孔、2 个 M4 通孔+沉头、2 个大卡扣槽。"""
    cutters = []
    for x, y in PIN_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(trimesh.creation.cylinder(radius=4.25, height=5.6, sections=48).apply_translation([xa, ya, 2.8]))
    for x, y in BOLT_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=4.6, sections=32).apply_translation([xa, ya, 2.0]))
        cutters.append(trimesh.creation.cylinder(radius=4.35, height=2.4, sections=32).apply_translation([xa, ya, 3.0]))
    for x, y in LATCH_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(poly_extrude(box(xa-3.25, ya-6.3, xa+3.85, ya+6.3), -0.2, 4.75))
    return cutters

def build_cutters_B():
    """B 板需切除：侧面文字槽、2 个 M4 通孔。"""
    cutters = []
    for term, cy, xwall, side in SIDE_LABELS:
        p2 = horizontal_side_polygon(term, cy, 7.0, ch=7.0, bold=0.10, flip_y=(side=='L')).buffer(0.25)
        if side == 'R': x0, x1 = xwall - CH - 0.2, xwall + 0.1
        else:           x0, x1 = xwall - 0.1, xwall + CH + 0.2
        m = poly_extrude(p2, 0, CH+0.15)
        m.apply_transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]], float))
        cutters.append(m)
    for x, y in BOLT_XY_B:
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=11.4, sections=32).apply_translation([x, y, 5.4]))
    return cutters

# ---------- 主流程 ----------
def main():
    zin = zipfile.ZipFile(SRC, 'r')
    files = {n: zin.read(n) for n in zin.namelist() if not n.startswith('Auxiliaries/')}
    zin.close()

    main_root = ET.fromstring(files['3D/3dmodel.model'])
    res = main_root.find(NS+'resources')
    o7 = ET.fromstring(files['3D/Objects/object_7.model'])
    o6 = ET.fromstring(files['3D/Objects/object_6.model'])
    cfg = ET.fromstring(files['Metadata/model_settings.config'])
    rels = ET.fromstring(files['3D/_rels/3dmodel.model.rels'])

    B31 = mat4([x for x in main_root.findall(NS+'build/'+NS+'item') if x.attrib['objectid']=='31'][0].attrib['transform'])
    B49 = mat4([x for x in main_root.findall(NS+'build/'+NS+'item') if x.attrib['objectid']=='49'][0].attrib['transform'])
    obj31 = [o for o in res.findall(NS+'object') if o.attrib['id']=='31'][0]
    obj49 = [o for o in res.findall(NS+'object') if o.attrib['id']=='49'][0]
    c31 = obj31.find(NS+'components').findall(NS+'component')
    c49 = obj49.find(NS+'components').findall(NS+'component')

    # 世界变换
    T_A0 = B31 @ mat4(c31[0].attrib['transform'])
    T_B0 = B49 @ mat4(c49[0].attrib['transform'])

    # 1) A 板主体：切嵌字槽 + 连接孔/槽
    inlayA_geom, inlayA_mesh = build_blue_inlay_A()
    boardA_w = transform_mesh(obj_from_xml(o7, '4'), T_A0)
    # 0.25mm 槽边余量，避免与白色刀路冲突
    for cut in [poly_extrude(inlayA_geom.buffer(0.25), Z_BOT_A-0.02, Z_TOP_A+0.2)] + build_cutters_A():
        if cut is not None:
            boardA_w = trimesh.boolean.difference([boardA_w, cut], engine='manifold')
    assert boardA_w.is_watertight, 'A 板布尔后非流形'
    boardA_l = transform_mesh(boardA_w, np.linalg.inv(T_A0))
    set_obj_mesh(o7, '4', boardA_l)

    # 2) B 板主体：切侧面嵌字槽 + 螺栓孔，合并大定位销与大卡扣
    boardB_w = transform_mesh(obj_from_xml(o6, '32'), T_B0)
    for cut in build_cutters_B():
        boardB_w = trimesh.boolean.difference([boardB_w, cut], engine='manifold')
    boardB_w = trimesh.boolean.union([boardB_w, build_connectors_B()], engine='manifold')
    assert boardB_w.is_watertight, 'B 板布尔后非流形'
    boardB_l = transform_mesh(boardB_w, np.linalg.inv(T_B0))
    set_obj_mesh(o6, '32', boardB_l)

    # 3) 蓝色嵌字部件（世界坐标，作为独立构建项以指定第 2 料槽）
    inlayA_local = inlayA_mesh
    inlayB_local = build_blue_inlay_B()
    assert inlayA_local.is_watertight and inlayB_local.is_watertight

    v2_root = ET.Element(NS+'model', {'unit': 'millimeter', 'xml:lang': 'en-US',
                                      'requiredextensions': 'p'})
    ET.SubElement(v2_root, NS+'metadata', {'name': 'BambuStudio:3mfVersion'}).text = '1'
    vres = ET.SubElement(v2_root, NS+'resources')
    vres.append(mesh_to_xml_obj(inlayA_local, '100', '蓝色节气刻字_刻度板'))
    vres.append(mesh_to_xml_obj(inlayB_local, '101', '蓝色节气刻字_底座侧面'))
    for o in vres.findall(NS+'object'):
        o.attrib[P+'UUID'] = f"00000{o.attrib['id']}-b206-40ff-9872-83e8017abed1"
    ET.SubElement(v2_root, NS+'build')

    # 4) 移除旧文字/刻线/小按扣组件
    rem31 = {'5','22','23','24','25','26','27','28','29','30','16','17','18','19','20','21'}
    rem49 = {'33','34','35','36','37','38','39','40','41','42','43','44','45','46'}
    comps31 = obj31.find(NS+'components')
    for c in list(comps31.findall(NS+'component')):
        if c.attrib['objectid'] in rem31: comps31.remove(c)
    comps49 = obj49.find(NS+'components')
    for c in list(comps49.findall(NS+'component')):
        if c.attrib['objectid'] in rem49: comps49.remove(c)

    # 5) 蓝色嵌字并入 A/B 对象（同一对象内分部件指定料槽，避免跨对象刀路冲突）
    for bid, oid in [('31', '100'), ('49', '101')]:
        target = obj31 if bid == '31' else obj49
        ET.SubElement(target.find(NS+'components'), NS+'component', {
            P+'path': '/3D/Objects/v2_inlay.model', 'objectid': oid,
            P+'UUID': f'00000{oid}-b206-40ff-9872-83e8017abed1',
            'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B31 if bid=='31' else B49)[:3,:].T.reshape(-1))})

    # 6) 同步 model_settings.config：白色件 extruder=1，蓝色嵌字部件 extruder=2
    cfg_map = {o.attrib['id']: o for o in cfg.findall('object')}
    def sync_cfg(build_id, keep_indices, blue_oid, blue_faces, blue_matrix):
        co = cfg_map[build_id]
        old_parts = co.findall('part')
        for p in old_parts: co.remove(p)
        for i in keep_indices:
            pt = old_parts[i]
            md = [x for x in pt.findall('metadata') if x.attrib.get('key') == 'extruder']
            if not md: md = [ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': ''})]
            md[0].set('value', '1')
            co.append(pt)
        # 对象级 extruder=2，各白色 part 显式指定 1，蓝色 part 指定 2（与 BambuStudio 多色规范一致）
        for md in co.findall('metadata'):
            if md.attrib.get('key') == 'extruder': md.set('value', '2')
        pt = ET.SubElement(co, 'part', {'id': blue_oid, 'subtype': 'normal_part',
                                        'uuid': f'00000{blue_oid}-b206-40ff-9872-83e8017abed1'})
        ET.SubElement(pt, 'metadata', {'key': 'name', 'value': '蓝色节气刻字'})
        ET.SubElement(pt, 'metadata', {'key': 'matrix', 'value': blue_matrix})
        ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': '2'})
        ET.SubElement(pt, 'mesh_stat', {'face_count': str(blue_faces), 'edges_fixed': '0',
                                        'degenerate_facets': '0', 'facets_removed': '0',
                                        'facets_reversed': '0', 'backwards_edges': '0'})
    sync_cfg('31', [0]+list(range(2,12)), '100', len(inlayA_local.faces),
             '1 0 0 0 0 1 0 0 0 0 1 81.356075553010413 0 0 0 1')
    sync_cfg('49', [0,15,16], '101', len(inlayB_local.faces),
             '1 0 0 0 0 1 0 0 0 0 1 -30.206424446989594 0 0 0 1')
    for md in cfg.find("object[@id='3']").findall('metadata'):
        if md.attrib.get('key') == 'extruder': md.set('value', '1')
    for pt in cfg.find("object[@id='3']").findall('part'):
        md = [x for x in pt.findall('metadata') if x.attrib.get('key') == 'extruder']
        if not md: md = [ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': ''})]
        md[0].set('value', '1')
    # 8 料槽工程配置（白=1号料槽，蓝=2号料槽）
    REF_PS = '/Users/Think/本地桌面/12/3D/教育/数学/四上数学-运算律尺.3mf'
    if os.path.exists(REF_PS):
        ps = json.loads(zipfile.ZipFile(REF_PS).read('Metadata/project_settings.config'))
        ps['filament_colour'][0] = '#FFFFFF'; ps['filament_colour'][1] = '#2850E0'
        ps['filament_multi_colour'][0] = '#FFFFFF'; ps['filament_multi_colour'][1] = '#2850E0'
        files['Metadata/project_settings.config'] = json.dumps(ps, ensure_ascii=False, indent=4).encode()
    pl = json.loads(files['Metadata/plate_1.json']); pl['first_extruder'] = 1
    files['Metadata/plate_1.json'] = json.dumps(pl, ensure_ascii=False, indent=4).encode()

    # 7) 更新 rels
    ET.SubElement(rels, R+'Relationship', {
        'Target': '/3D/Objects/v2_inlay.model', 'Id': 'rel-4',
        'Type': 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'})

    # 8) 更新 3MF 元数据标题与描述
    for m in main_root.findall(NS+'metadata'):
        if m.attrib.get('name') == 'Title':
            m.text = '圭表 24节气观察工具（北京版 39.9°N · v2 彩色竖排加固）'
        if m.attrib.get('name') == 'Description':
            m.text = ('北京版 v2：表高80mm，13节气按 L=H·tan(φ−δ) 排布；蓝色竖排齐平嵌字（AMS 第2料槽），'
                      '4×Ø8大定位销 + 2×大卡扣 + 2×M4螺栓孔加固上下连接。')

    def ser(root):
        s = ET.tostring(root, encoding='utf-8', xml_declaration=True)
        if b'xmlns:BambuStudio=' not in s:
            s = s.replace(b'<model ', b'<model xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" ', 1)
        return s
    files['3D/3dmodel.model'] = ser(main_root)
    files['3D/Objects/object_7.model'] = ser(o7)
    files['3D/Objects/object_6.model'] = ser(o6)
    files['3D/Objects/v2_inlay.model'] = ser(v2_root)
    files['Metadata/model_settings.config'] = ET.tostring(cfg, encoding='utf-8', xml_declaration=True)
    # OPC 关系文件必须使用默认命名空间（不能带 ns0 前缀）
    ET.register_namespace('', R.strip('{}'))
    files['3D/_rels/3dmodel.model.rels'] = ET.tostring(rels, encoding='utf-8', xml_declaration=True)
    ET.register_namespace('', NS.strip('{}'))

    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)

    print('WROTE', OUT, os.path.getsize(OUT))
    print('A board faces', len(boardA_l.faces), 'B board faces', len(boardB_l.faces))
    print('inlay A faces', len(inlayA_local.faces), 'inlay B faces', len(inlayB_local.faces))

if __name__ == '__main__':
    main()
