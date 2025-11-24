# Running main.py - Quick Start Guide

Two scripts are provided to easily run `main.py` from the command line:

## Files Created

1. **`run_main.bat`** - For CMD (Command Prompt)
2. **`run_main.ps1`** - For PowerShell

## Usage

### Option 1: Double-Click (Easiest)
- **CMD**: Double-click `run_main.bat`
- **PowerShell**: Right-click `run_main.ps1` → "Run with PowerShell"

### Option 2: From Terminal

#### CMD (Command Prompt):
```cmd
run_main.bat
```

#### PowerShell:
```powershell
.\run_main.ps1
```

**Note:** If you get an execution policy error in PowerShell, run:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

## What the Scripts Do

Both scripts:
1. ✅ Check if conda is installed
2. ✅ Activate the `SCOPE` conda environment
3. ✅ Verify `main.py` exists
4. ✅ Check/install required Python packages
5. ✅ Run `main.py`
6. ✅ Handle errors gracefully
7. ✅ Pause at the end to show results

## Prerequisites

Before running, ensure:
- ✅ Conda/Anaconda/Miniconda is installed
- ✅ The `SCOPE` environment exists:
  ```bash
  conda create -n SCOPE python=3.12
  conda activate SCOPE
  pip install -r requirements.txt
  ```

## Troubleshooting

### "Conda is not found"
- Add conda to your PATH, or
- Use Anaconda Prompt instead

### "Failed to activate conda environment 'SCOPE'"
- Create the environment:
  ```bash
  conda create -n SCOPE python=3.12
  conda activate SCOPE
  pip install -r requirements.txt
  ```

### PowerShell Execution Policy Error
- Run PowerShell as Administrator, then:
  ```powershell
  Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
  ```

### "main.py not found"
- Make sure you're in the correct directory
- The scripts should be in the same folder as `main.py`

## Manual Run (Alternative)

If the scripts don't work, you can run manually:

```bash
conda activate SCOPE
python main.py
```

