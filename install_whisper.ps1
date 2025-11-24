# PowerShell installation script for OpenAI Whisper, sounddevice, and numpy on Windows
# This script handles installation with error checking

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Installing OpenAI Whisper, sounddevice, and numpy" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Python found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python first" -ForegroundColor Red
    exit 1
}

# Check if FFmpeg is available
Write-Host "Step 1: Checking FFmpeg installation..." -ForegroundColor Yellow
try {
    $ffmpegVersion = ffmpeg -version 2>&1 | Select-Object -First 1
    Write-Host "FFmpeg found - OK" -ForegroundColor Green
} catch {
    Write-Host "WARNING: FFmpeg not found in PATH" -ForegroundColor Yellow
    Write-Host "OpenAI Whisper requires FFmpeg to work properly" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Please install FFmpeg using one of these methods:" -ForegroundColor Yellow
    Write-Host "  1. winget install ffmpeg" -ForegroundColor Cyan
    Write-Host "  2. choco install ffmpeg" -ForegroundColor Cyan
    Write-Host "  3. Download from https://ffmpeg.org/download.html and add to PATH" -ForegroundColor Cyan
    Write-Host ""
    $continue = Read-Host "Continue anyway? (y/n)"
    if ($continue -ne "y" -and $continue -ne "Y") {
        exit 1
    }
}

# Upgrade pip
Write-Host ""
Write-Host "Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to upgrade pip, continuing anyway..." -ForegroundColor Yellow
}

# Install numpy
Write-Host ""
Write-Host "Step 2: Installing numpy..." -ForegroundColor Yellow
python -m pip install "numpy>=1.20.0"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install numpy" -ForegroundColor Red
    exit 1
}
Write-Host "numpy installed successfully" -ForegroundColor Green

# Install sounddevice
Write-Host ""
Write-Host "Step 3: Installing sounddevice..." -ForegroundColor Yellow
python -m pip install "sounddevice>=0.4.0"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install sounddevice" -ForegroundColor Red
    exit 1
}
Write-Host "sounddevice installed successfully" -ForegroundColor Green

# Install openai-whisper
Write-Host ""
Write-Host "Step 4: Installing openai-whisper..." -ForegroundColor Yellow
python -m pip install "openai-whisper>=20231117"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install openai-whisper" -ForegroundColor Red
    Write-Host ""
    Write-Host "Common issues:" -ForegroundColor Yellow
    Write-Host "  - FFmpeg not installed (required for Whisper)" -ForegroundColor Yellow
    Write-Host "  - Missing Microsoft C++ Build Tools" -ForegroundColor Yellow
    Write-Host "  - Network connectivity issues" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "See INSTALL_WHISPER.md for detailed troubleshooting" -ForegroundColor Yellow
    exit 1
}
Write-Host "openai-whisper installed successfully" -ForegroundColor Green

# Verify installation
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Installation completed!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Verifying installation..." -ForegroundColor Yellow

try {
    $numpyVersion = python -c "import numpy; print(numpy.__version__)" 2>&1
    Write-Host "NumPy: $numpyVersion" -ForegroundColor Green
} catch {
    Write-Host "WARNING: Could not verify NumPy" -ForegroundColor Yellow
}

try {
    $sdVersion = python -c "import sounddevice; print(sounddevice.__version__)" 2>&1
    Write-Host "Sounddevice: $sdVersion" -ForegroundColor Green
} catch {
    Write-Host "WARNING: Could not verify sounddevice" -ForegroundColor Yellow
}

try {
    $whisperVersion = python -c "import whisper; print(whisper.__version__)" 2>&1
    Write-Host "Whisper: $whisperVersion" -ForegroundColor Green
} catch {
    Write-Host "WARNING: Could not verify Whisper" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "All packages installed successfully!" -ForegroundColor Green
Write-Host ""

