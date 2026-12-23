"""大厅数据卡片渲染(/tbw stats):MD3 仪表盘版式,与 Bedwars 卡片共用绘制组件。

版式(自上而下、左角色右内容):
    身份行:段位 chip · 玩家名 ················· 语言
    ─────────────────────────────────────────────
    主指标面板:大厅等级大字 + 经验数值
    ┌─ 经济 ──┐ ┌─ Rank 礼物 ──┐ ┌─ 社交绑定 ──┐
    │ 紧凑列表 │ │ 紧凑列表      │ │ QQ/Hypixel/抖音 │(有绑定才加组)
    └─────────┘ └──────────────┘ └────────────┘

输入 dict 用与 Bedwars 卡片一致的中文字段约定(玩家名/rank/大厅等级/经验/
街机硬币/语言/礼物送出/礼物收到/礼物Rank送出/社交绑定)。
社交绑定不进卡片:Bilibili 链接随回复文本发送(render_card_response 追加)。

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
    """等级/经验/硬币按整数显示;非数值兜底为 0。"""
    try:
        return int(float(value if value is not None else 0))
    except (TypeError, ValueError):
        return 0


def build_lobby_metrics(player_info: dict) -> dict:
    """把调用方整理好的中文字段 dict 变成版式用的中间结构。"""
    return {
        "level": _num(player_info.get("大厅等级")),
        "xp": _num(player_info.get("经验")),
        "coins": _num(player_info.get("街机硬币")),
        "lang": str(player_info.get("语言") or "—"),
        "gift_sent": _num(player_info.get("礼物送出")),
        "gift_received": _num(player_info.get("礼物收到")),
        "gift_rank_sent": _num(player_info.get("礼物Rank送出")),
        "social": list(player_info.get("社交绑定") or []),
    }


def build_lobby_groups(m: dict) -> list[StatGroup]:
    """仪表盘右侧的紧凑指标列表。"""
    groups = [
        StatGroup("经济", (
            StatItem("coins", "街机硬币", _fmt_int(m["coins"])),
        )),
        StatGroup("Rank 礼物", (
            StatItem("sent", "送出", _fmt_int(m["gift_sent"])),
            StatItem("received", "收到", _fmt_int(m["gift_received"])),
            StatItem("rank_sent", "Rank 送出", _fmt_int(m["gift_rank_sent"])),
        )),
    ]
    # 社交绑定(QQ/Hypixel/抖音)单独成组;Bilibili 走回复文本,不在卡片里。
    # 无绑定时不加组(版式保持两列)。
    if m.get("social"):
        groups.append(StatGroup("社交绑定",
                                tuple(StatItem(key, label, value) for key, label, value in m["social"])))
    return groups


def render_lobby_card(
    player_info: dict,
    background_image_path: str | Path = BACKGROUND_IMAGE,
    output_path: str | Path | None = None,
    dark: bool = False,
    seed_color: str | None = None,
    canvas_size: tuple[int, int] = (1000, 560),
) -> Image.Image:
    """渲染大厅数据卡。"""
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

    m = build_lobby_metrics(player_info)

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

    # ---------------- 主指标面板:大厅等级 + 经验 ----------------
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

    # 左侧:大厅等级。标签与数字组成一个块,整块在面板高度内垂直居中
    # (与 Bedwars 卡片"矩形块 + 垂直居中"的设计语言一致)。
    level_text = _fmt_int(m["level"])
    level_size = fit_text_size(level_text, "bold", round((px1 - px0) * 0.42), dp(48), dp(18))
    block_h = label_size + gap_label_value + level_size
    block_top = py0 + (panel_h - block_h) / 2
    _text(draw, (px0 + inner, block_top), "大厅等级", "regular", label_size, theme.text_dim)
    _text(draw, (px0 + inner, block_top + label_size + gap_label_value), level_text, "bold",
          level_size, theme.text)

    # 右侧:经验数值。大厅等级数据源没有"升级所需经验",画不出比例,
    # 故只列数值、不画进度条,避免伪造进度。
    right_left = px0 + round((px1 - px0) * 0.52)
    right_right = px1 - inner
    xp_text = _fmt_int(m["xp"])
    xp_size = fit_text_size(xp_text, "bold", round(right_right - right_left), dp(26), dp(13))
    xp_block_h = label_size + gap_label_value + xp_size
    xp_top = py0 + (panel_h - xp_block_h) / 2
    _text(draw, (right_left, xp_top), "经验", "regular", label_size, theme.text_dim)
    _text(draw, (right_left, xp_top + label_size + gap_label_value), xp_text, "bold",
          xp_size, theme.accent)

    # ---------------- 紧凑指标列 ----------------
    groups = build_lobby_groups(m)
    draw_stat_groups(canvas, draw, groups, content_left, panel_top + panel_h + gap,
                     H - dp(26), content_w, theme, dp)

    # ---------------- 品牌字:右下角 ----------------
    # 与 Bedwars 卡片保持家族一致:品牌字统一放右下角,不与内容抢位。
    _text(draw, (content_right, H - dp(8)), "TrystageBedwars", "regular", dp(12),
          theme.text_dim, anchor="rd")

    if output_path:
        canvas.convert("RGB").save(str(output_path))
    return canvas
