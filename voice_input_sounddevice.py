# voice_input_sounddevice.py
"""
Alternative voice input module using sounddevice instead of PyAudio.
This is a workaround for PyAudio DLL issues on Windows with Python 3.14.
"""
import os

try:
    import sounddevice as sd
    import numpy as np
    HAS_SOUNDDEVICE = True
except ImportError:
    HAS_SOUNDDEVICE = False

try:
    import speech_recognition as sr
    HAS_SPEECH_RECOGNITION = True
except ImportError:
    HAS_SPEECH_RECOGNITION = False


def get_voice_input(api_key: str = None, language: str = "en-US", duration: float = 5.0) -> str:
    """
    Record audio from microphone and convert to text using Google Speech-to-Text.
    Uses sounddevice instead of PyAudio as a workaround for DLL issues.
    
    Args:
        api_key: Google Cloud Speech-to-Text API key (optional)
        language: Language code (default: "en-US")
        duration: Recording duration in seconds (default: 5.0)
    
    Returns:
        Transcribed text string
    
    Raises:
        RuntimeError: If recognition fails
        ImportError: If required packages are not installed
    """
    if not HAS_SOUNDDEVICE:
        raise ImportError(
            "sounddevice package not installed. "
            "Install with: pip install sounddevice"
        )
    
    if not HAS_SPEECH_RECOGNITION:
        raise ImportError(
            "speech_recognition package not installed. "
            "Install with: pip install SpeechRecognition"
        )
    
    # Initialize recognizer
    recognizer = sr.Recognizer()
    
    # Get default sample rate
    sample_rate = int(sd.query_devices(kind='input')['default_samplerate'])
    
    print(f"Recording for {duration} seconds... Speak now!")
    
    # Record audio using sounddevice
    try:
        audio_data = sd.rec(
            int(duration * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype='float32'
        )
        sd.wait()  # Wait until recording is finished
        print("Processing...")
    except Exception as e:
        raise RuntimeError(f"Error recording audio: {e}")
    
    # Convert to int16 format expected by speech_recognition
    audio_int16 = (audio_data * 32767).astype(np.int16)
    
    # Create AudioData object for speech_recognition
    audio_source = sr.AudioData(
        audio_int16.tobytes(),
        sample_rate,
        2  # 2 bytes per sample (int16)
    )
    
    # Recognize speech using Google Speech Recognition
    try:
        # API key is optional for the free Google Speech Recognition API
        if api_key:
            text = recognizer.recognize_google(audio_source, key=api_key, language=language)
        else:
            # Try to get API key from environment (optional)
            api_key = os.getenv("GOOGLE_SPEECH_API_KEY") or os.getenv("GEMINI_API_KEY")
            if api_key:
                text = recognizer.recognize_google(audio_source, key=api_key, language=language)
            else:
                # Use free API without key (may have rate limits)
                text = recognizer.recognize_google(audio_source, language=language)
        return text
    except sr.UnknownValueError:
        raise RuntimeError("Could not understand audio. Please try again.")
    except sr.RequestError as e:
        raise RuntimeError(f"Error with speech recognition service: {e}")


if __name__ == "__main__":
    """Test voice input"""
    print("Voice Input Test (using sounddevice)")
    print("=" * 60)
    
    try:
        text = get_voice_input()
        print(f"\nYou said: {text}")
    except Exception as e:
        print(f"Error: {e}")

