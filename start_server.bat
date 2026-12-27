@echo off
cd /d "%~dp0"
title DCS VoiceControl
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" server.py
) else (
  py server.py
)
pause
