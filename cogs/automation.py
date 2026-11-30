import re, discord
from discord import app_commands
from discord.ext import commands
from config import DEFAULT_GUILD_CONFIG
from utils.storage import JSONStore
from utils.common import embed, respond

class Automation(commands.Cog):
    def __init__(self,bot): self.bot=bot; self.recent={}
    async def cfg(self,gid):
        data=await JSONStore("config.json").read(); cfg=DEFAULT_GUILD_CONFIG.copy(); cfg.update(data.get(str(gid),{})); return cfg
    async def setcfg(self,gid,key,value):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(gid),{}).__setitem__(key,value))

    @commands.Cog.listener()
    async def on_member_join(self,member):
        cfg=await self.cfg(member.guild.id)
        if cfg.get("autorole_id"):
            role=member.guild.get_role(int(cfg["autorole_id"]))
            if role:
                try: await member.add_roles(role,reason="Configured autorole")
                except discord.HTTPException: pass
        if cfg.get("welcome_channel"):
            ch=member.guild.get_channel(int(cfg["welcome_channel"]))
            if ch:
                msg=cfg.get("welcome_message","Welcome {mention} to {server}!").format(mention=member.mention,name=member.name,server=member.guild.name,count=member.guild.member_count)
                try: await ch.send(embed=embed("Welcome!",msg))
                except discord.HTTPException: pass

    @commands.Cog.listener()
    async def on_member_remove(self,member):
        cfg=await self.cfg(member.guild.id)
        if cfg.get("goodbye_channel"):
            ch=member.guild.get_channel(int(cfg["goodbye_channel"]))
            if ch:
                msg=cfg.get("goodbye_message","{name} has left the server.").format(name=member.name,server=member.guild.name)
                try: await ch.send(embed=embed("Goodbye",msg))
                except discord.HTTPException: pass

    @commands.Cog.listener()
    async def on_message(self,message):
        if message.author.bot or not message.guild: return
        # AFK status and return notification
        afk=JSONStore("afk.json"); data=await afk.read(); guild=data.get(str(message.guild.id),{})
        if str(message.author.id) in guild:
            guild.pop(str(message.author.id),None); await afk.write(data)
            try: await message.reply("Welcome back! Your AFK status has been cleared.",delete_after=8)
            except discord.HTTPException: pass
        for user in message.mentions:
            reason=guild.get(str(user.id))
            if reason:
                try: await message.reply(f"{user.display_name} is AFK: {reason}",delete_after=12)
                except discord.HTTPException: pass
        cfg=await self.cfg(message.guild.id); content=message.content
        violation=None
        if cfg.get("anti_invite") and re.search(r"discord(?:\.gg|\.com/invite)/[\w-]+",content,re.I): violation="Discord invites are not allowed."
        elif cfg.get("anti_link") and re.search(r"https?://",content,re.I): violation="Links are not allowed."
        elif cfg.get("anti_mention") and len(message.mentions)>5: violation="Mention spam is not allowed."
        elif any(w.casefold() in content.casefold() for w in cfg.get("blocked_words",[])): violation="That message contains a blocked word."
        if cfg.get("anti_spam"):
            key=(message.guild.id,message.author.id); now=discord.utils.utcnow().timestamp(); history=[t for t in self.recent.get(key,[]) if now-t<6]; history.append(now); self.recent[key]=history
            if len(history)>=6: violation="Please slow down. Spam is not allowed."
        if violation:
            try:
                await message.delete()
                if cfg.get("automod_action")=="timeout" and isinstance(message.author,discord.Member): await message.author.timeout(discord.utils.utcnow()+__import__('datetime').timedelta(minutes=2),reason="Automod")
                await message.channel.send(f"{message.author.mention} {violation}",delete_after=6)
            except discord.HTTPException: pass
            return
        # Safe JSON-backed custom text commands: !name (no code execution).
        if content.startswith("!"):
            custom=(await JSONStore("customcommands.json").read()).get(str(message.guild.id),{})
            reply=custom.get(content[1:].strip().lower())
            if reply:
                try: await message.channel.send(reply[:1800])
                except discord.HTTPException: pass
                return
        response=cfg.get("custom_responses",{}).get(content.casefold())
        if response:
            try: await message.channel.send(response)
            except discord.HTTPException: pass

    @app_commands.command(name="setwelcome",description="Configure welcome channel and message")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setwelcome(self,i: discord.Interaction,channel:discord.TextChannel,message:str="Welcome {mention} to {server}!"):
        await self.setcfg(i.guild_id,"welcome_channel",channel.id); await self.setcfg(i.guild_id,"welcome_message",message)
        await respond(i,f"Welcome messages will be sent in {channel.mention}. Placeholders: {{mention}}, {{name}}, {{server}}, {{count}}.")

    @app_commands.command(name="setgoodbye",description="Configure goodbye channel and message")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setgoodbye(self,i: discord.Interaction,channel:discord.TextChannel,message:str="{name} has left the server."):
        await self.setcfg(i.guild_id,"goodbye_channel",channel.id); await self.setcfg(i.guild_id,"goodbye_message",message); await respond(i,f"Goodbye messages configured for {channel.mention}.")

    @app_commands.command(name="autorole",description="Set or disable the join autorole")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def autorole(self,i: discord.Interaction,role:discord.Role=None):
        if role and (role>=i.guild.me.top_role or role>=i.user.top_role and i.user.id!=i.guild.owner_id): return await respond(i,"That role is above your or the bot's role.")
        await self.setcfg(i.guild_id,"autorole_id",role.id if role else None); await respond(i,f"Autorole {'set to '+role.mention if role else 'disabled'}.")

    @app_commands.command(name="automod",description="Toggle an automod protection")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def automod(self,i: discord.Interaction,filter_name:str,enabled:bool):
        keys={"links":"anti_link","invites":"anti_invite","spam":"anti_spam","mentions":"anti_mention"}
        key=keys.get(filter_name.lower())
        if not key:return await respond(i,"Filter must be links, invites, spam, or mentions.")
        await self.setcfg(i.guild_id,key,enabled); await respond(i,f"{filter_name.title()} filter {'enabled' if enabled else 'disabled'}.")

    @app_commands.command(name="blockword",description="Add a word to the automod block list")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def blockword(self,i: discord.Interaction,word:str):
        def mutate(d):
            arr=d.setdefault(str(i.guild_id),{}).setdefault("blocked_words",[])
            if word.casefold() not in [x.casefold() for x in arr]:arr.append(word[:60])
        await JSONStore("config.json").update(mutate); await respond(i,"Blocked word added.")

    @app_commands.command(name="autoresponse",description="Add a custom exact-match response")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def autoresponse(self,i: discord.Interaction,trigger:str,response:str):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).setdefault("custom_responses",{}).__setitem__(trigger.casefold()[:100],response[:1500]))
        await respond(i,"Custom response saved.")

async def setup(bot): await bot.add_cog(Automation(bot))
