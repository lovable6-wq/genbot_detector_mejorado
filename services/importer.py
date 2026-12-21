import io, zipfile, csv, json, re
from config import MAX_IMPORT_BYTES, MAX_ZIP_FILES
from database import connect

ALLOWED = {"netflix","hbomax","max","primevideo","prime","disneyplus","crunchyroll","paramount","generic"}
COOKIE_PREFIXES = ("DEMO_COOKIE_", "COOKIE_DEMO_")
ACCOUNT_EMAIL_RE = re.compile(r"^[^@\s]+@(?:[A-Za-z0-9-]+\.)*(?:example\.invalid|demo\.invalid):[A-Za-z0-9._-]{3,80}$")
REAL_SESSION_MARKERS = (
    "netflixid=", "secure-netflixid=", "sid=", "sessionid=", "auth_token=",
    "access_token=", "refresh_token=", "at-main=", "session-token="
)

ALIASES = {"hbo_max":"hbomax","hbo-max":"hbomax","hbo":"hbomax","prime_video":"primevideo","prime-video":"primevideo",
           "disney":"disneyplus","disney+":"disneyplus","disney_plus":"disneyplus","paramount+":"paramount"}

def norm_platform(name):
    n = str(name or "").strip().lower().replace(" ", "")
    n = ALIASES.get(n, n)
    return n if n in ALLOWED else "generic"

def guess_platform(text):
    low = text.lower()
    for key in ("netflix","hbomax","primevideo","disneyplus","crunchyroll","paramount"):
        if key in low:
            return key
    for alias, real in ALIASES.items():
        if alias in low:
            return real
    return "generic"

def normalize_cookie(value):
    # DEMO_COOKIE:netflix:COOKIE-DEMO-0001 -> DEMO_COOKIE_netflix_COOKIE-DEMO-0001
    for pre in ("DEMO_COOKIE:", "COOKIE_DEMO:"):
        if value.startswith(pre):
            return pre[:-1] + "_" + value[len(pre):].replace(":", "_")
    return value

def safe_value(value, kind):
    value = str(value).strip().strip("`\"'")
    if value.upper().startswith(("DEMO_COOKIE", "COOKIE_DEMO")):
        value = normalize_cookie(value)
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

def add(platform, kind, payload, ids=None):
    with connect() as db:
        dup = db.execute("SELECT 1 FROM inventory WHERE payload=? AND used=0", (payload,)).fetchone()
        if dup:
            return False
        cur = db.execute("INSERT INTO inventory(platform,kind,payload) VALUES(?,?,?)",
                         (platform.lower(), kind.lower(), payload))
        if ids is not None:
            ids.append(cur.lastrowid)
        return True

class Stats:
    def __init__(self):
        self.added = 0; self.skipped = 0; self.ids = []; self.errors = []

def consume(platform, kind, raw, stats):
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            parsed = safe_value(line, kind)
            if not parsed:
                continue
            if kind == "auto":
                k, payload = parsed
            else:
                k, payload = kind, parsed
            plat = platform
            if plat == "generic":
                plat = guess_platform(payload)
            if add(plat, k, payload, stats.ids):
                stats.added += 1
            else:
                stats.skipped += 1
        except ValueError as e:
            stats.skipped += 1
            if len(stats.errors) < 3:
                stats.errors.append(str(e))

def kind_from_name(path):
    low = path.lower()
    if "cookie" in low: return "cookie"
    if "link" in low or "enlace" in low: return "link"
    if "account" in low or "cuenta" in low: return "account"
    return "auto"

def decode(b):
    return b.decode("utf-8-sig", errors="replace")

def import_bytes(filename, data):
    """Importa ZIP/TXT/JSON/CSV con autodetección. Devuelve Stats."""
    if len(data) > MAX_IMPORT_BYTES:
        raise ValueError("Archivo demasiado grande.")
    st = Stats()
    name = (filename or "").lower()
    if data[:2] == b"PK" or name.endswith(".zip"):
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError("ZIP dañado o no válido.")
        with z:
            def _useful(i):
                parts = [x for x in i.filename.replace("\\", "/").split("/") if x]
                return bool(parts) and parts[0] != "__MACOSX" and not parts[-1].startswith(".") \
                    and parts[-1].lower().endswith((".txt", ".csv", ".json", ".log"))
            infos = [i for i in z.infolist() if not i.is_dir() and _useful(i)]
            if len(infos) > MAX_ZIP_FILES:
                raise ValueError(f"Demasiados archivos dentro del ZIP ({len(infos)} útiles, máximo {MAX_ZIP_FILES}).")
            if sum(i.file_size for i in infos) > MAX_IMPORT_BYTES:
                raise ValueError("Contenido ZIP demasiado grande.")
            for info in infos:
                path = info.filename.replace("\\", "/")
                parts = [p for p in path.split("/") if p]
                if path.startswith("/") or ".." in parts:
                    continue
                if parts and (parts[0] == "__MACOSX" or parts[-1].startswith(".")):
                    continue
                if not parts[-1].lower().endswith((".txt", ".csv", ".json", ".log")):
                    continue
                plat = "generic"
                for part in parts[:-1] + [parts[-1].rsplit(".", 1)[0]]:
                    cand = norm_platform(part.split(".")[0])
                    if cand != "generic":
                        plat = cand; break
                text = decode(z.read(info))
                if parts[-1].lower().endswith((".csv", ".json")):
                    import_bytes(parts[-1], z.read(info)).merge_into(st)
                else:
                    consume(plat, kind_from_name(path), text, st)
    elif name.endswith(".json"):
        try:
            obj = json.loads(decode(data))
        except json.JSONDecodeError:
            raise ValueError("JSON no válido.")
        if isinstance(obj, dict):
            obj = [obj]
        if not isinstance(obj, list):
            raise ValueError("JSON debe ser una lista de objetos.")
        for row in obj:
            if isinstance(row, str):
                consume("generic", "auto", row, st); continue
            kind = str(row.get("kind", "auto")).lower()
            if kind not in {"auto","account","cookie","link"}:
                kind = "auto"
            consume(norm_platform(row.get("platform")), kind, str(row.get("value", "")), st)
    elif name.endswith(".csv"):
        for row in csv.DictReader(io.StringIO(decode(data))):
            kind = str(row.get("kind", "auto") or "auto").lower()
            if kind not in {"auto","account","cookie","link"}:
                kind = "auto"
            consume(norm_platform(row.get("platform")), kind, str(row.get("value", "") or ""), st)
    else:
        # TXT u otro: texto plano, autodetectado línea a línea
        consume(norm_platform(name.rsplit(".", 1)[0]), "auto", decode(data), st)
    return st

def _merge(self, other):
    other.added += self.added; other.skipped += self.skipped
    other.ids += self.ids; other.errors += self.errors
Stats.merge_into = _merge

def summary(st):
    msg = f"Importados {st.added} registros demo nuevos; omitidos {st.skipped} (duplicados o formato no válido)."
    if st.errors:
        msg += " Ejemplo: " + st.errors[0]
    return msg
