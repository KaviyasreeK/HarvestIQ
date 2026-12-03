@echo off
echo ============================================
echo  AgriMarket AI - Starting Server
echo ============================================
echo  Open http://localhost:8000 in your browser
echo  Press Ctrl+C to stop
echo ============================================
cd /d "%~dp0backend"
uvicorn main:app --reload --host 0.0.0.0 --port 8000
