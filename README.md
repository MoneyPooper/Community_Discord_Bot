# Community Discord Bot

A modular, self-hosted Discord bot built with Python, `discord.py` 2.x, slash commands, and JSON files. It does not use a database server or database engine. Persistent application data is stored in `storage/*.json`.

## Features

### Moderation
- `/ban`, `/unban`, `/kick`, `/timeout`, `/untimeout`
- `/warn`, `/warnings`, `/unwarn`, `/clearwarnings`, `/softban`, `/modlogs`
- `/clear`, `/purge`, `/lock`, `/unlock`, `/slowmode`, `/nick`, `/massrole`

### Server and utility
- `/serverinfo`, `/userinfo`, `/avatar`, `/roleinfo`, `/channelinfo`, `/roles`, `/membercount`, `/rolecreate`, `/roledelete`
- `/poll`, `/embed`, `/announce`, `/stealemoji`, `/afk`, `/remindme`
- `/ping`, `/uptime`, `/botinfo`, `/help`, `/calculate`, `/choose`, `/timestamp`, `/permissions`, `/translate`

### Entertainment
- `/8ball`, `/joke`, `/fact`, `/coinflip`, `/dice`, `/rps`, `/trivia`, `/ship`, `/quote`

### Automation and advanced tools
- Welcome/goodbye messages and configurable autorole
- Anti-link, anti-invite, anti-spam, anti-mention, blocked words, and safe exact-match auto-responses
- `/setwelcome`, `/setgoodbye`, `/autorole`, `/automod`, `/blockword`, `/autoresponse`
- Ticket panel with private channels and close controls; `/ticket`, `/set_ticket`
- `/suggest`, `/setsuggestions`, `/suggestions`, `/giveaway`, `/giveaway_end`
- XP/levels, leaderboard, level-up channel; `/level`, `/leaderboard`, `/setlevelchannel`
- Button role toggle via `/reactionrole`
- Starboard configuration and star reaction listener; `/starboard`
- Message deletion logging; `/logging`
- JSON-backed text custom commands via `/customcommand`, invoked as `!name`
- `/backup` exports this guild's supported JSON configuration as a downloadable file

The project includes more than 75 command/automation capabilities when event-driven features and configuration commands are counted. A few features are intentionally scoped to safe, practical implementations: for example, custom commands send stored text and never execute Python code.

## Requirements
- Python 3.10 or newer
- A Discord application and bot token
- The bot invited with the permissions needed for the features you enable

## Installation (Windows)
1. Install Python 3.10+ from [python.org](https://www.python.org/downloads/). Enable **Add Python to PATH**.
2. Extract this project to a folder.
3. Open Command Prompt in that folder.
4. Create a virtual environment:
   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   ```
5. Install dependencies:
   ```bat
   py -m pip install -r requirements.txt
   ```
6. Copy `.env.example` to `.env` and add your bot token:
   ```env
   DISCORD_TOKEN=your_real_token_here
   TEST_GUILD_ID=your_test_server_id
   ```
7. Run:
   ```bat
   py main.py
   ```

## Installation (Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
nano .env
python main.py
```

## Discord Developer Portal setup
1. Create an application at the [Discord Developer Portal](https://discord.com/developers/applications).
2. Open **Bot**, create the bot, and copy its token into `.env`. Never share the token or commit `.env`.
3. Under **Privileged Gateway Intents**, enable **Server Members Intent** and **Message Content Intent**. These are needed for welcome/autorole, AFK, automod, leveling, and message-based automation.
4. Under **OAuth2 → URL Generator**, select `bot` and `applications.commands`.
5. Grant only the permissions you need. Common permissions include View Channels, Send Messages, Embed Links, Read Message History, Manage Messages, Manage Channels, Manage Roles, Kick Members, Ban Members, Moderate Members, Manage Emojis and Stickers, and Add Reactions.
6. Invite the bot to your test server. Keep the bot's highest role above roles it needs to manage.

## Command synchronization
Set `TEST_GUILD_ID` in `.env` while developing. Guild commands synchronize quickly. Remove it (leave it blank) to synchronize global commands; global command propagation may take longer.

## JSON storage
The bot creates `storage/` and initializes all JSON files on startup. Writes use per-file async locks and atomic replacement. If a JSON file is invalid, the bot moves it to `storage/backups/` with a `corrupt` timestamp and recreates a default file. Back up the entire `storage/` directory regularly. `/backup` exports the current guild's records from the JSON stores.

**Important:** JSON files are not a substitute for a transactional database under heavy concurrent workloads. Keep the bot on one process/instance and do not edit its JSON files while it is running.

## Configuration
- `/setwelcome` and `/setgoodbye` configure join/leave messages. Templates support `{mention}`, `{name}`, `{server}`, and `{count}` where applicable.
- `/autorole` sets or disables the join role.
- `/automod` toggles `links`, `invites`, `spam`, or `mentions` filters.
- `/blockword` adds a blocked word; `/autoresponse` adds an exact-match response.
- `/set_ticket` configures a ticket category and support role; `/ticket` posts the panel.
- `/starboard`, `/logging`, and `/setlevelchannel` configure their channels.
- `/customcommand` stores a text response. Users invoke it with `!name`.

## Troubleshooting
- **Commands do not appear:** Confirm `applications.commands` was selected, check the terminal for sync errors, and use `TEST_GUILD_ID` for development.
- **Members or message events are missing:** Enable the privileged intents in the Developer Portal and confirm the matching intents are enabled in `main.py`.
- **Moderation action fails:** Check the bot's permissions and role position. Discord prevents bots from acting on members with equal or higher roles.
- **Ticket cannot be created:** Grant Manage Channels and ensure the bot can view the category.
- **Emoji creation fails:** Check Manage Emojis and Stickers, server emoji capacity, and image URL access.
- **Translation fails:** The optional public translation service may be rate-limited or unavailable.
- **Unexpected errors:** Inspect `logs/bot.log` and the console output.

## Project layout
```text
community-bot/
├── main.py
├── config.py
├── requirements.txt
├── .env.example
├── README.md
├── cogs/
│   ├── moderation.py
│   ├── server.py
│   ├── utility.py
│   ├── entertainment.py
│   ├── automation.py
│   └── advanced.py
├── utils/
│   ├── storage.py
│   └── common.py
└── storage/
    ├── config.json
    ├── warnings.json
    ├── modlogs.json
    ├── tickets.json
    ├── suggestions.json
    ├── giveaways.json
    ├── reminders.json
    ├── levels.json
    ├── afk.json
    ├── autoroles.json
    ├── reactionroles.json
    ├── customcommands.json
    ├── starboard.json
    └── logging.json
```

## Operational notes
- Run a single bot process against a given storage directory.
- Use a private test server before enabling moderation and automod features in a public server.
- Review each permission and automod setting before enabling it.
- Reminder and giveaway tasks are stored with due timestamps and restored after a restart.
- Reaction-role buttons created with `/reactionrole` use persistent component IDs and are re-registered after a restart.
- The `/giveaway_end` command accepts the giveaway message ID.
