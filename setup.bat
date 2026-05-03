@echo off
REM ===============================================
REM  LegalBot AR - Setup de primera vez
REM  Instala deps, valida .env, ingesta leyes a Supabase pgvector
REM ===============================================
setlocal enabledelayedexpansion

echo.
echo ================================================
echo   LegalBot AR - Setup
echo ================================================
echo.

REM --- 1. Verificar Python ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python no encontrado en PATH.
    echo         Instalalo desde https://www.python.org/downloads/  (3.12+)
    pause & exit /b 1
)
for /f "tokens=*" %%i in ('python --version') do echo [OK] %%i

REM --- 2. Verificar Node ---
where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js no encontrado en PATH.
    echo         Instalalo desde https://nodejs.org/  (20+)
    pause & exit /b 1
)
for /f "tokens=*" %%i in ('node --version') do echo [OK] node %%i

REM --- 3. .env raiz ---
if not exist ".env" (
    echo [WARN] No existe .env, copiando desde .env.example
    copy .env.example .env >nul
    echo.
    echo  ATENCION: editá .env y completá las claves antes de continuar:
    echo    - OPENAI_API_KEY
    echo    - SUPABASE_URL / SUPABASE_ANON_KEY / SUPABASE_SERVICE_ROLE_KEY
    echo    - DB_USER / DB_PASSWORD / DB_HOST
    echo    - TAVILY_API_KEY
    echo.
    pause
)

REM --- 4. .env del front ---
if not exist "front\.env.local" (
    echo [WARN] No existe front\.env.local, copiando desde front\.env.local.example
    copy front\.env.local.example front\.env.local >nul
)

REM --- 5. Crear venv si no existe ---
if not exist ".venv\Scripts\activate.bat" (
    echo [..] Creando entorno virtual .venv
    python -m venv .venv
    if errorlevel 1 ( echo [ERROR] No pude crear el venv & pause & exit /b 1 )
)

REM --- 6. Instalar deps Python ---
echo [..] Activando venv e instalando dependencias Python
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt
if errorlevel 1 ( echo [ERROR] Fallo pip install & pause & exit /b 1 )

REM --- 7. Instalar deps Node ---
echo.
echo [..] Instalando dependencias del frontend
pushd front
call npm install
if errorlevel 1 ( echo [ERROR] Fallo npm install & popd & pause & exit /b 1 )
popd

REM --- 8. PDFs ---
echo.
if not exist "data\leyes\Ley 24.240 — Defensa del Consumidor.pdf" (
    echo [WARN] Falta PDF: data\leyes\Ley 24.240 — Defensa del Consumidor.pdf
)
if not exist "data\leyes\Ley 26.993 — Sistema de Resolución de Conflictos en Relaciones de Consumo (COPREC).pdf" (
    echo [WARN] Falta PDF: data\leyes\Ley 26.993 ...
)
if not exist "data\leyes\Código Civil y Comercial — arts. 1092 a 1122.pdf" (
    echo [WARN] Falta PDF: data\leyes\Código Civil y Comercial — arts. 1092 a 1122.pdf
)

REM --- 9. Ingest ---
echo.
set /p INGEST="¿Correr ingesta de leyes a Supabase pgvector ahora? (s/N): "
if /i "%INGEST%"=="s" (
    python -m back.scripts.ingest --all
) else (
    echo [SKIP] Podés correr la ingesta luego con:  python -m back.scripts.ingest --all
)

echo.
echo ================================================
echo   Setup completo
echo ================================================
echo.
echo  Para levantar el proyecto:    dev.bat
echo  Para correr evals:            evals.bat
echo  Para re-ingestar leyes:       ingest.bat
echo.
endlocal
pause
