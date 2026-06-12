@echo off
set "PROJECT_ROOT=%~dp0.."
cd /d "%PROJECT_ROOT%"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm --onefile --windowed --name FocusGuard --distpath outputs\builds\dist --workpath outputs\builds\build --specpath configs src\focusguard\app.py
if exist outputs\builds\dist (
  copy /Y configs\focusguard_config.json outputs\builds\dist\focusguard_config.json >nul
)
pause
