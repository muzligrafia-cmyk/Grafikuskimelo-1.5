@echo off
title Building A Grafikuskimelo
cd /d "%~dp0"

echo.
echo   Building the app. This takes a few minutes.
echo.

set PY=
where py >nul 2>&1 && set PY=py
if "%PY%"=="" ( where python >nul 2>&1 && set PY=python )
if "%PY%"=="" (
  echo   Python is not installed, or Windows cannot find it.
  pause
  exit /b 1
)

%PY% -m pip install --upgrade pip
%PY% -m pip install -r requirements.txt pyinstaller
if errorlevel 1 ( echo. & echo   Could not install what the build needs. & pause & exit /b 1 )

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

%PY% -m PyInstaller app.spec --noconfirm
if errorlevel 1 ( echo. & echo   The build failed. & pause & exit /b 1 )

echo.
echo   Done. The app is in:  dist\Grafikuskimelo\
echo   Zip that whole folder to hand it out.
echo.
echo   Make a Desktop shortcut to Grafikuskimelo.exe inside it -
echo   do not move the .exe out of the folder on its own.
echo.
pause
