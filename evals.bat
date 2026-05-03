@echo off
REM Corre el eval suite y guarda el reporte en back\evals\report.md

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Falta .venv. Corré setup.bat primero.
    pause & exit /b 1
)

call .venv\Scripts\activate.bat
python -m back.evals.run --output back\evals\report.md --json-out back\evals\results.json

echo.
echo  Reporte: back\evals\report.md
pause
