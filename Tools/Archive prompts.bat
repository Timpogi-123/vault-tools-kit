@echo off
rem Opens the prompt archive page in your browser. Click Quit on the page to stop.
cd /d "%~dp0scripts"
set PY=py
where py >nul 2>nul || set PY=python
where %PY% >nul 2>nul || (echo Python was not found. Install it from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
%PY% archive_ui.py
pause
