@echo off
setlocal
where py >nul 2>&1
if not errorlevel 1 (
    py -3 "%~dp0platform\android\build.py" %*
    exit /b
)
python "%~dp0platform\android\build.py" %*
exit /b
