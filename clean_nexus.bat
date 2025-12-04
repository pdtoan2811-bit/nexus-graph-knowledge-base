@echo off
echo Stopping all Python processes...
taskkill /F /IM python.exe /T
echo.
echo Cleaning up database (Schema Change)...
if exist kuzu_db (
    rmdir /s /q kuzu_db
)
echo.
echo Launching Nexus...
REM Using specific Python version to avoid 3.14 compatibility issues
py -3.12 -m streamlit run app.py
pause
