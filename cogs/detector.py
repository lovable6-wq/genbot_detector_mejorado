import discord
from discord import app_commands
from discord.ext import commands
from services.detector import analyze_file, MAX_BYTES

class Detector(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="detectar", description="Analiza muestras demo de cookies, correos y contraseñas sin probarlas.")
    async def detectar(self, interaction: discord.Interaction, archivo: discord.Attachment):
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            if archivo.size > MAX_BYTES:
                raise ValueError("Archivo demasiado grande (máximo 8 MB).")
            data = await archivo.read()
            result = analyze_file(archivo.filename, data)
            embed = discord.Embed(
                title="🛡️ Análisis de muestras completado",
                description="Análisis local de patrones. No se inició sesión ni se verificó ninguna cuenta.",
                color=discord.Color.blurple()
            )
            labels = [
                ("🍪 Cookies demo", "cookies_demo"),
                ("📧 Correos demo", "correos_demo"),
                ("🔑 Contraseñas demo", "passwords_demo"),
                ("⚠️ Marcadores de sesión", "marcadores_sesion_real"),
                ("⚠️ Correos fuera de demo", "correos_no_demo"),
                ("⚠️ Pares tipo correo:contraseña", "pares_credenciales_sospechosos"),
                ("🌐 URLs fuera de demo", "urls_fuera_de_demo"),
            ]
            for label, key in labels:
                embed.add_field(name=label, value=str(result.get(key, 0)), inline=True)
            embed.add_field(name="Archivos analizados", value=str(result.get("archivos_analizados", 0)), inline=True)
            embed.add_field(
                name="Resultado",
                value=("Se encontraron patrones que podrían contener datos reales. No los publiques ni los importes."
                       if any(result.get(k, 0) for k in ("marcadores_sesion_real","correos_no_demo","pares_credenciales_sospechosos"))
                       else "Solo se detectaron patrones demo o no se encontraron indicadores sensibles."),
                inline=False
            )
            embed.set_footer(text="Los valores originales nunca se muestran ni se guardan.")
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as exc:
            await interaction.followup.send(f"No se pudo analizar el archivo: {str(exc)[:250]}", ephemeral=True)

async def setup_detector(bot):
    await bot.add_cog(Detector(bot))
