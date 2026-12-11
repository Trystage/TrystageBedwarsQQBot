# "/tbw stats <玩家名>" 大厅数据查询(大厅等级、经验、街机硬币、语言、Rank 礼物)。
# 与 bedwarsstats.py 分开:那边负责 Bedwars 卡片查询主流程,
# 这边做大厅域的数据整理与命令入口,便于单独测试,也避免主文件超长。
# 渲染复用 utils.lobby_card 的 MD3 卡片(与 Bedwars 卡片共用绘制组件)。

from utils.lobby_card import render_lobby_card
from modules.bedwarsstats import format_social_bilibili, get_player_data, normalize_rank, render_card_response, social_card_items


def _num(value) -> int:
    """数值统一按 int 处理(等级/经验/硬币余额均为整数意义);非数值兜底为 0。"""
    try:
        return int(float(value if value is not None else 0))
    except (TypeError, ValueError):
        return 0


def build_lobby_card_info(player_name: str, data: dict) -> dict:
    """由 get_player_data 返回的扁平化玩家 dict 整理出大厅卡片所需的中文字段(纯函数,无 IO)。

    data.level = 大厅等级(experience/lastlevel),data.economy.arcade = 街机硬币,
    data.language = 语言 locale,data.rankgift = Rank 礼物次数(sent/received/rank_sent)。
    """
    level = data.get("level") if isinstance(data.get("level"), dict) else {}
    economy = data.get("economy") if isinstance(data.get("economy"), dict) else {}
    rankgift = data.get("rankgift") if isinstance(data.get("rankgift"), dict) else {}

    plus_color = data.get("rankPlusColor")

    return {
        "玩家名": data.get("name") or player_name,
        "rank": normalize_rank(data),
        # rankPlusColor 透传:生效前缀「+」段颜色名(如 DARK_BLUE);API 在无 + 段时省略该键。
        "rankPlusColor": plus_color if isinstance(plus_color, str) else None,
        # 回复文本社交行:Bilibili 链接原样发出(QQ 自动识别 URL);无绑定则不追加。
        "社交": format_social_bilibili(data),
        # 卡片图片社交组:QQ/Hypixel/抖音 的 (key, 显示名, 值) 三元组(Bilibili 不在卡片)。
        "社交绑定": social_card_items(data),
        "大厅等级": _num(level.get("lastlevel")),
        "经验": _num(level.get("experience")),
        "街机硬币": _num(economy.get("arcade")),
        "语言": str(data.get("language") or "—"),
        "礼物送出": _num(rankgift.get("sent")),
        "礼物收到": _num(rankgift.get("received")),
        "礼物Rank送出": _num(rankgift.get("rank_sent")),
    }


async def handle_stats_query(message_text, user_id, group_id, message_type):
    """处理 "/tbw stats <玩家名>":生成大厅数据卡片图,返回 send_msg 响应结构。

    玩家名取第一个词(MC 名不含空格);缺名字或查不到玩家时返回提示文本。
    """
    try:
        parts = message_text[len("/tbw stats"):].strip().split()
        if not parts:
            message = "请在命令后附上玩家名,例如:/tbw stats k05"
        else:
            data = await get_player_data(parts[0])
            if not data:
                message = f"未找到玩家名为 {parts[0]} 的信息。"
            else:
                return render_card_response(
                    build_lobby_card_info(parts[0], data),
                    message_type, user_id, group_id, render_lobby_card, "lobby_stats",
                )
    except Exception as e:
        print(f"处理大厅数据查询时出错: {e}")
        message = f"处理大厅数据查询时出错: {e}"

    return {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": message
        }
    }
