import os, logging
import discord
from discord.ext import commands
from cogs.admin import Admin
from cogs.drops import Drops
from cogs.inventory import Inventory
from cogs.detector import Detector

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("Falta la variable DISCORD_TOKEN en Railway.")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    logging.info("Conectado como %s", bot.user)
    try:
        synced = await bot.tree.sync()
        logging.info("Slash commands sincronizados: %s", len(synced))
    except Exception:
        logging.exception("No se pudieron sincronizar los slash commands")

async def setup():
    await bot.add_cog(Admin(bot))
    await bot.add_cog(Inventory(bot))
    await bot.add_cog(Drops(bot))
    await bot.add_cog(Detector(bot))

import asyncio
async def runner():
    async with bot:
        await setup()
        await bot.start(TOKEN)

asyncio.run(runner())
