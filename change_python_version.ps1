# PowerShell script to change SCOPE conda environment from Python 3.14 to 3.11
# This script will recreate the environment with Python 3.11

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Changing SCOPE Environment to Python 3.11" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if conda is available
try {
    $condaVersion = conda --version 2>&1
    Write-Host "Conda found: $condaVersion" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Conda is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Anaconda or Miniconda first" -ForegroundColor Red
    exit 1
}

# Check if SCOPE environment exists
Write-Host "Step 1: Checking current environment..." -ForegroundColor Yellow
$envList = conda env list 2>&1
$scopeExists = $envList | Select-String "SCOPE"

if (-not $scopeExists) {
    Write-Host "SCOPE environment not found. Creating new one..." -ForegroundColor Yellow
    $createNew = $true
} else {
    Write-Host "SCOPE environment found." -ForegroundColor Green
    Write-Host ""
    Write-Host "WARNING: This will DELETE the current SCOPE environment and create a new one with Python 3.11" -ForegroundColor Yellow
    Write-Host "All packages will need to be reinstalled." -ForegroundColor Yellow
    Write-Host ""
    $confirm = Read-Host "Are you sure you want to continue? (yes/no)"
    if ($confirm -ne "yes" -and $confirm -ne "y") {
        Write-Host "Operation cancelled." -ForegroundColor Yellow
        exit 0
    }
    $createNew = $false
}

# Backup package list if environment exists
if (-not $createNew) {
    Write-Host ""
    Write-Host "Step 2: Exporting current package list (backup)..." -ForegroundColor Yellow
    try {
        # Try to activate and export
        conda activate SCOPE 2>&1 | Out-Null
        conda list --export > scope_packages_backup.txt 2>&1
        pip freeze > scope_pip_packages_backup.txt 2>&1
        Write-Host "Package list backed up to:" -ForegroundColor Green
        Write-Host "  - scope_packages_backup.txt" -ForegroundColor Cyan
        Write-Host "  - scope_pip_packages_backup.txt" -ForegroundColor Cyan
        conda deactivate 2>&1 | Out-Null
    } catch {
        Write-Host "WARNING: Could not backup package list" -ForegroundColor Yellow
    }
}

# Remove old environment
if (-not $createNew) {
    Write-Host ""
    Write-Host "Step 3: Removing old SCOPE environment..." -ForegroundColor Yellow
    conda env remove -n SCOPE -y
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Failed to remove SCOPE environment" -ForegroundColor Red
        Write-Host "You may need to manually remove it or close any programs using it" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "Old environment removed." -ForegroundColor Green
}

# Create new environment
Write-Host ""
Write-Host "Step 4: Creating new SCOPE environment with Python 3.11..." -ForegroundColor Yellow
conda create -n SCOPE python=3.11 -y
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to create new environment" -ForegroundColor Red
    exit 1
}
Write-Host "New environment created." -ForegroundColor Green

# Activate new environment
Write-Host ""
Write-Host "Step 5: Activating new environment..." -ForegroundColor Yellow
conda activate SCOPE
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to activate new environment" -ForegroundColor Red
    Write-Host "Try running: conda activate SCOPE" -ForegroundColor Yellow
    exit 1
}

# Upgrade pip
Write-Host ""
Write-Host "Step 6: Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNING: Failed to upgrade pip" -ForegroundColor Yellow
}

# Install packages
Write-Host ""
Write-Host "Step 7: Installing packages from requirements.txt..." -ForegroundColor Yellow
if (Test-Path "requirements.txt") {
    pip install -r requirements.txt
    if ($LASTEXITCODE -eq 0) {
        Write-Host "All packages installed successfully" -ForegroundColor Green
    } else {
        Write-Host "WARNING: Some packages failed to install" -ForegroundColor Yellow
        Write-Host "You may need to install them manually" -ForegroundColor Yellow
    }
} else {
    Write-Host "WARNING: requirements.txt not found" -ForegroundColor Yellow
    Write-Host "Please install packages manually" -ForegroundColor Yellow
}

# Verify installation
Write-Host ""
Write-Host "Step 8: Verifying installation..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
Write-Host "Python version: $pythonVersion" -ForegroundColor Cyan

Write-Host ""
Write-Host "Testing key packages..." -ForegroundColor Yellow
try {
    $numpyVersion = python -c "import numpy; print(numpy.__version__)" 2>&1
    Write-Host "NumPy: $numpyVersion" -ForegroundColor Green
} catch {
    Write-Host "NumPy: Not installed or error" -ForegroundColor Yellow
}

try {
    $pyvisaVersion = python -c "import pyvisa; print(pyvisa.__version__)" 2>&1
    Write-Host "PyVISA: $pyvisaVersion" -ForegroundColor Green
} catch {
    Write-Host "PyVISA: Not installed or error" -ForegroundColor Yellow
}

try {
    $sdVersion = python -c "import sounddevice; print(sounddevice.__version__)" 2>&1
    Write-Host "Sounddevice: $sdVersion" -ForegroundColor Green
} catch {
    Write-Host "Sounddevice: Not installed or error" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Environment change completed!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Current Python version:" -ForegroundColor Yellow
python --version
Write-Host ""
Write-Host "To activate the environment in the future, use:" -ForegroundColor Cyan
Write-Host "  conda activate SCOPE" -ForegroundColor White
Write-Host ""

