@echo off
cd /d "%~dp0"
where node.exe >nul 2>&1 || (echo Install Node.js LTS from nodejs.org first. & pause & exit /b 1)
call npm ci --no-audit --no-fund
if errorlevel 1 (echo Dependency setup failed. & pause & exit /b 1)
call npm run assets
if errorlevel 1 (echo Asset setup failed. & pause & exit /b 1)
call npm start
if errorlevel 1 pause
