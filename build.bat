@echo off
REM Builds ChequeCrop.exe on a Windows PC that has Python 3.12 installed.
python -m venv .venv
call .venv\Scripts\activate
pip install -r requirements.txt
pyinstaller --noconfirm ChequeCrop.spec
echo.
echo Done. Your app is in the "dist" folder: dist\ChequeCrop.exe
pause
