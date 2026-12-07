import os
import secrets

UPLOAD_FOLDER = "static/uploads/books"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# New session version every time the application restarts
SESSION_VERSION = secrets.token_hex(16)