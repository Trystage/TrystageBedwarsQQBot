"""竞技场数据卡片渲染(/tbw duels):MD3 仪表盘版式,与 Bedwars/大厅卡片共用绘制组件。

版式(自上而下、左角色右内容):
    身份行:段位 chip · 玩家名 ················· 语言
    ─────────────────────────────────────────────
    主指标面板:低版本胜场大字 + 高版本击杀大字
    ┌─ 对局 ──┐ ┌─ 战斗 ──┐ ┌─ 模式 ──┐ ┌─ 其他 ──┐
    │ 紧凑列表 │ │ 紧凑列表 │ │ 紧凑列表 │ │ 紧凑列表 │
    └─────────┘ └─────────┘ └─────────┘ └─────────┘

输入 dict 用与 Bedwars/大厅卡片一致的中文字段约定(玩家名/rank/语言/场次/
胜场/负场/击杀/死亡/LMS/Brackets/Sumo胜场/Juggernaut/Party胜场)。

绘制原语复用 utils.stats_card 与 utils.md3(公共逻辑沉淀,不复制粘贴);
其中下划线开头的构件是 stats_card 的内部工具,跨模块复用属有意为之。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from config import BACKGROUND_IMAGE
from utils.stats_card import (
    CHARACTER_REGION,
    StatGroup,
    StatItem,
    _blend,
    _fit_hero,
    _fmt_int,
    _fmt_ratio,
    _seed_color_from_hero,
    _text,
    _vertical_glow,
    build_identity_line,
    draw_stat_groups,
    resolve_theme,
)
from utils.md3 import (
    elevation_shadow,
    extract_seed_color,
    fit_text_size,
    load_font,
    rounded_rect,
    scheme_from_seed,
)


def _num(value) -> int:
    """竞技场统计按整数显示;非数值兜底为 0。"""
    try:
        return int(float(value if value is not None else 0))
    except (TypeError, ValueError):
        return 0


def build_arena_metrics(player_info: dict) -> dict:
    """把调用方整理好的中文字段 dict 变成版式用的中间结构。

    W/L 与 K/D 沿用 Bedwars 卡片口径:分母为 0 时显示占位符,不伪造比值。
    """
    fights = _num(player_info.get("场次"))
    wins = _num(player_info.get("胜场"))
    losses = _num(player_info.get("负场"))
    kills = _num(player_info.get("击杀"))
    deaths = _num(player_info.get("死亡"))
    return {
        "fights": fights, "wins": wins, "losses": losses,
        "kills": kills, "deaths": deaths,
        "wl": _fmt_ratio(wins, losses),
        "kd": _fmt_ratio(kills, deaths),
        "lang": str(player_info.get("语言") or "—"),
        "lms": _num(player_info.get("LMS")),
        "brackets": _num(player_info.get("Brackets")),
        "sumo_wins": _num(player_info.get("Sumo胜场")),
        "juggernaut": _num(player_info.get("Juggernaut")),
        "party_wins": _num(player_info.get("Party胜场")),
    }


def build_arena_groups(m: dict) -> list[StatGroup]:
    """主面板下方的紧凑指标列:Duels 一列,Practice 七项拆三列。"""
    return [
        StatGroup("对局", (
            StatItem("fights", "场次", _fmt_int(m["fights"])),
            StatItem("wins", "胜场", _fmt_int(m["wins"])),
            StatItem("losses", "负场", _fmt_int(m["losses"])),
            StatItem("wl", "W/L", m["wl"]),
        )),
        StatGroup("战斗", (
            StatItem("kills", "击杀", _fmt_int(m["kills"])),
            StatItem("deaths", "死亡", _fmt_int(m["deaths"])),
            StatItem("kd", "K/D", m["kd"]),
        )),
        StatGroup("模式", (
            StatItem("lms", "LMS", _fmt_int(m["lms"])),
            StatItem("brackets", "Brackets", _fmt_int(m["brackets"])),
            StatItem("sumo", "Sumo胜场", _fmt_int(m["sumo_wins"])),
        )),
        StatGroup("其他", (
            StatItem("juggernaut", "Juggernaut", _fmt_int(m["juggernaut"])),
            StatItem("party", "Party胜场", _fmt_int(m["party_wins"])),
        )),
    ]


def render_arena_card(
    player_info: dict,
    background_image_path: str | Path = BACKGROUND_IMAGE,
    output_path: str | Path | None = None,
    dark: bool = False,
    seed_color: str | None = None,
    canvas_size: tuple[int, int] = (1000, 560),
) -> Image.Image:
    """渲染竞技场数据卡。"""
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

    # ---------------- 角色:左下角 ----------------
    hero = _fit_hero(round(W * 0.26), H - dp(40), background_path)
    hero_w = hero.width if hero else 0
    if hero is not None:
        canvas.alpha_composite(hero, (dp(8), H - hero.height - dp(8)))
        draw = ImageDraw.Draw(canvas)

    content_left = margin + (hero_w + dp(10) if hero else 0) + dp(22)
    content_right = W - margin
    content_w = content_right - content_left

    m = build_arena_metrics(player_info)

    # ---------------- 身份行 ----------------
    head_top = dp(28)
    head_h = dp(46)
    name = str(player_info.get("玩家名") or "Unknown")
    meta = f"语言 {m['lang']}"
    meta_size = dp(15)
    meta_w = load_font("regular", meta_size).getlength(meta)
    _text(draw, (content_right, head_top + head_h / 2), meta, "regular", meta_size,
          theme.text_dim, anchor="rm")

    # 身份行:段位与玩家名一行(三卡共用构件),无背景框,整行同字号同字体。
    line_max = (content_right - dp(16) - meta_w) - content_left
    build_identity_line(player_info, name, draw, content_left, head_top + head_h / 2,
                        theme, dp, line_max)

    div_y = head_top + head_h + dp(4)
    draw.line((content_left, div_y, content_right, div_y), fill=theme.divider, width=max(1, dp(1)))

    # ---------------- 主指标面板:低版本胜场 + 高版本击杀 ----------------
    panel_top = div_y + dp(18)
    panel_h = dp(132)
    panel_rect = (content_left, panel_top, content_right, panel_top + panel_h)
    elevation_shadow(canvas, panel_rect, radius=dp(24), blur=dp(18),
                     opacity=theme.shadow_opacity, offset=(0, dp(3)))
    draw = ImageDraw.Draw(canvas)
    rounded_rect(draw, panel_rect, radius=dp(24), fill=theme.panel)

    px0, py0, px1, py1 = panel_rect
    inner = dp(22)
    label_size = dp(13)
    gap_label_value = dp(6)

    # 左侧:低版本竞技场胜场。标签与数字组成一个块,整块在面板高度内垂直居中
    # (与 Bedwars/大厅卡片「矩形块 + 垂直居中」的设计语言一致)。
    wins_text = _fmt_int(m["wins"])
    wins_size = fit_text_size(wins_text, "bold", round((px1 - px0) * 0.42), dp(48), dp(18))
    block_h = label_size + gap_label_value + wins_size
    block_top = py0 + (panel_h - block_h) / 2
    _text(draw, (px0 + inner, block_top), "低版本胜场", "regular", label_size, theme.text_dim)
    _text(draw, (px0 + inner, block_top + label_size + gap_label_value), wins_text, "bold",
          wins_size, theme.text)

    # 右侧:高版本竞技场击杀。与左侧同「标签 + 大字」约定,主色强调;
    # 两个域的招牌数字并列,细节数值由下方紧凑列承载。
    right_left = px0 + round((px1 - px0) * 0.52)
    right_right = px1 - inner
    kills_text = _fmt_int(m["kills"])
    kills_size = fit_text_size(kills_text, "bold", round(right_right - right_left), dp(48), dp(18))
    kills_block_h = label_size + gap_label_value + kills_size
    kills_top = py0 + (panel_h - kills_block_h) / 2
    _text(draw, (right_left, kills_top), "高版本击杀", "regular", label_size, theme.text_dim)
    _text(draw, (right_left, kills_top + label_size + gap_label_value), kills_text, "bold",
          kills_size, theme.accent)

    # ---------------- 紧凑指标列 ----------------
    groups = build_arena_groups(m)
    draw_stat_groups(canvas, draw, groups, content_left, panel_top + panel_h + gap,
                     H - dp(26), content_w, theme, dp)

    # ---------------- 品牌字:右下角 ----------------
    # 与 Bedwars/大厅卡片保持家族一致:品牌字统一放右下角,不与内容抢位。
    _text(draw, (content_right, H - dp(8)), "TrystageBedwars", "regular", dp(12),
          theme.text_dim, anchor="rd")

    if output_path:
        canvas.convert("RGB").save(str(output_path))
    return canvas
