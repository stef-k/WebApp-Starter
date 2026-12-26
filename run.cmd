@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
if exist "%~dp0webapp.exe" goto packaged
if exist "%~dp0.venv\Scripts\python.exe" goto virtualenv

python "%~dp0main.py" %*
exit /b %ERRORLEVEL%

:virtualenv
"%~dp0.venv\Scripts\python.exe" "%~dp0main.py" %*
exit /b %ERRORLEVEL%

:packaged
"%~dp0webapp.exe" %*
exit /b %ERRORLEVEL%
