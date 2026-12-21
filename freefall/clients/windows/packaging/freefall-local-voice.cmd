@echo off
setlocal
rem Voice uses the normal user-initiated dry run; never inject computer input.
"%~dp0brain\python\python.exe" -I -B -m freefall.cli run --voice --stt whisper:small --dry-run
exit /b %ERRORLEVEL%
