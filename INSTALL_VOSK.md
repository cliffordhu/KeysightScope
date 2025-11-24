# Installing Vosk for Fast Speech Recognition

Vosk is a fast, offline speech recognition library that's much faster than Whisper.

## Quick Installation

### Step 1: Install Vosk Package

```cmd
pip install vosk sounddevice numpy
```

### Step 2: Download a Vosk Model

Vosk requires a language model file. Download from: https://alphacephei.com/vosk/models

**Recommended Models:**

1. **Small English Model (39MB)** - Fast, good for most use cases
   - Download: `vosk-model-small-en-us-0.15.zip`
   - Extract to current directory: `vosk-model-small-en-us-0.15/`

2. **Medium English Model (1.8GB)** - Better accuracy
   - Download: `vosk-model-en-us-0.22.zip`
   - Extract to current directory: `vosk-model-en-us-0.22/`

3. **Large English Model (1.8GB)** - Best accuracy
   - Download: `vosk-model-en-us-0.22-lgraph.zip`
   - Extract to current directory: `vosk-model-en-us-0.22-lgraph/`

### Step 3: Extract Model

1. Download the zip file
2. Extract it to your project directory (same folder as `main.py`)
3. The extracted folder should contain files like `am`, `graph`, etc.

### Example Directory Structure:

```
KeysightScope/
├── main.py
├── vosk-model-small-en-us-0.15/    ← Model folder
│   ├── am/
│   ├── graph/
│   └── ...
└── ...
```

## Quick Start Script

You can use this PowerShell script to download and extract a model:

```powershell
# Download small English model
$modelUrl = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
$zipFile = "vosk-model-small-en-us-0.15.zip"
$modelDir = "vosk-model-small-en-us-0.15"

# Download
Invoke-WebRequest -Uri $modelUrl -OutFile $zipFile

# Extract
Expand-Archive -Path $zipFile -DestinationPath . -Force

# Clean up
Remove-Item $zipFile

Write-Host "Model extracted to: $modelDir"
```

## Testing

After installation, test with:

```cmd
python voice_input_vosk.py
```

Or run the main program:

```cmd
python main.py
```

Then type `voice` or `v` to start voice input.

## Advantages of Vosk

- **Fast**: Real-time transcription, much faster than Whisper
- **Offline**: No internet connection needed
- **Lightweight**: Small models are only 39MB
- **Low CPU**: Doesn't require GPU
- **Real-time**: Shows partial results as you speak

## Troubleshooting

### Error: "Vosk model not found"

**Solution**: Make sure you've downloaded and extracted a model to the current directory.

### Error: "ImportError: No module named 'vosk'"

**Solution**: Install Vosk: `pip install vosk`

### Error: "ValueError: Vosk requires sample rate of 16000 Hz"

**Solution**: This is normal - Vosk requires 16kHz. The code handles this automatically.

### Model Download is Slow

**Solution**: 
- Use the small model (39MB) for faster download
- Or download manually and extract

## Comparison: Vosk vs Whisper

| Feature | Vosk | Whisper |
|---------|------|---------|
| Speed | Very Fast (real-time) | Slow (5-30 seconds) |
| Model Size | Small (39MB) | Large (3GB) |
| Accuracy | Good | Excellent |
| GPU Required | No | No (but faster with GPU) |
| Offline | Yes | Yes |
| Languages | Many | Many |

For this project, Vosk is recommended for its speed and real-time capabilities.

