"""Generador de URLs visuales de demostración. No crea sesiones reales."""
import hashlib
from urllib.parse import urlencode

DEMO_HOST = "demo-login.example.invalid"

def make_demo_links(platform: str, fake_cookie: str) -> list[tuple[str, str]]:
    if not isinstance(fake_cookie, str) or not fake_cookie.startswith("DEMO_COOKIE_"):
        raise ValueError("Solo se aceptan cookies sintéticas DEMO_COOKIE_...")
    token = "DEMO-" + hashlib.sha256(fake_cookie.encode("utf-8")).hexdigest()[:48].upper()
    q = urlencode({"demo_token": token})
    p = platform.lower().replace(" ", "")
    if p == "netflix":
        return [
            ("🖥️", f"https://{DEMO_HOST}/netflix/?{q}"),
            ("📱", f"https://{DEMO_HOST}/netflix/unsupported?{q}"),
            ("📺", f"https://{DEMO_HOST}/netflix/tv2?{q}"),
        ]
    if p in ("hbomax", "max"):
        return [("📺", f"https://{DEMO_HOST}/max/tokenLogin?{q}")]
    if p in ("prime", "primevideo"):
        return [("📺", f"https://{DEMO_HOST}/prime-video/activate?{q}")]
    return [("🔗", f"https://{DEMO_HOST}/{p}/demo?{q}")]
