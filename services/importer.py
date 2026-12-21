import io, zipfile, csv, json, re
from config import MAX_IMPORT_BYTES, MAX_ZIP_FILES
from database import connect

ALLOWED = {"netflix","hbomax","max","primevideo","prime","disneyplus","crunchyroll","paramount","generic"}
COOKIE_PREFIXES = ("DEMO_COOKIE_", "COOKIE_DEMO_")
ACCOUNT_EMAIL_RE = re.compile(r"^[^@\s]+@(?:example\.invalid|demo\.invalid):[A-Za-z0-9._-]{3,80}$")
REAL_SESSION_MARKERS = (
    "netflixid=", "secure-netflixid=", "sid=", "sessionid=", "auth_token=",
    "access_token=", "refresh_token=", "at-main=", "session-token="
)

def safe_value(value, kind):
    value = str(value).strip()
    if not value or value.startswith("#"):
        return None
    low = value.lower()

    # Block known real-session cookie patterns regardless of file extension/name.
    if any(marker in low for marker in REAL_SESSION_MARKERS):
        raise ValueError("Se detectó un formato de cookie/sesión real. No se importa.")
    if kind == "cookie":
        if not value.startswith(COOKIE_PREFIXES):
            raise ValueError("Cookie no válida: usa COOKIE_DEMO_... o DEMO_COOKIE_... (solo datos sintéticos).")
        return value
    if kind == "account":
        if "@" in value and not ACCOUNT_EMAIL_RE.match(value):
            raise ValueError("Correo no sintético. Usa usuario@example.invalid:PASS-DEMO.")
        if "://" in value:
            raise ValueError("Un registro de cuenta no puede ser una URL.")
        if ":" not in value:
            raise ValueError("Cuenta demo esperada: usuario@example.invalid:PASS-DEMO.")
        email, password = value.split(":", 1)
        if not ACCOUNT_EMAIL_RE.match(value) or not password.startswith(("PASS-DEMO", "DEMO_PASS_")):
            raise ValueError("Solo se aceptan cuentas sintéticas example.invalid con contraseña PASS-DEMO.")
        return value
    if kind == "link":
        if not value.startswith("https://") or "example.invalid/" not in value:
            raise ValueError("Solo se aceptan URLs HTTPS bajo example.invalid.")
        return value
    # Auto-detection: only accept unambiguous demo formats.
    if value.startswith(COOKIE_PREFIXES):
        return ("cookie", value)
    if ACCOUNT_EMAIL_RE.match(value) and ":" in value and value.split(":",1)[1].startswith(("PASS-DEMO","DEMO_PASS_")):
        return ("account", value)
    if value.startswith("https://") and "example.invalid/" in value:
        return ("link", value)
    raise ValueError("Formato desconocido o potencialmente sensible; usa un registro demo explícito.")

def add(platform, kind, payload):
    with connect() as db:
        db.execute("INSERT INTO inventory(platform,kind,payload) VALUES(?,?,?)",
                   (platform.lower(), kind.lower(), payload))

def consume(platform, kind, raw):
    for line in raw.splitlines():
        if kind == "auto":
            parsed = safe_value(line, "auto")
            if parsed:
                detected_kind, payload = parsed
                add(platform, detected_kind, payload)
        else:
            payload = safe_value(line, kind)
            if payload:
                add(platform, kind, payload)

def import_bytes(filename, data):
    if len(data) > MAX_IMPORT_BYTES:
        raise ValueError("Archivo demasiado grande.")
    name = filename.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if len(infos) > MAX_ZIP_FILES:
                raise ValueError("Demasiados archivos dentro del ZIP.")
            if sum(i.file_size for i in infos) > MAX_IMPORT_BYTES:
                raise ValueError("Contenido ZIP demasiado grande.")
            for info in infos:
                if info.is_dir():
                    continue
                path = info.filename.replace("\\", "/")
                if path.startswith("/") or ".." in path.split("/"):
                    raise ValueError("Ruta insegura dentro del ZIP.")
                parts = path.split("/")
                platform = parts[0].split(".")[0].lower()
                if platform not in ALLOWED:
                    platform = "generic"
                lowpath = path.lower()
                kind = "cookie" if "cookie" in lowpath else ("link" if "link" in lowpath else ("account" if "account" in lowpath else "auto"))
                consume(platform, kind, z.read(info).decode("utf-8-sig", errors="replace"))
    elif name.endswith(".json"):
        obj = json.loads(data.decode("utf-8-sig"))
        if not isinstance(obj, list):
            raise ValueError("JSON debe ser una lista de objetos.")
        for row in obj:
            platform = str(row.get("platform", "generic")).lower()
            kind = str(row.get("kind", "auto")).lower()
            if kind not in {"auto","account","cookie","link"}:
                raise ValueError("Tipo de registro no admitido.")
            parsed = safe_value(row.get("value", ""), kind)
            if kind == "auto":
                kind, payload = parsed
            else:
                payload = parsed
            add(platform if platform in ALLOWED else "generic", kind, payload)
    elif name.endswith(".csv"):
        for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
            platform = str(row.get("platform", "generic")).lower()
            kind = str(row.get("kind", "auto")).lower()
            if kind not in {"auto","account","cookie","link"}:
                raise ValueError("Tipo de registro no admitido.")
            parsed = safe_value(row.get("value", ""), kind)
            if kind == "auto":
                kind, payload = parsed
            else:
                payload = parsed
            add(platform if platform in ALLOWED else "generic", kind, payload)
    elif name.endswith(".txt"):
        consume("generic", "auto", data.decode("utf-8-sig", errors="replace"))
    else:
        raise ValueError("Formato no admitido. Usa ZIP, TXT, JSON o CSV.")
