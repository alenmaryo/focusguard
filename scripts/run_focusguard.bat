@echo off
set "PROJECT_ROOT=%~dp0.."
cd /d "%PROJECT_ROOT%"
start "" pyw "%PROJECT_ROOT%\src\focusguard\app.py"
