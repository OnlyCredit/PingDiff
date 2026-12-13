@echo off
cd /d "%~dp0"
if exist "dist\PingDiff.exe" (
 start "" "dist\PingDiff.exe"
) else (
 python PingDiff.pyw
)
