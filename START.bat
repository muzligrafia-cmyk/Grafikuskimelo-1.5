@echo off
title Sticker Sheet Builder
cd /d "%~dp0"

echo.
echo   Starting Sticker Sheet Builder...
echo.

rem -- Find Python. The 'py' launcher comes with the python.org installer.
set PY=
where py >nul 2>&1 && set PY=py
if "%PY%"=="" ( where python >nul 2>&1 && set PY=python )

if "%PY%"=="" (
  echo   Python is not installed, or Windows cannot find it.
  echo.
  echo   Install it from https://www.python.org/downloads/
  echo   IMPORTANT: on the first screen of the installer, tick
  echo   "Add python.exe to PATH" before clicking Install.
  echo.
  pause
  exit /b 1
)

rem -- Install the libraries the first time only.
if not exist ".installed" (
  echo   First run - installing the bits it needs. This takes a minute.
  echo.
  %PY% -m pip install --upgrade pip
  %PY% -m pip install -r requirements.txt
  if errorlevel 1 (
    echo.
    echo   Something went wrong installing. Run CHECK SETUP.bat for details.
    echo.
    pause
    exit /b 1
  )
  echo done > .installed
  echo.
)

%PY% app.py
if errorlevel 1 (
  echo.
  echo   The app closed with an error. Run CHECK SETUP.bat to find out why.
  echo.
  pause
)
