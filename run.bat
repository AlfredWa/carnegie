@echo off

echo =========================================
echo    Carnegie Scraper Auto-Launcher
echo =========================================
echo.

rem 1. Check and create virtual environment
if not exist ".venv\Scripts\activate.bat" (
    echo [INFO] No virtual environment found. Creating .venv...
    python -m venv .venv
    echo [INFO] Virtual environment created successfully!
)

rem 2. Activate virtual environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

rem 3. Install or update dependencies
echo [INFO] Checking and installing dependencies from requirements.txt...
pip install -r requirements.txt -q
echo [INFO] Dependencies are ready!
echo.
echo =========================================
echo.

rem 4. Run the scraper script
python carnegie.py

echo.
echo =========================================
echo.
echo [INFO] All tasks completed!
pause