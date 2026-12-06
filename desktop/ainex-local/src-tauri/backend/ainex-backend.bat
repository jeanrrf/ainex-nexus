@echo off
setlocal

REM AINEX LOCAL Backend Sidecar — Windows
REM Executa o bot.py em modo servidor (FastAPI) como sidecar do Tauri.

set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%..\..\..\.."
set "BOT_PY=%PROJECT_ROOT%\core\ainex-core\src\ainex_core\bot.py"

if not exist "%BOT_PY%" (
    echo ERRO: bot.py não encontrado em "%BOT_PY%" >&2
    exit /b 1
)

python "%BOT_PY%" --server
