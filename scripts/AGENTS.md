# Scripts Guide

This directory contains cross-platform Docker helper scripts for the Kanban Studio MVP.

## Current Scripts

- `start-mac.sh`
- `stop-mac.sh`
- `start-linux.sh`
- `stop-linux.sh`
- `start-windows.bat`
- `stop-windows.bat`
- `run-e2e-server.sh`

## Current Behavior

- Build the project Docker image from the repository root
- Run the backend scaffold container on port `8000`
- Stop and remove the known container when requested
- Run the integrated Docker app in the foreground for Playwright e2e tests

## Notes

- The scripts currently target the Part 2 FastAPI scaffold.
- Later phases may expand the Docker build to include the frontend bundle and additional services.
