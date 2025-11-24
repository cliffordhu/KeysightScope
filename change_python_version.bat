@echo off
REM Script to change SCOPE conda environment from Python 3.14 to 3.11
REM This script will recreate the environment with Python 3.11

echo ========================================
echo Changing SCOPE Environment to Python 3.11
echo ========================================
echo.

REM Check if conda is available
conda --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Conda is not installed or not in PATH
    echo Please install Anaconda or Miniconda first
    pause
    exit /b 1
)

echo Step 1: Checking current environment...
conda env list | findstr SCOPE >nul 2>&1
if errorlevel 1 (
    echo WARNING: SCOPE environment not found
    echo Creating new SCOPE environment with Python 3.11...
    goto :create_new
)

echo SCOPE environment found.
echo.
echo WARNING: This will DELETE the current SCOPE environment and create a new one with Python 3.11
echo All packages will need to be reinstalled.
echo.
set /p confirm="Are you sure you want to continue? (yes/no): "
if /i not "%confirm%"=="yes" (
    echo Operation cancelled.
    pause
    exit /b 0
)

echo.
echo Step 2: Exporting current package list (backup)...
if exist scope_packages_backup.txt del scope_packages_backup.txt
if exist scope_pip_packages_backup.txt del scope_pip_packages_backup.txt

call conda activate SCOPE 2>nul
if errorlevel 1 (
    echo WARNING: Could not activate SCOPE environment
    echo Continuing with environment removal...
) else (
    conda list --export > scope_packages_backup.txt 2>nul
    pip freeze > scope_pip_packages_backup.txt 2>nul
    echo Package list backed up to:
    echo   - scope_packages_backup.txt
    echo   - scope_pip_packages_backup.txt
    call conda deactivate
)

echo.
echo Step 3: Removing old SCOPE environment...
conda env remove -n SCOPE -y
if errorlevel 1 (
    echo ERROR: Failed to remove SCOPE environment
    echo You may need to manually remove it or close any programs using it
    pause
    exit /b 1
)
echo Old environment removed.

:create_new
echo.
echo Step 4: Creating new SCOPE environment with Python 3.11...
conda create -n SCOPE python=3.11 -y
if errorlevel 1 (
    echo ERROR: Failed to create new environment
    pause
    exit /b 1
)
echo New environment created.

echo.
echo Step 5: Activating new environment...
call conda activate SCOPE
if errorlevel 1 (
    echo ERROR: Failed to activate new environment
    pause
    exit /b 1
)

echo.
echo Step 6: Upgrading pip...
python -m pip install --upgrade pip --quiet

echo.
echo Step 7: Installing packages from requirements.txt...
if exist requirements.txt (
    pip install -r requirements.txt
    if errorlevel 1 (
        echo WARNING: Some packages failed to install
        echo You may need to install them manually
    ) else (
        echo All packages installed successfully
    )
) else (
    echo WARNING: requirements.txt not found
    echo Please install packages manually
)

echo.
echo Step 8: Verifying installation...
python --version
if errorlevel 1 (
    echo ERROR: Python verification failed
) else (
    echo.
    echo Testing key packages...
    python -c "import numpy; print('NumPy:', numpy.__version__)" 2>nul
    python -c "import pyvisa; print('PyVISA:', pyvisa.__version__)" 2>nul
    python -c "import sounddevice; print('Sounddevice:', sounddevice.__version__)" 2>nul
)

echo.
echo ========================================
echo Environment change completed!
echo ========================================
echo.
echo Current Python version:
python --version
echo.
echo To activate the environment in the future, use:
echo   conda activate SCOPE
echo.
pause

