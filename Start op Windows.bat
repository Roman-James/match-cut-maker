@echo off
cd /d "%~dp0"
where uv >nul 2>nul || (echo Installeer eerst uv: https://docs.astral.sh/uv/ & pause & exit /b 1)
uv run --no-dev python tools\haal_model.py || (pause & exit /b 1)
start "" uv run --no-dev pythonw start.py %1
