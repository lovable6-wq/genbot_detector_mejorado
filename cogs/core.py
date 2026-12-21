import os, io, asyncio, logging
import discord
from discord import app_commands
from discord.ext import commands
from database import add_items, take_items, stock, set_channel
from services.importer import parse_upload, PLATFORMS, KINDS

log=logging.getLogger("genbot")
PLATFORM_CHOICES=[discord.app_commands.Choice(name=x.replace("_"," ").title(),value=x) for x in sorted(PLATFORMS)]
KIND_CHOICES=[discord.app_commands.Choice(name=x.title(),value=x) for x in sorted(KINDS)]

def is_admin(interaction):
    owner=os.getenv("OWNER_ID","")
    admins={x.strip() for x in os.getenv("ADMIN_IDS","").split(",") if x.strip()}
    return str(interaction.user.id)==owner or str(interaction.user.id) in admins or interaction.user.guild_permissions.manage_guild

class Core(commands.Cog):
    def __init__(self,bot): self.bot=bot

    @app_commands.command(name="drop",description="Publica registros ficticios en el canal elegido")
    @app_commands.choices(platform=PLATFORM_CHOICES,kind=KIND_CHOICES)
    async def drop(self, interaction:discord.Interaction, platform:str, channel:discord.TextChannel,
                   amount:app_commands.Range[int,1,20], kind:str):
        await interaction.response.defer(ephemeral=True,thinking=True)
        if not is_admin(interaction):
            return await interaction.followup.send("No tienes permiso para publicar drops.",ephemeral=True)
        if channel.guild.id != interaction.guild_id:
            return await interaction.followup.send("El canal debe pertenecer a este servidor.",ephemeral=True)
        rows=await take_items(platform,kind,amount)
        if not rows:
            return await interaction.followup.send("No hay registros ficticios disponibles para esa selección.",ephemeral=True)
        body="\n".join(f"`{i+1}.` `{payload[:180]}`" for i,(_,payload) in enumerate(rows))
        embed=discord.Embed(title=f"Drop de demostración · {platform.replace('_',' ').title()}",
            description=body, color=discord.Color.blurple())
        embed.set_footer(text="DATOS FICTICIOS · NO INICIAN SESIÓN NI DAN ACCESO A SERVICIOS")
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            return await interaction.followup.send("No tengo permiso para enviar mensajes en ese canal. Los registros ya se reservaron; contacta al administrador.",ephemeral=True)
        await interaction.followup.send(f"Drop publicado en {channel.mention}. Registros: {len(rows)}.",ephemeral=True)

    @app_commands.command(name="importar",description="Importa inventario sintético desde un archivo")
    async def importar(self, interaction:discord.Interaction, archivo:discord.Attachment):
        await interaction.response.defer(ephemeral=True,thinking=True)
        if not is_admin(interaction):
            return await interaction.followup.send("No tienes permiso para importar.",ephemeral=True)
        if archivo.size > 8_000_000:
            return await interaction.followup.send("Archivo demasiado grande (máximo 8 MB).",ephemeral=True)
        try:
            raw=await archivo.read()
            items=parse_upload(archivo.filename,raw)
            added=await add_items(items)
            await interaction.followup.send(f"Importación terminada: {added} registros sintéticos nuevos. Duplicados o datos no válidos se omitieron.",ephemeral=True)
        except Exception as e:
            log.warning("Fallo importación: %s",type(e).__name__)
            await interaction.followup.send("No pude leer el archivo. Revisa el formato y usa únicamente datos de demostración.",ephemeral=True)

    @app_commands.command(name="stock",description="Muestra el inventario ficticio disponible")
    async def stock_cmd(self, interaction:discord.Interaction):
        rows=await stock()
        msg="\n".join(f"• {k}: {v}" for k,v in rows) or "Inventario vacío."
        await interaction.response.send_message(msg,ephemeral=True)

    @app_commands.command(name="setcanal",description="Configura el canal predeterminado de una plataforma")
    @app_commands.choices(platform=PLATFORM_CHOICES)
    async def setcanal(self,interaction:discord.Interaction,platform:str,channel:discord.TextChannel):
        if not is_admin(interaction):
            return await interaction.response.send_message("No tienes permiso.",ephemeral=True)
        await set_channel(interaction.guild_id,platform,channel.id)
        await interaction.response.send_message(f"Canal predeterminado guardado: {channel.mention}",ephemeral=True)

    @app_commands.command(name="demo_link",description="Crea un enlace de inicio de sesión simulado, sin autenticación")
    @app_commands.choices(platform=PLATFORM_CHOICES)
    async def demo_link(self,interaction:discord.Interaction,platform:str,device: str):
        import secrets
        code=secrets.token_urlsafe(9)
        url=f"https://{platform.replace('_','-')}.example.invalid/demo/{device.lower()}/{code}"
        await interaction.response.send_message(
            f"Enlace ficticio para pruebas: `{url}`\nNo abre sesión ni se conecta al servicio real.",ephemeral=True)

async def setup(bot): await bot.add_cog(Core(bot))
