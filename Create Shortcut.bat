@echo off
cd /d "%~dp0"
echo Creating "Echem Plotter" shortcuts on the Desktop and in the Start menu...
python make_shortcut.py
pause
