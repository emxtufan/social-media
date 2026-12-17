@echo off
cd /d "%~dp0"
where docker >nul 2>nul
if errorlevel 1 (
  echo Docker Desktop este necesar pentru Postiz original. Pentru ESA ruleaza Porneste.cmd.
  pause
  exit /b 1
)
python configure.py postiz
if errorlevel 1 exit /b 1
docker compose --env-file postiz/.env -f postiz/compose.yaml up -d --wait
if errorlevel 1 (
  pause
  exit /b 1
)
echo Postiz - http://localhost:4007
pause
