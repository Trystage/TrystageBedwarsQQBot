"""Material Design 3 风格的 Bedwars 战绩卡片渲染（仪表盘版式）。

设计取向：不再使用「卡片网格」，改为一块主指标 + 进度条 + 紧凑指标列表的
仪表盘布局，信息密度更高、层次更分明，更像一张游戏战绩面板。

背景图只作为素材来源：
  * 从角色区域抽取主色作为 MD3 种子色
  * 把角色立绘抠出来贴在左下角
画布与所有组件全部由代码绘制。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from config import BACKGROUND_IMAGE, HERO_IMAGE
from utils import mccolor
from utils.md3 import (
    ColorScheme,
    elevation_shadow,
    ellipsize,
    extract_character,
    extract_seed_color,
    fit_text_size,
    load_font,
    on_color,
    rounded_rect,
    scheme_from_seed,
)


# 角色在背景图中的相对位置（实测 x 0.00~0.35、y 0.12~0.99）。
# 同时用于抽取种子色与抠出立绘。
CHARACTER_REGION = (0.0, 0.10, 0.36, 1.0)

STREAK_COLOR_GOLD = "#E0A30C"
STREAK_COLOR_RED = "#E5484D"
STREAK_COLOR_BLUE = "#3B82F6"


@dataclass(frozen=True)
class StatItem:
    key: str
    label: str
    value: str
    ratio: float | None = None    # 0~1，用于进度条；None 表示不画进度条
    hint: str | None = None       # 数值旁的辅助说明（如 "65.6%"）


@dataclass(frozen=True)
class StatGroup:
    title: str
    items: tuple[StatItem, ...]


# ------------------------------------------------------------------ 数值处理


def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt_int(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_ratio(num, den) -> str:
    """两个计数相除；分母为 0 时显示占位符，不伪造 1.00。"""
    n, d = _num(num), _num(den)
    if n is None or d is None or d == 0:
        return "—"
    return f"{n / d:.2f}"


def _ratio_value(num, den) -> float | None:
    """返回 0~1 的比例用于进度条，无法计算时返回 None。"""
    n, d = _num(num), _num(den)
    if n is None or d is None or d <= 0:
        return None
    return max(0.0, min(1.0, n / d))


def _pct(part, whole) -> str:
    r = _ratio_value(part, whole)
    return "—" if r is None else f"{r * 100:.1f}%"


# ------------------------------------------------------------------ 数据整理


def build_metrics(player_info: dict) -> dict:
    """把原始字段整理成一份中间结构，供版式使用。"""
    wins = player_info.get("胜场", 0)
    losses = player_info.get("败场", 0)
    winstreak = _num(player_info.get("win_streak"))
    kills = player_info.get("击杀", 0)
    deaths = player_info.get("死亡", 0)
    fk = player_info.get("FK", 0)
    fd = player_info.get("FD", 0)
    beds = player_info.get("拆床", 0)
    games = player_info.get("场次", 0)

    bpk = None
    b, g = _num(beds), _num(games)
    if b is not None and g:
        bpk = f"{b / g:.2f}"

    # ---- 等级与经验进度 ----
    level = player_info.get("等级")
    lv = _num(level)
    if lv is not None and lv <= 0:
        level = None                      # 等级 0 视为无数据(尚无床战等级记录)

    xp = _num(player_info.get("xp"))
    xp_req = _num(player_info.get("xp_req"))

    xp_frac = _num(player_info.get("level_progress"))
    if xp_frac is not None and xp_frac > 1:
        xp_frac = xp_frac / 100.0         # 兼容 0~100 的百分比写法
    if xp_frac is None and xp is not None and xp_req and xp_req > 0:
        xp_frac = xp / xp_req
    if xp_frac is not None:
        xp_frac = max(0.0, min(1.0, xp_frac))

    return {
        "wins": wins, "losses": losses, "games": games,
        "win_streak": winstreak,
        "winrate": _ratio_value(wins, games),
        "wl": _fmt_ratio(wins, losses),
        "kills": kills, "deaths": deaths,
        "kd": _fmt_ratio(kills, deaths),
        "fk": fk, "fd": fd,
        "fkd": _fmt_ratio(fk, fd),
        "beds": beds, "beds_per_game": bpk if bpk is not None else "—",
        "lang": str(player_info.get("语言") or "—"),
        "level": level,
        "xp": xp,
        "xp_req": xp_req,
        "xp_frac": xp_frac,
    }


def build_groups(player_info: dict) -> list[StatGroup]:
    """仪表盘右侧的紧凑指标列表（不含主指标区已展示的内容）。"""
    m = build_metrics(player_info)
    return [
        StatGroup("对局", (
            StatItem("losses", "败场", _fmt_int(m["losses"])),
            StatItem("games", "总场次", _fmt_int(m["games"])),
            StatItem("wl", "W/L", m["wl"]),
        )),
        StatGroup("战斗", (
            StatItem("kills", "击杀", _fmt_int(m["kills"])),
            StatItem("deaths", "死亡", _fmt_int(m["deaths"])),
            StatItem("kd", "K/D", m["kd"]),
        )),
        StatGroup("终局", (
            StatItem("fk", "终结击杀", _fmt_int(m["fk"])),
            StatItem("fd", "终结死亡", _fmt_int(m["fd"])),
            StatItem("fkd", "FK/D", m["fkd"]),
        )),
        StatGroup("资源", (
            StatItem("beds", "拆床", _fmt_int(m["beds"])),
            StatItem("bpg", "场均拆床", m["beds_per_game"]),
            StatItem("lang", "语言", m["lang"]),
        )),
    ]


# ------------------------------------------------------------------ 主题


@dataclass
class Theme:
    panel: str          # 大面板底色
    panel_alt: str      # 次面板底色
    text: str           # 主文字
    text_dim: str       # 次要文字
    accent: str         # 主色（进度条、强调数字）
    accent_text: str    # 主色上的文字
    track: str          # 进度条轨道
    chip_bg: str
    chip_text: str
    divider: str
    shadow_opacity: int


def resolve_theme(scheme: ColorScheme) -> Theme:
    accent = scheme.primary
    return Theme(
        panel=scheme.primary_container,
        panel_alt=scheme.surface_container_high,
        text=scheme.on_primary_container,
        text_dim=scheme.on_surface_variant,
        accent=accent,
        accent_text=on_color(accent),
        track=scheme.outline_variant,
        chip_bg=scheme.primary,
        chip_text=on_color(scheme.primary),
        divider=scheme.outline_variant,
        shadow_opacity=16,
    )


# ------------------------------------------------------------------ 绘制工具


def _hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _blend(hex_a: str, hex_b: str, ratio: float) -> str:
    a, b = _hex_rgb(hex_a), _hex_rgb(hex_b)
    out = tuple(round(x + (y - x) * ratio) for x, y in zip(a, b))
    return "#%02X%02X%02X" % out


def _text(draw: ImageDraw.ImageDraw, xy, text: str, kind: str, size: int, fill: str,
          max_w: int | None = None, anchor: str | None = None) -> None:
    if max_w is not None:
        text = ellipsize(text, kind, size, max_w)
    draw.text(xy, text, font=load_font(kind, size), fill=fill, anchor=anchor)


def _vertical_glow(size, top_hex: str, bottom_hex: str) -> Image.Image:
    W, H = size
    top, bot = _hex_rgb(top_hex), _hex_rgb(bottom_hex)
    strip = Image.new("RGBA", (1, H))
    sp = strip.load()
    for y in range(H):
        t = y / max(1, H - 1)
        alpha = round(255 * (1 - t) ** 1.5)
        sp[0, y] = (
            round(top[0] + (bot[0] - top[0]) * t),
            round(top[1] + (bot[1] - top[1]) * t),
            round(top[2] + (bot[2] - top[2]) * t),
            alpha,
        )
    return strip.resize((W, H), Image.Resampling.NEAREST)


def _resize_rgba_premultiplied(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """预乘 alpha 缩放，避免透明区黑色渗进边缘。"""
    return img.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")


def _load_hero_source(background_path: str) -> Image.Image | None:
    """取得可用的角色素材。

    优先使用预先抠好的透明立绘（HERO_IMAGE），它比从背景图自动抠图更干净；
    找不到或损坏时，回退到从背景图自动抠取。
    """
    if HERO_IMAGE and Path(HERO_IMAGE).exists():
        try:
            img = Image.open(str(HERO_IMAGE)).convert("RGBA")
            # 用 alpha 通道确认确实是一张透明底抠图
            alpha = img.getchannel("A")
            if alpha.getextrema()[0] < 250:
                return _trim_transparent(img)
            print(f"{HERO_IMAGE} 没有透明通道，回退到自动抠图")
        except Exception as e:
            print(f"读取预抠立绘失败（{e}），回退到自动抠图")

    try:
        return extract_character(background_path, CHARACTER_REGION)
    except Exception as e:
        print(f"角色抠图失败: {e}")
        return None


def _trim_transparent(img: Image.Image, threshold: int = 12) -> Image.Image:
    """裁掉四周的透明留白，让立绘更紧凑地占满可用区域。"""
    alpha = img.getchannel("A").point(lambda v: 255 if v > threshold else 0)
    box = alpha.getbbox()
    return img.crop(box) if box else img


def _seed_color_from_hero(fallback: str | None = None) -> str | None:
    """从预抠立绘里取主色作为 MD3 种子色。

    卡片配色应当跟随画面里真正出现的主角，所以优先用立绘取色；
    取不到时返回 None，由调用方回退到背景图取色。
    """
    if not (HERO_IMAGE and Path(HERO_IMAGE).exists()):
        return None
    try:
        # 用上半身取色：发色与瞳色集中在头部，避免被大面积的灰黑色卫衣拉低彩度
        return extract_seed_color(str(HERO_IMAGE), (0.0, 0.0, 1.0, 0.55))
    except Exception as e:
        print(f"从立绘取色失败: {e}")
        return None


def _fit_hero(box_w: int, box_h: int, background_path: str = BACKGROUND_IMAGE) -> Image.Image | None:
    """按可用区域等比缩放角色素材。"""
    hero = _load_hero_source(str(background_path))
    if hero is None:
        return None
    ratio = min(box_w / hero.width, box_h / hero.height)
    target = (max(1, round(hero.width * ratio)), max(1, round(hero.height * ratio)))
    return _resize_rgba_premultiplied(hero, target)


def _rank_label(player_info: dict) -> tuple[str, str | None]:
    rank = str(player_info.get("rank") or "default")
    rank = rank.replace("_PLUS", "+").replace("_", "").lower()
    if rank in ("", "default", "none"):
        return "", None
    # owner/admin/gm/build/build+ 游戏内共用通用 [T] 前缀(&c[&9T&c]):
    # chip 统一显示 T,与游戏内聊天一致(不显示段位名)。
    if rank in ("owner", "admin", "gm", "build", "build+"):
        return "T", None
    if "+" in rank:
        base, plus = rank.split("+", 1)
        return base.upper(), plus
    return rank.upper(), None


# 段位颜色:段位文本(_rank_label 派生)→ 游戏内同款前缀文本(含 & 色码)。
# 颜色对齐服务器游戏内段位前缀配置(luckperms 组级 prefix 实测);
# helper/staffalt 游戏内无组级前缀 → 表外段位用主题色。
# 表内「+」段颜色为默认值;API 给出 rankPlusColor(生效前缀「+」段颜色名)时优先于默认——
# 用户级前缀可自定义 ++ 颜色(如深蓝 ++/粉 ++)。
RANK_COLORS = {
    "[MVP]": "&b[MVP]",
    "[MVP+]": "&b[MVP&c+&b]",
    "[MVP++]": "&6[MVP&c++&6]",
    "[VIP]": "&a[VIP]",
    "[VIP+]": "&a[VIP&6+&a]",
    "[YOUTUBE]": "&c[&fYOUTUBE&c]",
    "[BILIBILI]": "&d[BILIBILI]",
    # owner/admin/gm/build/build+ 游戏内共用通用 [T] 前缀:chip 统一显示 T
    # (红括号、蓝 T),尾部 &c → 玩家名继承红,与游戏内聊天完全一致。
    "[T]": "&c[&9T&c]",
}


def build_identity_line(player_info: dict, name: str, draw: ImageDraw.ImageDraw, x: int, y: int,
                        theme: Theme, dp, max_w: int, corner_label: str | None = None) -> int:
    """三张卡片共用的身份行:单行渲染「[段位] 玩家名」(corner_label 给出时居中两者之间)。

    无背景框,整行同一字号同一字体(按可用宽度自动收缩);RANK_COLORS 内的段位按
    游戏内前缀色码逐段渲染,表外段位用主题色;API 给出 rankPlusColor(生效前缀
    「+」段颜色名)时覆盖默认「+」段色码;玩家名继承前缀尾部色码(与游戏内一致)。
    返回行尾 x 坐标。
    """
    prefix, plus = _rank_label(player_info)
    colored = None
    if prefix:
        label = f"[{prefix}" + (f"+{plus}]" if plus is not None else "]")
        colored = RANK_COLORS.get(label)
        plus_code = mccolor.color_code_for_name(str(player_info.get("rankPlusColor") or ""))
        if colored and plus is not None and plus_code:
            # rankPlusColor 优先:替换「+」串前紧邻的色码(如 &c++ → &1++)。
            idx = colored.find("+")
            amp = colored.rfind("&", 0, idx)
            if amp != -1 and idx - amp == 2:
                colored = colored[:amp + 1] + plus_code + colored[amp + 2:]

    # 名字颜色:游戏内名字颜色由前缀最后生效色码决定;表外段位用主题色。
    name_color = mccolor.last_color(colored, theme.text) if colored else theme.text
    segs: list[tuple[str, str]] = []
    if prefix:
        if colored:
            segs += [(chunk, color or theme.text) for chunk, color, _bold in mccolor.segments(colored)]
        else:
            segs.append((label, theme.text))
        segs.append((" ", theme.text))
    if corner_label:
        segs.append((corner_label, theme.text))
        segs.append((" ", theme.text))
    segs.append((name, name_color))

    plain = "".join(chunk for chunk, _ in segs)
    size = fit_text_size(plain, "bold", max_w, dp(32), dp(13))
    font = load_font("bold", size)
    cursor = x
    for chunk, color in segs:
        _text(draw, (cursor, y), chunk, "bold", size, color, anchor="lm")
        cursor += font.getlength(chunk)
    return round(cursor)


def _progress_bar(draw: ImageDraw.ImageDraw, box, ratio: float | None, theme: Theme,
                  radius: int, track_w: int, fill_w: int) -> None:
    """MD3 linear progress indicator。ratio 为 None 时只画轨道。"""
    x0, y0, x1, y1 = box
    rounded_rect(draw, (x0, y0, x1, y1), radius=radius, fill=theme.track)
    if ratio is None:
        return
    w = (x1 - x0) * max(0.0, min(1.0, ratio))
    if w < radius * 2:
        w = radius * 2
    rounded_rect(draw, (x0, y0, x0 + w, y1), radius=radius, fill=theme.accent)


# ------------------------------------------------------------------ 指标列版式


def draw_stat_groups(canvas: Image.Image, draw: ImageDraw.ImageDraw, groups: list[StatGroup],
                     content_left: float, grid_top: float, grid_bottom: float,
                     content_w: float, theme: Theme, dp) -> None:
    """绘制多列紧凑指标面板。Bedwars 卡片与大厅卡片共用,避免两套版式各画一遍。"""
    col_gap = dp(12)
    col_w = (content_w - col_gap * (len(groups) - 1)) / len(groups)
    grid_h = grid_bottom - grid_top

    for i, group in enumerate(groups):
        cx = content_left + i * (col_w + col_gap)
        rect = (cx, grid_top, cx + col_w, grid_top + grid_h)
        elevation_shadow(canvas, rect, radius=dp(18), blur=dp(14),
                         opacity=theme.shadow_opacity, offset=(0, dp(2)))
        draw = ImageDraw.Draw(canvas)
        rounded_rect(draw, rect, radius=dp(18), fill=theme.panel_alt)

        cpad = dp(16)
        _text(draw, (cx + cpad, grid_top + dp(14)), group.title, "bold", dp(13),
              theme.accent, max_w=round(col_w - cpad * 2))

        # 标题下细分隔线
        sy = grid_top + dp(40)
        draw.line((cx + cpad, sy, cx + col_w - cpad, sy), fill=theme.divider, width=max(1, dp(1)))

        row_top = sy + dp(12)
        row_h = (grid_top + grid_h - dp(12) - row_top) / max(1, len(group.items))
        for j, item in enumerate(group.items):
            ry = row_top + j * row_h
            _text(draw, (cx + cpad, ry), item.label, "regular", dp(12), theme.text_dim,
                  max_w=round(col_w - cpad * 2))
            vmax = round(col_w - cpad * 2)
            vsize = fit_text_size(item.value, "bold", vmax, dp(21), dp(10))
            _text(draw, (cx + col_w - cpad, ry + dp(15)), item.value, "bold", vsize,
                  theme.text, max_w=vmax, anchor="rt")


# ------------------------------------------------------------------ 主渲染


def render_stats_card(
    player_info: dict,
    background_image_path: str | Path = BACKGROUND_IMAGE,
    output_path: str | Path | None = None,
    dark: bool = False,
    seed_color: str | None = None,
    canvas_size: tuple[int, int] = (1000, 560),
    corner_label: str | None = None,   # 模式卡:身份行左上角的模式标签(与名字同色同大小)
    wins_label: str = "连胜",           # 主指标标签;模式卡传"胜场"
) -> Image.Image:
    """渲染仪表盘版战绩卡。

    版式（自上而下、左角色右内容）：
        身份行：段位 chip · [模式标签(模式卡)] · 玩家名
        ─────────────────────────────────────────────────
        主指标面板：胜场大字 + 床战等级/经验进度条
        ┌─ 对局 ──┐ ┌─ 战斗 ──┐ ┌─ 终局 ──┐ ┌─ 资源 ──┐
        │ 紧凑列表 │ │ 紧凑列表 │ │ 紧凑列表 │ │ 紧凑列表 │
        └─────────┘ └─────────┘ └─────────┘ └─────────┘
        右下角：品牌字 TrystageBedwars
    """
    background_path = str(background_image_path)
    if seed_color is None:
        seed_color = _seed_color_from_hero() or extract_seed_color(background_path, CHARACTER_REGION)
    scheme = scheme_from_seed(seed_color, dark=dark)
    theme = resolve_theme(scheme)

    W, H = canvas_size
    scale = W / 1000

    def dp(v: float) -> int:
        return max(1, round(v * scale))

    # ---------------- 画布 ----------------
    canvas = Image.new("RGBA", (W, H), scheme.surface)
    canvas = Image.alpha_composite(
        canvas, _vertical_glow((W, H), _blend(scheme.surface, scheme.primary, 0.16), scheme.surface)
    )
    draw = ImageDraw.Draw(canvas)

    margin = dp(30)
    gap = dp(16)

    # ---------------- 角色：左下角 ----------------
    hero = _fit_hero(round(W * 0.26), H - dp(40), background_path)
    hero_w = hero.width if hero else 0
    if hero is not None:
        canvas.alpha_composite(hero, (dp(8), H - hero.height - dp(8)))
        draw = ImageDraw.Draw(canvas)

    content_left = margin + (hero_w + dp(10) if hero else 0) + dp(22)
    content_right = W - margin
    content_w = content_right - content_left

    # ---------------- 身份行 ----------------
    head_top = dp(28)
    head_h = dp(46)
    # 身份行:段位与玩家名一行(三卡共用构件),无背景框,整行同字号同字体;
    # 模式标签(corner_label)给出时位于段位与名字之间。
    name = str(player_info.get("玩家名") or "Unknown")
    line_max = (content_right - dp(16)) - content_left
    build_identity_line(player_info, name, draw, content_left, head_top + head_h / 2,
                        theme, dp, line_max, corner_label=corner_label)

    div_y = head_top + head_h + dp(4)
    draw.line((content_left, div_y, content_right, div_y), fill=theme.divider, width=max(1, dp(1)))

    m = build_metrics(player_info)

    # ---------------- 主指标面板：胜场大数字 + 胜率进度条 ----------------
    panel_top = div_y + dp(18)
    panel_h = dp(132)
    panel_rect = (content_left, panel_top, content_right, panel_top + panel_h)
    elevation_shadow(canvas, panel_rect, radius=dp(24), blur=dp(18),
                     opacity=theme.shadow_opacity, offset=(0, dp(3)))
    draw = ImageDraw.Draw(canvas)
    rounded_rect(draw, panel_rect, radius=dp(24), fill=theme.panel)

    px0, py0, px1, py1 = panel_rect
    inner = dp(22)

    # 左侧：连胜。同样遵循"矩形块 + 垂直居中"的设计语言：
    # 标签与数字组成一个块，整块在面板高度内居中，与右侧胜率块视觉齐平。
    wins_label_size = dp(13)
    m_label = wins_label  # 模式卡仍传「胜场」，全局卡用默认「连胜」
    ws_raw = m["win_streak"]
    ws_text = _fmt_int(ws_raw) if ws_raw is not None else "—"
    ws_color = theme.text
    if ws_raw is not None:
        if ws_raw >= 50:
            ws_color = STREAK_COLOR_BLUE
        elif ws_raw >= 10:
            ws_color = STREAK_COLOR_RED
        elif ws_raw >= 5:
            ws_color = STREAK_COLOR_GOLD
    ws = fit_text_size(ws_text, "bold", round((px1 - px0) * 0.42), dp(48), dp(18))
    wins_gap = dp(6)
    wins_block_h = wins_label_size + wins_gap + ws
    wins_top = py0 + (panel_h - wins_block_h) / 2

    _text(draw, (px0 + inner, wins_top), m_label, "regular", wins_label_size, theme.text_dim)
    _text(draw, (px0 + inner, wins_top + wins_label_size + wins_gap), ws_text, "bold", ws,
          ws_color, max_w=round((px1 - px0) * 0.42))

    # 右侧：等级 / 经验进度条。
    # 设计约定：「等级 + 经验数值 + 经验进度条 + 说明」合并为一个矩形块，
    # 先按内容算出块高，再把整块在面板内垂直居中。
    bar_left = px0 + round((px1 - px0) * 0.52)
    bar_right = px1 - inner
    lv = m["level"]
    xp = m["xp"]
    xp_req = m["xp_req"]
    xp_frac = m["xp_frac"]

    label_size = dp(13)
    lv_size = dp(26)
    bar_h = dp(8)
    gap_label_bar = dp(10)     # 数值行 → 进度条
    gap_bar_foot = dp(12)      # 进度条 → 脚注
    footer_size = dp(12)

    # 脚注：已有升级所需经验时显示 "已得 / 所需"，否则只显示已得经验
    if xp is None:
        footer_text = "经验数据不可用"
    elif xp_req is not None:
        try:
            footer_text = f"经验 {int(xp):,} / {int(xp_req):,}"
        except (TypeError, ValueError):
            footer_text = f"经验 {_fmt_int(xp)}"
    else:
        footer_text = f"经验 {_fmt_int(xp)}"

    # 块高 = 数值行 + 间距 + 进度条 + 间距 + 脚注行
    block_h = lv_size + gap_label_bar + bar_h + gap_bar_foot + footer_size
    block_top = py0 + (panel_h - block_h) / 2          # ← 矩形块垂直居中

    # 第 1 行:左「床战等级」标签,右等级数字。数据源是 player_levels(床战等级),
    # 经验进度用 xp/xpRequired;无等级数据时数字显示"—"、进度条只画轨道。
    _text(draw, (bar_left, block_top + lv_size / 2 - label_size / 2 - dp(2)), "床战等级", "regular",
          label_size, theme.text_dim)
    lv_text = "—" if lv is None else _fmt_int(lv)
    _text(draw, (bar_right, block_top), lv_text, "bold", lv_size, theme.accent, anchor="rt")

    # 第 2 行：经验进度条（不可用时只画空轨道）
    bar_y0 = block_top + lv_size + gap_label_bar
    _progress_bar(draw, (bar_left, bar_y0, bar_right, bar_y0 + bar_h), xp_frac, theme,
                  radius=bar_h // 2, track_w=bar_h, fill_w=bar_h)

    # 第 3 行：经验数值 / 升级进度
    _text(draw, (bar_left, bar_y0 + bar_h + gap_bar_foot), footer_text, "regular", footer_size,
          theme.text_dim, max_w=round(bar_right - bar_left))

    # ---------------- 四列紧凑指标 ----------------
    groups = build_groups(player_info)
    draw_stat_groups(canvas, draw, groups, content_left, panel_top + panel_h + gap,
                     H - dp(26), content_w, theme, dp)

    # ---------------- 品牌字：右下角 ----------------
    # 旧版品牌字挤在身份行右上角(与等级元信息互斥);现统一放右下角,不与内容抢位。
    _text(draw, (content_right, H - dp(8)), "TrystageBedwars", "regular", dp(12),
          theme.text_dim, anchor="rd")

    if output_path:
        canvas.convert("RGB").save(str(output_path))
    return canvas
