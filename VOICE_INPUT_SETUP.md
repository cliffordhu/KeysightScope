# Voice Input Setup Instructions

## Overview
The voice input feature uses Google Speech-to-Text API to convert spoken commands into text.

## Installation

### 1. Install SpeechRecognition
```bash
conda activate SCOPE
pip install SpeechRecognition
```

### 2. Install PyAudio (Required for microphone access)

#### Option A: Using Pre-built Wheel (Recommended for Windows)
Download a pre-built wheel from: https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio

Then install it:
```bash
pip install PyAudio-0.2.14-cp314-cp314-win_amd64.whl
```

#### Option B: Install Microsoft C++ Build Tools
1. Download and install Microsoft C++ Build Tools from:
   https://visualstudio.microsoft.com/visual-cpp-build-tools/
2. Then install PyAudio:
```bash
pip install pyaudio
```

#### Option C: Use Conda (Alternative)
```bash
conda install -c conda-forge pyaudio
```

### 3. Set API Key
The voice input uses Google's free Speech Recognition API (no API key required for basic usage).
However, if you want to use Google Cloud Speech-to-Text API, set:
```bash
set GOOGLE_SPEECH_API_KEY=your_api_key
```

Or it will try to use the GEMINI_API_KEY if available.

## Usage

Run the main script:
```bash
python main.py
```

Then:
- Type `voice` or `v` to switch to voice input mode
- Type `text` or `t` to switch back to text input mode
- Speak your command when in voice mode

## Troubleshooting

### "No module named 'pyaudio'"
- Follow the installation instructions above
- On Windows, you may need to install Microsoft C++ Build Tools

### "Microphone not found"
- Check that your microphone is connected and working
- On Windows, check microphone permissions in Settings > Privacy > Microphone

### "Could not understand audio"
- Speak clearly and ensure there's minimal background noise
- Check microphone volume levels

