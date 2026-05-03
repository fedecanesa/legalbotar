@echo off
REM ===============================================
REM  LegalBot AR - Levantar back y front en paralelo
REM  Abre dos ventanas de cmd, una por servicio.
REM ===============================================

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Falta .venv. Corré setup.bat primero.
    pause & exit /b 1
)

if not exist "front\node_modules" (
    echo [ERROR] Falta front\node_modules. Corré setup.bat primero.
    pause & exit /b 1
)

echo.
echo ================================================
echo   Levantando LegalBot AR
echo ================================================
echo.
echo   Backend  -> http://localhost:8000
echo   Frontend -> http://localhost:3000
echo.
echo   Cerrá las dos ventanas para detener.
echo.

start "LegalBot - Backend" cmd /k ".venv\Scripts\activate.bat && uvicorn back.app.main:app --reload --port 8000"
timeout /t 2 /nobreak >nul
start "LegalBot - Frontend" cmd /k "cd front && npm run dev"

echo.
echo  Listo. Abrí http://localhost:3000 en el navegador.
