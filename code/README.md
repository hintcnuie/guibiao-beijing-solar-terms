# 代码说明

按会话中的实际执行顺序整理；依赖 Python 3 + numpy + Pillow（解析 3MF 与栅格化高度图），网页构建用 Python 标准库即可。

| 脚本 | 用途 |
|---|---|
| `analyze.py` | 解析 3MF 生产扩展 `p:path` / `p:transform`，递归遍历组件到世界坐标并输出包围盒 |
| `analyze2.py` | 按三个顶层打印件分组统计包围盒，并绘制俯视/侧视投影图辅助识别结构 |
| `render.py` | 按三角面法向与深度排序重绘三视图 |
| `heightmap.py` | 将三角网格栅格化为 0.5 mm/像素高度图，沿中线采样定位刻度窗与插槽 |
| `parts.py` | 结合 `Metadata/model_settings.config` 输出每个部件的中文名与世界坐标 |
| `build_beijing.py` | **核心生成脚本**：烘焙表片缩短至 80 mm、按北京影长重排 26 个节气文字/刻线、更新 3MF 元数据、输出北京版 3MF 与节气 CSV |
| `md_to_html.py` | 将 `article.md` 转为带目录、SVG 插图和公式排版的科普 HTML（`SUMMARY.md` 与文章中的路径需按本机调整） |
| `interactive_template.html` | Three.js 单页模板，含 `/*__THREE_INLINE__*/` 占位符与全部场景/交互逻辑（已按 v6.5 实物基准 H=74.698 mm / y₀=84.043 mm 校对） |
| `build_interactive.py` | 把 `vendor/three.r128.min.js` 内联到模板，生成 `deliverables/圭表与二十四节气-ThreeJS互动演示.html` |
| `verify_html_v65.py` | 读 v6.5 3MF 立起表片、逐三角形投影到圭面 z=7.5，实测 13 节气影长/刻线并与互动页旧值对比，输出 `html_vs_model_v65.csv` |
| `article.md` | 科普文 Markdown 源（与 `deliverables/` 中的 md 一致） |
| `Beijing_solar_terms.csv` | 计算表源副本 |

## 复现

```bash
python3 build_interactive.py   # 生成离线互动网页
```

运行 `build_beijing.py` 前需先下载 MakerWorld 原模型，并将脚本顶部 `SRC` / `OUT` 改为本机路径；脚本保留了对 `KMAP`（26 个组件 → 节气序号）和 `y = 85.4 + 12.233k` 原刻度的精确校验。

## 关键公式

```text
λ_k = 90° + 15°k                       k = 0..12（夏至 → 冬至）
δ_k = arcsin(sin 23.4393° · sin λ_k)
α_k = 90° − φ + δ_k
L_k = H / tan α_k = H · tan(φ − δ_k)
y_k = y₀ + L_k                         北京 v6.5：φ=39.9042°, H=74.698 mm, y₀=84.043 mm（v1 曾用 80 / 70.2）
真太阳时正午 ≈ 12:00 + (120° − λ)/15° − 均时差/60
```
