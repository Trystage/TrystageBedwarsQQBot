# "/tbw duels <玩家名>" 竞技场数据查询(兼容旧写法 "/tbw duel")。
# 与 bedwarsstats.py 分开:那边负责 Bedwars 卡片查询主流程,
# 这边做竞技场域的数据整理与命令入口;渲染复用 utils.arena_card 的 MD3
# 卡片(与 Bedwars/大厅卡片共用绘制组件),便于单独测试,也避免主文件超长。

from utils.arena_card import render_arena_card
from modules.bedwarsstats import get_player_data, normalize_rank, render_card_response

# 高版本竞技场(Practice)统计项 [API 键, 显示名];低版本竞技场(Duels)固定三项。
# 没有通行中文叫法的项保留原键名,避免误译。
_PRACTICE_FIELDS = [
    ("kills", "击杀"),
    ("deaths", "死亡"),
    ("lms", "LMS"),
    ("brackets", "Brackets"),
    ("sumo_wins", "Sumo胜场"),
    ("juggernaut", "Juggernaut"),
    ("party_vs_party_wins", "Party胜场"),
]


def _num(value) -> int:
    """统计值统一按 int 处理(API 无数据时默认 0);非数值兜底为 0。"""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def build_duel_report(player_name: str, data: dict) -> str:
    """由 get_player_data 返回的扁平化玩家 dict 生成竞技场文本报告。

    data.stats.Duels = 低版本竞技场(fights/wins/losses),
    data.stats.Practice = 高版本竞技场(击杀/死亡等 7 项);两边都无记录时返回提示。
    """
    display = data.get("name") or player_name
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    duels = stats.get("Duels") if isinstance(stats.get("Duels"), dict) else {}
    practice = stats.get("Practice") if isinstance(stats.get("Practice"), dict) else {}

    fights, wins, losses = _num(duels.get("fights")), _num(duels.get("wins")), _num(duels.get("losses"))
    practice_vals = {key: _num(practice.get(key)) for key, _ in _PRACTICE_FIELDS}
    has_practice = any(practice_vals.values())

    if fights == 0 and not has_practice:
        return f"玩家 {display} 暂无竞技场记录。"

    lines = [f"玩家 {display} 的竞技场数据:"]

    if fights > 0:
        lines.append(
            f"▶ 低版本竞技场 (Duels):场次 {fights} | 胜场 {wins} | 负场 {losses}"
            f" | W/L {wins / (losses if losses else 1):.2f}"
        )

    if has_practice:
        detail = " | ".join(f"{zh} {practice_vals[key]}" for key, zh in _PRACTICE_FIELDS)
        lines.append(f"▶ 高版本竞技场 (Practice):{detail}")

    return "\n".join(lines)


def _has_arena_records(data: dict) -> bool:
    """两边是否有任一竞技场记录:Duels 场次 > 0,或 Practice 任一项非零。"""
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    duels = stats.get("Duels") if isinstance(stats.get("Duels"), dict) else {}
    practice = stats.get("Practice") if isinstance(stats.get("Practice"), dict) else {}
    if _num(duels.get("fights")) > 0:
        return True
    return any(_num(practice.get(key)) for key, _ in _PRACTICE_FIELDS)


def build_arena_card_info(player_name: str, data: dict) -> dict:
    """由 get_player_data 返回的扁平化玩家 dict 整理出竞技场卡片所需的中文字段(纯函数,无 IO)。

    字段约定与大厅/Bedwars 卡片一致;高版本竞技场七项按 _PRACTICE_FIELDS
    的中文显示名落键,卡片渲染层直接按中文名读取。
    """
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    duels = stats.get("Duels") if isinstance(stats.get("Duels"), dict) else {}
    practice = stats.get("Practice") if isinstance(stats.get("Practice"), dict) else {}

    plus_color = data.get("rankPlusColor")
    info = {
        "玩家名": data.get("name") or player_name,
        "rank": normalize_rank(data),
        "语言": str(data.get("language") or "—"),
        "场次": _num(duels.get("fights")),
        "胜场": _num(duels.get("wins")),
        "负场": _num(duels.get("losses")),
        # rankPlusColor 透传:生效前缀「+」段颜色名(如 DARK_BLUE);API 在无 + 段时省略该键。
        "rankPlusColor": plus_color if isinstance(plus_color, str) else None,
    }
    for key, zh in _PRACTICE_FIELDS:
        info[zh] = _num(practice.get(key))
    return info


async def handle_duel_query(message_text, user_id, group_id, message_type):
    """处理 "/tbw duels <玩家名>"(兼容旧写法 "/tbw duel"):生成竞技场数据卡片图,返回 send_msg 响应结构。

    玩家名取第一个词(MC 名不含空格);缺名字或查不到玩家时返回提示文本。
    """
    try:
        # 先匹配长的 "duels":它是短前缀 "/tbw duel" 的超集,
        # 若统一按短前缀切,复数写法会残留一个 "s" 混进玩家名。
        if message_text.startswith("/tbw duels"):
            rest = message_text[len("/tbw duels"):]
        else:
            rest = message_text[len("/tbw duel"):]

        parts = rest.strip().split()
        if not parts:
            message = "请在命令后附上玩家名,例如:/tbw duels k05"
        else:
            data = await get_player_data(parts[0])
            if not data:
                message = f"未找到玩家名为 {parts[0]} 的信息。"
            elif _has_arena_records(data):
                # 有记录出卡片(与 Bedwars/大厅卡片同族,共用绘制组件);
                # 无记录仍回文本提示(build_duel_report 会给出"暂无竞技场记录")。
                return render_card_response(
                    build_arena_card_info(parts[0], data),
                    message_type, user_id, group_id, render_arena_card, "duel_stats",
                )
            else:
                message = build_duel_report(parts[0], data)
    except Exception as e:
        print(f"处理竞技场查询时出错: {e}")
        message = f"处理竞技场查询时出错: {e}"

    return {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": message
        }
    }
