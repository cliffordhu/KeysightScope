# Installation Guide for OpenAI Whisper, sounddevice, and numpy

This guide helps you install `openai-whisper`, `sounddevice`, and `numpy` on Windows.

## Prerequisites

### 1. Install FFmpeg (Required for OpenAI Whisper)

OpenAI Whisper requires FFmpeg to process audio files. Choose one of the following methods:

#### Option A: Using winget (Windows 10/11)
```powershell
winget install ffmpeg
```

#### Option B: Using Chocolatey (if installed)
```powershell
choco install ffmpeg
```

#### Option C: Manual Installation
1. Download FFmpeg from: https://ffmpeg.org/download.html
2. Extract the zip file
3. Add the `bin` folder to your system PATH:
   - Open System Properties → Environment Variables
   - Edit the "Path" variable
   - Add the path to the `bin` folder (e.g., `C:\ffmpeg\bin`)
4. Verify installation:
   ```cmd
   ffmpeg -version
   ```

## Installation Steps

### Step 1: Install numpy first (if not already installed)
```cmd
pip install numpy
```

### Step 2: Install sounddevice
```cmd
pip install sounddevice
```

### Step 3: Install OpenAI Whisper
```cmd
pip install openai-whisper
```

### Alternative: Install all at once
```cmd
pip install numpy sounddevice openai-whisper
```

## Troubleshooting

### Issue 1: FFmpeg not found
**Error:** `ffmpeg: command not found` or `FileNotFoundError: [WinError 2]`

**Solution:**
- Ensure FFmpeg is installed and added to PATH
- Restart your terminal/command prompt after adding FFmpeg to PATH
- Verify with: `ffmpeg -version`

### Issue 2: Build errors during installation
**Error:** `error: Microsoft Visual C++ 14.0 or greater is required`

**Solution:**
- Install Microsoft C++ Build Tools: https://visualstudio.microsoft.com/visual-cpp-build-tools/
- Or install Visual Studio with C++ development tools

### Issue 3: Python 3.14 compatibility issues
**Error:** Package installation fails with Python 3.14

**Solution:**
- OpenAI Whisper should work with Python 3.14, but if issues occur:
  - Try installing in a conda environment with Python 3.11 or 3.12
  - Or use the pre-built wheels if available

### Issue 4: NumPy version conflicts
**Error:** `numpy` version conflicts with other packages

**Solution:**
- Install numpy first: `pip install numpy>=1.20.0`
- Then install other packages: `pip install sounddevice openai-whisper`

### Issue 5: sounddevice audio device errors
**Error:** `No audio device found` or `PortAudio` errors

**Solution:**
- Ensure your audio drivers are installed
- Check available devices: `python -c "import sounddevice as sd; print(sd.query_devices())"`
- On Windows, ensure Windows Audio service is running

## Verification

After installation, verify all packages work:

```python
# Test numpy
import numpy as np
print(f"NumPy version: {np.__version__}")

# Test sounddevice
import sounddevice as sd
print(f"Sounddevice version: {sd.__version__}")
print("Available audio devices:")
print(sd.query_devices())

# Test whisper
import whisper
print(f"Whisper version: {whisper.__version__}")
model = whisper.load_model("base")
print("Whisper model loaded successfully!")
```

## Using in the Project

If you want to use Whisper instead of Google Speech Recognition, you can create a new voice input module:

```python
# voice_input_whisper.py
import whisper
import sounddevice as sd
import numpy as np

def get_voice_input(duration=5.0, model_size="base"):
    """Record audio and transcribe using OpenAI Whisper"""
    model = whisper.load_model(model_size)
    
    # Record audio
    sample_rate = 16000
    print(f"Recording for {duration} seconds...")
    audio = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype='float32')
    sd.wait()
    
    # Transcribe
    result = model.transcribe(audio.flatten())
    return result["text"]
```

## Notes

- **Model Sizes:** Whisper models range from "tiny" (fastest, least accurate) to "large-v3" (slowest, most accurate)
- **First Run:** The first time you load a model, it will download from the internet
- **Performance:** Larger models require more RAM and processing time
- **Offline:** Once downloaded, Whisper works completely offline (unlike Google Speech Recognition)

