@echo off
setlocal
cd /d "%~dp0"
set "PERSIANDEID_FORM_INPUT=%~1"
set "PERSIANDEID_FORM_INPUT2=%~2"
set "PERSIANDEID_FORM_INPUT3=%~3"
if not "%~4"=="" goto failed
set "PYEXE="
if exist "%~dp0.venv-ner\Scripts\python.exe" set "PYEXE=%~dp0.venv-ner\Scripts\python.exe"
if not defined PYEXE goto try_launcher
"%PYEXE%" -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_launcher
"%PYEXE%" -B -E -S "tests\check_form.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_launcher
py -3.14 -B -E -c "import sys, encodings" >nul 2>&1
if errorlevel 1 goto try_default
py -3.14 -B -E -S "tests\check_form.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_default
py -3 -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_python
py -3 -B -E -S "tests\check_form.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:try_python
python -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto missing
python -B -E -S "tests\check_form.py"
if "%errorlevel%"=="2" goto inspect
if errorlevel 1 goto failed
goto done

:missing
echo PersianDeID Studio needs Python 3.10 or later. Install Python, then reopen PersianDeID.cmd.
pause
exit /b 1

:inspect
echo Review both summary and boundary_summary. Legacy equality checks the ENTIRE cell.
echo No documents were written.
pause
exit /b 2

:failed
echo Inspect the JSON above. For this check, drop up to three DOCX files on this command.
pause
exit /b 1

:done
echo.
echo Finished. No documents were written.
pause
exit /b 0
