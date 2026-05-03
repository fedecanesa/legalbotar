@echo off
REM Re-ingesta de leyes a Supabase pgvector.
REM   ingest.bat              -> ingesta sin tocar lo existente
REM   ingest.bat reset        -> vacía la tabla y re-ingesta

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Falta .venv. Corré setup.bat primero.
    pause & exit /b 1
)

call .venv\Scripts\activate.bat

if /i "%1"=="reset" (
    python -m back.scripts.ingest --reset --all
) else (
    python -m back.scripts.ingest --all
)

pause
