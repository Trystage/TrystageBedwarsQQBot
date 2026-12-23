"""高版本竞技场(Practice)数据卡片渲染(/tbw practice):MD3 仪表盘版式,与 Bedwars/大厅/竞技场卡片共用绘制组件。

高/低版本竞技场完全是两个东西:低版本(Duels)由 utils/arena_card.py 渲染。
LMS/Brackets/Sumo/Juggernaut/Party 等死模式列全表为零,不再渲染。

版式(自上而下、左角色右内容):
    身份行:段位 chip · 玩家名 ················· 语言
    ─────────────────────────────────────────────
    主指标面板:击杀大字 · 死亡大字 · K/D 比值

输入 dict 用与其他卡片一致的中文字段约定(玩家名/rank/语言/击杀/死亡)。

绘制原语复用 utils.stats_card 与 utils.md3(公共逻辑沉淀,不复制粘贴);
其中下划线开头的构件是 stats_card 的内部工具,跨模块复用属有意为之。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from config import BACKGROUND_IMAGE
from utils.stats_card import (
    CHARACTER_REGION,
    _blend,
    _fit_hero,
    _fmt_int,
    _fmt_ratio,
    _seed_color_from_hero,
    _text,
    _vertical_glow,
    build_identity_line,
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
    """统计按整数显示;非数值兜底为 0。"""
    try:
        return int(float(value if value is not None else 0))
    except (TypeError, ValueError):
        return 0


def build_practice_metrics(player_info: dict) -> dict:
    """把调用方整理好的中文字段 dict 变成版式用的中间结构。

    K/D 沿用 Bedwars 卡片口径:分母为 0 时显示占位符,不伪造比值。
    """
    kills = _num(player_info.get("击杀"))
    deaths = _num(player_info.get("死亡"))
    return {
        "kills": kills, "deaths": deaths,
        "kd": _fmt_ratio(kills, deaths),
        "lang": str(player_info.get("语言") or "—"),
    }


def render_practice_card(
    player_info: dict,
    background_image_path: str | Path = BACKGROUND_IMAGE,
    output_path: str | Path | None = None,
    dark: bool = False,
    seed_color: str | None = None,
    canvas_size: tuple[int, int] = (1000, 560),
) -> Image.Image:
    """渲染高版本竞技场数据卡。"""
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

    # ---------------- 角色:左下角 ----------------
    hero = _fit_hero(round(W * 0.26), H - dp(40), background_path)
    hero_w = hero.width if hero else 0
    if hero is not None:
        canvas.alpha_composite(hero, (dp(8), H - hero.height - dp(8)))
        draw = ImageDraw.Draw(canvas)

    content_left = margin + (hero_w + dp(10) if hero else 0) + dp(22)
    content_right = W - margin

    m = build_practice_metrics(player_info)

    # ---------------- 身份行 ----------------
    head_top = dp(28)
    head_h = dp(46)
    name = str(player_info.get("玩家名") or "Unknown")
    meta = f"语言 {m['lang']}"
    meta_size = dp(15)
    meta_w = load_font("regular", meta_size).getlength(meta)
    _text(draw, (content_right, head_top + head_h / 2), meta, "regular", meta_size,
          theme.text_dim, anchor="rm")

    # 身份行:段位与玩家名一行(卡片族共用构件),无背景框,整行同字号同字体。
    line_max = (content_right - dp(16) - meta_w) - content_left
    build_identity_line(player_info, name, draw, content_left, head_top + head_h / 2,
                        theme, dp, line_max)

    div_y = head_top + head_h + dp(4)
    draw.line((content_left, div_y, content_right, div_y), fill=theme.divider, width=max(1, dp(1)))

    # ---------------- 主指标面板:击杀 · 死亡 · K/D ----------------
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
    panel_w = px1 - px0

    def draw_block(frac_left: float, frac_right: float, label: str, value: str,
                   max_size: int, color: str) -> None:
        """面板内一个「标签 + 大字」块,在面板高度内垂直居中(家族设计语言)。"""
        left = px0 + round(panel_w * frac_left)
        right = px0 + round(panel_w * frac_right)
        size = fit_text_size(value, "bold", max(1, right - left), max_size, dp(18))
        block_h = label_size + gap_label_value + size
        top = py0 + (panel_h - block_h) / 2
        _text(draw, (left, top), label, "regular", label_size, theme.text_dim)
        _text(draw, (left, top + label_size + gap_label_value), value, "bold", size, color)

    draw_block(0.0, 0.34, "击杀", _fmt_int(m["kills"]), dp(48), theme.text)
    draw_block(0.37, 0.67, "死亡", _fmt_int(m["deaths"]), dp(48), theme.text)
    draw_block(0.70, 1.0 - inner / panel_w, "K/D", m["kd"], dp(36), theme.accent)

    # ---------------- 品牌字:右下角 ----------------
    # 与 Bedwars/大厅卡片保持家族一致:品牌字统一放右下角,不与内容抢位。
    _text(draw, (content_right, H - dp(8)), "TrystageBedwars", "regular", dp(12),
          theme.text_dim, anchor="rd")

    if output_path:
        canvas.convert("RGB").save(str(output_path))
    return canvas