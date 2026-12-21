@echo off
setlocal
set "FREEFALL_STT=whisper:small"
call "%~dp0freefall.cmd" %*
exit /b %ERRORLEVEL%
