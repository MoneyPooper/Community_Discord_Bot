import discord
from discord import app_commands
from discord.ext import commands
from datetime import timedelta
from utils.storage import JSONStore
from utils.common import embed, respond, can_moderate, SUCCESS, ERROR

class Moderation(commands.Cog):
    def __init__(self, bot): self.bot = bot

    async def _check(self, interaction, target):
        if not isinstance(interaction.user, discord.Member):
            await respond(interaction, "This command can only be used in a server."); return False
        bot_member = interaction.guild.me
        if not can_moderate(interaction.user, target, bot_member):
            await respond(interaction, "You or the bot cannot moderate this member due to role hierarchy."); return False
        return True

    async def _log(self, guild_id, user_id, action, reason, moderator):
        store = JSONStore("modlogs.json")
        def mutate(data): data.setdefault(str(guild_id), []).append({"user_id": user_id, "action": action, "reason": reason, "moderator_id": moderator, "at": discord.utils.utcnow().isoformat()})
        await store.update(mutate)

    @app_commands.command(name="ban", description="Ban a server member")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not await self._check(i, member): return
        await member.ban(reason=f"{i.user}: {reason}")
        await self._log(i.guild_id, member.id, "ban", reason, i.user.id)
        await respond(i, embed_obj=embed("Member banned", f"{member.mention} was banned.\nReason: {reason}", SUCCESS))

    @app_commands.command(name="unban", description="Unban a user by ID")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unban(self, i: discord.Interaction, user_id: str, reason: str = "No reason provided"):
        try: user = await self.bot.fetch_user(int(user_id))
        except (ValueError, discord.NotFound): return await respond(i, "User not found. Provide a valid user ID.")
        await i.guild.unban(user, reason=reason); await self._log(i.guild_id, user.id, "unban", reason, i.user.id)
        await respond(i, embed_obj=embed("User unbanned", f"{user} has been unbanned.", SUCCESS))

    @app_commands.command(name="kick", description="Kick a server member")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not await self._check(i, member): return
        await member.kick(reason=reason); await self._log(i.guild_id, member.id, "kick", reason, i.user.id)
        await respond(i, embed_obj=embed("Member kicked", f"{member} was kicked.\nReason: {reason}", SUCCESS))

    @app_commands.command(name="timeout", description="Temporarily timeout a member")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def timeout(self, i: discord.Interaction, member: discord.Member, minutes: app_commands.Range[int, 1, 40320], reason: str = "No reason provided"):
        if not await self._check(i, member): return
        await member.timeout(timedelta(minutes=minutes), reason=reason); await self._log(i.guild_id, member.id, "timeout", reason, i.user.id)
        await respond(i, f"Timed out {member.mention} for {minutes} minutes.", ephemeral=True)

    @app_commands.command(name="untimeout", description="Remove a member timeout")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not await self._check(i, member): return
        await member.timeout(None, reason=reason); await self._log(i.guild_id, member.id, "untimeout", reason, i.user.id)
        await respond(i, f"Removed timeout for {member.mention}.")

    @app_commands.command(name="warn", description="Issue a warning")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(self, i: discord.Interaction, member: discord.Member, reason: str):
        store = JSONStore("warnings.json")
        def mutate(d): d.setdefault(str(i.guild_id), {}).setdefault(str(member.id), []).append({"reason": reason, "moderator": i.user.id, "at": discord.utils.utcnow().isoformat()})
        await store.update(mutate); await self._log(i.guild_id, member.id, "warn", reason, i.user.id)
        await respond(i, f"Warned {member.mention}. Reason: {reason}")

    @app_commands.command(name="warnings", description="View a member's warnings")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warnings(self, i: discord.Interaction, member: discord.Member):
        data = await JSONStore("warnings.json").read(); items = data.get(str(i.guild_id), {}).get(str(member.id), [])
        e = embed(f"Warnings for {member}", "\n".join(f"**{n}.** {x['reason']} · <@{x['moderator']}>" for n, x in enumerate(items, 1)) or "No warnings found.")
        await respond(i, embed_obj=e)

    @app_commands.command(name="clear", description="Delete a number of recent messages")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, i: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
        await i.response.defer(ephemeral=True); deleted = await i.channel.purge(limit=amount)
        await i.followup.send(f"Deleted {len(deleted)} messages.", ephemeral=True)

    @app_commands.command(name="lock", description="Lock the current text channel")
    @app_commands.checks.has_permissions(manage_channels=True)
    async def lock(self, i: discord.Interaction):
        ow = i.channel.overwrites_for(i.guild.default_role); ow.send_messages = False
        await i.channel.set_permissions(i.guild.default_role, overwrite=ow); await respond(i, "Channel locked.", ephemeral=False)

    @app_commands.command(name="unlock", description="Unlock the current text channel")
    @app_commands.checks.has_permissions(manage_channels=True)
    async def unlock(self, i: discord.Interaction):
        ow = i.channel.overwrites_for(i.guild.default_role); ow.send_messages = None
        await i.channel.set_permissions(i.guild.default_role, overwrite=ow); await respond(i, "Channel unlocked.", ephemeral=False)

    @app_commands.command(name="slowmode", description="Set channel slowmode")
    @app_commands.checks.has_permissions(manage_channels=True)
    async def slowmode(self, i: discord.Interaction, seconds: app_commands.Range[int, 0, 21600]):
        await i.channel.edit(slowmode_delay=seconds); await respond(i, f"Slowmode set to {seconds} seconds.")

    @app_commands.command(name="purge", description="Delete messages containing a phrase")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(self, i: discord.Interaction, contains: str, amount: app_commands.Range[int, 1, 100] = 50):
        await i.response.defer(ephemeral=True)
        deleted = await i.channel.purge(limit=amount, check=lambda m: contains.casefold() in m.content.casefold())
        await i.followup.send(f"Deleted {len(deleted)} matching messages.", ephemeral=True)

    @app_commands.command(name="nick", description="Change a member's nickname")
    @app_commands.checks.has_permissions(manage_nicknames=True)
    async def nick(self, i: discord.Interaction, member: discord.Member, nickname: str = None):
        if not await self._check(i, member): return
        await member.edit(nick=nickname); await respond(i, f"Updated nickname for {member.mention}.")

    @app_commands.command(name="massrole", description="Add or remove a role from up to 20 members")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def massrole(self, i: discord.Interaction, role: discord.Role, action: str, members: str):
        if action not in ("add", "remove"): return await respond(i, "Action must be `add` or `remove`.")
        ids = [int(x.strip().strip("<@!>")) for x in members.split(",") if x.strip().strip("<@!>").isdigit()][:20]
        await i.response.defer(ephemeral=True); done = 0
        for uid in ids:
            m = i.guild.get_member(uid)
            if m and role < i.guild.me.top_role and (i.user.id == i.guild.owner_id or i.user.top_role > role):
                await (m.add_roles(role) if action == "add" else m.remove_roles(role)); done += 1
        await i.followup.send(f"Updated {role.mention} for {done} member(s).", ephemeral=True)

    @app_commands.command(name="unwarn", description="Remove a warning by its number")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def unwarn(self, i: discord.Interaction, member: discord.Member, number: app_commands.Range[int, 1, 100]):
        store=JSONStore("warnings.json"); data=await store.read(); rows=data.get(str(i.guild_id),{}).get(str(member.id),[])
        if number>len(rows): return await respond(i,"That warning number does not exist.")
        removed=rows.pop(number-1); await store.write(data); await respond(i,f"Removed warning #{number} for {member.mention}: {removed['reason']}")

    @app_commands.command(name="clearwarnings", description="Clear all warnings for a member")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def clearwarnings(self, i: discord.Interaction, member: discord.Member):
        await JSONStore("warnings.json").update(lambda d:d.setdefault(str(i.guild_id),{}).__setitem__(str(member.id),[]))
        await respond(i,f"Cleared all warnings for {member.mention}.")

    @app_commands.command(name="softban", description="Ban and immediately unban a member to remove recent messages")
    @app_commands.checks.has_permissions(ban_members=True)
    async def softban(self, i: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if not await self._check(i,member): return
        await member.ban(reason=f"Softban: {reason}",delete_message_seconds=86400)
        await i.guild.unban(member,reason="Softban completed")
        await self._log(i.guild_id,member.id,"softban",reason,i.user.id)
        await respond(i,f"Softbanned {member}.")

    @app_commands.command(name="modlogs", description="View recent moderation actions for a member")
    @app_commands.checks.has_permissions(view_audit_log=True)
    async def modlogs(self, i: discord.Interaction, member: discord.Member):
        data = await JSONStore("modlogs.json").read(); rows = data.get(str(i.guild_id), [])
        rows = [x for x in rows if x["user_id"] == member.id][-10:]
        await respond(i, embed_obj=embed(f"Modlogs: {member}", "\n".join(f"**{x['action']}** · {x['reason']} · <@{x['moderator_id']}>" for x in rows) or "No records."))

async def setup(bot): await bot.add_cog(Moderation(bot))
