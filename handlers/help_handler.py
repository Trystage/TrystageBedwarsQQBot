from config import ADMIN_GROUP_ID, TEST_GROUP_ID


async def handle_help_command(message_text, user_id, group_id, message_type):
    """处理帮助命令"""
    # 检查用户是否在管理员群或测试群
    is_admin_or_test_group = group_id == ADMIN_GROUP_ID or group_id == TEST_GROUP_ID
    
    # 构造帮助信息
    if is_admin_or_test_group:
        # 管理员或测试群用户帮助信息
        help_message = """TrystageBedwars QQ Bot 帮助信息（管理员）：
    
基础命令：
/tbw bw <玩家名> - 查询玩家的Bedwars统计数据
/tbw bw <玩家名> <模式> - 查询玩家的分模式统计卡片(左上角标注模式名;模式:solo、4s、2v2/duel、ranked,经验版模式后加 xp)
/tbw duels <玩家名> - 查询玩家低版本竞技场数据卡片(场次/胜场/负场/W-L)
/tbw practice <玩家名> - 查询玩家高版本竞技场数据卡片(击杀/死亡/K-D)
/tbw stats <玩家名> - 查询玩家大厅数据卡片(大厅等级、经验、街机硬币、语言、Rank 礼物、社交绑定)
/tbw pl 或 /tbw lb - 查看玩家列表（已弃用）
/tbw ref <反馈内容> - 向管理组发送反馈信息
/tbw report <QQ> <原因>

管理员专用命令：
/tbw announce <公告内容> - 发送公告到指定群组
/tbw mute [目标群号] <QQ号> <时长(秒)> <原因> - 对指定用户进行禁言操作

使用示例：
/tbw report @rootlaw03 刷屏
/tbw bw k05 - 查询玩家k05的Bedwars统计数据
/tbw bw k05 solo - 仅查询玩家k05的单人局数据卡片
/tbw duels k05 - 查询玩家k05的竞技场数据
/tbw stats k05 - 查询玩家k05的大厅数据卡片
/tbw ref 管理组变女仆!
/tbw announce qq机器猫更新啦!
/tbw mute 12345678 600 Advertising - 禁言玩家12345678 10分钟，原因：Advertising

注意：您当前在管理员或测试群组中，可以使用所有命令。"""
    else:
        # 普通用户帮助信息
        help_message = """TrystageBedwars QQ Bot 帮助信息：
    
基础命令：
/tbw bw <玩家名> - 查询玩家的Bedwars统计数据
/tbw bw <玩家名> <模式> - 查询玩家的分模式统计卡片(左上角标注模式名;模式:solo、4s、2v2/duel、ranked,经验版模式后加 xp)
/tbw duels <玩家名> - 查询玩家低版本竞技场数据卡片(场次/胜场/负场/W-L)
/tbw practice <玩家名> - 查询玩家高版本竞技场数据卡片(击杀/死亡/K-D)
/tbw stats <玩家名> - 查询玩家大厅数据卡片(大厅等级、经验、街机硬币、语言、Rank 礼物、社交绑定)
/tbw pl 或 /tbw lb - 查看玩家列表（已弃用）
/tbw ref <反馈内容> - 向管理组发送反馈信息
/tbw report <QQ> <原因>
使用示例：
/tbw report @rootlaw03 刷屏
/tbw bw k05 - 查询玩家k05的Bedwars统计数据
/tbw bw k05 solo - 仅查询玩家k05的单人局数据卡片
/tbw duels k05 - 查询玩家k05的竞技场数据
/tbw stats k05 - 查询玩家k05的大厅数据卡片
/tbw ref 管理组变女仆!"""
    
    return {
        "action": "send_msg",
        "params": {
            "user_id": user_id if message_type == "private" else None,
            "group_id": group_id if message_type == "group" else None,
            "message": help_message
        }
    }