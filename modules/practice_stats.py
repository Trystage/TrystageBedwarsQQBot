# "/tbw practice <玩家名>" 高版本竞技场(Practice)数据查询(兼容短写法 "/tbw prac")。
# 高/低版本竞技场完全是两个东西:低版本(Duels)由 arena_stats.py 负责,分开处理;
# LMS/Brackets/Sumo/Juggernaut/Party 等模式列全表为零(死模式),不再展示。

from modules.bedwarsstats import get_player_data, normalize_rank, render_card_response
from utils.practice_card import render_practice_card


def _num(value) -> int:
    """统计统一按 int 处理(API 无数据时默认 0);非数值兜底为 0。"""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def build_practice_card_info(player_name: str, data: dict) -> dict:
    """由 get_player_data 返回的扁平化玩家 dict 整理出高版本竞技场卡片所需的中文字段(纯函数,无 IO)。"""
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    practice = stats.get("Practice") if isinstance(stats.get("Practice"), dict) else {}

    plus_color = data.get("rankPlusColor")
    return {
        "玩家名": data.get("name") or player_name,
        "rank": normalize_rank(data),
        "语言": str(data.get("language") or "—"),
        "击杀": _num(practice.get("kills")),
        "死亡": _num(practice.get("deaths")),
        # rankPlusColor 透传:生效前缀「+」段颜色名(如 DARK_BLUE);API 在无 + 段时省略该键。
        "rankPlusColor": plus_color if isinstance(plus_color, str) else None,
    }


def _has_practice_records(data: dict) -> bool:
    """高版本竞技场是否有记录:击杀或死亡非零(模式列全表为零,不作判据)。"""
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    practice = stats.get("Practice") if isinstance(stats.get("Practice"), dict) else {}
    return _num(practice.get("kills")) > 0 or _num(practice.get("deaths")) > 0


async def handle_practice_query(message_text, user_id, group_id, message_type):
    """处理 "/tbw practice <玩家名>"(兼容短写法 "/tbw prac"):生成高版本竞技场数据卡片图,返回 send_msg 响应结构。

    玩家名取第一个词(MC 名不含空格);缺名字或查不到玩家时返回提示文本。
    """
    try:
        # 先匹配长的 "practice":它是短前缀 "/tbw prac" 的超集,
        # 若统一按短前缀切,完整写法会残留 "tice" 混进玩家名。
        if message_text.startswith("/tbw practice"):
            rest = message_text[len("/tbw practice"):]
        else:
            rest = message_text[len("/tbw prac"):]

        parts = rest.strip().split()
        if not parts:
            message = "请在命令后附上玩家名,例如:/tbw practice k05"
        else:
            data = await get_player_data(parts[0])
            if not data:
                message = f"未找到玩家名为 {parts[0]} 的信息。"
            elif _has_practice_records(data):
                # 有记录出卡片(与其余卡片同族,共用绘制组件);无记录回文本提示。
                return render_card_response(
                    build_practice_card_info(parts[0], data),
                    message_type, user_id, group_id, render_practice_card, "practice_stats",
                )
            else:
                message = f"玩家 {data.get('name') or parts[0]} 暂无高版本竞技场记录。"
    except Exception as e:
        print(f"处理高版本竞技场查询时出错: {e}")
        message = f"处理高版本竞技场查询时出错: {e}"

    return {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": message
        }
    }