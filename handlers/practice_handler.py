from modules.practice_stats import handle_practice_query


async def handle_practice_command(message_text, user_id, group_id, message_type):
    return await handle_practice_query(message_text, user_id, group_id, message_type)