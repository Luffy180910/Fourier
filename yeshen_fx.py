"""烨神 · 炫酷版：书法字体 + 火焰轨迹 + 发光 + 火花粒子 + 星空 + 结尾光爆。

先运行 `python text_coef.py`（默认志莽行书）生成 yeshen_brush.json（文件夹里已附带），然后：
    manim -pql --disable_caching yeshen_fx.py YeShenFX    # 低画质预览
    manim -pqh --disable_caching yeshen_fx.py YeShenFX    # 1080p60
"""
import json

from manim import *

COEF_FILE = "yeshen_brush.json"
N_VECTORS = 1200          # 每个字参与求和的向量数
N_SHOWN = 160             # 画出来的向量 / 圆数量
DRAW_SECONDS = 18         # 画字时长
SEED = 7

BG = "#05060F"
# 火焰色：从下到上 深红 -> 橙红 -> 橙 -> 金 -> 淡金
FLAME = ["#9E0A1E", "#E0301E", "#FF7B1C", "#FFC845", "#FFF1C1"]
GLOW = "#FF7A1A"
NEON = "#4CC9F0"
NEON_DIM = "#3A6EA5"

_UNIT_CIRCLE = Circle(radius=1, num_components=9).points.copy()
_UNIT_DIAMOND = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]], dtype=float)


def line_quads(starts, ends):
    a, b = starts[:, None, :], ends[:, None, :]
    w = np.array([0, 1 / 3, 2 / 3, 1])[None, :, None]
    return (a + (b - a) * w).reshape(-1, 3)


def polys_quads(polys):
    """polys: (n, k, 3) 的多边形顶点 -> 所有边的贝塞尔点（每个多边形是一条闭合子路径）。"""
    a = polys
    b = np.roll(polys, -1, axis=1)
    w = np.array([0, 1 / 3, 2 / 3, 1])[None, None, :, None]
    return (a[:, :, None, :] + (b - a)[:, :, None, :] * w).reshape(-1, 3)


def c2p(z):
    z = np.atleast_1d(z)
    return np.stack([z.real, z.imag, np.zeros_like(z.real)], axis=1)


def flame_color(u):
    u = float(np.clip(u, 0, 1))
    seg = u * (len(FLAME) - 1)
    i = min(int(seg), len(FLAME) - 2)
    return interpolate_color(FLAME[i], FLAME[i + 1], seg - i)


# --------------------------------------------------------------------------------------
class FourierMachine(VGroup):
    """首尾相接的旋转向量 + 圆（霓虹风格），并暴露笔尖位置 self.tip。"""

    def __init__(self, freqs, coefs, clock, **kwargs):
        super().__init__(**kwargs)
        self.freqs, self.coefs, self.clock = freqs, coefs, clock
        self.big_circles = VMobject(stroke_color=NEON, stroke_width=1.6, stroke_opacity=0.55)
        self.small_circles = VMobject(stroke_color=NEON_DIM, stroke_width=1, stroke_opacity=0.35)
        self.shaft_glow = VMobject(stroke_color=NEON, stroke_width=6, stroke_opacity=0.12)
        self.shafts = VMobject(stroke_color=WHITE, stroke_width=1.6, stroke_opacity=0.9)
        self.tips = VMobject(fill_color=WHITE, fill_opacity=0.95, stroke_width=0)
        self.tail = VMobject(stroke_color=WHITE, stroke_width=1.2, stroke_opacity=0.8)
        self.add(self.small_circles, self.big_circles, self.shaft_glow, self.shafts, self.tips, self.tail)
        self.add_updater(lambda m: m.refresh())
        self.refresh()

    def position(self, t):
        return np.sum(self.coefs * np.exp(TAU * 1j * self.freqs * t))

    def refresh(self):
        t = self.clock.get_value()
        terms = self.coefs * np.exp(TAU * 1j * self.freqs * t)
        pos = np.concatenate([[0], np.cumsum(terms)])
        self.tip = pos[-1]
        k = np.arange(1, min(N_SHOWN, len(terms)))
        start, end = pos[k], pos[k + 1]
        radius = np.abs(terms[k])

        shafts = line_quads(c2p(start), c2p(end))
        self.shafts.set_points(shafts)
        self.shaft_glow.set_points(shafts[: 4 * 12])

        d = end - start
        length = np.maximum(np.abs(d), 1e-9)
        unit = d / length
        tl = np.minimum(0.12, 0.28 * length)
        base = end - unit * tl
        perp = unit * 1j * tl * 0.45
        tri = np.stack([c2p(end), c2p(base + perp), c2p(base - perp)], axis=1)
        self.tips.set_points(polys_quads(tri))

        circ = _UNIT_CIRCLE[None] * radius[:, None, None] + c2p(start)[:, None, :]
        nbig = 14
        self.big_circles.set_points(circ[:nbig].reshape(-1, 3))
        small = circ[nbig:][radius[nbig:] > 0.004]
        if len(small):
            self.small_circles.set_points(small.reshape(-1, 3))
        else:
            self.small_circles.clear_points()
        self.tail.set_points(line_quads(c2p(pos[k[-1] + 1]), c2p(pos[-1])))
        return self


# --------------------------------------------------------------------------------------
class Sparks(VGroup):
    """简单的粒子系统：火花从笔尖喷出，受浮力上升、阻力减速，按年龄由白变红并消失。"""

    BUCKETS = [  # (年龄上限比例, 颜色, 不透明度)
        (0.15, "#FFFFFF", 1.0),
        (0.35, "#FFE08A", 0.95),
        (0.6, "#FF9F1C", 0.75),
        (0.8, "#F04A1A", 0.5),
        (1.0, "#9E0A1E", 0.3),
    ]

    def __init__(self, rng, **kwargs):
        super().__init__(**kwargs)
        self.rng = rng
        self.p = np.zeros((0, 2))
        self.v = np.zeros((0, 2))
        self.age = np.zeros(0)
        self.life = np.zeros(0)
        self.size = np.zeros(0)
        self.layers = [VMobject(fill_color=c, fill_opacity=o, stroke_width=0) for _, c, o in self.BUCKETS]
        self.add(*self.layers)
        self.emitters = []          # 可调用对象，返回当前发射点（复数）
        self.rate = 0.0             # 每个发射点每秒发射的粒子数
        self._carry = 0.0
        self.add_updater(lambda m, dt: m.step(dt))

    def emit(self, origin, n, speed=(0.3, 1.4), life=(0.5, 1.2), size=(0.012, 0.03), direction=None, spread=TAU):
        if n <= 0:
            return
        r = self.rng
        if direction is None:
            ang = r.uniform(0, TAU, n)
        else:
            ang = np.angle(direction) + r.uniform(-spread / 2, spread / 2, n)
        sp = r.uniform(*speed, n)
        origin = np.broadcast_to(np.atleast_1d(origin), (n,))
        self.p = np.vstack([self.p, np.c_[origin.real, origin.imag]])
        self.v = np.vstack([self.v, np.c_[np.cos(ang) * sp, np.sin(ang) * sp]])
        self.age = np.concatenate([self.age, np.zeros(n)])
        self.life = np.concatenate([self.life, r.uniform(*life, n)])
        self.size = np.concatenate([self.size, r.uniform(*size, n)])

    def step(self, dt):
        if dt > 0:
            self._carry += self.rate * dt
            n = int(self._carry)
            self._carry -= n
            for e in self.emitters:
                self.emit(e(), n)
            self.age += dt
            alive = self.age < self.life
            self.p, self.v, self.age = self.p[alive], self.v[alive], self.age[alive]
            self.life, self.size = self.life[alive], self.size[alive]
            self.v *= np.exp(-1.6 * dt)          # 阻力
            self.v[:, 1] += 0.9 * dt             # 浮力（火焰往上飘）
            self.p += self.v * dt
        frac = self.age / np.maximum(self.life, 1e-9)
        lo = 0.0
        for layer, (hi, _, _) in zip(self.layers, self.BUCKETS):
            sel = (frac >= lo) & (frac < hi)
            lo = hi
            if not sel.any():
                layer.clear_points()
                continue
            s = (self.size[sel] * (1.15 - frac[sel]))[:, None, None]
            ctr = np.c_[self.p[sel], np.zeros(sel.sum())][:, None, :]
            layer.set_points(polys_quads(_UNIT_DIAMOND[None] * s + ctr))
        return self


# --------------------------------------------------------------------------------------
class FlamePath(VGroup):
    """火焰渐变轨迹（按高度分 N_COLORS 种颜色）+ 两层宽笔触光晕，随 clock 逐渐画出，桥接段不显示。

    轨迹被切成很多小段，每段按所在高度归入一个颜色桶；同一颜色的所有小段合并成一个
    VMobject，所以每帧只需要更新几十个对象。
    """

    N_COLORS = 24

    def __init__(self, machine, bridges, clock, y_range, chunks_per_unit=450, step=1 / 14000, **kwargs):
        super().__init__(**kwargs)
        self.clock = clock
        visible, cur = [], 0.0
        for a, b in sorted(bridges):
            if a > cur:
                visible.append((cur, a))
            cur = max(cur, b)
        if cur < 1:
            visible.append((cur, 1.0))

        y0, y1 = y_range
        self.chunks = []   # (t_start, t_end, 颜色桶, 贝塞尔点)
        for a, b in visible:
            ts = np.linspace(a, b, max(4, int((b - a) / step)) + 1)
            z = np.concatenate([
                (machine.coefs[None, :] * np.exp(TAU * 1j * machine.freqs[None, :] * tt[:, None])).sum(1)
                for tt in np.array_split(ts, max(1, len(ts) // 1500))
            ])
            n = max(1, int(np.ceil((b - a) * chunks_per_unit)))
            idx = np.unique(np.linspace(0, len(ts) - 1, n + 1).astype(int))
            for i0, i1 in zip(idx[:-1], idx[1:]):
                seg = z[i0:i1 + 1]
                u = np.clip((seg.imag.mean() - y0) / (y1 - y0), 0, 1)
                bucket = int(round(u * (self.N_COLORS - 1)))
                self.chunks.append((ts[i0], ts[i1], bucket, line_quads(c2p(seg[:-1]), c2p(seg[1:]))))
        self.chunks.sort(key=lambda c: c[0])

        self.glow = VGroup(
            VMobject(stroke_color=GLOW, stroke_width=16, stroke_opacity=0.06),
            VMobject(stroke_color=GLOW, stroke_width=8, stroke_opacity=0.14),
        )
        self.core = VGroup(*[
            VMobject(stroke_color=flame_color(i / (self.N_COLORS - 1)), stroke_width=3.2)
            for i in range(self.N_COLORS)
        ])
        self.add(self.glow, self.core)
        self.done = 0
        self.cache = [np.zeros((0, 3)) for _ in range(self.N_COLORS)]
        self.cache_all = np.zeros((0, 3))
        self.add_updater(lambda m: m.refresh())
        self.refresh()

    def refresh(self):
        alpha = self.clock.get_value()
        changed = set()
        while self.done < len(self.chunks) and self.chunks[self.done][1] <= alpha:
            _, _, bk, q = self.chunks[self.done]
            self.cache[bk] = np.concatenate([self.cache[bk], q])
            self.cache_all = np.concatenate([self.cache_all, q])
            changed.add(bk)
            self.done += 1
        partial = None
        if self.done < len(self.chunks) and self.chunks[self.done][0] < alpha:
            a, b, bk, q = self.chunks[self.done]
            k = max(1, int((alpha - a) / (b - a) * (len(q) // 4)))
            partial = (bk, q[:4 * k])
            changed.add(bk)
        for i in changed | getattr(self, "_last_partial", set()):
            pts = self.cache[i]
            if partial and partial[0] == i:
                pts = np.concatenate([pts, partial[1]])
            if len(pts):
                self.core[i].set_points(pts)
            else:
                self.core[i].clear_points()
        self._last_partial = {partial[0]} if partial else set()
        allp = self.cache_all if not partial else np.concatenate([self.cache_all, partial[1]])
        for g in self.glow:
            if len(allp):
                g.set_points(allp)
            else:
                g.clear_points()
        return self

# --------------------------------------------------------------------------------------
class YeShenFX(MovingCameraScene):
    def flame_path(self, machine, bridges, clock, y_range):
        return FlamePath(machine, bridges, clock, y_range)

    @staticmethod
    def glyph(contours):
        shape = VMobject()
        for c in contours:
            pts = [np.array([x, y, 0.0]) for x, y in c]
            shape.start_new_path(pts[0])
            shape.add_points_as_corners(pts[1:] + [pts[0]])
        return shape

    def starfield(self, rng, n=320):
        groups = VGroup()
        w, h = config.frame_width * 1.4, config.frame_height * 1.4
        for g in range(4):
            m = n // 4
            xy = np.c_[rng.uniform(-w / 2, w / 2, m), rng.uniform(-h / 2, h / 2, m), np.zeros(m)]
            s = rng.uniform(0.006, 0.022, m)[:, None, None]
            dots = VMobject(fill_color=rng.choice(["#FFFFFF", "#CFE8FF", "#FFE9C7"]), fill_opacity=0.6, stroke_width=0)
            dots.set_points(polys_quads(_UNIT_DIAMOND[None] * s + xy[:, None, :]))
            phase, speed = rng.uniform(0, TAU), rng.uniform(0.8, 2.0)
            dots.tt = 0.0

            def twinkle(d, dt, phase=phase, speed=speed):
                d.tt += dt
                d.set_fill(opacity=0.25 + 0.45 * (0.5 + 0.5 * np.sin(phase + speed * d.tt)))
            dots.add_updater(twinkle)
            groups.add(dots)
        return groups

    def construct(self):
        self.camera.background_color = BG
        rng = np.random.default_rng(SEED)
        with open(COEF_FILE, encoding="utf-8") as f:
            data = json.load(f)

        clock = ValueTracker(0.0)
        speed = ValueTracker(0.0)
        clock.add_updater(lambda m, dt: m.increment_value(dt * speed.get_value()))
        self.add(clock)

        all_y = np.concatenate([np.array(p)[:, 1] for c in data["chars"] for p in c["contours"]])
        y_range = (all_y.min(), all_y.max())

        machines, paths, glyphs = VGroup(), VGroup(), VGroup()
        for ch in data["chars"]:
            freqs = np.array(ch["freqs"][:N_VECTORS])
            coefs = np.array([complex(*c) for c in ch["coefs"][:N_VECTORS]])
            m = FourierMachine(freqs, coefs, clock)
            machines.add(m)
            paths.add(self.flame_path(m, ch["bridges"], clock, y_range))
            glyphs.add(self.glyph(ch["contours"]))

        # 笔尖光点
        def pen_glow(m):
            g = VGroup(*[Dot(radius=r, color=c).set_opacity(o) for r, c, o in
                         [(0.16, GLOW, 0.12), (0.09, "#FFD27A", 0.3), (0.04, WHITE, 1)]])
            g.add_updater(lambda g: g.move_to(complex_to_R3(m.tip)))
            g.update()
            return g
        pens = VGroup(*[pen_glow(m) for m in machines])

        sparks = Sparks(rng)
        sparks.emitters = [lambda m=m: m.tip for m in machines]
        stars = self.starfield(rng)

        frame = self.camera.frame
        frame.save_state()
        frame.scale(0.78)

        # ---------------- 开场 ----------------
        self.add(paths, sparks)
        self.play(
            FadeIn(stars, run_time=1.2),
            FadeIn(machines, scale=0.6, run_time=1.5),
            FadeIn(pens, run_time=1.5),
        )

        # ---------------- 画字 ----------------
        speed.set_value(1 / DRAW_SECONDS)
        sparks.rate = 100
        self.play(frame.animate.restore(), run_time=DRAW_SECONDS + 0.05, rate_func=smooth)

        # ---------------- 结尾 ----------------
        speed.set_value(0)
        clock.clear_updaters()
        clock.set_value(1.0)
        sparks.rate = 0
        machines.clear_updaters()
        paths.update()
        paths.clear_updaters()
        self.play(FadeOut(machines, scale=1.15), FadeOut(pens), run_time=0.8)

        fills = VGroup()
        for g in glyphs:
            f = g.copy().set_stroke(width=0)
            f.set_fill(FLAME[:4], opacity=1)
            f.set_sheen_direction(UP)
            fills.add(f)
        flash = glyphs.copy().set_stroke(width=0).set_fill(WHITE, opacity=1)

        # 爆发火花：从轮廓上向外喷
        for ch in data["chars"]:
            pts = np.concatenate([np.array(c) for c in ch["contours"]])
            pts = pts[rng.choice(len(pts), 260, replace=False)]
            z = pts[:, 0] + 1j * pts[:, 1]
            center = z.mean()
            for zz in z:
                sparks.emit(zz, 2, speed=(1.2, 3.2), life=(0.7, 1.6), size=(0.015, 0.04),
                            direction=zz - center, spread=1.2)

        # 冲击波：从字的外围向外扩散，画在字的后面
        R0 = 1.7
        rings = VGroup()
        for g in glyphs:
            for i, col in enumerate([WHITE, "#FFC845", "#FF7B1C"]):
                r = Circle(radius=R0, color=col, stroke_width=0).move_to(g.get_center())
                r.delay, r.width0, r.col, r.center0 = 0.12 * i, 6 - 1.5 * i, col, g.get_center()
                rings.add(r)

        def ring_anim(r):
            def upd(mob, a):
                a2 = float(np.clip((a - r.delay) / (1 - r.delay), 0, 1))
                if a2 <= 0:
                    return
                env = min(1.0, a2 * 10) * (1 - a2) ** 1.5      # 快速淡入、慢慢消散
                mob.become(Circle(radius=R0 + 6 * rate_functions.ease_out_cubic(a2), color=r.col)
                           .move_to(r.center0)
                           .set_stroke(width=r.width0 * (1 - a2) + 0.01, opacity=0.8 * env))
            return UpdateFromAlphaFunc(r, upd)

        # 镜头震动
        shake = {"t": 0.0}

        def shaker(f, dt):
            shake["t"] += dt
            amp = 0.12 * np.exp(-6 * shake["t"])
            f.move_to(np.array([rng.normal(0, amp), rng.normal(0, amp), 0]))

        self.play(FadeIn(flash, run_time=0.12, rate_func=linear))
        frame.add_updater(shaker)
        self.add(rings, fills)
        # 每个字的火焰轨迹（core）放到最上层；不写死字数，任意个字都适用
        self.bring_to_front(*[p.core for p in paths], flash, sparks)
        self.play(
            FadeOut(flash, run_time=0.9),
            *[ring_anim(r) for r in rings],
            *[p.glow.animate.set_stroke(opacity=0.25) for p in paths],
            run_time=1.6,
        )
        frame.clear_updaters()
        frame.move_to(ORIGIN)

        # 收尾：字体呼吸光 + 署名
        halo = VGroup(*[g.copy().set_fill(opacity=0).set_stroke(GLOW, w, o)
                        for g in glyphs for w, o in [(22, 0.05), (12, 0.1)]])
        halo.tt = 0.0

        def breathe(h, dt):
            h.tt += dt
            h.set_stroke(opacity=0.06 + 0.06 * np.sin(2.2 * h.tt))
        halo.add_updater(breathe)
        self.add(halo)
        self.bring_to_back(halo)
        self.bring_to_back(stars)

        caption = Text("Y E  ·  S H E N", font_size=28, weight=LIGHT, color="#FFE9C7")
        caption.next_to(glyphs, DOWN, buff=0.45).set_opacity(0.85)
        line = Line(LEFT, RIGHT, stroke_width=1, color="#FFC845").set_width(caption.width * 1.4)
        line.next_to(caption, UP, buff=0.18).set_opacity(0.6)
        self.play(Write(caption), Create(line), run_time=1.6)
        self.wait(2.4)
