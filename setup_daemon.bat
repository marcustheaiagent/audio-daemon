@echo off
REM Windows Audio Daemon Setup Script

echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Creating daemon directories...
mkdir "%USERPROFILE%\.audio-daemon\chunks"
mkdir "%USERPROFILE%\.audio-daemon\logs"

echo.
echo Creating startup shortcut...
REM Create Windows Task Scheduler entry to run at startup
powershell -Command "^
$action = New-ScheduledTaskAction -Execute 'python' -Argument '%cd%\audio_daemon.py'; ^
$trigger = New-ScheduledTaskTrigger -AtLogon; ^
Register-ScheduledTask -TaskName 'AudioDaemon' -Action $action -Trigger $trigger -RunLevel Highest -Force
"

echo.
echo Setup complete! Audio Daemon will start on next login.
echo.
echo To start manually:
echo   python audio_daemon.py
echo.
echo To view logs:
echo   type "%USERPROFILE%\.audio-daemon\daemon.log"
echo.
pause
