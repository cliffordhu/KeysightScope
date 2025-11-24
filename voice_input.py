# voice_input.py
"""
Voice input module using Google Speech-to-Text API
"""
import os

try:
    import speech_recognition as sr
    HAS_SPEECH_RECOGNITION = True
except ImportError:
    HAS_SPEECH_RECOGNITION = False
    print("Warning: speech_recognition not installed. Install with: pip install SpeechRecognition")


def get_voice_input(api_key: str = None, language: str = "en-US") -> str:
    """
    Record audio from microphone and convert to text using Google Speech-to-Text.
    
    Args:
        api_key: Google Cloud Speech-to-Text API key (optional, can use environment variable)
        language: Language code (default: "en-US")
    
    Returns:
        Transcribed text string
    
    Raises:
        RuntimeError: If API key is not set or if recognition fails
        ImportError: If required packages are not installed
    """
    if not HAS_SPEECH_RECOGNITION:
        raise ImportError(
            "speech_recognition package not installed. "
            "Install with: pip install SpeechRecognition"
        )
    
    try:
        import pyaudio
        # Test if the C module can be loaded
        try:
            import pyaudio._portaudio
        except ImportError as e:
            raise ImportError(
                f"PyAudio C module could not be loaded: {e}\n"
                "This usually means PortAudio DLL is missing.\n"
                "Solutions:\n"
                "1. Download PortAudio DLL from: https://files.portaudio.com/download.html\n"
                "   Place portaudio_x64.dll in the same directory as your script or in PATH\n"
                "2. Try installing PyAudio from conda-forge (may require Python 3.11 or earlier)\n"
                "3. Use an alternative like sounddevice: pip install sounddevice\n"
                "   Then modify voice_input.py to use sounddevice instead of pyaudio"
            )
    except ImportError:
        raise ImportError(
            "pyaudio package not installed. "
            "On Windows, you may need to install it from a pre-built wheel: "
            "pip install pipwin && pipwin install pyaudio"
            "\nOr install Microsoft C++ Build Tools from: "
            "https://visualstudio.microsoft.com/visual-cpp-build-tools/"
        )
    
    # Initialize recognizer
    recognizer = sr.Recognizer()
    
    try:
        microphone = sr.Microphone()
    except OSError as e:
        raise RuntimeError(f"Microphone not found or not accessible: {e}")
    
    # Adjust for ambient noise
    print("Adjusting for ambient noise... Please wait.")
    with microphone as source:
        recognizer.adjust_for_ambient_noise(source, duration=1)
    
    print("Listening... Speak now!")
    
    # Record audio
    try:
        with microphone as source:
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
    except sr.WaitTimeoutError:
        raise RuntimeError("No speech detected. Please try again.")
    
    print("Processing...")
    
    # Recognize speech using Google Speech Recognition
    # Note: speech_recognition library uses Google's free web API (no API key required)
    # If you want to use Google Cloud Speech-to-Text API, use get_voice_input_cloud() instead
    try:
        # API key is optional for the free Google Speech Recognition API
        # If provided, it can be used for higher quotas
        if api_key:
            text = recognizer.recognize_google(audio, key=api_key, language=language)
        else:
            # Try to get API key from environment (optional)
            api_key = os.getenv("GOOGLE_SPEECH_API_KEY") or os.getenv("GEMINI_API_KEY")
            if api_key:
                text = recognizer.recognize_google(audio, key=api_key, language=language)
            else:
                # Use free API without key (may have rate limits)
                text = recognizer.recognize_google(audio, language=language)
        return text
    except sr.UnknownValueError:
        raise RuntimeError("Could not understand audio. Please try again.")
    except sr.RequestError as e:
        raise RuntimeError(f"Error with speech recognition service: {e}")


def get_voice_input_cloud(api_key: str = None, language: str = "en-US") -> str:
    """
    Record audio and convert to text using Google Cloud Speech-to-Text API.
    This requires google-cloud-speech package and proper authentication.
    
    Args:
        api_key: Not used directly, but GOOGLE_APPLICATION_CREDENTIALS should be set
        language: Language code (default: "en-US")
    
    Returns:
        Transcribed text string
    """
    try:
        from google.cloud import speech
        import io
    except ImportError:
        raise ImportError(
            "google-cloud-speech package not installed. "
            "Install with: pip install google-cloud-speech"
        )
    
    # Check for credentials
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        raise ValueError(
            "GOOGLE_APPLICATION_CREDENTIALS environment variable not set. "
            "Set it to the path of your service account JSON key file."
        )
    
    # Initialize client
    client = speech.SpeechClient()
    
    # Record audio
    recognizer = sr.Recognizer()
    microphone = sr.Microphone()
    
    print("Adjusting for ambient noise... Please wait.")
    with microphone as source:
        recognizer.adjust_for_ambient_noise(source, duration=1)
    
    print("Listening... Speak now!")
    
    try:
        with microphone as source:
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
    except sr.WaitTimeoutError:
        raise RuntimeError("No speech detected. Please try again.")
    
    print("Processing...")
    
    # Convert audio to format needed by Google Cloud Speech
    audio_data = audio.get_wav_data()
    
    # Configure recognition
    config = speech.RecognitionConfig(
        encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
        sample_rate_hertz=audio.sample_rate,
        language_code=language,
    )
    
    audio_content = speech.RecognitionAudio(content=audio_data)
    
    # Perform recognition
    response = client.recognize(config=config, audio=audio_content)
    
    if not response.results:
        raise RuntimeError("No speech detected in audio.")
    
    # Get the first result
    transcript = response.results[0].alternatives[0].transcript
    return transcript


if __name__ == "__main__":
    """Test voice input"""
    print("Voice Input Test")
    print("=" * 60)
    
    try:
        text = get_voice_input()
        print(f"\nYou said: {text}")
    except Exception as e:
        print(f"Error: {e}")

