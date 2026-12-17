# ESA Social Manager · configurare LinkedIn

## Pornire pe acest calculator

1. Deschide `Porneste.cmd` din Linktine. Păstrează fereastra deschisă. Dacă serverul este deja pornit, accesează [ESA](http://localhost:5173).
2. Creează contul intern cu adresa ta, o parolă proprie ESA și numele spațiului, de exemplu **ESA Coder Solutions**. Parola ESA este separată de cea LinkedIn.
3. Poți deja scrie, salva și duplica texte. În **Drafturi → Idei ESA**, deschide unul dintre cele trei texte pregătite. În **Automatizări → Generează acum**, descrie tema, publicul și tonul.
4. Pentru drafturi periodice, intră în **Automatizări → Automatizare nouă**. Alege zilele și ora din România. O regulă creează câte un draft pentru revizuire. Verifică acordurile, informațiile și drepturile asupra fișierelor.
5. În **Conturi conectate**, alege **Pagină de companie** sau **Profil personal**. Doar Owner sau Admin poate gestiona autorizările. Pentru publicare pe pagina firmei, urmează direct [pașii pentru pagini](#5-pagini-de-companie-și-acces-extins).

## Configurare inițială pentru administratorul platformei

### 1. Creează sau selectează aplicația

Accesează [LinkedIn Developer Portal → My apps](https://www.linkedin.com/developers/apps) cu profilul persoanei care gestionează integrarea. Folosește **Create app** dacă aplicația nu există. Numele propus este **ESA Social Manager**. În câmpul LinkedIn Page caută pagina oficială **ESA Coder Solutions** după nume sau URL. Verifică firma și sigla. Nu selecta o pagină cu nume asemănător.

Încarcă sigla pentru care ai drepturi și indică URL-ul public HTTPS pentru politica de confidențialitate după verificarea juridică. Consultă termenii pe care îi accepți în numele firmei. Aplicația locală are paginile [confidențialitate](http://localhost:5173/#/privacy), [termeni](http://localhost:5173/#/terms), [ștergerea datelor](http://localhost:5173/#/deletion) și [deconectare](http://localhost:5173/#/disconnect). Toate sunt proiecte. Completează identitatea operatorului, contactul, termenele, temeiurile de prelucrare, destinatarii, procedura de ștergere și condițiile înainte de publicare.

În **Settings**, verifică asocierea cu pagina firmei. Folosește **Verify** sau **Generate URL** dacă portalul cere confirmare. Administratorul autorizat al paginii trebuie să urmeze linkul de verificare și să confirme asocierea. Verifică starea afișată de portal.

### 2. Activează produsele pentru profil personal

În **Products**, cere acces la **Sign In with LinkedIn using OpenID Connect** și **Share on LinkedIn**. După activare, în **Auth → OAuth 2.0 scopes** verifică `openid`, `profile`, `w_member_social`. Fluxul personal ESA cere doar aceste drepturi. Emailul de autentificare este cel al contului ESA. Nu cerem emailul LinkedIn.

În **Auth → Authorized redirect URLs**, înregistrează adresa exactă, fără fragment sau bară suplimentară la final.

| Mediu | Callback |
| --- | --- |
| Test local, numai dacă portalul acceptă localhost HTTP pentru aplicația ta | `http://localhost:5173/api/auth/linkedin/callback` |
| Producție propusă | `https://social.esa-coder-solutions.com/api/auth/linkedin/callback` |

[Documentația OAuth](https://learn.microsoft.com/en-us/linkedin/shared/authentication/authorization-code-flow) indică HTTPS. Dacă portalul refuză localhost, folosește un domeniu de dezvoltare HTTPS controlat de tine, cu un proxy către serverul de test. Setează `APP_URL` la adresa HTTPS de test și `LINKEDIN_REDIRECT_URI` la aceeași origine urmată de `/api/auth/linkedin/callback`. Deschide ESA de la adresa respectivă, pentru ca sesiunea să ajungă înapoi la callback. Înregistrarea unui URL în portal nu publică aplicația pe internet. Folosește un mediu HTTPS separat pentru producție.

### 3. Salvează datele aplicației pe server

În fila **Auth**, **Application credentials**, găsești **Client ID** și **Client Secret**. Afișează secretul doar local. Nu îl trimite în conversații, capturi de ecran sau în frontend.

- Pe acest PC Windows deschide **Configureaza-LinkedIn.cmd**. Introdu Client ID și Client Secret în consola locală. Secretul se tastează fără ecou. Programul stochează perechea prin DPAPI în `%LOCALAPPDATA%\ESASocialManager\linkedin.dpapi`. Folosește același cont Windows pentru aplicație. Redeschide serverul dacă este pornit din alt cont.
- Alternativ, configurează pe server `LINKEDIN_CLIENT_ID` și `LINKEDIN_CLIENT_SECRET` prin mediul procesului sau fișier privat de configurare. Aceste valori au prioritate. Lasă ambele goale când folosești configuratorul Windows.
- Proiectul de pe Desktop se află în OneDrive. Nu salva secrete reale în fișiere sincronizate. La utilizare cu date reale mută datele și cheile într-o locație privată cu `ESA_DATA`, de exemplu `C:/Users/GPRO/AppData/Local/ESASocialManager/data`. Pentru o instalare existentă oprește serverul, copiază împreună baza, fișierele media, session_secret și token_encryption_key din .runtime, setează calea și verifică datele înainte de a elimina vreo copie. Nu schimba cheia fără migrarea tokenurilor.

### 4. Testează conectarea

Dacă Windows raportează că nu poate decripta configurarea, închide instanța veche a serverului și pornește `Porneste.cmd` prin dublu clic din contul care a salvat configurarea. Închiderea filei Chrome nu oprește serverul. Verifică mesajul „LinkedIn: configurarea locala a fost citita” din fereastra de pornire. Acest mesaj confirmă citirea locală. Validarea la LinkedIn are loc ulterior, prin OAuth.

1. Pentru un profil, intră în **Conturi conectate → Conectează un cont → Profil personal** și autorizează profilul dorit în interfața oficială LinkedIn.
2. Verifică pe domeniul LinkedIn ce cont și ce permisiuni sunt afișate. Acceptă personal. Nu introduce parola LinkedIn în ESA.
3. La întoarcere verifică numele, poza disponibilă, permisiunile și expirarea. O conectare repetată actualizează același profil din spațiul curent. Reconectarea unui cont existent verifică identitatea returnată.
4. În editor selectează contul și salvează un draft. Pentru o postare reală, citește textul și confirmă explicit **Publică acum** sau **Programează**. Vizibilitatea este publică. Verifică **Publicate**, istoricul și linkul LinkedIn.
5. **Deconectează** elimină credențialele stocate și oprește programările viitoare ale contului. Poți retrage separat permisiunea din aplicațiile autorizate în setările LinkedIn. Deconectarea nu elimină postările existente pe LinkedIn.

### 5. Pagini de companie și acces extins

Profilul de administrator autorizează accesul. Pagina pe care o selectezi în ESA este autorul postării. Poți păstra separat conexiunea pentru profilul personal. Asocierea unei pagini la crearea aplicației în portal nu acordă drept de publicare.

Verifică întâi **Auth → OAuth 2.0 scopes** pe aplicația existentă. Dacă are deja ambele drepturi, `rw_organization_admin` și `w_organization_social`, poți configura același Client ID și pentru pagini. Continuă de la pasul 2. Drepturile `r_events` și `rw_events` aparțin produsului **Events Management API** și acoperă evenimente. `w_member_social` permite publicarea pe profilul personal. ESA solicită o autorizare distinctă pentru pagini chiar dacă folosești aceeași aplicație.

1. Pentru [Community Management API, Development Tier](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/community-management-overview?view=li-lms-2026-11), folosește o aplicație nouă, fără alte produse. În [LinkedIn Developers](https://www.linkedin.com/developers/apps), alege **Create app**, asociază firma, verifică pagina și solicită **Products → Community Management API → Request access**. Dacă ai deja o aplicație separată aprobată, folosește-o. Urmează [procesul de aprobare](https://learn.microsoft.com/en-us/linkedin/marketing/community-management-app-review).
2. În **Auth → Authorized redirect URLs**, adaugă și pentru aplicația firmei adresa exactă din **Conturi conectate → Pagină de companie**. Pentru serverul local este `http://localhost:5173/api/auth/linkedin/callback`. Verifică permisiunile `rw_organization_admin` pentru [lista paginilor autorizate](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/organization-authorizations/organization-authorizations) și `w_organization_social` pentru [publicare](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api).
3. Pe acest PC, rulează **Configureaza-Pagini-LinkedIn.cmd**. Introdu Client ID și Client Secret ale aplicației pentru pagini în consola locală. Cheile sunt stocate separat, criptate pentru utilizatorul Windows, în `%LOCALAPPDATA%\ESASocialManager\linkedin-pages.dpapi`. Lasă `LINKEDIN_ORG_CLIENT_ID` și `LINKEDIN_ORG_CLIENT_SECRET` goale dacă folosești acest configurator. Pe un server poți seta în schimb cele două variabile cu cheile dedicate aplicației pentru pagini. În ambele cazuri, activează `LINKEDIN_ORGANIZATIONS_ENABLED=true`. Activarea singură nu autorizează publicarea.
4. Închide serverul vechi și redeschide **Porneste.cmd** din același cont Windows. Intră în [Conturi conectate](http://localhost:5173/#/accounts) și apasă **Pagină de companie**. Dacă ai deja o pagină, folosește **Conectează un cont → Pagină de companie**. Autentifică-te pe LinkedIn cu profilul care administrează pagina. La întoarcere bifează firma și apasă **Conectează selecția**. ESA afișează numai pagini pentru care LinkedIn aprobă `ORGANIC_SHARE_CREATE`.
5. Verifică eticheta **LinkedIn · Pagină de companie** sub numele firmei. În editor alege explicit firma. Verifică numele și tipul de cont în confirmarea programării sau publicării. Drafturile noi pornesc fără destinație, iar cele salvate păstrează alegerea făcută.

Text în engleză de adaptat la situația reală a firmei și stadiul aplicației

> ESA Social Manager is a Romanian-language tool for creating, reviewing and scheduling LinkedIn posts in separate workspaces. We request access to let authorized administrators select LinkedIn Pages they are allowed to publish to. Our application checks Page permissions, lets the team edit text and attach media, and sends a post only after an authorized user confirms immediate publication or approves a schedule. Our optional local writing assistant creates drafts for human review. We use official OAuth and API endpoints, encrypt access tokens, keep a record of publication attempts and remove stored credentials when the connection is disconnected. We do not scrape profiles or automate engagement.

### 6. API-uri, erori și limite

- [OpenID Connect](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2) furnizează profilul prin userinfo. Un state expiră în 10 minute și poate fi consumat o dată. Revocarea detectată la trimitere sau expirarea fără refresh cere reconectare. [Refresh](https://learn.microsoft.com/en-us/linkedin/shared/authentication/programmatic-refresh-tokens) se folosește numai când este acordat și are termen valid.
- `LINKEDIN_PERSONAL_API=ugc` folosește [Share on LinkedIn](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin) pentru text, link în text și imagine individuală. Setează `rest` pentru a folosi [Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) și pentru acestea, după confirmarea accesului. Pagini, albume, PDF și video folosesc REST. Nu se încearcă automat un al doilea endpoint după trimitere.
- `LINKEDIN_API_VERSION=202611` este versiunea selectată din [tabelul de versiuni](https://learn.microsoft.com/en-us/linkedin/marketing/integrations/migrations). Revizuiește valoarea înainte de expirare. Accesul efectiv la API-urile de conținut se verifică în aplicația LinkedIn aprobată. Un 403 poate indica un produs lipsă.
- Editorul acceptă maximum 3.000 de caractere, până la 20 de [imagini](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/images-api) JPG, PNG sau GIF, un [videoclip](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/videos-api) MP4 de 3 secunde–30 minute sau un [PDF](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/documents-api) de maximum 100 MB și 300 pagini. ESA aplică plafoane locale de 10 MB per imagine și 500 MB per video. Acceptarea finală depinde de LinkedIn.
- Un rezultat incert, un timeout la trimitere, un răspuns 5xx sau un 201 fără identificator verificabil blochează retrimiterea acelei înregistrări. Verifică profilul sau pagina înainte de orice duplicare. Istoricul păstrează codul HTTP și un mesaj filtrat. Statisticile numără postări din ESA. Nu prezintă impresii sau interacțiuni estimate.

## Worker și producție

În Windows, `Porneste.cmd` pornește și workerul în procesul serverului. Poți închide browserul. Calculatorul și aplicația trebuie să ruleze pentru execuție la timp. Joburile rămân în SQL. După oprire, o programare restantă este preluată la repornire. Pentru o regulă AI restantă se generează cel mult un draft la recuperare. Un proces de publicare întrerupt rămâne pentru verificare după o oră. Datele se păstrează în UTC și sunt afișate în Europe/Bucharest.

Pentru un VPS Ubuntu cu Docker Engine și Compose, configurează DNS, porturile 80 și 443 și un director privat de proiect în afara sincronizării. Generează secretele pe server.

```bash
python3 configure.py production
# completează .env.production pe server, verifică APP_URL și callback-ul
docker compose --env-file .env.production config --quiet
docker compose --env-file .env.production up -d --build
docker compose --env-file .env.production ps
docker compose --env-file .env.production logs --tail 60 worker
```

Caddy gestionează HTTPS. API-ul și workerul au același volum media, secrete și PostgreSQL. Migrarea Alembic rulează înaintea lor. Redis deservește limitarea cererilor. Pentru AI configurează `OLLAMA_URL` spre un serviciu privat compatibil cu /v1/chat/completions, accesibil ambelor containere. Implicit generarea în producție este dezactivată. Nu expune serviciul de inferență pe internet.

Înainte de lansare verifică backupul și restaurarea, restricțiile de acces, verificarea emailurilor membrilor, limitele și scanarea fișierelor, procedura de ștergere, resursele, monitorizarea, funcționarea workerului și textele juridice. În versiunea locală nu există verificare prin email sau resetare de parolă. Verifică identitatea colaboratorilor înainte de a-i adăuga. Nu activa înscrierile publice până la revizuirea acestor puncte.

## Postiz original

În [codul providerului LinkedIn Postiz](https://github.com/gitroomhq/postiz-app/blob/main/libraries/nestjs-libraries/src/integrations/social/linkedin.provider.ts) profilul personal cere și permisiuni organizaționale. Vezi [configurarea oficială Postiz](https://docs.postiz.com/self-host/providers/linkedin). Din acest motiv, ESA are un flux independent care permite pornirea cu cele două produse personale.

Pentru a rula și distribuția originală, folosește un director privat nesincronizat și Docker Desktop în modul Linux sau un server cu Docker Compose. Pachetul separat din `postiz/compose.yaml` pornește imaginea oficială, două baze PostgreSQL, Redis și Temporal cu stocare SQL. Instanța are date, chei și sesiuni separate de ESA. Nu se transferă automat tokenuri, drafturi sau programări.

```powershell
python configure.py postiz
# completează postiz/.env cu datele aprobate pentru Postiz
.\Postiz.cmd
```

Adresa este http://localhost:4007. Callback-ul profilului este `http://localhost:4007/integrations/social/linkedin` iar cel al paginii este `http://localhost:4007/integrations/social/linkedin-page`, dacă portalul acceptă HTTP local. Folosește propriul domeniu HTTPS și actualizează URL-urile la publicare. Pentru versiunea consultată, Postiz documentează și Advertising API, cu r_basicprofile, rw_organization_admin, w_organization_social și r_organization_social. Verifică exact drepturile în fila Auth. După primul cont setează DISABLE_REGISTRATION=true și reaplică configurația. Alege o versiune fixă testată înainte de producție. Nu publica pe internet această configurație de test.

Resurse oficiale pentru [instalare](https://docs.postiz.com/self-host/installation/docker-compose), [sursă și licență AGPL-3.0](https://github.com/gitroomhq/postiz-app) și [conectarea MCP Postiz](https://docs.postiz.com/mcp/setup). Configurația separată nu a fost pornită aici în lipsa Docker.
