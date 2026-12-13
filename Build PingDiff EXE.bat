@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt || exit /b 1
python -m unittest discover -s tests || exit /b 1
python PingDiff.pyw --smoke || exit /b 1
python -m PyInstaller --noconfirm --onefile --windowed --uac-admin --icon assets/icon.ico --add-data "assets/icon.ico;assets" --add-data "data;data" --name PingDiff PingDiff.pyw || exit /b 1
start "" /wait "dist\PingDiff.exe" --smoke
exit /b %errorlevel%
