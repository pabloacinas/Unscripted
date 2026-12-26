@echo off
chcp 65001 >nul
title Unscripted — Laboratorio de Supervivencia e IA
cd /d "%~dp0"

set "PY_CMD="
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -c "import fastapi, uvicorn, numpy" >nul 2>nul
    if %errorlevel%==0 set "PY_CMD=py -3"
)
if "%PY_CMD%"=="" (
    where python >nul 2>nul
    if %errorlevel%==0 (
        python -c "import fastapi, uvicorn, numpy" >nul 2>nul
        if %errorlevel%==0 set "PY_CMD=python"
    )
)

if "%PY_CMD%"=="" (
    echo.
    echo [Unscripted] No se encontro Python 3.11+ con FastAPI, Uvicorn y NumPy instalados.
    echo Verifica tu instalacion de Python e intenta de nuevo.
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   UNSCRIPTED — Laboratorio Interactivo de Supervivencia
echo   Iniciando servidor local en 127.0.0.1 (sin conexion externa)
echo   Cierra esta ventana para detener la aplicacion de forma segura.
echo ============================================================
echo.

%PY_CMD% serve.py --port 0 --open
if errorlevel 1 (
    echo.
    echo [Unscripted] El servidor termino con un error. Revisa el mensaje anterior.
    pause
)
