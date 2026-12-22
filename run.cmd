@echo off
setlocal
if exist "%~dp0webapp.exe" (
  "%~dp0webapp.exe" %*
  exit /b
)
if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0main.py" %*
  exit /b
)
python "%~dp0main.py" %*

