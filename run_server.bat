@echo off
title PaperTracker - Server
color 0A
echo ==========================================
echo     PAPERTRACKER - DO AN CUOI KY
echo     Vu Duc Anh - MSSV: 24880204
echo ==========================================
echo.
echo Dang khoi dong server...
echo.

cd /d "%~dp0"

call venv\Scripts\activate

cd backend

echo ==========================================
echo  Server dang chay: http://localhost:8000
echo  Nhan Ctrl+C de dung server
echo ==========================================
echo.

start "" "http://localhost:8000"

uvicorn main:app --reload --port 8000

pause
