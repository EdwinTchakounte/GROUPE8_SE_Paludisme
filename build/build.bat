@echo off
rem Construction de DiagPalu pour Windows. Resultat : build\dist\DiagPalu\DiagPalu.exe
cd /d "%~dp0.."
if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
)
.venv\Scripts\python -m PyInstaller build\diagpalu.spec --distpath build\dist --workpath build\work --noconfirm
if errorlevel 1 exit /b 1
echo Executable : build\dist\DiagPalu\DiagPalu.exe
