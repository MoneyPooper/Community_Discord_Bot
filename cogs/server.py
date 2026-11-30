import discord
from discord import app_commands
from discord.ext import commands
from utils.common import embed, respond
from utils.storage import JSONStore

class Server(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @app_commands.command(name="serverinfo", description="Show server information")
    async def serverinfo(self, i: discord.Interaction):
        g=i.guild; e=embed(g.name, f"Owner: <@{g.owner_id}>\nMembers: {g.member_count}\nCreated: <t:{int(g.created_at.timestamp())}:F>\nBoosts: {g.premium_subscription_count}\nChannels: {len(g.channels)}\nRoles: {len(g.roles)}")
        if g.icon: e.set_thumbnail(url=g.icon.url)
        await respond(i, embed_obj=e, ephemeral=False)

    @app_commands.command(name="userinfo", description="Show information about a user")
    async def userinfo(self, i: discord.Interaction, member: discord.Member = None):
        m=member or i.user; e=embed(str(m), f"ID: `{m.id}`\nJoined: <t:{int(m.joined_at.timestamp())}:R>\nCreated: <t:{int(m.created_at.timestamp())}:R>\nTop role: {m.top_role.mention}\nRoles: {len(m.roles)-1}")
        e.set_thumbnail(url=m.display_avatar.url); await respond(i, embed_obj=e, ephemeral=False)

    @app_commands.command(name="avatar", description="Display a user's avatar")
    async def avatar(self, i: discord.Interaction, user: discord.User = None):
        u=user or i.user; e=embed(f"{u}'s avatar"); e.set_image(url=u.display_avatar.url); await respond(i, embed_obj=e, ephemeral=False)

    @app_commands.command(name="roleinfo", description="Show role details")
    async def roleinfo(self, i: discord.Interaction, role: discord.Role):
        await respond(i, embed_obj=embed(role.name, f"ID: `{role.id}`\nMembers: {len(role.members)}\nColor: `{role.color}`\nHoisted: {role.hoist}\nMentionable: {role.mentionable}\nPosition: {role.position}"))

    @app_commands.command(name="channelinfo", description="Show channel details")
    async def channelinfo(self, i: discord.Interaction, channel: discord.TextChannel = None):
        c=channel or i.channel; await respond(i, embed_obj=embed(c.name, f"ID: `{c.id}`\nType: {type(c).__name__}\nCreated: <t:{int(c.created_at.timestamp())}:R>"))

    @app_commands.command(name="roles", description="List server roles")
    async def roles(self, i: discord.Interaction):
        names=[r.mention for r in reversed(i.guild.roles) if r.name != "@everyone"]
        await respond(i, embed_obj=embed("Server roles", " · ".join(names[:80]) or "No roles."))

    @app_commands.command(name="membercount", description="Show member statistics")
    async def membercount(self, i: discord.Interaction):
        g=i.guild; await respond(i, embed_obj=embed("Member statistics", f"Total: **{g.member_count}**\nHumans cached: **{sum(not m.bot for m in g.members)}**\nBots cached: **{sum(m.bot for m in g.members)}**"), ephemeral=False)

    @app_commands.command(name="poll", description="Create a simple reaction poll")
    async def poll(self, i: discord.Interaction, question: str, option_a: str, option_b: str, option_c: str = None):
        e=embed(f"📊 {question}", f"🇦 {option_a}\n🇧 {option_b}" + (f"\n🇨 {option_c}" if option_c else ""))
        await i.response.send_message(embed=e); msg=await i.original_response()
        for r in ["🇦","🇧"] + (["🇨"] if option_c else []): await msg.add_reaction(r)

    @app_commands.command(name="embed", description="Send a custom embed")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def custom_embed(self, i: discord.Interaction, title: str, description: str, color: str = "#4D7DFF"):
        try: c=discord.Color(int(color.replace("#", ""), 16))
        except ValueError: return await respond(i, "Invalid color. Use a hex color such as #4D7DFF.")
        await i.channel.send(embed=embed(title, description, c)); await respond(i, "Embed sent.")

    @app_commands.command(name="announce", description="Publish a server announcement")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def announce(self, i: discord.Interaction, message: str, channel: discord.TextChannel = None):
        target=channel or i.channel; await target.send(embed=embed("📢 Announcement", message)); await respond(i, f"Announcement sent to {target.mention}.")

    @app_commands.command(name="stealemoji", description="Add an emoji from its URL")
    @app_commands.checks.has_permissions(manage_emojis_and_stickers=True)
    async def stealemoji(self, i: discord.Interaction, name: str, image_url: str):
        import aiohttp
        if not image_url.startswith("https://"): return await respond(i, "Use a valid HTTPS image URL.")
        async with aiohttp.ClientSession() as s:
            async with s.get(image_url) as r:
                if r.status != 200: return await respond(i, "Could not download that image.")
                data=await r.read()
        emoji=await i.guild.create_custom_emoji(name=name[:32], image=data, reason=f"Added by {i.user}")
        await respond(i, f"Created {emoji}.")

    @app_commands.command(name="afk", description="Set your AFK status")
    async def afk(self, i: discord.Interaction, reason: str = "AFK"):
        store=JSONStore("afk.json"); await store.update(lambda d: d.setdefault(str(i.guild_id), {}).__setitem__(str(i.user.id), reason))
        await respond(i, f"AFK status set: {reason}")

    @app_commands.command(name="rolecreate", description="Create a server role")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def rolecreate(self, i: discord.Interaction, name: str, color: str = "#4D7DFF"):
        try: value=discord.Color(int(color.replace("#",""),16))
        except ValueError: return await respond(i,"Use a valid hex color such as #4D7DFF.")
        role=await i.guild.create_role(name=name[:100],color=value,reason=f"Created by {i.user}")
        await respond(i,f"Created role {role.mention}.")

    @app_commands.command(name="roledelete", description="Delete a server role")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def roledelete(self, i: discord.Interaction, role: discord.Role):
        if role>=i.guild.me.top_role or (i.user.id!=i.guild.owner_id and role>=i.user.top_role): return await respond(i,"That role is above your or the bot's role.")
        await role.delete(reason=f"Deleted by {i.user}"); await respond(i,"Role deleted.")

    @app_commands.command(name="remindme", description="Set a reminder in minutes")
    async def remindme(self, i: discord.Interaction, minutes: app_commands.Range[int, 1, 10080], reminder: str):
        import asyncio
        store=JSONStore("reminders.json"); due=discord.utils.utcnow().timestamp()+minutes*60
        rid=f"{i.guild_id}-{i.user.id}-{int(due)}"
        row={"id":rid,"user":i.user.id,"text":reminder,"minutes":minutes,"due":due,"created":discord.utils.utcnow().isoformat()}
        await store.update(lambda d: d.setdefault(str(i.guild_id), []).append(row))
        await respond(i, f"Reminder set for {minutes} minute(s). I'll message you when it's due.")
        async def later():
            await asyncio.sleep(minutes*60)
            try: await i.user.send(f"⏰ Reminder: {reminder}")
            except discord.HTTPException: pass
            await store.update(lambda d: d.get(str(i.guild_id), []) and d[str(i.guild_id)].__setitem__(slice(None), [x for x in d[str(i.guild_id)] if x['id'] != rid]))
        self.bot.loop.create_task(later())

async def setup(bot): await bot.add_cog(Server(bot))
