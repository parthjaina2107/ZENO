@echo off
setlocal
cd /d "%~dp0\.."

set "TASK_NAME=ZENO_Assistant"
set "LAUNCH_CMD=\"%~dp0..\start_zeno.bat\" --background"

echo Registering Windows Task Scheduler entry for %TASK_NAME%...
schtasks /Create /TN "%TASK_NAME%" /TR "%LAUNCH_CMD%" /SC ONLOGON /RL LIMITED /F

if %ERRORLEVEL% equ 0 (
    echo [SUCCESS] %TASK_NAME% successfully registered to start at login without a terminal.
) else (
    echo [ERROR] Windows could not register the login task for the current user.
    exit /b 1
)
