@echo off
chcp 65001 > nul
title Whisper transcription
cd /d "%~dp0"

if "%WHISPER_ROOT%"=="" (
  if exist "C:\Whisper\input" (
    set "WHISPER_ROOT=C:\Whisper"
  ) else (
    set "WHISPER_ROOT=%USERPROFILE%\Whisper"
  )
)

echo.
echo ==========================================
echo Whisper
echo root: %WHISPER_ROOT%
echo input: %WHISPER_ROOT%\input
echo output: %WHISPER_ROOT%\output
echo reference model: large-v3 cuda float16
echo profile model comes from config\active.json
echo ==========================================
echo.

if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" "%~dp0transcribe.py"
) else (
  python "%~dp0transcribe.py"
)

echo.
echo ==========================================
echo finished
echo output: %WHISPER_ROOT%\output
echo ==========================================
echo.
pause
