@echo off
echo Stopping all Python processes to release database lock...
taskkill /F /IM python.exe /T
echo.
echo Running Database Repair...
py -3.12 repair_db.py
pause
