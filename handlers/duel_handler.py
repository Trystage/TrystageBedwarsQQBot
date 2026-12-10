from modules.arena_stats import handle_duel_query


async def handle_duel_command(message_text, user_id, group_id, message_type):
    return await handle_duel_query(message_text, user_id, group_id, message_type)
