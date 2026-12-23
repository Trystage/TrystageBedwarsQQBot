# "/tbw bw <玩家名> [模式]" 的模式查询支撑:模式解析与卡片数据整理。
# 与 bedwarsstats.py 分开:那边负责 API 请求与卡片查询主流程,
# 这边只做纯格式化(无 IO),便于单独测试,也避免主文件超长。

# [API 组键前缀, 显示名];顺序与 API 响应 GROUPS(eight_one→ranked)一致
_MODE_LABELS = [
    ("eight_one", "单人局"),
    ("four_four", "4v4v4v4"),
    ("two_two", "2v2"),
    ("eight_one_xp", "单人局 XP"),
    ("four_four_xp", "4v4v4v4 XP"),
    ("ranked", "Ranked"),
]

_MODE_LABEL_MAP = dict(_MODE_LABELS)

# 基础模式别名 → API 组键前缀(玩家侧叫法:4s 即 4v4v4v4,duel 即 2v2)。
# 经验版只有 solo 与 4s 存在(xp 组);2v2/ranked 没有 _xp 组。
_MODE_ALIASES = {
    "solo": "eight_one",
    "4s": "four_four",
    "4v4v4v4": "four_four",
    "2v2": "two_two",
    "duel": "two_two",
    "ranked": "ranked",
}

# 经验后缀候选(按长度降序,避免 "xxp" 被误拆成 "x" + "xp")
_XP_SUFFIXES = ("xpxp", "xxp", "xp", "x")

MODE_OPTIONS_HINT = "可选:solo、4s/4v4v4v4、2v2/duel、ranked,以及 solo/4s 的经验版(模式后加 xp,如:solo xp)"

# 卡片左上角模式标签的玩家侧叫法:与 _MODE_ALIASES 的输入风格一致,不用内部显示名
_MODE_DISPLAY = {
    "eight_one": "Solo",
    "four_four": "4v4v4v4",
    "two_two": "2v2",
    "ranked": "Ranked",
}


def resolve_mode(token: str):
    """把用户输入的模式解析成 (API 组键前缀, 显示名);无法识别时返回 (None, None)。

    输入先去空格并转小写(兼容 "solo xp" 这类分词写法),再剥掉经验后缀
    (xp/xpxp/xxp/x)映射到基础模式;剥掉了后缀就取 _xp 组前缀。
    """
    raw = token.replace(" ", "").lower()
    variant = False

    for suf in _XP_SUFFIXES:
        if raw.endswith(suf) and raw[: -len(suf)] in _MODE_ALIASES:
            raw = raw[: -len(suf)]
            variant = True
            break

    prefix = _MODE_ALIASES.get(raw)
    if prefix is None:
        return None, None

    if variant:
        prefix = f"{prefix}_xp"

    return prefix, _MODE_LABEL_MAP.get(prefix, prefix)


def mode_corner_label(prefix: str) -> str:
    """生成卡片左上角的模式标签,如「Solo模式」「Solo XP模式」「4v4v4v4模式」。"""
    is_xp = prefix.endswith("_xp")
    base = prefix[:-3] if is_xp else prefix
    display = _MODE_DISPLAY.get(base, _MODE_LABEL_MAP.get(prefix, prefix))
    return f"{display}{' XP' if is_xp else ''}模式"


def overlay_mode_stats(card_info: dict, data: dict, prefix: str) -> dict:
    """在卡片中文字段 dict 的副本上覆盖单模式的计数值(纯函数,无 IO)。

    卡片的主指标与四列列表都由 stats_card.build_metrics 从计数字段重算,
    所以只需覆盖 8 个计数键;W/L、K/D 等比率是派生量,无需单独处理。
    """
    out = dict(card_info)

    def val(key: str):
        return data.get(f"{prefix}_{key}_bedwars") or 0

    out["胜场"] = val("wins")
    out["败场"] = val("losses")
    out["击杀"] = val("kills")
    out["死亡"] = val("deaths")
    out["FK"] = val("final_kills")
    out["FD"] = val("final_deaths")
    out["拆床"] = val("beds_broken")
    out["场次"] = val("games_played")
    return out
