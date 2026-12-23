# 基础命令处理模块
from config import ADMIN_GROUP_ID, TEST_GROUP_ID


def is_bw_command(message_text):
    """检查是否为Bedwars查询命令"""
    return message_text.startswith("/tbw bw")


def is_duel_command(message_text):
    """检查是否为低版本竞技场查询命令(/tbw duel / /tbw duels)"""
    return message_text.startswith("/tbw duel")


def is_practice_command(message_text):
    """检查是否为高版本竞技场查询命令(/tbw prac / /tbw practice)"""
    return message_text.startswith("/tbw prac")


def is_stats_command(message_text):
    """检查是否为大厅数据查询命令(大厅等级、街机硬币、语言、Rank 礼物)"""
    return message_text.startswith("/tbw stats")


def is_player_list_command(message_text):
    """检查是否为玩家列表命令"""
    return message_text == "/tbw pl" or message_text == "/tbw lb"


def is_announce_command(message_text, group_id):
    """检查是否为公告命令"""
    return (group_id == ADMIN_GROUP_ID or group_id == TEST_GROUP_ID) and message_text.startswith("/tbw announce")


def is_feedback_command(message_text):
    """检查是否为反馈命令"""
    return message_text.startswith("/tbw ref")


def is_mute_command(message_text, group_id):
    """检查是否为禁言命令（仅限管理员群或测试群）"""
    return ((group_id == ADMIN_GROUP_ID) or (group_id == TEST_GROUP_ID)) and message_text.startswith("/tbw mute")


def is_report_command(message_text):
    """检查是否为举报命令"""
    return message_text.startswith("/tbw report")


def is_help_command(message_text):
    """检查是否为帮助命令"""
    return message_text == "/tbw" or message_text.startswith("/tbw help")