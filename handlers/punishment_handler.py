import os
import re
from datetime import datetime

from config import TARGET_GROUP_ID, ADMIN_GROUP_ID, TEST_GROUP_ID, LOGS_DIR
from utils.websocket_utils import send_message, send_mute


def extract_qq(input_data):
    """提取QQ号"""
    # 如果输入是整数，直接处理
    if isinstance(input_data, int):
        qq_str = str(input_data)
        return input_data

    # 如果输入是字符串
    if isinstance(input_data, str):
        # 尝试匹配 CQ 码格式
        cq_match = re.search(r'\[CQ:at,qq=(\d+)\]', input_data)
        if cq_match:
            qq_str = cq_match.group(1)
            try:
                qq_int = int(qq_str)
                return qq_int
            except ValueError:
                return None

        # 尝试匹配纯数字 QQ 号码（10-11位）
        pure_qq_match = re.search(r'(?<!\d)([1-9]\d{4,10})(?!\d)', input_data)
        if pure_qq_match:
            qq_str = pure_qq_match.group(1)
            try:
                qq_int = int(qq_str)
                return qq_int
            except ValueError:
                return None

    # 其他情况返回 None
    return None


def format_duration(seconds):
    """将秒数转换为更易读的格式"""
    if seconds < 60:
        return f"{seconds}秒"
    elif seconds < 3600:
        return f"{seconds // 60}分钟"
    elif seconds < 86400:
        return f"{seconds // 3600}小时"
    else:
        return f"{seconds // 86400}天"


# 记录封禁信息的函数
def log_ban_record(user_id, duration, reason, operator):
    """记录封禁信息"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = f"{timestamp} | 被封禁人: {user_id} | 时长: {duration}秒 | 操作者: {operator} | 原因: {reason}\n"

    os.makedirs(LOGS_DIR, exist_ok=True)
    # 写入日志文件
    with open(f"{LOGS_DIR}/ban_records.txt", "a", encoding="utf-8") as f:
        f.write(record)

    return record


def log_report_record(user_id, reason, operator):
    """记录举报信息"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record = f"{timestamp} | 被举报人: {user_id} | 举报者: {operator} | 原因: {reason}\n"

    os.makedirs(LOGS_DIR, exist_ok=True)
    # 写入日志文件
    with open(f"{LOGS_DIR}/ban_records.txt", "a", encoding="utf-8") as f:
        f.write(record)

    return record


async def handle_mute_command(message_text, user_id, group_id, websocket):
    """处理禁言命令"""
    # 检查是否为管理群
    if group_id != ADMIN_GROUP_ID and group_id != TEST_GROUP_ID:
        error_feedback = "只有管理员可以使用此命令。"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False
    
    # 解析命令参数
    parts = message_text.split()
    if len(parts) >= 5:
        target_qq = int(parts[2])  # 要禁言的
        duration = int(parts[3])  # 禁言时长（秒）
        reason = " ".join(parts[4:])  # 原因（合并剩余部分）
        
        # 记录封禁信息
        log_entry = log_ban_record(
            user_id=target_qq,
            duration=duration,
            reason=reason,
            operator=user_id
        )
        print(f"已记录封禁信息:\n{log_entry}")
        # 执行禁言
        await send_mute(websocket, TARGET_GROUP_ID, target_qq, duration)
        print(f"已发送禁言指令: QQ:{target_qq} 时长:{duration}秒")
        # 反馈消息
        feedback_msg = f"[CQ:at,qq={target_qq}] 被禁言,时长: {format_duration(duration)}\n原因: {reason}"
        await send_message(websocket, feedback_msg, group_id=TARGET_GROUP_ID)
        await send_message(websocket, feedback_msg, group_id=group_id)
        # 管理员群反馈
        feedback_msg = f"{target_qq} 被禁言,时长: {format_duration(duration)}\n原因: {reason}"
        await send_message(websocket, feedback_msg, group_id=ADMIN_GROUP_ID)
        return True
    else:
        # 命令格式错误反馈
        error_feedback = "命令格式错误！正确格式: /tbw mute QQ号 时长(秒) 原因\n示例: /tbw mute 3289138258 600 Advertising(劣质广告)"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False


async def handle_report_command(message_text, user_id, group_id, websocket):
    """处理举报命令"""
    parts = message_text.split()
    if len(parts) >= 3:
        target_qq = extract_qq(parts[2])
        reason = " ".join(parts[3:])
        operator = user_id
        log_entry = log_report_record(
            user_id=target_qq,
            reason=reason,
            operator=user_id
        )
        print(f"已记录封禁信息:\n{log_entry}")
        feedback_msg = f"[CQ:at,qq={target_qq}] 成功被举报\n原因: {reason}"
        await send_message(websocket, feedback_msg, group_id=group_id)
        feedback_msg = f"[CQ:at,qq={target_qq}] 被举报,举报人[CQ:at,qq={operator}],所在群聊{group_id}\n原因: {reason}"
        await send_message(websocket, feedback_msg, group_id=ADMIN_GROUP_ID)
        return True
    else:
        # 命令格式错误反馈
        error_feedback = "命令格式错误！正确格式: /tbw report QQ号 原因\n示例: /tbw report 3289138258 喵喵喵"
        await send_message(websocket, error_feedback, group_id=group_id)
        return False