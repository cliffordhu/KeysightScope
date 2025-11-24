# voice_input_whisper.py
"""
Voice input module using OpenAI Whisper for speech-to-text.
Uses the large model for best accuracy.
"""
import os

try:
    import whisper
    import sounddevice as sd
    import numpy as np
    HAS_WHISPER = True
except ImportError as e:
    HAS_WHISPER = False
    print(f"Warning: Whisper dependencies not installed: {e}")
    print("Install with: pip install openai-whisper sounddevice numpy")

# Global variable to cache the model (loading is expensive)
_whisper_model = None


def load_whisper_model(model_size="large"):
    """
    Load Whisper model (cached after first load).
    
    Args:
        model_size: Model size - "tiny", "base", "small", "medium", "large", "large-v2", "large-v3"
                   Default: "large" for best accuracy
    
    Returns:
        Whisper model object
    """
    global _whisper_model
    
    if _whisper_model is None:
        if not HAS_WHISPER:
            raise ImportError(
                "Whisper dependencies not installed. "
                "Install with: pip install openai-whisper sounddevice numpy"
            )
        
        print(f"Loading Whisper {model_size} model (this may take a moment on first run)...")
        try:
            _whisper_model = whisper.load_model(model_size)
            print(f"Whisper {model_size} model loaded successfully!")
        except Exception as e:
            raise RuntimeError(f"Failed to load Whisper model: {e}")
    
    return _whisper_model


def get_voice_input(duration: float = 5.0, model_size: str = "large", 
                   sample_rate: int = 16000, language: str = None) -> str:
    """
    Record audio from microphone and transcribe using OpenAI Whisper.
    
    Args:
        duration: Recording duration in seconds (default: 5.0)
        model_size: Whisper model size - "tiny", "base", "small", "medium", "large", "large-v2", "large-v3"
                   Default: "large" for best accuracy
        sample_rate: Audio sample rate in Hz (default: 16000, Whisper's native rate)
        language: Language code (e.g., "en", "zh", "ja"). If None, auto-detects.
    
    Returns:
        Transcribed text string
    
    Raises:
        RuntimeError: If recording or transcription fails
        ImportError: If required packages are not installed
    """
    if not HAS_WHISPER:
        raise ImportError(
            "Whisper dependencies not installed. "
            "Install with: pip install openai-whisper sounddevice numpy"
        )
    
    # Load model (cached after first load)
    model = load_whisper_model(model_size)
    
    # Get default input device info
    try:
        device_info = sd.query_devices(kind='input')
        if isinstance(device_info, dict):
            default_rate = int(device_info.get('default_samplerate', sample_rate))
        else:
            default_rate = sample_rate
    except:
        default_rate = sample_rate
    
    # Use Whisper's recommended sample rate (16000 Hz)
    # Whisper works best at 16kHz, but we can use device's default and resample if needed
    actual_sample_rate = default_rate
    
    print(f"Recording for {duration} seconds... Speak now!")
    print(f"Using sample rate: {actual_sample_rate} Hz")
    
    # Record audio using sounddevice
    try:
        audio_data = sd.rec(
            int(duration * actual_sample_rate),
            samplerate=actual_sample_rate,
            channels=1,
            dtype='float32'
        )
        sd.wait()  # Wait until recording is finished
        print("Recording finished. Transcribing with Whisper...")
    except Exception as e:
        raise RuntimeError(f"Error recording audio: {e}")
    
    # Resample to 16kHz if needed (Whisper's native sample rate)
    if actual_sample_rate != sample_rate:
        try:
            from scipy import signal
            num_samples = int(len(audio_data) * sample_rate / actual_sample_rate)
            audio_data = signal.resample(audio_data.flatten(), num_samples)
            print(f"Resampled audio from {actual_sample_rate} Hz to {sample_rate} Hz")
        except ImportError:
            print(f"Warning: scipy not available, using original sample rate {actual_sample_rate} Hz")
            audio_data = audio_data.flatten()
    else:
        audio_data = audio_data.flatten()
    
    # Normalize audio to [-1, 1] range (should already be in this range from sounddevice)
    audio_data = np.clip(audio_data, -1.0, 1.0)
    
    # Transcribe using Whisper
    try:
        # Prepare transcription options
        transcribe_options = {
            "language": language,  # None = auto-detect
            "task": "transcribe",  # or "translate" for translation to English
            "fp16": False,  # Use FP32 for better compatibility
        }
        
        # Remove None values
        transcribe_options = {k: v for k, v in transcribe_options.items() if v is not None}
        
        result = model.transcribe(audio_data, **transcribe_options)
        transcribed_text = result["text"].strip()
        
        if not transcribed_text:
            raise RuntimeError("Whisper returned empty transcription. Please try again.")
        
        return transcribed_text
        
    except Exception as e:
        raise RuntimeError(f"Error transcribing audio with Whisper: {e}")


if __name__ == "__main__":
    """Test voice input with Whisper"""
    print("Voice Input Test (using OpenAI Whisper)")
    print("=" * 60)
    print("This will use the Whisper 'large' model for best accuracy.")
    print("First run will download the model (~3GB), subsequent runs will be faster.")
    print("=" * 60)
    print()
    
    try:
        text = get_voice_input(duration=5.0, model_size="large")
        print(f"\nTranscribed text: {text}")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

