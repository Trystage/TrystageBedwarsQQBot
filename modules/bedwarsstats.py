import os
import uuid
from urllib.parse import quote

import aiohttp

from config import CACHE_DIR, API_KEY_FILE, BACKGROUND_IMAGE, API_BASE_URL
from utils.stats_card import render_stats_card
from modules.mode_stats import MODE_OPTIONS_HINT, mode_corner_label, overlay_mode_stats, resolve_mode


# 读取API密钥
def load_api_key():
    try:
        # API_KEY_FILE 本身已是 Path（config 中用 RESOURCE_DIR / "key" 拼好），
        # 不能再用 os.path.join 套一层，否则会拼出 "resource\C:\...\resource\key"。
        with open(API_KEY_FILE, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        print(f"警告: {API_KEY_FILE} 文件不存在，请创建该文件并填入您的API密钥。")
        return None
    except Exception as e:
        print(f"读取API密钥时出错: {e}")
        return None


API_KEY = load_api_key()


def _pick(data: dict, *keys, default=None):
    """按顺序尝试多个候选字段名，返回第一个有值的。

    API 未公开确切字段名，用这种方式兼容不同命名而不必猜测。
    """
    for k in keys:
        if isinstance(data, dict) and k in data:
            v = data[k]
            if v is not None and v != "":
                return v
    return default


# 经验类字段可能被放在这些嵌套位置下
_NESTED_CONTAINERS = ("stats", "Bedwars", "bedwars", "player_stats", "data")


def _find_player_value(player_info: dict, *keys, default=None):
    """在 player 对象里查找字段：先查顶层，再查常见嵌套容器。

    API 返回形如 {"player": {..., "stats": {"Bedwars": {...}}}}，
    不同字段可能落在任意一层，这里统一兜住。
    """
    found = _pick(player_info, *keys)
    if found is not None:
        return found

    seen = set()
    queue = [player_info]
    while queue:
        node = queue.pop(0)
        if not isinstance(node, dict) or id(node) in seen:
            continue
        seen.add(id(node))
        for container in _NESTED_CONTAINERS:
            child = node.get(container)
            if isinstance(child, dict):
                hit = _pick(child, *keys)
                if hit is not None:
                    return hit
                queue.append(child)
    return default


async def get_player_data(player_name: str) -> dict:
    # 从API获取玩家信息
    if not API_KEY:
        print("未配置API密钥,无法查询。")
        return None

    # URL 编码,防止玩家名/密钥中的特殊字符(空格、&等)破坏查询串
    url = f"{API_BASE_URL}?name={quote(player_name)}&key={quote(API_KEY)}"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 403:
                    print("API密钥无效，请检查key文件中的API密钥是否正确。")
                    return None
                elif response.status != 200:
                    print(f"API请求失败，状态码: {response.status}")
                    return None

                player_data = await response.json()

                # 检查API响应是否包含必要的数据
                if not player_data or 'player' not in player_data:
                    print("响应数据不包含'player'字段")
                    return None

                # 从player字段中提取数据
                player_info = player_data['player']
                # 玩家不存在时 API 返回 player:null(success:false);统一按"未找到"处理,
                # 否则后续 `'stats' in None` 会抛 TypeError 被外层吞成"请求异常"
                if not isinstance(player_info, dict):
                    print(f"玩家 {player_name} 不存在或查询失败")
                    return None

                # 提取Bedwars统计数据
                if 'stats' in player_info and 'Bedwars' in player_info['stats']:
                    bedwars_stats = player_info['stats']['Bedwars']
                    # 将Bedwars统计数据合并到player_info中
                    player_info.update(bedwars_stats)

                # name/rank/packageRank:对齐格式在 player 内(已在 player_info 上);
                # 旧格式在顶层,双位置兜底(or 同时兜住"键缺失"与"值为 null"两种情况)
                player_info['name'] = player_info.get('name') or player_data.get('name') or player_name
                player_info['rank'] = player_info.get('rank') or player_data.get('rank') or 'default'
                player_info['packageRank'] = player_info.get('packageRank') or player_data.get('packageRank') or 'default'

                return player_info
    except Exception as e:
        print(f"API请求异常: {e}")
        return None


def normalize_rank(data: dict) -> str:
    """段位归一化:优先 rank,为 default 时用 packageRank 兜底;统一去掉分隔符并转小写。

    Bedwars 卡片与大厅卡片共用同一口径,避免两处各写一套。
    """
    rank = data.get("rank") or "default"
    package_rank = data.get("packageRank") or "default"
    chosen = rank if rank != "default" else package_rank
    # 原实现先 upper() 再 lower(),净效果等价于直接 lower(),这里简化
    return chosen.replace("_PLUS", "+").replace("_", "").lower()


def build_player_card_info(player_name: str, data: dict) -> dict:
    """把 get_player_data 的扁平化响应整理成卡片渲染所需的中文字段 dict(纯函数,无 IO)。

    全局卡片与模式卡片共用:模式卡片在其结果上覆盖单模式数值(overlay_mode_stats)。
    """
    name = data.get("name") or player_name
    wins = data.get("wins_bedwars", 0)
    looses = data.get("losses_bedwars", 0)
    kills = data.get("kills_bedwars", 0)
    deaths = data.get("deaths_bedwars", 0)
    final_kills = data.get("final_kills_bedwars", 0)
    final_deaths = data.get("final_deaths_bedwars", 0)
    beds_destroyed = data.get("beds_broken_bedwars", 0)
    games_played = data.get("games_played_bedwars", 0)

    # 等级与经验:床战等级数据源 player.bedwarsLevel = {level, xp, xpRequired}(player_levels 表)。
    # xpRequired=升级所需经验;无行时 API 回全 0,渲染层按「等级≤0 视为无数据」规则显示"—",
    # 不会显示假的 0 或伪造比例。大厅等级(player.level)由大厅卡片单独消费,不在本卡展示。
    bw_level_obj = data.get("bedwarsLevel")
    if isinstance(bw_level_obj, dict):
        level = bw_level_obj.get("level")
        xp = bw_level_obj.get("xp")
        xp_required = bw_level_obj.get("xpRequired")
        level_progress = None
    else:
        # 其他数据源的宽容匹配兜底:先按精确名,再按常见变体,
        # 最后在常见的嵌套位置里递归找一遍。取不到时返回 None,渲染层不会显示假的 0。
        level = _find_player_value(data, "level", "bedwars_level", "bw_level", "BedwarsLevel", "等级")
        xp = _find_player_value(data, "xp", "XP", "experience", "bedwars_experience", "total_xp", "经验")
        xp_required = _find_player_value(
            data, "/req", "req", "xp_required", "xp_req", "xpReq", "next_level_xp",
            "level_xp", "required_xp", "next_xp", "升级所需经验",
        )
        level_progress = _find_player_value(data, "level_progress", "levelProgress", "progress", "xp_progress")

    # 连胜：API 的 stats.Bedwars.winstreak 即总连胜（小写键）；win_streak 仅作兼容兜底。
    win_streak = _find_player_value(data, "winstreak", "win_streak", "ws", "连胜")

    lang = _find_player_value(data, "language", "lang", "locale", "语言")
    iso = str(lang) if lang not in (None, "") else "—"

    plus_color = data.get("rankPlusColor")

    return {
        "玩家名": name,
        "胜场": wins,
        "败场": looses,
        "击杀": kills,
        "死亡": deaths,
        "FK": final_kills,
        "FD": final_deaths,
        "拆床": beds_destroyed,
        "场次": games_played,
        "等级": level,
        "xp": xp,
        "xp_req": xp_required,
        "win_streak": win_streak,
        "level_progress": level_progress,
        "语言": iso,
        "rank": normalize_rank(data),
        # rankPlusColor 透传:生效前缀「+」段颜色名(如 DARK_BLUE);API 在无 + 段时省略该键。
        "rankPlusColor": plus_color if isinstance(plus_color, str) else None,
    }


# 社交绑定拆分(仅 /tbw stats 大厅卡片使用):
# 回复文本只发 Bilibili 链接(QQ 自动识别 URL);其余(QQ/Hypixel/抖音)渲染进卡片图片。
# 未绑定(空串)省略;无绑定时返回空串/空列表(调用方不渲染对应内容)。
def format_social_bilibili(data: dict) -> str:
    links = (data.get("socialMedia") or {}).get("links") or {}
    return str(links.get("BILIBILI") or "")


def social_card_items(data: dict) -> list[tuple[str, str, str]]:
    """渲染进卡片的社交绑定:(key, 显示名, 值) 三元组;Bilibili 不在卡片(走回复文本)。"""
    links = (data.get("socialMedia") or {}).get("links") or {}
    items = []
    if links.get("QQ"):
        items.append(("qq", "QQ", str(links["QQ"])))
    if links.get("HYPIXEL"):
        items.append(("hypixel", "Hypixel", str(links["HYPIXEL"])))
    if links.get("DOUYIN"):
        items.append(("douyin", "抖音", str(links["DOUYIN"])))
    return items


async def query_player_info(player_name: str) -> dict:
    data = await get_player_data(player_name)

    if not data:
        return None

    return build_player_card_info(player_name, data)


def render_card_response(card_info: dict, message_type, user_id, group_id,
                         renderer, file_tag: str, **render_kwargs) -> dict:
    """把卡片渲染到缓存目录的独立文件,并返回 send_msg 图片响应结构。

    每张图独立文件名:避免多个群同时查询时互相覆盖。renderer 为
    render_stats_card / render_lobby_card 这类 (info, background, output) 签名;
    额外渲染参数(如 corner_label)经 render_kwargs 透传。
    """
    os.makedirs(CACHE_DIR, exist_ok=True)
    output_image_path = os.path.abspath(
        os.path.join(CACHE_DIR, f"{file_tag}_{uuid.uuid4().hex[:12]}.png")
    )
    renderer(card_info, BACKGROUND_IMAGE, output_image_path, **render_kwargs)
    message = f"[CQ:image,file=file://{output_image_path}]"
    social = str(card_info.get("社交") or "")
    if social:
        # 大厅卡回复:Bilibili 链接跟在图片 CQ 码后面(QQ 自动识别 URL);空则不追加。
        message += f"\n{social}"
    return {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": message
        }
    }


async def handle_player_info_query(message_text, user_id, group_id, message_type):
    try:
        print(f"处理玩家信息查询: {message_text}")
        rest = message_text[len("/tbw bw"):].strip()

        # 模式查询:"/tbw bw <玩家名> [模式]" 模式为位置参数,经验版直接跟在模式后(如 solo xp)。
        # 名字不含空格,玩家名恒为 parts[0],无歧义。
        parts = rest.split()
        if len(parts) >= 2:
            mode_player = parts[0]
            mode_spec = " ".join(parts[1:])
            prefix, label = resolve_mode(mode_spec)

            if prefix is None:
                mode_message = f"无法识别的模式「{mode_spec}」。{MODE_OPTIONS_HINT}"
            else:
                mode_data = await get_player_data(mode_player)
                if not mode_data:
                    mode_message = f"未找到玩家名为 {mode_player} 的信息。"
                else:
                    games = mode_data.get(f"{prefix}_games_played_bedwars")
                    display = mode_data.get("name") or mode_player
                    if games is None:
                        mode_message = f"{label} 模式尚未开放(无此模式数据)。"
                    elif games == 0:
                        mode_message = f"玩家 {display} 暂无 {label} 模式对局记录。"
                    else:
                        # 模式查询同样出卡片:与全局卡片同版式,数值覆盖为该模式的,
                        # 身份行左上角加模式标签(与玩家名同色同大小)。
                        card_info = overlay_mode_stats(
                            build_player_card_info(mode_player, mode_data), mode_data, prefix)
                        # 数据源只有总连胜,没有单模式连胜;模式卡主数字应是该模式胜场
                        card_info["win_streak"] = card_info.get("胜场", 0)
                        return render_card_response(
                            card_info, message_type, user_id, group_id, render_stats_card,
                            "mode_stats", corner_label=mode_corner_label(prefix), wins_label="胜场",
                        )

            return {
                "action": "send_msg",
                "params": {
                    "user_id": user_id if message_type == "private" else None,
                    "group_id": group_id if message_type == "group" else None,
                    "message": mode_message
                }
            }

        player_name = rest
        player_info = await query_player_info(player_name)

        if player_info:
            # MD3 风格渲染:配色从背景图角色身上提取;段位已在 build_player_card_info 内归一化
            return render_card_response(
                player_info, message_type, user_id, group_id, render_stats_card, "player_stats")

        print(f"未找到玩家名为 {player_name} 的信息")
        return {
            "action": "send_msg",
            "params": {
                "user_id": user_id if message_type == "private" else None,
                "group_id": group_id if message_type == "group" else None,
                "message": f"未找到玩家名为 {player_name} 的信息。"
            }
        }
    except Exception as e:
        print(f"处理玩家信息查询时出错: {e}")
        import traceback
        traceback.print_exc()
        return {
            "action": "send_msg",
            "params": {
                "user_id": user_id if message_type == "private" else None,
                "group_id": group_id if message_type == "group" else None,
                "message": f"处理玩家信息查询时出错: {e}"
            }
        }
