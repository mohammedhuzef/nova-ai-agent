@echo off
cd /d "%~dp0"
echo Starting Nova Autonomous Broadcast Pipeline...
python -m streamlit run app.py
if errorlevel 1 pause
