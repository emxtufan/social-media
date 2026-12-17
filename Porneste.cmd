@echo off
cd /d "%~dp0"
if not exist ".env" copy ".env.example" ".env" >nul
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto failed
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto failed
)
if not exist "node_modules\.bin\vite.cmd" call npm.cmd ci --legacy-peer-deps || goto failed
if not exist "dist\index.html" call npm.cmd run build || goto failed
echo ESA Social Manager - http://localhost:5173
.venv\Scripts\python.exe run.py --open
if errorlevel 1 goto failed
exit /b
:failed
echo Verifica mesajul si LINKEDIN_SETUP.md.
pause
