@echo off
setlocal
cd /d "%~dp0"
set "PERSIANDEID_KINSHIP_INPUT=%~1"
if not "%~2"=="" goto failed
set "PYEXE="
if exist "%~dp0.venv-ner\Scripts\python.exe" set "PYEXE=%~dp0.venv-ner\Scripts\python.exe"
if not defined PYEXE goto try_launcher
"%PYEXE%" -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_launcher
"%PYEXE%" -B -E -S "tests\check_kinship.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_launcher
py -3.14 -B -E -c "import sys, encodings" >nul 2>&1
if errorlevel 1 goto try_default
py -3.14 -B -E -S "tests\check_kinship.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_default
py -3 -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_python
py -3 -B -E -S "tests\check_kinship.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_python
python -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto missing
python -B -E -S "tests\check_kinship.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:missing
echo PersianDeID Studio needs Python 3.10 or later. Install Python, then reopen PersianDeID.cmd.
pause
exit /b 1

:inspect
echo Inspect kinship_summary and line 23 locally.
echo No documents were written.
pause
exit /b 2

:failed
echo Inspect the JSON above. For this check, drop one original DOCX file on this command.
pause
exit /b 1

:done
echo.
echo Finished. No documents were written.
pause
exit /b 0
