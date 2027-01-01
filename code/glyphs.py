"""用 fontTools 提取中文字形轮廓，转为 Shapely 多边形（带内孔）。"""
import math
from fontTools.ttLib import TTCollection
from fontTools.pens.basePen import BasePen
from shapely.geometry import Polygon
from shapely.ops import unary_union

FONT_PATH = '/System/Library/Fonts/STHeiti Light.ttc'
FONT_INDEX = 1  # Heiti SC Light

def set_font(path, index=0):
    global FONT, GSUB, CMAP, UPM, FONT_PATH, FONT_INDEX
    FONT_PATH, FONT_INDEX = path, index
    FONT = (TTCollection(path).fonts[index] if path.endswith('.ttc') else TTFont(path))
    GSUB = FONT.getGlyphSet()
    CMAP = FONT.getBestCmap()
    UPM = FONT['head'].unitsPerEm

set_font(FONT_PATH, FONT_INDEX)

class FlattenPen(BasePen):
    def __init__(self, glyphSet, steps=10):
        super().__init__(glyphSet)
        self.steps = steps
        self.contours = []
        self.cur = []
        self.pos = (0, 0)
    def _moveTo(self, p):
        if self.cur: self.contours.append(self.cur)
        self.cur = [p]; self.pos = p
    def _lineTo(self, p):
        self.cur.append(p); self.pos = p
    def _curveToOne(self, p1, p2, p3):
        p0 = self.pos
        for i in range(1, self.steps + 1):
            t = i / self.steps; mt = 1 - t
            x = mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0]
            y = mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]
            self.cur.append((x, y))
        self.pos = p3
    def _qCurveToOne(self, p1, p2):
        p0 = self.pos
        for i in range(1, self.steps + 1):
            t = i / self.steps; mt = 1 - t
            x = mt*mt*p0[0] + 2*mt*t*p1[0] + t*t*p2[0]
            y = mt*mt*p0[1] + 2*mt*t*p1[1] + t*t*p2[1]
            self.cur.append((x, y))
        self.pos = p2
    def _closePath(self):
        if self.cur: self.contours.append(self.cur); self.cur = []
    def _endPath(self):
        self._closePath()

def glyph_polygon(ch, scale=1.0, dilate=0.0, bold=0.0):
    """返回以 (0,0) 左下、宽约 scale*UPM 的字形 Polygon；bold 为轮廓加粗(mm)。"""
    gname = CMAP.get(ord(ch))
    if not gname: raise ValueError('no glyph ' + ch)
    pen = FlattenPen(GSUB, steps=12)
    GSUB[gname].draw(pen)
    polys = []
    for c in pen.contours:
        if len(c) >= 3:
            p = Polygon(c)
            if p.is_valid and p.area > 1e-3:
                polys.append(p)
    # TrueType 非零环绕：按面积从大到小，奇数为洞
    polys.sort(key=lambda p: -p.area)
    shells, holes = [], []
    for p in polys:
        pt = p.representative_point()
        inside = [s for s in shells if s.contains(pt)]
        if len(inside) % 2 == 0:
            shells.append(p)
        else:
            holes.append((min(inside, key=lambda s: s.area), p))
    # 修复：每个 shell 累减其全部孔洞（旧写法把裸 shell 与差集一起 union，会把孔填回）
    geoms = []
    for s in shells:
        m = s
        for ss, h in holes:
            if ss is s:
                m = m.difference(h)
        geoms.append(m)
    out = unary_union(geoms)
    # 归一化到 scale×scale 单位盒（按字形自身 bbox），再轮廓加粗保证打印笔画
    x0, y0, x1, y1 = out.bounds
    def norm_poly(p):
        def norm(coords):
            return [((x-x0)/(x1-x0)*scale, (y-y0)/(y1-y0)*scale) for x, y in coords]
        return Polygon(norm(p.exterior.coords), [norm(r.coords) for r in p.interiors])
    parts = [norm_poly(p) for p in (out.geoms if hasattr(out, 'geoms') else [out])]
    out = unary_union(parts)
    if bold > 0:
        out = out.buffer(bold, join_style=1)
    return out

if __name__ == '__main__':
    from PIL import Image, ImageDraw
    for ch in ['夏','至','春','分','冬','北','南']:
        p = glyph_polygon(ch, scale=8.0, bold=0.12)
        print(ch, 'bounds', [round(v,2) for v in p.bounds], 'area', round(p.area,1), 'geoms', p.geom_type)
    # 拼一个预览图
    W,H=600,260
    im=Image.new('RGB',(W,H),(250,250,250)); d=ImageDraw.Draw(im)
    for k,ch in enumerate('夏至春分冬至'):
        p=glyph_polygon(ch,scale=7.0,bold=0.12)
        offx=20+k*95
        def T(coords): return [(offx+x*9, 220-y*9) for x,y in coords]
        for poly in (p.geoms if hasattr(p,'geoms') else [p]):
            d.polygon(T(poly.exterior.coords),fill=(30,100,200))
            for r in poly.interiors: d.polygon(T(r.coords),fill=(250,250,250))
    im.save('/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_v2/glyph_test.png')
