@echo off
rem Starts everything: double-click this file, or run start.bat
setlocal
cd /d "%~dp0"

echo.
echo 1/4 Checking what Yusri needs...
where ollama >nul 2>nul
if errorlevel 1 goto no_ollama

rem Runs on the first start, and again when an update changes what the app depends on.
fc /b pyproject.toml .venv\.installed >nul 2>nul
if not errorlevel 1 goto ready
where uv >nul 2>nul
if errorlevel 1 goto no_uv
echo.
echo 2/4 Installing Yusri's parts. The first time this takes a few minutes; uv shows its progress below.
uv venv -q --allow-existing --python 3.12 .venv
if errorlevel 1 goto failed
set "VIRTUAL_ENV=.venv"
uv pip install -e .
if errorlevel 1 goto failed
copy /y pyproject.toml .venv\.installed >nul

:ready
echo.
echo 2/4 Yusri's parts are installed.
rem The family's model, or for a new home the one that fits this computer's memory (the app picks the same).
set "MODEL=qwen3.5:4b"
for /f "delims=" %%m in ('.venv\Scripts\python.exe -m household.models 2^>nul') do set "MODEL=%%m"
curl -s -m 2 http://127.0.0.1:11434/api/version >nul 2>nul
if not errorlevel 1 goto ollama_up
echo.
echo 3/4 Starting the AI (Ollama)...
start "" /b ollama serve >nul 2>nul
for /l %%n in (1,1,10) do (
  ping -n 2 127.0.0.1 >nul
  curl -s -m 1 http://127.0.0.1:11434/api/version >nul 2>nul
  if not errorlevel 1 goto ollama_up
)
echo Ollama didn't start. Yusri will open, but receipts and Ask won't work until Ollama is running.
goto run

:ollama_up
ollama list 2>nul | findstr /c:"%MODEL%" >nul
if not errorlevel 1 goto run
echo.
echo 4/4 Downloading the AI model %MODEL%, about 3 GB. This happens once; the progress is shown below.
ollama pull %MODEL%
if errorlevel 1 echo The download didn't finish. Yusri will open, but receipts and Ask won't work until it does. Run start.bat to try again.

:run
rem HTTPS, if the family chose it (P2): Secure at home starts Caddy, Remote access starts Tailscale Serve. Plain HTTP keeps working.
set "HTTPS_MODE=off"
set "TAILSCALE=off"
for /f "tokens=1,* delims==" %%a in ('.venv\Scripts\python.exe -m household https 2^>nul') do (
  if "%%a"=="HTTPS_MODE" set "HTTPS_MODE=%%b"
  if "%%a"=="TAILSCALE" set "TAILSCALE=%%b"
  if "%%a"=="HOUSEHOLD_SITES" set "HOUSEHOLD_SITES=%%b"
  if "%%a"=="HOUSEHOLD_UPSTREAM" set "HOUSEHOLD_UPSTREAM=%%b"
  if "%%a"=="HOUSEHOLD_CADDY_DATA" set "HOUSEHOLD_CADDY_DATA=%%b"
  if "%%a"=="HTTPS_PORT" set "HTTPS_PORT=%%b"
  if "%%a"=="CADDYFILE" set "CADDYFILE=%%b"
  if "%%a"=="DATA_DIR" set "DATA_DIR=%%b"
)
if not "%HTTPS_MODE%"=="caddy" goto https_tailscale
rem The local way: Caddy's own certificate authority. No accounts, no internet.
where caddy >nul 2>nul
if errorlevel 1 (
  echo Secure at home is on, but Caddy isn't installed, so Yusri opens on plain HTTP at home.
  echo Install Caddy once ^(https://caddyserver.com/docs/install^), then run start.bat again.
  goto https_tailscale
)
start "Yusri HTTPS" /b caddy run --config "%CADDYFILE%" --adapter caddyfile >"%DATA_DIR%\caddy.log" 2>&1
echo HTTPS is on, with this computer's own certificate ^(Caddy, no internet needed^), on port %HTTPS_PORT%.
:https_tailscale
if not "%TAILSCALE%"=="on" goto https_off
rem A connected feature: needs the internet and a Tailscale account. Switched on by an admin on More, Settings, Connected features.
tailscale serve --bg "http://%HOUSEHOLD_UPSTREAM%" >nul 2>nul
if errorlevel 1 (
  echo Remote access is on, but Tailscale Serve didn't start. Is Tailscale installed and signed in? Yusri opens at home only.
  goto https_done
)
type nul >"%DATA_DIR%\tailscale-serve"
echo Tailscale Serve is on ^(needs internet^): open Yusri at this computer's Tailscale name, https://name.tailnet.ts.net
goto https_done
:https_off
rem Switched off: stop what Yusri started in Tailscale Serve, nothing else.
if not defined DATA_DIR goto https_done
if not exist "%DATA_DIR%\tailscale-serve" goto https_done
tailscale serve --https=443 off >nul 2>nul
del "%DATA_DIR%\tailscale-serve"
:https_done
echo.
echo Starting Yusri...
.venv\Scripts\python.exe -m household
if "%HTTPS_MODE%"=="caddy" taskkill /im caddy.exe /f >nul 2>nul
goto end

:no_ollama
echo.
echo   Yusri needs Ollama, and it is not installed on this computer.
echo   Get it from https://ollama.com/download and open it once.
echo   Then open a new window and run start.bat again.
goto stop

:no_uv
echo.
echo   Yusri needs uv, and it is not installed on this computer.
echo   Open PowerShell and run: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
echo   Then open a new window and run start.bat again.
goto stop

:failed
echo.
echo   Setting up didn't finish. Check your internet connection and run start.bat again.

:stop
echo.
if not defined CI pause
exit /b 1

:end
