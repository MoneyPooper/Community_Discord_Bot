import asyncio, json, random, re, discord
from discord import app_commands
from discord.ext import commands
from config import DEFAULT_GUILD_CONFIG, BACKUP_DIR
from utils.storage import JSONStore
from utils.common import embed, respond

class TicketView(discord.ui.View):
    def __init__(self,bot): super().__init__(timeout=None); self.bot=bot
    @discord.ui.button(label="Create ticket",style=discord.ButtonStyle.success,custom_id="ticket:create")
    async def create(self,i: discord.Interaction,b):
        store=JSONStore("tickets.json"); data=await store.read(); existing=[x for x in data.get(str(i.guild_id),[]) if x.get("opener")==i.user.id and not x.get("closed")]
        if existing:return await respond(i,"You already have an open ticket.")
        cfg=(await JSONStore("config.json").read()).get(str(i.guild_id),{}); category=i.guild.get_channel(cfg.get("ticket_category")) if cfg.get("ticket_category") else None
        overwrites={i.guild.default_role:discord.PermissionOverwrite(view_channel=False),i.user:discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True),i.guild.me:discord.PermissionOverwrite(view_channel=True,send_messages=True,manage_channels=True)}
        role=i.guild.get_role(cfg.get("ticket_support_role")) if cfg.get("ticket_support_role") else None
        if role:overwrites[role]=discord.PermissionOverwrite(view_channel=True,send_messages=True,read_message_history=True)
        channel=await i.guild.create_text_channel(f"ticket-{i.user.name[:15]}".lower(),category=category,overwrites=overwrites,reason="Support ticket")
        data.setdefault(str(i.guild_id),[]).append({"channel":channel.id,"opener":i.user.id,"closed":False}); await store.write(data)
        await channel.send(f"{i.user.mention} Support team: please describe your issue.",view=TicketCloseView())
        await respond(i,f"Your ticket is ready: {channel.mention}")
class TicketCloseView(discord.ui.View):
    def __init__(self):super().__init__(timeout=None)
    @discord.ui.button(label="Close ticket",style=discord.ButtonStyle.danger,custom_id="ticket:close")
    async def close(self,i: discord.Interaction,b):
        if not isinstance(i.channel,discord.TextChannel):return
        data=await JSONStore("tickets.json").read(); rows=data.get(str(i.guild_id),[]); row=next((x for x in rows if x.get("channel")==i.channel.id),None)
        if not row:return await respond(i,"This channel is not a tracked ticket.")
        cfg=(await JSONStore("config.json").read()).get(str(i.guild_id),{}); support=cfg.get("ticket_support_role")
        if i.user.id!=row["opener"] and not i.user.guild_permissions.manage_channels and not (support and any(r.id==support for r in i.user.roles)):
            return await respond(i,"Only the ticket opener or support team can close this ticket.")
        row["closed"]=True; await JSONStore("tickets.json").write(data)
        await respond(i,"Ticket closed. This channel will be deleted in 5 seconds.")
        await asyncio.sleep(5)
        try:await i.channel.delete(reason="Ticket closed")
        except discord.HTTPException:pass

class PersistentRoleView(discord.ui.View):
    def __init__(self,role_id:int):
        super().__init__(timeout=None)
        button=discord.ui.Button(label="Toggle role",style=discord.ButtonStyle.primary,custom_id=f"role-toggle:{role_id}")
        async def callback(interaction:discord.Interaction):
            role=interaction.guild.get_role(role_id) if interaction.guild else None
            if role is None:return await respond(interaction,"That role no longer exists.")
            if role>=interaction.guild.me.top_role:return await respond(interaction,"The bot cannot manage that role.")
            member=interaction.user
            try:
                if role in member.roles:
                    await member.remove_roles(role,reason="Self-assignable role toggle")
                    message=f"Removed {role.mention}."
                else:
                    await member.add_roles(role,reason="Self-assignable role toggle")
                    message=f"Added {role.mention}."
                await respond(interaction,message)
            except discord.Forbidden:await respond(interaction,"I do not have permission to manage that role.")
        button.callback=callback
        self.add_item(button)

class Advanced(commands.Cog):
    def __init__(self,bot):self.bot=bot;self.bot.add_view(TicketView(bot));self.bot.add_view(TicketCloseView());self.xp_cooldowns={}
    async def cog_load(self):
        records=await JSONStore("reactionroles.json").read()
        for guild_rows in records.values():
            for row in guild_rows:
                try:self.bot.add_view(PersistentRoleView(int(row["role"])),message_id=int(row["message"]))
                except (KeyError,TypeError,ValueError):pass

    @commands.Cog.listener()
    async def on_message(self,m):
        if m.author.bot or not m.guild:return
        now=discord.utils.utcnow().timestamp();key=(m.guild.id,m.author.id)
        if now-self.xp_cooldowns.get(key,0)<60:return
        self.xp_cooldowns[key]=now;store=JSONStore("levels.json");level_up=None
        def mutate(d):
            nonlocal level_up
            user=d.setdefault(str(m.guild.id),{}).setdefault(str(m.author.id),{"xp":0,"level":0,"messages":0})
            user["messages"]+=1;user["xp"]+=random.randint(10,20);new=user["xp"]//(100*(user["level"]+1))
            if new>user["level"]:user["level"]=new;level_up=new
        cfg=(await JSONStore("config.json").read()).get(str(m.guild.id),{})
        if cfg.get("xp_enabled",True):
            await store.update(mutate)
            if level_up:
                ch=m.guild.get_channel(cfg.get("level_channel")) if cfg.get("level_channel") else m.channel
                try:await ch.send(f"🎉 {m.author.mention} reached level **{level_up}**!")
                except discord.HTTPException:pass

    @app_commands.command(name="ticket",description="Post a support ticket creation panel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def ticket(self,i: discord.Interaction):
        await i.channel.send(embed=embed("Support tickets","Click below to open a private support channel."),view=TicketView(self.bot));await respond(i,"Ticket panel posted.")

    @app_commands.command(name="set_ticket",description="Configure ticket category and support role")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def set_ticket(self,i: discord.Interaction,category:discord.CategoryChannel=None,support_role:discord.Role=None):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).update({"ticket_category":category.id if category else None,"ticket_support_role":support_role.id if support_role else None}))
        await respond(i,"Ticket settings saved.")

    @app_commands.command(name="setsuggestions",description="Configure the suggestion submission channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setsuggestions(self,i: discord.Interaction,channel:discord.TextChannel=None):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__("suggestion_channel",channel.id if channel else None))
        await respond(i,f"Suggestion channel {'set to '+channel.mention if channel else 'disabled'}.")

    @app_commands.command(name="xp_toggle",description="Enable or disable the leveling system")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def xp_toggle(self,i: discord.Interaction,enabled:bool):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__("xp_enabled",enabled))
        await respond(i,f"Leveling {'enabled' if enabled else 'disabled'}.")

    @app_commands.command(name="automodaction",description="Choose whether automod deletes or times out violators")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def automodaction(self,i: discord.Interaction,action:str):
        if action not in ("delete","timeout"):return await respond(i,"Action must be `delete` or `timeout`.")
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__("automod_action",action))
        await respond(i,f"Automod action set to **{action}**.")

    @app_commands.command(name="ticketclose",description="Close the current support ticket")
    async def ticketclose(self,i: discord.Interaction):
        ch=i.channel; data=await JSONStore("tickets.json").read(); row=next((x for x in data.get(str(i.guild_id),[]) if x.get("channel")==ch.id and not x.get("closed")),None)
        if not row:return await respond(i,"This is not an open ticket.")
        cfg=(await JSONStore("config.json").read()).get(str(i.guild_id),{}); role_id=cfg.get("ticket_support_role")
        if i.user.id!=row["opener"] and not i.user.guild_permissions.manage_channels and not any(r.id==role_id for r in getattr(i.user,"roles",[]) if role_id):return await respond(i,"Only the opener or support team can close this ticket.")
        row["closed"]=True;await JSONStore("tickets.json").write(data);await respond(i,"Closing ticket in 5 seconds.")
        await asyncio.sleep(5);await ch.delete(reason="Ticket closed")

    @app_commands.command(name="suggest",description="Submit a server suggestion")
    async def suggest(self,i: discord.Interaction,suggestion:str):
        cfg=(await JSONStore("config.json").read()).get(str(i.guild_id),{});ch=i.guild.get_channel(cfg.get("suggestion_channel")) if cfg.get("suggestion_channel") else None
        if not ch:return await respond(i,"Suggestions are not configured. Ask an administrator to set a suggestion channel.")
        e=embed("New suggestion",suggestion);e.set_footer(text=f"Submitted by {i.user} · ID {i.user.id}")
        msg=await ch.send(embed=e);await msg.add_reaction("👍");await msg.add_reaction("👎")
        await JSONStore("suggestions.json").update(lambda d:d.setdefault(str(i.guild_id),[]).append({"message":msg.id,"author":i.user.id,"text":suggestion,"status":"pending"}))
        await respond(i,"Your suggestion has been submitted.")

    @app_commands.command(name="suggestions",description="View recent suggestions")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def suggestions(self,i: discord.Interaction):
        rows=(await JSONStore("suggestions.json").read()).get(str(i.guild_id),[])[-10:]
        await respond(i,embed_obj=embed("Recent suggestions","\n".join(f"`{x['message']}` <@{x['author']}>: {x['text'][:120]} [{x['status']}]" for x in rows) or "No suggestions."))

    @app_commands.command(name="giveaway",description="Start a timed giveaway")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def giveaway(self,i: discord.Interaction,prize:str,minutes:app_commands.Range[int,1,10080],winners:app_commands.Range[int,1,10]=1):
        await i.response.defer(ephemeral=True);end=discord.utils.utcnow().timestamp()+minutes*60
        msg=await i.channel.send(embed=embed("🎉 Giveaway",f"Prize: **{prize}**\nWinners: {winners}\nEnds <t:{int(end)}:R>\nReact with 🎉 to enter!"));await msg.add_reaction("🎉")
        await JSONStore("giveaways.json").update(lambda d:d.setdefault(str(i.guild_id),[]).append({"message":msg.id,"channel":i.channel_id,"prize":prize,"end":end,"winners":winners,"ended":False}))
        await i.followup.send("Giveaway started.",ephemeral=True)
        async def finish():
            await asyncio.sleep(minutes*60)
            try:
                m=await i.channel.fetch_message(msg.id);users=[u async for u in m.reactions[0].users() if not u.bot];picked=random.sample(users,min(winners,len(users))) if users else []
                await m.reply("Winners: "+(", ".join(u.mention for u in picked) if picked else "No valid entries."))
                await JSONStore("giveaways.json").update(lambda d:next((x.update({"ended":True}) for x in d.get(str(i.guild_id),[]) if x["message"]==msg.id),None))
            except discord.HTTPException:pass
        self.bot.loop.create_task(finish())

    @app_commands.command(name="giveaway_end",description="End a giveaway early by message ID")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def giveaway_end(self,i: discord.Interaction,message_id:str):
        try:mid=int(message_id);rows=(await JSONStore("giveaways.json").read()).get(str(i.guild_id),[]);row=next(x for x in rows if x["message"]==mid and not x["ended"]);ch=i.guild.get_channel(row["channel"]);msg=await ch.fetch_message(mid);users=[u async for u in msg.reactions[0].users() if not u.bot];w=random.sample(users,min(row["winners"],len(users))) if users else []
        except (ValueError,StopIteration,AttributeError,discord.HTTPException):return await respond(i,"Active giveaway not found.")
        await JSONStore("giveaways.json").update(lambda d:next((x.update({"ended":True}) for x in d.get(str(i.guild_id),[]) if x["message"]==mid),None));await msg.reply("Winners: "+(", ".join(u.mention for u in w) if w else "No valid entries."));await respond(i,"Giveaway ended.")

    @app_commands.command(name="level",description="View a member's level")
    async def level(self,i: discord.Interaction,member:discord.Member=None):
        m=member or i.user;u=(await JSONStore("levels.json").read()).get(str(i.guild_id),{}).get(str(m.id),{"xp":0,"level":0,"messages":0})
        await respond(i,embed_obj=embed(f"Level: {m.display_name}",f"Level: **{u['level']}**\nXP: **{u['xp']}**\nMessages: **{u['messages']}**"),ephemeral=False)

    @app_commands.command(name="leaderboard",description="Show the server XP leaderboard")
    async def leaderboard(self,i: discord.Interaction):
        rows=(await JSONStore("levels.json").read()).get(str(i.guild_id),{});top=sorted(rows.items(),key=lambda x:x[1].get("xp",0),reverse=True)[:10]
        await respond(i,embed_obj=embed("XP leaderboard","\n".join(f"**{n}.** <@{uid}> · Level {v['level']} · {v['xp']} XP" for n,(uid,v) in enumerate(top,1)) or "No activity yet."),ephemeral=False)

    @app_commands.command(name="setlevelchannel",description="Set the level-up announcement channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setlevelchannel(self,i: discord.Interaction,channel:discord.TextChannel=None):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__("level_channel",channel.id if channel else None));await respond(i,f"Level channel {'set to '+channel.mention if channel else 'reset'}.")

    @app_commands.command(name="reactionrole",description="Post a button that grants a selected role")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def reactionrole(self,i: discord.Interaction,role:discord.Role,label:str="Get role"):
        if role>=i.guild.me.top_role:return await respond(i,"That role is above the bot's highest role.")
        view=PersistentRoleView(role.id);message=await i.channel.send(embed=embed("Self-assignable role",f"Click below to toggle {role.mention}."),view=view)
        await JSONStore("reactionroles.json").update(lambda d:d.setdefault(str(i.guild_id),[]).append({"message":message.id,"channel":i.channel_id,"role":role.id}))
        await respond(i,"Persistent reaction-role button posted.")

    @app_commands.command(name="starboard",description="Configure the starboard channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def starboard(self,i: discord.Interaction,channel:discord.TextChannel,threshold:app_commands.Range[int,1,20]=3):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).update({"starboard_channel":channel.id,"starboard_threshold":threshold}));await respond(i,f"Starboard configured in {channel.mention} at {threshold} stars.")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self,payload):
        if str(payload.emoji)!="⭐" or payload.member is None or payload.member.bot:return
        guild=self.bot.get_guild(payload.guild_id)
        if not guild:return
        cfg=(await JSONStore("config.json").read()).get(str(guild.id),{});target=guild.get_channel(cfg.get("starboard_channel")) if cfg.get("starboard_channel") else None
        if not target:return
        ch=guild.get_channel(payload.channel_id)
        try:msg=await ch.fetch_message(payload.message_id)
        except discord.HTTPException:return
        reaction=next((r for r in msg.reactions if str(r.emoji)=="⭐"),None)
        if reaction and reaction.count>=cfg.get("starboard_threshold",3):
            store=JSONStore("starboard.json");data=await store.read();seen=data.setdefault(str(guild.id),[])
            if msg.id not in seen:
                await target.send(embed=embed("⭐ Starred message",f"{msg.content[:1800]}\n\n[Jump to message]({msg.jump_url})\nBy {msg.author.mention} in {msg.channel.mention}"));seen.append(msg.id);await store.write(data)

    @app_commands.command(name="logging",description="Set the server event log channel")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def logging(self,i: discord.Interaction,channel:discord.TextChannel=None):
        await JSONStore("config.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__("log_channel",channel.id if channel else None));await respond(i,f"Logging channel {'set to '+channel.mention if channel else 'disabled'}.")

    @commands.Cog.listener()
    async def on_message_delete(self,m):
        if not m.guild or m.author.bot:return
        cfg=(await JSONStore("config.json").read()).get(str(m.guild.id),{});ch=m.guild.get_channel(cfg.get("log_channel")) if cfg.get("log_channel") else None
        if ch:
            try:await ch.send(embed=embed("Message deleted",f"Author: {m.author.mention}\nChannel: {m.channel.mention}\nContent: {m.content[:1500] or '[no text]'}"))
            except discord.HTTPException:pass

    @app_commands.command(name="customcommand",description="Create a safe text-response custom command")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def customcommand(self,i: discord.Interaction,name:str,response:str):
        name=name.lower().strip()
        if not re.fullmatch(r"[a-z0-9_-]{2,32}",name):return await respond(i,"Use 2-32 lowercase letters, numbers, underscores, or hyphens.")
        await JSONStore("customcommands.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__(name,response[:1800]));await respond(i,f"Custom command `{name}` saved. Members can run it by sending `!{name}`. It only sends text and cannot execute code.")

    @app_commands.command(name="backup",description="Export supported server configuration to JSON")
    @app_commands.checks.has_permissions(administrator=True)
    async def backup(self,i: discord.Interaction):
        await i.response.defer(ephemeral=True)
        names=["config.json","warnings.json","modlogs.json","tickets.json","suggestions.json","giveaways.json","reminders.json","levels.json","afk.json","autoroles.json","reactionroles.json","customcommands.json","starboard.json","logging.json"]
        payload={name:(await JSONStore(name).read()).get(str(i.guild_id),{}) for name in names}
        file=discord.File(fp=__import__('io').BytesIO(json.dumps(payload,indent=2).encode()),filename=f"guild-{i.guild_id}-backup.json")
        await i.followup.send("Your JSON configuration backup:",file=file,ephemeral=True)

async def setup(bot):await bot.add_cog(Advanced(bot))
