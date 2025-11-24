# main.py

from scope_driver import InfiniiVisionScope
from ai_mcp import AIScopeMCP
from llm_backend import llm_chat
import matplotlib.pyplot as plt
import atexit
import threading
import queue
import time

# Try to import voice input, with preference for Vosk (fastest, real-time)
# Fallback order: Vosk -> Whisper VAD -> Whisper -> sounddevice (Google Speech) -> PyAudio (Google Speech)
get_voice_input = None
get_voice_input_continuous = None
ContinuousVoiceListener = None
voice_input_method = None
use_continuous_mode = True  # Set to False to use fixed-duration recording

try:
    from voice_input_vosk import get_voice_input, get_voice_input_continuous, ContinuousVoskListener as ContinuousVoiceListener
    voice_input_method = "Vosk (fast, real-time, continuous listening)"
    print("Note: Using Vosk for voice input (fast, real-time transcription)")
except ImportError as e:
    try:
        from voice_input_whisper_vad import get_voice_input, get_voice_input_continuous, ContinuousVoiceListener
        voice_input_method = "Whisper VAD (continuous listening, large model)"
        print("Note: Using OpenAI Whisper with VAD for continuous voice input (slower but more accurate)")
    except ImportError:
        try:
            from voice_input_whisper import get_voice_input
            voice_input_method = "Whisper (large model, fixed duration)"
            use_continuous_mode = False
            print("Note: Using OpenAI Whisper for voice input (slower but accurate, fixed duration)")
        except ImportError:
            try:
                from voice_input_sounddevice import get_voice_input
                voice_input_method = "Google Speech Recognition (sounddevice)"
                use_continuous_mode = False
                print("Note: Using Google Speech Recognition with sounddevice for voice input")
            except ImportError:
                try:
                    from voice_input import get_voice_input
                    voice_input_method = "Google Speech Recognition (PyAudio)"
                    use_continuous_mode = False
                    print("Note: Using Google Speech Recognition with PyAudio for voice input")
                except ImportError:
                    print(f"Warning: Voice input not available: {e}")
                    print("Install Vosk (recommended - fastest): pip install vosk sounddevice numpy")
                    print("  Then download a model from: https://alphacephei.com/vosk/models")
                    print("  Recommended: vosk-model-small-en-us-0.15 (39MB)")
                    print("Or install Whisper: pip install openai-whisper sounddevice numpy")
                    print("Or install sounddevice as alternative: pip install sounddevice SpeechRecognition")
                    get_voice_input = None
                    use_continuous_mode = False


def cleanup():
    """Cleanup function to close all plots when program exits"""
    plt.close('all')


class VoiceInputThread(threading.Thread):
    """Thread for handling voice input in the background"""
    
    def __init__(self, result_queue, error_queue, duration=5.0, continuous=False):
        super().__init__(daemon=True)
        self.result_queue = result_queue
        self.error_queue = error_queue
        self.duration = duration
        self.continuous = continuous
        self.listener = None
        
    def run(self):
        """Run voice input in background thread"""
        try:
            if self.continuous and get_voice_input_continuous is not None:
                # Continuous listening mode (Vosk or Whisper VAD)
                def on_speech(text):
                    """Callback when speech is detected and transcribed"""
                    self.result_queue.put(("success", text))
                
                # Try Vosk first (faster), fall back to Whisper VAD
                try:
                    from voice_input_vosk import get_voice_input_continuous as vosk_continuous
                    self.listener = vosk_continuous(
                        model_path="./vosk-model-small-en-us-0.15",  # Use small model for speed
                        sample_rate=16000,
                        duration=self.duration if self.duration > 0 else None,
                        result_callback=on_speech
                    )
                except (ImportError, FileNotFoundError):
                    # Fall back to Whisper VAD
                    self.listener = get_voice_input_continuous(
                        model_size="large",
                        sample_rate=16000,
                        duration=self.duration if self.duration > 0 else None,
                        result_callback=on_speech
                    )
                
                # Keep thread alive while listening
                if self.duration and self.duration > 0:
                    time.sleep(self.duration)
                    if self.listener:
                        self.listener.stop_listening()
                else:
                    # Listen indefinitely until stopped
                    while self.listener and self.listener.is_listening:
                        time.sleep(0.5)
            else:
                # Fixed duration recording mode
                user_text = get_voice_input(duration=self.duration)
                self.result_queue.put(("success", user_text))
        except Exception as e:
            self.error_queue.put(("error", str(e)))
    
    def stop(self):
        """Stop continuous listening"""
        if self.listener:
            self.listener.stop_listening()


def main():
    # Register cleanup function
    atexit.register(cleanup)
    
    scope = InfiniiVisionScope("TCPIP0::141.121.238.165::inst0::INSTR")
    mcp = AIScopeMCP(scope, llm_chat)

    print("AI scope MCP ready.")
    print("Input modes:")
    print("  - Type 'text' or 't' for text input")
    if get_voice_input is not None:
        print(f"  - Type 'voice' or 'v' for voice input (using {voice_input_method})")
        print("  - Voice input runs in background - you can continue typing while it processes")
    else:
        print("  - Voice input not available (install openai-whisper or sounddevice)")
    print("  - Type 'quit' or 'exit' to exit")
    print()
    
    input_mode = "text"  # Default to text input
    voice_thread = None
    voice_result_queue = queue.Queue()
    voice_error_queue = queue.Queue()
    pending_voice_input = False
    
    while True:
        # Check for completed voice input (non-blocking check)
        # For continuous mode, check queue even if thread is alive (results come via callback)
        voice_result_ready = False
        if pending_voice_input:
            # Check for results from callback (works for both continuous and fixed duration)
            try:
                status, result = voice_result_queue.get_nowait()
                if status == "success":
                    user_text = result
                    print(f"\n✓ Voice transcription: {user_text}")
                    voice_result_ready = True
                    # Don't reset pending_voice_input for continuous mode - keep listening
                    if not use_continuous_mode:
                        pending_voice_input = False
                        voice_thread = None
                else:
                    raise Exception(result)
            except queue.Empty:
                # Check for errors
                try:
                    status, error = voice_error_queue.get_nowait()
                    print(f"\n✗ Voice input error: {error}")
                    print("Switching to text mode.")
                    input_mode = "text"
                    pending_voice_input = False
                    voice_thread = None
                    continue
                except queue.Empty:
                    # No results yet, continue
                    pass
            except Exception as e:
                print(f"\n✗ Voice input error: {e}")
                print("Switching to text mode.")
                input_mode = "text"
                pending_voice_input = False
                voice_thread = None
                continue
            
            # For fixed duration mode, check if thread finished
            if not use_continuous_mode and voice_thread is not None and not voice_thread.is_alive():
                # Thread finished, check one more time for results
                try:
                    status, result = voice_result_queue.get_nowait()
                    if status == "success":
                        user_text = result
                        print(f"\n✓ Voice transcription: {user_text}")
                        voice_result_ready = True
                        pending_voice_input = False
                        voice_thread = None
                except queue.Empty:
                    # Thread finished but no result - reset flag
                    pending_voice_input = False
                    voice_thread = None
        
        # Get user input based on mode (skip if voice result is ready)
        if not voice_result_ready:
            if input_mode == "text":
                if pending_voice_input:
                    # Voice is processing in background, allow text input to interrupt
                    print("(Voice processing in background - you can type commands or 'text' to cancel)")
                user_text = input("You: ").strip()
            else:  # voice mode
                if get_voice_input is None:
                    print("Voice input is not available. Please install required packages.")
                    print("Switching to text mode.")
                    input_mode = "text"
                    continue
                
                if not pending_voice_input:
                    # Start voice input in background thread
                    print("\n🎤 Starting voice recording... (processing in background)")
                    print("   You can continue typing commands while voice processes!")
                    voice_thread = VoiceInputThread(voice_result_queue, voice_error_queue, duration=5.0)
                    voice_thread.start()
                    pending_voice_input = True
                    # Allow user to continue typing while voice processes
                    user_text = input("You (can type while voice processes): ").strip()
                else:
                    # Voice is already processing, allow text input
                    print("(Voice still processing in background - you can type commands)")
                    user_text = input("You: ").strip()
        
        # Handle mode switching and commands
        if user_text.lower() in {"voice", "v"}:
            if pending_voice_input:
                print("Voice input already in progress. Type 'stop' to stop listening or 'text' to switch mode.")
                continue
            input_mode = "voice"
            print("Switched to voice input mode.\n")
            continue
        elif user_text.lower() in {"text", "t"}:
            if pending_voice_input:
                print("Stopping voice input...")
                if voice_thread and voice_thread.listener:
                    voice_thread.stop()
                pending_voice_input = False
                voice_thread = None
            input_mode = "text"
            print("Switched to text input mode.\n")
            continue
        elif user_text.lower() in {"stop"} and pending_voice_input:
            # Stop continuous listening
            print("Stopping voice input...")
            if voice_thread and voice_thread.listener:
                voice_thread.stop()
            pending_voice_input = False
            voice_thread = None
            input_mode = "text"
            print("Stopped listening. Switched to text mode.\n")
            continue
        elif user_text.lower() in {"quit", "exit"}:
            if pending_voice_input:
                print("Waiting for voice input to complete (max 2 seconds)...")
                if voice_thread is not None:
                    voice_thread.join(timeout=2.0)
            break
        
        if not user_text:
            continue

        # Process the command (works for both text and voice input)
        # This runs in the main thread and can work in parallel with voice processing
        try:
            mcp_result = mcp.handle(user_text)
            print(f"[DEBUG] LLM JSON: {mcp_result.raw_json}")
            print(f"→ Action: {mcp_result.action}, Params: {mcp_result.params}")
            print(f"Scope result: {mcp_result.result}\n")
            
            # If single trigger was executed, check trigger status
            if mcp_result.action == "single":
                print("Checking trigger status...")
                is_triggered = scope.is_triggered()
                if is_triggered:
                    print("✓ Scope has been triggered (acquisition complete)")
                else:
                    print("⏳ Scope is waiting for trigger...")
                    # Optionally wait for trigger with timeout
                    print("Waiting for trigger (max 10 seconds)...")
                    if scope.wait_for_trigger(timeout=10.0):
                        print("✓ Trigger detected! Acquisition complete.")
                    else:
                        print("⚠ Timeout: Still waiting for trigger after 10 seconds.")
                print()
        except Exception as e:
            print("Error:", e, "\n")

    scope.close()


if __name__ == "__main__":
    main()
