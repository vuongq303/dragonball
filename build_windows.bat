@echo off
setlocal
where py >nul 2>&1
if not errorlevel 1 (
    py -3 "%~dp0platform\desktop\build.py" Windows %*
    exit /b
)
where python >nul 2>&1
if errorlevel 1 (
    >&2 echo Desktop build requires Python 3.10 or later.
    exit /b 1
)
python "%~dp0platform\desktop\build.py" Windows %*
exit /b
