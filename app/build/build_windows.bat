@echo off
REM Build Steering Design Studio on Windows (Python 3.10-3.13 64-bit on PATH).
REM Produces dist\SteeringDesignStudio\SteeringDesignStudio.exe
cd /d "%~dp0\.."
python -m venv .venv || goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller || goto :err
python -m pytest -q tests || goto :err
pyinstaller --noconfirm --distpath dist --workpath build\work build\SteeringDesignStudio.spec || goto :err
echo.
echo Build complete: dist\SteeringDesignStudio\SteeringDesignStudio.exe
goto :eof
:err
echo Build failed.
exit /b 1
