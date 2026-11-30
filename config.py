from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
BACKUP_DIR = STORAGE_DIR / "backups"
LOG_DIR = BASE_DIR / "logs"

DEFAULT_GUILD_CONFIG = {
    "welcome_channel": None, "welcome_message": "Welcome {mention} to **{server}**!",
    "goodbye_channel": None, "goodbye_message": "{name} has left the server.",
    "autorole_id": None, "modlog_channel": None, "log_channel": None,
    "suggestion_channel": None, "ticket_category": None, "ticket_support_role": None,
    "starboard_channel": None, "starboard_threshold": 3, "level_channel": None,
    "anti_link": False, "anti_invite": False, "anti_spam": False,
    "anti_mention": False, "automod_action": "delete", "blocked_words": [],
    "custom_responses": {}, "reaction_roles": {}, "custom_commands": {},
    "logging_events": True, "xp_enabled": True
}

JSON_DEFAULTS = {
    "config.json": {}, "warnings.json": {}, "modlogs.json": {},
    "tickets.json": {}, "suggestions.json": {}, "giveaways.json": {},
    "reminders.json": {}, "levels.json": {}, "afk.json": {},
    "autoroles.json": {}, "reactionroles.json": {}, "customcommands.json": {},
    "starboard.json": {}, "logging.json": {}
}
