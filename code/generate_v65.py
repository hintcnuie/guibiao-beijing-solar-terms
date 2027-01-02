#!/usr/bin/env python3
"""北京版圭表 v6.5：刻度改按实物「圭面影尖」重标 + 小暑/大暑字位重排 + 表片削短 + 窗口南沿让位。

背景（v6.4 审计发现）：
  v6 的 13 条刻线是按「足位 83.96、有效表高 73.17、读数面 z=15.0（边框面）」算的，但实物上
  ① 刀宽 30mm 完全在窗口 31mm 内 → 正午影子只落在凹窗底板（圭面 z=7.5），边框面永远没有影子；
  ② 表片挂孔落位后刀顶北角 z=87.56（有效表高 72.56），不是 88.17；
  ③ 刀体南面 y=76.983 与 A 板窗口南沿 y=77.40 干涉 0.42mm，表片无法完全竖直。
  故 v6.4 的刻度按真实影尖看偏南 2.1~13.8mm（夏至 105.59 对 107.70，冬至 229.72 对 243.52）。

v6.5 四项改动：
1. 刻度重标到圭面（z=7.5）：y = 84.043 + 74.698·cotθ（θ=正午太阳高度），
   新 13 值 106.12/107.32/110.87/116.63/124.49/134.42/146.51/160.89/177.54/195.80/213.71/
   227.53/232.84（单位 mm，A 板打印坐标，与 v6 同坐标系）。
2. 表片刀顶削短 5.84mm（打印 y 232.209→226.372），使冬至影尖 232.84 落回圭面内（底板北沿 233.76）。
3. A 板窗口南沿向南让位 0.66mm（y 76.96→76.30），消除与刀体南面的 0.42mm 干涉。
4. 字位重排：小暑（107.32）与大暑（110.87）仅隔 3.55mm < 字高 5.4 → 小暑字下移到 103.72、
   大暑字上移到 114.47（各紧贴自己的刻线外侧），并去掉"刻线不随字走"造成的多余蓝线；
   大雪(227.53)/冬至(232.84) 字距 5.31 略挤 → 字位 227.28 / 233.09 微调；
   「南」字南移 1.0mm（避让夏至影尖 106.12，原北缘 106.40）。
5. 沿用 v6.4 及之前全部：刀面「表」24mm / 底板「圭」18mm 蓝色齐平嵌字、凹窗南北字顶朝北、
   侧壁 11 节气白凸字、A 板外框补偿 + 三级阶梯裙边 + B 板舌槽 1.45mm、5×塑料锁紧螺栓、
   底面说明文字等。
"""
import os, sys, math, zipfile, copy, json
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
import mapbox_earcut
from shapely.geometry import Polygon, Point, box, polygon as shp_polygon
from shapely.ops import unary_union
from shapely.affinity import translate as shp_translate

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glyphs
glyphs.set_font('/System/Library/Fonts/STHeiti Light.ttc', 1)  # Heiti SC Light，细笔画适合小字
glyph_polygon = glyphs.glyph_polygon

SRC = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N.3mf'
OUT = '/Users/Think/本地桌面/12/3D/教育/二十四节气/圭表-北京版-39.9N-v6修订版.3mf'
NS = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
P = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
R = '{http://schemas.openxmlformats.org/package/2006/relationships}'
BBL = '{http://schemas.bambulab.com/package/2021}'
ET.register_namespace('', NS.strip('{}'))
ET.register_namespace('p', P.strip('{}'))
ET.register_namespace('BambuStudio', BBL.strip('{}'))

TERMS = ['夏至','小暑','大暑','立秋','处暑','白露','秋分','寒露','霜降','立冬','小雪','大雪','冬至']
# v6.5：刻度 = 实物圭面（z=7.5）影尖 y = Y0_A + H_FLOOR·cot(θ)，θ = 90° − (39.9042° − δ)
#   Y0_A  = 刀体北面（A 板打印坐标）= 84.483(装配) − 0.44(A 板装配平移) = 84.043
#   H_FLOOR = 表顶北角 z(装配) 82.198 − 7.5 = 74.698（刀顶削短后；削短前 80.06）
Y0_A = 84.043
H_FLOOR = 74.698
YNEW = [106.12, 107.32, 110.87, 116.63, 124.49, 134.42, 146.51, 160.89, 177.54, 195.80, 213.71, 227.53, 232.84]
# 表片刀顶削短：立起后表顶北角 z 目标 82.20（B 装配系）。挂孔落位 dz=-1.0341 → 销轴中心 z=10.2157
#   → 打印 y_cut = 154.3875 + (82.20 − 10.2157) = 226.372（原刀顶 232.209，削 5.84mm）
TRIM_Y = 226.372
# A 板窗口南沿让位：装配 y 77.40 → 76.74（A 打印坐标 y = 装配 y − 0.44 → 76.30）
RELIEF_Y1 = 77.06   # 让位槽切到 77.06（覆盖原南沿 76.96）
RELIEF_Y0 = 76.30
RELIEF_X0, RELIEF_X1 = 159.2, 191.6
# 「南」字南移 1.0mm（避开夏至影尖 106.12；原南字北缘 106.40 → 105.40）
NAN_SHIFT_Y = -1.0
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
# 13 节气分左右两列；刻线一律在真实影尖 y=YNEW[k]；文字默认与刻线同 y，
# 仅拥挤处把字挪到各自刻线外侧（无引线，字仍紧贴自己的刻线）：
#   小暑 107.32 / 大暑 110.87 仅隔 3.55mm < 字高 5.4 → 小暑字下移（103.72）、大暑字上移（114.47）
#   大雪 227.53 / 冬至 232.84 隔 5.31 → 字位 227.28 / 233.09 各让 0.25
LEFT_K  = [0, 3, 5, 7, 9, 11]      # 夏至 立秋 白露 寒露 立冬 大雪
RIGHT_K = [2, 4, 6, 8, 10, 12]     # 大暑 处暑 秋分 霜降 小雪 冬至
TEXT_Y = {1: 103.72, 2: 114.47, 11: 227.28, 12: 233.09}
TEXT_SIDE = {1: 'R'}
for k in LEFT_K:  TEXT_SIDE[k] = 'L'
for k in RIGHT_K: TEXT_SIDE[k] = 'R'

def build_blue_inlay_A():
    """返回 A 板蓝色文字 + 刻线（世界坐标 3D 网格）及用于挖槽的 2D 集合。
    刻线固定在真实影尖 y=YNEW[k]；文字在 TEXT_Y（拥挤处外移到刻线外侧）。"""
    geoms = []
    for k, term in enumerate(TERMS):
        y = YNEW[k]
        side = TEXT_SIDE[k]
        ty = TEXT_Y.get(k, y)
        if side == 'L':
            x_top = 155.2
            tick = box(158.4, y-0.55, 160.24, y+0.55)
        else:
            x_top = 202.2
            tick = box(190.84, y-0.55, 193.4, y+0.55)
        txt = vertical_term_polygon(term, ty, x_top, ch=5.4, bold=0.10)
        geoms.append(txt); geoms.append(tick)
    geom = unary_union(geoms)
    solid = poly_extrude(geom, Z_BOT_A, Z_TOP_A + 0.02)  # 顶面与板面几乎齐平，微凸 0.02mm 避免共面刀路冲突
    return geom, solid

# ---------- v6.4 单字蓝色齐平嵌字（表片刀面「表」+ 凹窗底板「圭」） ----------
# 字一律字顶朝 +Y（北），与凹窗内南北二字方向一致；刀面立起后 +Y 即竖直方向（字正立）。
BLADE_CHAR = '表'
BLADE_CH_SIZE = 24.0      # 刀面宽 30mm，字高 24mm 两侧各留 3mm
BLADE_FLUSH_D = 0.45      # 刀面刻槽深
FLOOR_CHAR = '圭'
FLOOR_CH_SIZE = 18.0
FLOOR_Z = 7.5             # 凹窗底板（圭面）顶面 z（B 板世界系）
FLOOR_CY = 152.0          # 南字上缘 106.8 / 北字下缘 197.2 的中点
FLOOR_FLUSH_D = 0.45
INLAY_GAP = 0.20          # 嵌字槽侧向间隙（与刻度面 0.25 同风格）
CHAR_FONT_BOLD = 0.10     # 黑体加粗 0.10mm（与蓝色节气字一致）

def glyph_centered_polygon(ch, ch_size, cx, cy, bold=CHAR_FONT_BOLD):
    """单字轮廓多边形：字顶朝 +Y（北），字形 bbox 中心平移到 (cx, cy)。"""
    g = glyph_polygon(ch, scale=ch_size, bold=bold)
    x0, y0, x1, y1 = g.bounds
    return shp_translate(g, cx - (x0+x1)/2, cy - (y0+y1)/2)

# 底座侧壁 11 个蓝色嵌字（补全刻度面没有的其余 11 个节气，与表面零重复）
# 东壁（+X，自北向南）：冬至之后接 小寒·大寒·立春·雨水·惊蛰·春分
# 西壁（−X，自南向北）：春分之后接 清明·谷雨·立夏·小满·芒种（芒种后回到刻度面夏至）
SIDE_TERMS_EAST = [('小寒', 244.0), ('大寒', 212.0), ('立春', 180.0), ('雨水', 148.0), ('惊蛰', 116.0), ('春分', 84.0)]
SIDE_TERMS_WEST = [('清明', 100.0), ('谷雨', 135.0), ('立夏', 170.0), ('小满', 205.0), ('芒种', 240.0)]
SIDE_TEXT_Z = 5.5     # 文字中心 z（ch=6.8 → z 2.1–8.9；v6.2 下移 1.2mm，仍避开顶缘裙边槽 10.13）
SIDE_TEXT_CH = 6.8

def build_white_side_text_B(xe, xw):
    """底座侧壁白色凸出节气字（与主体同色单料，避免多色逐层换料）。

    凸出 0.40mm（≈2 倍层高，切片后轮廓明显可见）、向壁内嵌入 0.03mm 保证布尔结合牢固；
    逐层打印时每层均比壁面宽 0.4mm，无悬挑问题。
    xe/xw 为 B 板东/西壁面世界 x 坐标。
    """
    meshes = []
    PROUD, EMBED = 0.40, 0.03
    M = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    for term, cy in SIDE_TERMS_EAST:
        p2 = horizontal_side_polygon(term, cy, SIDE_TEXT_Z, ch=SIDE_TEXT_CH, bold=0.10, flip_y=False)
        meshes.append(poly_extrude(p2, xe - EMBED, xe + PROUD).apply_transform(M))
    for term, cy in SIDE_TERMS_WEST:
        p2 = horizontal_side_polygon(term, cy, SIDE_TEXT_Z, ch=SIDE_TEXT_CH, bold=0.10, flip_y=True)
        meshes.append(poly_extrude(p2, xw - PROUD, xw + EMBED).apply_transform(M))
    out = merge_meshes(meshes)
    assert out.is_watertight, '侧壁凸字非流形'
    return out

# ---------- 基座底面齐平说明文字 ----------
# 从下方（-Z 朝 +Z）观察 B 板底面时，屏幕右 = +Y、屏幕上 = +X（右手基：Y×X=-Z）。
# 因此字形局部 (u 右, v 上) -> 模型 (X = X_base + v, Y = Y_base + u)，
# 从底面观察即为正立、非镜像；与底面 z=0 齐平，无凸起、无凹陷。
BOTTOM_LINES = [
    ('北京地区专用 · 北纬39.9度', 14.0, 0.03),
]
BOTTOM_X0, BOTTOM_Y0 = 108.94, 160.0
BOTTOM_LINE_GAP = 14.5
BOTTOM_CHAR_GAP = 0.8
BOTTOM_DEPTH = 0.20
BOTTOM_FONT = ('/System/Library/Fonts/Hiragino Sans GB.ttc', 1)  # 笔画间隙宽松，14mm 时全部字符间隙 ≥0.49mm

def build_bottom_text_polygon():
    geoms = []
    glyphs.set_font(*BOTTOM_FONT)  # 底面文字专用字体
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
    out = unary_union(geoms)
    glyphs.set_font('/System/Library/Fonts/STHeiti Light.ttc', 1)  # 恢复刻度/侧壁文字字体
    return out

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
# B 板顶面 z=10.94，A 板底面 z=0；螺栓孔自洽装配偏移 A = B + (66.52, -0.44, -10.94)
DX, DY, DZ = 66.52, -0.44, -10.94
# 5 个螺栓孔位（B 系坐标）：东壁中间 1 个（西壁 (86,160) 与寒露刻字重叠已删）+ 四角 4 个
SCREW_XY_B = [(132.0, 160.0), (86.0, 74.0), (132.0, 74.0), (86.0, 246.0), (132.0, 246.0)]

# v6.3 外框补偿：按孔位装配时 A 板北凸/南缩 0.874mm（66.917-66.483-0.434+0.434*2 推导，
# 即 A 外框中心与 B 外框中心 y 向差 0.434 × 2）。外延/内削 A 板南北壁使外框四面齐平。
# A 板原外框 y 66.917–253.517；目标：南壁 66.917-0.874=66.043，北壁 253.517-0.874=252.643
A_WALL_S_OLD, A_WALL_N_OLD = 66.917, 253.517
A_WALL_S_NEW = A_WALL_S_OLD - 0.874    # 66.043
A_WALL_N_NEW = A_WALL_N_OLD - 0.874    # 252.643

def build_cutters_A():
    """A 板需切除：5 个「Ø4.5 通孔 + Ø8.7 沉头」螺栓孔（中间 1 + 四角 4，样式一致）。"""
    cutters = []
    for x, y in SCREW_XY_B:
        xa, ya = x + DX, y + DY
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=4.6, sections=32).apply_translation([xa, ya, 2.0]))
        cutters.append(trimesh.creation.cylinder(radius=4.35, height=2.4, sections=32).apply_translation([xa, ya, 3.0]))
    return cutters

def build_cutters_B(bottom_geom):
    """B 板需切除：5 个 Ø4.5 全高通孔 + 顶面外缘舌槽台阶 + 底面齐平文字槽。

    v6.3 舌槽：深 1.45mm（z 9.49–11.0，深于裙边 1.0mm → A 板底面必然坐到 B 板顶面）、
    内缘自外框内收 1.8mm（与裙边最宽条留 0.2mm 侧隙）；圭槽出口走廊 x 93.28–124.6 让位。
    """
    cutters = []
    for x, y in SCREW_XY_B:
        cutters.append(trimesh.creation.cylinder(radius=2.25, height=11.4, sections=32).apply_translation([x, y, 5.4]))
    # 顶面外缘台阶（深 1.45mm），与 A 板阶梯裙边咬合
    step = box(78.80, 66.34, 139.08, 253.22).difference(box(80.744, 68.283, 137.144, 251.283))
    step = step.difference(box(93.28, 250.0, 124.60, 254.0))   # 圭槽出口走廊让位
    cutters.append(poly_extrude(step, 9.49, 11.0))
    # 底面文字槽（与底面蓝色嵌字留 0.12mm 侧向间隙）
    cutters.append(poly_extrude(bottom_geom.buffer(0.12), -0.10, BOTTOM_DEPTH + 0.02))
    return cutters

def build_skirt_A():
    """A 板底面三级阶梯锥度定位裙边（v6.3）。

    贴合 A 板新外框（南壁 66.043 / 北壁 252.643），条宽 1.2–1.4mm，
    最宽条（上部，外缘内收 0.2）与 B 板舌槽每侧留 0.2mm 间隙；
    向下逐级内收（0.3 → 0.5）形成 45° 导入锥度，避免打印公差导致卡滞；
    总深 1.0mm，浅于舌槽 1.45mm → 装配止点由 A/B 大平面接触决定，必然齐平无缝。
    """
    rings = []
    # (z0, z1, 外缘内收, 内缘内收)：上部最宽条 0.2–1.6，向下逐级外缩形成导入锥度
    for z0, z1, off_o, off_i in [(-0.25, 0.10, 0.20, 1.60),
                                 (-0.60, -0.25, 0.30, 1.50),
                                 (-1.00, -0.60, 0.50, 1.60)]:
        outer = box(145.459 + off_o, A_WALL_S_NEW + off_o, 205.459 - off_o, A_WALL_N_NEW - off_o)
        inner = box(145.459 + off_i, A_WALL_S_NEW + off_i,
                    205.459 - off_i, A_WALL_N_NEW - off_i)
        rings.append(outer.difference(inner))
    ring = unary_union(rings)
    ring = ring.difference(box(159.80, 76.90, 191.12, 254.0))  # 避开圭槽北出口走廊
    return poly_extrude(ring, -1.00, 0.10)

# v6：删除插入式插座（实测立起后底轴到达 z_B≈7.4，而插座开口在 z_B≈13.5，永远无法插入）。

MOUND_PROTRUDE = 0.50   # 坟包凸起高度（mm）：凹窗底板距南端面 0.67mm，立起后悬空 0.17mm 不触底
MOUND_RADIUS   = 1.80   # 坟包基径半径（Ø3.6）
GNOMON_Y_SOUTH = 152.209368

def build_gnomon_mound():
    """表片南端低坟包状摩擦凸起：球冠 Ø3.6 × 高 0.5mm，嵌入南端面中心。
    作用：视觉提示 + 轻微增大立起时的接触余量；高度低于 0.67mm 间隙，
    立起时不接触凹窗底板，保证表片完全竖直（防倒摩擦由铰链轴销承担）。
    """
    h, r = MOUND_PROTRUDE, MOUND_RADIUS
    R = (r*r + h*h) / (2*h)              # 球冠球面半径
    x, y_face, z = 230.0555, GNOMON_Y_SOUTH, 3.75
    y_tip = y_face - h                   # 凸起顶点（朝南）
    sphere = trimesh.creation.icosphere(subdivisions=4, radius=R).apply_translation([x, y_tip + R, z])
    # 保留球体中南侧的部分，并嵌入端面 0.15mm 保证布尔结合牢固
    keep = trimesh.creation.box((4.5, 2*h + 0.15, 5.0)).apply_translation([x, y_face - h + (2*h + 0.15)/2, z])
    return trimesh.boolean.intersection([sphere, keep], engine='manifold')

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

    # 0b) 凹窗内「南」「北」二字（comp 47/48，独立网格带 90° 逆时针旋转）：
    #     顶视顺时针旋转 90°，使字顶朝北——与正午影子方向一致（影子自南端表根向北延伸）。
    #     旋转绕各字世界包围盒中心进行，位置不变、z 不变。
    for comp in c49:
        if comp.attrib.get('objectid') in ('47', '48'):
            C = mat4(comp.attrib['transform'])
            W = transform_mesh(obj_from_xml(o6, comp.attrib['objectid']), B49 @ C)
            b = W.bounds
            cx, cy = (b[0][0]+b[1][0])/2, (b[0][1]+b[1][1])/2
            T1 = np.eye(4); T1[:3, 3] = [cx, cy, 0]
            Rz = np.eye(4); Rz[0, 0] = 0; Rz[0, 1] = 1; Rz[1, 0] = -1; Rz[1, 1] = 0  # 俯视顺时针 90°
            Rc = T1 @ Rz @ np.linalg.inv(T1)          # 世界坐标绕字心旋转
            Cn = np.linalg.inv(B49) @ Rc @ B49 @ C    # 旋转共轭回 comp 局部坐标系
            comp.attrib['transform'] = ' '.join(f'{v:.9g}' for v in Cn[:3, :].T.reshape(-1))
            print(f'南北字 comp {comp.attrib["objectid"]} 旋转中心 ({cx:.2f},{cy:.2f}) -> 顶朝北')
            if comp.attrib['objectid'] == '47':
                # v6.5：南字整体南移 1.0mm（世界系 y 平移），避开夏至影尖 106.12（原北缘 106.40）
                TW = np.eye(4); TW[1, 3] = NAN_SHIFT_Y
                Cn2 = np.linalg.inv(B49) @ TW @ B49 @ Cn
                comp.attrib['transform'] = ' '.join(f'{v:.9g}' for v in Cn2[:3, :].T.reshape(-1))
                print(f'  「南」字南移 {NAN_SHIFT_Y} mm')

    # 世界变换
    T_A0 = B31 @ mat4(c31[0].attrib['transform'])
    T_B0 = B49 @ mat4(c49[0].attrib['transform'])

    # 1) A 板主体：切嵌字槽 + 连接孔（v6 已删除表片底轴插孔）+ 外框南北壁补偿，合并阶梯裙边
    inlayA_geom, inlayA_mesh = build_blue_inlay_A()
    boardA_w = transform_mesh(obj_from_xml(o7, '4'), T_A0)
    # 0.25mm 槽边余量，避免与白色刀路冲突；v6.5 另加「窗口南沿让位」刀槽：
    # 原南沿 77.40(装配) 与刀体南面 76.983 干涉 0.42mm → 让位到 76.74（打印 y 76.30）
    relief_A = poly_extrude(box(RELIEF_X0, RELIEF_Y0, RELIEF_X1, RELIEF_Y1), -0.60, Z_TOP_A + 0.20)
    for cut in [poly_extrude(inlayA_geom.buffer(0.25), Z_BOT_A-0.02, Z_TOP_A+0.2), relief_A] + build_cutters_A():
        if cut is not None:
            boardA_w = trimesh.boolean.difference([boardA_w, cut], engine='manifold')
    # v6.3 外框补偿：南壁外延 0.874mm、北壁内削 0.874mm（螺栓孔坐标不动，
    # 使孔位自洽装配位下 A/B 外框四面齐平，消除接缝 ~1mm 台阶）
    ext_s = poly_extrude(box(145.459, A_WALL_S_NEW, 205.459, A_WALL_S_OLD + 0.05), -0.05, Z_TOP_A)
    boardA_w = trimesh.boolean.union([boardA_w, ext_s], engine='manifold')
    trim_n = poly_extrude(box(144.0, A_WALL_N_NEW, 207.0, A_WALL_N_OLD + 1.0), -0.05, Z_TOP_A + 0.05)
    boardA_w = trimesh.boolean.difference([boardA_w, trim_n], engine='manifold')
    boardA_w = trimesh.boolean.union([boardA_w, build_skirt_A()], engine='manifold')
    assert boardA_w.is_watertight, 'A 板布尔后非流形'
    boardA_l = transform_mesh(boardA_w, np.linalg.inv(T_A0))
    set_obj_mesh(o7, '4', boardA_l)

    # 2) B 板主体：切 5 个螺栓通孔 + 顶面舌槽台阶 + 底面齐平文字槽，合并白色凸出侧壁字
    #    （v6.2：侧壁节气字由蓝色嵌字改回白色凸出 0.40mm——多色嵌字导致逐层换料，耗时费料）
    bottom_geom = build_bottom_text_polygon()
    boardB_w = transform_mesh(obj_from_xml(o6, '32'), T_B0)
    xe, xw = boardB_w.bounds[1][0], boardB_w.bounds[0][0]   # 东/西壁面世界 x
    white_side = build_white_side_text_B(xe, xw)
    # v6.4：凹窗底板（圭面 z=7.5）南/北中间新增单个蓝色「圭」字（齐平嵌字）
    GFL_CX = (xe + xw) / 2.0     # 底板中心 x（= B 板中心 108.944）
    gui_geom = glyph_centered_polygon(FLOOR_CHAR, FLOOR_CH_SIZE, GFL_CX, FLOOR_CY)
    gb = gui_geom.bounds
    assert gb[1] > 110.0 and gb[3] < 195.0 and gb[0] > 94.0 and gb[2] < 124.0, f'圭字超出底板净区 {gb}'
    gui_cut = poly_extrude(gui_geom.buffer(INLAY_GAP), FLOOR_Z - FLOOR_FLUSH_D - 0.02, FLOOR_Z + 0.20)
    for cut in build_cutters_B(bottom_geom) + [gui_cut]:
        boardB_w = trimesh.boolean.difference([boardB_w, cut], engine='manifold')
    boardB_w = trimesh.boolean.union([boardB_w, white_side], engine='manifold')
    assert boardB_w.is_watertight, 'B 板布尔后非流形'
    boardB_l = transform_mesh(boardB_w, np.linalg.inv(T_B0))
    set_obj_mesh(o6, '32', boardB_l)
    inlay_gui = poly_extrude(gui_geom, FLOOR_Z - FLOOR_FLUSH_D, FLOOR_Z + 0.02)
    assert inlay_gui.is_watertight, '圭字嵌件非流形'
    print(f'凹窗底板「圭」字 bbox {np.round(gb,2).tolist()} z {FLOOR_Z-FLOOR_FLUSH_D:.2f}~{FLOOR_Z+0.02:.2f}, '
          f'嵌件面数 {len(inlay_gui.faces)}')

    # 2b) 表片：南端低坟包凸起；刀面白凸字改为蓝色齐平嵌字（v6.3）
    obj3 = [o for o in res.findall(NS+'object') if o.attrib['id']=='3'][0]
    comps3 = obj3.findall(NS+'components/'+NS+'component')
    T_G0 = B3 @ mat4([c.attrib['transform'] for c in comps3 if c.attrib['objectid']=='1'][0])
    gnomon_w = transform_mesh(obj_from_xml(o4, '1'), T_G0)
    top_z = float(gnomon_w.bounds[1][2])          # 刀面（顶面）平面高度 ≈7.5
    gnomon_w = trimesh.boolean.union([gnomon_w, build_gnomon_mound()], engine='manifold')
    # v6.4：删除整行「中午12点为最佳观测时间」小字（12mm 笔画过细切片发糊），
    # 改为单个大字「表」——刀面向下刻 0.45mm 槽 + 蓝色嵌件（齐平不凸不凹），
    # 字顶朝 +Y（北，与南北字一致；刀面立起后 +Y 即竖直方向，字正立）。
    topv = gnomon_w.vertices[gnomon_w.vertices[:, 2] > top_z - 0.01]
    face_x0, face_x1 = topv[:, 0].min(), topv[:, 0].max()
    face_y0, face_y1 = topv[:, 1].min(), topv[:, 1].max()
    BX, BY = (face_x0 + face_x1) / 2, (face_y0 + face_y1) / 2
    assert BLADE_CH_SIZE < (face_x1 - face_x0) - 4.0, f'表字宽 {BLADE_CH_SIZE} 超出刀面 {face_x1-face_x0:.1f}'
    biao_geom = glyph_centered_polygon(BLADE_CHAR, BLADE_CH_SIZE, BX, BY)
    bb = biao_geom.bounds
    biao_cut = poly_extrude(biao_geom.buffer(INLAY_GAP), top_z - BLADE_FLUSH_D - 0.02, top_z + 0.20)
    gnomon_w = trimesh.boolean.difference([gnomon_w, biao_cut], engine='manifold')
    # v6.5：刀顶削短（打印 y > TRIM_Y=226.372 全去掉）→ 立起后表顶北角 z≈82.20，
    #       有效表高（圭面口径）74.698，冬至影尖 232.84 落回底板北沿 233.76 以内
    trim_cut = poly_extrude(box(200.0, TRIM_Y, 260.0, 245.0), -0.5, top_z + 1.0)
    gnomon_w = trimesh.boolean.difference([gnomon_w, trim_cut], engine='manifold')
    assert gnomon_w.is_watertight, '表片布尔后非流形'
    inlay_biao = poly_extrude(biao_geom, top_z - BLADE_FLUSH_D, top_z + 0.02)
    assert inlay_biao.is_watertight, '表字嵌件非流形'
    print(f'刀面 z={top_z:.3f} 面范围 x {face_x0:.2f}-{face_x1:.2f} y {face_y0:.2f}-{face_y1:.2f}; '
          f'「表」bbox {np.round(bb,2).tolist()} 中心 ({BX:.2f},{BY:.2f}) 深 {BLADE_FLUSH_D}mm 嵌件面数 {len(inlay_biao.faces)}')
    set_obj_mesh(o4, '1', transform_mesh(gnomon_w, np.linalg.inv(T_G0)))
    # 删除原独立文字部件：组件引用、对象定义、切片配置三处同步清理
    comps_el3 = obj3.find(NS+'components')
    for c in list(comps_el3.findall(NS+'component')):
        if c.attrib['objectid'] == '2':
            comps_el3.remove(c)
    for o in list(o4.findall(NS+'resources/'+NS+'object')):
        if o.attrib.get('id') == '2':
            o4.find(NS+'resources').remove(o)
    cfg3 = [o for o in cfg.findall('object') if o.attrib.get('id') == '3'][0]
    for pt in list(cfg3.findall('part')):
        if pt.attrib.get('id') == '2':
            cfg3.remove(pt)

    # 3) 蓝色嵌字部件（A 板刻度字 100 + B 板底面说明文字 101 + 表片刀面「表」102 +
    #    B 板凹窗底板「圭」103，世界坐标；侧壁字保持白色凸出并入 B 板）
    inlayA_local = inlayA_mesh
    inlayB_local = poly_extrude(bottom_geom, 0.0, BOTTOM_DEPTH)
    assert inlayA_local.is_watertight and inlayB_local.is_watertight

    v4_root = ET.Element(NS+'model', {'unit': 'millimeter', 'xml:lang': 'en-US',
                                      'requiredextensions': 'p'})
    ET.SubElement(v4_root, NS+'metadata', {'name': 'BambuStudio:3mfVersion'}).text = '1'
    vres = ET.SubElement(v4_root, NS+'resources')
    vres.append(mesh_to_xml_obj(inlayA_local, '100', '蓝色节气刻字_刻度板'))
    vres.append(mesh_to_xml_obj(inlayB_local, '101', '蓝色底面说明文字_北京版'))
    vres.append(mesh_to_xml_obj(inlay_biao, '102', '蓝色刀面表字_表片'))
    vres.append(mesh_to_xml_obj(inlay_gui, '103', '蓝色底板圭字_基座'))
    for o in vres.findall(NS+'object'):
        o.attrib[P+'UUID'] = f"00000{o.attrib['id']}-b206-40ff-9872-83e8017abed1"
    ET.SubElement(v4_root, NS+'build')

    # 3b) 新增 5 颗独立打印的塑料锁紧螺栓（4 角 + 中间 1，放在打印板左侧空位）
    screw = build_screw_mesh()
    for oid, tx, ty in [('60', 32.0, 170.0), ('61', 32.0, 210.0), ('62', 32.0, 130.0),
                        ('63', 32.0, 90.0), ('64', 32.0, 50.0)]:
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

    # 5) 蓝色嵌字分别并入 A / B / 表片对象（同对象内分部件指定料槽，避免跨对象刀路冲突）
    ET.SubElement(obj31.find(NS+'components'), NS+'component', {
        P+'path': '/3D/Objects/v6_inlay.model', 'objectid': '100',
        P+'UUID': '00000100-b206-40ff-9872-83e8017abed1',
        'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B31)[:3,:].T.reshape(-1))})
    for oid in ('101', '103'):
        ET.SubElement(obj49.find(NS+'components'), NS+'component', {
            P+'path': '/3D/Objects/v6_inlay.model', 'objectid': oid,
            P+'UUID': f'00000{oid}-b206-40ff-9872-83e8017abed1',
            'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B49)[:3,:].T.reshape(-1))})
    ET.SubElement(obj3.find(NS+'components'), NS+'component', {
        P+'path': '/3D/Objects/v6_inlay.model', 'objectid': '102',
        P+'UUID': '00000102-b206-40ff-9872-83e8017abed1',
        'transform': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B3)[:3,:].T.reshape(-1))})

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
    # 新增螺栓的 config 对象与切片板实例
    first_plate = cfg.find('plate')
    insert_idx = list(cfg).index(first_plate) if first_plate is not None else len(cfg)
    for oid in ('60', '61', '62', '63', '64'):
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
        for i, oid in enumerate(('60', '61', '62', '63', '64')):
            mi = ET.SubElement(plate_el, 'model_instance')
            ET.SubElement(mi, 'metadata', {'key': 'object_id', 'value': oid})
            ET.SubElement(mi, 'metadata', {'key': 'instance_id', 'value': '0'})
            ET.SubElement(mi, 'metadata', {'key': 'identify_id', 'value': str(500+i)})
    for md in cfg.find("object[@id='3']").findall('metadata'):
        if md.attrib.get('key') == 'extruder': md.set('value', '1')
    cfg3o = cfg.find("object[@id='3']")
    for pt in cfg3o.findall('part'):
        md = [x for x in pt.findall('metadata') if x.attrib.get('key') == 'extruder']
        if not md: md = [ET.SubElement(pt, 'metadata', {'key': 'extruder', 'value': ''})]
        md[0].set('value', '1')
    # v6.4：表片刀面蓝色「表」字部件（2 号料槽）
    pt102 = ET.SubElement(cfg3o, 'part', {'id': '102', 'subtype': 'normal_part',
                                          'uuid': '00000102-b206-40ff-9872-83e8017abed1'})
    ET.SubElement(pt102, 'metadata', {'key': 'name', 'value': '蓝色刀面表字'})
    ET.SubElement(pt102, 'metadata', {'key': 'matrix',
                  'value': ' '.join(f'{v:.9g}' for v in np.linalg.inv(B3).flatten())})
    ET.SubElement(pt102, 'metadata', {'key': 'extruder', 'value': '2'})
    ET.SubElement(pt102, 'mesh_stat', {'face_count': str(len(inlay_biao.faces)), 'edges_fixed': '0',
                                       'degenerate_facets': '0', 'facets_removed': '0',
                                       'facets_reversed': '0', 'backwards_edges': '0'})
    # v6.4：B 板凹窗底板蓝色「圭」字部件（2 号料槽，与 101 底面文字同一矩阵）
    cfg49o = cfg_map['49']
    pt103 = ET.SubElement(cfg49o, 'part', {'id': '103', 'subtype': 'normal_part',
                                           'uuid': '00000103-b206-40ff-9872-83e8017abed1'})
    ET.SubElement(pt103, 'metadata', {'key': 'name', 'value': '蓝色底板圭字'})
    ET.SubElement(pt103, 'metadata', {'key': 'matrix',
                   'value': '1 0 0 0 0 1 0 0 0 0 1 -30.206424446989594 0 0 0 1'})
    ET.SubElement(pt103, 'metadata', {'key': 'extruder', 'value': '2'})
    ET.SubElement(pt103, 'mesh_stat', {'face_count': str(len(inlay_gui.faces)), 'edges_fixed': '0',
                                       'degenerate_facets': '0', 'facets_removed': '0',
                                       'facets_reversed': '0', 'backwards_edges': '0'})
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
        'Target': '/3D/Objects/v6_inlay.model', 'Id': 'rel-4',
        'Type': 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'})

    # 8) 更新 3MF 元数据标题与描述
    for m in main_root.findall(NS+'metadata'):
        if m.attrib.get('name') == 'Title':
            m.text = '圭表 24节气观察工具（北京版 39.9°N · v6.5 修订版）'
        if m.attrib.get('name') == 'Description':
            m.text = ('北京版 v6.5：刻度改按实物「圭面影尖」重标（y=84.043+74.698·cotθ，'
                      'θ=正午太阳高度；夏至106.12/秋分146.51/冬至232.84），取代 v6 误用边框面(z=15)的旧基准；'
                      '表片刀顶削短 5.84mm（表顶北角 z=82.20，冬至影尖才落得回圭面内）；'
                      'A 板窗口南沿南北让位 0.66mm（消除与刀体南面 0.42mm 干涉，表片可完全竖直）；'
                      '小暑/大暑字位外移（103.72/114.47）紧贴各自刻线，去掉大暑旁的多余蓝线；'
                      '大雪/冬至字位微调 227.28/233.09；「南」字南移 1.0mm 避开夏至影尖。'
                      '沿用 v6.4：刀面「表」24mm / 底板「圭」18mm 蓝色齐平嵌字；'
                      'v6.3：外框补偿 0.874mm + 三级阶梯裙边 + B 板舌槽 1.45mm（螺栓孔坐标不变）；'
                      '底轴低坟包；底面说明文字；侧壁 11 节气白凸字；5×塑料锁紧螺栓。')

    def ser(root):
        s = ET.tostring(root, encoding='utf-8', xml_declaration=True)
        if b'xmlns:BambuStudio=' not in s:
            s = s.replace(b'<model ', b'<model xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" ', 1)
        return s
    files['3D/3dmodel.model'] = ser(main_root)
    files['3D/Objects/object_7.model'] = ser(o7)
    files['3D/Objects/object_6.model'] = ser(o6)
    files['3D/Objects/v6_inlay.model'] = ser(v4_root)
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
          'blade 表 faces', len(inlay_biao.faces), 'floor 圭 faces', len(inlay_gui.faces),
          'white side text faces', len(white_side.faces), 'screw faces', len(screw.faces),
          'B board watertight', boardB_w.is_watertight)

if __name__ == '__main__':
    main()
