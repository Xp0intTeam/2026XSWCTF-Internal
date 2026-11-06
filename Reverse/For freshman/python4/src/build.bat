@echo off
rem ============================================================
rem python4 build script (organizer only)
rem env: Python 3.12 + PyInstaller 6.x
rem usage: cd src && build.bat
rem ============================================================
pip install pyinstaller
pyinstaller --onefile --clean --name python4 python4.py
copy /Y dist\python4.exe ..\player\python4.exe
echo done: player\python4.exe updated
