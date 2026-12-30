@echo off
setlocal
cd /d "%~dp0"
set "LOG=%~dp0StockCast-startup.log"
echo Starting StockCast > "%LOG%"
title StockCast
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "OMP_NUM_THREADS=2"
set "STOCKCAST_HOST=127.0.0.1"
if exist ".venv\Scripts\python.exe" goto dependencies
echo Preparing an isolated Python environment for StockCast...
py -3.12 -c "import sys; assert sys.maxsize > 2**32" >nul 2>nul
if errorlevel 1 goto fallback
py -3.12 -m venv .venv 2>> "%LOG%"
if errorlevel 1 goto failed
goto dependencies
:fallback
python -c "import sys; assert sys.version_info[:2] == (3,12) and sys.maxsize > 2**32" >nul 2>nul
if errorlevel 1 goto missing
python -m venv .venv 2>> "%LOG%"
if errorlevel 1 goto failed
:dependencies
if exist ".venv\stockcast-installed" goto launch
if not exist "wheels\" goto online
echo Installing the bundled offline packages...
".venv\Scripts\python.exe" -m pip install --no-index --find-links=wheels -r requirements.txt 2>> "%LOG%"
if errorlevel 1 goto failed
goto installed
:online
echo Installing Python dependencies for the first run...
".venv\Scripts\python.exe" -m pip install -r requirements.txt 2>> "%LOG%"
if errorlevel 1 goto failed
:installed
echo installed> ".venv\stockcast-installed"
:launch
echo Loading StockCast. Keep this window open until you finish.
echo The StockCast home page will open in your browser. Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -I -B -u "%~dp0launch.py" 2>> "%LOG%"
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install 64-bit Python 3.12 with its launcher, then open this file again. >> "%LOG%"
:failed
echo StockCast could not start. See StockCast-startup.log next to this file.
start "" notepad.exe "%LOG%"
pause
exit /b 1
