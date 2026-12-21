import os
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DATABASE_PATH = os.getenv("DATABASE_PATH", "/data/genbot.sqlite3")
MAX_IMPORT_BYTES = int(os.getenv("MAX_IMPORT_BYTES", str(8 * 1024 * 1024)))
MAX_ZIP_FILES = int(os.getenv("MAX_ZIP_FILES", "0"))  # 0 = sin límite
