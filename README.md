# GEN BOT DEMO

Bot de Discord para drops de demostración con datos sintéticos. Los registros y enlaces son inertes y no sirven para iniciar sesión en Netflix, Max/HBO Max, Prime Video ni ningún otro servicio.

## Railway
1. Sube este proyecto a un repositorio privado de GitHub.
2. En Railway crea un proyecto desde ese repositorio.
3. Añade un volumen persistente montado en `/data`.
4. Configura estas variables:
   - `DISCORD_TOKEN`: token del bot de Discord.
   - `OWNER_ID`: tu ID numérico de Discord.
   - `ADMIN_IDS`: IDs adicionales separados por comas (opcional).
   - `DATABASE_PATH`: `/data/genbot.sqlite3`
5. En Discord Developer Portal activa la aplicación de bot y habilita las aplicaciones/comandos necesarios. Invita el bot con `bot` y `applications.commands`, y permisos para ver/enviar mensajes y usar embeds.
6. Railway ejecutará `python main.py` mediante Procfile.

## Comandos
- `/drop plataforma canal cantidad tipo`: publica en el canal elegido. La confirmación es privada (ephemeral) y no repite los registros.
- `/importar archivo`: importa ZIP/TXT/JSON/CSV. Solo owner/admin.
- `/stock plataforma`: consulta stock de demostración.
- `/setchannel plataforma canal`: guarda canal predeterminado (owner/admin).
- `/backup_info`: muestra nota de almacenamiento (owner/admin).

## Formato de importación
ZIP recomendado:
```text
inventory.zip
├── netflix/
│   ├── accounts.txt
│   ├── cookies.txt
│   └── links.txt
├── hbomax/
│   └── cookies.txt
└── primevideo/
    └── cookies.txt
```
Ejemplos válidos:
```text
demo-user@example.invalid:PASS-DEMO-123
DEMO_COOKIE_NETFLIX_001
https://netflix.example.invalid/demo/tv/001
```
Para JSON: `[{"platform":"netflix","kind":"cookie","value":"DEMO_COOKIE_NETFLIX_001"}]`
Para CSV: columnas `platform,kind,value`.

## Enlaces derivados de cookies falsas
Para Max/HBO Max y Prime Video, el bot deriva un identificador opaco mediante SHA-256 de `DEMO_COOKIE_...` y genera una URL bajo `demo-login.example.invalid`. Netflix genera rutas demo TV/PC/móvil. El token no es una cookie, no se envía a ningún servicio y no puede autenticar. No se utiliza el endpoint real `tokenLogin` ni dominios reales.

## Seguridad y operación
- No subas cookies, contraseñas, tokens, enlaces de sesión ni cuentas reales.
- El importador rechaza dominios de correo y URLs que no sean de ejemplo, y exige el prefijo `DEMO_COOKIE_` para cookies.
- Los drops son slash-only y la respuesta de confirmación es privada.
- SQLite usa WAL. El volumen `/data` es necesario para persistencia.
- Configura backups del volumen desde Railway o descarga una copia periódica. `backup_info` no crea por sí mismo una copia remota.
- Logs no registran el contenido del inventario.
- Este starter no implementa pagos, validación de cuentas reales ni autenticación de servicios.


## Formato visual de drops
Los mensajes muestran el nombre de plataforma, numeración HIT incremental y enlaces separados para PC/móvil/TV en Netflix. La bandera 🇮🇳 es un marcador visual de ejemplo configurable en `cogs/drops.py`. Todas las URLs se generan exclusivamente en `demo-login.example.invalid`; no se construyen URLs reales de Netflix/Max/Prime ni se usan tokens de sesión reales.


## Formato de autoría del drop
Cada bloque se publica como `Drop by @usuario`, mencionando a quien ejecutó `/drop`. No se muestra `HIT #...`.

## Detección estricta de inventario
El importador admite cuentas demo `usuario@example.invalid:PASS-DEMO`, cookies con prefijo `DEMO_COOKIE_` o `COOKIE_DEMO_`, y enlaces HTTPS bajo `example.invalid`. Rechaza formatos conocidos de cookies de sesión y datos que no se puedan identificar claramente como sintéticos. No uses archivos que contengan credenciales, cookies o datos personales reales.


## Detector local de muestras
- `/detectar archivo`: analiza TXT/CSV/JSON/ZIP y ZIP anidados.
- Identifica cookies demo (`DEMO_COOKIE_...` / `COOKIE_DEMO_...`), correos demo (`example.invalid` / `demo.invalid`) y contraseñas demo (`PASS-DEMO...` / `DEMO_PASS_...`).
- Señala marcadores de sesión, correos fuera de dominios demo, pares con apariencia `correo:contraseña` y URLs fuera de `example.invalid`.
- No inicia sesión, no consulta Netflix ni otros servicios, no comprueba si una contraseña funciona y no guarda ni muestra los valores originales.
- El análisis es heurístico: un patrón detectado no demuestra que una cuenta exista o sea válida.
