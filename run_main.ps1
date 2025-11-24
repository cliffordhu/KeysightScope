# PowerShell script to run main.py in PowerShell terminal
# This script activates the conda environment and runs the oscilloscope control program

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Keysight Oscilloscope Control" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if conda is available
$condaPath = Get-Command conda -ErrorAction SilentlyContinue
if (-not $condaPath) {
    Write-Host "ERROR: Conda is not found in PATH" -ForegroundColor Red
    Write-Host "Please ensure Anaconda/Miniconda is installed and added to PATH" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Initialize conda for PowerShell (if not already done)
$condaInit = conda info --envs 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Conda may not be initialized for PowerShell" -ForegroundColor Yellow
    Write-Host "You may need to run: conda init powershell" -ForegroundColor Yellow
    Write-Host ""
}

# Activate the SCOPE conda environment
Write-Host "Activating conda environment: SCOPE" -ForegroundColor Green
try {
    # Try to activate using conda activate
    conda activate SCOPE
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to activate environment"
    }
} catch {
    Write-Host "ERROR: Failed to activate conda environment 'SCOPE'" -ForegroundColor Red
    Write-Host "Please ensure the environment exists:" -ForegroundColor Yellow
    Write-Host "  conda create -n SCOPE python=3.12" -ForegroundColor Yellow
    Write-Host "  conda activate SCOPE" -ForegroundColor Yellow
    Write-Host "  pip install -r requirements.txt" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Environment activated successfully" -ForegroundColor Green
Write-Host ""

# Check if main.py exists
if (-not (Test-Path "main.py")) {
    Write-Host "ERROR: main.py not found in current directory" -ForegroundColor Red
    Write-Host "Current directory: $PWD" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Check if required Python packages are installed
Write-Host "Checking Python environment..." -ForegroundColor Green
try {
    python -c "import pyvisa; import numpy; import matplotlib" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Missing packages"
    }
} catch {
    Write-Host "WARNING: Some required packages may be missing" -ForegroundColor Yellow
    Write-Host "Installing requirements..." -ForegroundColor Green
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Failed to install requirements" -ForegroundColor Red
        Read-Host "Press Enter to exit"
        exit 1
    }
}

Write-Host ""
Write-Host "Starting oscilloscope control program..." -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Run main.py
try {
    python main.py
    $exitCode = $LASTEXITCODE
} catch {
    Write-Host ""
    Write-Host "ERROR: Exception occurred while running main.py" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    $exitCode = 1
}

# Check exit code
if ($exitCode -ne 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "Program exited with error code: $exitCode" -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit $exitCode
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "Program completed successfully" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Read-Host "Press Enter to exit"

