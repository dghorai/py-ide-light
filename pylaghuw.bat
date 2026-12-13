@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "APP=%SCRIPT_DIR%app.py"

if not exist "%APP%" (
    exit /b 1
)

where pyw >nul 2>nul
if %errorlevel%==0 (
    if "%~1"=="" (
        start "" pyw "%APP%"
    ) else (
        start "" pyw "%APP%" "%~1"
    )
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    if "%~1"=="" (
        start "" pythonw "%APP%"
    ) else (
        start "" pythonw "%APP%" "%~1"
    )
    exit /b 0
)

exit /b 1