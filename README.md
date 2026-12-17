# ESA Social Manager

Aplicație în română pentru LinkedIn și Instagram, cu editor, calendar, drafturi AI, conturi, echipă, API și worker. Pe Windows deschide **Porneste.cmd** și intră pe [localhost:5173](http://localhost:5173). Vezi configurarea pentru [Instagram Business și Creator](INSTAGRAM_SETUP.md) sau [LinkedIn](LINKEDIN_SETUP.md). Pentru distribuția Postiz originală există [o configurație Docker separată](postiz/compose.yaml).

## Windows

Pe acest calculator aplicația este deja compilată. `Porneste.cmd` pornește serverul, migrarea, workerul și motorul AI local dacă este configurat. Pe o mașină nouă folosește Python 3.12 și Node 24. Pornirea manuală din PowerShell, în directorul proiectului, se face astfel.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci --legacy-peer-deps
npm.cmd run build
.\.venv\Scripts\python.exe run.py
```

Local, dacă DATABASE_URL este gol, ESA folosește SQLite cu jurnal WAL, fișiere în .runtime/media și limitare în memoria procesului. Configurația VPS folosește PostgreSQL, Redis și un worker separat. Pentru dezvoltare cu Vite pornește separat `python -m alembic upgrade head`, `python -m uvicorn server.main:app --no-access-log --port 8000`, `python -m server.worker` și `npm.cmd run dev` folosind mediul virtual. Nu activa logarea adreselor OAuth cu parametri. Vite este pentru dezvoltare locală cu date de test.

În configurația locală pregătită, Qwen3 8B rulează prin llama-server instalat cu Ollama la 127.0.0.1:18479. La pornirea motorului, modelul poate avea nevoie de aproximativ un minut. Procesul eliberează memoria după inactivitate. Pentru o instalație standard Ollama pornește serviciul cu modelul disponibil și setează `OLLAMA_URL=http://127.0.0.1:11434` și `OLLAMA_MODEL=qwen3:8b`. Elimină valoarea OLLAMA_URL pentru dezactivare. AI folosește numele spațiului, instrucțiunea și, la recurență, începutul ultimului draft generat de regulă. Nu trimite tokenuri LinkedIn modelului.

## Lucrul cu postări

- Owner și Admin gestionează conectările, echipa, automatizările, cheile API și webhookurile. Owner poate desemna administratori. Editor poate crea, modifica și confirma postări. Viewer poate citi.
- Fiecare postare are un singur cont destinație. Pentru alt profil se poate duplica și schimba contul. Un draft poate exista fără cont. Publicarea folosește starea salvată și un număr de revizie pentru a evita trimiterea unei versiuni depășite.
- Înregistrarea SQL conține și data scadentă a jobului. O tranziție atomică marchează postarea și creează încercarea. Preluarea de către worker este și ea atomică. O eroare cu rezultat incert rămâne pentru verificare. Protecția acoperă trimiterea concurentă a aceleiași postări. Două drafturi create independent cu același text sunt înregistrări distincte.
- Notificările webhook conțin identificatorul evenimentului, identificatorul postării, revizia, starea, ora și URN-ul disponibil. Configurează `WEBHOOK_HOSTS` cu domenii HTTPS de încredere separate prin virgule. Verifică semnătura hexazecimală HMAC-SHA256 a corpului brut în `X-ESA-Signature` și deduplică după ID-ul evenimentului. Livrarea face o încercare. Istoricul ultimului rezultat se vede în API & Integrări.
- Pentru Instagram poți salva un draft fără cont și poți alege rețeaua la generarea AI sau în automatizări. Pentru publicare, atașează o fotografie, un carusel de imagini sau un Reel și selectează contul profesional. Meta preia fișierele prin [linkuri HTTPS temporare](INSTAGRAM_SETUP.md).

## REST și asistent

În **API & Integrări** creează o cheie pentru spațiul curent și selectează drepturile necesare. Trimite cheia ca Bearer. Cheia se afișează o dată. Vezi [Swagger](http://localhost:5173/api/docs) și [OpenAPI](http://localhost:5173/api/openapi.json).

```python
import os, httpx
c = httpx.Client(base_url="http://localhost:5173/api/v1/",
                 headers={"Authorization": "Bearer " + os.environ["ESA_API_KEY"]},
                 timeout=200)
draft = c.post("posts", json={"body": "Text pentru verificare"}).raise_for_status().json()
draft = c.patch("posts/" + draft["id"], json={
    "body": "Varianta revizuită", "revision": draft["revision"]
}).raise_for_status().json()
print(draft["status"])
```

Citirea necesită read, drafturile și fișierele necesită write, generarea necesită generate, iar acțiunile de publicare necesită publish. Pentru `POST /posts/{id}/schedule` trimite `revision` și `when` în ISO 8601 cu fus orar. Pentru `publish` și `cancel` trimite `revision`. Confirmarea publicării prin API autorizează workerul să trimită. Verifică starea ulterior prin GET. Administrarea cheilor necesită o sesiune umană și drepturi de administrator.

`mcp_esa.py` este un server MCP local prin stdio. Într-un client MCP local selectează executabilul Python din .venv, argumentul absolut către mcp_esa.py și variabilele ESA_URL și ESA_API_KEY furnizate privat de client. Folosește o cheie cu read, write și generate. Sunt disponibile `list_drafts`, `create_draft` și `generate_draft`. Acest adaptor nu are comandă de publicare. Clientul extern trebuie configurat separat. O sesiune ChatGPT nu primește automat acces la localhost.

Pentru un draft Instagram folosește `"platform": "instagram"` în corpul cererii către `/api/v1/posts`, `/api/v1/generate`, `/api/v1/automations` sau în argumentele MCP pentru creare și generare. Dacă dai un cont la crearea postării, rețeaua se deduce din cont. O destinație explicită incompatibilă este refuzată. La pornire, migrarea păstrează postările și regulile existente pe LinkedIn.

## Verificare

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.calendar_browser
```

Testele în browser folosesc pachetul Playwright pentru Python și Chrome. Testul calendarului pornește o instanță izolată fără worker. Pentru fluxul general pornește într-o consolă de test separată un server pe portul 5193 cu ESA_PORT=5193, APP_URL=http://localhost:5193, ESA_DATA setat la un director temporar, DATABASE_URL gol și fără credențiale LinkedIn. Rulează `python tests/browser_flow.py` din altă consolă. Testele API folosesc o bază temporară. Opțiunea de test ESA_TEST_PG_PASSWORD este exclusiv pentru o instanță PostgreSQL de test pe portul 55917 și golește tabelele din aceasta.

Versiunea inițială a fost testată cu SQLite și PostgreSQL 18. Pentru integrarea Instagram am folosit SQLite și Chrome cu date de test. Testele pentru LinkedIn și Instagram folosesc răspunsuri HTTP controlate. Autorizarea reală și publicarea depind de configurarea furnizorului și de acordul utilizatorului. Docker Compose, Redis, distribuția Postiz și deploymentul VPS nu au fost executate aici.
