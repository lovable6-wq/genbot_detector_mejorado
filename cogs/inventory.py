import discord
from discord import app_commands
from discord.ext import commands
from config import OWNER_ID, ADMIN_IDS, MAX_IMPORT_BYTES
from services.importer import import_bytes
from database import connect

def admin(uid): return uid == OWNER_ID or uid in ADMIN_IDS

class Inventory(commands.Cog):
    def __init__(self, bot): self.bot = bot

    @app_commands.command(name="importar", description="Importa inventario sintético desde ZIP/TXT/JSON/CSV.")
    async def importar(self, interaction: discord.Interaction, archivo: discord.Attachment):
        if not admin(interaction.user.id):
            return await interaction.response.send_message("No autorizado.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            if archivo.size > MAX_IMPORT_BYTES: raise ValueError("Archivo demasiado grande.")
            data = await archivo.read()
            import_bytes(archivo.filename, data)
            await interaction.followup.send("Importación terminada. Solo se admiten datos de demostración inertes.", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"No se pudo importar: {str(e)[:300]}", ephemeral=True)

    @app_commands.command(name="stock", description="Consulta el inventario sintético disponible.")
    async def stock(self, interaction: discord.Interaction, plataforma: str = "all"):
        with connect() as db:
            if plataforma.lower() == "all":
                rows = db.execute("SELECT platform,kind,COUNT(*) n FROM inventory WHERE used=0 GROUP BY platform,kind").fetchall()
            else:
                rows = db.execute("SELECT platform,kind,COUNT(*) n FROM inventory WHERE used=0 AND platform=? GROUP BY platform,kind", (plataforma.lower(),)).fetchall()
        msg = "\n".join(f"**{r['platform']} / {r['kind']}**: {r['n']}" for r in rows) or "Inventario vacío."
        await interaction.response.send_message(msg, ephemeral=True)
