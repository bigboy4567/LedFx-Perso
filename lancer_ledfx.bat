@echo off
setlocal
title LedFx (sources)
pushd "%~dp0"

rem Droits : la passerelle iCUE doit avoir les memes droits qu'iCUE. iCUE tourne normalement
rem SANS droits administrateur, alors rien n'est demande. ADMIN=1 seulement si iCUE a ete regle
rem pour tourner en administrateur : le script se relance alors en administrateur (Windows
rem demande confirmation) et cette fenetre se ferme.
set "ADMIN=0"
if not "%ADMIN%"=="1" goto after_admin
fltmc >nul 2>&1
if not errorlevel 1 goto after_admin
echo Demande des droits administrateur...
if "%~1"=="" (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs -WorkingDirectory '%~dp0'"
) else (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs -WorkingDirectory '%~dp0'"
)
if errorlevel 1 (
    echo Droits administrateur refuses : rien n'a ete lance.
    pause
)
popd
exit /b
:after_admin

rem Interface web : elle ne s'ouvre PAS toute seule au demarrage (http://localhost:%PORT% a
rem ouvrir soi-meme). OPEN_BROWSER=1 pour qu'elle s'ouvre dans le navigateur a chaque lancement.
rem (Lancer le script quand LedFx tourne deja ouvre l'interface : c'est ce qu'on lui demande.)
set "OPEN_BROWSER=0"
set "BROWSER_ARG=--no-browser"
if "%OPEN_BROWSER%"=="1" set "BROWSER_ARG="

rem Config de dev separee : ne touche jamais a %APPDATA%\.ledfx (LedFx 2.1.9)
set "CONFIG_DIR=%~dp0dev_config"
rem Les ports sont au-dessus de 15000 expres : la plage dynamique de Windows va de 1024
rem a 15000, et Hyper-V/WSL/Docker y reservent des blocs de 100 ports qui changent a
rem chaque demarrage (winerror 10013). 8888 est de toute facon pris par LedFx 2.1.9.
set "PORT=18899"
rem Port HTTPS pour le telephone (Pinceau LED) ; 8443 est pris par ThermoDash
set "PORT_S=18900"

if not exist ".venv\Scripts\python.exe" (
    echo [ERREUR] Environnement .venv introuvable dans %~dp0
    echo Il faut d'abord installer les dependances ^(uv sync^).
    pause
    exit /b 1
)

rem Passerelle iCUE (icue_bridge\) : envoie les effets aux peripheriques Corsair. Elle tourne
rem cachee dans cette meme fenetre (son journal : icue_bridge\ledfx_icue_bridge.log), et
rem s'arrete avec LedFx. START_BRIDGE=0 pour lancer LedFx seul ; BRIDGE_MODE : unique,
rem group ou fusion.
set "START_BRIDGE=1"
set "BRIDGE_MODE=unique"
set "BRIDGE_PORT=6477"
set "BRIDGE_ARGS="
if "%START_BRIDGE%"=="1" set "BRIDGE_ARGS=--bridge %BRIDGE_MODE% --bridge-port %BRIDGE_PORT%"

rem Deja lance (double-clic de trop) : on ouvre juste l'interface au lieu d'un 2e LedFx.
rem Via explorer : le navigateur s'ouvre ainsi avec les droits normaux, meme en ADMIN=1.
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul
if not errorlevel 1 (
    echo LedFx tourne deja sur le port %PORT% : ouverture de l'interface web.
    explorer "http://localhost:%PORT%"
    popd
    exit /b 0
)

rem Certificat HTTPS du telephone : les capteurs de mouvement exigent HTTPS.
rem Ne change rien s'il est a jour ; le reemet si l'adresse IP du PC a change.
".venv\Scripts\python.exe" tools\phone_cert.py "%CONFIG_DIR%"
if errorlevel 1 echo [ATTENTION] Certificat HTTPS non cree : le telephone n'aura que le mode Glisser.
set "LAN_IP="
rem "call" : sinon cmd retire le premier guillemet d'une commande for /f qui commence par un guillemet
for /f "usebackq delims=" %%i in (`call ".venv\Scripts\python.exe" -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('192.168.0.1', 9)); print(s.getsockname()[0])"`) do set "LAN_IP=%%i"

echo Lancement de LedFx depuis les sources
echo   Config : %CONFIG_DIR%
echo   Web    : http://localhost:%PORT%
if defined LAN_IP echo   Phone  : https://%LAN_IP%:%PORT_S%/phone
echo   Ctrl+C pour arreter
echo(

rem Avec OPEN_BROWSER=1 et sans argument : ouvre l'interface web. Avec arguments : ils vont a LedFx
rem et il ne l'ouvre pas
rem   ex. lancer_ledfx.bat -v          (logs detailles)
rem       lancer_ledfx.bat --pause-all (demarre sans effets actifs)
rem Le lanceur (tools\lancer.py) demarre la passerelle et LedFx dans cette fenetre,
rem avec --offline : pas de rapports Sentry vers LedFx ni de verification de mise a jour
".venv\Scripts\python.exe" tools\lancer.py --config "%CONFIG_DIR%" --port %PORT% --port-secure %PORT_S% %BROWSER_ARG% %BRIDGE_ARGS% %*
set "CODE=%ERRORLEVEL%"

popd
if not "%CODE%"=="0" (
    echo(
    echo LedFx s'est arrete avec le code %CODE%. Journal : %CONFIG_DIR%\ledfx.log
    pause
)
exit /b %CODE%
