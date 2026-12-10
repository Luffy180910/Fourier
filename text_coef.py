"""把汉字的字形轮廓变成傅里叶系数，供 yeshen_scene.py 渲染。

每个字的多条轮廓按就近顺序串成一条闭合路径，轮廓之间用直线"桥"连接；
桥所在的时间区间会记录下来，渲染时这些部分不显示，所以画出来只有字的轮廓。

书法字体的笔画常常互相重叠，这里先用 shapely 把所有轮廓合并成干净的外轮廓。

用法：
    python text_coef.py                                  # 默认 "烨神" + 志莽行书，输出 yeshen_brush.json
    python text_coef.py --style mashanzheng --text 你好 --out nihao.json --preview
    python text_coef.py --font /path/to/font.ttc --index 0 --out xxx.json

--style 可选的开源书法字体（SIL OFL，来自 Google Fonts，首次使用自动下载到 fonts/）：
    zhimangxing   志莽行书（默认）
    mashanzheng   马善政毛笔楷书
    longcang      龙藏体
    liujianmaocao 刘建毛草
也可以用 --font 指定任意字体，例如 Mac 自带宋体：
    --font /System/Library/Fonts/Supplemental/Songti.ttc --index 0
"""
import argparse
import json
import os
import urllib.request

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTCollection, TTFont
from svgpathtools import parse_path

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES = {
    "zhimangxing": "ZhiMangXing",
    "mashanzheng": "MaShanZheng",
    "longcang": "LongCang",
    "liujianmaocao": "LiuJianMaoCao",
}


def style_font(style):
    name = STYLES[style]
    path = os.path.join(HERE, "fonts", f"{name}-Regular.ttf")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{style}/{name}-Regular.ttf"
        print("下载字体", url)
        urllib.request.urlretrieve(url, path)
    return path


def merge_contours(contours, min_area_ratio=0.0005):
    """用 shapely 合并重叠笔画，返回干净的轮廓（外轮廓逆时针、洞顺时针）。"""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union

    polys = []
    for c in contours:
        p = Polygon(np.c_[c.real, c.imag]).buffer(0)
        if not p.is_empty:
            polys.append((c, p))
    # 面积最大的轮廓一定是外轮廓，用它的方向区分外轮廓和洞
    def signed_area(c):
        return 0.5 * np.sum(c.real * np.roll(c.imag, -1) - np.roll(c.real, -1) * c.imag)
    outer_sign = np.sign(signed_area(max(contours, key=lambda c: abs(signed_area(c)))))
    outers = [p for c, p in polys if np.sign(signed_area(c)) == outer_sign]
    holes = [p for c, p in polys if np.sign(signed_area(c)) != outer_sign]
    shape = unary_union(outers)
    if holes:
        shape = shape.difference(unary_union(holes))
    geoms = list(shape.geoms) if hasattr(shape, "geoms") else [shape]
    total = sum(g.area for g in geoms)
    out = []
    for g in geoms:
        if g.area < total * min_area_ratio:
            continue
        g = orient(g, 1.0)
        for ring in [g.exterior, *g.interiors]:
            xy = np.asarray(ring.coords)[:-1]
            out.append(xy[:, 0] + 1j * xy[:, 1])
    return out


def load_font(path, index):
    if path.lower().endswith((".ttc", ".otc")):
        return TTCollection(path).fonts[index or 0]
    return TTFont(path)


def glyph_contours(font, ch, samples_per_seg=40):
    """返回字 ch 的所有闭合轮廓，每条是一个复数数组（字体坐标，y 向上）。"""
    gs = font.getGlyphSet()
    name = font.getBestCmap()[ord(ch)]
    pen = SVGPathPen(gs)
    gs[name].draw(pen)
    path = parse_path(pen.getCommands())
    contours = []
    for sub in path.continuous_subpaths():
        pts = []
        for seg in sub:
            ts = np.linspace(0, 1, samples_per_seg, endpoint=False)
            pts.extend(seg.point(t) for t in ts)
        pts = np.array(pts, dtype=complex)
        if len(pts) > 3:
            contours.append(pts)
    return contours


def resample(poly, flags, m):
    """沿弧长把闭合折线均匀重采样成 m 个点。"""
    closed = np.append(poly, poly[0])
    seglen = np.abs(np.diff(closed))
    s = np.concatenate([[0], np.cumsum(seglen)])
    total = s[-1]
    t = np.linspace(0, total, m, endpoint=False)
    re = np.interp(t, s, closed.real)
    im = np.interp(t, s, closed.imag)
    idx = np.clip(np.searchsorted(s, t, side="right") - 1, 0, len(flags) - 1)
    return re + 1j * im, flags[idx]


def chain_contours(contours):
    """就近串联轮廓：从最上方的点开始，每次跳到离当前位置最近的未画轮廓。"""
    remaining = list(range(len(contours)))
    # 起点：最靠上、靠左的轮廓点（像写字一样从上往下）
    first = max(remaining, key=lambda i: contours[i].imag.max())
    start_k = int(np.argmax(contours[first].imag - 0.001 * contours[first].real))
    order = [(first, start_k)]
    remaining.remove(first)
    cur = contours[first][start_k]
    while remaining:
        best = None
        for i in remaining:
            d = np.abs(contours[i] - cur)
            k = int(np.argmin(d))
            if best is None or d[k] < best[0]:
                best = (d[k], i, k)
        _, i, k = best
        order.append((i, k))
        remaining.remove(i)
        cur = contours[i][k]

    pts, flags = [], []
    for j, (i, k) in enumerate(order):
        c = np.roll(contours[i], -k)
        c = np.append(c, c[0])  # 画完整个轮廓回到起点
        pts.extend(c)
        flags.extend([0] * len(c))
        # 桥：从本轮廓起点到下一条轮廓的起点（最后一条接回第一条）
        ni, nk = order[(j + 1) % len(order)]
        a, b = c[0], np.roll(contours[ni], -nk)[0]
        bridge = a + (b - a) * np.linspace(0, 1, 20, endpoint=False)[1:]
        pts.extend(bridge)
        flags.extend([1] * len(bridge))
    # flags[i] 描述 pts[i] -> pts[i+1] 这一段；轮廓最后一点到桥是桥的一部分
    flags = np.array(flags)
    for j in range(len(flags) - 1):
        if flags[j] == 0 and flags[j + 1] == 1:
            flags[j] = 1
    return np.array(pts), flags


def bridge_intervals(mask):
    """把 0/1 采样掩码转成 [t0, t1] 区间列表（t ∈ [0,1)）。"""
    m = len(mask)
    out, i = [], 0
    while i < m:
        if mask[i]:
            j = i
            while j < m and mask[j]:
                j += 1
            out.append([i / m, j / m])
            i = j
        else:
            i += 1
    return out


def fourier(z, n_vectors):
    m = len(z)
    spec = np.fft.fft(z) / m
    freqs = [0]
    for k in range(1, n_vectors):
        freqs.append(-((k + 1) // 2) if k % 2 == 0 else (k + 1) // 2)
    # 原回答的顺序：0, 1, -1, 2, -2, ...
    coefs = [spec[f % m] for f in freqs]
    return freqs, coefs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="烨神")
    ap.add_argument("--style", default="zhimangxing", choices=list(STYLES))
    ap.add_argument("--font", default=None, help="指定字体文件（会覆盖 --style）")
    ap.add_argument("--index", type=int, default=None, help=".ttc 字体集里的序号")
    ap.add_argument("--out", default="yeshen_brush.json")
    ap.add_argument("--n_vectors", type=int, default=1200)
    ap.add_argument("--samples", type=int, default=32768)
    ap.add_argument("--height", type=float, default=4.2, help="每个字在 manim 画面里的高度")
    ap.add_argument("--gap", type=float, default=0.3, help="字间距（manim 单位）")
    ap.add_argument("--no_merge", action="store_true", help="不合并重叠笔画")
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    if args.font is None:
        args.font = style_font(args.style)
    font = load_font(args.font, args.index)
    em = font["head"].unitsPerEm
    scale = args.height / em
    n = len(args.text)
    width = args.height  # 汉字基本是方块字
    centers = [(i - (n - 1) / 2) * (width + args.gap) for i in range(n)]

    result = {"text": args.text, "font": os.path.basename(args.font), "chars": []}
    for ch, cx in zip(args.text, centers):
        contours = glyph_contours(font, ch)
        if not args.no_merge:
            contours = merge_contours(contours)
        # 把字形包围盒的中心移到 (cx, 0)
        allp = np.concatenate(contours)
        mid = complex((allp.real.min() + allp.real.max()) / 2, (allp.imag.min() + allp.imag.max()) / 2)
        contours = [(c - mid) * scale + cx for c in contours]
        pts, flags = chain_contours(contours)
        z, mask = resample(pts, flags, args.samples)
        freqs, coefs = fourier(z, args.n_vectors)
        result["chars"].append({
            "char": ch,
            "freqs": freqs,
            "coefs": [[c.real, c.imag] for c in coefs],
            "bridges": bridge_intervals(mask),
            # 原始轮廓（降采样），用于最后填充实心字
            "contours": [[[p.real, p.imag] for p in c[::4]] for c in contours],
        })
        print(f"{ch}: {len(contours)} 条轮廓, {len(result['chars'][-1]['bridges'])} 段桥")

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f)
    print("已保存", args.out)

    if args.preview:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 5))
        t = np.linspace(0, 1, 20000, endpoint=False)
        for c in result["chars"]:
            fr = np.array(c["freqs"])
            co = np.array([complex(*x) for x in c["coefs"]])
            z = (co[None, :] * np.exp(2j * np.pi * t[:, None] * fr[None, :])).sum(1)
            hide = np.zeros_like(t, dtype=bool)
            for a, b in c["bridges"]:
                hide |= (t >= a) & (t < b)
            z = z.copy()
            z[hide] = np.nan
            ax.plot(z.real, z.imag, "k-", lw=0.8)
        ax.set_aspect("equal")
        ax.axis("off")
        out = os.path.splitext(args.out)[0] + "_preview.png"
        fig.savefig(out, dpi=150, bbox_inches="tight")
        print("预览图", out)


if __name__ == "__main__":
    main()
