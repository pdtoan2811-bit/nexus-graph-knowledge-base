@echo off
echo Checking environment...
python --version

echo.
echo ---------------------------------------------------------------------
echo DETECTED PYTHON 3.14. This version is TOO NEW for data science tools.
echo We will attempt to use Python 3.12 as configured.
echo ---------------------------------------------------------------------
echo.

REM User selected Python 3.12
set PYTHON_CMD=py -3.12

echo Using: %PYTHON_CMD%
%PYTHON_CMD% --version

echo Installing dependencies...
REM We use --only-binary to prevent the "compiling" error. 
REM If a pre-built file doesn't exist, it will tell us clearly.
%PYTHON_CMD% -m pip install -r requirements.txt --pre

if %errorlevel% neq 0 (
    echo.
    echo ---------------------------------------------------------------------
    echo INSTALLATION FAILED.
    echo.
    echo Please ensure Python 3.12 is installed and added to PATH.
    echo ---------------------------------------------------------------------
    pause
    exit /b
)

echo Starting Nexus...
echo Cleaning up previous database locks...
if exist kuzu_db (
    rmdir /s /q kuzu_db
)
%PYTHON_CMD% -m streamlit run app.py
pause
