import random, discord
from discord import app_commands
from discord.ext import commands
from utils.common import embed, respond

JOKES=["Why do programmers prefer dark mode? Because light attracts bugs.","Why was the computer cold? It left its Windows open.","I told my computer I needed a break. It said no problem and froze."]
FACTS=["Octopuses have three hearts.","A day on Venus is longer than its year.","Honey can remain edible for a very long time when stored properly.","Bananas are berries in botanical terms."]
QUOTES=["Great things are done by a series of small things brought together. — Vincent van Gogh","It always seems impossible until it's done. — Nelson Mandela","The secret of getting ahead is getting started. — Mark Twain"]
TRIVIA=[("What is the largest planet in our solar system?",["Earth","Jupiter","Mars","Venus"],1),("Which language is primarily used to style web pages?",["HTML","Python","CSS","SQL"],2),("What is the chemical symbol for gold?",["Ag","Au","Fe","Go"],1)]

class RPSView(discord.ui.View):
    def __init__(self,user_id): super().__init__(timeout=60); self.user_id=user_id
    @discord.ui.button(label="Rock",style=discord.ButtonStyle.primary,emoji="🪨")
    async def rock(self,i: discord.Interaction,b): await self.play(i,"rock")
    @discord.ui.button(label="Paper",style=discord.ButtonStyle.primary,emoji="📄")
    async def paper(self,i: discord.Interaction,b): await self.play(i,"paper")
    @discord.ui.button(label="Scissors",style=discord.ButtonStyle.primary,emoji="✂️")
    async def scissors(self,i: discord.Interaction,b): await self.play(i,"scissors")
    async def play(self,i: discord.Interaction,choice):
        if i.user.id!=self.user_id: return await i.response.send_message("This game belongs to someone else.",ephemeral=True)
        bot=random.choice(["rock","paper","scissors"]); outcome="It's a draw!" if bot==choice else ("You win!" if (choice,bot) in [("rock","scissors"),("paper","rock"),("scissors","paper")] else "I win!")
        for c in self.children: c.disabled=True
        await i.response.edit_message(content=f"You chose **{choice}**. I chose **{bot}**. {outcome}",view=self)

class Entertainment(commands.Cog):
    def __init__(self,bot): self.bot=bot
    @app_commands.command(name="8ball",description="Ask the magic 8-ball")
    async def eightball(self,i: discord.Interaction,question:str): await respond(i,random.choice(["It is certain.","Without a doubt.","Ask again later.","Outlook unclear.","Probably not.","Signs point to yes."]))
    @app_commands.command(name="joke",description="Get a random joke")
    async def joke(self,i: discord.Interaction): await respond(i,random.choice(JOKES))
    @app_commands.command(name="fact",description="Get a random fact")
    async def fact(self,i: discord.Interaction): await respond(i,random.choice(FACTS))
    @app_commands.command(name="coinflip",description="Flip a coin")
    async def coinflip(self,i: discord.Interaction): await respond(i,random.choice(["🪙 Heads!","🪙 Tails!"]))
    @app_commands.command(name="dice",description="Roll one or more dice")
    async def dice(self,i: discord.Interaction,count:app_commands.Range[int,1,10]=1,sides:app_commands.Range[int,2,100]=6):
        rolls=[random.randint(1,sides) for _ in range(count)]; await respond(i,f"🎲 {rolls} · Total: **{sum(rolls)}**")
    @app_commands.command(name="rps",description="Play Rock Paper Scissors")
    async def rps(self,i: discord.Interaction): await i.response.send_message("Choose your move:",view=RPSView(i.user.id),ephemeral=True)
    @app_commands.command(name="trivia",description="Answer a trivia question")
    async def trivia(self,i: discord.Interaction):
        q,opts,answer=random.choice(TRIVIA); view=discord.ui.View(timeout=45)
        async def choose(interaction,idx):
            if interaction.user.id!=i.user.id: return await interaction.response.send_message("This question belongs to someone else.",ephemeral=True)
            for child in view.children: child.disabled=True
            await interaction.response.edit_message(content=("Correct!" if idx==answer else f"Not quite. Correct answer: **{opts[answer]}**"),view=view)
        for idx,opt in enumerate(opts):
            b=discord.ui.Button(label=opt,style=discord.ButtonStyle.secondary)
            b.callback=lambda interaction, n=idx: choose(interaction,n); view.add_item(b)
        await i.response.send_message(f"**{q}**",view=view,ephemeral=True)
    @app_commands.command(name="ship",description="Generate a playful compatibility score")
    async def ship(self,i: discord.Interaction,first:discord.User,second:discord.User):
        score=random.randint(0,100); await respond(i,embed_obj=embed("💞 Compatibility",f"{first.mention} + {second.mention}\n**{score}%** compatibility (just for fun!)"),ephemeral=False)
    @app_commands.command(name="quote",description="Display an inspirational quote")
    async def quote(self,i: discord.Interaction): await respond(i,random.choice(QUOTES))

async def setup(bot): await bot.add_cog(Entertainment(bot))
