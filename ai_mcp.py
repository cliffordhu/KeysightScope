# ai_mcp.py

import json
from dataclasses import dataclass
from typing import Callable, Dict, Any

from scope_driver import InfiniiVisionScope


@dataclass
class MCPResult:
    raw_json: str
    action: str
    params: Dict[str, Any]
    result: Any


class AIScopeMCP:
    """
    AI-driven Meta Command Parser (MCP) for your scope.

    It does NOT depend on a specific LLM provider.
    You must supply an `llm_chat` callable that takes a prompt string
    and returns a string (the model's reply).
    """

    def __init__(self, scope: InfiniiVisionScope, llm_chat: Callable[[str], str]):
        self.scope = scope
        self.llm_chat = llm_chat

    # -------------------------------------------------------
    # Core entry point
    # -------------------------------------------------------
    def handle(self, user_text: str) -> MCPResult:
        """
        Turn a natural language command into a scope method call.
        """

        prompt = self._build_prompt(user_text)
        llm_reply = self.llm_chat(prompt)

        # Clean the reply - remove markdown code blocks if present
        cleaned_reply = llm_reply.strip()
        if cleaned_reply.startswith("```json"):
            cleaned_reply = cleaned_reply[7:]  # Remove ```json
        elif cleaned_reply.startswith("```"):
            cleaned_reply = cleaned_reply[3:]  # Remove ```
        if cleaned_reply.endswith("```"):
            cleaned_reply = cleaned_reply[:-3]  # Remove trailing ```
        cleaned_reply = cleaned_reply.strip()

        # Expect JSON only in the reply
        try:
            data = json.loads(cleaned_reply)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"LLM did not return valid JSON. Raw reply: {llm_reply}\nCleaned: {cleaned_reply}\nError: {e}") from e

        action = data.get("action")
        params = data

        result = self._dispatch(action, params)

        return MCPResult(
            raw_json=llm_reply,
            action=action,
            params=params,
            result=result,
        )

    # -------------------------------------------------------
    # Prompt engineering
    # -------------------------------------------------------
    def _build_prompt(self, user_text: str) -> str:
        """
        System + user prompt combined into a single string for simplicity.
        For a real API you'd send separate 'system' and 'user' messages.
        """
        system_instructions = """
You are an MCP (Meta Command Parser) for a Keysight oscilloscope.
Your ONLY job is to convert the user's natural language request into a JSON object.

IMPORTANT: Return ONLY the raw JSON object, no markdown code blocks, no explanations, no extra text.
Just the JSON object starting with { and ending with }.

Supported actions and JSON formats:

1) Measure frequency
   - action: "measure_frequency"
   - channel: integer channel number (1-4)
   Example: {"action": "measure_frequency", "channel": 1}

2) Measure peak-to-peak voltage
   - action: "measure_vpp"
   - channel: integer
   Example: {"action": "measure_vpp", "channel": 2}

3) Measure RMS voltage
   - action: "measure_vrms"
   - channel: integer
   Example: {"action": "measure_vrms", "channel": 1}

4) get and plot waveform from channel n
   - action: "get_and_plot_waveform"
   - channel: integer
   Example: {"action": "get_and_plot_waveform", "channel": 1}

5) Set waveform generator function and turn on/off
   - action: "set_wavegen"
   - waveform: string - "SIN", "SQU", "RAMP", "PULS", "NOIS", "DC", "USER" (default: "SIN")
   - frequency: float (optional) - frequency in Hz
   - voltage: float (optional) - voltage amplitude in volts
   - offset: float (optional) - DC offset in volts
   - output_on: boolean (optional) - turn output on/off (default: true)
   Example: {"action": "set_wavegen", "waveform": "SIN", "frequency": 1000, "voltage": 2.5, "output_on": true}
   Example: {"action": "set_wavegen", "waveform": "SQU", "output_on": true}
   Example: {"action": "set_wavegen", "waveform": "SIN", "output_on": false}

6) Autoscale the oscilloscope
   - action: "autoscale"
   - No parameters needed
   Example: {"action": "autoscale"}

7) Run continuous acquisition
   - action: "run"
   - No parameters needed
   Example: {"action": "run"}

8) Stop acquisition
   - action: "stop"
   - No parameters needed
   Example: {"action": "stop"}

9) Single trigger acquisition
   - action: "single"
   - No parameters needed
   Example: {"action": "single"}

10) Set cursor source (channel, FFT, or function)
    - action: "set_cursor"
    - channel: integer channel number (1-4, optional - use this OR source, not both)
    - source: string source (optional - "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FFT", "FUNCtion")
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    Example: {"action": "set_cursor", "channel": 1}
    Example: {"action": "set_cursor", "channel": 2, "cursor": 1}
    Example: {"action": "set_cursor", "source": "FFT", "cursor": 1}
    Example: {"action": "set_cursor", "source": "CHAN1", "cursor": 2}

11) Move cursor left
    - action: "move_cursor_left"
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    - step: float step size in seconds (optional)
    Example: {"action": "move_cursor_left", "cursor": 1}
    Example: {"action": "move_cursor_left", "cursor": 2, "step": 0.001}

12) Move cursor right
    - action: "move_cursor_right"
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    - step: float step size in seconds (optional)
    Example: {"action": "move_cursor_right", "cursor": 1}
    Example: {"action": "move_cursor_right", "cursor": 2, "step": 0.001}

12a) Move cursor up (increase Y position)
    - action: "move_cursor_up"
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    - step: float step size in volts (optional)
    Example: {"action": "move_cursor_up", "cursor": 1}
    Example: {"action": "move_cursor_up", "cursor": 2, "step": 0.1}

12b) Move cursor down (decrease Y position)
    - action: "move_cursor_down"
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    - step: float step size in volts (optional)
    Example: {"action": "move_cursor_down", "cursor": 1}
    Example: {"action": "move_cursor_down", "cursor": 2, "step": 0.1}

12c) Set cursor Y position
    - action: "set_cursor_y_position"
    - position: float - Y position in volts
    - cursor: integer cursor number (1 or 2, optional, default: 1)
    Example: {"action": "set_cursor_y_position", "position": 2.5, "cursor": 1}

12d) Get cursor status (all cursor information)
    - action: "get_cursor_status"
    - cursor: integer cursor number (1 or 2, optional - if not specified, returns both cursors)
    Example: {"action": "get_cursor_status"}
    Example: {"action": "get_cursor_status", "cursor": 1}

12e) Get cursor X delta (time difference between cursors)
    - action: "get_cursor_x_delta"
    - No parameters needed
    Example: {"action": "get_cursor_x_delta"}

12f) Get cursor Y delta (voltage difference between cursors)
    - action: "get_cursor_y_delta"
    - No parameters needed
    Example: {"action": "get_cursor_y_delta"}

12g) Set cursor mode
    - action: "set_cursor_mode"
    - mode: string - "MANual" or "TRACk" (default: "MANual")
    Example: {"action": "set_cursor_mode", "mode": "MANual"}
    Example: {"action": "set_cursor_mode", "mode": "TRACk"}

12h) Select cursor (1, 2, or linked)
    - action: "select_cursor"
    - selection: integer or string - 1, 2, or "LINKED"/"BOTH" to link both cursors
    - source: string or integer (optional) - source to set when selecting (channel number or "CHAN1", "FFT", etc.)
    Example: {"action": "select_cursor", "selection": 1}
    Example: {"action": "select_cursor", "selection": 2}
    Example: {"action": "select_cursor", "selection": "LINKED"}
    Example: {"action": "select_cursor", "selection": 1, "source": "CHAN1"}
    Example: {"action": "select_cursor", "selection": "LINKED", "source": "FFT"}

13) Find peaks in waveform
    - action: "find_peaks"
    - channel: integer channel number (1-4)
    - min_height: float (optional) - minimum peak height in volts
    - min_distance: integer (optional) - minimum distance between peaks in samples
    Example: {"action": "find_peaks", "channel": 1}
    Example: {"action": "find_peaks", "channel": 2, "min_height": 1.0}

14) Configure and display FFT
    - action: "fft_configure"
    - channel: integer channel number (1-4, optional)
    - center: float (optional) - center frequency in Hz
    - span: float (optional) - frequency span in Hz
    - range: float (optional) - vertical range
    - scale: float (optional) - vertical scale
    - offset: float (optional) - vertical offset
    - reference: float (optional) - reference level
    - vtype: string (optional) - vertical type: "LINear", "DB", "DBM"
    - window: string (optional) - window function: "RECTangular", "HAMMing", "HANNing", "BLACkman", "FLATtop", "KAISer"
    - display: boolean (optional) - turn display on/off (default: true)
    Example: {"action": "fft_configure", "channel": 1, "center": 1000, "span": 2000}
    Example: {"action": "fft_configure", "channel": 1, "vtype": "DB", "window": "HAMMing"}

15) Get and plot FFT spectrum
    - action: "fft_plot"
    - channel: integer channel number (1-4, optional - uses current FFT source if not specified)
    - show_plot: boolean (optional) - display plot (default: true)
    - save_path: string (optional) - path to save plot
    - frequency_min_hz: float (optional) - minimum frequency for axis (uses FFT center - span/2 if not specified)
    - frequency_max_hz: float (optional) - maximum frequency for axis (uses FFT center + span/2 if not specified)
    - magnitude_min: float (optional) - minimum magnitude for axis (uses FFT reference - range/2 if not specified)
    - magnitude_max: float (optional) - maximum magnitude for axis (uses FFT reference + range/2 if not specified)
    Example: {"action": "fft_plot", "channel": 1}
    Example: {"action": "fft_plot", "channel": 2, "save_path": "fft_spectrum.png"}
    Example: {"action": "fft_plot", "channel": 1, "frequency_min_hz": 0, "frequency_max_hz": 10000}

15) Find peaks in FFT spectrum
    - action: "fft_find_peaks"
    - channel: integer (optional) - channel number (1-4), uses current FFT source if not specified
    - min_height: float (optional) - minimum peak magnitude (depends on vtype - dB, linear, etc.)
    - min_distance: integer (optional) - minimum distance between peaks in frequency bins
    - num_peaks: integer (optional) - maximum number of peaks to return (returns top N peaks by magnitude)
    Example: {"action": "fft_find_peaks", "channel": 1}
    Example: {"action": "fft_find_peaks", "channel": 2, "num_peaks": 5}
    Example: {"action": "fft_find_peaks", "min_height": -20, "min_distance": 10}

16) Configure trigger
    - action: "configure_trigger"
    - mode: string (optional) - trigger mode: "EDGE", "GLITch", "PATTern", "TRANsition", "SHOLd", "TV"
    - source: string (optional) - trigger source: "CHAN1", "CHAN2", "CHAN3", "CHAN4", "EXT", "LINE"
    - level: float (optional) - trigger level in volts
    - slope: string (optional) - trigger slope: "POSitive", "NEGative", "EITHer"
    - sweep: string (optional) - sweep mode: "AUTO", "NORMal", "SINGle"
    - holdoff: float (optional) - holdoff time in seconds
    - channel: integer (optional) - channel number (1-4) if source is a channel
    Example: {"action": "configure_trigger", "mode": "EDGE", "source": "CHAN1", "level": 1.5, "slope": "POSitive"}
    Example: {"action": "configure_trigger", "mode": "EDGE", "channel": 1, "level": 2.0}
    Example: {"action": "configure_trigger", "sweep": "AUTO"}

17) Force trigger
    - action: "force_trigger"
    - No parameters needed
    Example: {"action": "force_trigger"}

18) Get trigger status
    - action: "get_trigger_status"
    - No parameters needed
    Example: {"action": "get_trigger_status"}

19) Zoom out (increase time scale to show more time)
    - action: "zoom_out"
    - channel: integer channel number (1-4, optional - for reference, timebase is global)
    - factor: float (optional) - zoom factor (default: 2.0, meaning 2x more time shown)
    Example: {"action": "zoom_out", "channel": 1}
    Example: {"action": "zoom_out", "channel": 2, "factor": 3.0}

20) Zoom in (decrease time scale to show less time)
    - action: "zoom_in"
    - channel: integer channel number (1-4, optional - for reference, timebase is global)
    - factor: float (optional) - zoom factor (default: 2.0, meaning 2x less time shown)
    Example: {"action": "zoom_in", "channel": 1}
    Example: {"action": "zoom_in", "channel": 2, "factor": 1.5}

21) Set timebase scale
    - action: "set_timebase_scale"
    - scale: float - time scale in seconds per division
    - channel: integer (optional) - channel number for reference
    Example: {"action": "set_timebase_scale", "scale": 0.001}
    Example: {"action": "set_timebase_scale", "scale": 0.0001, "channel": 1}

22) Move trace left (shift waveform left, shows earlier time)
    - action: "move_trace_left"
    - step: float (optional) - step size in seconds (default: adaptive based on timebase scale)
    Example: {"action": "move_trace_left"}
    Example: {"action": "move_trace_left", "step": 0.001}

23) Move trace right (shift waveform right, shows later time)
    - action: "move_trace_right"
    - step: float (optional) - step size in seconds (default: adaptive based on timebase scale)
    Example: {"action": "move_trace_right"}
    Example: {"action": "move_trace_right", "step": 0.001}

24) Configure math function
    - action: "math_configure"
    - operation: string - operation type: "ADD", "SUB", "MUL", "DIV", "FFT", "AVERage", "INTegrate", "DIFFerentiate", "SQRT", "LOG", "ABS", "SQUare", etc.
    - source1: string (optional) - source 1: "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FUNCtion", "FFT"
    - source2: string (optional) - source 2 (for binary operations like ADD, SUB, MUL, DIV)
    - channel1: integer (optional) - channel number for source1 (1-4)
    - channel2: integer (optional) - channel number for source2 (1-4)
    - scale: float (optional) - vertical scale
    - offset: float (optional) - vertical offset
    - range: float (optional) - vertical range
    - reference: float (optional) - reference level
    - display: boolean (optional) - turn display on/off (default: true)
    Example: {"action": "math_configure", "operation": "ADD", "channel1": 1, "channel2": 2}
    Example: {"action": "math_configure", "operation": "SUB", "source1": "CHAN1", "source2": "CHAN2"}
    Example: {"action": "math_configure", "operation": "FFT", "channel1": 1}
    Example: {"action": "math_configure", "operation": "INTegrate", "channel1": 1}

25) Get and plot math function
    - action: "math_plot"
    - show_plot: boolean (optional) - display plot (default: true)
    - save_path: string (optional) - path to save plot
    Example: {"action": "math_plot"}
    Example: {"action": "math_plot", "save_path": "math_function.png"}

26) Turn channel display on or off
    - action: "set_channel_display"
    - channel: integer channel number (1-4)
    - state: boolean - true to turn on (display), false to turn off (hide)
    Example: {"action": "set_channel_display", "channel": 2, "state": true}
    Example: {"action": "set_channel_display", "channel": 1, "state": false}
    Example: {"action": "set_channel_display", "channel": 2, "state": true}  # Turn on channel 2

27) Get IP address (LAN address)
    - action: "get_ip_address"
    - No parameters needed
    Example: {"action": "get_ip_address"}

28) Get USB address
    - action: "get_usb_address"
    - No parameters needed
    Example: {"action": "get_usb_address"}

29) Get I/O information (IP address, USB address, connection type)
    - action: "get_io_info"
    - No parameters needed
    Example: {"action": "get_io_info"}

30) Get oscilloscope information (who are you, what's your name)
    - action: "get_scope_info" or "who_are_you"
    - No parameters needed
    Returns: Model number, serial number, bandwidth, host ID, manufacturer, firmware version, etc.
    Example: {"action": "get_scope_info"}
    Example: {"action": "who_are_you"}

Rules:
- ALWAYS respond with RAW JSON only, no markdown code blocks (no ```json or ```), no extra text.
- Return ONLY the JSON object: {"action": "...", ...}
- If the user doesn't specify the channel, default to channel 1.
- If the user asks for something unsupported, choose the closest of the above actions.
"""
        return system_instructions + "\n\nUser: " + user_text + "\nJSON:"

    # -------------------------------------------------------
    # Dispatcher: maps actions to actual scope methods
    # -------------------------------------------------------
    def _dispatch(self, action: str, params: Dict[str, Any]) -> Any:
        if not action:
            raise ValueError("No action provided in JSON.")

        channel_num = int(params.get("channel", 1))
        source = f"CHAN{channel_num}"

        if action == "measure_frequency":
            return self.scope.measure.frequency(source)

        if action == "measure_vpp":
            return self.scope.measure.vpp(source)

        if action == "measure_vrms":
            return self.scope.measure.vrms(source)

        if action == "get_and_plot_waveform":
            # Get optional parameters for plotting
            show_plot = params.get("show_plot", True)
            save_path = params.get("save_path", None)
            # Call the waveform function and return a summary
            time, voltage = self.scope.get_and_plot_waveform(
                channel=channel_num,
                show_plot=show_plot,
                save_path=save_path
            )
            # Return summary information
            return {
                "status": "success",
                "channel": channel_num,
                "points": len(voltage),
                "voltage_min": float(voltage.min()),
                "voltage_max": float(voltage.max()),
                "voltage_pp": float(voltage.max() - voltage.min()),
                "time_span_ms": float((time.max() - time.min()) * 1000),
                "plot_saved": save_path if save_path else None
            }

        if action == "set_wavegen":
            # Get waveform parameters
            waveform = params.get("waveform", "SIN").upper()
            frequency = params.get("frequency", None)
            voltage = params.get("voltage", None)
            offset = params.get("offset", None)
            output_on = params.get("output_on", True)
            
            # Configure waveform generator
            result = self.scope.configure_wavegen(
                waveform_type=waveform,
                frequency=frequency,
                voltage=voltage,
                offset=offset,
                output_on=output_on
            )
            return result

        if action == "autoscale":
            self.scope.autoscale()
            return {"status": "success", "message": "Oscilloscope autoscaled"}

        if action == "run":
            self.scope.run()
            return {"status": "success", "message": "Continuous acquisition started"}

        if action == "stop":
            self.scope.stop()
            return {"status": "success", "message": "Acquisition stopped"}

        if action == "single":
            self.scope.single()
            return {"status": "success", "message": "Single trigger initiated"}

        if action == "set_cursor":
            cursor_num = int(params.get("cursor", 1))
            # Support both channel (integer) and source (string) parameters
            if "source" in params:
                source = params.get("source")
                self.scope.set_cursor_source(source, cursor_num)
                return {
                    "status": "success",
                    "message": f"Cursor {cursor_num} set on source {source}",
                    "source": source,
                    "cursor": cursor_num
                }
            else:
                # Use channel parameter (backward compatible)
                self.scope.set_cursor_source(channel_num, cursor_num)
                return {
                    "status": "success",
                    "message": f"Cursor {cursor_num} set on channel {channel_num}",
                    "channel": channel_num,
                    "cursor": cursor_num
                }

        if action == "move_cursor_left":
            cursor_num = int(params.get("cursor", 1))
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_cursor_left(cursor_num, step)
            return {
                "status": "success",
                "message": f"Cursor {cursor_num} moved left",
                "cursor": cursor_num,
                "x_position_seconds": float(new_pos),
                "x_position_ms": float(new_pos * 1000)
            }

        if action == "move_cursor_right":
            cursor_num = int(params.get("cursor", 1))
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_cursor_right(cursor_num, step)
            return {
                "status": "success",
                "message": f"Cursor {cursor_num} moved right",
                "cursor": cursor_num,
                "x_position_seconds": float(new_pos),
                "x_position_ms": float(new_pos * 1000)
            }

        if action == "move_cursor_up":
            cursor_num = int(params.get("cursor", 1))
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_cursor_up(cursor_num, step)
            return {
                "status": "success",
                "message": f"Cursor {cursor_num} moved up",
                "cursor": cursor_num,
                "y_position_volts": float(new_pos)
            }

        if action == "move_cursor_down":
            cursor_num = int(params.get("cursor", 1))
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_cursor_down(cursor_num, step)
            return {
                "status": "success",
                "message": f"Cursor {cursor_num} moved down",
                "cursor": cursor_num,
                "y_position_volts": float(new_pos)
            }

        if action == "set_cursor_y_position":
            cursor_num = int(params.get("cursor", 1))
            position = float(params.get("position"))
            self.scope.set_cursor_y_position(position, cursor_num)
            return {
                "status": "success",
                "message": f"Cursor {cursor_num} Y position set",
                "cursor": cursor_num,
                "y_position_volts": position
            }

        if action == "get_cursor_status":
            cursor_num = params.get("cursor", None)
            if cursor_num is not None:
                cursor_num = int(cursor_num)
            result = self.scope.get_cursor_status(cursor_num)
            return {
                "status": "success",
                "cursor_status": result
            }

        if action == "get_cursor_x_delta":
            delta = self.scope.get_cursor_x_delta()
            return {
                "status": "success",
                "x_delta_seconds": float(delta),
                "x_delta_ms": float(delta * 1000)
            }

        if action == "get_cursor_y_delta":
            delta = self.scope.get_cursor_y_delta()
            return {
                "status": "success",
                "y_delta_volts": float(delta)
            }

        if action == "set_cursor_mode":
            mode = params.get("mode", "MANual").upper()
            self.scope.set_cursor_mode(mode)
            return {
                "status": "success",
                "message": f"Cursor mode set to {mode}",
                "mode": mode
            }

        if action == "select_cursor":
            selection = params.get("selection")
            source = params.get("source", None)
            
            # Convert selection to appropriate format
            if isinstance(selection, str):
                selection = selection.upper()
            elif isinstance(selection, int):
                selection = selection
            
            result = self.scope.select_cursor(selection, source)
            return result

        if action == "find_peaks":
            min_height = params.get("min_height", None)
            min_distance = params.get("min_distance", None)
            if min_height is not None:
                min_height = float(min_height)
            if min_distance is not None:
                min_distance = int(min_distance)
            result = self.scope.find_peaks(channel_num, min_height, min_distance)
            return result

        if action == "fft_configure":
            # Get FFT parameters
            fft_channel = params.get("channel", None)
            center = params.get("center", None)
            span = params.get("span", None)
            range_value = params.get("range", None)
            scale = params.get("scale", None)
            offset = params.get("offset", None)
            reference = params.get("reference", None)
            vtype = params.get("vtype", None)
            window = params.get("window", None)
            display = params.get("display", True)
            
            # Convert types
            if center is not None:
                center = float(center)
            if span is not None:
                span = float(span)
            if range_value is not None:
                range_value = float(range_value)
            if scale is not None:
                scale = float(scale)
            if offset is not None:
                offset = float(offset)
            if reference is not None:
                reference = float(reference)
            
            result = self.scope.fft.configure(
                channel=fft_channel,
                center=center,
                span=span,
                range_value=range_value,
                scale=scale,
                offset=offset,
                reference=reference,
                vtype=vtype,
                window=window,
                display=display
            )
            return result

        if action == "fft_find_peaks":
            fft_channel = params.get("channel", None)
            min_height = params.get("min_height", None)
            min_distance = params.get("min_distance", None)
            num_peaks = params.get("num_peaks", None)
            
            # Convert types
            if min_height is not None:
                min_height = float(min_height)
            if min_distance is not None:
                min_distance = int(min_distance)
            if num_peaks is not None:
                num_peaks = int(num_peaks)
            
            result = self.scope.fft.find_peaks(
                channel=fft_channel,
                min_height=min_height,
                min_distance=min_distance,
                num_peaks=num_peaks
            )
            return result

        if action == "fft_plot":
            fft_channel = params.get("channel", None)
            show_plot = params.get("show_plot", True)
            save_path = params.get("save_path", None)
            
            # Get optional FFT axis parameters
            frequency_min_hz = params.get("frequency_min_hz", None)
            frequency_max_hz = params.get("frequency_max_hz", None)
            magnitude_min = params.get("magnitude_min", None)
            magnitude_max = params.get("magnitude_max", None)
            
            # Convert to float if provided
            if frequency_min_hz is not None:
                frequency_min_hz = float(frequency_min_hz)
            if frequency_max_hz is not None:
                frequency_max_hz = float(frequency_max_hz)
            if magnitude_min is not None:
                magnitude_min = float(magnitude_min)
            if magnitude_max is not None:
                magnitude_max = float(magnitude_max)
            
            # Determine channel to use (default to channel 1 if not specified)
            if fft_channel is None:
                fft_channel = 1
            
            # Set scope to FFT magnitude mode first
            # This ensures the scope is properly configured before reading FFT data
            self.scope.write(":MATH:OPER FFT")                    # Set Math operator to FFT
            self.scope.write(":MATH:FFT:FUNC MAGNITUDE")          # Set FFT function to Magnitude
            self.scope.write(f":MATH:FFT:SOURCE CHAN{fft_channel}")  # Select source channel for FFT
            self.scope.write(":WAV:SOUR MATH")                    # FFT is the MATH waveform
            self.scope.write(":WAV:FORMAT BYTE")                  # Set format to BYTE
            
            # Now call get_and_plot which will read the FFT data
            frequency, magnitude, axis_info = self.scope.fft.get_and_plot(
                channel=fft_channel,
                show_plot=show_plot,
                save_path=save_path,
                frequency_min_hz=frequency_min_hz,
                frequency_max_hz=frequency_max_hz,
                magnitude_min=magnitude_min,
                magnitude_max=magnitude_max
            )
            
            return {
                "status": "success",
                "source": self.scope.fft.get_source(),
                "points": len(magnitude),
                "frequency_min_hz": float(axis_info['frequency_min_hz']),
                "frequency_max_hz": float(axis_info['frequency_max_hz']),
                "magnitude_min": float(axis_info['magnitude_min']),
                "magnitude_max": float(axis_info['magnitude_max']),
                "center_hz": float(axis_info['center_hz']),
                "span_hz": float(axis_info['span_hz']),
                "vtype": axis_info['vtype'],
                "plot_saved": save_path if save_path else None
            }

        if action == "configure_trigger":
            # Get trigger parameters
            mode = params.get("mode", None)
            source = params.get("source", None)
            level = params.get("level", None)
            slope = params.get("slope", None)
            sweep = params.get("sweep", None)
            holdoff = params.get("holdoff", None)
            channel = params.get("channel", None)
            
            # Convert types
            if level is not None:
                level = float(level)
            if holdoff is not None:
                holdoff = float(holdoff)
            
            # Configure based on mode
            if mode and mode.upper() == "EDGE":
                result = self.scope.trigger.configure_edge(
                    source=source,
                    level=level,
                    slope=slope,
                    channel=channel
                )
            elif mode and mode.upper() == "GLITch":
                polarity = params.get("polarity", None)
                width = params.get("width", None)
                if width is not None:
                    width = float(width)
                result = self.scope.trigger.configure_glitch(
                    source=source,
                    level=level,
                    polarity=polarity,
                    width=width
                )
            else:
                # Generic trigger configuration
                if mode is not None:
                    self.scope.trigger.set_mode(mode)
                if source is not None:
                    if channel is not None:
                        source = f"CHAN{channel}"
                    self.scope.trigger.set_source(source)
                elif channel is not None:
                    self.scope.trigger.set_source(f"CHAN{channel}")
                if level is not None:
                    self.scope.trigger.set_level(level, channel)
                if slope is not None:
                    self.scope.trigger.set_slope(slope)
                if sweep is not None:
                    self.scope.trigger.set_sweep(sweep)
                if holdoff is not None:
                    self.scope.trigger.set_holdoff(holdoff)
                
                result = self.scope.trigger.get_status()
            
            return result

        if action == "force_trigger":
            self.scope.trigger.force_trigger()
            return {"status": "success", "message": "Trigger forced"}

        if action == "get_trigger_status":
            return self.scope.trigger.get_status()

        if action == "zoom_out":
            factor = params.get("factor", 2.0)
            if factor is not None:
                factor = float(factor)
            new_scale = self.scope.zoom_out(factor, channel_num if "channel" in params else None)
            return {
                "status": "success",
                "message": f"Zoomed out by factor {factor}x",
                "channel": channel_num if "channel" in params else None,
                "new_scale_sec_per_div": float(new_scale),
                "new_scale_ms_per_div": float(new_scale * 1000)
            }

        if action == "zoom_in":
            factor = params.get("factor", 2.0)
            if factor is not None:
                factor = float(factor)
            new_scale = self.scope.zoom_in(factor, channel_num if "channel" in params else None)
            return {
                "status": "success",
                "message": f"Zoomed in by factor {factor}x",
                "channel": channel_num if "channel" in params else None,
                "new_scale_sec_per_div": float(new_scale),
                "new_scale_ms_per_div": float(new_scale * 1000)
            }

        if action == "set_timebase_scale":
            scale = float(params.get("scale"))
            self.scope.set_timebase_scale(scale)
            return {
                "status": "success",
                "message": f"Timebase scale set to {scale} s/div",
                "scale_sec_per_div": scale,
                "scale_ms_per_div": scale * 1000,
                "channel": channel_num if "channel" in params else None
            }

        if action == "move_trace_left":
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_trace_left(step)
            return {
                "status": "success",
                "message": "Trace moved left",
                "horizontal_position_seconds": float(new_pos),
                "horizontal_position_ms": float(new_pos * 1000)
            }

        if action == "move_trace_right":
            step = params.get("step", None)
            if step is not None:
                step = float(step)
            new_pos = self.scope.move_trace_right(step)
            return {
                "status": "success",
                "message": "Trace moved right",
                "horizontal_position_seconds": float(new_pos),
                "horizontal_position_ms": float(new_pos * 1000)
            }

        if action == "math_configure":
            # Get math function parameters
            operation = params.get("operation", None)
            source1 = params.get("source1", None)
            source2 = params.get("source2", None)
            channel1 = params.get("channel1", None)
            channel2 = params.get("channel2", None)
            scale = params.get("scale", None)
            offset = params.get("offset", None)
            range_value = params.get("range", None)
            reference = params.get("reference", None)
            display = params.get("display", True)
            
            # Convert channel numbers to source strings if provided
            if channel1 is not None:
                source1 = f"CHAN{channel1}"
            if channel2 is not None:
                source2 = f"CHAN{channel2}"
            
            # Convert types
            if scale is not None:
                scale = float(scale)
            if offset is not None:
                offset = float(offset)
            if range_value is not None:
                range_value = float(range_value)
            if reference is not None:
                reference = float(reference)
            
            result = self.scope.math.configure(
                operation=operation,
                source1=source1,
                source2=source2,
                scale=scale,
                offset=offset,
                range_value=range_value,
                reference=reference,
                display=display
            )
            return result

        if action == "math_plot":
            show_plot = params.get("show_plot", True)
            save_path = params.get("save_path", None)
            
            time, values = self.scope.math.get_and_plot(
                show_plot=show_plot,
                save_path=save_path
            )
            
            return {
                "status": "success",
                "operation": self.scope.math.get_operation(),
                "source1": self.scope.math.get_source1(),
                "source2": self.scope.math.get_source2(),
                "points": len(values),
                "value_min": float(values.min()),
                "value_max": float(values.max()),
                "value_pp": float(values.max() - values.min()),
                "time_span_ms": float((time.max() - time.min()) * 1000),
                "plot_saved": save_path if save_path else None
            }

        if action == "set_channel_display":
            channel = int(params.get("channel"))
            state = params.get("state")
            if not isinstance(state, bool):
                # Convert string "true"/"false" to boolean if needed
                if isinstance(state, str):
                    state = state.lower() in ["true", "on", "1", "yes"]
                else:
                    state = bool(state)
            
            self.scope.set_channel_display(channel, state)
            state_str = "ON" if state else "OFF"
            return {
                "status": "success",
                "message": f"Channel {channel} display turned {state_str}",
                "channel": channel,
                "display": state_str
            }

        if action == "get_ip_address":
            ip_address = self.scope.get_ip_address()
            return {
                "status": "success",
                "ip_address": ip_address,
                "message": f"IP address: {ip_address}" if ip_address else "No IP address available (not using TCP/IP connection)"
            }

        if action == "get_usb_address":
            usb_address = self.scope.get_usb_address()
            return {
                "status": "success",
                "usb_address": usb_address,
                "message": f"USB address: {usb_address}" if usb_address else "No USB address available (not using USB connection)"
            }

        if action == "get_io_info":
            io_info = self.scope.get_io_info()
            return {
                "status": "success",
                "io_info": io_info,
                "message": f"Connection type: {io_info['connection_type']}, IP: {io_info['ip_address']}, USB: {io_info['usb_address']}"
            }

        if action == "get_scope_info" or action == "who_are_you":
            scope_info = self.scope.get_scope_info()
            id_info = scope_info.get("identification", {})
            io_info = scope_info.get("io_info", {})
            
            # Build a friendly message
            message_parts = []
            if id_info.get("manufacturer"):
                message_parts.append(f"Manufacturer: {id_info['manufacturer']}")
            if id_info.get("model"):
                message_parts.append(f"Model: {id_info['model']}")
            if id_info.get("serial_number"):
                message_parts.append(f"Serial Number: {id_info['serial_number']}")
            if id_info.get("firmware_version"):
                message_parts.append(f"Firmware: {id_info['firmware_version']}")
            if io_info.get("connection_type"):
                message_parts.append(f"Connection Type: {io_info['connection_type']}")
            if io_info.get("ip_address"):
                message_parts.append(f"IP Address: {io_info['ip_address']}")
            if io_info.get("usb_address"):
                message_parts.append(f"USB Address: {io_info['usb_address']}")
            
            message = "Oscilloscope Information:\n" + "\n".join(message_parts) if message_parts else "Oscilloscope information retrieved"
            
            return {
                "status": "success",
                "scope_info": scope_info,
                "message": message,
                "manufacturer": id_info.get("manufacturer"),
                "model": id_info.get("model"),
                "serial_number": id_info.get("serial_number"),
                "firmware_version": id_info.get("firmware_version"),
                "connection_type": io_info.get("connection_type"),
                "ip_address": io_info.get("ip_address"),
                "usb_address": io_info.get("usb_address")
            }

        raise ValueError(f"Unsupported action: {action}")
