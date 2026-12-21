"""Offline detector for synthetic samples. Never tests credentials against services."""
import io, re, zipfile
from collections import Counter

MAX_BYTES = 8 * 1024 * 1024
MAX_FILES = 250
FAKE_COOKIE = re.compile(r"(?i)\b(?:DEMO_COOKIE|COOKIE_DEMO|COOKIE-DEMO|DEMO-COOKIE)[_:-][A-Z0-9_.:-]{3,120}")
FAKE_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@(?:[A-Z0-9-]+\.)*(?:example|demo)\.invalid\b")
FAKE_PASSWORD = re.compile(r"(?i)\b(?:PASS-DEMO|DEMO_PASS_)[A-Z0-9._!-]{3,100}\b")
REAL_SESSION = re.compile(
    r"(?i)\b(?:netflixid|secure-netflixid|sid|sessionid|auth_token|access_token|refresh_token|"
    r"session-token|at-main)\s*="
)
EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL = re.compile(r"(?i)\bhttps?://[^\s\"'<>]+")

def _scan_text(text, counts):
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fake_cookie = bool(FAKE_COOKIE.search(line))
        fake_email = bool(FAKE_EMAIL.search(line))
        fake_password = bool(FAKE_PASSWORD.search(line))
        if fake_cookie: counts["cookies_demo"] += 1
        if fake_email: counts["correos_demo"] += 1
        if fake_password: counts["passwords_demo"] += 1
        if REAL_SESSION.search(line):
            counts["marcadores_sesion_real"] += 1
        # Count possible real-looking email/credential lines, but never retain or display them.
        emails = EMAIL.findall(line)
        if emails and not fake_email:
            counts["correos_no_demo"] += 1
        if ":" in line and emails and not fake_email and not fake_password:
            counts["pares_credenciales_sospechosos"] += 1
        if URL.search(line) and "example.invalid" not in line.lower():
            counts["urls_fuera_de_demo"] += 1

def analyze_file(filename, data):
    if len(data) > MAX_BYTES:
        raise ValueError("Archivo demasiado grande (máximo 8 MB).")
    counts = Counter()
    scanned = 0
    name = filename.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = [x for x in archive.infolist() if not x.is_dir()]
            if len(infos) > MAX_FILES:
                raise ValueError("El ZIP contiene demasiados archivos (máximo 250).")
            if sum(x.file_size for x in infos) > MAX_BYTES:
                raise ValueError("El contenido descomprimido supera 8 MB.")
            for info in infos:
                path = info.filename.replace("\\", "/")
                if path.startswith("/") or ".." in path.split("/"):
                    raise ValueError("El ZIP contiene una ruta insegura.")
                raw = archive.read(info)
                # Nested ZIPs are inspected recursively, without extracting to disk.
                if path.lower().endswith(".zip"):
                    nested = analyze_file(path, raw)
                    for key, value in nested.items():
                        counts[key] += value
                    continue
                _scan_text(raw.decode("utf-8-sig", errors="replace"), counts)
                scanned += 1
    else:
        _scan_text(data.decode("utf-8-sig", errors="replace"), counts)
        scanned = 1
    counts["archivos_analizados"] = scanned
    counts["lineas_demo_detectadas"] = (
        counts["cookies_demo"] + counts["correos_demo"] + counts["passwords_demo"]
    )
    return dict(counts)
