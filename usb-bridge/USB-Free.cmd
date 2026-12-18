@echo off
setlocal
if not exist "%~dp0windows\bin\USB-Free.exe" (
    echo Building USB Free...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\build.ps1"
    if errorlevel 1 (
        echo Build failed. Review the output above.
        pause
        exit /b 1
    )
)
start "" "%~dp0windows\bin\USB-Free.exe"
