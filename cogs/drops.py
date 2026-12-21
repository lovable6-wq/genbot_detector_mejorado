import discord, random
from discord import app_commands
from discord.ext import commands
from database import connect
from services.demo_links import make_demo_links
from services.importer import safe_value, import_bytes, summary
import re
from config import MAX_IMPORT_BYTES

def parse_channel_id(raw):
    m = re.fullmatch(r"\s*(?:<#)?(\d{15,25})>?\s*", raw or "")
    return int(m.group(1)) if m else None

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
        canal_id="ID del canal destino (vacío = canal guardado con /setchannel)",
        cantidad="Cantidad de registros",
        tipo="Formato de publicación",
        cookie="Cookie demo manual (DEMO_COOKIE_...), opcional",
        enlace="Enlace demo manual (https://...example.invalid/...), opcional",
        archivo="ZIP o TXT con registros demo (se autodetectan y se publican)"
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
                   cantidad: app_commands.Range[int,1,10] = 1,
                   canal_id: str = "", tipo: str = "automatico",
                   cookie: str = "", enlace: str = "",
                   archivo: discord.Attachment = None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        if canal_id.strip():
            cid = parse_channel_id(canal_id)
            if cid is None:
                return await interaction.followup.send("ID de canal no válido.", ephemeral=True)
        else:
            with connect() as db:
                row = db.execute("SELECT channel_id FROM channels WHERE platform=?", (plataforma,)).fetchone()
            if not row:
                return await interaction.followup.send(
                    "Indica un ID de canal o configura uno con /setchannel.", ephemeral=True)
            cid = row["channel_id"]
        try:
            canal = self.bot.get_channel(cid) or await self.bot.fetch_channel(cid)
        except (discord.NotFound, discord.Forbidden):
            return await interaction.followup.send("No encuentro ese canal o el bot no tiene acceso.", ephemeral=True)
        if not isinstance(canal, (discord.TextChannel, discord.Thread)):
            return await interaction.followup.send("El ID no es de un canal de texto.", ephemeral=True)
        me = canal.guild.me
        perms = canal.permissions_for(me)
        if not perms.send_messages or not perms.embed_links:
            return await interaction.followup.send(
                "El bot necesita permisos para enviar mensajes e insertar enlaces en ese canal.",
                ephemeral=True
            )

        manual = []
        try:
            if cookie.strip():
                manual.append({"id": None, "kind": "cookie", "payload": safe_value(cookie, "cookie")})
            if enlace.strip():
                manual.append({"id": None, "kind": "link", "payload": safe_value(enlace, "link")})
        except ValueError as e:
            return await interaction.followup.send(str(e)[:300], ephemeral=True)

        uploaded = None
        if archivo is not None:
            try:
                if archivo.size > MAX_IMPORT_BYTES:
                    raise ValueError("Archivo demasiado grande.")
                st = import_bytes(archivo.filename, await archivo.read())
                uploaded = st.ids
                if not uploaded:
                    return await interaction.followup.send(
                        "No encontré registros nuevos válidos en el archivo. " + summary(st), ephemeral=True)
            except Exception as e:
                return await interaction.followup.send(f"No se pudo leer el archivo: {str(e)[:300]}", ephemeral=True)

        with connect() as db:
            if uploaded:
                marks = ",".join("?" * len(uploaded))
                q = f"SELECT id,kind,payload FROM inventory WHERE id IN ({marks})"
                args = list(uploaded)
                if tipo != "automatico":
                    q += " AND kind=?"; args.append(tipo)
                rows = db.execute(q + " ORDER BY id LIMIT ?", args + [cantidad]).fetchall()
                if not rows:
                    return await interaction.followup.send("El archivo no tiene registros de ese tipo.", ephemeral=True)
            elif manual:
                rows = manual
            elif tipo == "automatico":
                rows = db.execute(
                    "SELECT id,kind,payload FROM inventory WHERE platform IN (?, 'generic') AND used=0 ORDER BY RANDOM() LIMIT ?",
                    (plataforma, cantidad)
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT id,kind,payload FROM inventory WHERE platform IN (?, 'generic') AND kind=? AND used=0 ORDER BY RANDOM() LIMIT ?",
                    (plataforma, tipo, cantidad)
                ).fetchall()

            if not manual and not uploaded and len(rows) < cantidad:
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
            db.executemany("UPDATE inventory SET used=1 WHERE id=?", [(r["id"],) for r in rows if r["id"] is not None])
            db.execute(
                "INSERT INTO drops_log(platform,channel_id,count) VALUES(?,?,?)",
                (plataforma, canal.id, len(rows))
            )

        await interaction.followup.send(
            f"Drop de demostración publicado en {canal.mention}. Registros: {len(rows)}. El contenido no se repite aquí.",
            ephemeral=True
        )
