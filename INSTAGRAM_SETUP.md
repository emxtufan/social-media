# Instagram în ESA Social Manager

## Lucrul local

Închide fereastra serverului vechi și pornește **Porneste.cmd** din același cont Windows. Reîncarcă [ESA](http://localhost:5173/#/accounts) cu Ctrl+F5. La prima pornire, migrarea păstrează destinația LinkedIn a postărilor și regulilor existente.

Poți începe imediat cu **Creează postare → Instagram · Draft fără cont**. În **Generează cu AI** și **Automatizări → Automatizare nouă**, selectează Instagram. AI scrie descrierea. Adaugi fotografia sau videoclipul în editor. Un draft poate fi salvat și fără fișiere. Automatizările creează drafturi pentru revizuire.

## Ce trebuie pregătit pentru publicare

1. Folosește un cont Instagram profesional **Business** sau **Creator**. În [Meta for Developers](https://developers.facebook.com/apps/) creează sau selectează o aplicație și adaugă Instagram. Alege **API setup with Instagram login**. Acest flux folosește autentificarea directă cu Instagram.
2. În [configurarea produsului Instagram](https://developers.facebook.com/documentation/instagram-platform/create-an-instagram-app), adaugă contul profesional. Pentru teste, verifică rolurile aplicației și acceptă invitația pentru contul de test în Instagram, dacă este cerută. Pentru conturi externe, verifică în Meta cerințele de acces și App Review.
3. Configurează un domeniu HTTPS accesibil public. Poți păstra ESA pe PC. Folosește instrucțiunile din secțiunea următoare. Meta trebuie să descarce imaginile și clipurile în timpul publicării.
4. În **Instagram → API setup with Instagram login → Business login settings**, copiază **Instagram App ID** și **Instagram App Secret** în consola deschisă cu **Configureaza-Instagram.cmd**. Configuratorul cere întâi originea HTTPS, apoi datele aplicației Instagram. Păstrează secretul doar în consola locală. Nu îl trimite în chat. Perechea este criptată prin Windows DPAPI în `%LOCALAPPDATA%\ESASocialManager\instagram.dpapi`. Originea se păstrează separat în `instagram-origin.txt`.
5. Copiază cele trei adrese afișate de configurator în **OAuth redirect URIs**, **Deauthorize callback URL** și **Data deletion request URL**, fiecare în câmpul său. Păstrează protocolul și calea exact cum apar, fără bară suplimentară la final. Permisiunile solicitate de ESA sunt `instagram_business_basic` și `instagram_business_content_publish`. Vezi [Business Login for Instagram](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login).
6. Închide serverul ESA și redeschide **Porneste.cmd**. Deschide adresa de revenire dintr-o altă rețea, fără parametri. Răspunsul așteptat conține `"callback":"reachable"`. În ESA intră la **Conturi conectate → Conectează Instagram**. Autorizează contul în Instagram pe același dispozitiv și în același browser cu sesiunea ESA. După întoarcere verifică numele **@cont** și eticheta **Instagram · Cont profesional**.

## HTTPS pentru serverul de pe PC

Pe Windows, ESA ascultă implicit la `127.0.0.1:5173`. Păstrează `APP_URL=http://localhost:5173` și setările LinkedIn. Pentru Instagram alege o origine HTTPS dedicată, sub controlul tău. Exemplul `ig.example.org` este un substituent. Accesul public, DNS-ul și certificatul nu se activează prin configurator.

Un proxy invers sau un tunel HTTPS trebuie să păstreze antetul Host al domeniului public, calea și parametrii de interogare. Permite exclusiv rutele următoare, fără autentificare suplimentară la proxy. Folosește **Conturi conectate → Setări Instagram** pentru a copia cele trei adrese din Business login settings în câmpurile corespunzătoare din Meta.

| Rută | Rol |
|---|---|
| GET `/api/auth/instagram/callback` | **OAuth redirect URI**. ESA predă browserului un tichet criptat, valabil două minute, verificat în sesiunea inițială. |
| POST `/api/auth/instagram/deauthorize` | **Deauthorize callback URL**. La revocarea accesului, se elimină autorizarea și se opresc programările viitoare. |
| POST `/api/auth/instagram/delete` | **Data deletion request URL**. Cererile semnate determină eliminarea datelor contului primite de la Instagram, a identificatorilor și a linkurilor de publicare din ESA. |
| GET `/api/instagram/deletion/*` | Starea cererii pe baza codului de confirmare. |
| GET sau HEAD `/api/instagram/media/*` | Descărcarea fișierelor prin linkuri semnate doar în cursul publicării, cu expirare la cel mult 30 de minute. |

ESA verifică semnătura Meta pentru cele două rute POST. Fișierele încărcate de echipă și textele create în ESA se gestionează separat. Vezi [instrucțiunile Meta despre ștergerea datelor](https://developers.facebook.com/docs/development/create-an-app/app-dashboard/data-deletion-callback/).

Blochează celelalte căi pe acest domeniu, inclusiv `/`, `/api/me` și `/api/auth/instagram/complete`. Verifică din exterior că accesul la ele este refuzat. Nu expune direct portul 5173. Dezactivează cache-ul și logarea adreselor cu parametri. Pentru MP4, păstrează antetul Range. La publicările programate lasă pornite PC-ul, ESA și conexiunea HTTPS.

Dacă ai deja Caddy pe același calculator, DNS configurat și acces HTTPS din exterior, [Caddyfile.instagram](Caddyfile.instagram) este un exemplu de configurație separată. Variabila `ESA_IG_HOST` conține doar numele domeniului. Verifică regulile înainte de activare. Exemplul nu se pornește automat.

## Configurare prin variabile de mediu

Ca alternativă la configuratorul Windows, setează pe server `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET` și `INSTAGRAM_PUBLIC_URL`. Perechea de chei din mediu are prioritate. Lasă ambele câmpuri pentru chei goale dacă folosești configuratorul. Evită salvarea secretelor în folderul sincronizat prin OneDrive. Pe un server ESA deja public prin HTTPS poți folosi direct `APP_URL` pentru întoarcere și fișiere, lăsând `INSTAGRAM_PUBLIC_URL` gol. API-ul și workerul trebuie să aibă aceeași configurație și același spațiu de fișiere. Versiunea API implicită este `v27.0`, configurabilă prin `INSTAGRAM_API_VERSION`.

## Prima postare

Selectează explicit contul Instagram în editor. Pentru ambele rețele, duplică draftul și schimbă destinația copiei. Fiecare trimitere are propria confirmare.

- **Fotografie**. JPG sau PNG static, maximum 10 MB la încărcarea în ESA, cu raport lățime/înălțime între 4:5 și 1,91:1. ESA trimite o copie JPEG fără EXIF, cu fundal alb pentru transparență. Originalul rămâne în spațiul de lucru.
- **Carusel**. 2–20 de fotografii. Folosește același raport pentru toate ca să eviți decuparea automată. Verifică ordinea cu săgețile din previzualizare.
- **Reel**. Un MP4, maximum 500 MB în ESA, 3 secunde–15 minute, H.264 sau HEVC, 23–60 fps și sunet AAC dacă există. Un exemplu potrivit este 1080 × 1920 la 30 fps. Meta face validarea finală a codării.
- **Descriere**. Până la 2.200 de caractere. Alege **Publică acum** sau **Programează**, verifică numele contului, apoi confirmă. Vezi [publicarea prin Meta](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/content-publishing/) și [specificațiile fișierelor](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media).

La un rezultat incert, verifică Instagram înainte de a duplica postarea. ESA nu retrimite automat o publicare cu rezultat incert. Un ID de publicare confirmat este păstrat chiar dacă Meta nu returnează un permalink.

Workerul încearcă reînnoirea automată a autorizărilor valide în ultima săptămână înainte de expirare. Dacă autorizația a fost revocată sau a expirat, folosește **Reconectează Instagram**. **Deconectează** elimină autorizarea din ESA și oprește programările viitoare ale contului. Poți retrage separat accesul aplicației în setările Instagram.
