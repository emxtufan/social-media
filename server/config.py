import os
import secrets
import re
from urllib.parse import urlsplit
from pathlib import Path
from zoneinfo import ZoneInfo
from cryptography.fernet import Fernet
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
env = os.getenv
PROD = env("PRODUCTION", "false").lower() == "true"
URL = env("APP_URL", "http://localhost:5173").rstrip("/")
DATA = Path(env("ESA_DATA") or ROOT / ".runtime").resolve()
MEDIA = DATA / "media"
MEDIA.mkdir(parents=True, exist_ok=True)
DB = env("DATABASE_URL") or f"sqlite:///{(DATA / 'esa.db').as_posix()}"
REDIS = env("REDIS_URL")
TZ = ZoneInfo(env("DEFAULT_TIMEZONE", "Europe/Bucharest"))
CALLBACK = env("LINKEDIN_REDIRECT_URI") or URL + "/api/auth/linkedin/callback"
VERSION = env("LINKEDIN_API_VERSION") or "202611"
ORG = env("LINKEDIN_ORGANIZATIONS_ENABLED", "false").lower() == "true"
IG_VERSION = env("INSTAGRAM_API_VERSION") or "v27.0"
IG_CALLBACK_PATH = "/api/auth/instagram/callback"

def public_origin(raw):
    """Only allow an HTTPS origin, never credentials, path, query, local IP or fragment."""
    origin = raw.strip().rstrip("/").lower()
    if not re.fullmatch(r"https://(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,63}(?::[0-9]{1,5})?",origin):
        return ""
    parsed = urlsplit(origin)
    if parsed.hostname.endswith((".localhost",".local",".internal")):
        return ""
    try:
        return origin if parsed.port != 0 else ""
    except ValueError:
        return ""

def instagram_origin():
    base = env("INSTAGRAM_PUBLIC_URL","").strip()
    if not base and not PROD and os.name=="nt":
        from .windows_keys import instagram_site
        path = instagram_site()
        if path.is_file():
            base = path.read_text(encoding="utf-8").strip()
    return public_origin(base or URL)

IG_URL = instagram_origin()
IG_CALLBACK = IG_URL + IG_CALLBACK_PATH if IG_URL else ""

def instagram_configuration():
    pair = tuple(env("INSTAGRAM_APP_"+name,"").strip() for name in ("ID","SECRET"))
    if not any(pair) and not PROD and os.name=="nt":
        from .windows_keys import read_configuration
        pair, state = read_configuration(instagram=True)
        if state not in ("missing","ready"):
            return (None,None), state
    if not all(pair):
        return (None,None), "incomplete" if any(pair) else "missing"
    if not re.fullmatch(r"[0-9]+",pair[0]) or not re.fullmatch(r"v\d+\.\d+",IG_VERSION):
        return (None,None), "invalid"
    if not IG_URL:
        return (None,None), "site"
    return pair,"ready"

def instagram_message(state):
    if PROD:
        return "Administratorul trebuie să verifice integrarea Instagram pe server."
    return {
        "locked":"Repornește ESA din contul Windows care a salvat datele Instagram.",
        "dependency":"Lipsește suportul Windows pentru decriptare. Verifică pywin32.",
        "invalid":"Verifică Instagram App ID și versiunea API în configurarea serverului.",
        "incomplete":"Completează ambele valori INSTAGRAM_APP_ID și INSTAGRAM_APP_SECRET sau lasă-le goale pentru configurarea Windows.",
        "site":"Lipsește adresa HTTPS publică pentru autentificare și fișiere. Verifică INSTAGRAM_PUBLIC_URL.",
    }.get(state,"Configurează Instagram pe server. Poți deja pregăti drafturi.")

MODEL = env("OLLAMA_MODEL", "qwen3:8b")
LLM = env("OLLAMA_URL", "").rstrip("/")
if PROD and (not URL.startswith("https://") or not CALLBACK.startswith(URL + "/")
             or not DB.startswith("postgresql+psycopg://") or not REDIS):
    raise RuntimeError("Verifică HTTPS, callback, PostgreSQL și Redis pentru producție.")


def secret(name, generate):
    val = env(name)
    if val and len(val) >= 32:
        return val
    if PROD or val:
        raise RuntimeError(f"Configurează {name} pe server.")
    path = DATA / name.lower()
    if not path.exists():
        try:
            with path.open("x") as f:
                f.write(generate())
            path.chmod(0o600)
        except FileExistsError:
            pass
    return path.read_text().strip()


KEY = secret("SESSION_SECRET", lambda: secrets.token_urlsafe(48)).encode()
CIPHER = Fernet(secret("TOKEN_ENCRYPTION_KEY", lambda: Fernet.generate_key().decode()))


def _linkedin_pair(org):
    prefix = "LINKEDIN_ORG_" if org else "LINKEDIN_"
    pair = tuple((env(prefix+name) or "").strip() for name in ("CLIENT_ID","CLIENT_SECRET"))
    if all(pair):
        return pair, "ready"
    if not PROD and os.name=="nt" and not pair[1]:
        from .windows_keys import read_configuration
        saved, state = read_configuration(org)
        if not any(pair):
            return saved, state
        if pair[0] and not pair[1] and pair[0]==saved[0]:
            return saved, state
    return (None,None), "incomplete" if any(pair) else "missing"


def linkedin_configuration(org=False):
    if org and not ORG:
        return (None, None), "disabled"
    # Page credentials are explicitly configured. The actual grant is checked during OAuth.
    return _linkedin_pair(org)


def linkedin_keys(org=False):
    return linkedin_configuration(org)[0]


def linkedin_message(state, org=False):
    if org:
        if PROD:
            return "Administratorul ESA trebuie să configureze aplicația LinkedIn pentru pagini de companie."
        return {
            "disabled": "Paginile sunt dezactivate pe server. Setează LINKEDIN_ORGANIZATIONS_ENABLED=true în .env și repornește ESA.",
            "locked": "Pornește ESA din contul Windows care a salvat configurarea paginilor.",
            "dependency": "Lipsește suportul Windows pentru decriptare. Instalează pywin32 în mediul virtual ESA.",
            "incomplete": "Configurare incompletă în .env. Completează ambele chei LINKEDIN_ORG sau lasă-le goale pentru configurarea Windows.",
            "invalid": "Configurarea paginilor este invalidă. Rulează din nou Configureaza-Pagini-LinkedIn.cmd.",
        }.get(state, "Lipsește configurarea aplicației LinkedIn pentru pagini de companie.")
    common = "Administratorul trebuie să configureze aplicația LinkedIn pe server. Drafturile rămân disponibile."
    if PROD:
        return common
    return {
        "locked": "Configurarea LinkedIn este salvată, dar Windows nu o poate decripta. Oprește serverul ESA și deschide Porneste.cmd din contul Windows folosit la configurare.",
        "dependency": "Lipsește suportul Windows pentru decriptare. Instalează pywin32 în mediul virtual ESA.",
        "invalid": "Fișierul de configurare LinkedIn este invalid. Rulează Configureaza-LinkedIn.cmd.",
        "incomplete": "Configurare LinkedIn incompletă în .env. Completează ambele valori sau lasă-le goale pentru configurarea Windows.",
        "missing": "Conectarea LinkedIn necesită configurarea inițială. Administratorul poate rula Configureaza-LinkedIn.cmd în Windows.",
    }.get(state,common)
