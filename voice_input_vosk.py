# voice_input_vosk.py
"""
Voice input module using Vosk for speech-to-text.
Vosk is faster than Whisper and works completely offline.
"""
import os
import json
import queue
import threading
import time

try:
    import sounddevice as sd
    import numpy as np
    from vosk import Model, KaldiRecognizer
    HAS_VOSK = True
except ImportError as e:
    HAS_VOSK = False
    print(f"Warning: Vosk dependencies not installed: {e}")
    print("Install with: pip install vosk sounddevice numpy")

# Global variable to cache the model (loading is expensive)
_vosk_model = None
_vosk_sample_rate = 16000  # Vosk requires 16kHz


def load_vosk_model(model_path=None):
    """
    Load Vosk model (cached after first load).
    
    Args:
        model_path: Path to Vosk model directory. If None, tries to find default model.
                   Default models can be downloaded from: https://alphacephei.com/vosk/models
    
    Returns:
        Vosk Model object
    """
    global _vosk_model
    
    if _vosk_model is None:
        if not HAS_VOSK:
            raise ImportError(
                "Vosk dependencies not installed. "
                "Install with: pip install vosk sounddevice numpy"
            )
        
        # Try to find model
        if model_path is None:
            # Try common model locations (prioritize small model for speed)
            possible_paths = [
                "vosk-model-small-en-us-0.15",  # Small English model (fast, recommended)
                "vosk-model-en-us-0.22",  # Larger English model (better accuracy)
                "model",  # Generic model directory
                os.path.join(os.path.expanduser("~"), "vosk-model-small-en-us-0.15"),
                os.path.join(os.path.expanduser("~"), "vosk-model-en-us-0.22"),
            ]
            
            model_path = None
            for path in possible_paths:
                if os.path.exists(path) and os.path.isdir(path):
                    model_path = path
                    break
        
        if model_path is None or not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Vosk model not found. Please download a model from:\n"
                f"https://alphacephei.com/vosk/models\n\n"
                f"Recommended: 'vosk-model-small-en-us-0.15' (39MB) for fast processing\n"
                f"Download: https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip\n"
                f"Or 'vosk-model-en-us-0.22' (1.8GB) for better accuracy\n\n"
                f"Extract the model to the current directory (e.g., ./vosk-model-small-en-us-0.15/) or specify model_path."
            )
        
        print(f"Loading Vosk model from {model_path}...")
        try:
            _vosk_model = Model(model_path)
            print(f"Vosk model loaded successfully!")
        except Exception as e:
            raise RuntimeError(f"Failed to load Vosk model: {e}")
    
    return _vosk_model


class ContinuousVoskListener:
    """Continuous voice listener using Vosk"""
    
    def __init__(self, model_path=None, sample_rate=16000):
        """
        Initialize continuous Vosk listener.
        
        Args:
            model_path: Path to Vosk model directory
            sample_rate: Audio sample rate (must be 16000 for Vosk)
        """
        if not HAS_VOSK:
            raise ImportError(
                "Vosk dependencies not installed. "
                "Install with: pip install vosk sounddevice numpy"
            )
        
        if sample_rate != 16000:
            raise ValueError("Vosk requires sample rate of 16000 Hz")
        
        self.model = load_vosk_model(model_path)
        self.sample_rate = sample_rate
        self.recognizer = KaldiRecognizer(self.model, self.sample_rate)
        self.recognizer.SetWords(True)  # Enable word timestamps
        self.audio_queue = queue.Queue()
        self.is_listening = False
        self.stream = None
        self.listener_thread = None
        self.result_callback = None
        
    def audio_callback(self, indata, frames, time_info, status):
        """Callback for audio stream"""
        if status:
            print(f"Audio status: {status}")
        # Convert float32 to int16 for Vosk
        audio_int16 = (indata * 32767).astype(np.int16)
        self.audio_queue.put(audio_int16.copy())
    
    def start_listening(self, result_callback=None):
        """
        Start continuous listening.
        
        Args:
            result_callback: Optional callback function(text) called when speech is transcribed
        """
        if self.is_listening:
            print("Already listening!")
            return
        
        self.result_callback = result_callback
        self.is_listening = True
        
        # Start audio stream
        self.stream = sd.InputStream(
            samplerate=self.sample_rate,
            blocksize=8000,  # 0.5 seconds at 16kHz
            dtype='float32',
            channels=1,
            callback=self.audio_callback
        )
        
        self.stream.start()
        print(f"🎤 Listening continuously with Vosk (sample rate: {self.sample_rate} Hz)...")
        print("   Speak naturally - transcription happens in real-time.")
        print("   Press Ctrl+C or call stop_listening() to stop.")
        
        # Start processing thread
        self.listener_thread = threading.Thread(target=self._process_audio, daemon=True)
        self.listener_thread.start()
    
    def stop_listening(self):
        """Stop continuous listening"""
        if not self.is_listening:
            return
        
        self.is_listening = False
        
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        
        if self.listener_thread is not None:
            self.listener_thread.join(timeout=2.0)
        
        print("Stopped listening.")
    
    def _process_audio(self):
        """Process audio in background thread"""
        partial_text = ""
        
        while self.is_listening:
            try:
                # Get audio data (non-blocking with timeout)
                try:
                    data = self.audio_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                
                # Convert to bytes for Vosk
                audio_bytes = data.tobytes()
                
                # Process with Vosk
                if self.recognizer.AcceptWaveform(audio_bytes):
                    # Final result
                    result = json.loads(self.recognizer.Result())
                    text = result.get("text", "").strip()
                    if text:
                        if self.result_callback:
                            self.result_callback(text)
                        else:
                            print(f"Speech: {text}")
                        partial_text = ""
                else:
                    # Partial result
                    result = json.loads(self.recognizer.PartialResult())
                    text = result.get("partial", "").strip()
                    if text and text != partial_text:
                        partial_text = text
                        # Optionally show partial results
                        # print(f"Partial: {text}", end='\r')
                
            except Exception as e:
                if self.is_listening:  # Only print if we're still supposed to be listening
                    print(f"Error in audio processing: {e}")
                break


def get_voice_input_continuous(model_path=None, sample_rate=16000, 
                               duration=None, result_callback=None):
    """
    Start continuous voice input with Vosk.
    
    Args:
        model_path: Path to Vosk model directory (default: "./vosk-model-small-en-us-0.15")
        sample_rate: Audio sample rate (must be 16000 for Vosk)
        duration: Optional duration in seconds. If None, listens until stop_listening() is called
        result_callback: Optional callback function(text) called when speech is transcribed
    
    Returns:
        ContinuousVoskListener object (call stop_listening() to stop)
    """
    if not HAS_VOSK:
        raise ImportError(
            "Vosk dependencies not installed. "
            "Install with: pip install vosk sounddevice numpy"
        )
    
    # Use default model path if not specified (small model for speed)
    if model_path is None:
        model_path = "./vosk-model-small-en-us-0.15"
    
    listener = ContinuousVoskListener(model_path=model_path, sample_rate=sample_rate)
    listener.start_listening(result_callback=result_callback)
    
    # If duration is specified, stop after that time
    if duration is not None:
        def stop_after_duration():
            time.sleep(duration)
            listener.stop_listening()
        
        threading.Thread(target=stop_after_duration, daemon=True).start()
    
    return listener


def get_voice_input(duration=5.0, model_path=None, sample_rate=16000):
    """
    Record audio for specified duration and transcribe using Vosk.
    
    Args:
        duration: Recording duration in seconds (default: 5.0)
        model_path: Path to Vosk model directory (default: "./vosk-model-small-en-us-0.15")
        sample_rate: Audio sample rate (must be 16000 for Vosk)
    
    Returns:
        Transcribed text string
    """
    if not HAS_VOSK:
        raise ImportError(
            "Vosk dependencies not installed. "
            "Install with: pip install vosk sounddevice numpy"
        )
    
    if sample_rate != 16000:
        raise ValueError("Vosk requires sample rate of 16000 Hz")
    
    # Use default model path if not specified (small model for speed)
    if model_path is None:
        model_path = "./vosk-model-small-en-us-0.15"
    
    model = load_vosk_model(model_path)
    recognizer = KaldiRecognizer(model, sample_rate)
    recognizer.SetWords(True)
    
    print(f"Recording for {duration} seconds... Speak now!")
    
    # Record audio
    try:
        audio_data = sd.rec(
            int(duration * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype='float32'
        )
        sd.wait()
        print("Recording finished. Transcribing with Vosk...")
    except Exception as e:
        raise RuntimeError(f"Error recording audio: {e}")
    
    # Convert to int16 for Vosk
    audio_int16 = (audio_data * 32767).astype(np.int16)
    audio_bytes = audio_int16.tobytes()
    
    # Process in chunks
    chunk_size = 4000  # Process in chunks
    transcribed_text = ""
    
    for i in range(0, len(audio_bytes), chunk_size):
        chunk = audio_bytes[i:i + chunk_size]
        if recognizer.AcceptWaveform(chunk):
            result = json.loads(recognizer.Result())
            text = result.get("text", "").strip()
            if text:
                transcribed_text += text + " "
    
    # Get final result
    result = json.loads(recognizer.FinalResult())
    final_text = result.get("text", "").strip()
    if final_text:
        transcribed_text += final_text
    
    transcribed_text = transcribed_text.strip()
    
    if not transcribed_text:
        raise RuntimeError("Vosk returned empty transcription. Please try again.")
    
    return transcribed_text


if __name__ == "__main__":
    """Test Vosk voice input"""
    print("Vosk Voice Input Test")
    print("=" * 60)
    print("This will continuously listen and transcribe when speech is detected.")
    print("Press Ctrl+C to stop.")
    print("=" * 60)
    print()
    
    try:
        def on_speech(text):
            print(f"\n✓ Transcribed: {text}\n")
        
        listener = get_voice_input_continuous(
            model_path="./vosk-model-small-en-us-0.15",  # Use small model for speed
            sample_rate=16000,
            result_callback=on_speech
        )
        
        # Keep running until interrupted
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nStopping...")
            listener.stop_listening()
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

