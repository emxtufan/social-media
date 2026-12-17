"""One local process, with a durable SQL queue and a loopback-only listener."""
import os
import socket
import sys
import time
import threading
import webbrowser
import httpx
from pathlib import Path
import uvicorn
from dotenv import load_dotenv
from alembic import command
from alembic.config import Config

root = Path(__file__).resolve().parent
os.chdir(root)
load_dotenv(root/".env")
if os.getenv("PRODUCTION","").lower()=="true":
    sys.exit("Pentru producție pornește serviciile Docker, separat.")
port = int(os.getenv("ESA_PORT",5173))
from server.config import linkedin_configuration, linkedin_message, instagram_configuration, IG_CALLBACK
instagram_ready = instagram_configuration()[1]=="ready"
print("Instagram: " + ("configurat. Callback: "+IG_CALLBACK if instagram_ready else "pentru activare vezi INSTAGRAM_SETUP.md"), flush=True)
linkedin_state = linkedin_configuration()[1]
pages_ready = linkedin_configuration(True)[1]=="ready"
if linkedin_state=="ready":
    print("LinkedIn: configurarea locala a fost citita pentru profil personal.", flush=True)
elif linkedin_state!="missing":
    print(linkedin_message(linkedin_state), flush=True)
print("Pagini LinkedIn: " + ("configurate local." if pages_ready else "neconfigurate."), flush=True)

def open_when_ready():
    for _ in range(50):
        try:
            response=httpx.get(f"http://127.0.0.1:{port}/api/health",timeout=1,trust_env=False)
            if response.is_success and response.json().get("app")=="esa-social":
                configured = response.json().get("linkedin_configured")
                configured_pages = response.json().get("linkedin_pages_configured")
                if "instagram_configured" not in response.json() or (instagram_ready and not response.json().get("instagram_configured")):
                    print("Inchide serverul ESA vechi si deschide din nou Porneste.cmd pentru a activa integrarea Instagram.")
                    return False
                if (linkedin_state=="ready" and not configured) or (pages_ready and not configured_pages):
                    print("Instanta ESA deja pornita nu vede configurarea LinkedIn. Inchide serverul vechi si deschide din nou Porneste.cmd.")
                    return False
                webbrowser.open(f"http://localhost:{port}" + ("/#/accounts" if configured or configured_pages or instagram_ready else ""))
                return True
        except (httpx.HTTPError,ValueError):
            pass
        time.sleep(.25)
    print(f"Serverul ESA nu raspunde pe portul {port}.")
    return False

with socket.socket() as test:
    try:
        test.bind(("127.0.0.1",port))
    except OSError:
        if "--open" in sys.argv:
            sys.exit(0 if open_when_ready() else 1)
        sys.exit(f"Portul {port} este deja utilizat.")
if not (root/"dist/index.html").exists():
    sys.exit("Rulează npm.cmd run build")
proc=None
try:
    if os.name=="nt" and os.getenv("OLLAMA_URL")=="http://127.0.0.1:18479":
        from server.local_ai import launch
        with socket.socket() as sock:
            sock.settimeout(.3)
            if sock.connect_ex(("127.0.0.1",18479))!=0:
                try:
                    proc = launch(os.getenv("OLLAMA_MODEL","qwen3:8b"))
                except (OSError,ValueError,StopIteration):
                    print("Modelul local nu poate fi încărcat. Verifică setările AI.")
    command.upgrade(Config("alembic.ini"),"head")
    from server.worker import start
    start()
    if "--open" in sys.argv:
        threading.Thread(target=open_when_ready,daemon=True).start()
    uvicorn.run("server.main:app",host="127.0.0.1",port=port,access_log=False,proxy_headers=False)
finally:
    if proc:
        proc.terminate()
