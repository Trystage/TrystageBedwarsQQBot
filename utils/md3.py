"""Material Design 3 组件生成工具。

所有颜色均由一个种子色（从背景图角色身上提取）按 MD3 色调映射算法推导，
输出与后端无关的、可直接序列化进消息的纯色圆角卡片 PNG。
"""

from __future__ import annotations

import colorsys
import io
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


# ---------------------------------------------------------------- 色彩工具


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(c))) for c in rgb)


def _luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG 相对亮度，用于挑选对比色。"""
    out = []
    for c in rgb:
        c = c / 255
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = out
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def on_color(background: str, light: str = "#FFFFFF", dark: str = "#1D1B20") -> str:
    """MD3 的 on-* 颜色：在该背景上对比度最高的前景色。"""
    bg = _hex_to_rgb(background)
    return light if contrast_ratio(bg, _hex_to_rgb(light)) >= contrast_ratio(bg, _hex_to_rgb(dark)) else dark


# ------------------------------------------------- MD3 色调映射（HCT 的色相/彩度保真近似）


def _set_lightness(rgb: tuple[int, int, int], lightness: float, chroma_scale: float = 1.0) -> tuple[int, int, int]:
    """固定色相，把颜色搬到指定 HLS 亮度，并可选地缩放彩度。"""
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    s = min(1.0, s * chroma_scale)
    # 中性色需求（彩度很低）时保留一点色相倾向，避免纯灰
    l = max(0.0, min(1.0, lightness))
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (round(r * 255), round(g * 255), round(b * 255))


@dataclass(frozen=True)
class ColorScheme:
    """一份 MD3 配色方案（全部为 #RRGGBB 字符串）。"""

    primary: str
    on_primary: str
    primary_container: str
    on_primary_container: str
    secondary_container: str
    on_secondary_container: str
    tertiary: str
    tertiary_container: str
    on_tertiary_container: str
    surface: str
    on_surface: str
    surface_container_lowest: str
    surface_container_low: str
    surface_container: str
    surface_container_high: str
    surface_container_highest: str
    on_surface_variant: str
    outline: str
    outline_variant: str
    error: str
    error_container: str
    on_error_container: str
    seed: str = "#6750A4"

    def as_dict(self) -> dict[str, str]:
        return {k: v for k, v in self.__dict__.items()}


def scheme_from_seed(seed_hex: str, dark: bool = False) -> ColorScheme:
    """由一个种子色推导完整的 MD3 配色。

    采用 Material 3 baseline 的色调角色：
      primary = tone40（暗色主题为 tone80），container = tone90（暗色 tone30）等。
    """
    seed = _hex_to_rgb(seed_hex)
    h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in seed))
    seed_toned = colorsys.hls_to_rgb(h, 0.55, min(1.0, s * 1.15))
    seed_rgb = tuple(round(c * 255) for c in seed_toned)

    if dark:
        tones = {
            "primary": 0.80, "on_primary": 0.20,
            "primary_container": 0.30, "on_primary_container": 0.90,
            "secondary_container": 0.30, "on_secondary_container": 0.90,
            "tertiary_container": 0.30, "on_tertiary_container": 0.90,
            "surface": 0.06, "on_surface": 0.90,
            "lowest": 0.04, "low": 0.10, "container": 0.12,
            "high": 0.17, "highest": 0.22,
            "on_surface_variant": 0.80, "outline": 0.60, "outline_variant": 0.30,
            "error": 0.80, "error_container": 0.30, "on_error_container": 0.90,
        }
    else:
        tones = {
            "primary": 0.40, "on_primary": 1.00,
            "primary_container": 0.90, "on_primary_container": 0.10,
            "secondary_container": 0.90, "on_secondary_container": 0.10,
            "tertiary_container": 0.90, "on_tertiary_container": 0.10,
            "surface": 0.99, "on_surface": 0.10,
            "lowest": 1.00, "low": 0.97, "container": 0.96,
            "high": 0.92, "highest": 0.90,
            "on_surface_variant": 0.30, "outline": 0.50, "outline_variant": 0.80,
            "error": 0.40, "error_container": 0.90, "on_error_container": 0.10,
        }

    # 次要色：彩度更低；第三色：色相偏移，用于点缀
    secondary_seed = _set_lightness(seed_rgb, 0.5, 0.45)
    tertiary_seed = colorsys.hls_to_rgb((h + 0.13) % 1.0, 0.5, min(1.0, s * 0.85))
    tertiary_rgb = tuple(round(c * 255) for c in tertiary_seed)

    primary = _rgb_to_hex(_set_lightness(seed_rgb, tones["primary"], 1.0))
    tertiary = _rgb_to_hex(_set_lightness(tertiary_rgb, tones["primary"], 1.0))

    return ColorScheme(
        primary=primary,
        on_primary=_rgb_to_hex(_set_lightness(seed_rgb, tones["on_primary"], 1.0)),
        primary_container=_rgb_to_hex(_set_lightness(seed_rgb, tones["primary_container"], 1.0)),
        on_primary_container=_rgb_to_hex(_set_lightness(seed_rgb, tones["on_primary_container"], 1.0)),
        secondary_container=_rgb_to_hex(_set_lightness(secondary_seed, tones["secondary_container"], 0.45)),
        on_secondary_container=_rgb_to_hex(_set_lightness(secondary_seed, tones["on_secondary_container"], 0.45)),
        tertiary=tertiary,
        tertiary_container=_rgb_to_hex(_set_lightness(tertiary_rgb, tones["tertiary_container"], 0.85)),
        on_tertiary_container=_rgb_to_hex(_set_lightness(tertiary_rgb, tones["on_tertiary_container"], 0.85)),
        surface=_rgb_to_hex(_set_lightness(seed_rgb, tones["surface"], 0.35)),
        on_surface=_rgb_to_hex(_set_lightness(seed_rgb, tones["on_surface"], 0.40)),
        surface_container_lowest=_rgb_to_hex(_set_lightness(seed_rgb, tones["lowest"], 0.30)),
        surface_container_low=_rgb_to_hex(_set_lightness(seed_rgb, tones["low"], 0.35)),
        surface_container=_rgb_to_hex(_set_lightness(seed_rgb, tones["container"], 0.35)),
        surface_container_high=_rgb_to_hex(_set_lightness(seed_rgb, tones["high"], 0.40)),
        surface_container_highest=_rgb_to_hex(_set_lightness(seed_rgb, tones["highest"], 0.40)),
        on_surface_variant=_rgb_to_hex(_set_lightness(seed_rgb, tones["on_surface_variant"], 0.35)),
        outline=_rgb_to_hex(_set_lightness(seed_rgb, tones["outline"], 0.40)),
        outline_variant=_rgb_to_hex(_set_lightness(seed_rgb, tones["outline_variant"], 0.40)),
        error=_rgb_to_hex(_set_lightness((186, 26, 26), tones["error"], 1.0)),
        error_container=_rgb_to_hex(_set_lightness((255, 218, 214), tones["error_container"], 1.0)),
        on_error_container=_rgb_to_hex(_set_lightness((65, 0, 2), tones["on_error_container"], 1.0)),
        seed=seed_hex.upper(),
    )


# ------------------------------------------------------------- 角色取色


def extract_seed_color(image_path: str | Path, region: tuple[float, float, float, float],
                       fallback: str = "#94CCF8") -> str:
    """从图像的指定区域提取"角色主色"作为 MD3 种子色。

    region 为相对坐标 (x0, y0, x1, y1)；在该区域内做主导色聚类，
    只保留足够鲜艳、非近黑近白的颜色，避免把描边和背景边缘当成角色色。
    """
    try:
        img = Image.open(image_path).convert("RGB")
    except Exception as e:
        print(f"提取种子色失败，使用默认色: {e}")
        return fallback

    w, h = img.size
    x0, y0, x1, y1 = region
    box = (round(w * x0), round(h * y0), round(w * x1), round(h * y1))
    crop = img.crop(box).resize((120, 120), Image.Resampling.LANCZOS)

    buckets: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
    for pixel in list(crop.getdata()):  # type: ignore[arg-type]
        r, g, b = pixel
        hh, ll, ss = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if ll < 0.18 or ll > 0.92:      # 近黑 / 近白：多为描边与高光
            continue
        if ss < 0.22:                    # 低饱和：多为灰色衣物与背景
            continue
        buckets.setdefault((round(hh * 24), round(ss * 8)), []).append(pixel)

    if not buckets:
        print("角色区域未提取到有效颜色，使用默认种子色")
        return fallback

    # 以"像素数 × 彩度加权"选出主导色簇
    def weight(items: list[tuple[int, int, int]]) -> float:
        r, g, b = items[len(items) // 2]
        _, _, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        return len(items) * (0.5 + s)

    best = max(buckets.values(), key=weight)
    n = len(best)
    avg = (sum(p[0] for p in best) // n, sum(p[1] for p in best) // n, sum(p[2] for p in best) // n)
    return _rgb_to_hex(avg)


# ----------------------------------------------------------------- 字体


FONT_CANDIDATES = {
    "bold": ["msyhbd.ttc", "Deng.ttf", "segoeuib.ttf", "arialbd.ttf"],
    "regular": ["msyh.ttc", "Deng.ttf", "segoeui.ttf", "arial.ttf"],
    "icon": ["segmdl2.ttf"],
}


@lru_cache(maxsize=32)
def load_font(kind: str, size: int, prefer_system: bool = True) -> ImageFont.FreeTypeFont:
    """加载字体。

    项目自带的 1.ttf 是像素字体，仅在大字号下可读，这里默认优先使用系统
    字体以获得 MD3 所需的现代无衬线观感；找不到时回落到项目字体。
    """
    import os

    if prefer_system:
        fonts_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in FONT_CANDIDATES.get(kind, []):
            path = fonts_dir / name
            if path.exists():
                try:
                    return ImageFont.truetype(str(path), size)
                except Exception:
                    continue
    from config import FONT_FILE

    return ImageFont.truetype(str(FONT_FILE), size)


# ------------------------------------------------------------- 绘制工具


def rounded_rect(draw: ImageDraw.ImageDraw, box, radius: int, fill=None, outline=None, width: int = 1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def elevation_shadow(canvas: Image.Image, box, radius: int, blur: int = 14, opacity: int = 46,
                     offset: tuple[int, int] = (0, 4)) -> None:
    """MD3 elevation：在卡片下方叠一层柔和投影（模拟 surface tint）。"""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = box
    dx, dy = offset
    d.rounded_rectangle((x0 + dx, y0 + dy, x1 + dx, y1 + dy), radius=radius, fill=(0, 0, 0, opacity))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(layer)


def fit_text_size(text: str, kind: str, max_width: int, start: int, min_size: int = 14) -> int:
    """二分查找能放进 max_width 的最大字号，避免数值位数变化时溢出。"""
    size = start
    while size > min_size:
        font = load_font(kind, size)
        if font.getlength(text) <= max_width:
            return size
        size -= 1
    return min_size


def ellipsize(text: str, kind: str, size: int, max_width: int) -> str:
    font = load_font(kind, size)
    if font.getlength(text) <= max_width:
        return text
    ell = "…"
    while text and font.getlength(text + ell) > max_width:
        text = text[:-1]
    return text + ell


def pil_to_png_bytes(img: Image.Image, max_kb: int = 400) -> tuple[bytes, bool]:
    """导出 PNG；超过体积上限时逐级量化调色板，保证国内 QQ 图床/上传稳定。

    返回 (数据, 是否经过有损量化)。
    """
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    if len(buf.getvalue()) <= max_kb * 1024:
        return buf.getvalue(), False

    best = buf.getvalue()
    lossy = False
    for colors in (256, 192, 128, 96, 64):
        q = img.convert("RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
        b2 = io.BytesIO()
        q.save(b2, format="PNG", optimize=True)
        if len(b2.getvalue()) <= max_kb * 1024:
            return b2.getvalue(), True
        best = b2.getvalue()
        lossy = True
    return best, lossy


# --------------------------------------------------------- 角色抠图


def _color_dist(a, b) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])


def extract_character(image_path: str | Path, region: tuple[float, float, float, float],
                      tolerance: int = 30) -> Image.Image:
    """从纯色/近似纯色底板中抠出角色立绘，返回带透明通道的 RGBA 图。

    做法：
      1. 以剪影的"凸包"判定外部背景：只有完全落在主角区域之外、且颜色接近
         背景的像素才会被抹掉，角色轮廓内部（含深色衣物、与底色同色的浅蓝发丝）
         一律保留，避免抠出破洞；
      2. 只保留最大连通块，去掉背景图里零散的碎屑装饰；
      3. 边缘轻微羽化后，用不透明白底取包围盒裁掉多余透明边。
    """
    src = Image.open(image_path).convert("RGB")
    W, H = src.size
    x0, y0, x1, y1 = region
    box = (max(0, round(W * x0)), max(0, round(H * y0)), min(W, round(W * x1)), min(H, round(H * y1)))
    crop = src.crop(box)
    cw, ch_h = crop.size

    # 区域内的背景底色：取四条边的高频色
    edge_pixels = []
    for x in range(cw):
        edge_pixels.append(crop.getpixel((x, 0)))
        edge_pixels.append(crop.getpixel((x, ch_h - 1)))
    for y in range(ch_h):
        edge_pixels.append(crop.getpixel((0, y)))
        edge_pixels.append(crop.getpixel((cw - 1, y)))
    from collections import Counter

    bg_colors = [c for c, _ in Counter(edge_pixels).most_common(6)]

    def is_bg(p) -> bool:
        return any(_color_dist(p, bc) <= tolerance for bc in bg_colors)

    # 主体掩码：按颜色粗分（非背景色即主体）
    raw = Image.new("L", (cw, ch_h), 0)
    rp = raw.load()
    for y in range(ch_h):
        for x in range(cw):
            if not is_bg(crop.getpixel((x, y))):
                rp[x, y] = 255

    body = _largest_component(raw)
    if body.getbbox() is None:
        return crop.convert("RGBA")

    # 关键：不依赖"填洞"判断内部。先把主体外接框内的所有格子都算作角色，
    # 再用背景色逐格剥离——只有能从外接框边缘以背景色连通到的地方才是背景。
    # 这样深色斗篷、与底色同色的浅蓝发丝都会被保留（它们无法从外部以背景色到达）。
    solid = _fill_holes(body)

    # 剪影凸包：完全在填充区域内的像素才算角色
    out = crop.convert("RGBA")
    out.putalpha(solid)  # 不做腐蚀/羽化：细线条（手臂、腿）经不起收缩

    # 用不透明白底计算包围盒，避免羽化后的淡边被当成内容
    probe = Image.new("RGBA", out.size, (255, 255, 255, 255))
    probe.alpha_composite(out)
    diff = Image.eval(
        Image.merge("RGB", [
            Image.eval(probe.split()[0], lambda v: 255 if v < 250 else 0),
            Image.eval(probe.split()[1], lambda v: 255 if v < 250 else 0),
            Image.eval(probe.split()[2], lambda v: 255 if v < 250 else 0),
        ]).convert("L"), lambda v: 255 if v else 0
    )
    bbox = diff.getbbox()
    return out.crop(bbox) if bbox else out


def _fill_holes(mask: Image.Image) -> Image.Image:
    """填充掩码内部空洞：从外部泛洪背景，未被淹没的即为实心区域。

    必须用 8 连通：轮廓线常常是单像素斜向走线，4 连通会从斜缝"漏"进衣物内部，
    把本应保留的深色区域误判成外部背景（表现为角色身上出现破洞）。
    """
    w, h = mask.size
    px = mask.load()
    outside = Image.new("L", (w, h), 0)
    op = outside.load()
    stack = []
    neighbors = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))

    for x in range(w):
        for y in (0, h - 1):
            if not px[x, y] and not op[x, y]:
                op[x, y] = 255
                stack.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not px[x, y] and not op[x, y]:
                op[x, y] = 255
                stack.append((x, y))

    while stack:
        x, y = stack.pop()
        for dx, dy in neighbors:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not px[nx, ny] and not op[nx, ny]:
                op[nx, ny] = 255
                stack.append((nx, ny))

    filled = Image.new("L", (w, h), 255)
    fp = filled.load()
    for y in range(h):
        for x in range(w):
            if op[x, y]:
                fp[x, y] = 0
    return filled


def _largest_component(mask: Image.Image) -> Image.Image:
    """返回 mask 中面积最大的 8 连通块（其余置 0）。"""
    w, h = mask.size
    px = mask.load()
    labels = Image.new("L", (w, h), 0)
    lp = labels.load()
    best_area, best_label, label = 0, 0, 0
    for sy in range(h):
        for sx in range(w):
            if px[sx, sy] and not lp[sx, sy]:
                label += 1
                area = 0
                stack = [(sx, sy)]
                lp[sx, sy] = label
                while stack:
                    x, y = stack.pop()
                    area += 1
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < w and 0 <= ny < h and px[nx, ny] and not lp[nx, ny]:
                                lp[nx, ny] = label
                                stack.append((nx, ny))
                if area > best_area:
                    best_area, best_label = area, label
    if best_label == 0:
        return mask
    src = labels.load()
    out = Image.new("L", (w, h), 0)
    op = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y] == best_label:
                op[x, y] = 255
    return out
