"""Generate per-installation secrets. Never overwrite an existing configuration."""
import argparse
import base64
import os
from pathlib import Path
import secrets

parser = argparse.ArgumentParser()
parser.add_argument("target",choices=("postiz","production"))
args = parser.parse_args()
os.chdir(Path(__file__).resolve().parent)
if args.target=="postiz":
    dest=Path("postiz/.env")
    values=dict(POSTIZ_DB_PASSWORD=secrets.token_hex(32),TEMPORAL_DB_PASSWORD=secrets.token_hex(32),
      JWT_SECRET=secrets.token_hex(48),ENCRYPTION_KEY=base64.b64encode(secrets.token_bytes(32)).decode(),
      DISABLE_REGISTRATION="false",POSTIZ_VERSION="latest",LINKEDIN_CLIENT_ID="",LINKEDIN_CLIENT_SECRET="")
else:
    dest=Path(".env.production")
    values=dict(line.split("=",1) for line in Path(".env.example").read_text().splitlines() if "=" in line)
    url="https://social.esa-coder-solutions.com"
    values.update(POSTGRES_PASSWORD=secrets.token_hex(32),SESSION_SECRET=secrets.token_urlsafe(48),
        TOKEN_ENCRYPTION_KEY=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),PRODUCTION="true",
        APP_URL=url,API_URL=url,LINKEDIN_REDIRECT_URI=url+"/api/auth/linkedin/callback",OLLAMA_URL="")
if dest.exists():
    print(f"{dest} există deja. Am păstrat configurația.")
else:
    with dest.open("x",encoding="utf-8") as file:
        dest.chmod(0o600)
        for key,value in values.items():
            file.write(f"{key}={value}\n")
    print(f"Configurare creată în {dest}. Completează separat datele rețelelor sociale.")
