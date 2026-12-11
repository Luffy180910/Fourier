# CLAUDE.md

本文件为 Claude Code 在此仓库中工作时提供指引。

## 项目概述

用傅里叶级数旋转向量（epicycles）做 Manim 动画，基于 manim 社区版 **0.17.3**。代码改编自知乎金翰文的回答。纯脚本，没有包结构，也没有测试。两条线：

1. **画 SVG 路径**（音符等）：`coef.py` → `music.txt` → `scene.py`
2. **写汉字**：`text_coef.py` → `yeshen*.json` → `yeshen_scene.py`（简洁版）/ `yeshen_fx.py`（特效版）

## 环境与命令

依赖固定在 `requirements.txt`：manim==0.17.3、numpy<2、setuptools<70（manim 0.17.3 需要 `pkg_resources`），以及 svgpathtools、matplotlib、fonttools、shapely。Python 3.8–3.11。macOS 上运行 `bash setup.sh`，会创建 `.venv`。Linux 需要系统包 `libcairo2-dev`、`libpango1.0-dev`、`ffmpeg`。

```bash
python coef.py music.svg music.txt --preview      # SVG -> 系数 txt（--preview 输出 preview.png）
python text_coef.py --text 你好 --out nihao.json   # 汉字 -> 系数 json（字体自动下载到 fonts/）
manim -pql scene.py Normal                         # 另有 NeedZoom / ZoomToFullScreen
manim -pql --disable_caching yeshen_scene.py YeShen
manim -pql --disable_caching yeshen_fx.py YeShenFX
```

验证改动的方法：用低分辨率实际渲染一遍（`-ql -r 320,180`），看能否正常退出。

## 架构

- `coef.py`：`svg_to_coef` 沿 SVG 路径按等弧长采样，用 `np.trapz` 积分，得到频率 `0, 1, -1, 2, -2, …`（按绝对值排序）对应的复系数；`save_coef` 按 `<freq> <complex>` 每行一个写入文件。
- `scene.py`：`FourierCirclesSceneWithCamera(ZoomedScene)`（改编自 3b1b）加上三个示例场景。
  - 时间由 `self.vector_clock`（ValueTracker + updater）推进，每个向量和圆都是独立的 mobject，各自带 updater。场景只需 `self.add(...)` 再 `self.wait(...)`。
  - 场景在 `construct()` 里调用 `super().__init__(...)` 传参，这是原作者的写法，保持不变。
  - 缩放镜头（`zoom_config`）跟随 `self.vectors[-1]` 的末端，调用前必须先给 `self.vectors` 赋值。
  - 每个向量都是单独的对象，向量一多就很慢，200 个向量算是上限。
- `text_coef.py`：用 fontTools 取字形轮廓，shapely 合并重叠的笔画，再按就近顺序把轮廓串成一条闭合路径，轮廓之间用直线“桥”连接，最后 FFT。json 中每个字包含 `freqs`、`coefs`、`bridges`（桥对应的时间区间，渲染时隐藏）、`contours`（用于最后填充实心字）。
- `yeshen_scene.py` / `yeshen_fx.py`：`FourierMachine` 每帧用 numpy 一次算出所有向量和圆的位置，合并成少数几个 VMobject，比 `scene.py` 快几十倍。`yeshen_fx.py` 另有 `FlamePath`（按高度上色的轨迹，由 `glow` 光晕和 `core` 轨迹两层组成）、`Sparks`（火花粒子）、星空、结尾特效。场景要支持任意字数，不要写死 `paths[0]`、`paths[1]`。

## 约定

- 系数顺序必须是 `0, 1, -1, 2, -2, …`，取前 N 个即保留低频分量。
- SVG 的 y 轴朝下，`coef.py` 默认 `conj=True` 翻转过来。
- `src/` 下是示例 SVG（`drawing.svg`、`yeshen.svg`），目前没有场景直接读取它们。
- 渲染视频、预览图、下载的字体不进仓库（见 `.gitignore`）。
- 代码注释和文档使用中文。
