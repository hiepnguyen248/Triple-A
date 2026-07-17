@echo off
setlocal

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "VENV_DIR=%ROOT_DIR%venv"

echo ============================================================
echo   Triple-A Backend Startup
echo ============================================================

if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv "%VENV_DIR%"
)

call "%VENV_DIR%\Scripts\activate.bat"

echo Installing backend dependencies...
python -m pip install -r "%BACKEND_DIR%\requirements.txt" -q

if not exist "%BACKEND_DIR%\.env" (
    copy "%BACKEND_DIR%\.env.example" "%BACKEND_DIR%\.env" > nul
    echo Created backend\.env from backend\.env.example
)

echo Checking Ollama...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Ollama is not running. Start it with: ollama serve
)

echo.
echo Starting Triple-A Backend...
echo   API:  http://localhost:8000
echo   Docs: http://localhost:8000/docs
echo.

pushd "%BACKEND_DIR%"
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
popd

endlocal
