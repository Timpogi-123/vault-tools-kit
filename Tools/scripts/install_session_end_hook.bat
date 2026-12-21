@echo off
rem Creates .claude\settings.json in this vault so a Claude Code session runs the GitHub backup when it ends.
rem It never overwrites an existing settings file. Delete .claude\settings.json to remove the hook.
cd /d "%~dp0..\.."
if exist ".claude\settings.json" (
  echo .claude\settings.json already exists. Not changed. Add the SessionEnd hook by hand instead:
  echo   command: py Tools/scripts/github_backup.py --auto
  pause
  exit /b 0
)
if not exist ".claude" mkdir ".claude"
(
echo {
echo   "hooks": {
echo     "SessionEnd": [
echo       { "hooks": [ { "type": "command", "command": "py Tools/scripts/github_backup.py --auto", "timeout": 300 } ] }
echo     ]
echo   }
echo }
) > ".claude\settings.json"
echo Done. Claude Code sessions opened in this vault now run the backup when they end.
pause
