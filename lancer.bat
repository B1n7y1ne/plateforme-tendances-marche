@echo off
setlocal
cd /d "%~dp0"
rem pret.txt n'existe que si l'installation est allee jusqu'au bout.
if exist ".venv\pret.txt" goto lancer
echo Installation des bibliotheques (internet necessaire).
echo Cela peut prendre plusieurs minutes. Ne fermez pas cette fenetre.
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto erreur
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto erreur
echo ok> ".venv\pret.txt"
:lancer
".venv\Scripts\python.exe" main.py web %*
pause
exit /b
:erreur
echo.
echo Installation impossible. Verifiez que Python 3.12 est installe et que vous etes connecte a internet.
echo Relancez ensuite ce fichier : l'installation reprendra.
pause
