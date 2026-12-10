#!/usr/bin/env bash
# 在 macOS 上为本项目创建虚拟环境 .venv 并安装 manim 0.17.3 等依赖。
# 用法：cd 到本文件夹后运行  bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"

PY_VERSION=3.11   # manim 0.17.3 支持 Python 3.8–3.11

echo "==> 检查 Xcode 命令行工具（编译 pycairo / manimpango 需要）"
if ! xcode-select -p >/dev/null 2>&1; then
  echo "未安装 Xcode 命令行工具，正在弹出安装窗口。装完后请重新运行 bash setup.sh"
  xcode-select --install || true
  exit 1
fi

echo "==> 检查 Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "未找到 Homebrew，请先安装：https://brew.sh 然后重新运行本脚本"
  exit 1
fi

echo "==> 安装系统依赖：cairo pango pkg-config ffmpeg"
for pkg in cairo pango pkg-config ffmpeg; do
  brew list --formula "$pkg" >/dev/null 2>&1 || brew install "$pkg"
done

echo "==> 创建虚拟环境 .venv（Python $PY_VERSION）"
if command -v uv >/dev/null 2>&1; then
  uv venv --python "$PY_VERSION" .venv
  PIP=(uv pip install --python .venv/bin/python)
else
  if ! command -v "python$PY_VERSION" >/dev/null 2>&1; then
    brew install "python@$PY_VERSION"
  fi
  "python$PY_VERSION" -m venv .venv
  .venv/bin/python -m pip install --upgrade pip
  PIP=(.venv/bin/python -m pip install)
fi

echo "==> 安装 Python 依赖"
"${PIP[@]}" -r requirements.txt

echo "==> 验证"
.venv/bin/python -c "import manim, svgpathtools, matplotlib, numpy; print('manim', manim.__version__, '| numpy', numpy.__version__)"

if [ ! -f music.txt ]; then
  echo "==> 生成傅里叶系数 music.txt"
  .venv/bin/python coef.py music.svg music.txt
fi

cat <<'EOF'

完成！接下来：
  source .venv/bin/activate
  manim -pql scene.py Normal        # 低画质快速预览（约 1 分钟）
  manim -pqh scene.py Normal        # 高画质
  manim -pqh scene.py NeedZoom
  manim -pqh scene.py ZoomToFullScreen
EOF
