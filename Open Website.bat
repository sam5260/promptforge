@echo off
setlocal
set "NoDefaultCurrentDirectoryInExePath=1"
title PromptForge
cd /d "%~dp0"

rem Resolve a real Python 3 without trusting the current directory.
set "PY="
set "PYARG="

for %%V in (314 313 312 311) do (
    if not defined PY if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" set "PY=%LocalAppData%\Programs\Python\Python%%V\python.exe"
)

if not defined PY (
    for /f "delims=" %%P in ('where.exe python 2^>nul') do (
        if not defined PY (
            "%%P" -c "import sys" >nul 2>&1 && set "PY=%%P"
        )
    )
)

if not defined PY (
    for /f "delims=" %%P in ('where.exe py 2^>nul') do (
        if not defined PY (
            set "PY=%%P"
            set "PYARG=-3"
        )
    )
)

if not defined PY (
    echo [!] Python 3 not found.
    echo     Install it from https://www.python.org/downloads/
    echo     and tick "Add python.exe to PATH", then run this file again.
    pause
    exit /b 1
)

"%PY%" %PYARG% "%~dp0website.py"
pause
