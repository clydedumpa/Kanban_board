@echo off
setlocal

set CONTAINER_NAME=kanban-studio-app

docker --version >nul 2>nul
if errorlevel 1 (
  echo Docker is required but was not found on PATH.
  exit /b 1
)

for /f "delims=" %%i in ('docker ps -a --format "{{.Names}}" ^| findstr /r /c:"^%CONTAINER_NAME%$"') do (
  docker rm -f "%CONTAINER_NAME%" >nul
  echo Stopped %CONTAINER_NAME%.
  exit /b 0
)

echo No %CONTAINER_NAME% container is running.
