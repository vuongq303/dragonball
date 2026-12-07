@echo off
setlocal
where py >nul 2>&1
if not errorlevel 1 (
    py -3 "%~dp0platform\desktop\build.py" Windows %*
    exit /b
)
python "%~dp0platform\desktop\build.py" Windows %*
exit /b
