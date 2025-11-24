# How to Check and Run Jupyter Notebooks from Terminal

This guide shows various ways to work with `.ipynb` files from the command line.

## 1. Check Notebook Syntax/Validity

### Validate notebook structure:
```bash
jupyter nbconvert --to notebook --stdout HiPass_Filter_Verification.ipynb > /dev/null
```

### Check if notebook is valid JSON:
**Windows PowerShell:**
```powershell
python -m json.tool HiPass_Filter_Verification.ipynb | Out-Null; if ($?) { Write-Host "Valid JSON" } else { Write-Host "Invalid JSON" }
```

**Linux/Mac:**
```bash
python -m json.tool HiPass_Filter_Verification.ipynb > /dev/null && echo "Valid JSON" || echo "Invalid JSON"
```

## 2. Execute Notebook Non-Interactively

### Execute and save output to new notebook:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --output HiPass_Filter_Verification_executed.ipynb --ExecutePreprocessor.timeout=600
```

### Execute and convert to HTML (includes output):
```bash
jupyter nbconvert --to html --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.timeout=600
```

### Execute and convert to PDF:
```bash
jupyter nbconvert --to pdf --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.timeout=600
```

### Execute and allow errors to continue:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.allow_errors=True
```

## 3. Convert Notebook to Other Formats

### Convert to Python script:
```bash
jupyter nbconvert --to script HiPass_Filter_Verification.ipynb
```

### Convert to HTML (no execution):
```bash
jupyter nbconvert --to html HiPass_Filter_Verification.ipynb
```

### Convert to Markdown:
```bash
jupyter nbconvert --to markdown HiPass_Filter_Verification.ipynb
```

### Convert to PDF (requires LaTeX):
```bash
jupyter nbconvert --to pdf HiPass_Filter_Verification.ipynb
```

## 4. Open Notebook in Jupyter

### Open in Jupyter Notebook:
```bash
jupyter notebook HiPass_Filter_Verification.ipynb
```

### Open in JupyterLab:
```bash
jupyter lab HiPass_Filter_Verification.ipynb
```

### Start Jupyter server and open in browser:
```bash
jupyter notebook
# Then navigate to http://localhost:8888 in your browser
```

## 5. Clear Notebook Output

### Clear all outputs:
```bash
jupyter nbconvert --ClearOutputPreprocessor.enabled=True --inplace HiPass_Filter_Verification.ipynb
```

### Clear metadata:
```bash
jupyter nbconvert --ClearMetadataPreprocessor.enabled=True --inplace HiPass_Filter_Verification.ipynb
```

## 6. Useful Options

### Set execution timeout (in seconds):
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.timeout=300
```

### Execute in specific kernel:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.kernel_name=python3
```

### Execute and show stdout/stderr:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.log_output=True
```

## 7. Quick Check Commands

### List all notebooks in current directory:
```bash
ls *.ipynb
```

### Check notebook metadata:
**Windows PowerShell/Linux/Mac:**
```bash
python -c "import json; nb=json.load(open('HiPass_Filter_Verification.ipynb')); print('Cells:', len(nb['cells'])); print('Kernel:', nb.get('metadata', {}).get('kernelspec', {}).get('name', 'unknown'))"
```

### Count cells in notebook:
**Windows PowerShell/Linux/Mac:**
```bash
python -c "import json; nb=json.load(open('HiPass_Filter_Verification.ipynb')); print('Total cells:', len(nb['cells'])); print('Code cells:', sum(1 for c in nb['cells'] if c['cell_type']=='code')); print('Markdown cells:', sum(1 for c in nb['cells'] if c['cell_type']=='markdown'))"
```

## 8. For Your Specific Notebook

Since your notebook requires hardware connection, you may want to:

### Test without hardware (dry run):
Create a test version that skips hardware connection:
```bash
# Create a test script
jupyter nbconvert --to script HiPass_Filter_Verification.ipynb --output test_notebook
# Then modify the script to skip hardware-dependent cells
```

### Execute with error handling:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb \
  --ExecutePreprocessor.timeout=600 \
  --ExecutePreprocessor.allow_errors=True \
  --output HiPass_Filter_Verification_executed.ipynb
```

## Common Issues and Solutions

### Issue: `pyvisa_py` not found
**Solution:** Install pyvisa-py in your environment:
```bash
pip install pyvisa-py
```

### Issue: Kernel not found
**Solution:** List available kernels and install if needed:
```bash
jupyter kernelspec list
# Install kernel if needed:
python -m ipykernel install --user --name=python3
```

### Issue: Timeout errors
**Solution:** Increase timeout:
```bash
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.timeout=1200
```

## Example: Complete Workflow

**Windows PowerShell:**
```powershell
# 1. Check notebook is valid
python -m json.tool HiPass_Filter_Verification.ipynb | Out-Null
if ($?) { Write-Host "✓ Valid notebook" }

# 2. Count cells
python -c "import json; nb=json.load(open('HiPass_Filter_Verification.ipynb')); print('Total cells:', len(nb['cells']))"

# 3. Convert to script for inspection
jupyter nbconvert --to script HiPass_Filter_Verification.ipynb

# 4. Execute notebook (if hardware is available)
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb --ExecutePreprocessor.timeout=600 --output HiPass_Filter_Verification_executed.ipynb

# 5. Generate HTML report
jupyter nbconvert --to html HiPass_Filter_Verification_executed.ipynb
```

**Linux/Mac:**
```bash
# 1. Check notebook is valid
python -m json.tool HiPass_Filter_Verification.ipynb > /dev/null && echo "✓ Valid notebook"

# 2. Convert to script for inspection
jupyter nbconvert --to script HiPass_Filter_Verification.ipynb

# 3. Execute notebook (if hardware is available)
jupyter nbconvert --to notebook --execute HiPass_Filter_Verification.ipynb \
  --ExecutePreprocessor.timeout=600 \
  --output HiPass_Filter_Verification_executed.ipynb

# 4. Generate HTML report
jupyter nbconvert --to html HiPass_Filter_Verification_executed.ipynb
```

