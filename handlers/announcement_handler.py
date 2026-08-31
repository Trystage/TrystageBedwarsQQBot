from config import ADMIN_GROUP_ID, TARGET_GROUP_ID, BACKUP_GROUP_ID, TEST_GROUP_ID
from utils.websocket_utils import send_message
import time

_last_feedback_time = {}

async def handle_announce_command(message_text, group_id, websocket):
    """处理公告命令"""
    # 检查是否为管理群
    if group_id != ADMIN_GROUP_ID and group_id != TEST_GROUP_ID:
        error_feedback = "只有管理员可以使用此命令。"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False
    # 解析命令参数
    parts = message_text.split()
    if len(parts) >= 3:
        message = " ".join(parts[2:])  # 原因（合并剩余部分）
        # 3. 构造反馈消息（包含@和原因）
        feedback_msg = f"成功发送公告: {message}"

        await send_message(websocket, feedback_msg, group_id=group_id)
        feedback_msg = f"{message}\n如有疑惑或Bug可使用/tbw ref反馈"
        await send_message(websocket, feedback_msg, group_id=TARGET_GROUP_ID)
        await send_message(websocket, feedback_msg, group_id=BACKUP_GROUP_ID)
        await send_message(websocket, feedback_msg, group_id=TEST_GROUP_ID)
        return True
    else:
        # 命令格式错误反馈
        error_feedback = "命令格式错误！正确格式: /tbw announce 公告内容"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False


async def handle_feedback_command(message_text, user_id, group_id, websocket):
    """处理反馈命令"""
    # 新增：冷却时间检查
    current_time = time.time()
    last_time = _last_feedback_time.get(user_id)
    if last_time and (current_time - last_time) < 1200:  # 20分钟 = 1200秒
        remaining = int(1200 - (current_time - last_time))
        minutes = remaining // 60
        seconds = remaining % 60
        cooldown_msg = f"反馈冷却中，请等待 {minutes}分{seconds}秒后再试。"
        await send_message(websocket, cooldown_msg, group_id=group_id)
        return False

    parts = message_text.split()
    if len(parts) >= 3:
        operator = user_id
        message = " ".join(parts[2:])
        feedback_msg = f"已向服务器管理员反馈"
        await send_message(websocket, feedback_msg, group_id=group_id)
        feedback_msg = f"收到[CQ:at,qq={operator}],所在群聊{group_id}\n反馈: {message}"
        # 记录本次反馈时间
        _last_feedback_time[user_id] = current_time
        await send_message(websocket, feedback_msg, group_id=ADMIN_GROUP_ID)
        await send_message(websocket, feedback_msg, group_id=BACKUP_GROUP_ID)
        await send_message(websocket, feedback_msg, group_id=TEST_GROUP_ID)
        return True
    else:
        # 命令格式错误反馈
        error_feedback = "命令格式错误！正确格式: /tbw ref 反馈信息"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False
