# 用傅里叶级数画音符（manim 0.17.3）

代码来自知乎 金翰文 的回答：https://www.zhihu.com/question/363153183/answer/3056451037

## 安装（macOS）

```bash
bash setup.sh   # 在仓库根目录运行
```

脚本会：用 Homebrew 装 cairo / pango / pkg-config / ffmpeg（Mac 上 pycairo 和 manimpango 没有预编译包，需要从源码编译），
创建 Python 3.11 虚拟环境 `.venv`，然后安装 `requirements.txt` 里的依赖。

原回答里提到的 TeX Live / MiKTeX 只有在场景里用到 `Tex` / `MathTex` 时才需要，这几个场景都用不到。
以后要用的话：`brew install --cask mactex-no-gui`。

## 使用

```bash
source .venv/bin/activate
python coef.py music.svg music.txt --preview   # 从 SVG 计算系数（music.txt 已附带，可跳过）
manim -pql scene.py Normal                     # 低画质预览
manim -pqh scene.py NeedZoom                   # 高画质 + 放大镜头
manim -pqh scene.py ZoomToFullScreen
```

换成自己的图形：准备一个只含一条闭合路径的 SVG（`src/` 下有两个示例：`drawing.svg`、`yeshen.svg`），`python coef.py my.svg my.txt`，
再把 scene.py 里的 `music.txt` 改成 `my.txt`，并调整 `coefs/=110`（缩放）和 `coefs[0]`（中心位置）。

## 用傅里叶级数写字：烨神

```bash
source .venv/bin/activate
manim -pqh --disable_caching yeshen_scene.py YeShen   # yeshen.json 已附带，直接渲染（约 1–2 分钟）
```

### 炫酷版（书法字体 + 特效）

```bash
manim -pqh --disable_caching yeshen_fx.py YeShenFX    # yeshen_brush.json 已附带
```

志莽行书字形；火焰渐变 + 光晕的轨迹；霓虹圆环；笔尖火花粒子；闪烁星空；镜头缓慢拉远；
结尾白光爆闪、冲击波、火花迸射、镜头震动，火焰渐变实心字带呼吸光，最后出署名。
1080p60 大约需要 10 分钟，先用 `-pql` 低画质预览（约 1.5 分钟）。

### 换字 / 换字体

```bash
python text_coef.py --text 你好 --out nihao.json --preview                 # 志莽行书
python text_coef.py --style mashanzheng --text 你好 --out nihao.json       # 马善政毛笔楷书
python text_coef.py --font /System/Library/Fonts/Supplemental/Songti.ttc --index 0 --out nihao.json
```

附带的 `yeshen.json` 是用思源宋体粗体（Noto Serif CJK Bold）生成的，重新生成：
`python text_coef.py --font /path/to/NotoSerifCJK-Bold.ttc --index 0 --out yeshen.json`（`.ttc` 内序号按实际字体集调整）。

`--style` 可选 zhimangxing（志莽行书）、mashanzheng（马善政楷书）、longcang（龙藏体）、liujianmaocao（刘建毛草），
都是 Google Fonts 上的开源书法字体，首次使用自动下载到 `fonts/`。
生成后把场景文件里的 `COEF_FILE` 改成新的 json；颜色、向量数、时长都在场景文件顶部的常量里。
署名文字在 `yeshen_fx.py` 末尾的 `Text("Y E  ·  S H E N")`。

## 文件

| 文件 | 说明 |
|---|---|
| `music.svg` | 原回答中的音符 SVG |
| `coef.py` | `svg_to_coef` / `plot_coef` / `save_coef`，命令行入口生成系数 |
| `music.txt` | 已算好的 2000 个系数 |
| `scene.py` | `FourierCirclesSceneWithCamera` 及 `Normal` / `NeedZoom` / `ZoomToFullScreen` 三个场景 |
| `text_coef.py` | 汉字字形 → 傅里叶系数（轮廓之间的连接线会被标记，渲染时隐藏） |
| `yeshen.json` | "烨神" 两个字已算好的系数 |
| `yeshen_scene.py` | 画字场景 `YeShen`（numpy 批量更新向量，比 scene.py 的写法快几十倍） |
| `yeshen_brush.json` | "烨神" 志莽行书版系数 |
| `yeshen_fx.py` | 炫酷版场景 `YeShenFX` |
| `src/` | 示例 SVG（`drawing.svg`、`yeshen.svg`），可用 `coef.py` 生成系数 |
| `fonts/` | 书法字体（首次运行 text_coef.py 时自动下载）及 SIL OFL 许可证 |
| `requirements.txt` | Python 依赖（固定 manim 0.17.3、numpy<2、setuptools<70） |
| `setup.sh` | 一键安装脚本 |

渲染出的视频在 `media/`，不提交到仓库（`.gitignore` 已忽略 `*.mp4`）；成品请上传到 GitHub Release。
