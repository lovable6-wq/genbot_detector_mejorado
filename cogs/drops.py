import discord, random
from discord import app_commands
from discord.ext import commands
from database import connect
from services.demo_links import make_demo_links

PLATFORMS = ["netflix","hbomax","primevideo","disneyplus","crunchyroll","paramount","generic"]
KINDS = ["account","cookie","link"]

PLATFORM_LABELS = {
    "netflix": "Netflix <:Netflix:1538266811043283064>",
    "hbomax": "HBO Max",
    "primevideo": "Prime Video",
    "disneyplus": "Disney+",
    "crunchyroll": "Crunchyroll",
    "paramount": "Paramount+",
    "generic": "Demo"
}

class Drops(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="drop", description="Publica registros ficticios en el canal seleccionado.")
    @app_commands.describe(
        plataforma="Plataforma",
        canal="Canal destino",
        cantidad="Cantidad de registros",
        tipo="Formato de publicación"
    )
    @app_commands.choices(
        plataforma=[app_commands.Choice(name=x, value=x) for x in PLATFORMS],
        tipo=[
            app_commands.Choice(name="Automático", value="automatico"),
            app_commands.Choice(name="Cuentas", value="account"),
            app_commands.Choice(name="Cookies demo", value="cookie"),
            app_commands.Choice(name="Enlaces demo", value="link")
        ]
    )
    async def drop(self, interaction: discord.Interaction, plataforma: str,
                   canal: discord.TextChannel, cantidad: app_commands.Range[int,1,10],
                   tipo: str = "automatico"):
        await interaction.response.defer(ephemeral=True, thinking=True)
        me = interaction.guild.me
        perms = canal.permissions_for(me)
        if not perms.send_messages or not perms.embed_links:
            return await interaction.followup.send(
                "El bot necesita permisos para enviar mensajes e insertar enlaces en ese canal.",
                ephemeral=True
            )

        with connect() as db:
            if tipo == "automatico":
                rows = db.execute(
                    "SELECT id,kind,payload FROM inventory WHERE platform IN (?, 'generic') AND used=0 ORDER BY RANDOM() LIMIT ?",
                    (plataforma, cantidad)
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT id,kind,payload FROM inventory WHERE platform IN (?, 'generic') AND kind=? AND used=0 ORDER BY RANDOM() LIMIT ?",
                    (plataforma, tipo, cantidad)
                ).fetchall()

            if len(rows) < cantidad:
                return await interaction.followup.send(
                    f"Stock insuficiente: hay {len(rows)} registros disponibles para esa selección.",
                    ephemeral=True
                )

            blocks = []
            for idx, r in enumerate(rows):
                payload = r["payload"]
                if r["kind"] == "cookie":
                    try:
                        links = make_demo_links(plataforma, payload)
                        link_text = "\n".join(f"{emoji} {url}" for emoji, url in links)
                        body = link_text
                    except ValueError:
                        body = "Cookie de demostración no válida."
                elif r["kind"] == "link":
                    body = payload
                else:
                    body = f"`{payload[:250]}`"

                blocks.append(
                    f"**Drop by {interaction.user.mention}** 🌐\n{body}"
                )

            embed = discord.Embed(
                title=PLATFORM_LABELS.get(plataforma, plataforma.upper()),
                description="\n\n".join(blocks),
                color=discord.Color.blurple()
            )
            embed.set_footer(text="DEMO • Datos ficticios e inertes • No permiten iniciar sesión")
            try:
                await canal.send(embed=embed)
            except discord.Forbidden:
                return await interaction.followup.send(
                    "Discord rechazó el envío. Revisa los permisos del bot.",
                    ephemeral=True
                )
            db.executemany("UPDATE inventory SET used=1 WHERE id=?", [(r["id"],) for r in rows])
            db.execute(
                "INSERT INTO drops_log(platform,channel_id,count) VALUES(?,?,?)",
                (plataforma, canal.id, len(rows))
            )

        await interaction.followup.send(
            f"Drop de demostración publicado en {canal.mention}. Registros: {len(rows)}. El contenido no se repite aquí.",
            ephemeral=True
        )
