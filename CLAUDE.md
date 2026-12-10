# CLAUDE.md

本文件为 Claude Code 在此仓库中工作时提供指引。

## 项目概述

用傅里叶级数旋转向量（epicycles）绘制 SVG 路径的 Manim（社区版）动画项目。纯脚本，无包结构、无测试、无依赖清单文件。

## 常用命令

```bash
# 从 SVG 计算系数（输入/输出路径写死在 compute.py 的 __main__ 中）
python compute.py

# 渲染场景（低画质预览；-pqh 为 1080p）
manim -pql scene.py Normal
```

依赖：manim、numpy>=2.0（用到 `np.trapezoid`）、svgpathtools、matplotlib。

## 架构

- `compute.py`：`svg_to_coef` 用 svgpathtools 读取 SVG 路径，按等弧长采样 `npoint` 个点，对频率 `0, 1, -1, 2, -2, …`（按绝对值排序）做数值积分得到复系数；`save_coef` 按 `<freq> <complex>` 每行写入 `src/*.txt`。
- `core.py`：`FourierCirclesSceneWithCamera(ZoomedScene)` 基类，改编自 3b1b 的 `FourierCirclesScene`。
  - 时间由 `self.vector_clock`（ValueTracker + updater，速率 `slow_factor_tracker`）驱动；所有向量、圆、轨迹都靠 updater 随时钟更新，因此场景只需 `self.add(...)` 后 `self.wait(...)`。
  - `get_rotating_vectors` 首尾相接地构造向量；最后一个向量使用 `update_last_vector`（预留给缩放镜头跟随）。
  - `get_drawn_path` 预先生成完整参数曲线，拆成子曲线后按时间逐段显示（`fade` 控制拖尾渐隐）。
  - `zoom_config` / `scale_zoom_camera_to_full_screen_config`：跟随 `self.vectors[-1]` 末端的缩放镜头，使用前必须先赋值 `self.vectors`。
- `scene.py`：`Normal` 场景读取 `src/*.txt`，截取前 `n_vectors` 个系数，`coefs /= 110` 缩放、覆盖 `coefs[0]` 调整中心位置后渲染。

## 约定与注意事项

- 系数文件顺序必须与 `get_freqs()` 一致（按 |频率| 排序），截断前 N 个即保留最低频分量。
- `compute.py` 默认 `conj=True`，因为 SVG 的 y 轴朝下。
- `scene.py` 在 `construct()` 中调用 `super().__init__(...)` 来传参，这是现有写法（会重新初始化场景）；修改时注意不要破坏这个行为，或者统一改为在构造时传参。
- `core.py` 的 `update_vector` 对系数取 `np.log(coef)`，系数为 0 时会产生警告。
- 最近一次提交信息为 “unknown version, cannot use”，当前代码可能无法直接运行，改动前先验证。
- 代码注释和文档使用中文。
- `media/`、`venv/`、`__pycache__/` 已在 `.gitignore` 中忽略。
