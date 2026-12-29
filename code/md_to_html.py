import re, html, os

SRC = '/Users/Think/WorkBuddy/2026-12-29-01-08-45/guibiao_work/article.md'
OUT = '/Users/Think/本地桌面/12/3D/教育/二十四节气/一根竿子量出四季-圭表科普.html'

FIG1 = '''<svg viewBox="0 0 720 270" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="圭表结构示意图">
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eef5ff"/><stop offset="1" stop-color="#fdfaf2"/></linearGradient>
  <marker id="ar" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0,0 L9,4.5 L0,9 z" fill="#d4892a"/></marker>
</defs>
<rect width="720" height="270" rx="14" fill="url(#sky)" stroke="#d9e3ee"/>
<circle cx="120" cy="52" r="26" fill="#f6b942"/><g stroke="#f6b942" stroke-width="2.5" stroke-linecap="round">
<line x1="120" y1="12" x2="120" y2="20"/><line x1="120" y1="84" x2="120" y2="92"/><line x1="80" y1="52" x2="88" y2="52"/><line x1="152" y1="52" x2="160" y2="52"/>
<line x1="92" y1="24" x2="98" y2="30"/><line x1="142" y1="74" x2="148" y2="80"/><line x1="148" y1="24" x2="142" y2="30"/><line x1="98" y1="74" x2="92" y2="80"/></g>
<text x="120" y="112" text-anchor="middle" font-size="14" fill="#a86b17" font-weight="600">太阳（正南天空）</text>
<line x1="146" y1="62" x2="272" y2="132" stroke="#d4892a" stroke-width="2.5" stroke-dasharray="7 5" marker-end="url(#ar)"/>
<line x1="146" y1="44" x2="272" y2="62" stroke="#e7c98a" stroke-width="1.6" stroke-dasharray="5 5"/>
<rect x="268" y="202" width="390" height="18" rx="3" fill="#c9d8e8" stroke="#7996b3" stroke-width="1.5"/>
<rect x="268" y="62" width="12" height="140" rx="3" fill="#356c9b" stroke="#1f4c73" stroke-width="1.5"/>
<rect x="280" y="202" width="132" height="7" fill="#4a4a4a" opacity="0.72"/>
<circle cx="412" cy="205.5" r="5" fill="#d1493e"/>
<text x="274" y="50" font-size="15" font-weight="700" fill="#1f4c73">表（竖直标杆）</text>
<text x="420" y="192" font-size="14" font-weight="700" fill="#b53a30">影尖</text>
<text x="335" y="238" font-size="15" font-weight="700" fill="#3c5975">圭（水平刻度尺，指向正北）</text>
<text x="235" y="222" font-size="14" font-weight="700" fill="#1c4c78">← 南</text>
<text x="655" y="222" font-size="14" font-weight="700" fill="#1c4c78">北 →</text>
<line x1="282" y1="62" x2="282" y2="202" stroke="#356c9b" stroke-width="1" stroke-dasharray="3 4"/>
<line x1="282" y1="150" x2="272" y2="150" stroke="#356c9b"/>
<text x="252" y="155" font-size="13" fill="#356c9b">H</text>
<line x1="282" y1="220" x2="412" y2="220" stroke="#b53a30" stroke-width="1.5"/>
<line x1="282" y1="215" x2="282" y2="225" stroke="#b53a30"/><line x1="412" y1="215" x2="412" y2="225" stroke="#b53a30"/>
<text x="347" y="256" text-anchor="middle" font-size="14" fill="#b53a30">影长 L = H × tan(φ − δ)</text>
<g fill="#7996b3">
<line x1="320" y1="202" x2="320" y2="212" stroke-width="1.5"/><line x1="360" y1="202" x2="360" y2="212" stroke-width="1.5"/>
<line x1="460" y1="202" x2="460" y2="212" stroke-width="1.5"/><line x1="520" y1="202" x2="520" y2="212" stroke-width="1.5"/>
<line x1="580" y1="202" x2="580" y2="212" stroke-width="1.5"/><line x1="640" y1="202" x2="640" y2="212" stroke-width="1.5"/></g>
</svg>'''

FIG2 = '''<svg viewBox="0 0 720 285" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="黄道、天赤道与太阳赤纬示意图">
<rect width="720" height="285" rx="14" fill="#f7fafe" stroke="#d9e3ee"/>
<text x="24" y="32" font-size="16" font-weight="700" fill="#1d3557">黄道与天赤道相交 23.44°：太阳赤纬在 ±23.44° 之间来回移动</text>
<!-- ecliptic band -->
<path d="M60,175 Q360,35 660,175" fill="none" stroke="#e0a12b" stroke-width="5"/>
<path d="M60,175 Q360,235 660,175" fill="none" stroke="#e0a12b" stroke-width="5" stroke-dasharray="6 5" opacity=".55"/>
<line x1="50" y1="175" x2="670" y2="175" stroke="#4b86b4" stroke-width="3"/>
<text x="668" y="168" text-anchor="end" font-size="13" fill="#356c9b" font-weight="600">天赤道（δ = 0°）</text>
<text x="356" y="46" text-anchor="middle" font-size="14" fill="#a86b17" font-weight="700">黄道（太阳一年走的路）</text>
<circle cx="360" cy="105" r="9" fill="#f6b942" stroke="#a86b17" stroke-width="2"/>
<circle cx="60" cy="175" r="7" fill="#3f9c72"/><circle cx="660" cy="175" r="7" fill="#3f9c72"/>
<text x="60" y="200" text-anchor="middle" font-size="13" fill="#2c7856" font-weight="600">春分</text>
<text x="660" y="200" text-anchor="middle" font-size="13" fill="#2c7856" font-weight="600">秋分</text>
<text x="360" y="92" text-anchor="middle" font-size="13" fill="#a86b17" font-weight="700">夏至 δ=+23.44°</text>
<line x1="360" y1="118" x2="360" y2="175" stroke="#d1493e" stroke-width="2" stroke-dasharray="4 3"/>
<text x="370" y="150" font-size="12" fill="#b53a30">δ</text>
<!-- winter solstice lower arc marker -->
<circle cx="360" cy="245" r="7" fill="#4a6fa5"/>
<text x="360" y="270" text-anchor="middle" font-size="13" fill="#345581" font-weight="700">冬至 δ=−23.44°</text>
<path d="M60,175 Q360,245 660,175" fill="none" stroke="#4a6fa5" stroke-width="2" stroke-dasharray="2 4" opacity=".45"/>
<!-- angle annotation -->
<line x1="60" y1="175" x2="205" y2="133" stroke="#9aa8b8" stroke-width="1.2" stroke-dasharray="3 3"/>
<path d="M118,175 A58,58 0 0,1 113,158" fill="none" stroke="#a86b17" stroke-width="2"/>
<text x="122" y="163" font-size="12" fill="#a86b17" font-weight="700">23.44°</text>
<!-- right small legend -->
<rect x="470" y="210" width="222" height="58" rx="8" fill="#eef4fb" stroke="#d2e0ee"/>
<text x="482" y="231" font-size="12.5" fill="#1d3557">太阳直射北回归线 → 北半球</text>
<text x="482" y="250" font-size="12.5" fill="#1d3557">夏至正午太阳最高、影子最短</text>
</svg>'''

FIG3 = '''<svg viewBox="0 0 720 320" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="北京真实影长与原版等距刻度对比">
<rect width="720" height="320" rx="14" fill="#f7fafe" stroke="#d9e3ee"/>
<text x="24" y="30" font-size="16" font-weight="700" fill="#1d3557">北京（H=80 mm）：真实影长曲线 vs 原版等距刻度</text>
<g font-size="11.5" fill="#6b7d90">
<line x1="66" y1="60" x2="66" y2="265" stroke="#a8b7c7"/><line x1="66" y1="265" x2="688" y2="265" stroke="#a8b7c7"/>
<line x1="66" y1="213" x2="688" y2="213" stroke="#e5ecf3"/><text x="58" y="217" text-anchor="end">40</text>
<line x1="66" y1="161" x2="688" y2="161" stroke="#e5ecf3"/><text x="58" y="165" text-anchor="end">80</text>
<line x1="66" y1="109" x2="688" y2="109" stroke="#e5ecf3"/><text x="58" y="113" text-anchor="end">120</text>
<line x1="66" y1="57" x2="688" y2="57" stroke="#e5ecf3"/><text x="58" y="61" text-anchor="end">160</text>
<text x="66" y="282" text-anchor="middle">夏至</text><text x="157" y="282" text-anchor="middle">立秋</text>
<text x="249" y="282" text-anchor="middle">秋分</text><text x="340" y="282" text-anchor="middle">立冬</text>
<text x="432" y="282" text-anchor="middle">冬至</text>
<text x="58" y="48" text-anchor="end">mm</text>
</g>
<polyline fill="none" stroke="#d1493e" stroke-width="3" points="66,258 100,257 132,253 166,246 199,236 233,224 266,208 299,190 333,171 366,151 400,133 433,119 466,113"/>
<polyline fill="none" stroke="#4b86b4" stroke-width="2.4" stroke-dasharray="7 5" points="66,230 99,223 132,216 166,209 199,202 233,195 266,188 299,181 333,174 366,167 400,160 433,153 466,146"/>
<g fill="#d1493e"><circle cx="66" cy="258" r="3.5"/><circle cx="166" cy="246" r="3.5"/><circle cx="266" cy="208" r="3.5"/><circle cx="366" cy="151" r="3.5"/><circle cx="466" cy="113" r="3.5"/></g>
<rect x="492" y="62" width="205" height="74" rx="8" fill="#eef4fb" stroke="#d2e0ee" font-size="12.5" fill="#1d3557"/>
<line x1="504" y1="84" x2="532" y2="84" stroke="#d1493e" stroke-width="3"/><text x="540" y="88">真实影长 = H·tan(φ−δ)</text>
<line x1="504" y1="108" x2="532" y2="108" stroke="#4b86b4" stroke-width="2.4" stroke-dasharray="6 4"/><text x="540" y="112">原版刻度（每节气 12.23 mm）</text>
<text x="498" y="165" font-size="12.5" fill="#b53a30" font-weight="600">白露附近最大偏差 +22.4 mm</text>
<text x="498" y="187" font-size="12.5" fill="#1d3557">夏季刻度密、冬季刻度疏，</text>
<text x="498" y="207" font-size="12.5" fill="#1d3557">等距排布必然读错节气。</text>
<text x="24" y="308" font-size="11.5" fill="#778899">横坐标按节气顺序等距排列；纵坐标为距表南面的影长 L（mm），原版刻度以 y−70.2 mm 换算作对比。</text>
</svg>'''

MATH = {
    r'\delta=\arcsin(\sin 23.4393^\circ \cdot \sin\lambda)': 'δ = arcsin( sin 23.4393° · sin λ )',
    r'\alpha = 90^\circ-\varphi+\delta': 'α = 90° − φ + δ',
    r'\boxed{\,L = \frac{H}{\tan\alpha}=H\cdot\tan(\varphi-\delta)\,}': 'L = H / tan α = H · tan(φ − δ)',
    r'y_k = y_0 + H\cdot\tan(\varphi-\delta_k),\qquad \delta_k=\arcsin(\sin\varepsilon\cdot\sin\lambda_k),\quad \lambda_k=90^\circ-15^\circ k': 'yₖ = y₀ + H·tan(φ − δₖ)， δₖ = arcsin(sin ε·sin λₖ)， λₖ = 90° + 15°·k',
    r'y_k = y_0 + H\cdot\tan(\varphi-\delta_k)': 'yₖ = y₀ + H · tan(φ − δₖ)',
    r'\delta_k=\arcsin(\sin\varepsilon\cdot\sin\lambda_k)': 'δₖ = arcsin( sin ε · sin λₖ )',
    r'\lambda_k=90^\circ-15^\circ k': 'λₖ = 90° + 15°·k',
    r't_{\text{正午}} = 12{:}00 + (120^\circ-\lambda)\times 4\text{ 分钟} - EoT': 't正午 = 12:00 + (120° − λ) × 4 分钟 − EoT',
    r'EoT \approx 9.87\sin 2B - 7.53\cos B - 1.5\sin B': 'EoT ≈ 9.87·sin(2B) − 7.53·cos B − 1.5·sin B',
    r'B=\dfrac{2\pi(N-81)}{364}': 'B = 2π(N − 81) / 364',
}

def render_inline(s):
    # display math first
    for k, v in MATH.items():
        s = s.replace('$$' + k + '$$', '<div class="formula">' + html.escape(v) + '</div>')
        s = s.replace('$' + k + '$', '<span class="math">' + html.escape(v) + '</span>')
    s = html.escape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    return s

def convert(md):
    lines = md.split('\n')
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('![') and line.endswith(']'):
            tag = line[2:-1]
            out.append('<figure class="fig">' + {'figure1': FIG1, 'figure2': FIG2, 'figure3': FIG3}[tag] + '</figure>')
            i += 1; continue
        if line.strip().startswith('|') and i+1 < len(lines) and re.match(r'^\|[\s:|\-]+\|$', lines[i+1].strip()):
            hdr = [c.strip() for c in line.strip().strip('|').split('|')]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            th = ''.join('<th>' + render_inline(c) + '</th>' for c in hdr)
            tb = ''.join('<tr>' + ''.join('<td>' + render_inline(c) + '</td>' for c in r) + '</tr>' for r in rows)
            out.append('<div class="tablewrap"><table><thead><tr>' + th + '</tr></thead><tbody>' + tb + '</tbody></table></div>')
            continue
        if line.startswith('$$') and line.endswith('$$'):
            key=line[2:-2]
            out.append('<div class="formula">'+html.escape(MATH.get(key,key))+'</div>')
            i+=1; continue
        m = re.match(r'^(#{1,4})\s+(.*)', line)
        if m:
            lvl = len(m.group(1))
            out.append(f'<h{lvl}>' + render_inline(m.group(2)) + f'</h{lvl}>')
            i += 1; continue
        if line.startswith('> '):
            buf = []
            while i < len(lines) and lines[i].startswith('> '):
                buf.append(lines[i][2:]); i += 1
            out.append('<blockquote>' + '<br>'.join(render_inline(x) for x in buf) + '</blockquote>')
            continue
        if re.match(r'^\d+\.\s+', line) or line.startswith('- '):
            ordered = bool(re.match(r'^\d+\.\s+', line))
            tag = 'ol' if ordered else 'ul'
            items = []
            while i < len(lines) and (re.match(r'^\d+\.\s+', lines[i]) if ordered else lines[i].startswith('- ')):
                txt = re.sub(r'^(\d+\.\s+|-\s+)', '', lines[i])
                items.append('<li>' + render_inline(txt) + '</li>'); i += 1
            out.append(f'<{tag}>' + ''.join(items) + f'</{tag}>')
            continue
        if line.strip() == '---':
            out.append('<hr>'); i += 1; continue
        if line.strip() == '':
            i += 1; continue
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(('#','|','>','- ','![')) and not re.match(r'^\d+\.\s+', lines[i]) and lines[i].strip() != '---':
            buf.append(lines[i]); i += 1
        out.append('<p>' + render_inline(' '.join(buf)) + '</p>')
    return '\n'.join(out)

md = open(SRC, encoding='utf-8').read()
lines = md.split('\n')
# 前两行为文章标题与副标题，已在模板头部呈现
assert lines[0].startswith('# ') and lines[1].startswith('### ')
body = convert('\n'.join(lines[3:]))
CSS = '''
:root{--ink:#223348;--muted:#5f7083;--accent:#b7791f;--blue:#2f6b9e;--red:#bf453a;--bg:#f8f6f1;--card:#ffffff;--line:#e2e8ef}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,sans-serif;line-height:1.82;font-size:16.5px}
main{max-width:900px;margin:0 auto;padding:48px 26px 80px;background:var(--card);box-shadow:0 4px 36px rgba(31,54,80,.07)}
p.sub{color:#5f7083;margin-top:0;font-size:1.05rem}
h1{font-size:2.15rem;line-height:1.35;margin:0 0 6px;color:#18304b;letter-spacing:.02em}
h2{font-size:1.42rem;margin:2.3em 0 .7em;padding-left:14px;border-left:4px solid var(--accent);color:#18304b}
h3{font-size:1.12rem;margin:1.7em 0 .6em;color:#274f76}
p{margin:.7em 0}
hr{border:0;border-top:1px dashed #cfd9e3;margin:2.2em 0}
strong{color:#16364d}
blockquote{margin:1.2em 0;padding:14px 18px;background:#f3f7fb;border-left:4px solid var(--blue);border-radius:0 8px 8px 0;color:#39536d;font-size:.96em}
ul,ol{padding-left:1.45em;margin:.7em 0}
li{margin:.35em 0}
code{background:#eef3f8;padding:1px 6px;border-radius:4px;font-size:.9em;color:#24527a}
.formula{text-align:center;margin:1.1em 0;padding:14px 16px;background:#f4f8fc;border:1px solid #dce7f1;border-radius:10px;font-family:"Times New Roman",Georgia,serif;font-size:1.16rem;color:#1b4265;font-weight:600;letter-spacing:.02em}
.math{font-family:Georgia,serif;color:#1b4265;font-weight:600;white-space:nowrap}
.tablewrap{overflow-x:auto;margin:1.1em 0}
table{border-collapse:collapse;width:100%;font-size:.9rem;line-height:1.55}
th{background:#eaf1f8;color:#1d3f60;font-weight:700;text-align:left;padding:9px 10px;border-bottom:2px solid #c8d9ea;white-space:nowrap}
td{padding:8px 10px;border-bottom:1px solid #e6edf4}
tbody tr:nth-child(even){background:#fafcfe}
.fig{margin:1.4em 0;text-align:center}
.fig svg{width:100%;height:auto;max-width:720px}
nav.toc{background:#f4f7fa;border:1px solid #dde7f0;border-radius:12px;padding:16px 22px;margin:26px 0 8px;font-size:.94rem}
nav.toc b{color:#1d3f60;display:block;margin-bottom:6px}
nav.toc a{color:#2f6b9e;text-decoration:none;margin-right:14px;line-height:2}
nav.toc a:hover{text-decoration:underline}
.tag{display:inline-block;background:#fbf0dc;color:#9a6113;border:1px solid #eccf9c;border-radius:20px;padding:2px 11px;font-size:.8rem;font-weight:700;margin-bottom:10px}
footer{margin-top:3em;padding-top:1.2em;border-top:1px solid var(--line);color:var(--muted);font-size:.85rem}
@media print{body{background:#fff}main{box-shadow:none;padding:0}nav.toc{display:none}}
'''
TOC = '''<nav class="toc"><b>目录（点标题跳转）</b>
<a href="#s1">一、影子会变魔术</a><a href="#s2">二、古人用圭表做了什么</a><a href="#s3">三、三千年的接力</a>
<a href="#s4">四、背后的数学</a><a href="#s5">五、为什么这个 3D 打印件测不准</a><a href="#s6">六、换一座城市怎么改</a>
<a href="#s7">七、实例：北京圭表</a><a href="#s8">八、把地球和影子连起来看</a></nav>'''
# add ids to h2
cnt = [0]
def add_id(m):
    cnt[0] += 1
    return f'<h2 id="s{cnt[0]}">' + m.group(1) + '</h2>'
body = re.sub(r'<h2>(.*?)</h2>', add_id, body)
full = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>一根竿子量出四季 —— 圭表科普</title><style>{CSS}</style></head>
<body><main><span class="tag">小学生 · 中学生科普 ｜ 附 3D 打印北京版参数</span>
<h1>一根竿子量出四季</h1>
<p class="sub">——从「立竿见影」到北京版二十四节气圭表</p>
{TOC}
{body}
<footer>本文与《圭表与二十四节气·ThreeJS 互动演示》《圭表-北京刻度计算表.csv》《圭表-北京版-39.9N.3mf》配套使用。</footer>
</main></body></html>'''
open(OUT, 'w', encoding='utf-8').write(full)
print('wrote', OUT, len(full))
