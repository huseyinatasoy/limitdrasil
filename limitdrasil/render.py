"""Draws the widget into a Pillow image. Knows nothing about windows or providers."""
import math
import os
import sys
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .i18n import reset_text, window_name

SMOOTH = 4       # shapes are drawn this much larger, then reduced, for soft edges
WIDTH = 264
PAD = 16
FONTS = {        # installed system fonts; none are shipped with the project
    ("sans", False): ("segoeui.ttf", "NotoSans-Regular.ttf", "Ubuntu-R.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf"),
    ("sans", True): ("seguisb.ttf", "NotoSans-Bold.ttf", "Ubuntu-B.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"),
    ("tech", False): ("bahnschrift.ttf", "DejaVuSansCondensed.ttf", "NotoSans-Regular.ttf", "DejaVuSans.ttf"),
    ("tech", True): ("bahnschrift.ttf", "DejaVuSansCondensed-Bold.ttf", "NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf"),
    ("mono", False): ("consola.ttf", "DejaVuSansMono.ttf", "NotoSansMono-Regular.ttf", "LiberationMono-Regular.ttf", "Menlo.ttc"),
    ("mono", True): ("consolab.ttf", "DejaVuSansMono-Bold.ttf", "NotoSansMono-Bold.ttf", "LiberationMono-Bold.ttf", "Menlo.ttc"),
}

# macOS keeps its fonts in a few system folders. A tuple is (path, face index in the .ttc).
MAC_FONTS = {
    ("sans", False): (("/System/Library/Fonts/HelveticaNeue.ttc", 0), ("/System/Library/Fonts/Helvetica.ttc", 0),
                      ("/System/Library/Fonts/Supplemental/Arial.ttf", 0)),
    ("sans", True): (("/System/Library/Fonts/HelveticaNeue.ttc", 1), ("/System/Library/Fonts/Helvetica.ttc", 1),
                     ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0)),
    ("tech", False): (("/System/Library/Fonts/Avenir Next Condensed.ttc", 7),
                      ("/System/Library/Fonts/HelveticaNeue.ttc", 0)),
    ("tech", True): (("/System/Library/Fonts/Avenir Next Condensed.ttc", 0),
                     ("/System/Library/Fonts/HelveticaNeue.ttc", 1)),
    ("mono", False): (("/System/Library/Fonts/Menlo.ttc", 0), ("/System/Library/Fonts/Monaco.ttf", 0)),
    ("mono", True): (("/System/Library/Fonts/Menlo.ttc", 1), ("/System/Library/Fonts/Monaco.ttf", 0)),
}


@lru_cache(maxsize=64)
def load_font(kind, bold, size):
    candidates = list(MAC_FONTS.get((kind, bold), ())) if sys.platform == "darwin" else []
    for name in FONTS[kind, bold]:
        candidates += [(name, 0), (os.path.join(os.environ.get("WINDIR", ""), "Fonts", name), 0)]
    for path, index in candidates:
        try:
            font = ImageFont.truetype(path, size, index=index)
            if bold and os.path.basename(path) == "bahnschrift.ttf":       # one file holds every weight
                font.set_variation_by_name("Bold")
            return font
        except (OSError, ValueError):
            pass
    return ImageFont.load_default(size)


def mix(a, b, part):
    """The colour that lies `part` of the way from a to b."""
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]))
    return "#" + "".join(f"{round(x + (y - x) * part):02x}" for x, y in pairs)


class Painter:
    """Collects shapes in layout units; image() turns them into pixels."""

    def __init__(self, theme, scale):
        self.theme, self.scale = theme, scale
        self.shapes, self.texts = [], []

    def font(self, size, bold):
        return load_font(self.theme["font"], bold, max(6, round(size * self.scale)))

    def color(self, name):
        if name == "stripe":                   # the scarf's second colour
            return mix(self.theme["background"], "#ff1a2e", 0.6)
        return self.theme.get(name, name)      # a theme colour or a plain #rrggbb

    def text(self, x, y, text, size, color="text", bold=False, anchor="lm", width=None):
        font = self.font(size, bold)
        if width and font.getlength(text) > width * self.scale:
            while text and font.getlength(text + "…") > width * self.scale:
                text = text[:-1]
            text += "…"
        self.texts.append((x, y, text, font, self.color(color), anchor))

    def bar(self, x, y, w, h, color):
        self.shapes.append(("bar", (x, y, x + w, y + h), self.color(color), h / 2))

    def rect(self, x, y, w, h, color):
        self.shapes.append(("rect", (x, y, x + w, y + h), self.color(color), None))

    def arc(self, x, y, d, thick, part, color, start=0):
        self.shapes.append(("arc", (x, y, x + d, y + d), self.color(color), (thick, start, part)))

    def poly(self, points, color):
        self.shapes.append(("poly", [v for point in points for v in point], self.color(color), None))

    def line(self, points, width, color):
        self.shapes.append(("line", [v for point in points for v in point], self.color(color), width))

    def glow(self, points, width, color):
        for extra, strength in ((3.4, 0.14), (2, 0.3), (1, 1)):
            self.line(points, width * extra, mix(self.theme["background"], self.color(color), strength))

    def image(self, height):
        s, k = self.scale, self.scale * SMOOTH
        size = (round(WIDTH * s), round(height * s))
        big = Image.new("RGB", (size[0] * SMOOTH, size[1] * SMOOTH), self.theme["background"])
        draw = ImageDraw.Draw(big)
        for kind, box, color, extra in self.shapes:
            box = [v * k for v in box]
            if kind == "bar":
                draw.rounded_rectangle(box, extra * k, fill=color)
            elif kind == "rect":
                draw.rectangle(box, fill=color)
            elif kind == "poly":
                draw.polygon(box, fill=color)
            elif kind == "line":
                width = max(1, round(extra * k))
                draw.line(box, fill=color, width=width, joint="curve")
                for x, y in (box[:2], box[-2:]):           # round ends
                    draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=color)
            else:
                thick, start, part = extra
                draw.arc(box, 360 * start - 90, 360 * (start + part) - 90, fill=color, width=round(thick * k))
        image = big.resize(size, Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(image)
        for x, y, text, font, color, anchor in self.texts:
            draw.text((x * s, y * s), text, font=font, fill=color, anchor=anchor)
        return image


def level(used):
    return "danger" if used >= 90 else "warn" if used >= 75 else "ok"


def share(limit):
    return min(100, max(0, limit.used)) / 100


def draw_bars(p, y, t, limit, now):
    inner = WIDTH - 2 * PAD
    p.text(PAD, y + 8, window_name(t, limit), 12, width=inner - 50)
    p.text(WIDTH - PAD, y + 8, f"{limit.used:.0f}%", 13, bold=True, anchor="rm")
    p.bar(PAD, y + 20, inner, 6, "track")
    if limit.used > 0:
        p.bar(PAD, y + 20, max(6, inner * share(limit)), 6, level(limit.used))
    p.text(PAD, y + 36, reset_text(t, limit, now), 11, "muted", width=inner)
    return y + 52


def draw_rings(p, y, t, limit, now):
    p.arc(PAD, y, 48, 5, 1, "track")
    if limit.used > 0:
        p.arc(PAD, y, 48, 5, share(limit), level(limit.used))
    p.text(PAD + 24, y + 24, f"{limit.used:.0f}%", 12, bold=True, anchor="mm")
    x = PAD + 60
    p.text(x, y + 16, window_name(t, limit), 13, width=WIDTH - x - PAD)
    p.text(x, y + 33, reset_text(t, limit, now), 11, "muted", width=WIDTH - x - PAD)
    return y + 60


def draw_blocks(p, y, t, limit, now):
    inner, cells, gap = WIDTH - 2 * PAD, 20, 2
    p.text(PAD, y + 8, window_name(t, limit).lower(), 12, width=inner - 50)
    p.text(WIDTH - PAD, y + 8, f"{limit.used:.0f}%", 12, level(limit.used), bold=True, anchor="rm")
    step = (inner + gap) / cells
    filled = 0 if limit.used <= 0 else max(1, round(share(limit) * cells))
    for i in range(cells):
        p.rect(PAD + i * step, y + 19, step - gap, 9, level(limit.used) if i < filled else "track")
    p.text(PAD, y + 38, reset_text(t, limit, now), 11, "muted", width=inner)
    return y + 54


def card_text(p, y, t, limit, now, x=PAD, below=38):
    """The usual text around a drawing: name and percentage above, reset time below."""
    p.text(x, y + 8, window_name(t, limit), 12, width=WIDTH - PAD - x - 50)
    p.text(WIDTH - PAD, y + 8, f"{limit.used:.0f}%", 13, bold=True, anchor="rm")
    p.text(x, y + below, reset_text(t, limit, now), 11, "muted", width=WIDTH - PAD - x)


def draw_branches(p, y, t, limit, now):
    """A branch that leaves the trunk and lights up, with leaves, as the limit fills."""
    card_text(p, y, t, limit, now, x=52, below=44)
    start, end = 26, WIDTH - PAD
    curve = []
    for i in range(61):
        f = i / 60
        rise = 16 * (1 - (1 - min(1, f * 5)) ** 2)
        curve.append((start + (end - start) * f, y + 42 - rise + 1.8 * math.sin(f * 14) * min(1, f * 5)))
    p.line(curve, 2.5, "track")
    if limit.used <= 0:
        return y + 60
    color = level(limit.used)
    lit = curve[:max(2, round(share(limit) * 60) + 1)]
    p.glow(lit, 3, color)
    for i in range(14, len(lit), 6):
        x, top = lit[i]
        side = -1 if i % 12 < 6 else 1
        p.poly([(x, top), (x + 3, top + side * 5), (x + 8, top + side * 6), (x + 5, top + side * 1.5)], color)
    return y + 60


def draw_blade(p, y, t, limit, now):
    """A sword whose blade fills from the guard to the tip."""
    card_text(p, y, t, limit, now, below=42)
    middle, left, right, tip = y + 25, PAD + 28, WIDTH - PAD, 16
    p.bar(PAD, middle - 3.5, 7, 7, "muted")
    p.rect(PAD + 5, middle - 2, 20, 4, "muted")
    p.poly([(left - 5, middle - 8), (left, middle - 9), (left, middle + 9), (left - 5, middle + 8)], "muted")

    def blade(length, color):
        x = left + length
        taper = min(1, max(0, (right - x) / tip))
        p.poly([(left, middle - 4), (min(x, right - tip), middle - 4), (x, middle - 4 * taper),
                (x, middle + 4 * taper), (min(x, right - tip), middle + 4), (left, middle + 4)], color)

    blade(right - left, "track")
    if limit.used > 0:
        blade((right - left) * share(limit), level(limit.used))
    p.line([(left + 4, middle), (right - tip - 6, middle)], 0.8, "background")
    return y + 58


def draw_tube(p, y, t, limit, now):
    """A test tube with bubbling liquid."""
    card_text(p, y, t, limit, now, below=43)
    inner = WIDTH - 2 * PAD
    p.bar(PAD, y + 18, inner, 15, "track")
    p.rect(PAD, y + 18, 9, 15, "track")
    p.rect(PAD - 2, y + 16, 3, 19, "muted")
    if limit.used > 0:
        color, length = level(limit.used), max(11, (inner - 5) * share(limit))
        p.bar(PAD + 3, y + 20, length, 11, color)
        p.rect(PAD + 3, y + 20, 6, 11, color)
        light = mix(p.theme[color], "#ffffff", 0.45)
        for i in range(12):
            x, size = PAD + 11 + i * 18, (3, 2, 4)[i % 3]
            if x + size < PAD + length - 3:
                p.bar(x, y + (26, 22, 23)[i % 3], size, size, light)
    return y + 59


def draw_slash(p, y, t, limit, now):
    """Slanted neon cells."""
    card_text(p, y, t, limit, now, below=42)
    cells, lean = 18, 5
    step = (WIDTH - 2 * PAD - lean + 2.5) / cells
    filled = 0 if limit.used <= 0 else max(1, round(share(limit) * cells))
    for i in range(cells):
        x, w = PAD + i * step, step - 2.5
        p.poly([(x + lean, y + 19), (x + lean + w, y + 19), (x + w, y + 31), (x, y + 31)],
               level(limit.used) if i < filled else "track")
    return y + 58


def draw_bolt(p, y, t, limit, now):
    """A lightning bolt that runs along the bar."""
    card_text(p, y, t, limit, now, below=43)
    inner, steps = WIDTH - 2 * PAD, 15
    points = [(PAD + inner * i / steps, y + 26 + (0 if i in (0, steps) else (-5, 4, -2, 6)[i % 4]))
              for i in range(steps + 1)]
    p.line(points, 2, "track")
    if limit.used > 0:
        at = share(limit) * steps
        i = min(steps - 1, int(at))
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        p.glow(points[:i + 1] + [(x0 + (x1 - x0) * (at - i), y0 + (y1 - y0) * (at - i))], 2.6, level(limit.used))
    return y + 59


def draw_core(p, y, t, limit, now):
    """A segmented ring around a glowing core."""
    color, segments = level(limit.used), 12
    filled = 0 if limit.used <= 0 else max(1, round(share(limit) * segments))
    for i in range(segments):
        p.arc(PAD, y, 52, 6, 1 / segments - 0.018, color if i < filled else "track", start=i / segments)
    for size, strength in ((36, 0.12), (30, 0.22)):
        p.bar(PAD + 26 - size / 2, y + 26 - size / 2, size, size, mix(p.theme["background"], p.theme[color], strength))
    p.text(PAD + 26, y + 26, f"{limit.used:.0f}%", 11, bold=True, anchor="mm")
    x = PAD + 66
    p.text(x, y + 18, window_name(t, limit), 13, width=WIDTH - x - PAD)
    p.text(x, y + 35, reset_text(t, limit, now), 11, "muted", width=WIDTH - x - PAD)
    return y + 64


def draw_scales(p, y, t, limit, now):
    """A pair of scales: the more is used, the further it tips."""
    cx, top, arm, color = PAD + 24, y + 12, 19, level(limit.used)
    angle = math.radians(22 * (2 * share(limit) - 1))
    dx, dy = arm * math.cos(angle), arm * math.sin(angle)
    p.line([(cx, y + 6), (cx, y + 46)], 2.5, "muted")
    p.line([(cx - 9, y + 47), (cx + 9, y + 47)], 3, "muted")
    p.line([(cx - dx, top + dy), (cx + dx, top - dy)], 2.5, "text")
    for x, hang, pan in ((cx - dx, top + dy, color), (cx + dx, top - dy, "muted")):
        p.line([(x - 7, hang + 15), (x, hang), (x + 7, hang + 15)], 1, "muted")
        p.poly([(x - 9, hang + 15), (x + 9, hang + 15), (x + 5, hang + 20), (x - 5, hang + 20)], pan)
    x = PAD + 62
    p.text(x, y + 10, window_name(t, limit), 12, width=WIDTH - x - PAD - 44)
    p.text(WIDTH - PAD, y + 10, f"{limit.used:.0f}%", 13, bold=True, anchor="rm")
    width = WIDTH - PAD - x
    p.bar(x, y + 22, width, 5, "track")
    if limit.used > 0:
        p.bar(x, y + 22, max(5, width * share(limit)), 5, color)
    p.text(x, y + 39, reset_text(t, limit, now), 11, "muted", width=width)
    return y + 62


def draw_claw(p, y, t, limit, now):
    """Three claw marks that tear further across as the limit fills."""
    card_text(p, y, t, limit, now, below=46)
    left, right = PAD, WIDTH - PAD

    def mark(top, indent, part, color):
        x0, x1 = left + indent, right - 14 + indent
        end = x0 + (x1 - x0) * part
        upper, lower = [], []
        for i in range(25):
            f = i / 24
            x, middle = x0 + (end - x0) * f, top + 2.5 * math.sin(f * part * math.pi)
            half = 2.1 * math.sin(math.pi * min(1, 0.08 + 0.92 * f)) ** 0.6
            upper.append((x, middle - half))
            lower.append((x, middle + half))
        p.poly(upper + lower[::-1], color)

    for n, top in enumerate((y + 19, y + 26, y + 33)):
        mark(top, (6, 0, 12)[n], 1, "track")
        if limit.used > 0:
            mark(top, (6, 0, 12)[n], max(0.04, share(limit)), level(limit.used))
    return y + 62


def draw_cruise(p, y, t, limit, now):
    """A car that drives along the coast road."""
    card_text(p, y, t, limit, now, below=48)
    inner, color = WIDTH - 2 * PAD, level(limit.used)
    p.bar(PAD, y + 31, inner, 7, "track")
    car = 30
    x = PAD + (inner - car) * share(limit)
    if limit.used > 0:
        p.bar(PAD, y + 31, x - PAD + car / 2, 7, color)
    for i in range(12):
        p.rect(PAD + 8 + i * 19, y + 34, 8, 1, "background")
    body = "text"
    p.poly([(x, y + 31), (x, y + 26), (x + 5, y + 24.5), (x + 10, y + 20), (x + 18, y + 20), (x + 22, y + 24.5),
            (x + 29, y + 26), (x + 30, y + 31)], body)
    p.poly([(x + 8, y + 24.5), (x + 11, y + 21.5), (x + 17, y + 21.5), (x + 19.5, y + 24.5)], "background")
    for wheel in (x + 4, x + 20):
        p.bar(wheel, y + 28, 6.5, 6.5, "background")
        p.bar(wheel + 1.7, y + 29.7, 3.1, 3.1, body)
    return y + 64


def draw_scarf(p, y, t, limit, now):
    """A striped supporter's scarf that unrolls."""
    card_text(p, y, t, limit, now, below=45)
    left, inner, stripe = PAD + 6, WIDTH - 2 * PAD - 12, 11
    p.rect(left, y + 19, inner, 15, "track")
    if limit.used > 0:
        color, end = level(limit.used), left + max(6, inner * share(limit))
        x, n = left, 0
        while x < end:
            p.rect(x, y + 19, min(stripe, end - x), 15, "stripe" if n % 2 else color)
            x, n = x + stripe, n + 1
        for i in range(5):             # fringes
            p.line([(left - 6, y + 20.5 + i * 3), (left, y + 20.5 + i * 3)], 1.2, color)
            p.line([(end, y + 20.5 + i * 3), (end + 6, y + 20.5 + i * 3)], 1.2, color)
    return y + 61


def capitals(t, text):
    return (text.replace("i", "İ") if t["language"] == "Türkçe" else text).upper()


def draw_hud(p, y, t, limit, now):
    """A dark display panel with cut corners. It swaps the theme's text and background colours."""
    x0, x1, h, cut = PAD - 4, WIDTH - PAD + 4, 60, 13
    color, dim = level(limit.used), mix(p.theme["text"], p.theme["background"], 0.74)
    p.poly([(x0, y), (x1 - 46, y), (x1 - 42, y + 4), (x1, y + 4), (x1, y + h - cut), (x1 - cut, y + h),
            (x0 + 34, y + h), (x0 + 30, y + h - 3), (x0, y + h - 3)], "text")
    p.rect(x0, y, 3, h - 3, color)
    p.line([(x1 - cut + 3, y + h + 1), (x1 + 1, y + h - cut + 3)], 1.4, color)
    left, right = x0 + 12, x1 - 9
    p.text(left, y + 14, capitals(t, window_name(t, limit)), 12, "background", bold=True, width=right - left - 56)
    p.text(right, y + 16, f"{limit.used:.0f}%", 17, color, bold=True, anchor="rm")
    cells, lean = 26, 3
    step = (right - left - lean + 1.5) / cells
    filled = 0 if limit.used <= 0 else max(1, round(share(limit) * cells))
    for i in range(cells):
        x, w = left + i * step, step - 1.5
        p.poly([(x + lean, y + 27), (x + lean + w, y + 27), (x + w, y + 36), (x, y + 36)],
               color if i < filled else "track")
    p.text(left, y + 47, capitals(t, reset_text(t, limit, now)), 10, dim, width=right - left - 16)
    return y + h + 8


LAYOUTS = {"bars": draw_bars, "rings": draw_rings, "blocks": draw_blocks, "branches": draw_branches,
           "blade": draw_blade, "tube": draw_tube, "slash": draw_slash, "bolt": draw_bolt,
           "core": draw_core, "scales": draw_scales, "claw": draw_claw, "cruise": draw_cruise,
           "scarf": draw_scarf, "hud": draw_hud}


# ---- scenes: quiet drawings behind the text, in the theme's "scene" colour ----
def scene_tree(p, h):
    trunk = [(26 + 2.5 * math.sin(v / 23), v) for v in range(40, int(h) + 4, 3)]
    p.glow(trunk, 5, "scene")
    for side in (-1, 1):
        p.line([(26, h - 16), (26 + side * 9, h - 5), (26 + side * 22, h + 2)], 3, "scene")
    for x, y in ((222, 12), (238, 26), (205, 24), (246, 9), (190, 11), (228, 34)):
        p.bar(x, y, 2, 2, "scene")


def scene_peaks(p, h):
    p.poly([(0, h), (0, h - 34), (30, h - 62), (58, h - 36), (92, h - 78), (128, h - 34), (160, h - 56),
            (196, h - 28), (228, h - 66), (WIDTH, h - 30), (WIDTH, h)], "scene")


def scene_mesa(p, h):
    p.bar(WIDTH - 74, 14, 44, 44, "scene")
    p.poly([(0, h), (0, h - 22), (28, h - 24), (38, h - 52), (92, h - 54), (104, h - 24), (150, h - 20),
            (160, h - 40), (206, h - 42), (216, h - 18), (WIDTH, h - 16), (WIDTH, h)], "scene")


def scene_city(p, h):
    x = 0
    for width, height in ((26, 48), (18, 76), (30, 38), (22, 62), (34, 30), (20, 88), (28, 54), (24, 70), (36, 40), (30, 60)):
        p.rect(x, h - height, width, height, "scene")
        x += width + 1


def scene_storm(p, h):
    p.poly([(214, 0), (186, 46), (204, 46), (178, 98), (232, 36), (212, 36), (238, 0)], "scene")


def scene_rays(p, h):
    for i in range(0, 12, 2):
        a, b = math.radians(90 + i * 8), math.radians(90 + (i + 1) * 8)
        p.poly([(WIDTH, 0), (WIDTH + 600 * math.cos(a), 600 * math.sin(a)),
                (WIDTH + 600 * math.cos(b), 600 * math.sin(b))], "scene")


def scene_forest(p, h):
    p.bar(WIDTH - 66, 12, 38, 38, "scene")
    p.bar(WIDTH - 56, 8, 36, 36, "background")          # leaves a crescent moon
    for x, size in ((8, 62), (36, 44), (60, 74), (92, 50), (122, 40), (150, 66), (182, 46), (208, 80), (240, 56), (262, 68)):
        for part, width in ((1, 0.2), (0.72, 0.26), (0.42, 0.32)):
            p.poly([(x, h - size * part - 8), (x - size * width, h - size * (part - 0.42)),
                    (x + size * width, h - size * (part - 0.42))], "scene")


def scene_palms(p, h):
    for i in range(24):                                  # evening sky
        p.rect(0, h * i / 24, WIDTH, h / 24 + 1, mix(p.theme["background"], p.theme["scene"], i / 24))
    sun = mix(p.theme["scene"], p.theme["warn"], 0.14)
    p.bar(WIDTH / 2 - 52, h - 92, 104, 104, sun)
    for i in range(5):
        p.rect(WIDTH / 2 - 54, h - 52 + i * 11, 108, 2 + i, mix(p.theme["background"], p.theme["scene"], 0.95))
    dark = p.theme["background"]
    for x, size, lean in ((14, 96, 8), (WIDTH - 20, 120, -10)):
        top = h - size
        p.line([(x, h + 4), (x + lean * 0.3, h - size / 2), (x + lean, top)], 3.5, dark)
        for angle in (-165, -140, -100, -60, -30, 0, 25, 155, 180):
            a = math.radians(angle)
            tip = (x + lean + 30 * math.cos(a), top + 18 * math.sin(a) + 12)
            p.poly([(x + lean, top - 1), (x + lean + 17 * math.cos(a), top + 15 * math.sin(a) - 3), tip,
                    (x + lean + 14 * math.cos(a), top + 13 * math.sin(a) + 3)], dark)


def scene_stadium(p, h):
    for x, turn in ((34, 1), (WIDTH - 34, -1)):          # floodlights
        p.poly([(x, 18), (x + turn * 150, h), (x + turn * 40, h)], "scene")
    for row in range(5):                                 # the crowd
        for i in range(24):
            wave = 3 * math.sin(i * 0.9 + row * 1.7)
            p.bar(i * 11.5 + (row % 2) * 5.5 - 4, h - 44 + row * 10 + wave, 9, 9, "scene")


def scene_glitch(p, h):
    for i in range(-2, 24):                              # warning stripes along the lower edge
        p.poly([(i * 14, h), (i * 14 + 8, h), (i * 14 + 15, h - 7), (i * 14 + 7, h - 7)], "text")
    x = WIDTH - PAD - 62
    for i, width in enumerate((2, 1, 3, 1, 1, 2, 4, 1, 2, 1, 3, 2, 1, 1, 3, 1, 2)):    # a barcode that says nothing
        p.rect(x, 13, width, 11, "text")
        x += width + (1, 2, 1.5)[i % 3]
    for y, x, width, color in ((0.31, 0, 9, "ok"), (0.325, 0, 5, "danger"), (0.62, WIDTH - 8, 8, "danger"),
                               (0.635, WIDTH - 5, 5, "ok"), (0.8, 0, 7, "danger")):
        p.rect(x, h * y, width, 2.5, color)
    for i in range(int(h / 6)):                          # scan lines
        p.rect(0, i * 6, WIDTH, 1, "scene")


SCENES = {"tree": scene_tree, "peaks": scene_peaks, "mesa": scene_mesa, "city": scene_city,
          "storm": scene_storm, "rays": scene_rays, "forest": scene_forest, "palms": scene_palms,
          "stadium": scene_stadium, "glitch": scene_glitch}


def render(theme, t, tools, scale, now, message=None):
    """tools: list of (name, limits or None, error code or None, experimental)."""
    p = Painter(theme, scale)
    mono = theme["font"] == "mono"
    left = 52 if theme.get("scene_kind") == "tree" else PAD    # keep the names clear of the trunk
    inner = WIDTH - PAD - left
    y = 14
    if message:
        p.text(left, y + 8, message, 12, "muted", width=inner)
        y += 22
    for i, (name, limits, error, experimental) in enumerate(tools):
        if i:
            p.rect(left, y + 2, inner, 1, "track")
            y += 14
        if theme["layout"] == "hud":
            name = name.upper()                          # product names: no Turkish capitals
            for shift, color in ((-1.3, "ok"), (1.3, "danger")):
                p.text(left + shift, y + 8, name, 16, color, bold=True, width=inner - 90)
            p.text(left, y + 8, name, 16, bold=True, width=inner - 90)
        else:
            p.text(left, y + 8, "$ " + name.lower() if mono else name, 14, bold=True, width=inner - 90)
        note = t["stale"] if limits and error else t["tag"] if experimental else None
        if note:
            if theme.get("scene_kind") == "glitch":         # cover the barcode
                p.rect(WIDTH - PAD - 66, y - 2, 70, 16, "background")
            p.text(WIDTH - PAD, y + 8, note, 11, "muted", anchor="rm")
        y += 26
        if limits:
            for limit in limits:
                y = LAYOUTS[theme["layout"]](p, y, t, limit, now)
        else:
            p.text(left, y + 6, t[error or "loading"], 12, "muted", width=inner)
            y += 24
    height = y + 6
    if theme.get("scene_kind"):
        front, p.shapes = p.shapes, []
        SCENES[theme["scene_kind"]](p, height)
        p.shapes += front
    return p.image(height)


def icon(size=64):
    """The app's own icon: a small tree with three branches, one per warning level."""
    f = size * SMOOTH / 16
    big = Image.new("RGBA", (size * SMOOTH, size * SMOOTH), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    draw.rounded_rectangle((0, 0, 16 * f - 1, 16 * f - 1), 3.5 * f, fill="#0c1512")

    def stroke(points, width, color):
        draw.line([v * f for point in points for v in point], fill=color, width=round(width * f), joint="curve")

    stroke([(8, 14), (8, 4.5)], 1.7, "#c9a24a")
    for points, color in (([(8, 11), (11, 9.5), (12.6, 7)], "#4fd18b"), ([(8, 9), (5, 7.8), (3.4, 5.5)], "#f0c04a"),
                          ([(8, 6), (9.5, 4.8), (10, 3)], "#ff6a55")):
        stroke(points, 1.3, color)
        x, y = points[-1]
        draw.ellipse([v * f for v in (x - 1.4, y - 1.4, x + 1.4, y + 1.4)], fill=color)
    return big.resize((size, size), Image.Resampling.LANCZOS)


def status_icon(size=36):
    """The menu bar's tree: black on transparent, so macOS can colour it for light and dark bars."""
    big = Image.new("RGBA", (size * SMOOTH, size * SMOOTH), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    f = size * SMOOTH / 16
    ink = (0, 0, 0, 255)

    def stroke(points, width):
        draw.line([v * f for point in points for v in point], fill=ink, width=round(width * f), joint="curve")
        for x, y in (points[0], points[-1]):
            draw.ellipse([(x - width / 2) * f, (y - width / 2) * f, (x + width / 2) * f, (y + width / 2) * f],
                         fill=ink)

    stroke([(8, 14.5), (8, 4.5)], 1.7)
    for points in ([(8, 11), (11, 9.5), (12.6, 7)], [(8, 9), (5, 7.8), (3.4, 5.5)], [(8, 6), (9.5, 4.8), (10, 3)]):
        stroke(points, 1.3)
        x, y = points[-1]
        draw.ellipse([(x - 1.4) * f, (y - 1.4) * f, (x + 1.4) * f, (y + 1.4) * f], fill=ink)
    return big.resize((size, size), Image.Resampling.LANCZOS)
