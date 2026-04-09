@echo off
setlocal

set ROOT_DIR=%~dp0..
set IMAGE_NAME=kanban-studio
set CONTAINER_NAME=kanban-studio-app
set PORT=8000
set ENV_FILE=%ROOT_DIR%\.env

docker --version >nul 2>nul
if errorlevel 1 (
  echo Docker is required but was not found on PATH.
  exit /b 1
)

for /f "delims=" %%i in ('docker ps -a --format "{{.Names}}" ^| findstr /r /c:"^%CONTAINER_NAME%$"') do (
  docker rm -f "%CONTAINER_NAME%" >nul
  goto build
)

:build
docker build -t "%IMAGE_NAME%" "%ROOT_DIR%"
if errorlevel 1 exit /b 1

if exist "%ENV_FILE%" (
  docker run -d --name "%CONTAINER_NAME%" -p %PORT%:8000 --env-file "%ENV_FILE%" "%IMAGE_NAME%" >nul
) else (
  docker run -d --name "%CONTAINER_NAME%" -p %PORT%:8000 "%IMAGE_NAME%" >nul
)
if errorlevel 1 exit /b 1

echo Kanban Studio is starting on http://127.0.0.1:%PORT%
