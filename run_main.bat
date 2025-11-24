@echo off
REM Batch script to run main.py in CMD terminal
REM This script activates the conda environment and runs the oscilloscope control program

echo ========================================
echo Keysight Oscilloscope Control
echo ========================================
echo.

REM Check if conda is available
where conda >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Conda is not found in PATH
    echo Please ensure Anaconda/Miniconda is installed and added to PATH
    pause
    exit /b 1
)

REM Activate the SCOPE conda environment
echo Activating conda environment: SCOPE
call conda activate SCOPE
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to activate conda environment 'SCOPE'
    echo Please ensure the environment exists: conda create -n SCOPE python=3.12
    pause
    exit /b 1
)

echo Environment activated successfully
echo.

REM Check if main.py exists
if not exist "main.py" (
    echo ERROR: main.py not found in current directory
    echo Current directory: %CD%
    pause
    exit /b 1
)

REM Check if required Python packages are installed
echo Checking Python environment...
python -c "import pyvisa; import numpy; import matplotlib" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo WARNING: Some required packages may be missing
    echo Installing requirements...
    pip install -r requirements.txt
    if %ERRORLEVEL% NEQ 0 (
        echo ERROR: Failed to install requirements
        pause
        exit /b 1
    )
)

echo.
echo Starting oscilloscope control program...
echo ========================================
echo.

REM Run main.py
python main.py

REM Check exit code
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ========================================
    echo Program exited with error code: %ERRORLEVEL%
    echo ========================================
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo ========================================
echo Program completed successfully
echo ========================================
pause

