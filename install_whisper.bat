@echo off
REM Installation script for OpenAI Whisper, sounddevice, and numpy on Windows
REM This script handles installation with error checking

echo ========================================
echo Installing OpenAI Whisper, sounddevice, and numpy
echo ========================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python first
    pause
    exit /b 1
)

echo Step 1: Checking FFmpeg installation...
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo WARNING: FFmpeg not found in PATH
    echo OpenAI Whisper requires FFmpeg to work properly
    echo.
    echo Please install FFmpeg using one of these methods:
    echo   1. winget install ffmpeg
    echo   2. choco install ffmpeg
    echo   3. Download from https://ffmpeg.org/download.html and add to PATH
    echo.
    echo Press any key to continue anyway, or Ctrl+C to cancel...
    pause >nul
) else (
    echo FFmpeg found - OK
)

echo.
echo Step 2: Installing numpy...
python -m pip install --upgrade pip
python -m pip install numpy>=1.20.0
if errorlevel 1 (
    echo ERROR: Failed to install numpy
    pause
    exit /b 1
)
echo numpy installed successfully

echo.
echo Step 3: Installing sounddevice...
python -m pip install sounddevice>=0.4.0
if errorlevel 1 (
    echo ERROR: Failed to install sounddevice
    pause
    exit /b 1
)
echo sounddevice installed successfully

echo.
echo Step 4: Installing openai-whisper...
python -m pip install openai-whisper>=20231117
if errorlevel 1 (
    echo ERROR: Failed to install openai-whisper
    echo.
    echo Common issues:
    echo   - FFmpeg not installed (required for Whisper)
    echo   - Missing Microsoft C++ Build Tools
    echo   - Network connectivity issues
    echo.
    echo See INSTALL_WHISPER.md for detailed troubleshooting
    pause
    exit /b 1
)
echo openai-whisper installed successfully

echo.
echo ========================================
echo Installation completed!
echo ========================================
echo.
echo Verifying installation...
python -c "import numpy; print('NumPy:', numpy.__version__)"
python -c "import sounddevice; print('Sounddevice:', sounddevice.__version__)"
python -c "import whisper; print('Whisper:', whisper.__version__)"

echo.
echo All packages installed successfully!
echo.
pause

