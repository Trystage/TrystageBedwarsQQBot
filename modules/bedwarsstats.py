import os
import uuid

import aiohttp

from config import CACHE_DIR, TARGET_GROUP_ID, API_KEY_FILE, BACKGROUND_IMAGE
from handlers.stats_card import render_stats_card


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
    url = f"http://api.trystage.cn/v1/player?name={player_name}&key={API_KEY}"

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

                # 提取Bedwars统计数据
                if 'stats' in player_info and 'Bedwars' in player_info['stats']:
                    bedwars_stats = player_info['stats']['Bedwars']
                    # 将Bedwars统计数据合并到player_info中
                    player_info.update(bedwars_stats)

                # 添加其他字段
                player_info['name'] = player_data.get('name', player_name)
                player_info['rank'] = player_data.get('rank', 'default')
                player_info['packageRank'] = player_data.get('packageRank', 'default')

                return player_info
    except Exception as e:
        print(f"API请求异常: {e}")
        return None


async def query_player_info(player_name: str) -> dict:
    data = await get_player_data(player_name)

    if not data:
        return None

    # 提取需要的字段
    name = data.get('name', player_name)
    wins = data.get('wins_bedwars', 0)
    kills = data.get('kills_bedwars', 0)
    final_kills = data.get('final_kills_bedwars', 0)
    looses = data.get('losses_bedwars', 0)
    deaths = data.get('deaths_bedwars', 0)
    final_deaths = data.get('final_deaths_bedwars', 0)
    beds_destroyed = data.get('beds_broken_bedwars', 0)
    games_played = data.get('games_played_bedwars', 0)
    # 等级与经验：字段名以 API 实际返回为准（历史上用的是 xp 与 /req）。
    # 因为文档未公开 schema，这里做宽容匹配：先按精确名，再按常见变体，
    # 最后在常见的嵌套位置里递归找一遍。取不到时返回 None，
    # 渲染层会退化为「经验数据不可用」，不会显示假的 0。
    ctx = data if isinstance(data, dict) else {}
    level = _find_player_value(
        ctx, "level", "bedwars_level", "bw_level", "BedwarsLevel", "等级",
    )
    xp = _find_player_value(
        ctx, "xp", "XP", "experience", "bedwars_experience", "total_xp", "经验",
    )
    xp_required = _find_player_value(
        ctx,
        "/req", "req", "xp_required", "xp_req", "xpReq", "next_level_xp",
        "level_xp", "required_xp", "next_xp", "升级所需经验",
    )
    level_progress = _find_player_value(
        ctx, "level_progress", "levelProgress", "progress", "xp_progress",
    )
    # 字段名为小写 win_streak（winstreak 为历史别称，放后面兜底）
    wins_streak = _find_player_value(ctx, "win_streak", "winstreak", "ws", "连胜")
    lang = _find_player_value(ctx, "language", "lang", "locale", "语言")
    iso = str(lang) if lang not in (None, "") else "—"

    # 计算比率
    w_l_ratio = wins / (looses if looses != 0 else 1)
    fk_d_ratio = final_kills / (final_deaths if final_deaths != 0 else 1)
    k_d_ratio = kills / (deaths if deaths != 0 else 1)

    return {
        "玩家名": name,
        "胜场": wins,
        "败场": looses,
        "W/L": f"{w_l_ratio:.2f}",
        "击杀": kills,
        "死亡": deaths,
        "K/D": f"{k_d_ratio:.2f}",
        "FK": final_kills,
        "FD": final_deaths,
        "FK/D": f"{fk_d_ratio:.2f}",
        "拆床": beds_destroyed,
        "场次": games_played,
        "等级": level,
        "xp": xp,
        "xp_req": xp_required,
        "win_streak": wins_streak,
        "level_progress": level_progress,
        "语言": iso,
        "rank": "default",
        "TrystageBedwars": TARGET_GROUP_ID,
    }


async def query_player_rank(player_name: str) -> str:
    data = await get_player_data(player_name)

    if not data:
        return "default"

    # 提取玩家等级信息
    rank = data.get('rank', 'default')
    package_rank = data.get('rank', 'default')

    # 使用rank或packageRank，优先使用rank
    player_rank = rank if rank != 'default' else package_rank

    player_rank = player_rank.replace("_PLUS", "+").replace("_", "").upper()

    # 将结果转换为小写
    player_rank = player_rank.lower()

    return player_rank


async def handle_player_info_query(message_text, user_id, group_id, message_type):
    try:
        print(f"处理玩家信息查询: {message_text}")
        player_name = message_text[len("/tbw bw"):].strip()
        print(f"玩家名: {player_name}")
        # 添加调试信息
        print(f"调用query_player_info前的player_name: '{player_name}'")
        player_info = await query_player_info(player_name)
        print(f"玩家信息: {player_info}")
        if player_info is None:
            print("query_player_info返回了None")
        else:
            print("query_player_info返回了有效数据")

        if player_info:
            # 每张图独立文件名：避免多个群同时查询时互相覆盖
            os.makedirs(CACHE_DIR, exist_ok=True)
            output_image_path = os.path.abspath(
                os.path.join(CACHE_DIR, f"player_stats_{uuid.uuid4().hex[:12]}.png")
            )
            # 在生成图片前获取玩家等级
            player_rank = await query_player_rank(player_name)
            # 创建一个包含玩家等级信息的player_info副本
            player_info_with_rank = player_info.copy()
            player_info_with_rank["rank"] = player_rank

            # MD3 风格渲染：配色从背景图角色身上提取
            render_stats_card(player_info_with_rank, BACKGROUND_IMAGE, output_image_path)
            print(f"图片生成完成: {output_image_path}")

            return {
                "action": "send_msg",
                "params": {
                    "user_id": user_id if message_type == "private" else None,
                    "group_id": group_id if message_type == "group" else None,
                    "message": f"[CQ:image,file=file://{output_image_path}]"
                }
            }
        else:
            print("未找到玩家信息")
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
