@echo off
setlocal
"%~dp0brain\python\python.exe" -I -B -m freefall.cli speech-model install whisper:small
exit /b %ERRORLEVEL%
