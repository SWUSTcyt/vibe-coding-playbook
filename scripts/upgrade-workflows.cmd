@echo off
setlocal
chcp 65001 >nul
python -B -X utf8 "%~dp0upgrade_workflows.py" --siblings --latest --apply
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Check the messages above. Some projects may require review.
if not defined WORKFLOW_NO_PAUSE pause
exit /b %rc%
