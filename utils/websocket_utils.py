import json


async def send_response(websocket, user_id, group_id, message_type, message):
    """发送响应消息"""
    response_message = {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": message
        }
    }

    if isinstance(response_message.get("params"), dict):
        for k in [k for k, v in response_message["params"].items() if v is None]:
            del response_message["params"][k]
    response_json = json.dumps(response_message)
    await websocket.send(response_json)


async def send_message(websocket, message, user_id=None, group_id=None):
    """发送消息到指定用户或群组"""
    if user_id is None and group_id is None:
        raise ValueError("必须提供user_id或group_id")

    response_message = {
        "action": "send_msg",
        "params": {
            "user_id": user_id,
            "group_id": group_id,
            "message": message
        }
    }

    if isinstance(response_message.get("params"), dict):
        for k in [k for k, v in response_message["params"].items() if v is None]:
            del response_message["params"][k]
    response_json = json.dumps(response_message)
    await websocket.send(response_json)


async def send_mute(websocket, group_id, user_id, duration):
    """发送禁言命令到指定群组"""
    mute_action = {
        "action": "set_group_ban",
        "params": {
            "group_id": group_id,
            "user_id": user_id,
            "duration": duration
        }
    }

    if isinstance(response_message.get("params"), dict):
        for k in [k for k, v in response_message["params"].items() if v is None]:
            del response_message["params"][k]
    response_json = json.dumps(mute_action)
    await websocket.send(response_json)


def parse_message_data(message):
    """解析消息数据"""
    try:
        data = json.loads(message)
        return data
    except Exception as e:
        print(f"解析消息时出错: {e}")
        return None


def extract_user_info(data):
    """提取用户信息"""
    user_id = data.get("user_id")
    message_text = data.get("message")
    message_type = data.get("message_type")
    group_id = data.get("group_id", None)
    return user_id, message_text, message_type, group_id