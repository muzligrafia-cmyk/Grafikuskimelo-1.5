@echo off
title Sticker Sheet Builder - setup check
cd /d "%~dp0"
set PY=
where py >nul 2>&1 && set PY=py
if "%PY%"=="" ( where python >nul 2>&1 && set PY=python )
if "%PY%"=="" (
  echo.
  echo   Python is not installed, or Windows cannot find it.
  echo   Install it from https://www.python.org/downloads/ and tick
  echo   "Add python.exe to PATH" on the first screen.
  echo.
  pause
  exit /b 1
)
%PY% check_setup.py
pause
