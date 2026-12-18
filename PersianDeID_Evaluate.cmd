@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
if exist "%~dp0.venv-ner\Scripts\python.exe" set "PYEXE=%~dp0.venv-ner\Scripts\python.exe"
if not defined PYEXE goto try_launcher
"%PYEXE%" -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_launcher
"%PYEXE%" -B -E -m persiandeid.bench.evaluation_window
if errorlevel 1 goto failed
exit /b 0

:try_launcher
py -3.14 -B -E -c "import sys, encodings" >nul 2>&1
if errorlevel 1 goto try_default
py -3.14 -B -E -m persiandeid.bench.evaluation_window
if errorlevel 1 goto failed
exit /b 0

:try_default
py -3 -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_python
py -3 -B -E -m persiandeid.bench.evaluation_window
if errorlevel 1 goto failed
exit /b 0

:try_python
python -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto missing
python -B -E -m persiandeid.bench.evaluation_window
if errorlevel 1 goto failed
exit /b 0

:missing
echo PersianDeID Studio needs Python 3.10 or later. Install Python, then reopen PersianDeID.cmd.
pause
exit /b 1

:failed
echo PersianDeID Studio could not start. Please extract the entire ZIP before launching it.
pause
exit /b 1
