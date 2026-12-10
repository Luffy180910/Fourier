# Fourier

用傅里叶级数（旋转向量 / 本轮）绘制任意 SVG 路径的动画，基于 [Manim Community](https://www.manim.community/)。

流程：SVG 路径 → 采样并计算复傅里叶系数 → 保存为文本 → 在 Manim 场景中用一串首尾相接的旋转向量把路径画出来。

## 目录结构

```
.
├── core.py      # FourierCirclesSceneWithCamera：旋转向量、圆、轨迹与缩放镜头的通用场景基类
├── compute.py   # 从 SVG 计算傅里叶系数（svg_to_coef）、预览（plot_coef）、保存（save_coef）
├── scene.py     # 具体场景 Normal：读取系数文件并渲染动画
└── src/         # 示例 SVG 及对应的系数文件
    ├── drawing.svg / drawing.txt
    ├── music.svg   / music.txt
    └── yeshen.svg  / yeshen.txt
```

## 环境依赖

- Python 3.9+
- [manim](https://docs.manim.community/)（社区版，需要 ffmpeg、cairo 等系统依赖，见官方安装文档）
- numpy >= 2.0（`compute.py` 使用了 `np.trapezoid`）
- svgpathtools
- matplotlib（仅用于 `plot_coef` 预览）

```bash
python -m venv venv
```

```bash
source venv/bin/activate
```

```bash
pip install manim "numpy>=2.0" svgpathtools matplotlib
```

## 使用方法

### 1. 准备 SVG

用 Inkscape 等工具画一条**单一连续路径**，保存到 `src/` 下。`svg_to_coef` 的 `npath` 参数选择文件中的第几条路径（默认第 0 条）。

### 2. 计算傅里叶系数

修改 `compute.py` 末尾 `__main__` 中的输入输出路径后运行：

```bash
python compute.py
```

主要参数（`svg_to_coef`）：

| 参数 | 含义 |
| --- | --- |
| `nvec` | 计算的频率数量（向量个数），频率按绝对值排序：0, 1, -1, 2, -2, … |
| `npoint` | 沿路径等弧长采样的点数 |
| `npath` | 使用 SVG 中的第几条路径 |
| `conj` | 是否取共轭（SVG 的 y 轴向下，取共轭可上下翻转为正常方向） |
| `reverse` | 是否反向遍历路径 |

输出文件每行一个频率：`<频率> <复数系数>`，例如 `1 (-1.39-32.16j)`。

### 3. 渲染动画

在 `scene.py` 中设置系数文件路径、向量数量和缩放比例，然后：

```bash
manim -pql scene.py Normal
```

`-pql` 为低画质快速预览，正式输出可改用 `-pqh`（1080p）或 `-pqk`（4K）。输出视频在 `media/` 目录。

`scene.py` 中常调的参数：

- `n_vectors`：使用的向量数量，越多越贴合原图，渲染越慢
- `slow_factor`：绘制速度，越小越慢（总时长约为 `1 / slow_factor` 秒）
- `coefs /= 110`：把 SVG 坐标缩放到 Manim 画面尺寸，需按图形大小调整
- `coefs[0]`：0 频系数即图形中心位置，用于平移图形到画面合适位置

### 缩放镜头（可选）

`core.py` 提供了跟随最后一个向量末端的缩放镜头：在场景中赋值 `self.vectors` 后调用 `self.zoom_config()` 开启；`self.scale_zoom_camera_to_full_screen_config()` 可将小窗放大至全屏。
