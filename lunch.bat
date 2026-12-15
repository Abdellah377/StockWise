@echo off
setlocal
cd /d "%~dp0"

echo StockWise
echo.

if not exist "backend\.venv\Scripts\python.exe" (
  echo The API environment was not found at backend\.venv
  echo.
  echo In the backend folder, run these once:
  echo   python -m venv .venv
  echo   .venv\Scripts\pip install -r requirements.txt
  echo   copy .env.example .env
  echo.
  pause
  exit /b 1
)

if not exist "backend\.env" (
  copy /Y "backend\.env.example" "backend\.env" >nul
)

if not exist "frontend\node_modules\" (
  echo Installing the interface. This only happens the first time.
  pushd "%~dp0frontend"
  call npm install
  if errorlevel 1 (
    echo npm install failed.
    pause
    exit /b 1
  )
  popd
)

call :port_open 8000
if errorlevel 1 (
  echo Starting the API...
  start "StockWise API" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) else (
  echo The API is already running.
)

call :port_open 3000
if errorlevel 1 (
  echo Starting the interface...
  start "StockWise App" /D "%~dp0frontend" cmd /k "npm run dev"
) else (
  echo The interface is already running.
)

echo Waiting until the app answers...
set /a tries=0

:wait_ready
set /a tries+=1
call :port_open 8000
if errorlevel 1 goto still_waiting
call :port_open 3000
if errorlevel 1 goto still_waiting
start "" "http://localhost:3000/"
echo.
echo StockWise is open in the browser.
echo Leave the StockWise API and StockWise App windows open while you use it.
echo Close those two windows when you want to stop the app.
ping -n 6 127.0.0.1 >nul
exit /b 0

:still_waiting
if %tries% geq 45 (
  echo.
  echo The app did not answer in time. Look at the StockWise API and StockWise App windows.
  start "" "http://localhost:3000/"
  pause
  exit /b 1
)
ping -n 2 127.0.0.1 >nul
goto wait_ready

:port_open
powershell -NoProfile -Command "try { $c = New-Object System.Net.Sockets.TcpClient; $c.Connect('127.0.0.1', %1); $c.Close(); exit 0 } catch { exit 1 }"
exit /b
