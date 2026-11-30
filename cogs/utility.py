import ast, operator, time, discord
from discord import app_commands
from discord.ext import commands
from utils.common import embed, respond

class Utility(commands.Cog):
    def __init__(self, bot): self.bot=bot; self.started=time.monotonic()

    @app_commands.command(name="ping", description="Show bot latency")
    async def ping(self,i: discord.Interaction): await respond(i, f"Pong! `{round(self.bot.latency*1000)} ms`")

    @app_commands.command(name="uptime", description="Show bot uptime")
    async def uptime(self,i: discord.Interaction):
        seconds=int(time.monotonic()-self.bot.started_at); d,r=divmod(seconds,86400); h,r=divmod(r,3600); m,s=divmod(r,60)
        await respond(i, f"Uptime: **{d}d {h}h {m}m {s}s**")

    @app_commands.command(name="botinfo", description="Show bot information")
    async def botinfo(self,i: discord.Interaction):
        e=embed(self.bot.user.name, f"Servers: {len(self.bot.guilds)}\nUsers cached: {len(self.bot.users)}\nLibrary: discord.py {discord.__version__}\nPython: {__import__('sys').version.split()[0]}")
        e.set_thumbnail(url=self.bot.user.display_avatar.url); await respond(i, embed_obj=e, ephemeral=False)

    @app_commands.command(name="help", description="Browse bot commands")
    async def help(self,i: discord.Interaction):
        cmds=sorted(c.name for c in self.bot.tree.get_commands())
        await respond(i, embed_obj=embed("Command directory", "`"+"`, `".join(cmds)+"`\n\nUse `/` and Discord's command picker to see descriptions and options."))

    @app_commands.command(name="calculate", description="Evaluate a basic arithmetic expression")
    async def calculate(self,i: discord.Interaction, expression: str):
        ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:operator.pow,ast.Mod:operator.mod,ast.USub:operator.neg,ast.UAdd:operator.pos}
        def ev(n):
            if isinstance(n,ast.Expression): return ev(n.body)
            if isinstance(n,ast.Constant) and type(n.value) in (int,float): return n.value
            if isinstance(n,ast.BinOp) and type(n.op) in ops: return ops[type(n.op)](ev(n.left),ev(n.right))
            if isinstance(n,ast.UnaryOp) and type(n.op) in ops: return ops[type(n.op)](ev(n.operand))
            raise ValueError("Unsupported expression")
        try:
            tree=ast.parse(expression,mode="eval")
            if len(list(ast.walk(tree)))>30: raise ValueError("Expression too long")
            result=ev(tree)
            if abs(result)>10**100: raise ValueError("Result too large")
            await respond(i, f"`{expression}` = **{result}**")
        except (ValueError,ZeroDivisionError,OverflowError,SyntaxError): await respond(i,"Invalid or unsupported arithmetic expression.")

    @app_commands.command(name="choose", description="Choose randomly from a comma-separated list")
    async def choose(self,i: discord.Interaction, options: str):
        import random
        values=[x.strip() for x in options.split(",") if x.strip()]
        if len(values)<2: return await respond(i,"Provide at least two comma-separated options.")
        await respond(i, f"I choose: **{random.choice(values)}**")

    @app_commands.command(name="timestamp", description="Generate a Discord timestamp")
    async def timestamp(self,i: discord.Interaction, unix_seconds: int, style: str = "F"):
        if style not in "tTdDfFR": return await respond(i,"Style must be one of t, T, d, D, f, F, or R.")
        await respond(i, f"`<t:{unix_seconds}:{style}>`\n<t:{unix_seconds}:{style}>")

    @app_commands.command(name="permissions", description="Inspect your or another member's channel permissions")
    async def permissions(self,i: discord.Interaction, member: discord.Member = None, channel: discord.TextChannel = None):
        m=member or i.user; c=channel or i.channel; p=c.permissions_for(m)
        names=[name.replace('_',' ').title() for name,value in p if value]
        await respond(i, embed_obj=embed(f"Permissions for {m} in #{c.name}", ", ".join(names) or "No permissions"))

    @app_commands.command(name="translate", description="Translate text using MyMemory's public translation endpoint")
    async def translate(self,i: discord.Interaction, text: str, target_language: str, source_language: str = "auto"):
        import aiohttp
        await i.response.defer(ephemeral=True)
        url="https://api.mymemory.translated.net/get"
        params={"q":text[:500],"langpair":f"{source_language}|{target_language}"}
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(url,params=params,timeout=15) as r: data=await r.json()
            translated=data.get("responseData",{}).get("translatedText")
            if not translated: raise ValueError("No translation returned")
            await i.followup.send(embed=embed("Translation",translated),ephemeral=True)
        except Exception: await i.followup.send("Translation service unavailable. Try again later.",ephemeral=True)

async def setup(bot): await bot.add_cog(Utility(bot))
