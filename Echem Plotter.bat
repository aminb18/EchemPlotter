@echo off
cd /d "%~dp0"
python echem_app.py
if errorlevel 1 pause
