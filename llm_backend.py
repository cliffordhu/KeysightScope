# llm_backend.py
import os
import google.generativeai as genai

def llm_chat(prompt: str) -> str:
    """
    Use Google Gemini LLM to process the prompt and return a JSON response.

    It MUST return a JSON string like:
      {"action": "measure_frequency", "channel": 1}
    """
    # Get API key from environment variable
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set")
    
    # Configure the Gemini API
    genai.configure(api_key=api_key)
    
    # Use gemini-2.0-flash-exp model (closest to "gemini 2.5" specification)
    # If you need a different model, you can change this to:
    # - "gemini-1.5-pro"
    # - "gemini-1.5-flash"
    # - "gemini-2.0-flash-exp"
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    # System prompt to guide the LLM to return JSON
    system_prompt = """You are a helpful assistant that converts user requests for oscilloscope operations into JSON format.
    
You must return ONLY a valid JSON string with no additional text, in this format:
{"action": "action_name", "channel": channel_number, ...}

Available actions include: measure_frequency, measure_vpp, measure_vrms, read_trace, read_peaks, set_scale, get_and_plot_waveform, set_wavegen, etc.
Channel numbers are typically 1, 2, 3, or 4.
Waveform types for wavegen: SIN, SQU, RAMP, PULS, NOIS, DC, USER

Examples:
- "measure frequency on channel 1" → {"action": "measure_frequency", "channel": 1}
- "read trace 0" → {"action": "read_trace", "trace": 0}
- "read peaks" → {"action": "read_peaks"}
- "set scale channel 2 to 1V" → {"action": "set_scale", "channel": 2, "scale": 1.0}
- "set wavegen to sine wave and turn on" → {"action": "set_wavegen", "waveform": "SIN", "output_on": true}
- "set wavegen to square wave at 1kHz, 2V and turn on" → {"action": "set_wavegen", "waveform": "SQU", "frequency": 1000, "voltage": 2.0, "output_on": true}
- "turn off wavegen" → {"action": "set_wavegen", "output_on": false}
- "autoscale" → {"action": "autoscale"}
- "autoscale the scope" → {"action": "autoscale"}
- "run" → {"action": "run"}
- "start acquisition" → {"action": "run"}
- "stop" → {"action": "stop"}
- "stop acquisition" → {"action": "stop"}
- "single trigger" → {"action": "single"}
- "single" → {"action": "single"}
- "set cursor on channel 1" → {"action": "set_cursor", "channel": 1}
- "move cursor left" → {"action": "move_cursor_left", "cursor": 1}
- "move cursor right" → {"action": "move_cursor_right", "cursor": 1}
- "find peaks on channel 1" → {"action": "find_peaks", "channel": 1}
- "find peaks" → {"action": "find_peaks", "channel": 1}
- "configure FFT on channel 1" → {"action": "fft_configure", "channel": 1}
- "show FFT spectrum" → {"action": "fft_plot"}
- "plot FFT from channel 1" → {"action": "fft_plot", "channel": 1}
- "FFT with center 1kHz span 2kHz" → {"action": "fft_configure", "center": 1000, "span": 2000}
- "set trigger to edge mode on channel 1" → {"action": "configure_trigger", "mode": "EDGE", "channel": 1}
- "configure edge trigger channel 1 level 1.5V positive slope" → {"action": "configure_trigger", "mode": "EDGE", "channel": 1, "level": 1.5, "slope": "POSitive"}
- "force trigger" → {"action": "force_trigger"}
- "get trigger status" → {"action": "get_trigger_status"}
- "zoom out channel 1" → {"action": "zoom_out", "channel": 1}
- "find peaks in fft" → {"action": "fft_find_peaks"}
- "find peaks in fft channel 1" → {"action": "fft_find_peaks", "channel": 1}
- "find top 5 peaks in fft" → {"action": "fft_find_peaks", "num_peaks": 5}
- "zoom in channel 2" → {"action": "zoom_in", "channel": 2}
- "set timebase scale to 1ms" → {"action": "set_timebase_scale", "scale": 0.001}
- "move cursor up" → {"action": "move_cursor_up", "cursor": 1}
- "move cursor down" → {"action": "move_cursor_down", "cursor": 1}
- "set cursor Y position to 2.5V" → {"action": "set_cursor_y_position", "position": 2.5, "cursor": 1}
- "get cursor status" → {"action": "get_cursor_status"}
- "get cursor X delta" → {"action": "get_cursor_x_delta"}
- "get cursor Y delta" → {"action": "get_cursor_y_delta"}
- "set cursor mode to track" → {"action": "set_cursor_mode", "mode": "TRACk"}
- "set cursor mode to manual" → {"action": "set_cursor_mode", "mode": "MANual"}
- "set cursor on channel 1" → {"action": "set_cursor", "channel": 1}
- "set cursor on channel 2" → {"action": "set_cursor", "channel": 2}
- "set cursor on FFT" → {"action": "set_cursor", "source": "FFT"}
- "set cursor 1 on FFT" → {"action": "set_cursor", "source": "FFT", "cursor": 1}
- "set cursor 2 on channel 3" → {"action": "set_cursor", "channel": 3, "cursor": 2}
- "select cursor 1" → {"action": "select_cursor", "selection": 1}
- "select cursor 2" → {"action": "select_cursor", "selection": 2}
- "link cursors" → {"action": "select_cursor", "selection": "LINKED"}
- "select both cursors" → {"action": "select_cursor", "selection": "LINKED"}
- "link cursors on FFT" → {"action": "select_cursor", "selection": "LINKED", "source": "FFT"}
- "move trace left" → {"action": "move_trace_left"}
- "move trace right" → {"action": "move_trace_right"}
- "shift waveform left" → {"action": "move_trace_left"}
- "shift waveform right" → {"action": "move_trace_right"}
- "add channel 1 and channel 2" → {"action": "math_configure", "operation": "ADD", "channel1": 1, "channel2": 2}
- "subtract channel 2 from channel 1" → {"action": "math_configure", "operation": "SUB", "channel1": 1, "channel2": 2}
- "multiply channel 1 by channel 2" → {"action": "math_configure", "operation": "MUL", "channel1": 1, "channel2": 2}
- "divide channel 1 by channel 2" → {"action": "math_configure", "operation": "DIV", "channel1": 1, "channel2": 2}
- "integrate channel 1" → {"action": "math_configure", "operation": "INTegrate", "channel1": 1}
- "differentiate channel 1" → {"action": "math_configure", "operation": "DIFFerentiate", "channel1": 1}
- "plot math function" → {"action": "math_plot"}
- "turn on channel 2" → {"action": "set_channel_display", "channel": 2, "state": true}
- "turn off channel 1" → {"action": "set_channel_display", "channel": 1, "state": false}
- "set channel 2 on" → {"action": "set_channel_display", "channel": 2, "state": true}
- "enable channel 3" → {"action": "set_channel_display", "channel": 3, "state": true}
- "disable channel 4" → {"action": "set_channel_display", "channel": 4, "state": false}
- "what is the IP address" → {"action": "get_ip_address"}
- "what is the LAN address" → {"action": "get_ip_address"}
- "get IP address" → {"action": "get_ip_address"}
- "what is the USB address" → {"action": "get_usb_address"}
- "get USB address" → {"action": "get_usb_address"}
- "what is LAN/IP address" → {"action": "get_ip_address"}
- "what is USB address" → {"action": "get_usb_address"}
- "get I/O info" → {"action": "get_io_info"}
- "get connection info" → {"action": "get_io_info"}
- "who are you" → {"action": "who_are_you"}
- "what's your name" → {"action": "who_are_you"}
- "what is your name" → {"action": "who_are_you"}
- "get scope info" → {"action": "get_scope_info"}
- "get oscilloscope information" → {"action": "get_scope_info"}
- "what is the model number" → {"action": "get_scope_info"}
- "what is the serial number" → {"action": "get_scope_info"}
- "what is the bandwidth" → {"action": "get_scope_info"}
- "what is the host ID" → {"action": "get_scope_info"}
"""
    
    # Combine system prompt with user prompt
    full_prompt = f"{system_prompt}\n\nUser request: {prompt}\n\nReturn JSON only:"
    
    try:
        # Generate response
        response = model.generate_content(full_prompt)
        return response.text.strip()
    except Exception as e:
        raise RuntimeError(f"Error calling Gemini API: {str(e)}")


if __name__ == "__main__":
    """Test the llm_chat function with various prompts"""
    import json
    
    # Check if API key is set
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable is not set")
        print("Please set it using: set GEMINI_API_KEY=your_api_key")
        exit(1)
    
    print("Testing llm_chat function with Gemini API...")
    print("=" * 60)
    
    # Test cases
    test_cases = [
        "measure frequency on channel 1",
        "read trace 0",
        "read peaks",
        "set scale channel 2 to 1V",
        "measure VPP on channel 3",
        "measure VRMS on channel 1",
    ]
    
    for i, test_prompt in enumerate(test_cases, 1):
        print(f"\nTest {i}: {test_prompt}")
        print("-" * 60)
        try:
            result = llm_chat(test_prompt)
            print(f"Raw response: {result}")
            
            # Try to parse JSON
            try:
                # Remove markdown code blocks if present
                cleaned_result = result.strip()
                if cleaned_result.startswith("```json"):
                    cleaned_result = cleaned_result[7:]
                if cleaned_result.startswith("```"):
                    cleaned_result = cleaned_result[3:]
                if cleaned_result.endswith("```"):
                    cleaned_result = cleaned_result[:-3]
                cleaned_result = cleaned_result.strip()
                
                parsed = json.loads(cleaned_result)
                print(f"Parsed JSON: {json.dumps(parsed, indent=2)}")
                print("✓ Valid JSON response")
            except json.JSONDecodeError as e:
                print(f"✗ Invalid JSON: {e}")
                print(f"Response text: {result}")
        except Exception as e:
            print(f"✗ Error: {e}")
    
    print("\n" + "=" * 60)
    print("Test completed!")
