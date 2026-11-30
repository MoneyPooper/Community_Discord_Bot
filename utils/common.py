import discord
from datetime import datetime, timezone

COLOR = discord.Color.from_rgb(77, 125, 255)
SUCCESS = discord.Color.green()
ERROR = discord.Color.red()

def embed(title: str, description: str = "", color: discord.Color = COLOR) -> discord.Embed:
    e = discord.Embed(title=title, description=description, color=color, timestamp=datetime.now(timezone.utc))
    e.set_footer(text="Community Bot")
    return e

async def respond(interaction: discord.Interaction, content=None, *, embed_obj=None, ephemeral=True):
    if interaction.response.is_done():
        await interaction.followup.send(content=content, embed=embed_obj, ephemeral=ephemeral)
    else:
        await interaction.response.send_message(content=content, embed=embed_obj, ephemeral=ephemeral)

def can_moderate(actor: discord.Member, target: discord.Member, bot_member: discord.Member) -> bool:
    if actor.id == target.id or target.id == actor.guild.owner_id:
        return False
    if actor.id != actor.guild.owner_id and actor.top_role <= target.top_role:
        return False
    return bot_member.top_role > target.top_role
