# "/tbw duel <玩家名>" 竞技场数据查询。
# 与 bedwarsstats.py 分开:那边负责 Bedwars 卡片查询主流程,
# 这边只做竞技场域的文本渲染与命令入口,便于单独测试,也避免主文件超长。

from modules.bedwarsstats import get_player_data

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


async def handle_duel_query(message_text, user_id, group_id, message_type):
    """处理 "/tbw duel <玩家名>":返回 send_msg 响应结构。

    玩家名取第一个词(MC 名不含空格);缺名字或查不到玩家时返回提示文本。
    """
    try:
        parts = message_text[len("/tbw duel"):].strip().split()
        if not parts:
            message = "请在命令后附上玩家名,例如:/tbw duel k05"
        else:
            data = await get_player_data(parts[0])
            if not data:
                message = f"未找到玩家名为 {parts[0]} 的信息。"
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
