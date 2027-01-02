# 圭表 · 北京版校准与二十四节气互动演示

把一件来自 MakerWorld 的「24 节气圭表」3D 打印件，按**北京（39.9042°N，116.4074°E）**重新核算，做成可打印的北京版 3MF，并配套一篇中小学生科普文和一个离线可用的 Three.js 互动网页。

> 完整工作记录与科学推导见 **[SUMMARY.md](SUMMARY.md)**（会话主要工作内容总结）。

## 一句话结论

原模型的节气刻度是**等距排布**（12.233 mm/节气），而真实正午影长满足非线性关系 $L = H\tan(\varphi-\delta)$；同时表片过长且插槽松、容易倾斜。因此不是「改一个缩放比例」就能修好，需要按当地纬度重算 13 个节气刻度位置并让表片竖直、高度确定。

## 核心参数（北京天安门）

- 纬度 φ = 39.9042°N，经度 λ = 116.4074°E，黄赤交角 ε = 23.4393°
- 受光面基准（足位）y₀ = 84.043 mm（立起后表片刀体北面在 A 板打印坐标系中的位置；v6.5 实测基准）
- 有效表高 H = 74.698 mm（削短后表顶北角 z 82.20 − 影子实际落点圭面 z 7.5；v6.5 实测基准）
  > v6 曾用「刻度面 z=15.0 的外框面」与表顶 z 88.17 作基准（83.96 / 73.17），但实物影子只落在 z=7.5 的圭面上，故 v6.5 起改为按圭面影尖重标
- 节气 $k$ 太阳黄经 $\lambda_k = 90^\circ + 15^\circ k$，赤纬 $\delta_k = \arcsin(\sin\varepsilon\sin\lambda_k)$
- 正午太阳高度 $\theta_k = 90^\circ - (\varphi - \delta_k)$，影长 $L_k = H\cot\theta_k$，刻度位置 $y_k = y_0 + L_k$

| 节气 | 正午高度 | 影长 L | 3MF Y |
|---|---|---|---|
| 夏至 | 73.535° | 22.08 mm | 106.12 mm |
| 秋分 | 50.096° | 62.47 mm | 146.51 mm |
| 冬至 | 26.656° | 148.80 mm | 232.84 mm |

真太阳时正午为北京时间 **11:58–12:20**（经度差 + 均时差）。完整 13 节气见 [圭表-北京刻度计算表.csv](deliverables/圭表-北京刻度计算表.csv)。

## 最终产出物（`deliverables/`）

| 文件 | 说明 |
|---|---|
| [圭表与二十四节气-ThreeJS互动演示.html](deliverables/圭表与二十四节气-ThreeJS互动演示.html) | **单文件离线网页**（已按 v6.5 实物模型校对修正，见 [校验报告](VALIDATION-互动页-v6.5.md)）：内联 Three.js r128；左为地球黄道公转与 23.44° 轴倾，右为北京圭表正午测影，双场景实时联动；默认表高 74.698 mm、y₀=84.043 mm，24 节气影长与 3MF 实测投影差 ≤0.02 mm；支持浅色/深色/跟随系统主题、24 节气跳转、公转播放、城市与表高切换、原版等距刻度对比、影长曲线 |
| [一根竿子量出四季-圭表科普.html](deliverables/一根竿子量出四季-圭表科普.html) | 面向小学生 / 中学生的排版版科普文，含 3 幅自绘示意图、目录与 4 张数据表，可直接打印 |
| [一根竿子量出四季-圭表科普.md](deliverables/一根竿子量出四季-圭表科普.md) | 同一篇文章的 Markdown 源，便于二次编辑 |
| [圭表-北京刻度计算表.csv](deliverables/圭表-北京刻度计算表.csv) | 13 节气的黄经、赤纬、正午高度、影长、3MF Y 坐标与真太阳时正午 |
| [圭表-北京版-39.9N-v6修订版.3mf](deliverables/圭表-北京版-39.9N-v6修订版.3mf) | **最新版（v6.5）**：13 节气刻度按实物圭面影尖重标、表片刀顶削短 5.84mm、A 板窗口南沿让位 0.66mm、刻线/文字位重排消除多余蓝线；含 v6–v6.4 全部改动（糊字修复、5×螺栓贯穿、24 节气侧壁字、刀面「表」+ 底板「圭」），切片 Success 零警告（详见下方版本演进） |
| [圭表-北京版-39.9N.3mf](deliverables/圭表-北京版-39.9N.3mf) | v1 初版（表高 80mm 旧基准）；历史版本 v2–v5 的 3MF 也在本目录 |

> 网页和 HTML 文章下载到本地后用浏览器直接打开即可（无需联网、无需服务器）。

## 代码与复现（`code/`）

解析原 3MF、生成北京版、渲染文章、构建互动页的全部脚本都在 `code/`，详见 [code/README.md](code/README.md)。

```bash
# 由模板 + vendor/three.r128.min.js 重新构建离线互动网页
python3 code/build_interactive.py

# 由 Markdown 重新生成排版版科普 HTML（按本机路径调整源/目标路径）
python3 code/md_to_html.py
```

`build_beijing.py` 需要原始 3MF 作为输入，请从 [MakerWorld 原模型页](https://makerworld.com.cn/zh/models/1687095-gui-biao-24jie-qi-guan-chao-gong-ju?from=search#profileId-1854339) 下载后修改脚本中的 `SRC` 路径再运行。

## 版本演进（每版一个 Issue + 一个 Commit）

| 版本 | 主要改动 | Issue |
|---|---|---|
| v2 | 竖排放大蓝色齐平嵌字 + 大尺寸加固连接结构 | [#1](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/1) |
| v3 | 移除冗余卡扣，侧壁节气字改白色微凸（基座单色打印） | [#2](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/2) |
| v4 | 2 颗塑料锁紧螺栓 + 0.8mm 舌槽精准接缝 + 底面齐平说明文字 | [#3](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/3) |
| v5 | 表片底轴降低、底面文字精简放大 | [#4](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/4) |
| v6 | 糊字根因修复（glyphs 孔洞 bug）+ 底轴改低坟包 + 悬空文字嵌入 + 刻度按正午影长公式重排（足位 83.96 / 有效表高 73.17），拟合证实原版刻线为均匀装饰网格 | [#5](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/5) |
| v6.1 | 删除与寒露重叠的孔、四角定位销改螺栓贯穿（5 颗）、侧壁补全 24 节气字 | [#6](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/6) |
| v6.2 | 凹窗南北字顺时针旋转 90°（字顶朝北与影子一致）、侧壁字改白色凸出并下移（免多色换料）、删除小暑引线 | [#7](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/7) |
| v6.3 | 表片刀面文字改蓝色齐平嵌字（不凸不凹）+ 上下盖接缝 ~1mm 误差修复（A 板外框补偿 0.874mm + 阶梯锥度裙边 + 1.45mm 深舌槽，螺栓孔坐标不变） | [#8](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/8) |
| v6.4 | 表片刀面整行小字改单个蓝色大字「表」（24mm，字顶朝北正立，齐平嵌字）+ 凹窗底板南北中间新增蓝色「圭」字（18mm，方向同南北字） | [#9](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/9) |
| v6.5 | 13 节气刻度按实物圭面（z=7.5）影尖重标（y₀=84.043 / H=74.698），消除旧刻度最大 13.8mm 偏差；表片刀顶削短 5.84mm 使冬至影尖落回底板内；A 板窗口南沿让位 0.66mm 消除表片干涉；刻线与文字位重排（小暑/大暑字各贴自己刻线，消除「大暑旁多余蓝线」） | [#10](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/10) |
| 互动页校验 | Three.js 互动页按 v6.5 实物模型严格校验并修正：基准改为 H=74.698 / y₀=84.043（旧值致影长偏长 1.58–10.58 mm）、修正 24 节气真太阳时日期映射（11 个节气最大偏 15.1 min）、越界提示阈值、表片厚度 7.5 mm 与影起点、动态表头等 | [#11](https://github.com/hintcnuie/guibiao-beijing-solar-terms/issues/11) |

## 主题与太阳方位说明

网页默认浅色，可切换深色或跟随系统。地面视角中**正午太阳位于表的南侧（−Z），影子投向北侧（+Z）**，光线「太阳 → 表顶 → 影尖」严格共线，体现的是光的直线传播；太阳图标只作方向示意，不代表真实距离和大小比例。详见 [SUMMARY.md 第 5 节](SUMMARY.md#5-阶段五主题切换--太阳方位与投影纠错)。

## 来源与许可

- 原 3MF 模型来自 MakerWorld，版权归原作者所有；北京版 3MF 为基于几何测量与天文计算生成的教学用衍生文件，仅作个人学习与研究，未上传 MakerWorld，请勿商业分发。
- `vendor/three.r128.min.js`：Three.js Authors，MIT License。
- 自行编写的代码、科普文与计算表可用于学习、修改与非商业分享。
