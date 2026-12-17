"""Local installation credentials, protected for the current Windows user with DPAPI."""
import getpass
import json
import os
from pathlib import Path
import sys

def path(org=False):
    filename = "linkedin-pages.dpapi" if org else "linkedin.dpapi"
    return Path(os.environ["LOCALAPPDATA"]) / "ESASocialManager" / filename

def instagram_site():
    return path().with_name("instagram-origin.txt")

def read_configuration(org=False, instagram=False):
    """Return a validated pair and a safe diagnostic. Never log DPAPI data."""
    if os.name!="nt":
        return (None, None), "missing"
    source = path().with_name("instagram.dpapi") if instagram else path(org)
    if not source.is_file():
        return (None, None), "missing"
    try:
        import win32crypt, pywintypes
    except ImportError:
        return (None, None), "dependency"
    try:
        data = win32crypt.CryptUnprotectData(source.read_bytes(),None,None,None,1)[1]
    except (OSError,pywintypes.error):
        return (None, None), "locked"
    try:
        pair = json.loads(data)
    except ValueError:
        return (None, None), "invalid"
    if not isinstance(pair, list) or len(pair)!=2 or not all(isinstance(s,str) and s.strip() for s in pair):
        return (None, None), "invalid"
    return (pair[0].strip(), pair[1].strip()), "ready"

def read_pair():
    return read_configuration()[0]

def setup(org=False, instagram=False):
    import win32crypt
    from . import config as cfg
    if not sys.stdin.isatty():
        raise SystemExit("Deschide configuratorul într-o consolă locală.")
    print("ESA Social Manager · " + ("Instagram" if instagram else "Pagini de companie" if org else "Profil personal"))
    dest=path(org)
    if instagram:
        print("Meta for Developers > Instagram > API setup with Instagram login")
        print("Configurează domeniul public conform INSTAGRAM_SETUP.md. Nu introduce localhost.")
        address = cfg.env("INSTAGRAM_PUBLIC_URL") or input(f"Adresă HTTPS publică [{cfg.IG_URL}]: ").strip() or cfg.IG_URL
        site = cfg.public_origin(address)
        if not site:
            raise SystemExit("Introdu doar originea HTTPS, fără cale. Nu s-a salvat nimic.")
        print("OAuth redirect URI:", site + cfg.IG_CALLBACK_PATH)
        print("Deauthorize callback URL:", site + "/api/auth/instagram/deauthorize")
        print("Data deletion request URL:", site + "/api/auth/instagram/delete")
        if cfg.env("INSTAGRAM_APP_ID") or cfg.env("INSTAGRAM_APP_SECRET"):
            raise SystemExit("Cheile INSTAGRAM_APP din mediu au prioritate. Lasă-le goale pentru configurarea Windows.")
        dest=path().with_name("instagram.dpapi")
    if org:
        print("Verifică în Auth că aplicația are rw_organization_admin și w_organization_social.")
        print("Events Management API permite gestionarea evenimentelor.")
        if cfg.env("LINKEDIN_ORG_CLIENT_ID") or cfg.env("LINKEDIN_ORG_CLIENT_SECRET"):
            raise SystemExit("Cheile LINKEDIN_ORG din mediu au prioritate. Lasă-le goale pentru configurarea Windows.")
    if not instagram:
        print("https://www.linkedin.com/developers/apps  >  Auth")
        print("Callback:", cfg.CALLBACK)
    client = input("Instagram App ID: " if instagram else "Client ID: ").strip()
    if instagram and not (client.isascii() and client.isdigit()):
        raise SystemExit("Instagram App ID trebuie să fie numeric.")
    secret = getpass.getpass("Instagram App Secret (ascuns): " if instagram else "Client Secret (ascuns): ").strip()
    if not client or not secret:
        raise SystemExit("Nu s-a salvat nimic.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    data = json.dumps([client,secret]).encode()
    encrypted = win32crypt.CryptProtectData(data,"ESA Instagram" if instagram else "ESA LinkedIn",None,None,None,1)
    if win32crypt.CryptUnprotectData(encrypted,None,None,None,1)[1]!=data:
        raise SystemExit("Nu s-a putut verifica criptarea.")
    temp=dest.with_suffix(".tmp")
    temp.write_bytes(encrypted)
    temp.replace(dest)
    if instagram:
        instagram_site().write_text(site,encoding="utf-8")
        print("Datele Instagram au fost salvate. Repornește ESA din același cont Windows.")
        print("Conturi conectate > Instagram")
        return
    if org and not cfg.ORG:
        print("Setează LINKEDIN_ORGANIZATIONS_ENABLED=true în .env.")
    print("Configurare salvată. Repornește ESA din același cont Windows.")
    print("Conturi conectate > " + ("Pagină de companie" if org else "Profil personal"))

if __name__=="__main__":
    setup(org="--org" in sys.argv,instagram="--instagram" in sys.argv)
