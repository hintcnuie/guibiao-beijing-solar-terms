#!/usr/bin/env python3
"""北京版圭表 v5：在 v4 基础上降低表片底轴高度 + 底面说明文字精简放大。

- 表片南端 Ø3.0 摩擦定位底轴外露高度 3.4mm → 1.4mm，A 板插孔同步变浅
  （Ø3.2 × 深 1.5mm），保留一点摩擦力防止立起后很快倒下，且方便抬起/拔出；
- 基座底面只保留第一行「北京地区专用 · 北纬39.9度」，字号 5.2 → 10.0mm，
  笔画加粗、蓝色齐平嵌字（仅首层 0.20mm），从底部观察正立清晰。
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
OUT = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v5微调版.3mf'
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

def _clean_ring(coords):
    """去除重复相邻点，避免 earcut 退化。"""
    out = []
    for p in coords:
        if not out or np.hypot(p[0]-out[-1][0], p[1]-out[-1][1]) > 1e-5:
            out.append(p)
    if len(out) > 1 and np.hypot(out[0][0]-out[-1][0], out[0][1]-out[-1][1]) < 1e-5:
        out.pop()
    return np.array(out, dtype=np.float64)

def poly_extrude(geom, z0, z1):
    """2D Shapely 多边形（可带洞、可 MultiPolygon）挤出为封闭流形 3D 网格。"""
    polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
    V, F = [], []
    for poly in polys:
        if poly.is_empty or poly.area < 1e-6: continue
        best = None
        for tol in (0.001, 0.004, 0.010, 0.020, 0.040):
            clean = poly.buffer(0).simplify(tol, preserve_topology=True)
            if clean.is_empty or clean.area < 1e-6: continue
            p = shp_polygon.orient(clean, sign=1.0)
            if p.geom_type != 'Polygon': continue
            ext = _clean_ring(np.array(p.exterior.coords))
            holes = [_clean_ring(np.array(r.coords)) for r in p.interiors if Polygon(r).area > 1e-4]
            rings = [ext] + [h for h in holes if len(h) >= 3]
            if len(ext) < 3: continue
            coords = np.vstack(rings).astype(np.float64)
            lengths = np.array([len(r) for r in rings], dtype=np.uint32)
            tri = mapbox_earcut.triangulate_float64(coords, np.cumsum(lengths)).reshape(-1, 3)
            expected = len(coords) + 2*(len(rings)-1) - 2
            if len(tri) != expected: continue
            base = len(V); n = len(coords)
            vv = [[x, y, z0] for x, y in coords] + [[x, y, z1] for x, y in coords]
            ff = []
            for a, b, c in tri:
                ff.append([base+n+a, base+n+b, base+n+c])   # 顶面 +Z
                ff.append([base+c, base+b, base+a])         # 底面 -Z
            off = 0
            for rl in lengths:
                for i in range(rl):
                    j = (i+1) % rl
                    a, b = base+off+i, base+off+j
                    ff.append([a, b, n+b]); ff.append([a, n+b, n+a])
                off += rl
            cand = trimesh.Trimesh(vertices=np.array(V+vv), faces=np.array(F+ff), process=False)
            if cand.is_watertight and cand.is_winding_consistent:
                V, F = V+vv, F+ff
                best = True
                break
        if best is None:
            # 极端复杂字形：轻微膨胀合并细孔后重试一次
            clean = poly.buffer(0.03, join_style=1).buffer(-0.03, join_style=1)
            if not clean.is_empty and clean.area > 1e-6:
                p = shp_polygon.orient(clean.simplify(0.01, preserve_topology=True), sign=1.0)
                if p.geom_type == 'Polygon':
                    ext = _clean_ring(np.array(p.exterior.coords))
                    holes = [_clean_ring(np.array(r.coords)) for r in p.interiors if Polygon(r).area > 1e-4]
                    rings = [ext] + [h for h in holes if len(h) >= 3]
                    coords = np.vstack(rings).astype(np.float64)
                    lengths = np.array([len(r) for r in rings], dtype=np.uint32)
                    tri = mapbox_earcut.triangulate_float64(coords, np.cumsum(lengths)).reshape(-1, 3)
                    base = len(V); n = len(coords)
                    vv = [[x, y, z0] for x, y in coords] + [[x, y, z1] for x, y in coords]
                    ff = []
                    for a, b, c in tri:
                        ff.append([base+n+a, base+n+b, base+n+c]); ff.append([base+c, base+b, base+a])
                    off = 0
                    for rl in lengths:
                        for i in range(rl):
                            j = (i+1) % rl
                            a, b = base+off+i, base+off+j
                            ff.append([a, b, n+b]); ff.append([a, n+b, n+a])
                        off += rl
                    cand = trimesh.Trimesh(vertices=np.array(V+vv), faces=np.array(F+ff), process=False)
                    if cand.is_watertight and cand.is_winding_consistent:
                        V, F = V+vv, F+ff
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

def build_white_side_text_B():
    """底座侧壁 8 个白色微凸节气字（世界坐标），与主体同色并并入主体网格。

    相对外壁凸出 0.10mm、向壁内嵌入 0.03mm，保证与主体布尔合并后牢固、无共面刀路冲突；
    不再挖槽、不再换蓝色耗材。
    """
    meshes = []
    PROUD, EMBED = 0.10, 0.03
    for term, cy, xwall, side in SIDE_LABELS:
        p2 = horizontal_side_polygon(term, cy, 7.0, ch=7.0, bold=0.10, flip_y=(side=='L'))
        if side == 'R':  # 右壁 +X：x 从 xwall-0.03 到 xwall+0.10
            x0 = xwall - EMBED
        else:            # 左壁 -X：x 从 xwall-0.10 到 xwall+0.03
            x0 = xwall - PROUD
        # 2D 坐标 (y,z) -> 3D，沿 X 挤出 PROUD+EMBED
        m = poly_extrude(p2, 0, PROUD + EMBED)
        m.apply_transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]], float))
        meshes.append(m)
    return merge_meshes(meshes)

# ---------- 基座底面齐平说明文字 ----------
# 从下方（-Z 朝 +Z）观察 B 板底面时，屏幕右 = +Y、屏幕上 = +X（右手基：Y×X=-Z）。
# 因此字形局部 (u 右, v 上) -> 模型 (X = X_base + v, Y = Y_base + u)，
# 从底面观察即为正立、非镜像；与底面 z=0 齐平，无凸起、无凹陷。
BOTTOM_LINES = [
    ('北京地区专用 · 北纬39.9度', 10.0, 0.22),
]
BOTTOM_X0, BOTTOM_Y0 = 108.94, 160.0
BOTTOM_LINE_GAP = 10.5
BOTTOM_CHAR_GAP = 0.8
BOTTOM_DEPTH = 0.20

def build_bottom_text_polygon():
    geoms = []
    n = len(BOTTOM_LINES)
    for li, (text, ch, bold) in enumerate(BOTTOM_LINES):
        # 第 0 行位于最上方（X 最大）
        x_base = BOTTOM_X0 + (n/2 - li - 0.5) * BOTTOM_LINE_GAP - ch/2
        # 逐字实际宽度：ASCII 按比例缩窄，中文全宽；中点「·」单独画小圆点
        widths = []
        for c in text:
            if c == '·': widths.append(ch*0.36)
            elif c == '.': widths.append(ch*0.22)
            elif c == ' ': widths.append(ch*0.22)
            elif ord(c) < 128: widths.append(ch*0.60)
            else: widths.append(ch)
        total_w = sum(widths) + BOTTOM_CHAR_GAP*(len(text)-1)
        u = BOTTOM_Y0 - total_w/2
        for c, w in zip(text, widths):
            if c in ('·', '.'):
                cy = x_base + (ch*0.50 if c=='·' else ch*0.18)
                rad = ch*(0.10 if c=='·' else 0.055)
                geoms.append(Point(cy, u + w/2).buffer(rad, resolution=12))
            elif ord(c) > 32:
                g = glyph_polygon(c, scale=ch, bold=bold)
                gx0, gy0, gx1, gy1 = g.bounds
                sx = w / max(gx1-gx0, 1e-6)
                sy = 0.88 if ord(c) < 128 else 1.0
                yb = x_base + (ch - ch*sy)/2
                polys = list(g.geoms) if hasattr(g, 'geoms') else [g]
                for p in polys:
                    if p.is_empty or p.area < 1e-5: continue
                    def mp(x, y, u0=u, xb=yb):
                        return (xb + (y-gy0)*sy, u0 + (x-gx0)*sx)
                    geoms.append(Polygon([mp(x, y) for x, y in p.exterior.coords],
                                         [[mp(x, y) for x, y in r.coords] for r in p.interiors]))
            u += w + BOTTOM_CHAR_GAP
    return unary_union(geoms)

def build_screw_mesh():
    """塑料锁紧螺栓：头 Ø8.3×2.0（带 8 条防滑竖纹），杆 Ø4.2×12.8 + 3 道倒齿。
    以头朝下平放打印（底面接触热床稳固）；使用时翻过来从 A 板顶面塞入。
    """
    head = trimesh.creation.cylinder(radius=4.15, height=2.0, sections=48).apply_translation([0, 0, 1.0])
    shaft = trimesh.creation.cylinder(radius=2.10, height=12.8, sections=36).apply_translation([0, 0, 8.4])
    parts = [head, shaft]
    for z in (5.2, 8.2, 11.2):
        parts.append(trimesh.creation.cylinder(radius=2.20, height=0.55, sections=36).apply_translation([0, 0, z]))
    for i in range(8):
        a = i * math.pi / 4
        rib = trimesh.creation.box((0.30, 0.30, 1.6)).apply_translation([4.15*math.cos(a), 4.15*math.sin(a), 1.0])
        parts.append(rib)
    m = trimesh.boolean.union(parts, engine='manifold')
    assert m.is_watertight, '螺栓非流形'
    return m

# ---------- 大尺寸加固连接结构 ----------
# B 板顶面 z=10.94，A 板底面 z=0；外框精确对齐后装配偏移 A = B + (66.52, -0.44, -10.94)
DX, DY, DZ = 66.52, -0.44, -10.94
PIN_XY_B = [(86.0, 74.0), (132.0, 74.0), (86.0, 246.0), (132.0, 246.0)]
BOLT_XY_B = [(86.0, 160.0), (132.0, 160.0)]

def build_connectors_B():
    """B 板上的 4 个大定位销（与主体一体成型）；已移除「南」「北」旁多余卡扣。"""
    parts = []
    for x, y in PIN_XY_B:
        parts.append(trimesh.creation.cylinder(radius=4.0, height=5.0, sections=48).apply_translation([x, y, 10.94+2.5]))
    return merge_meshes(parts)

def build_cutters_A():
    """A 板需切除：4 个定位孔、2 个 M4 通孔+沉头（已移除旧卡扣槽）。"""
    cutters = []
    for x, y in PIN_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(trimesh.creation.cylinder(radius=4.25, height=5.6, sections=48).apply_translation([xa, ya, 2.8]))
    for x, y in BOLT_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=4.6, sections=32).apply_translation([xa, ya, 2.0]))
        cutters.append(trimesh.creation.cylinder(radius=4.35, height=2.4, sections=32).apply_translation([xa, ya, 3.0]))
    return cutters

def build_cutters_B(bottom_geom):
    """B 板需切除：2 个 M4 通孔 + 顶面外缘 0.8mm 舌槽台阶 + 底面齐平文字槽。"""
    cutters = []
    for x, y in BOLT_XY_B:
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=11.4, sections=32).apply_translation([x, y, 5.4]))
    # 顶面外缘台阶（宽 1.32mm、深 0.81mm），与 A 板定位裙边咬合
    step = box(78.80, 66.34, 139.08, 253.22).difference(box(80.26, 67.80, 137.62, 251.76))
    cutters.append(poly_extrude(step, 10.13, 11.0))
    # 底面文字槽（与底面蓝色嵌字留 0.12mm 侧向间隙）
    cutters.append(poly_extrude(bottom_geom.buffer(0.12), -0.10, BOTTOM_DEPTH + 0.02))
    return cutters

def build_skirt_A():
    """A 板底面向下 0.8mm 的定位裙边（与 B 板顶缘齐平嵌入，消除接缝台阶）。"""
    ring = box(145.46, 66.92, 205.46, 253.52).difference(box(146.66, 68.12, 204.26, 252.32))
    ring = ring.difference(box(159.80, 76.90, 191.12, 254.0))  # 避开中央刻度窗
    return poly_extrude(ring, -0.80, 0.10)

def build_socket_cutter_A():
    """A 板南端表片底轴插孔：Ø3.2 × 深 1.50mm（自 z=4.06 顶面至 z=2.56），位于 (175.46, 70.2)。"""
    return trimesh.creation.cylinder(radius=1.60, height=1.70, sections=40).apply_translation([175.46, 70.20, 3.41])

PEG_PROTRUDE = 1.40   # 底轴外露高度（mm），v4 为 3.4mm
PEG_EMBED    = 0.40   # 嵌入表片本体的深度（mm），保证布尔结合牢固
GNOMON_Y_SOUTH = 152.209368

def build_gnomon_peg():
    """表片南端摩擦定位底轴：Ø3.0 × 外露 1.4mm，轴线沿 -Y（竖立使用时朝下插入 A 板插孔）。"""
    h = PEG_PROTRUDE + PEG_EMBED
    cyl = trimesh.creation.cylinder(radius=1.50, height=h, sections=40)
    # 绕 X 轴 +90°：Z 轴 -> -Y 轴
    cyl.apply_transform(np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]], float))
    y_center = GNOMON_Y_SOUTH - PEG_PROTRUDE + h/2
    return cyl.apply_translation([230.0555, y_center, 3.75])

# ---------- 主流程 ----------
def main():
    zin = zipfile.ZipFile(SRC, 'r')
    files = {n: zin.read(n) for n in zin.namelist() if not n.startswith('Auxiliaries/')}
    zin.close()

    main_root = ET.fromstring(files['3D/3dmodel.model'])
    res = main_root.find(NS+'resources')
    o7 = ET.fromstring(files['3D/Objects/object_7.model'])
    o6 = ET.fromstring(files['3D/Objects/object_6.model'])
    o4 = ET.fromstring(files['3D/Objects/object_4.model'])
    cfg = ET.fromstring(files['Metadata/model_settings.config'])
    rels = ET.fromstring(files['3D/_rels/3dmodel.model.rels'])

    B3 = mat4([x for x in main_root.findall(NS+'build/'+NS+'item') if x.attrib['objectid']=='3'][0].attrib['transform'])
    B31 = mat4([x for x in main_root.findall(NS+'build/'+NS+'item') if x.attrib['objectid']=='31'][0].attrib['transform'])
    B49 = mat4([x for x in main_root.findall(NS+'build/'+NS+'item') if x.attrib['objectid']=='49'][0].attrib['transform'])
    obj31 = [o for o in res.findall(NS+'object') if o.attrib['id']=='31'][0]
    obj49 = [o for o in res.findall(NS+'object') if o.attrib['id']=='49'][0]
    c31 = obj31.find(NS+'components').findall(NS+'component')
    c49 = obj49.find(NS+'components').findall(NS+'component')

    # 世界变换
    T_A0 = B31 @ mat4(c31[0].attrib['transform'])
    T_B0 = B49 @ mat4(c49[0].attrib['transform'])

    # 1) A 板主体：切嵌字槽 + 连接孔 + 表片底轴插孔，合并定位裙边
    inlayA_geom, inlayA_mesh = build_blue_inlay_A()
    boardA_w = transform_mesh(obj_from_xml(o7, '4'), T_A0)
    # 0.25mm 槽边余量，避免与白色刀路冲突
    for cut in [poly_extrude(inlayA_geom.buffer(0.25), Z_BOT_A-0.02, Z_TOP_A+0.2),
                build_socket_cutter_A()] + build_cutters_A():
        if cut is not None:
            boardA_w = trimesh.boolean.difference([boardA_w, cut], engine='manifold')
    boardA_w = trimesh.boolean.union([boardA_w, build_skirt_A()], engine='manifold')
    assert boardA_w.is_watertight, 'A 板布尔后非流形'
    boardA_l = transform_mesh(boardA_w, np.linalg.inv(T_A0))
    set_obj_mesh(o7, '4', boardA_l)

    # 2) B 板主体：切螺栓孔 + 顶面舌槽台阶 + 底面齐平文字槽，合并 4 个大定位销与白色侧壁字
    bottom_geom = build_bottom_text_polygon()
    boardB_w = transform_mesh(obj_from_xml(o6, '32'), T_B0)
    for cut in build_cutters_B(bottom_geom):
        boardB_w = trimesh.boolean.difference([boardB_w, cut], engine='manifold')
    boardB_w = trimesh.boolean.union([boardB_w, build_connectors_B(), build_white_side_text_B()], engine='manifold')
    assert boardB_w.is_watertight, 'B 板布尔后非流形'
    boardB_l = transform_mesh(boardB_w, np.linalg.inv(T_B0))
    set_obj_mesh(o6, '32', boardB_l)

    # 2b) 表片（build 3 / oid 1）南端摩擦定位底轴 Ø3.0 × 外露 1.4mm
    obj3 = [o for o in res.findall(NS+'object') if o.attrib['id']=='3'][0]
    T_G0 = B3 @ mat4([c.attrib['transform'] for c in obj3.findall(NS+'components/'+NS+'component')
                      if c.attrib['objectid']=='1'][0])
    gnomon_w = transform_mesh(obj_from_xml(o4, '1'), T_G0)
    gnomon_w = trimesh.boolean.union([gnomon_w, build_gnomon_peg()], engine='manifold')
    assert gnomon_w.is_watertight, '表片布尔后非流形'
    set_obj_mesh(o4, '1', transform_mesh(gnomon_w, np.linalg.inv(T_G0)))

    # 3) 蓝色嵌字部件（A 板刻度字 + B 板底面说明文字，世界坐标）
    inlayA_local = inlayA_mesh
    inlayB_local = poly_extrude(bottom_geom, 0.0, BOTTOM_DEPTH)
    assert inlayA_local.is_watertight and inlayB_local.is_watertight

    v4_root = ET.Element(NS+'model', {'unit': 'millimeter', 'xml:lang': 'en-US',
                                      'requiredextensions': 'p'})
    ET.SubElement(v4_root, NS+'metadata', {'name': 'BambuStudio:3mfVersion'}).text = '1'
    vres = ET.SubElement(v4_root, NS+'resources')
    vres.append(mesh_to_xml_obj(inlayA_local, '100', '蓝色节气刻字_刻度板'))
    vres.append(mesh_to_xml_obj(inlayB_local, '101', '蓝色底面说明文字_北京版'))
    for o in vres.findall(NS+'object'):
        o.attrib[P+'UUID'] = f"00000{o.attrib['id']}-b206-40ff-9872-83e8017abed1"
    ET.SubElement(v4_root, NS+'build')

    # 3b) 新增 2 颗独立打印的塑料锁紧螺栓（放在打印板左侧空位）
    screw = build_screw_mesh()
    for oid, tx, ty in [('60', 32.0, 170.0), ('61', 32.0, 210.0)]:
        so = mesh_to_xml_obj(screw, oid, '塑料锁紧螺栓_M4')
        so.attrib[P+'UUID'] = f"00000{oid}-b206-40ff-9872-83e8017abed1"
        res.append(so)
        ET.SubElement(main_root.find(NS+'build'), NS+'item', {
            'objectid': oid, P+'UUID': f"00000{oid}-b206-40ff-9872-83e8017abed1",
            'transform': f'1 0 0 0 1 0 0 0 1 {tx} {ty} 0', 'printable': '1'})

    # 4) 移除旧文字/刻线/小按扣组件
    rem31 = {'5','22','23','24','25','26','27','28','29','30','16','17','18','19','20','21'}
    rem49 = {'33','34','35','36','37','38','39','40','41','42','43','44','45','46'}
    comps31 = obj31.find(NS+'components')
    for c in list(comps31.findall(NS+'component')):
        if c.attrib['objectid'] in rem31: comps31.remove(c)
    comps49 = obj49.find(NS+'components')
    for c in list(comps49.findall(NS+'component')):
        if c.attrib['objectid'] in rem49: comps49.remove(c)

    # 5) 蓝色嵌字分别并入 A / B 对象（同对象内分部件指定料槽，避免跨对象刀路冲突）
    ET.SubElement(obj31.find(NS+'components'), NS+'component', {
        P+'path': '/3D/Objects/v5_inlay.model', 'objectid': '100',
        P+'UUID': '00000100-b206-40ff-9872-83e8017abed1',
        'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B31)[:3,:].T.reshape(-1))})
    ET.SubElement(obj49.find(NS+'components'), NS+'component', {
        P+'path': '/3D/Objects/v5_inlay.model', 'objectid': '101',
        P+'UUID': '00000101-b206-40ff-9872-83e8017abed1',
        'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B49)[:3,:].T.reshape(-1))})

    # 6) 同步 model_settings.config：A 板蓝色嵌字 2 号料，B 板与表片全白 1 号料
    cfg_map = {o.attrib['id']: o for o in cfg.findall('object')}
    def sync_cfg(build_id, keep_indices, blue_oid=None, blue_faces=0, blue_matrix=None):
        co = cfg_map[build_id]
        old_parts = co.findall('part')
        for p in old_parts: co.remove(p)
        for i in keep_indices:
            pt = old_parts[i]
            md = [x for x in pt.findall('metadata') if x.attrib.get('key') == 'extruder']
            if not md: md = [ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': ''})]
            md[0].set('value', '1')
            co.append(pt)
        ext = '2' if blue_oid else '1'
        for md in co.findall('metadata'):
            if md.attrib.get('key') == 'extruder': md.set('value', ext)
        if blue_oid:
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
    # 新增两颗螺栓的 config 对象与切片板实例
    first_plate = cfg.find('plate')
    insert_idx = list(cfg).index(first_plate) if first_plate is not None else len(cfg)
    for oid in ('60', '61'):
        co = ET.Element('object', {'id': oid})
        ET.SubElement(co, 'metadata', {'key': 'name', 'value': '塑料锁紧螺栓_M4'})
        ET.SubElement(co, 'metadata', {'key': 'extruder', 'value': '1'})
        pt = ET.SubElement(co, 'part', {'id': '0', 'subtype': 'normal_part',
                                        'uuid': f'00000{oid}-p0-b206-40ff-9872-83e8017abed1'})
        ET.SubElement(pt, 'metadata', {'key': 'name', 'value': '塑料锁紧螺栓'})
        ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': '1'})
        ET.SubElement(pt, 'mesh_stat', {'face_count': str(len(screw.faces)), 'edges_fixed': '0',
                                        'degenerate_facets': '0', 'facets_removed': '0',
                                        'facets_reversed': '0', 'backwards_edges': '0'})
        cfg.insert(insert_idx, co)
        insert_idx += 1
    plate_el = cfg.find('plate')
    if plate_el is not None:
        for i, oid in enumerate(('60', '61')):
            mi = ET.SubElement(plate_el, 'model_instance')
            ET.SubElement(mi, 'metadata', {'key': 'object_id', 'value': oid})
            ET.SubElement(mi, 'metadata', {'key': 'instance_id', 'value': '0'})
            ET.SubElement(mi, 'metadata', {'key': 'identify_id', 'value': str(500+i)})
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
        'Target': '/3D/Objects/v5_inlay.model', 'Id': 'rel-4',
        'Type': 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'})

    # 8) 更新 3MF 元数据标题与描述
    for m in main_root.findall(NS+'metadata'):
        if m.attrib.get('name') == 'Title':
            m.text = '圭表 24节气观察工具（北京版 39.9°N · v5 微调版）'
        if m.attrib.get('name') == 'Description':
            m.text = ('北京版 v5：表高80mm，13节气按 L=H·tan(φ−δ) 排布；刻度板蓝色竖排齐平嵌字 + 底面单行放大蓝色齐平说明文字'
                      '（AMS 第2料槽）；4×Ø8大定位销 + 2×塑料锁紧螺栓 + 0.8mm舌槽精准接缝；表片底轴 Ø3.0 外露 1.4mm 便于摩擦直立与抬起。')

    def ser(root):
        s = ET.tostring(root, encoding='utf-8', xml_declaration=True)
        if b'xmlns:BambuStudio=' not in s:
            s = s.replace(b'<model ', b'<model xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" ', 1)
        return s
    files['3D/3dmodel.model'] = ser(main_root)
    files['3D/Objects/object_7.model'] = ser(o7)
    files['3D/Objects/object_6.model'] = ser(o6)
    files['3D/Objects/v5_inlay.model'] = ser(v4_root)
    files['3D/Objects/object_4.model'] = ser(o4)
    files['Metadata/model_settings.config'] = ET.tostring(cfg, encoding='utf-8', xml_declaration=True)
    # OPC 关系文件必须使用默认命名空间（不能带 ns0 前缀）
    ET.register_namespace('', R.strip('{}'))
    files['3D/_rels/3dmodel.model.rels'] = ET.tostring(rels, encoding='utf-8', xml_declaration=True)
    ET.register_namespace('', NS.strip('{}'))

    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)

    print('WROTE', OUT, os.path.getsize(OUT))
    print('A board faces', len(boardA_l.faces), 'B board faces', len(boardB_l.faces),
          'gnomon faces', len(gnomon_w.faces))
    print('inlay A faces', len(inlayA_local.faces), 'bottom text faces', len(inlayB_local.faces),
          'screw faces', len(screw.faces), 'B board watertight', boardB_w.is_watertight)

if __name__ == '__main__':
    main()
