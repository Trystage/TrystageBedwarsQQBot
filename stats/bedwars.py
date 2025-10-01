import os

import aiohttp
from PIL import Image, ImageDraw, ImageFont

from config import RESOURCE_DIR, CACHE_DIR, TARGET_GROUP_ID, API_KEY_FILE


# 读取API密钥
def load_api_key():
    try:
        key_path = os.path.join(RESOURCE_DIR, API_KEY_FILE)
        with open(key_path, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        print(f"警告: {os.path.join(RESOURCE_DIR, 'key')} 文件不存在，请创建该文件并填入您的API密钥。")
        return None
    except Exception as e:
        print(f"读取API密钥时出错: {e}")
        return None


API_KEY = load_api_key()


async def get_player_data(player_name: str) -> dict:
    # 从API获取玩家信息
    url = f"http://api.trystage.win/v1/player?name={player_name}&key={API_KEY}"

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
    # 禁用等级经验和语言查询
    level = 0
    xp = 0
    next_cost = 0
    iso = "English"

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
        "/req": next_cost,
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


def generate_image(player_info: dict, background_image_path: str, font_path: str, output_path: str):
    group_colors = {
        'staffalt': ('#FF3333', None),
        'default': ('#CCCCCC', None),
        'vip': ('#55FF88', None),  # 绿色
        'vip+': ('#55FF88', '#FF6666'),  # 绿色, + 为浅红色
        'mvp': ('#55FFFF', None),  # 浅蓝色
        'mvp+': ('#55FFFF', '#FF7777'),  # 浅蓝色, + 为浅红色
        'mvp++': ('#FFBB11', '#FF7777'),  # 金色, + 为浅红色
        'helper': ('#5544FF', None),
        'gm': ('#33BB33', None),
        'bilibili': ('#FF55FF', None),
        'youtube': ('#FF2222', None),
        'build': ('#00BBBB', None),
        'admin': ('#FF2222', None),
        'build+': ('#00BBBB', '#FF6666'),
        'starry': ('#EEEE55', None),
        'owner': ('#FF2222', None),
    }

    # 未定义 group 的颜色
    undefined_group_color = '#FF3333'  # 深红色

    background = Image.open(background_image_path)
    draw = ImageDraw.Draw(background)

    font = ImageFont.truetype(font_path, 30)

    player_name = player_info["玩家名"]
    player_rank = player_info.get("rank", "default")
    name_pos = (30, 25)
    if player_rank is not None:
        if player_rank in group_colors:
            rank_color, plus_color = group_colors[player_rank]

            if '+' in player_rank:
                parts = player_rank.split('+', 1)  # 只分割第一个加号
                base_group = parts[0]
                plus = '+'.join(parts[1:])
                draw.text(name_pos, f"[{base_group.upper()}", font=font, fill=rank_color)
                rank_width = draw.textlength(f"[{base_group.upper()}", font=font)
                draw.text((name_pos[0] + rank_width, name_pos[1]), f"+{plus}", font=font, fill=plus_color)
                plus_width = draw.textlength(f"[{plus.upper()}]", font=font)
                draw.text((name_pos[0] + rank_width + plus_width, name_pos[1]), "]", font=font, fill=rank_color)
            else:
                if player_rank == "default":
                    player_name_position = (name_pos[0] + 20, name_pos[1])
                else:
                    draw.text(name_pos, f"[{player_rank.upper()}]", font=font, fill=rank_color)
                    rank_width = draw.textlength(f"[{player_rank.upper()}", font=font)
                    plus_width = 0
            player_name_position = (name_pos[0] + rank_width + plus_width + 20, name_pos[1])
            draw.text(player_name_position, player_name, font=font, fill=rank_color)
        else:
            rank_color = undefined_group_color
            draw.text(name_pos, f"[{player_rank.upper()}]", font=font, fill=rank_color)
            player_name_position = (name_pos[0] + draw.textlength(f"[{player_rank.upper()}]", font=font) + 20,
                                    name_pos[1])
            draw.text(player_name_position, player_name, font=font, fill=rank_color)
    else:
        draw.text(name_pos, player_name, font=font, fill='#CCCCCC')
    text_positions = {
        "玩家名": (2000, 2000),
        #        "初次游戏时间": (50, 100),
        #        "上次游戏时间": (50, 150),
        "胜场": (330, 131),
        "败场": (525, 131),
        "W/L": (730, 131),
        "击杀": (330, 260),
        "死亡": (525, 260),
        "K/D": (730, 260),
        "FK": (330, 389),
        "FD": (525, 389),
        "FK/D": (730, 389),
        "场次": (330, 518),
        "拆床": (525, 518),
        "等级": (730, 17),
        "xp": (570, 50),
        "/req": (730, 50),
        "语言": (700, 518),
        "TrystageBedwars": (400, 625)
    }

    for key, position in text_positions.items():
        draw.text(position, f"{key}: {player_info[key]}", font=font, fill="#FFFF00")

    background.save(output_path)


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
            # 使用配置文件中的CACHE_DIR，但转换为绝对路径
            output_image_path = os.path.abspath(os.path.join(CACHE_DIR, 'player_stats.png'))
            print(f"输出图片路径: {output_image_path}")
            # 在生成图片前获取玩家等级
            player_rank = await query_player_rank(player_name)
            print(f"玩家等级: {player_rank}")
            # 创建一个包含玩家等级信息的player_info副本
            player_info_with_rank = player_info.copy()
            player_info_with_rank["rank"] = player_rank

            # 使用配置文件中的RESOURCE_DIR
            generate_image(player_info_with_rank, os.path.join(RESOURCE_DIR, '1.png'),
                           os.path.join(RESOURCE_DIR, '1.ttf'), output_image_path)
            print("图片生成完成")

            return {
                "action": "send_msg",
                "params": {
                    "user_id": user_id if message_type == "private" else None,
                    "group_id": group_id if message_type == "group" else None,
                    "message": f"[CQ:image,file=file:///{output_image_path}]"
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
