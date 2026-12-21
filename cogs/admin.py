import discord
from discord import app_commands
from discord.ext import commands
from config import OWNER_ID, ADMIN_IDS
from database import init_db

def is_admin(user_id):
    return user_id == OWNER_ID or user_id in ADMIN_IDS

class Admin(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        init_db()

    @app_commands.command(name="setchannel", description="Configura el canal de drops para una plataforma.")
    @app_commands.describe(plataforma="Ej. netflix, hbomax, primevideo", canal_id="ID del canal donde se publicarán drops")
    async def setchannel(self, interaction: discord.Interaction, plataforma: str, canal_id: str):
        if not is_admin(interaction.user.id):
            return await interaction.response.send_message("No autorizado.", ephemeral=True)
        from database import connect
        from cogs.drops import parse_channel_id
        cid = parse_channel_id(canal_id)
        if cid is None:
            return await interaction.response.send_message("ID de canal no válido.", ephemeral=True)
        with connect() as db:
            db.execute("INSERT INTO channels(platform,channel_id) VALUES(?,?) ON CONFLICT(platform) DO UPDATE SET channel_id=excluded.channel_id",
                       (plataforma.lower(), cid))
        await interaction.response.send_message(f"Canal de **{plataforma}** configurado: <#{cid}>", ephemeral=True)

    @app_commands.command(name="backup_info", description="Muestra la ubicación de la base de datos.")
    async def backup_info(self, interaction: discord.Interaction):
        if not is_admin(interaction.user.id):
            return await interaction.response.send_message("No autorizado.", ephemeral=True)
        await interaction.response.send_message("La base de datos está en el volumen persistente configurado por DATABASE_PATH. Haz backup del volumen; no guardes secretos en logs.", ephemeral=True)
