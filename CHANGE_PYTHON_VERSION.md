# How to Change SCOPE Environment from Python 3.14 to 3.11

This guide will help you change your conda environment "SCOPE" from Python 3.14 to Python 3.11.

## Why Change to Python 3.11?

Python 3.14 is very new and some packages (like PyAudio, openai-whisper) may have compatibility issues. Python 3.11 is more stable and widely supported.

## Method 1: Recreate the Environment (Recommended)

This is the cleanest approach - create a new environment with Python 3.11 and reinstall all packages.

### Step 1: Export Current Package List
```cmd
conda activate SCOPE
conda list --export > scope_packages_backup.txt
pip freeze > scope_pip_packages_backup.txt
```

### Step 2: Deactivate and Remove Old Environment
```cmd
conda deactivate
conda env remove -n SCOPE
```

### Step 3: Create New Environment with Python 3.11
```cmd
conda create -n SCOPE python=3.11 -y
```

### Step 4: Activate New Environment
```cmd
conda activate SCOPE
```

### Step 5: Install Packages
```cmd
# Install from requirements.txt
pip install -r requirements.txt

# Or install manually
pip install google-generativeai>=0.8.0
pip install pyvisa>=1.15.0
pip install pyvisa-py>=0.8.0
pip install numpy>=1.20.0
pip install matplotlib>=3.5.0
pip install pandas>=1.3.0
pip install scipy>=1.7.0
pip install SpeechRecognition>=3.10.0
pip install sounddevice>=0.4.0
pip install openai-whisper>=20231117
```

### Step 6: Verify Installation
```cmd
python --version
# Should show: Python 3.11.x

python -c "import numpy; print('NumPy:', numpy.__version__)"
python -c "import pyvisa; print('PyVISA:', pyvisa.__version__)"
python -c "import sounddevice; print('Sounddevice:', sounddevice.__version__)"
```

## Method 2: Downgrade Python in Existing Environment

If you want to keep the same environment, you can try downgrading Python (less reliable).

### Step 1: Activate Environment
```cmd
conda activate SCOPE
```

### Step 2: Install Python 3.11
```cmd
conda install python=3.11 -y
```

### Step 3: Reinstall Packages
```cmd
pip install --force-reinstall -r requirements.txt
```

### Step 4: Verify
```cmd
python --version
# Should show: Python 3.11.x
```

**Note:** This method may cause issues with some packages. Method 1 is recommended.

## Method 3: Use Automated Script

I've created a script to automate this process. See `change_python_version.bat` or `change_python_version.ps1`.

## Troubleshooting

### Issue: "Environment not found"
**Solution:** Make sure you're using the correct environment name. List all environments:
```cmd
conda env list
```

### Issue: Packages fail to install
**Solution:** 
1. Make sure you're in the activated environment
2. Upgrade pip first: `python -m pip install --upgrade pip`
3. Install packages one by one to identify problematic ones

### Issue: "Conda command not found"
**Solution:** Make sure conda is installed and in your PATH. If using Anaconda/Miniconda, restart your terminal.

### Issue: Environment still shows Python 3.14
**Solution:** 
1. Deactivate: `conda deactivate`
2. Reactivate: `conda activate SCOPE`
3. Check: `python --version`

## After Changing Python Version

1. **Test your scripts:**
   ```cmd
   python main.py
   ```

2. **Reinstall any problematic packages:**
   - PyAudio should work better with Python 3.11
   - openai-whisper should install without issues

3. **Update your IDE:**
   - If using VS Code, select the Python interpreter: `Ctrl+Shift+P` → "Python: Select Interpreter" → Choose SCOPE environment
   - If using PyCharm, update the project interpreter in Settings

## Quick Reference Commands

```cmd
# Check current Python version
python --version

# List all conda environments
conda env list

# Activate SCOPE environment
conda activate SCOPE

# Check installed packages
conda list
pip list

# Deactivate environment
conda deactivate
```

