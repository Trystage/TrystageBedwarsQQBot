from modules.bedwarsstats import handle_player_info_query


async def handle_bedwars_command(message_text, user_id, group_id, message_type):
    return await handle_player_info_query(message_text, user_id, group_id, message_type)
