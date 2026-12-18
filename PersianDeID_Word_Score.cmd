@echo off
setlocal
cd /d "%~dp0"
set "PERSIANDEID_WORD_LABELS=%~1"
set "PYEXE="
if exist "%~dp0.venv-ner\Scripts\python.exe" set "PYEXE=%~dp0.venv-ner\Scripts\python.exe"
if not defined PYEXE goto try_launcher
"%PYEXE%" -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_launcher
"%PYEXE%" -B -E "tests\word_console.py"
if errorlevel 1 goto failed
goto done

:try_launcher
py -3.14 -B -E -c "import sys, encodings" >nul 2>&1
if errorlevel 1 goto try_default
py -3.14 -B -E "tests\word_console.py"
if errorlevel 1 goto failed
goto done

:try_default
py -3 -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto try_python
py -3 -B -E "tests\word_console.py"
if errorlevel 1 goto failed
goto done

:try_python
python -B -E -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto missing
python -B -E "tests\word_console.py"
if errorlevel 1 goto failed
goto done

:missing
echo PersianDeID Studio needs Python 3.10 or later. Install Python, then reopen PersianDeID.cmd.
pause
exit /b 1

:failed
echo Cannot score texts. Check UTF-8 labels and the extracted program folder.
pause
exit /b 1

:done
echo.
echo Finished. No documents were written.
pause
exit /b 0
