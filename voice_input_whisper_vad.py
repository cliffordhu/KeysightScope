# voice_input_whisper_vad.py
"""
Voice input module using OpenAI Whisper with Voice Activity Detection (VAD).
Implements continuous listening mode that only transcribes when speech is detected.
"""
import os
import queue
import threading
import time

try:
    import whisper
    import sounddevice as sd
    import numpy as np
    HAS_WHISPER = True
except ImportError as e:
    HAS_WHISPER = False
    print(f"Warning: Whisper dependencies not installed: {e}")
    print("Install with: pip install openai-whisper sounddevice numpy")

# Try to import webrtcvad (optional - requires C++ compiler on Windows)
try:
    import webrtcvad
    HAS_WEBRTCVAD = True
except ImportError:
    HAS_WEBRTCVAD = False
    print("Note: webrtcvad not available. Continuous listening with VAD will be disabled.")
    print("To enable VAD: Install Microsoft C++ Build Tools, then: pip install webrtcvad")
    print("Or use conda: conda install -c conda-forge webrtcvad")

HAS_WHISPER_VAD = HAS_WHISPER and HAS_WEBRTCVAD

# Global variable to cache the model (loading is expensive)
_whisper_model = None
_vad = None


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
        if not HAS_WHISPER_VAD:
            raise ImportError(
                "Whisper VAD dependencies not installed. "
                "Install with: pip install openai-whisper sounddevice numpy webrtcvad"
            )
        
        print(f"Loading Whisper {model_size} model (this may take a moment on first run)...")
        try:
            _whisper_model = whisper.load_model(model_size)
            print(f"Whisper {model_size} model loaded successfully!")
        except Exception as e:
            raise RuntimeError(f"Failed to load Whisper model: {e}")
    
    return _whisper_model


def get_vad():
    """Get or create VAD instance"""
    global _vad
    
    if _vad is None:
        if not HAS_WEBRTCVAD:
            raise ImportError(
                "webrtcvad not installed. Install with: pip install webrtcvad\n"
                "Note: On Windows, this requires Microsoft C++ Build Tools."
            )
        # VAD aggressiveness: 0 (least aggressive) to 3 (most aggressive)
        _vad = webrtcvad.Vad(2)  # Medium-high aggressiveness
    
    return _vad


class ContinuousVoiceListener:
    """Continuous voice listener with VAD"""
    
    def __init__(self, model_size="large", sample_rate=16000, vad_aggressiveness=2):
        """
        Initialize continuous voice listener.
        
        Args:
            model_size: Whisper model size
            sample_rate: Audio sample rate (default: 16000 Hz)
            vad_aggressiveness: VAD aggressiveness 0-3 (default: 2)
        """
        if not HAS_WHISPER:
            raise ImportError(
                "Whisper dependencies not installed. "
                "Install with: pip install openai-whisper sounddevice numpy"
            )
        
        if not HAS_WEBRTCVAD:
            raise ImportError(
                "webrtcvad not installed. Continuous listening with VAD requires webrtcvad.\n"
                "Install Microsoft C++ Build Tools, then: pip install webrtcvad\n"
                "Or use conda: conda install -c conda-forge webrtcvad\n"
                "Alternatively, use fixed-duration recording mode (no VAD needed)."
            )
        
        self.model = load_whisper_model(model_size)
        self.sample_rate = sample_rate
        self.vad = webrtcvad.Vad(vad_aggressiveness)
        self.audio_queue = queue.Queue()
        self.is_listening = False
        self.stream = None
        self.listener_thread = None
        self.result_callback = None
        
    def audio_callback(self, indata, frames, time_info, status):
        """Callback for audio stream"""
        if status:
            print(f"Audio status: {status}")
        # When using RawInputStream with dtype='int16', indata is a CFFI buffer (raw bytes)
        # Convert CFFI buffer to NumPy array using frombuffer
        # Note: The correct function is np.frombuffer() (with 'm')
        audio_int16 = np.frombuffer(indata, dtype=np.int16)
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
        # Use 30ms blocks to match VAD frame size requirements (10ms, 20ms, or 30ms)
        # For 16kHz: 30ms = 480 samples
        blocksize = int(self.sample_rate * 0.03)  # 30ms blocks
        self.stream = sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=blocksize,
            dtype='int16',
            channels=1,
            callback=self.audio_callback
        )
        
        self.stream.start()
        print(f"🎤 Listening continuously (sample rate: {self.sample_rate} Hz)...")
        print("   Speak naturally - transcription will happen automatically when speech is detected.")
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
        buffer = b''
        silence_frames = 0
        speech_frames = 0
        min_speech_frames = 1  # Minimum frames of speech before transcribing (reduced for faster response)
        max_silence_frames = 5  # Maximum silence frames before transcribing (reduced for faster response)
        last_speech_time = 0
        
        # VAD requires specific frame sizes: 10ms, 20ms, or 30ms
        # For 16kHz: 10ms = 160 samples = 320 bytes (int16), 20ms = 320 samples = 640 bytes, 30ms = 480 samples = 960 bytes
        vad_frame_size_ms = 30  # Use 30ms frames for better accuracy
        vad_frame_size_bytes = int(self.sample_rate * vad_frame_size_ms / 1000 * 2)  # 2 bytes per int16 sample
        
        while self.is_listening:
            try:
                # Get audio data (non-blocking with timeout)
                try:
                    data = self.audio_queue.get(timeout=0.1)
                except queue.Empty:
                    # Check if we should transcribe based on timeout (if we had speech and no new data)
                    if speech_frames >= min_speech_frames and len(buffer) > 0:
                        # We had speech but no new data for a while, transcribe what we have
                        try:
                            audio_np = np.frombuffer(buffer, dtype=np.int16).astype(np.float32) / 32768.0
                            if len(audio_np) >= self.sample_rate * 0.3:  # At least 0.3 seconds
                                print("[DEBUG] Transcribing due to timeout...")
                                result = self.model.transcribe(audio_np, language=None, task="transcribe")
                                transcribed_text = result["text"].strip()
                                if transcribed_text:
                                    if self.result_callback:
                                        self.result_callback(transcribed_text)
                                    else:
                                        print(f"Speech: {transcribed_text}")
                                buffer = b''
                                speech_frames = 0
                                silence_frames = 0
                        except Exception as e:
                            print(f"Error transcribing (timeout): {e}")
                    continue
                
                # Convert to bytes for VAD
                audio_bytes = data.tobytes()
                buffer += audio_bytes
                
                # Process audio in VAD-compatible frame sizes
                while len(buffer) >= vad_frame_size_bytes:
                    # Extract one frame for VAD
                    frame = buffer[:vad_frame_size_bytes]
                    
                    # Check if speech is detected (VAD requires exact frame size)
                    try:
                        is_speech = self.vad.is_speech(frame, self.sample_rate)
                    except Exception as e:
                        # If VAD fails, skip this frame
                        print(f"VAD error (skipping frame): {e}")
                        buffer = buffer[vad_frame_size_bytes:]
                        continue
                    
                    if is_speech:
                        speech_frames += 1
                        silence_frames = 0
                        last_speech_time = time.time()
                    else:
                        silence_frames += 1
                        # If we had speech and now have silence, consider transcribing
                        if speech_frames >= min_speech_frames and silence_frames >= max_silence_frames:
                            # Transcribe accumulated buffer (before current frame)
                            transcribe_buffer = buffer[:len(buffer) - vad_frame_size_bytes]
                            
                            if len(transcribe_buffer) > 0:
                                try:
                                    # Convert buffer (bytes) to float32 numpy array for Whisper
                                    audio_np = np.frombuffer(transcribe_buffer, dtype=np.int16).astype(np.float32) / 32768.0
                                    
                                    # Only transcribe if audio is long enough (at least 0.3 seconds for faster response)
                                    if len(audio_np) >= self.sample_rate * 0.3:
                                        print(f"[DEBUG] Transcribing {len(audio_np)/self.sample_rate:.2f}s of audio...")
                                        result = self.model.transcribe(audio_np, language=None, task="transcribe")
                                        transcribed_text = result["text"].strip()
                                        
                                        if transcribed_text:
                                            print(f"[DEBUG] Transcription result: '{transcribed_text}'")
                                            if self.result_callback:
                                                self.result_callback(transcribed_text)
                                            else:
                                                print(f"Speech: {transcribed_text}")
                                        else:
                                            print("[DEBUG] Whisper returned empty transcription")
                                except Exception as e:
                                    print(f"Error transcribing: {e}")
                                    import traceback
                                    traceback.print_exc()
                                
                                # Reset buffer (keep current frame for next iteration)
                                buffer = frame
                                speech_frames = 0
                                silence_frames = 0
                                break  # Break from inner while loop
                    
                    # Remove processed frame from buffer
                    buffer = buffer[vad_frame_size_bytes:]
                
            except Exception as e:
                if self.is_listening:  # Only print if we're still supposed to be listening
                    print(f"Error in audio processing: {e}")
                    import traceback
                    traceback.print_exc()
                break


def get_voice_input_continuous(model_size="large", sample_rate=16000, 
                               duration=None, result_callback=None):
    """
    Start continuous voice input with VAD.
    
    Args:
        model_size: Whisper model size (default: "large")
        sample_rate: Audio sample rate in Hz (default: 16000)
        duration: Optional duration in seconds. If None, listens until stop_listening() is called
        result_callback: Optional callback function(text) called when speech is transcribed
    
    Returns:
        ContinuousVoiceListener object (call stop_listening() to stop)
    """
    if not HAS_WHISPER_VAD:
        raise ImportError(
            "Whisper VAD dependencies not installed. "
            "Install with: pip install openai-whisper sounddevice numpy webrtcvad"
        )
    
    listener = ContinuousVoiceListener(model_size=model_size, sample_rate=sample_rate)
    listener.start_listening(result_callback=result_callback)
    
    # If duration is specified, stop after that time
    if duration is not None:
        def stop_after_duration():
            time.sleep(duration)
            listener.stop_listening()
        
        threading.Thread(target=stop_after_duration, daemon=True).start()
    
    return listener


# For backward compatibility - single transcription function
def get_voice_input(duration=5.0, model_size="large", sample_rate=16000, language=None):
    """
    Record audio for specified duration and transcribe.
    This is a simpler interface that records for a fixed duration.
    
    Args:
        duration: Recording duration in seconds (default: 5.0)
        model_size: Whisper model size (default: "large")
        sample_rate: Audio sample rate in Hz (default: 16000)
        language: Language code (optional, auto-detect if None)
    
    Returns:
        Transcribed text string
    """
    if not HAS_WHISPER_VAD:
        raise ImportError(
            "Whisper VAD dependencies not installed. "
            "Install with: pip install openai-whisper sounddevice numpy webrtcvad"
        )
    
    model = load_whisper_model(model_size)
    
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
        print("Recording finished. Transcribing with Whisper...")
    except Exception as e:
        raise RuntimeError(f"Error recording audio: {e}")
    
    # Normalize audio
    audio_data = audio_data.flatten()
    audio_data = np.clip(audio_data, -1.0, 1.0)
    
    # Transcribe
    try:
        transcribe_options = {
            "language": language,
            "task": "transcribe",
            "fp16": False,
        }
        transcribe_options = {k: v for k, v in transcribe_options.items() if v is not None}
        
        result = model.transcribe(audio_data, **transcribe_options)
        transcribed_text = result["text"].strip()
        
        if not transcribed_text:
            raise RuntimeError("Whisper returned empty transcription. Please try again.")
        
        return transcribed_text
        
    except Exception as e:
        raise RuntimeError(f"Error transcribing audio with Whisper: {e}")


if __name__ == "__main__":
    """Test continuous voice input"""
    print("Continuous Voice Input Test (using OpenAI Whisper with VAD)")
    print("=" * 60)
    print("This will continuously listen and transcribe when speech is detected.")
    print("Press Ctrl+C to stop.")
    print("=" * 60)
    print()
    
    try:
        def on_speech(text):
            print(f"\n✓ Transcribed: {text}\n")
        
        listener = get_voice_input_continuous(
            model_size="base",  # Use base for faster testing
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

