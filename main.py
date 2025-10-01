import asyncio
import json

import websockets

from commands.base_commands import (
    is_bw_command,
    is_player_list_command,
    is_announce_command,
    is_feedback_command,
    is_mute_command,
    is_report_command,
    is_help_command
)
from handlers.announcement_handler import handle_announce_command, handle_feedback_command
from handlers.bedwars_handler import handle_bedwars_command
from handlers.punishment_handler import handle_mute_command, handle_report_command
from handlers.help_handler import handle_help_command
from utils.websocket_utils import send_response


async def handle_message(websocket):
    print("运行在ws://0.0.0.0:12001/ws")
    print("等待消息...")
    async for message in websocket:
        try:
            data = json.loads(message)
            if "post_type" in data and data["post_type"] == "message":
                user_id = data["user_id"]
                message_text = data["message"]
                message_type = data["message_type"]
                group_id = data.get("group_id", None)

                response_message = None

                # 处理Bedwars查询命令
                if is_bw_command(message_text):
                    await send_response(websocket, user_id, group_id, message_type, "查询中")
                    response_message = await handle_bedwars_command(message_text, user_id, group_id, message_type)

                # 处理玩家列表命令
                elif is_player_list_command(message_text):
                    response_message = {
                        "action": "send_msg",
                        "params": {
                            "user_id": user_id if message_type == "private" else None,
                            "group_id": group_id if message_type == "group" else None,
                            "message": "此命令已被弃用"
                        }
                    }

                # 处理公告命令
                elif is_announce_command(message_text, group_id):
                    await send_response(websocket, user_id, group_id, message_type, "发送公告中")
                    await handle_announce_command(message_text, group_id, websocket)
                    # 不需要额外的response_message，因为handle_announce_command已经发送了响应

                # 处理反馈命令
                elif is_feedback_command(message_text):
                    await send_response(websocket, user_id, group_id, message_type, "发送反馈中")
                    await handle_feedback_command(message_text, user_id, group_id, websocket)
                    # 不需要额外的response_message，因为handle_feedback_command已经发送了响应

                # 处理禁言命令
                elif is_mute_command(message_text, group_id):
                    await send_response(websocket, user_id, group_id, message_type, "处理禁言中")
                    await handle_mute_command(message_text, user_id, group_id, websocket)
                    # 不需要额外的response_message，因为handle_mute_command已经发送了响应

                # 处理举报命令
                elif is_report_command(message_text):
                    await send_response(websocket, user_id, group_id, message_type, "处理举报中")
                    await handle_report_command(message_text, user_id, group_id, websocket)
                    # 不需要额外的response_message，因为handle_report_command已经发送了响应

                # 处理帮助命令
                elif is_help_command(message_text):
                    response_message = await handle_help_command(message_text, user_id, group_id, message_type)

                # 发送响应消息（如果有的话）
                if response_message:
                    response_json = json.dumps(response_message)
                    await websocket.send(response_json)

        except Exception as e:
            print(f"处理消息时出错: {e}")
            await send_response(websocket, user_id, group_id, message_type, f"处理消息时出错: {e}")


async def on_connect(websocket, path):
    print("连接建立")
    try:
        await handle_message(websocket)
    except Exception as e:
        print(f"处理消息时出错: {e}")
    finally:
        print("连接断开")


# 启动服务器
start_server = websockets.serve(on_connect, "0.0.0.0", 12001)
print("WebSocket 服务器已启动")
asyncio.get_event_loop().run_until_complete(start_server)
asyncio.get_event_loop().run_forever()
