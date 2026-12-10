"""用傅里叶级数（旋转向量）画出 "烨神" 两个字。

先运行 `python text_coef.py` 生成 yeshen.json（文件夹里已附带），然后：
    manim -pql --disable_caching yeshen_scene.py YeShen     # 低画质预览
    manim -pqh --disable_caching yeshen_scene.py YeShen     # 1080p60

原理和 scene.py 里的 FourierCirclesSceneWithCamera 相同：第 k 个向量长度 |c_k|，
初始角 arg(c_k)，以频率 f_k 旋转，首尾相接。区别是这里每帧用 numpy 一次性算出
所有向量/圆的位置，并把它们各合并成一个 VMobject，几百个向量也能很快渲染。
"""
import json

from manim import *

COEF_FILE = "yeshen.json"
PATH_COLOR = "#F2C14E"     # 轨迹和最后填充的颜色
VECTOR_COLOR = WHITE
CIRCLE_COLOR = BLUE_D
N_VECTORS = 600            # 每个字参与求和的向量数（决定轮廓精度）
N_SHOWN = 150              # 画出来的向量/圆的数量（其余太小，看不见，直接算进笔尖位置）
DRAW_SECONDS = 16          # 画完一个字用的秒数
PATH_STEP = 1 / 6000       # 轨迹采样步长

# 单位圆的贝塞尔控制点模板，用来批量生成圆
_UNIT_CIRCLE = Circle(radius=1, num_components=9).points.copy()


def line_quads(starts, ends):
    """把一组线段转成 VMobject 需要的三次贝塞尔点（每段 4 个点）。"""
    a, b = starts[:, None, :], ends[:, None, :]
    w = np.array([0, 1 / 3, 2 / 3, 1])[None, :, None]
    return (a + (b - a) * w).reshape(-1, 3)


def c2p(z):
    """复数数组 -> manim 三维点数组。"""
    return np.stack([z.real, z.imag, np.zeros_like(z.real)], axis=1)


class FourierMachine(VGroup):
    """一组首尾相接的旋转向量 + 圆，随 clock 转动。"""

    def __init__(self, freqs, coefs, clock, **kwargs):
        super().__init__(**kwargs)
        self.freqs, self.coefs, self.clock = freqs, coefs, clock
        self.shafts = VMobject(stroke_color=VECTOR_COLOR, stroke_width=1.6)
        self.tips = VMobject(fill_color=VECTOR_COLOR, fill_opacity=1, stroke_width=0)
        self.circles = VMobject(stroke_color=CIRCLE_COLOR, stroke_width=1, stroke_opacity=0.5)
        self.tail = VMobject(stroke_color=VECTOR_COLOR, stroke_width=1.2)
        self.add(self.circles, self.shafts, self.tips, self.tail)
        self.add_updater(lambda m: m.refresh())
        self.refresh()

    def refresh(self):
        t = self.clock.get_value()
        terms = self.coefs * np.exp(TAU * 1j * self.freqs * t)
        pos = np.concatenate([[0], np.cumsum(terms)])   # pos[k] = 第 k 个向量的起点
        # 第 0 个向量（常数项，从原点指向字的中心）隐藏，从第 1 个开始画
        k = np.arange(1, min(N_SHOWN, len(terms)))
        start, end = pos[k], pos[k + 1]
        radius = np.abs(terms[k])

        self.shafts.set_points(line_quads(c2p(start), c2p(end)))

        d = end - start
        length = np.maximum(np.abs(d), 1e-9)
        unit = d / length
        tip_len = np.minimum(0.12, 0.25 * length)
        base = end - unit * tip_len
        perp = unit * 1j * tip_len * 0.45
        p1, p2, p3 = c2p(end), c2p(base + perp), c2p(base - perp)
        self.tips.set_points(np.concatenate([
            line_quads(p1, p2), line_quads(p2, p3), line_quads(p3, p1)
        ]).reshape(3, -1, 4, 3).transpose(1, 0, 2, 3).reshape(-1, 3))

        big = radius > 0.004
        circ = _UNIT_CIRCLE[None, :, :] * radius[big, None, None] + c2p(start[big])[:, None, :]
        self.circles.set_points(circ.reshape(-1, 3))

        # 剩下的小向量合成一段细线，从最后一个可见向量末端连到真正的笔尖
        self.tail.set_points(line_quads(c2p(pos[k[-1] + 1:k[-1] + 2]), c2p(pos[-1:])))
        return self


class YeShen(Scene):
    def drawn_path(self, freqs, coefs, bridges, clock):
        """轨迹：按时间逐渐画出，"桥"（轮廓之间的连接线）不显示。"""

        def curve(t):
            return complex_to_R3(coefs.dot(np.exp(TAU * 1j * freqs * t)))

        visible, cur = [], 0.0
        for a, b in sorted(bridges):
            if a > cur:
                visible.append((cur, a))
            cur = max(cur, b)
        if cur < 1:
            visible.append((cur, 1.0))

        pieces = VGroup()
        for a, b in visible:
            step = min(PATH_STEP, (b - a) / 4)
            full = ParametricFunction(curve, t_range=[a, b, step], use_smoothing=False)
            full.set_stroke(PATH_COLOR, 3)
            piece = full.copy()
            piece.full, piece.a, piece.b = full, a, b

            def update(p):
                alpha = clock.get_value()
                frac = float(np.clip((alpha - p.a) / (p.b - p.a), 0, 1))
                p.pointwise_become_partial(p.full, 0, frac)
                p.set_stroke(opacity=1 if frac > 0 else 0)

            piece.add_updater(update)
            update(piece)
            pieces.add(piece)
        return pieces

    @staticmethod
    def filled_glyph(contours):
        shape = VMobject()
        for c in contours:
            pts = [np.array([x, y, 0.0]) for x, y in c]
            shape.start_new_path(pts[0])
            shape.add_points_as_corners(pts[1:] + [pts[0]])
        return shape.set_fill(PATH_COLOR, opacity=1).set_stroke(width=0)

    def construct(self):
        with open(COEF_FILE, encoding="utf-8") as f:
            data = json.load(f)

        clock = ValueTracker(0.0)
        speed = ValueTracker(1 / DRAW_SECONDS)
        clock.add_updater(lambda m, dt: m.increment_value(dt * speed.get_value()))
        self.add(clock)

        machines, paths, fills = VGroup(), VGroup(), VGroup()
        for ch in data["chars"]:
            freqs = np.array(ch["freqs"][:N_VECTORS])
            coefs = np.array([complex(*c) for c in ch["coefs"][:N_VECTORS]])
            machines.add(FourierMachine(freqs, coefs, clock))
            paths.add(self.drawn_path(freqs, coefs, ch["bridges"], clock))
            fills.add(self.filled_glyph(ch["contours"]))

        self.add(paths, machines)
        self.wait(DRAW_SECONDS + 0.1)

        # 停止转动 -> 收起圆环 -> 填充成实心字
        speed.set_value(0)
        clock.clear_updaters()
        clock.set_value(1.0)
        machines.clear_updaters()
        paths.update()
        paths.clear_updaters()
        self.play(FadeOut(machines), run_time=1)
        self.play(FadeIn(fills), run_time=1.5)
        self.wait(2.5)
