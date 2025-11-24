# Installing webrtcvad on Windows

`webrtcvad` requires compilation on Windows, which needs Microsoft Visual C++ Build Tools. Here are several solutions:

## Solution 1: Install Microsoft C++ Build Tools (Recommended)

1. Download and install Microsoft C++ Build Tools:
   - Visit: https://visualstudio.microsoft.com/visual-cpp-build-tools/
   - Download "Build Tools for Visual Studio"
   - During installation, select "C++ build tools" workload
   - Make sure "Windows 10/11 SDK" is included

2. After installation, restart your terminal and try again:
   ```cmd
   pip install webrtcvad
   ```

## Solution 2: Use Pre-built Wheel (If Available)

Some users have created pre-built wheels. Try:

```cmd
pip install webrtcvad --only-binary :all:
```

If that doesn't work, you can try installing from a specific source:
```cmd
pip install webrtcvad -f https://download.lfd.uci.edu/pythonlibs/archived/
```

## Solution 3: Use Conda (Easier on Windows)

If you're using conda, you can install it from conda-forge:

```cmd
conda install -c conda-forge webrtcvad
```

## Solution 4: Make VAD Optional (Fallback Mode)

The code has been updated to work without VAD. If `webrtcvad` is not available, the system will:
- Fall back to fixed-duration recording mode
- Still use Whisper for transcription
- Just won't have continuous listening with automatic speech detection

## Solution 5: Use Alternative VAD Library

You can use `silero-vad` as an alternative (Python-only, no compilation needed):

```cmd
pip install silero-vad torch torchaudio
```

Then modify `voice_input_whisper_vad.py` to use `silero-vad` instead of `webrtcvad`.

## Quick Fix: Skip VAD for Now

If you just want to get started quickly, you can skip installing `webrtcvad`. The system will automatically fall back to fixed-duration recording mode, which still works well with Whisper.

```cmd
# Just install the other dependencies
pip install openai-whisper sounddevice numpy
```

The continuous listening mode will be disabled, but you can still use voice input with fixed 5-second recordings.

