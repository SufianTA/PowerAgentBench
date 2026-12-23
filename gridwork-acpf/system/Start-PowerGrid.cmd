@echo off
cd /d "%~dp0"
where python >nul 2>nul && (python launch_offline.py & exit /b)
py -3 launch_offline.py
if errorlevel 1 pause
