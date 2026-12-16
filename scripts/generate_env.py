"""Create a .env file with fresh random secrets, based on .env.example.

Usage:  python scripts/generate_env.py [--production]
"""
import base64
import os
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
target = root / ".env"
if target.exists():
    sys.exit(".env already exists. Delete it first if you really want a new one.")

production = "--production" in sys.argv
values = {
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(60),
    "ENCRYPTION_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode(),
    "DB_PASSWORD": secrets.token_urlsafe(24),
    "DEBUG": "0" if production else "1",
}
lines = []
for line in (root / ".env.example").read_text().splitlines():
    key = line.split("=", 1)[0]
    if "=" in line and not line.startswith("#") and key in values:
        line = f"{key}={values[key]}"
    lines.append(line)
target.write_text("\n".join(lines) + "\n")
print("Created .env with new random secrets.")
print("Back up ENCRYPTION_KEY somewhere safe: it protects the users' saved API keys.")
if production:
    print("Now set DOMAIN, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, BEHIND_HTTPS_PROXY=1 and NUM_PROXIES=2 in .env.")
