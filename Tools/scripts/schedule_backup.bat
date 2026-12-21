@echo off
rem Sets up an automatic GitHub backup of this vault every 2 hours (runs hidden, only while you are signed in to Windows).
rem Run it once. To remove it later:  schtasks /delete /tn "Vault backup - <vault folder name>" /f
cd /d "%~dp0"
for %%I in ("%~dp0..\..") do set VAULT=%%~nxI
schtasks /create /sc hourly /mo 2 /tn "Vault backup - %VAULT%" /tr "pyw \"%~dp0github_backup.py\" --auto" /f
echo.
echo Done. Results are written to Tools\backup.log after each run.
pause
