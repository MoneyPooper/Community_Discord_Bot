import asyncio, logging, os, sys, time
from pathlib import Path
import discord
from discord.ext import commands
from dotenv import load_dotenv
from config import LOG_DIR
from utils.storage import initialize_all, JSONStore

load_dotenv()
TOKEN=os.getenv("DISCORD_TOKEN")
TEST_GUILD_ID=os.getenv("TEST_GUILD_ID")

LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO,format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",handlers=[logging.FileHandler(LOG_DIR/"bot.log",encoding="utf-8"),logging.StreamHandler(sys.stdout)])
log=logging.getLogger("bot")

EXTENSIONS=["cogs.moderation","cogs.server","cogs.utility","cogs.entertainment","cogs.automation","cogs.advanced"]

class CommunityBot(commands.Bot):
    def __init__(self):
        intents=discord.Intents.default()
        intents.guilds=True;intents.members=True;intents.message_content=True;intents.messages=True;intents.reactions=True
        super().__init__(command_prefix="!",intents=intents,allowed_mentions=discord.AllowedMentions(everyone=False,roles=False,users=True))
        self.started_at=time.monotonic()
    async def setup_hook(self):
        await initialize_all()
        for ext in EXTENSIONS:
            try: await self.load_extension(ext);log.info("Loaded %s",ext)
            except Exception:log.exception("Failed to load %s",ext)
        if TEST_GUILD_ID and TEST_GUILD_ID.isdigit():
            guild=discord.Object(id=int(TEST_GUILD_ID));self.tree.copy_global_to(guild=guild);await self.tree.sync(guild=guild)
            log.info("Synced commands to test guild %s",TEST_GUILD_ID)
        else:
            await self.tree.sync();log.info("Synced global application commands")
        await self.restore_reminders()
        await self.restore_giveaways()
    async def restore_reminders(self):
        # Persisted reminders are re-scheduled after restarts. Store absolute due timestamps.
        import datetime
        store=JSONStore("reminders.json");data=await store.read();now=discord.utils.utcnow().timestamp()
        for gid,rows in data.items():
            for row in list(rows):
                due=row.get("due")
                if due:
                    self.loop.create_task(self._deliver_reminder(int(gid),row,max(0,due-now)))
    async def _deliver_reminder(self,gid,row,delay):
        await asyncio.sleep(delay)
        try:
            user=self.get_user(int(row["user"])) or await self.fetch_user(int(row["user"]))
            await user.send(f"⏰ Reminder: {row['text']}")
        except Exception:log.exception("Could not deliver reminder")
        await JSONStore("reminders.json").update(lambda d:d.get(str(gid),[]) and d[str(gid)].__setitem__(slice(None),[x for x in d[str(gid)] if x.get("id")!=row.get("id")]))
    async def restore_giveaways(self):
        data=await JSONStore("giveaways.json").read();now=discord.utils.utcnow().timestamp()
        for gid,rows in data.items():
            for row in rows:
                if not row.get("ended"):
                    self.loop.create_task(self._finish_giveaway(int(gid),row,max(0,row.get("end",now)-now)))
    async def _finish_giveaway(self,gid,row,delay):
        await asyncio.sleep(delay)
        await self.wait_until_ready()
        try:
            guild=self.get_guild(gid);channel=guild.get_channel(int(row["channel"])) if guild else None
            if channel:
                message=await channel.fetch_message(int(row["message"]))
                reaction=next((r for r in message.reactions if str(r.emoji)=="🎉"),None)
                users=[u async for u in reaction.users() if not u.bot] if reaction else []
                winners=__import__("random").sample(users,min(int(row.get("winners",1)),len(users))) if users else []
                await message.reply("Winners: "+(", ".join(u.mention for u in winners) if winners else "No valid entries."))
        except Exception:log.exception("Could not finish giveaway %s",row.get("message"))
        await JSONStore("giveaways.json").update(lambda d:next((x.update({"ended":True}) for x in d.get(str(gid),[]) if x.get("message")==row.get("message")),None))
    async def on_ready(self):log.info("Ready as %s (%s)",self.user,self.user.id)
    async def on_app_command_error(self,interaction,error):
        from utils.common import respond
        original=getattr(error,"original",error)
        if isinstance(original,discord.app_commands.errors.MissingPermissions):message="You do not have permission to use this command."
        elif isinstance(original,discord.app_commands.errors.CommandOnCooldown):message=f"Try again in {original.retry_after:.1f} seconds."
        elif isinstance(original,discord.Forbidden):message="Discord denied that action. Check the bot's permissions and role position."
        elif isinstance(original,discord.NotFound):message="The requested Discord item no longer exists."
        else:message="An unexpected error occurred. The issue has been logged."
        log.exception("Application command failed",exc_info=original)
        try:await respond(interaction,message,ephemeral=True)
        except discord.HTTPException:pass

if __name__=="__main__":
    if not TOKEN or TOKEN=="put_your_bot_token_here":
        raise SystemExit("Missing DISCORD_TOKEN. Copy .env.example to .env and add your bot token.")
    CommunityBot().run(TOKEN,log_handler=None)
