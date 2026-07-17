@echo off
setlocal

set "ROOT_DIR=%~dp0"
set "FRONTEND_DIR=%ROOT_DIR%frontend"

echo ============================================================
echo   Triple-A Frontend Startup
echo ============================================================

pushd "%FRONTEND_DIR%"

if not exist "node_modules" (
    echo Installing frontend dependencies...
    npm install
)

if not exist ".env" (
    copy ".env.example" ".env" > nul
    echo Created frontend\.env from frontend\.env.example
)

echo.
echo Starting Triple-A Frontend...
echo   URL: http://localhost:3001
echo.

npm run dev -- --host 127.0.0.1 --port 3001

popd
endlocal
