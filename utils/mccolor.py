"""Minecraft 颜色码解析:把含 & 色码的文本渲染成游戏内同款颜色。
段位颜色表(stats_card 的 RANK_COLORS)是主要消费方。

色码格式为 &/§ + 单个字符:
    0-9, a-f  颜色(MC 1.16+ 调色板)
    r         重置(颜色回到"无色码",粗体清除)
    l         粗体
    o/n/m/k   斜体/下划线/删除线/乱码——渲染层暂无对应实现,忽略
颜色继承:色码之后的文本使用该颜色,直到下一个色码或重置出现。
玩家名在游戏内的颜色即前缀中最后生效的色码,渲染层用 last_color() 取用。
"""

from __future__ import annotations

# MC 色码 → hex(1.16+ 调色板)。
MC_COLORS = {
    "0": "#000000", "1": "#0000AA", "2": "#00AA00", "3": "#00AAAA",
    "4": "#AA0000", "5": "#AA00AA", "6": "#FFAA00", "7": "#AAAAAA",
    "8": "#555555", "9": "#5555FF", "a": "#55FF55", "b": "#55FFFF",
    "c": "#FF5555", "d": "#FF55FF", "e": "#FFFF55", "f": "#FFFFFF",
}

# Hypixel 风格颜色名 → & 色码(API 的 rankPlusColor 取值用此命名,如 DARK_BLUE/LIGHT_PURPLE)。
MC_COLOR_CODES_BY_NAME = {
    "BLACK": "0", "DARK_BLUE": "1", "DARK_GREEN": "2", "DARK_AQUA": "3", "DARK_RED": "4",
    "DARK_PURPLE": "5", "GOLD": "6", "GRAY": "7", "DARK_GRAY": "8", "BLUE": "9",
    "GREEN": "a", "AQUA": "b", "RED": "c", "LIGHT_PURPLE": "d", "YELLOW": "e", "WHITE": "f",
}


def color_code_for_name(name: str) -> str | None:
    """Hypixel 风格颜色名(大小写不敏感)→ & 色码;未知名字返回 None。"""
    return MC_COLOR_CODES_BY_NAME.get(str(name or "").upper())


_CODES = frozenset(MC_COLORS) | frozenset("rlonmk")
_MARKERS = "&§"


def _scan(text: str):
    """顺序产出 (可见字符或 None, 色码或 None);色码标记(&/§+字符)时可见字符为 None。"""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in _MARKERS and i + 1 < n and text[i + 1].lower() in _CODES:
            yield None, text[i + 1].lower()
            i += 2
        else:
            yield ch, None
            i += 1


def segments(text: str) -> list[tuple[str, str | None, bool]]:
    """按色码切换把文本切成 (可见文本, 颜色 hex 或 None, 是否粗体) 段。

    颜色 None 表示"尚未出现色码",渲染层回退主题色;
    不产生空文本段(纯色码切换不占宽度)。
    """
    out: list[tuple[str, str | None, bool]] = []
    buf: list[str] = []
    color: str | None = None
    bold = False
    for ch, code in _scan(text):
        if code is not None:
            if buf:
                out.append(("".join(buf), color, bold))
                buf = []
            if code == "r":
                color, bold = None, False
            elif code == "l":
                bold = True
            elif code in MC_COLORS:
                color = MC_COLORS[code]
            # o/n/m/k:渲染未实现,忽略
            continue
        buf.append(ch)
    if buf:
        out.append(("".join(buf), color, bold))
    return out


def plain(text: str) -> str:
    """去掉全部色码后的可见文本(判断前缀是否有可显示内容用)。"""
    return "".join(ch for ch, code in _scan(text) if code is None)


def last_color(text: str, default: str | None = None) -> str | None:
    """文本中最后生效的色码颜色(玩家名在游戏内的颜色即此);无色码时返回 default。"""
    color: str | None = None
    for _, code in _scan(text):
        if code is None:
            continue
        if code == "r":
            color = None
        elif code in MC_COLORS:
            color = MC_COLORS[code]
    return color if color is not None else default
