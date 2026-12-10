from modules.lobby_stats import handle_stats_query


async def handle_stats_command(message_text, user_id, group_id, message_type):
    return await handle_stats_query(message_text, user_id, group_id, message_type)
