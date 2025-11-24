# scope_driver.py

import pyvisa
import numpy as np
import matplotlib.pyplot as plt
import time

# Enable interactive mode for non-blocking plots
plt.ion()


class InfiniiVisionScope:
    """
    Minimal driver for Keysight InfiniiVision.
    Extend as needed with more subsystems.
    """

    def __init__(self, visa_resource: str, timeout_ms: int = 5000):
        # Use pyvisa-py backend (pure Python, no external VISA library needed)
        # '@py' tells PyVISA to use the pyvisa-py backend
        try:
            self.rm = pyvisa.ResourceManager('@py')
        except Exception:
            # Fallback to default if @py doesn't work
            self.rm = pyvisa.ResourceManager()
        self.visa_resource = visa_resource  # Store the VISA resource string
        self.inst = self.rm.open_resource(visa_resource)
        self.inst.timeout = timeout_ms

        self.measure = MeasurementAPI(self)
        self.fft = FFTAPI(self)
        self.trigger = TriggerAPI(self)
        self.math = MathAPI(self)

    # ---------- low-level ----------
    def write(self, cmd: str) -> None:
        self.inst.write(cmd)

    def query(self, cmd: str) -> str:
        return self.inst.query(cmd)

    def query_binary(self, cmd: str) -> bytes:
        return self.inst.query_binary_values(cmd, datatype="B", container=bytes)

    # ---------- simple helpers ----------
    def reset(self):
        self.write("*RST")

    def clear(self):
        self.write("*CLS")

    def autoscale(self):
        """Autoscale the oscilloscope to best display all active channels."""
        self.write(":AUToscale")
    
    def set_channel_display(self, channel: int, state: bool):
        """
        Turn channel display on or off.
        
        Args:
            channel: Channel number (1, 2, 3, or 4)
            state: True to turn on (display), False to turn off (hide)
        """
        state_str = "ON" if state else "OFF"
        self.write(f":CHANnel{channel}:DISPlay {state_str}")
    
    def get_channel_display(self, channel: int) -> bool:
        """
        Get channel display state.
        
        Args:
            channel: Channel number (1, 2, 3, or 4)
        
        Returns:
            True if channel is displayed, False if hidden
        """
        result = self.query(f":CHANnel{channel}:DISPlay?").strip()
        return result.upper() == "1" or result.upper() == "ON"
    
    def get_ip_address(self) -> str:
        """
        Get the IP address (LAN address) of the oscilloscope.
        
        Returns:
            IP address string, or None if not available or not using TCP/IP connection
        """
        # Extract IP address from VISA resource string
        # Format: TCPIP0::<IP>::inst0::INSTR or TCPIP::<IP>::INSTR
        if "TCPIP" in self.visa_resource.upper():
            # Parse the VISA resource string
            parts = self.visa_resource.split("::")
            for part in parts:
                # Check if part looks like an IP address (contains dots and numbers)
                if "." in part and any(c.isdigit() for c in part):
                    # Try to validate it's an IP address
                    ip_parts = part.split(".")
                    if len(ip_parts) == 4 and all(p.isdigit() for p in ip_parts):
                        return part
        
        # Try to query the scope directly (if supported)
        try:
            # Some Keysight scopes support querying network settings
            # Try common SCPI commands for network configuration
            ip = self.query(":SYSTem:COMMunicate:LAN:IPADdress?").strip()
            if ip and ip != "":
                return ip
        except:
            pass
        
        return None
    
    def get_usb_address(self) -> str:
        """
        Get the USB address of the oscilloscope.
        
        Returns:
            USB address string (VISA resource format), or None if not using USB connection
        """
        # Extract USB address from VISA resource string
        # Format: USB0::<VID>::<PID>::<SERIAL>::INSTR
        if "USB" in self.visa_resource.upper():
            return self.visa_resource
        
        # Try to query the scope directly (if supported)
        try:
            # Some Keysight scopes support querying USB information
            usb_info = self.query(":SYSTem:USB?").strip()
            if usb_info and usb_info != "":
                return usb_info
        except:
            pass
        
        return None
    
    def get_io_info(self) -> dict:
        """
        Get I/O information including IP address and USB address.
        
        Returns:
            Dictionary with connection information:
            - connection_type: "TCPIP", "USB", "GPIB", or "UNKNOWN"
            - ip_address: IP address if using TCP/IP (None otherwise)
            - usb_address: USB address if using USB (None otherwise)
            - visa_resource: Full VISA resource string
        """
        info = {
            "visa_resource": self.visa_resource,
            "connection_type": "UNKNOWN",
            "ip_address": None,
            "usb_address": None
        }
        
        # Determine connection type and extract addresses
        if "TCPIP" in self.visa_resource.upper():
            info["connection_type"] = "TCPIP"
            info["ip_address"] = self.get_ip_address()
        elif "USB" in self.visa_resource.upper():
            info["connection_type"] = "USB"
            info["usb_address"] = self.get_usb_address()
        elif "GPIB" in self.visa_resource.upper():
            info["connection_type"] = "GPIB"
        
        return info
    
    def get_identification(self) -> dict:
        """
        Get oscilloscope identification information.
        
        Returns:
            Dictionary with identification information:
            - manufacturer: Manufacturer name
            - model: Model number
            - serial_number: Serial number
            - firmware_version: Firmware version
            - full_idn: Full *IDN? response
        """
        try:
            idn_str = self.query("*IDN?").strip()
            # Parse *IDN? response: "Manufacturer,Model,Serial Number,Firmware Version"
            parts = [p.strip() for p in idn_str.split(",")]
            
            info = {
                "full_idn": idn_str,
                "manufacturer": parts[0] if len(parts) > 0 else "Unknown",
                "model": parts[1] if len(parts) > 1 else "Unknown",
                "serial_number": parts[2] if len(parts) > 2 else "Unknown",
                "firmware_version": parts[3] if len(parts) > 3 else "Unknown"
            }
        except Exception as e:
            info = {
                "full_idn": "Error querying identification",
                "manufacturer": "Unknown",
                "model": "Unknown",
                "serial_number": "Unknown",
                "firmware_version": "Unknown",
                "error": str(e)
            }
        
        return info
    
    def get_scope_info(self) -> dict:
        """
        Get comprehensive oscilloscope information including identification and I/O information.
        
        Returns:
            Dictionary with scope information containing:
            - identification: Dictionary with manufacturer, model, serial_number, firmware_version
            - io_info: Dictionary with connection_type, ip_address, usb_address, visa_resource
        """
        info = {
            "identification": self.get_identification(),
            "io_info": self.get_io_info()
        }
        
        return info
    
    def run(self):
        """Start continuous acquisition (run mode)."""
        # Setup trigger monitoring before running
        self.setup_trigger_monitoring()
        self.write(":RUN")
    
    def stop(self):
        """Stop acquisition."""
        self.write(":STOP")
    
    def single(self):
        """Trigger a single acquisition."""
        # Setup trigger monitoring before single trigger
        self.setup_trigger_monitoring()
        self.write(":SINGle")
    
    def is_triggered(self) -> bool:
        """
        Check if the oscilloscope has been triggered (acquisition complete).
        Uses the standard SCPI method: *CLS, *SRE 128, :RUN, then :TER? to check trigger event.
        
        Returns:
            True if triggered (acquisition complete), False if waiting for trigger
        """
        ter_bit_set = None
        try:
            # Method 1: Trigger Event Register (:TER?)
            # Bit 0 = 1 only when a new trigger occurred since the last read.
            ter_raw = self.query(":TER?").strip()
            ter_value = int(ter_raw)
            ter_bit_set = bool(ter_value & 0x01)
            if ter_bit_set:
                return True
        except Exception:
            # Ignore and continue with other methods.
            ter_bit_set = None
        
        try:
            # Method 2: Check status byte for TRG summary bit (bit 7).
            # Only treat it as triggered if the bit is currently set.
            stb_value = int(self.query("*STB?").strip())
            if stb_value & 0x80:
                return True
        except Exception:
            pass
        
        # If neither register reports a trigger, report waiting/false.
        return False
    
    def setup_trigger_monitoring(self):
        """
        Setup trigger event monitoring using standard SCPI method.
        Call this before arming the scope to enable trigger event detection.
        """
        try:
            # Clear previous events
            self.write("*CLS")
            # Enable Trigger Event Register → STB summary bit (bit 7)
            # *SRE 128 enables bit 7 (0x80) in the status byte
            self.write("*SRE 128")
        except Exception as e:
            # If setup fails, continue anyway - monitoring may still work
            pass
    
    def wait_for_trigger(self, timeout: float = 10.0, poll_interval: float = 0.1) -> bool:
        """
        Wait for the oscilloscope to be triggered (acquisition complete).
        
        Args:
            timeout: Maximum time to wait in seconds (default: 10.0)
            poll_interval: Time between status checks in seconds (default: 0.1)
        
        Returns:
            True if triggered within timeout, False if timeout exceeded
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.is_triggered():
                return True
            time.sleep(poll_interval)
        return False
    
    def get_timebase_scale(self) -> float:
        """Get current timebase scale (seconds per division)."""
        return float(self.query(":TIMebase:SCALe?"))
    
    def set_timebase_scale(self, scale: float):
        """
        Set timebase scale (seconds per division).
        
        Args:
            scale: Time scale in seconds per division (larger = zoom out, smaller = zoom in)
        """
        self.write(f":TIMebase:SCALe {scale}")
    
    def get_timebase_range(self) -> float:
        """Get current timebase range (total time span)."""
        return float(self.query(":TIMebase:RANGe?"))
    
    def set_timebase_range(self, range_value: float):
        """
        Set timebase range (total time span).
        
        Args:
            range_value: Total time range in seconds
        """
        self.write(f":TIMebase:RANGe {range_value}")
    
    def get_timebase_position(self) -> float:
        """Get current timebase position (horizontal position)."""
        return float(self.query(":TIMebase:POSition?"))
    
    def set_timebase_position(self, position: float):
        """
        Set timebase position (horizontal position).
        
        Args:
            position: Horizontal position in seconds
        """
        self.write(f":TIMebase:POSition {position}")
    
    def move_trace_left(self, step: float = None):
        """
        Move trace left by decreasing horizontal position (shows earlier time).
        
        Args:
            step: Step size in seconds (if None, uses adaptive step based on timebase scale)
        
        Returns:
            New horizontal position in seconds
        """
        current_pos = self.get_timebase_position()
        if step is None:
            # Use adaptive step based on timebase scale
            try:
                timebase_scale = self.get_timebase_scale()
                step = timebase_scale * 0.1  # 10% of timebase scale (1 division)
            except:
                step = 1e-3  # Default to 1 millisecond
        new_pos = current_pos - step
        self.set_timebase_position(new_pos)
        return new_pos
    
    def move_trace_right(self, step: float = None):
        """
        Move trace right by increasing horizontal position (shows later time).
        
        Args:
            step: Step size in seconds (if None, uses adaptive step based on timebase scale)
        
        Returns:
            New horizontal position in seconds
        """
        current_pos = self.get_timebase_position()
        if step is None:
            # Use adaptive step based on timebase scale
            try:
                timebase_scale = self.get_timebase_scale()
                step = timebase_scale * 0.1  # 10% of timebase scale (1 division)
            except:
                step = 1e-3  # Default to 1 millisecond
        new_pos = current_pos + step
        self.set_timebase_position(new_pos)
        return new_pos
    
    def zoom_out(self, factor: float = 2.0, channel: int = None):
        """
        Zoom out by increasing the timebase scale.
        
        Args:
            factor: Zoom factor (default: 2.0 means double the time scale, showing 2x more time)
            channel: Channel number (optional, for reference - timebase is global)
        
        Returns:
            New timebase scale in seconds per division
        """
        current_scale = self.get_timebase_scale()
        new_scale = current_scale * factor
        self.set_timebase_scale(new_scale)
        
        if channel is not None:
            print(f"Zoomed out channel {channel} by factor {factor}x")
        
        return new_scale
    
    def zoom_in(self, factor: float = 2.0, channel: int = None):
        """
        Zoom in by decreasing the timebase scale.
        
        Args:
            factor: Zoom factor (default: 2.0 means halve the time scale, showing 2x less time)
            channel: Channel number (optional, for reference - timebase is global)
        
        Returns:
            New timebase scale in seconds per division
        """
        current_scale = self.get_timebase_scale()
        new_scale = current_scale / factor
        self.set_timebase_scale(new_scale)
        
        if channel is not None:
            print(f"Zoomed in channel {channel} by factor {factor}x")
        
        return new_scale
    
    def set_cursor_source(self, source, cursor: int = 1):
        """
        Set the source for a cursor.
        
        Args:
            source: Source can be:
                   - Channel number (1, 2, 3, or 4) - will be converted to "CHAN1", "CHAN2", etc.
                   - Source string: "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FFT", "FUNCtion", etc.
            cursor: Cursor number (1 or 2, default: 1)
        """
        # Convert channel number to source string if needed
        if isinstance(source, int):
            source_str = f"CHAN{source}"
        else:
            source_str = str(source).upper()
            # Normalize common variations
            if source_str.startswith("CHAN"):
                source_str = source_str  # Already correct format
            elif source_str in ["FFT", "FUNC", "FUNCTION"]:
                if source_str in ["FUNC", "FUNCTION"]:
                    source_str = "FUNCtion"
                else:
                    source_str = "FFT"
        
        if cursor == 1:
            self.write(f":MARKer:X1Y1source {source_str}")
        elif cursor == 2:
            self.write(f":MARKer:X2Y2source {source_str}")
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def get_cursor_source(self, cursor: int = 1) -> str:
        """
        Get the source channel for a cursor.
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
        
        Returns:
            Source channel string (e.g., "CHAN1")
        """
        if cursor == 1:
            return self.query(":MARKer:X1Y1source?").strip()
        elif cursor == 2:
            return self.query(":MARKer:X2Y2source?").strip()
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def set_cursor_mode(self, mode: str = "MANual"):
        """
        Set cursor mode.
        
        Args:
            mode: "MANual" or "TRACk" (default: "MANual")
        """
        self.write(f":MARKer:MODE {mode.upper()}")
    
    def get_cursor_mode(self) -> str:
        """
        Get cursor mode.
        
        Returns:
            Cursor mode string ("MANual" or "TRACk")
        """
        return self.query(":MARKer:MODE?").strip()
    
    def select_cursor(self, selection, source=None):
        """
        Select cursor(s) for operation.
        
        Args:
            selection: Can be:
                      - 1: Select cursor 1 only
                      - 2: Select cursor 2 only
                      - "LINKED" or "BOTH": Link both cursors (set both to same source)
            source: Optional source to set when selecting. If None, uses current source of cursor 1.
                    Can be channel number (1-4) or source string ("CHAN1", "FFT", etc.)
        
        Returns:
            Dictionary with selection status
        """
        if isinstance(selection, int):
            selection = selection
        elif isinstance(selection, str):
            selection_upper = selection.upper()
            if selection_upper in ["LINKED", "BOTH", "LINK"]:
                selection = "LINKED"
            elif selection_upper == "1" or selection_upper == "ONE":
                selection = 1
            elif selection_upper == "2" or selection_upper == "TWO":
                selection = 2
            else:
                raise ValueError(f"Invalid selection: {selection}. Must be 1, 2, or 'LINKED'/'BOTH'")
        else:
            raise ValueError(f"Invalid selection type: {type(selection)}")
        
        # Determine source to use
        if source is None:
            # Use current source of cursor 1
            source_str = self.get_cursor_source(1)
        else:
            # Convert source to string format
            if isinstance(source, int):
                source_str = f"CHAN{source}"
            else:
                source_str = str(source).upper()
                # Normalize common variations
                if source_str.startswith("CHAN"):
                    source_str = source_str
                elif source_str in ["FFT", "FUNC", "FUNCTION"]:
                    if source_str in ["FUNC", "FUNCTION"]:
                        source_str = "FUNCtion"
                    else:
                        source_str = "FFT"
        
        if selection == 1:
            # Select cursor 1 only
            self.write(f":MARKer:X1Y1source {source_str}")
            return {
                "status": "success",
                "selected": 1,
                "source": source_str,
                "message": f"Cursor 1 selected on {source_str}"
            }
        elif selection == 2:
            # Select cursor 2 only
            self.write(f":MARKer:X2Y2source {source_str}")
            return {
                "status": "success",
                "selected": 2,
                "source": source_str,
                "message": f"Cursor 2 selected on {source_str}"
            }
        elif selection == "LINKED":
            # Link both cursors by setting both to the same source
            self.write(f":MARKer:X1Y1source {source_str}")
            self.write(f":MARKer:X2Y2source {source_str}")
            return {
                "status": "success",
                "selected": "LINKED",
                "source": source_str,
                "message": f"Both cursors linked on {source_str}"
            }
        else:
            raise ValueError(f"Invalid selection: {selection}")
    
    def get_cursor_x_position(self, cursor: int = 1) -> float:
        """
        Get the X position of a cursor.
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
        
        Returns:
            X position in seconds
        """
        if cursor == 1:
            return float(self.query(":MARKer:X1Position?"))
        elif cursor == 2:
            return float(self.query(":MARKer:X2Position?"))
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def set_cursor_x_position(self, position: float, cursor: int = 1):
        """
        Set the X position of a cursor.
        
        Args:
            position: X position in seconds
            cursor: Cursor number (1 or 2, default: 1)
        """
        if cursor == 1:
            self.write(f":MARKer:X1Position {position}")
        elif cursor == 2:
            self.write(f":MARKer:X2Position {position}")
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def move_cursor_left(self, cursor: int = 1, step: float = None):
        """
        Move cursor left (decrease X position).
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
            step: Step size in seconds (if None, uses a small default step)
        
        Returns:
            New X position in seconds
        """
        current_pos = self.get_cursor_x_position(cursor)
        if step is None:
            # Get timebase scale to determine appropriate step
            try:
                timebase_scale = float(self.query(":TIMebase:SCALe?"))
                step = timebase_scale * 0.01  # 1% of timebase scale
            except:
                step = 1e-6  # Default to 1 microsecond
        new_pos = current_pos - step
        self.set_cursor_x_position(new_pos, cursor)
        return new_pos
    
    def move_cursor_right(self, cursor: int = 1, step: float = None):
        """
        Move cursor right (increase X position).
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
            step: Step size in seconds (if None, uses a small default step)
        
        Returns:
            New X position in seconds
        """
        current_pos = self.get_cursor_x_position(cursor)
        if step is None:
            # Get timebase scale to determine appropriate step
            try:
                timebase_scale = float(self.query(":TIMebase:SCALe?"))
                step = timebase_scale * 0.01  # 1% of timebase scale
            except:
                step = 1e-6  # Default to 1 microsecond
        new_pos = current_pos + step
        self.set_cursor_x_position(new_pos, cursor)
        return new_pos
    
    def get_cursor_y_position(self, cursor: int = 1) -> float:
        """
        Get the Y position of a cursor.
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
        
        Returns:
            Y position in volts
        """
        if cursor == 1:
            return float(self.query(":MARKer:Y1Position?"))
        elif cursor == 2:
            return float(self.query(":MARKer:Y2Position?"))
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def set_cursor_y_position(self, position: float, cursor: int = 1):
        """
        Set the Y position of a cursor.
        
        Args:
            position: Y position in volts
            cursor: Cursor number (1 or 2, default: 1)
        """
        if cursor == 1:
            self.write(f":MARKer:Y1Position {position}")
        elif cursor == 2:
            self.write(f":MARKer:Y2Position {position}")
        else:
            raise ValueError("Cursor must be 1 or 2")
    
    def move_cursor_up(self, cursor: int = 1, step: float = None):
        """
        Move cursor up (increase Y position).
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
            step: Step size in volts (if None, uses a small default step)
        
        Returns:
            New Y position in volts
        """
        current_pos = self.get_cursor_y_position(cursor)
        if step is None:
            # Get channel scale to determine appropriate step
            try:
                source = self.get_cursor_source(cursor)
                if source.startswith("CHAN"):
                    channel = int(source.replace("CHAN", ""))
                    channel_scale = float(self.query(f":CHANnel{channel}:SCALe?"))
                    step = channel_scale * 0.01  # 1% of channel scale
                else:
                    step = 0.01  # Default to 10 mV
            except:
                step = 0.01  # Default to 10 mV
        new_pos = current_pos + step
        self.set_cursor_y_position(new_pos, cursor)
        return new_pos
    
    def move_cursor_down(self, cursor: int = 1, step: float = None):
        """
        Move cursor down (decrease Y position).
        
        Args:
            cursor: Cursor number (1 or 2, default: 1)
            step: Step size in volts (if None, uses a small default step)
        
        Returns:
            New Y position in volts
        """
        current_pos = self.get_cursor_y_position(cursor)
        if step is None:
            # Get channel scale to determine appropriate step
            try:
                source = self.get_cursor_source(cursor)
                if source.startswith("CHAN"):
                    channel = int(source.replace("CHAN", ""))
                    channel_scale = float(self.query(f":CHANnel{channel}:SCALe?"))
                    step = channel_scale * 0.01  # 1% of channel scale
                else:
                    step = 0.01  # Default to 10 mV
            except:
                step = 0.01  # Default to 10 mV
        new_pos = current_pos - step
        self.set_cursor_y_position(new_pos, cursor)
        return new_pos
    
    def get_cursor_x_delta(self) -> float:
        """
        Get the X delta (difference between cursor 1 and cursor 2 X positions).
        
        Returns:
            X delta in seconds (X2 - X1)
        """
        return float(self.query(":MARKer:XDELta?"))
    
    def get_cursor_y_delta(self) -> float:
        """
        Get the Y delta (difference between cursor 1 and cursor 2 Y positions).
        
        Returns:
            Y delta in volts (Y2 - Y1)
        """
        return float(self.query(":MARKer:YDELta?"))
    
    def get_cursor_x_units(self) -> str:
        """
        Get the X units for cursor measurements.
        
        Returns:
            X units string (e.g., "s" for seconds)
        """
        return self.query(":MARKer:XUNits?").strip()
    
    def get_cursor_y_units(self) -> str:
        """
        Get the Y units for cursor measurements.
        
        Returns:
            Y units string (e.g., "V" for volts)
        """
        return self.query(":MARKer:YUNits?").strip()
    
    def get_cursor_status(self, cursor: int = None) -> dict:
        """
        Get comprehensive cursor status information.
        
        Args:
            cursor: Cursor number (1 or 2, or None for both)
        
        Returns:
            Dictionary with cursor status information
        """
        if cursor is None:
            # Return status for both cursors
            return {
                "mode": self.get_cursor_mode(),
                "cursor1": {
                    "source": self.get_cursor_source(1),
                    "x_position": self.get_cursor_x_position(1),
                    "y_position": self.get_cursor_y_position(1)
                },
                "cursor2": {
                    "source": self.get_cursor_source(2),
                    "x_position": self.get_cursor_x_position(2),
                    "y_position": self.get_cursor_y_position(2)
                },
                "x_delta": self.get_cursor_x_delta(),
                "y_delta": self.get_cursor_y_delta(),
                "x_units": self.get_cursor_x_units(),
                "y_units": self.get_cursor_y_units()
            }
        else:
            # Return status for specified cursor
            return {
                "mode": self.get_cursor_mode(),
                "cursor": cursor,
                "source": self.get_cursor_source(cursor),
                "x_position": self.get_cursor_x_position(cursor),
                "y_position": self.get_cursor_y_position(cursor),
                "x_units": self.get_cursor_x_units(),
                "y_units": self.get_cursor_y_units()
            }
    
    def find_peaks(self, channel: int, min_height: float = None, min_distance: int = None):
        """
        Find peaks in the waveform data from a channel.
        Uses waveform data to find local maxima.
        
        Args:
            channel: Channel number (1, 2, 3, or 4)
            min_height: Minimum peak height in volts (optional)
            min_distance: Minimum distance between peaks in samples (optional)
        
        Returns:
            Dictionary with peak information: positions, values, times
        """
        # Get waveform data
        self.write(f":WAVeform:SOURce CHAN{channel}")
        self.write(":WAVeform:FORMat WORD")
        self.write(":WAVeform:BYTeorder MSBF")
        
        # Get preamble for scaling
        preamble_str = self.query(":WAVeform:PREamble?")
        preamble = preamble_str.strip().split(',')
        if len(preamble) < 10:
            raise ValueError(f"Invalid preamble format: {preamble_str}")
        
        x_increment = float(preamble[4])
        x_origin = float(preamble[5])
        x_reference = float(preamble[6])
        y_increment = float(preamble[7])
        y_origin = float(preamble[8])
        y_reference = float(preamble[9])
        
        # Get waveform data
        original_timeout = self.inst.timeout
        self.inst.timeout = 10000
        try:
            waveform_data = self.inst.query_binary_values(
                ":WAVeform:DATA?",
                datatype='h',
                container=np.array,
                is_big_endian=True
            )
        finally:
            self.inst.timeout = original_timeout
        
        # Convert to voltage
        voltage = (waveform_data - y_reference) * y_increment + y_origin
        time = (np.arange(len(voltage)) - x_reference) * x_increment + x_origin
        
        # Find peaks using scipy if available, otherwise use simple method
        try:
            from scipy.signal import find_peaks
            # Use scipy's find_peaks
            peak_kwargs = {}
            if min_height is not None:
                peak_kwargs['height'] = min_height
            if min_distance is not None:
                peak_kwargs['distance'] = min_distance
            
            peak_indices, peak_properties = find_peaks(voltage, **peak_kwargs)
        except ImportError:
            # Simple peak finding: local maxima
            peak_indices = []
            for i in range(1, len(voltage) - 1):
                if voltage[i] > voltage[i-1] and voltage[i] > voltage[i+1]:
                    if min_height is None or voltage[i] >= min_height:
                        peak_indices.append(i)
            peak_indices = np.array(peak_indices)
        
        peak_times = time[peak_indices]
        peak_values = voltage[peak_indices]
        
        return {
            "channel": channel,
            "num_peaks": len(peak_indices),
            "peak_times": peak_times.tolist(),
            "peak_values": peak_values.tolist(),
            "peak_indices": peak_indices.tolist()
        }

    def close(self):
        self.inst.close()
        self.rm.close()
    
    def get_and_plot_waveform(self, channel: int, show_plot: bool = True, save_path: str = None):
        """
        Get waveform data from the specified channel and plot it.
        
        Args:
            channel: Channel number (1, 2, 3, or 4)
            show_plot: Whether to display the plot (default: True)
            save_path: Optional path to save the plot (e.g., 'waveform.png')
        
        Returns:
            tuple: (time_array, voltage_array) - Time and voltage arrays
        """
        # Ensure acquisition is complete before reading waveform
        # Wait for acquisition to complete (optional, but recommended)
        try:
            # Check if acquisition is complete
            complete = self.query(":ACQuire:COMPlete?")
            if complete.strip() == "0":
                print("Waiting for acquisition to complete...")
                # Wait for acquisition to complete
                while self.query(":ACQuire:COMPlete?").strip() == "0":
                    time.sleep(0.1)
        except:
            # Some scopes may not support this command, just wait a bit
            time.sleep(0.1)
        
        # Select channel
        self.write(f":WAV:SOUR CHAN{channel}")
        
        # Always use WORD + LSBF on Keysight (LITTLE endian is required!)
        self.write(":WAV:FORM WORD")
        self.write(":WAV:UNSigned 0")   # Signed data
        self.write(":WAV:BIT 16")       # 16-bit data
        self.write(":WAV:BYT LSBF")     # Keysight requires LITTLE endian
        
        # Read preamble AFTER format/source are set
        pre = self.query(":WAV:PRE?").strip().split(",")
        
        if len(pre) < 10:
            raise ValueError(f"Invalid preamble format. Expected 10 values, got {len(pre)}: {pre}")
        
        (
            fmt, wtype, points, count,
            x_inc, x_origin, x_ref,
            y_inc, y_origin, y_ref
        ) = (
            int(pre[0]), int(pre[1]), int(pre[2]), int(pre[3]),
            float(pre[4]), float(pre[5]), float(pre[6]),
            float(pre[7]), float(pre[8]), float(pre[9])
        )
        
        # CRITICAL: Check format from preamble to read correct datatype
        # fmt: 0 = BYTE (8-bit), 1 = WORD (16-bit), 2 = ASCII
        # If scope returns BYTE format but we read as WORD, we get wrong values!
        if fmt == 0:
            # BYTE format - read as 8-bit signed integers
            datatype = 'b'  # signed 8-bit (int8)
            print(f"Warning: Scope returned BYTE format (fmt={fmt}), reading as 8-bit signed integers")
        elif fmt == 1:
            # WORD format - read as 16-bit signed integers
            datatype = 'h'  # signed 16-bit (int16)
        elif fmt == 2:
            # ASCII format - will be handled in exception handler
            datatype = 'h'  # default, but won't be used
        else:
            # Unknown format - default to WORD
            datatype = 'h'
            print(f"Warning: Unknown format {fmt}, assuming WORD format (16-bit)")
        
        # Read binary waveform with correct datatype
        # Increase timeout for large waveforms
        original_timeout = self.inst.timeout
        self.inst.timeout = 10000  # 10 seconds
        
        try:
            raw = self.inst.query_binary_values(
                ":WAV:DATA?",
                datatype=datatype,      # Use correct datatype based on format from preamble
                is_big_endian=False,    # MUST BE LITTLE ENDIAN for Keysight
                container=np.array
            )
        except Exception as e:
            # If binary query fails, try ASCII format as fallback
            print(f"Warning: Binary query failed ({e}), trying ASCII format...")
            self.write(":WAV:FORM ASC")
            pre_ascii = self.query(":WAV:PRE?").strip().split(",")
            if len(pre_ascii) >= 10:
                x_inc = float(pre_ascii[4])
                x_origin = float(pre_ascii[5])
                x_ref = float(pre_ascii[6])
                y_inc = float(pre_ascii[7])
                y_origin = float(pre_ascii[8])
                y_ref = float(pre_ascii[9])
            
            data_str = self.query(":WAV:DATA?")
            raw = np.array([float(x) for x in data_str.strip().split(',') if x.strip()])
            
            # For ASCII format, check if data is already scaled
            if len(pre_ascii) >= 1 and int(pre_ascii[0]) == 2:  # ASCII format - already in voltage
                voltage = raw.astype(np.float64)
                idx = np.arange(len(voltage), dtype=np.float64)
                time_s = (idx - x_ref) * x_inc + x_origin
            else:
                # Apply scaling
                raw = raw.astype(np.float64)
                voltage = (raw - y_ref) * y_inc + y_origin
                idx = np.arange(len(voltage), dtype=np.float64)
                time_s = (idx - x_ref) * x_inc + x_origin
        finally:
            self.inst.timeout = original_timeout
        
        # Convert to volts (if not already converted in ASCII fallback)
        if 'voltage' not in locals():
            raw = raw.astype(np.float64)
            voltage = (raw - y_ref) * y_inc + y_origin
        
        # Build time array (if not already built in ASCII fallback)
        if 'time_s' not in locals():
            idx = np.arange(len(voltage), dtype=np.float64)
            time_s = (idx - x_ref) * x_inc + x_origin
        
        # Plot
        if show_plot:
            fig = plt.figure(figsize=(12, 5))
            plt.plot(time_s, voltage, linewidth=1.5)
            plt.xlabel("Time (s)", fontsize=12)
            plt.ylabel("Voltage (V)", fontsize=12)
            plt.title(f"Channel {channel} Waveform", fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            
            if save_path:
                plt.savefig(save_path, dpi=150, bbox_inches='tight')
                print(f"Plot saved to: {save_path}")
            
            # Non-blocking plot
            plt.show(block=False)
            plt.pause(0.1)
            print("Plot displayed (non-blocking). You can continue entering commands.")
        else:
            # Still create plot for saving even if not showing
            if save_path:
                fig = plt.figure(figsize=(12, 5))
                plt.plot(time_s, voltage, linewidth=1.5)
                plt.xlabel("Time (s)", fontsize=12)
                plt.ylabel("Voltage (V)", fontsize=12)
                plt.title(f"Channel {channel} Waveform", fontsize=14, fontweight='bold')
                plt.grid(True, alpha=0.3)
                plt.tight_layout()
                plt.savefig(save_path, dpi=150, bbox_inches='tight')
                print(f"Plot saved to: {save_path}")
                plt.close(fig)
        
        return time_s, voltage
    
    def set_wavegen_function(self, waveform_type: str):
        """
        Set the waveform generator function type.
        
        Args:
            waveform_type: Waveform type - "SIN", "SQU", "RAMP", "PULS", "NOIS", "DC", "USER"
        """
        valid_types = ["SIN", "SQU", "RAMP", "PULS", "NOIS", "DC", "USER"]
        waveform_upper = waveform_type.upper()
        if waveform_upper not in valid_types:
            raise ValueError(f"Invalid waveform type: {waveform_type}. Valid types: {valid_types}")
        self.write(f":WGEN:FUNCtion {waveform_upper}")
    
    def set_wavegen_output(self, state: bool):
        """
        Turn the waveform generator output on or off.
        
        Args:
            state: True to turn on, False to turn off
        """
        state_str = "ON" if state else "OFF"
        self.write(f":WGEN:OUTPut {state_str}")
    
    def set_wavegen_frequency(self, frequency: float):
        """
        Set the waveform generator frequency.
        
        Args:
            frequency: Frequency in Hz
        """
        self.write(f":WGEN:FREQuency {frequency}")
    
    def set_wavegen_voltage(self, voltage: float):
        """
        Set the waveform generator voltage (amplitude).
        
        Args:
            voltage: Voltage amplitude in volts
        """
        self.write(f":WGEN:VOLTage {voltage}")
    
    def set_wavegen_offset(self, offset: float):
        """
        Set the waveform generator DC offset.
        
        Args:
            offset: DC offset in volts
        """
        self.write(f":WGEN:VOLTage:OFFSet {offset}")
    
    def configure_wavegen(self, waveform_type: str, frequency: float = None, 
                         voltage: float = None, offset: float = None, output_on: bool = True):
        """
        Configure the waveform generator with multiple parameters at once.
        
        Args:
            waveform_type: Waveform type - "SIN", "SQU", "RAMP", "PULS", "NOIS", "DC", "USER"
            frequency: Optional frequency in Hz
            voltage: Optional voltage amplitude in volts
            offset: Optional DC offset in volts
            output_on: Whether to turn output on (default: True)
        """
        self.set_wavegen_function(waveform_type)
        if frequency is not None:
            self.set_wavegen_frequency(frequency)
        if voltage is not None:
            self.set_wavegen_voltage(voltage)
        if offset is not None:
            self.set_wavegen_offset(offset)
        self.set_wavegen_output(output_on)
        
        return {
            "waveform": waveform_type.upper(),
            "frequency": frequency,
            "voltage": voltage,
            "offset": offset,
            "output": "ON" if output_on else "OFF"
        }


class MeasurementAPI:
    """
    High-level measurement interface.
    Usage: scope.measure.frequency("CHAN1")
    """

    def __init__(self, parent: InfiniiVisionScope):
        self.parent = parent

    def frequency(self, source: str) -> float:
        self.parent.write(f":MEASure:FREQuency {source}")
        return float(self.parent.query(":MEASure:FREQuency?"))

    def vpp(self, source: str) -> float:
        self.parent.write(f":MEASure:VPP {source}")
        return float(self.parent.query(":MEASure:VPP?"))

    def vrms(self, source: str) -> float:
        self.parent.write(f":MEASure:VRMS {source}")
        return float(self.parent.query(":MEASure:VRMS?"))


class TriggerAPI:
    """
    Trigger interface for oscilloscope.
    Usage: scope.trigger.set_mode("EDGE")
           scope.trigger.set_source("CHAN1")
           scope.trigger.set_level(1.5)
    """

    def __init__(self, parent: InfiniiVisionScope):
        self.parent = parent

    # ---------- Basic Trigger Commands ----------
    
    def set_mode(self, mode: str):
        """
        Set trigger mode.
        
        Args:
            mode: Trigger mode - "EDGE", "GLITch", "PATTern", "TRANsition", "SHOLd", "TV", etc.
        """
        valid_modes = ["EDGE", "GLITch", "PATTern", "TRANsition", "SHOLd", "TV", "PULSe", "WIDTh"]
        mode_upper = mode.upper()
        if mode_upper not in valid_modes:
            raise ValueError(f"Invalid trigger mode: {mode}. Valid modes: {valid_modes}")
        self.parent.write(f":TRIGger:MODE {mode_upper}")

    def get_mode(self) -> str:
        """Get current trigger mode."""
        return self.parent.query(":TRIGger:MODE?").strip()

    def set_source(self, source: str):
        """
        Set trigger source.
        
        Args:
            source: Trigger source - "CHAN1", "CHAN2", "CHAN3", "CHAN4", "EXT", "LINE", etc.
        """
        self.parent.write(f":TRIGger:SOURce {source}")

    def get_source(self) -> str:
        """Get current trigger source."""
        return self.parent.query(":TRIGger:SOURce?").strip()

    def set_level(self, level: float, channel: int = None):
        """
        Set trigger level.
        
        Args:
            level: Trigger level in volts
            channel: Channel number (1-4). If None, uses current trigger source
        """
        if channel is not None:
            self.parent.write(f":TRIGger:LEVel CHANnel{channel},{level}")
        else:
            self.parent.write(f":TRIGger:LEVel {level}")

    def get_level(self, channel: int = None) -> float:
        """
        Get trigger level.
        
        Args:
            channel: Channel number (1-4). If None, uses current trigger source
        
        Returns:
            Trigger level in volts
        """
        if channel is not None:
            return float(self.parent.query(f":TRIGger:LEVel? CHANnel{channel}"))
        else:
            return float(self.parent.query(":TRIGger:LEVel?"))

    def set_slope(self, slope: str):
        """
        Set trigger slope.
        
        Args:
            slope: Trigger slope - "POSitive", "NEGative", "EITHer", "ALTernate"
        """
        valid_slopes = ["POSitive", "POS", "NEGative", "NEG", "EITHer", "ALTernate", "ALT"]
        slope_upper = slope.upper()
        if slope_upper in ["POS", "POSITIVE"]:
            slope_upper = "POSitive"
        elif slope_upper in ["NEG", "NEGATIVE"]:
            slope_upper = "NEGative"
        elif slope_upper in ["ALT", "ALTERNATE"]:
            slope_upper = "ALTernate"
        elif slope_upper not in valid_slopes:
            raise ValueError(f"Invalid trigger slope: {slope}. Valid slopes: {valid_slopes}")
        self.parent.write(f":TRIGger:SLOPe {slope_upper}")

    def get_slope(self) -> str:
        """Get current trigger slope."""
        return self.parent.query(":TRIGger:SLOPe?").strip()

    def set_sweep(self, sweep: str):
        """
        Set trigger sweep mode.
        
        Args:
            sweep: Sweep mode - "AUTO", "NORMal", "SINGle"
        """
        valid_sweeps = ["AUTO", "NORMal", "NORM", "SINGle", "SING"]
        sweep_upper = sweep.upper()
        if sweep_upper in ["NORM", "NORMAL"]:
            sweep_upper = "NORMal"
        elif sweep_upper in ["SING", "SINGLE"]:
            sweep_upper = "SINGle"
        elif sweep_upper not in valid_sweeps:
            raise ValueError(f"Invalid sweep mode: {sweep}. Valid modes: {valid_sweeps}")
        self.parent.write(f":TRIGger:SWEep {sweep_upper}")

    def get_sweep(self) -> str:
        """Get current trigger sweep mode."""
        return self.parent.query(":TRIGger:SWEep?").strip()

    def set_holdoff(self, holdoff: float):
        """
        Set trigger holdoff time.
        
        Args:
            holdoff: Holdoff time in seconds
        """
        self.parent.write(f":TRIGger:HOLDoff {holdoff}")

    def get_holdoff(self) -> float:
        """Get trigger holdoff time in seconds."""
        return float(self.parent.query(":TRIGger:HOLDoff?"))

    def force_trigger(self):
        """Force a trigger event."""
        self.parent.write(":TRIGger:FORCe")

    def set_hf_reject(self, state: bool):
        """
        Set high frequency reject.
        
        Args:
            state: True to enable HF reject, False to disable
        """
        state_str = "ON" if state else "OFF"
        self.parent.write(f":TRIGger:HFReject {state_str}")

    def get_hf_reject(self) -> bool:
        """Get high frequency reject state."""
        result = self.parent.query(":TRIGger:HFReject?").strip()
        return result.upper() == "1" or result.upper() == "ON"

    def set_nreject(self, state: bool):
        """
        Set noise reject.
        
        Args:
            state: True to enable noise reject, False to disable
        """
        state_str = "ON" if state else "OFF"
        self.parent.write(f":TRIGger:NREJect {state_str}")

    def get_nreject(self) -> bool:
        """Get noise reject state."""
        result = self.parent.query(":TRIGger:NREJect?").strip()
        return result.upper() == "1" or result.upper() == "ON"

    # ---------- Edge Trigger Commands ----------
    
    def edge_set_source(self, source: str):
        """Set edge trigger source."""
        self.parent.write(f":TRIGger:EDGE:SOURce {source}")

    def edge_get_source(self) -> str:
        """Get edge trigger source."""
        return self.parent.query(":TRIGger:EDGE:SOURce?").strip()

    def edge_set_slope(self, slope: str):
        """Set edge trigger slope."""
        self.set_slope(slope)  # Uses main slope command

    def edge_get_slope(self) -> str:
        """Get edge trigger slope."""
        return self.get_slope()

    def edge_set_level(self, level: float, channel: int = None):
        """Set edge trigger level."""
        self.set_level(level, channel)

    def edge_get_level(self, channel: int = None) -> float:
        """Get edge trigger level."""
        return self.get_level(channel)

    # ---------- Glitch Trigger Commands ----------
    
    def glitch_set_source(self, source: str):
        """Set glitch trigger source."""
        self.parent.write(f":TRIGger:GLITch:SOURce {source}")

    def glitch_get_source(self) -> str:
        """Get glitch trigger source."""
        return self.parent.query(":TRIGger:GLITch:SOURce?").strip()

    def glitch_set_polarity(self, polarity: str):
        """
        Set glitch trigger polarity.
        
        Args:
            polarity: "POSitive" or "NEGative"
        """
        valid_polarities = ["POSitive", "POS", "NEGative", "NEG"]
        polarity_upper = polarity.upper()
        if polarity_upper in ["POS", "POSITIVE"]:
            polarity_upper = "POSitive"
        elif polarity_upper in ["NEG", "NEGATIVE"]:
            polarity_upper = "NEGative"
        elif polarity_upper not in valid_polarities:
            raise ValueError(f"Invalid polarity: {polarity}. Valid: {valid_polarities}")
        self.parent.write(f":TRIGger:GLITch:POLarity {polarity_upper}")

    def glitch_get_polarity(self) -> str:
        """Get glitch trigger polarity."""
        return self.parent.query(":TRIGger:GLITch:POLarity?").strip()

    def glitch_set_width(self, width: float):
        """
        Set glitch trigger width.
        
        Args:
            width: Glitch width in seconds
        """
        self.parent.write(f":TRIGger:GLITch:WIDTh {width}")

    def glitch_get_width(self) -> float:
        """Get glitch trigger width in seconds."""
        return float(self.parent.query(":TRIGger:GLITch:WIDTh?"))

    def glitch_set_level(self, level: float):
        """Set glitch trigger level."""
        self.parent.write(f":TRIGger:GLITch:LEVel {level}")

    def glitch_get_level(self) -> float:
        """Get glitch trigger level."""
        return float(self.parent.query(":TRIGger:GLITch:LEVel?"))

    # ---------- Pattern Trigger Commands ----------
    
    def pattern_set_source(self, source: str):
        """Set pattern trigger source."""
        self.parent.write(f":TRIGger:PATTern:SOURce {source}")

    def pattern_get_source(self) -> str:
        """Get pattern trigger source."""
        return self.parent.query(":TRIGger:PATTern:SOURce?").strip()

    def pattern_set_pattern(self, pattern: str):
        """
        Set pattern trigger pattern.
        
        Args:
            pattern: Pattern string (e.g., "HHLH" for high-high-low-high)
        """
        self.parent.write(f":TRIGger:PATTern:PATTern {pattern}")

    def pattern_get_pattern(self) -> str:
        """Get pattern trigger pattern."""
        return self.parent.query(":TRIGger:PATTern:PATTern?").strip()

    def pattern_set_qualifier(self, qualifier: str):
        """
        Set pattern trigger qualifier.
        
        Args:
            qualifier: "LESSthan", "MOREthan", "EQual", "UNEQual", "RANGe", "OUTRange"
        """
        valid_qualifiers = ["LESSthan", "MOREthan", "EQual", "UNEQual", "RANGe", "OUTRange"]
        qualifier_upper = qualifier.upper()
        if qualifier_upper not in valid_qualifiers:
            raise ValueError(f"Invalid qualifier: {qualifier}. Valid: {valid_qualifiers}")
        self.parent.write(f":TRIGger:PATTern:QUALifier {qualifier_upper}")

    def pattern_get_qualifier(self) -> str:
        """Get pattern trigger qualifier."""
        return self.parent.query(":TRIGger:PATTern:QUALifier?").strip()

    # ---------- Transition Trigger Commands ----------
    
    def transition_set_source(self, source: str):
        """Set transition trigger source."""
        self.parent.write(f":TRIGger:TRANsition:SOURce {source}")

    def transition_get_source(self) -> str:
        """Get transition trigger source."""
        return self.parent.query(":TRIGger:TRANsition:SOURce?").strip()

    def transition_set_slope(self, slope: str):
        """
        Set transition trigger slope.
        
        Args:
            slope: "POSitive", "NEGative", "EITHer"
        """
        self.set_slope(slope)

    def transition_get_slope(self) -> str:
        """Get transition trigger slope."""
        return self.get_slope()

    def transition_set_level(self, level: float):
        """Set transition trigger level."""
        self.parent.write(f":TRIGger:TRANsition:LEVel {level}")

    def transition_get_level(self) -> float:
        """Get transition trigger level."""
        return float(self.parent.query(":TRIGger:TRANsition:LEVel?"))

    def transition_set_time(self, time_value: float):
        """
        Set transition trigger time.
        
        Args:
            time_value: Transition time in seconds
        """
        self.parent.write(f":TRIGger:TRANsition:TIME {time_value}")

    def transition_get_time(self) -> float:
        """Get transition trigger time in seconds."""
        return float(self.parent.query(":TRIGger:TRANsition:TIME?"))

    # ---------- Setup/Hold Trigger Commands ----------
    
    def hold_set_clock_source(self, source: str):
        """Set setup/hold trigger clock source."""
        self.parent.write(f":TRIGger:SHOLd:CLOCk:SOURce {source}")

    def hold_get_clock_source(self) -> str:
        """Get setup/hold trigger clock source."""
        return self.parent.query(":TRIGger:SHOLd:CLOCk:SOURce?").strip()

    def hold_set_data_source(self, source: str):
        """Set setup/hold trigger data source."""
        self.parent.write(f":TRIGger:SHOLd:DATA:SOURce {source}")

    def hold_get_data_source(self) -> str:
        """Get setup/hold trigger data source."""
        return self.parent.query(":TRIGger:SHOLd:DATA:SOURce?").strip()

    def hold_set_setup_time(self, time_value: float):
        """
        Set setup time.
        
        Args:
            time_value: Setup time in seconds
        """
        self.parent.write(f":TRIGger:SHOLd:SETup {time_value}")

    def hold_get_setup_time(self) -> float:
        """Get setup time in seconds."""
        return float(self.parent.query(":TRIGger:SHOLd:SETup?"))

    def hold_set_hold_time(self, time_value: float):
        """
        Set hold time.
        
        Args:
            time_value: Hold time in seconds
        """
        self.parent.write(f":TRIGger:SHOLd:HOLD {time_value}")

    def hold_get_hold_time(self) -> float:
        """Get hold time in seconds."""
        return float(self.parent.query(":TRIGger:SHOLd:HOLD?"))

    # ---------- TV Trigger Commands ----------
    
    def tv_set_source(self, source: str):
        """Set TV trigger source."""
        self.parent.write(f":TRIGger:TV:SOURce {source}")

    def tv_get_source(self) -> str:
        """Get TV trigger source."""
        return self.parent.query(":TRIGger:TV:SOURce?").strip()

    def tv_set_standard(self, standard: str):
        """
        Set TV trigger standard.
        
        Args:
            standard: "NTSC", "PAL", "SECAM", etc.
        """
        self.parent.write(f":TRIGger:TV:STANdard {standard.upper()}")

    def tv_get_standard(self) -> str:
        """Get TV trigger standard."""
        return self.parent.query(":TRIGger:TV:STANdard?").strip()

    def tv_set_event(self, event: str):
        """
        Set TV trigger event.
        
        Args:
            event: "FIELd", "LINE", "ODDField", "EVENField", etc.
        """
        self.parent.write(f":TRIGger:TV:EVENt {event.upper()}")

    def tv_get_event(self) -> str:
        """Get TV trigger event."""
        return self.parent.query(":TRIGger:TV:EVENt?").strip()

    # ---------- Configuration Helper ----------
    
    def configure_edge(self, source: str = None, level: float = None, slope: str = None,
                      channel: int = None):
        """
        Configure edge trigger.
        
        Args:
            source: Trigger source (e.g., "CHAN1", "EXT")
            level: Trigger level in volts
            slope: Trigger slope ("POSitive", "NEGative", "EITHer")
            channel: Channel number (1-4) if source is a channel
        
        Returns:
            Dictionary with current edge trigger settings
        """
        # Set mode to EDGE
        self.set_mode("EDGE")
        
        if source is not None:
            if channel is not None:
                source = f"CHAN{channel}"
            self.set_source(source)
        if level is not None:
            self.set_level(level, channel)
        if slope is not None:
            self.set_slope(slope)
        
        return {
            "mode": self.get_mode(),
            "source": self.get_source(),
            "level": self.get_level(channel),
            "slope": self.get_slope()
        }

    def configure_glitch(self, source: str = None, level: float = None, 
                        polarity: str = None, width: float = None):
        """
        Configure glitch trigger.
        
        Args:
            source: Trigger source
            level: Trigger level in volts
            polarity: Polarity ("POSitive", "NEGative")
            width: Glitch width in seconds
        
        Returns:
            Dictionary with current glitch trigger settings
        """
        self.set_mode("GLITch")
        
        if source is not None:
            self.glitch_set_source(source)
        if level is not None:
            self.glitch_set_level(level)
        if polarity is not None:
            self.glitch_set_polarity(polarity)
        if width is not None:
            self.glitch_set_width(width)
        
        return {
            "mode": self.get_mode(),
            "source": self.glitch_get_source(),
            "level": self.glitch_get_level(),
            "polarity": self.glitch_get_polarity(),
            "width": self.glitch_get_width()
        }

    def get_status(self) -> dict:
        """
        Get current trigger status and settings.
        
        Returns:
            Dictionary with all trigger settings and trigger state
        """
        # Get trigger state (triggered or waiting) - with error handling
        try:
            is_triggered = self.parent.is_triggered()
            trigger_state = "TRIGGERED" if is_triggered else "WAITING"
        except Exception as e:
            # If trigger state check fails, set to unknown
            is_triggered = None
            trigger_state = "UNKNOWN"
        
        status_dict = {
            "mode": self.get_mode(),
            "source": self.get_source(),
            "level": self.get_level(),
            "slope": self.get_slope(),
            "sweep": self.get_sweep(),
            "holdoff": self.get_holdoff(),
            "hf_reject": self.get_hf_reject(),
            "nreject": self.get_nreject()
        }
        
        # Only add trigger state if we successfully got it
        if is_triggered is not None:
            status_dict["is_triggered"] = is_triggered
            status_dict["trigger_state"] = trigger_state
        
        return status_dict


class FFTAPI:
    """
    FFT (Fast Fourier Transform) interface.
    Usage: scope.fft.set_source(1)
           scope.fft.set_display(True)
           scope.fft.get_and_plot()
    """

    def __init__(self, parent: InfiniiVisionScope):
        self.parent = parent

    def set_source(self, channel: int):
        """Set FFT source channel."""
        self.parent.write(f":FFT:SOURce1 CHAN{channel}")

    def get_source(self) -> str:
        """Get FFT source channel."""
        return self.parent.query(":FFT:SOURce1?").strip()

    def set_display(self, state: bool):
        """Turn FFT display on or off."""
        state_str = "ON" if state else "OFF"
        self.parent.write(f":FFT:DISPlay {state_str}")

    def get_display(self) -> bool:
        """Get FFT display state."""
        result = self.parent.query(":FFT:DISPlay?").strip()
        return result.upper() == "1" or result.upper() == "ON"

    def set_center(self, frequency: float):
        """Set FFT center frequency in Hz."""
        self.parent.write(f":FFT:CENTer {frequency}")

    def get_center(self) -> float:
        """Get FFT center frequency in Hz."""
        return float(self.parent.query(":FFT:CENTer?"))

    def set_span(self, frequency: float):
        """Set FFT frequency span in Hz."""
        self.parent.write(f":FFT:SPAN {frequency}")

    def get_span(self) -> float:
        """Get FFT frequency span in Hz."""
        return float(self.parent.query(":FFT:SPAN?"))

    def set_range(self, range_value: float):
        """Set FFT vertical range."""
        self.parent.write(f":FFT:RANGe {range_value}")

    def get_range(self) -> float:
        """Get FFT vertical range."""
        return float(self.parent.query(":FFT:RANGe?"))

    def set_scale(self, scale_value: float):
        """Set FFT vertical scale."""
        self.parent.write(f":FFT:SCALe {scale_value}")

    def get_scale(self) -> float:
        """Get FFT vertical scale."""
        return float(self.parent.query(":FFT:SCALe?"))

    def set_offset(self, offset: float):
        """Set FFT vertical offset."""
        self.parent.write(f":FFT:OFFSet {offset}")

    def get_offset(self) -> float:
        """Get FFT vertical offset."""
        return float(self.parent.query(":FFT:OFFSet?"))

    def set_reference(self, reference: float):
        """Set FFT reference level."""
        self.parent.write(f":FFT:REFerence {reference}")

    def get_reference(self) -> float:
        """Get FFT reference level."""
        return float(self.parent.query(":FFT:REFerence?"))

    def set_vtype(self, vtype: str):
        """
        Set FFT vertical type.
        
        Args:
            vtype: Vertical type - "LINear", "DB", "DBM"
        """
        valid_types = ["LINear", "LIN", "DB", "DBM"]
        vtype_upper = vtype.upper()
        if vtype_upper not in valid_types and vtype_upper not in ["LINEAR", "LINE"]:
            raise ValueError(f"Invalid vertical type: {vtype}. Valid types: {valid_types}")
        if vtype_upper in ["LINEAR", "LINE"]:
            vtype_upper = "LINear"
        self.parent.write(f":FFT:VTYPe {vtype_upper}")

    def get_vtype(self) -> str:
        """Get FFT vertical type."""
        return self.parent.query(":FFT:VTYPe?").strip()

    def set_window(self, window: str):
        """
        Set FFT window function.
        
        Args:
            window: Window type - "RECTangular", "HAMMing", "HANNing", "BLACkman", "FLATtop", "KAISer"
        """
        valid_windows = ["RECTangular", "RECT", "HAMMing", "HANNing", "BLACkman", "FLATtop", "KAISer"]
        window_upper = window.upper()
        if window_upper not in valid_windows and window_upper not in ["RECTANGULAR", "RECTANGLE"]:
            raise ValueError(f"Invalid window type: {window}. Valid types: {valid_windows}")
        if window_upper in ["RECTANGULAR", "RECTANGLE"]:
            window_upper = "RECTangular"
        self.parent.write(f":FFT:WINDow {window_upper}")

    def get_window(self) -> str:
        """Get FFT window function."""
        return self.parent.query(":FFT:WINDow?").strip()

    def get_and_plot(self, channel: int = None, show_plot: bool = True, save_path: str = None,
                     frequency_min_hz: float = None, frequency_max_hz: float = None,
                     magnitude_min: float = None, magnitude_max: float = None):
        """
        Get FFT data and plot it.
        
        Args:
            channel: Channel number (if None, uses current FFT source)
            show_plot: Whether to display the plot (default: True)
            save_path: Optional path to save the plot
            frequency_min_hz: Optional minimum frequency for axis (uses FFT center - span/2 if None)
            frequency_max_hz: Optional maximum frequency for axis (uses FFT center + span/2 if None)
            magnitude_min: Optional minimum magnitude for axis (uses FFT reference - range/2 if None)
            magnitude_max: Optional maximum magnitude for axis (uses FFT reference + range/2 if None)
        
        Returns:
            tuple: (frequency_array, magnitude_array, axis_info) - Frequency and magnitude arrays, and axis info dict
        """
        # Set source if provided
        if channel is not None:
            self.set_source(channel)
        
        # Enable FFT display
        self.set_display(True)
        
        # Get FFT parameters
        center = self.get_center()
        span = self.get_span()
        vtype = self.get_vtype()
        fft_range = self.get_range()
        fft_scale = self.get_scale()
        fft_offset = self.get_offset()
        fft_reference = self.get_reference()
        
        original_waveform_source = None
        try:
            original_waveform_source = self.parent.query(":WAVeform:SOURce?").strip()
        except Exception:
            pass
        
        frequency = None
        magnitude = None
        axis_info = None
        
        try:
            # Get FFT waveform data (FFT is typically displayed as a function)
            # We need to read the FFT function waveform
            self.parent.write(":FUNCtion:SOURce FFT")
            self.parent.write(":WAVeform:SOURce FUNCtion")
            self.parent.write(":WAVeform:FORMat WORD")
            self.parent.write(":WAVeform:BYTeorder MSBF")
            
            # Get preamble
            preamble_str = self.parent.query(":WAVeform:PREamble?")
            preamble = preamble_str.strip().split(',')
            
            if len(preamble) < 10:
                raise ValueError(f"Invalid preamble format: {preamble_str}")
            
            x_increment = float(preamble[4])
            x_origin = float(preamble[5])
            x_reference = float(preamble[6])
            y_increment = float(preamble[7])
            y_origin = float(preamble[8])
            y_reference = float(preamble[9])
            
            # Get waveform data
            original_timeout = self.parent.inst.timeout
            self.parent.inst.timeout = 10000
            
            try:
                waveform_data = self.parent.inst.query_binary_values(
                    ":WAVeform:DATA?",
                    datatype='h',
                    container=np.array,
                    is_big_endian=True
                )
            except Exception as e:
                # Try ASCII format as fallback
                print(f"Warning: Binary query failed ({e}), trying ASCII format...")
                self.parent.write(":WAVeform:FORMat ASCii")
                data_str = self.parent.query(":WAVeform:DATA?")
                waveform_data = np.array([float(x) for x in data_str.strip().split(',') if x.strip()])
            finally:
                self.parent.inst.timeout = original_timeout
            
            # Convert to magnitude
            magnitude = (waveform_data - y_reference) * y_increment + y_origin
            
            # Create frequency array
            # For FFT, x_origin and x_increment represent frequency
            frequency = (np.arange(len(magnitude)) - x_reference) * x_increment + x_origin
            
            # Calculate FFT axis ranges from FFT settings (not from data min/max)
            # Frequency axis: center ± span/2
            if frequency_min_hz is None:
                frequency_min_hz = center - span / 2.0
            if frequency_max_hz is None:
                frequency_max_hz = center + span / 2.0
            
            # Magnitude axis: reference ± range/2 (or use scale-based calculation)
            if magnitude_min is None or magnitude_max is None:
                # Calculate from FFT range and reference
                if "DB" in vtype.upper():
                    if magnitude_min is None:
                        magnitude_min = fft_reference - fft_range / 2.0
                    if magnitude_max is None:
                        magnitude_max = fft_reference + fft_range / 2.0
                else:
                    if magnitude_min is None:
                        magnitude_min = fft_reference - fft_range / 2.0
                    if magnitude_max is None:
                        magnitude_max = fft_reference + fft_range / 2.0
            
            # Store axis information
            axis_info = {
                'frequency_min_hz': frequency_min_hz,
                'frequency_max_hz': frequency_max_hz,
                'magnitude_min': magnitude_min,
                'magnitude_max': magnitude_max,
                'center_hz': center,
                'span_hz': span,
                'range': fft_range,
                'scale': fft_scale,
                'offset': fft_offset,
                'reference': fft_reference,
                'vtype': vtype
            }
            
            # Filter data based on frequency limits if specified
            if frequency_min_hz is not None or frequency_max_hz is not None:
                freq_mask = np.ones(len(frequency), dtype=bool)
                if frequency_min_hz is not None:
                    freq_mask = freq_mask & (frequency >= frequency_min_hz)
                if frequency_max_hz is not None:
                    freq_mask = freq_mask & (frequency <= frequency_max_hz)
                
                frequency_plot = frequency[freq_mask]
                magnitude_plot = magnitude[freq_mask]
            else:
                frequency_plot = frequency
                magnitude_plot = magnitude
            
            # Plot the FFT
            fig = plt.figure(figsize=(12, 6))
            plt.plot(frequency_plot, magnitude_plot, linewidth=1.5)
            plt.xlabel('Frequency (Hz)', fontsize=12)
            
            if "DB" in vtype.upper():
                plt.ylabel('Magnitude (dB)', fontsize=12)
            elif "LIN" in vtype.upper():
                plt.ylabel('Magnitude (Linear)', fontsize=12)
            else:
                plt.ylabel('Magnitude', fontsize=12)
            
            if frequency_min_hz is not None or frequency_max_hz is not None:
                xlim_min = frequency_min_hz if frequency_min_hz is not None else frequency_plot.min()
                xlim_max = frequency_max_hz if frequency_max_hz is not None else frequency_plot.max()
                plt.xlim(xlim_min, xlim_max)
            
            if magnitude_min is not None or magnitude_max is not None:
                ylim_min = magnitude_min if magnitude_min is not None else magnitude_plot.min()
                ylim_max = magnitude_max if magnitude_max is not None else magnitude_plot.max()
                plt.ylim(ylim_min, ylim_max)
            
            source = self.get_source()
            plt.title(f'FFT Spectrum - {source}', fontsize=14, fontweight='bold')
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            
            if save_path:
                plt.savefig(save_path, dpi=150, bbox_inches='tight')
                print(f"Plot saved to: {save_path}")
            
            if show_plot:
                plt.show(block=False)
                plt.pause(0.1)
                print("FFT plot displayed (non-blocking). You can continue entering commands.")
            else:
                plt.close(fig)
        
        finally:
            if original_waveform_source:
                try:
                    self.parent.write(f":WAVeform:SOURce {original_waveform_source}")
                except Exception:
                    pass
            try:
                self.set_center(center)
                self.set_span(span)
            except Exception:
                pass
        
        return frequency, magnitude, axis_info

    def find_peaks(self, channel: int = None, min_height: float = None, 
                   min_distance: int = None, num_peaks: int = None):
        """
        Find peaks in the FFT spectrum.
        
        Args:
            channel: Channel number (if None, uses current FFT source)
            min_height: Minimum peak magnitude (optional, depends on vtype - dB, linear, etc.)
            min_distance: Minimum distance between peaks in frequency bins (optional)
            num_peaks: Maximum number of peaks to return (optional, returns top N peaks)
        
        Returns:
            Dictionary with peak information: frequencies, magnitudes, indices
        """
        # Get FFT data
        frequency, magnitude, axis_info = self.get_and_plot(channel=channel, show_plot=False)
        
        # Find peaks using scipy if available, otherwise use simple method
        try:
            from scipy.signal import find_peaks
            # Use scipy's find_peaks
            peak_kwargs = {}
            if min_height is not None:
                peak_kwargs['height'] = min_height
            if min_distance is not None:
                peak_kwargs['distance'] = min_distance
            
            peak_indices, peak_properties = find_peaks(magnitude, **peak_kwargs)
        except ImportError:
            # Simple peak finding: local maxima
            peak_indices = []
            for i in range(1, len(magnitude) - 1):
                if magnitude[i] > magnitude[i-1] and magnitude[i] > magnitude[i+1]:
                    if min_height is None or magnitude[i] >= min_height:
                        peak_indices.append(i)
            peak_indices = np.array(peak_indices)
        
        # Get peak frequencies and magnitudes
        peak_frequencies = frequency[peak_indices]
        peak_magnitudes = magnitude[peak_indices]
        
        # Sort by magnitude (descending) and limit to num_peaks if specified
        if len(peak_indices) > 0:
            sorted_indices = np.argsort(peak_magnitudes)[::-1]  # Descending order
            if num_peaks is not None and num_peaks > 0:
                sorted_indices = sorted_indices[:num_peaks]
            
            peak_frequencies = peak_frequencies[sorted_indices]
            peak_magnitudes = peak_magnitudes[sorted_indices]
            peak_indices = peak_indices[sorted_indices]
        
        source = self.get_source()
        vtype = self.get_vtype()
        
        return {
            "source": source,
            "channel": channel,
            "num_peaks": len(peak_indices),
            "peak_frequencies_hz": peak_frequencies.tolist(),
            "peak_frequencies_khz": (peak_frequencies / 1000).tolist(),
            "peak_magnitudes": peak_magnitudes.tolist(),
            "peak_indices": peak_indices.tolist(),
            "vtype": vtype,
            "peaks": [
                {
                    "frequency_hz": float(freq),
                    "frequency_khz": float(freq / 1000),
                    "magnitude": float(mag),
                    "index": int(idx)
                }
                for freq, mag, idx in zip(peak_frequencies, peak_magnitudes, peak_indices)
            ]
        }

    def configure(self, channel: int = None, center: float = None, span: float = None,
                  range_value: float = None, scale: float = None, offset: float = None,
                  reference: float = None, vtype: str = None, window: str = None,
                  display: bool = True):
        """
        Configure multiple FFT parameters at once.
        
        Args:
            channel: Source channel number
            center: Center frequency in Hz
            span: Frequency span in Hz
            range_value: Vertical range
            scale: Vertical scale
            offset: Vertical offset
            reference: Reference level
            vtype: Vertical type ("LINear", "DB", "DBM")
            window: Window function
            display: Whether to display FFT
        
        Returns:
            Dictionary with current FFT settings
        """
        if channel is not None:
            self.set_source(channel)
        if center is not None:
            self.set_center(center)
        if span is not None:
            self.set_span(span)
        if range_value is not None:
            self.set_range(range_value)
        if scale is not None:
            self.set_scale(scale)
        if offset is not None:
            self.set_offset(offset)
        if reference is not None:
            self.set_reference(reference)
        if vtype is not None:
            self.set_vtype(vtype)
        if window is not None:
            self.set_window(window)
        self.set_display(display)
        
        return {
            "source": self.get_source(),
            "center_hz": self.get_center(),
            "span_hz": self.get_span(),
            "range": self.get_range(),
            "scale": self.get_scale(),
            "offset": self.get_offset(),
            "reference": self.get_reference(),
            "vtype": self.get_vtype(),
            "window": self.get_window(),
            "display": self.get_display()
        }


class MathAPI:
    """
    Math/Function interface for oscilloscope.
    Usage: scope.math.set_operation("ADD")
           scope.math.set_source1("CHAN1")
           scope.math.set_source2("CHAN2")
           scope.math.set_display(True)
           scope.math.get_and_plot()
    """

    def __init__(self, parent: InfiniiVisionScope):
        self.parent = parent

    def set_operation(self, operation: str):
        """
        Set math function operation.
        
        Args:
            operation: Operation type - "ADD", "SUB", "MUL", "DIV", "FFT", "AVERage", 
                      "INTegrate", "DIFFerentiate", "SQRT", "LOG", "LN", "EXP", 
                      "ABS", "SQUare", "SQRT", etc.
        """
        # Common operations for Keysight scopes
        valid_operations = [
            "ADD", "SUB", "MUL", "DIV", "FFT", "AVERage", "AVG",
            "INTegrate", "INT", "DIFFerentiate", "DIFF",
            "SQRT", "SQUare", "LOG", "LN", "EXP", "ABS",
            "SIN", "COS", "TAN", "ASIN", "ACOS", "ATAN"
        ]
        operation_upper = operation.upper()
        
        # Normalize common aliases
        if operation_upper in ["AVG", "AVERAGE"]:
            operation_upper = "AVERage"
        elif operation_upper in ["INT", "INTEGRATE"]:
            operation_upper = "INTegrate"
        elif operation_upper in ["DIFF", "DIFFERENTIATE"]:
            operation_upper = "DIFFerentiate"
        elif operation_upper in ["SQU", "SQUARE"]:
            operation_upper = "SQUare"
        
        self.parent.write(f":FUNCtion:OPERation {operation_upper}")

    def get_operation(self) -> str:
        """Get current math function operation."""
        return self.parent.query(":FUNCtion:OPERation?").strip()

    def set_source1(self, source: str):
        """
        Set math function source 1.
        
        Args:
            source: Source - "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FUNCtion", "FFT", etc.
        """
        self.parent.write(f":FUNCtion:SOURce1 {source}")

    def get_source1(self) -> str:
        """Get math function source 1."""
        return self.parent.query(":FUNCtion:SOURce1?").strip()

    def set_source2(self, source: str):
        """
        Set math function source 2 (for binary operations like ADD, SUB, MUL, DIV).
        
        Args:
            source: Source - "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FUNCtion", "FFT", etc.
        """
        self.parent.write(f":FUNCtion:SOURce2 {source}")

    def get_source2(self) -> str:
        """Get math function source 2."""
        return self.parent.query(":FUNCtion:SOURce2?").strip()

    def set_source(self, source: str):
        """
        Set math function source (for unary operations like FFT, INTegrate, etc.).
        This is an alias that sets source1.
        
        Args:
            source: Source - "CHAN1", "CHAN2", "CHAN3", "CHAN4", "FUNCtion", "FFT", etc.
        """
        self.set_source1(source)

    def get_source(self) -> str:
        """Get math function source (returns source1)."""
        return self.get_source1()

    def set_display(self, state: bool):
        """Turn math function display on or off."""
        state_str = "ON" if state else "OFF"
        self.parent.write(f":FUNCtion:DISPlay {state_str}")

    def get_display(self) -> bool:
        """Get math function display state."""
        result = self.parent.query(":FUNCtion:DISPlay?").strip()
        return result.upper() == "1" or result.upper() == "ON"

    def set_scale(self, scale_value: float):
        """Set math function vertical scale."""
        self.parent.write(f":FUNCtion:SCALe {scale_value}")

    def get_scale(self) -> float:
        """Get math function vertical scale."""
        return float(self.parent.query(":FUNCtion:SCALe?"))

    def set_offset(self, offset: float):
        """Set math function vertical offset."""
        self.parent.write(f":FUNCtion:OFFSet {offset}")

    def get_offset(self) -> float:
        """Get math function vertical offset."""
        return float(self.parent.query(":FUNCtion:OFFSet?"))

    def set_range(self, range_value: float):
        """Set math function vertical range."""
        self.parent.write(f":FUNCtion:RANGe {range_value}")

    def get_range(self) -> float:
        """Get math function vertical range."""
        return float(self.parent.query(":FUNCtion:RANGe?"))

    def set_reference(self, reference: float):
        """Set math function reference level."""
        self.parent.write(f":FUNCtion:REFerence {reference}")

    def get_reference(self) -> float:
        """Get math function reference level."""
        return float(self.parent.query(":FUNCtion:REFerence?"))

    def set_view(self, view: str):
        """
        Set math function view.
        
        Args:
            view: View type - typically "CHANnel1", "CHANnel2", etc., or "FUNCtion"
        """
        self.parent.write(f":FUNCtion:VIEW {view}")

    def get_view(self) -> str:
        """Get math function view."""
        return self.parent.query(":FUNCtion:VIEW?").strip()

    def get_frequency(self) -> float:
        """Get math function frequency (for certain operations)."""
        return float(self.parent.query(":FUNCtion:FREQuency?"))

    def get_and_plot(self, show_plot: bool = True, save_path: str = None):
        """
        Get math function waveform data and plot it.
        
        Args:
            show_plot: Whether to display the plot (default: True)
            save_path: Optional path to save the plot
        
        Returns:
            tuple: (time_array, value_array) - Time and value arrays
        """
        # Enable function display
        self.set_display(True)
        
        # Set waveform source to function
        self.parent.write(":WAVeform:SOURce FUNCtion")
        self.parent.write(":WAVeform:FORMat WORD")
        self.parent.write(":WAVeform:BYTeorder MSBF")
        
        # Get preamble
        preamble_str = self.parent.query(":WAVeform:PREamble?")
        preamble = preamble_str.strip().split(',')
        
        if len(preamble) < 10:
            raise ValueError(f"Invalid preamble format: {preamble_str}")
        
        x_increment = float(preamble[4])
        x_origin = float(preamble[5])
        x_reference = float(preamble[6])
        y_increment = float(preamble[7])
        y_origin = float(preamble[8])
        y_reference = float(preamble[9])
        
        # Get waveform data
        original_timeout = self.parent.inst.timeout
        self.parent.inst.timeout = 10000
        
        try:
            waveform_data = self.parent.inst.query_binary_values(
                ":WAVeform:DATA?",
                datatype='h',
                container=np.array,
                is_big_endian=True
            )
        except Exception as e:
            # Try ASCII format as fallback
            print(f"Warning: Binary query failed ({e}), trying ASCII format...")
            self.parent.write(":WAVeform:FORMat ASCii")
            preamble_str_ascii = self.parent.query(":WAVeform:PREamble?")
            preamble_ascii = preamble_str_ascii.strip().split(',')
            if len(preamble_ascii) >= 10:
                y_increment = float(preamble_ascii[7])
                y_origin = float(preamble_ascii[8])
                y_reference = float(preamble_ascii[9])
                x_increment = float(preamble_ascii[4])
                x_origin = float(preamble_ascii[5])
                x_reference = float(preamble_ascii[6])
            
            data_str = self.parent.query(":WAVeform:DATA?")
            waveform_data = np.array([float(x) for x in data_str.strip().split(',') if x.strip()])
            
            # Check if ASCII format returns pre-scaled values
            if len(preamble_ascii) >= 1 and int(preamble_ascii[0]) == 2:  # ASCII format
                values = np.asarray(waveform_data, dtype=np.float64)
                indices = np.arange(len(values), dtype=np.float64)
                time = (indices - x_reference) * x_increment + x_origin
            else:
                waveform_data = np.asarray(waveform_data, dtype=np.float64)
                values = (waveform_data - y_reference) * y_increment + y_origin
                indices = np.arange(len(values), dtype=np.float64)
                time = (indices - x_reference) * x_increment + x_origin
        finally:
            self.parent.inst.timeout = original_timeout
        
        # Convert raw data to values if not already converted
        if 'values' not in locals():
            waveform_data = np.asarray(waveform_data, dtype=np.float64)
            values = (waveform_data - y_reference) * y_increment + y_origin
            indices = np.arange(len(values), dtype=np.float64)
            time = (indices - x_reference) * x_increment + x_origin
        
        # Get operation type for plot title
        operation = self.get_operation()
        source1 = self.get_source1()
        source2 = self.get_source2()
        
        # Plot the math function
        fig = plt.figure(figsize=(12, 6))
        plt.plot(time * 1e3, values, linewidth=1.5)
        plt.xlabel('Time (ms)', fontsize=12)
        plt.ylabel('Value', fontsize=12)
        
        # Create title based on operation
        if operation.upper() in ["ADD", "SUB", "MUL", "DIV"]:
            title = f'Math Function: {source1} {operation} {source2}'
        else:
            title = f'Math Function: {operation}({source1})'
        
        plt.title(title, fontsize=14, fontweight='bold')
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"Plot saved to: {save_path}")
        
        if show_plot:
            plt.show(block=False)
            plt.pause(0.1)
            print("Math function plot displayed (non-blocking). You can continue entering commands.")
        else:
            plt.close(fig)
        
        return time, values

    def configure(self, operation: str = None, source1: str = None, source2: str = None,
                  scale: float = None, offset: float = None, range_value: float = None,
                  reference: float = None, display: bool = True):
        """
        Configure multiple math function parameters at once.
        
        Args:
            operation: Operation type (e.g., "ADD", "SUB", "FFT", "INTegrate")
            source1: Source 1 (e.g., "CHAN1", "CHAN2")
            source2: Source 2 (for binary operations like ADD, SUB, MUL, DIV)
            scale: Vertical scale
            offset: Vertical offset
            range_value: Vertical range
            reference: Reference level
            display: Whether to display the function
        
        Returns:
            Dictionary with current math function settings
        """
        if operation is not None:
            self.set_operation(operation)
        if source1 is not None:
            self.set_source1(source1)
        if source2 is not None:
            self.set_source2(source2)
        if scale is not None:
            self.set_scale(scale)
        if offset is not None:
            self.set_offset(offset)
        if range_value is not None:
            self.set_range(range_value)
        if reference is not None:
            self.set_reference(reference)
        self.set_display(display)
        
        return {
            "operation": self.get_operation(),
            "source1": self.get_source1(),
            "source2": self.get_source2(),
            "scale": self.get_scale(),
            "offset": self.get_offset(),
            "range": self.get_range(),
            "reference": self.get_reference(),
            "display": self.get_display()
        }


# Test code for get_and_plot_waveform
if __name__ == "__main__":
    import sys
    
    # Default VISA resource string - modify as needed for your scope
    # Common formats:
    # - TCP/IP: "TCPIP::192.168.1.100::INSTR"
    # - USB: "USB0::0x0957::0x1799::MY12345678::INSTR"
    # - GPIB: "GPIB0::1::INSTR"
    DEFAULT_VISA_RESOURCE = "TCPIP0::141.121.238.165::inst0::INSTR"
    
    # Get VISA resource from command line argument or use default
    if len(sys.argv) > 1:
        visa_resource = sys.argv[1]
    else:
        visa_resource = DEFAULT_VISA_RESOURCE
        print(f"Using default VISA resource: {visa_resource}")
        print("To specify a different resource, run: python scope_driver.py <VISA_RESOURCE>")
        print("Example: python scope_driver.py TCPIP::192.168.1.100::INSTR\n")
    
    try:
        # Initialize scope
        print(f"Connecting to scope at {visa_resource}...")
        scope = InfiniiVisionScope(visa_resource, timeout_ms=10000)
        print("Connected successfully!\n")
        
        # Test get_and_plot_waveform on channel 1
        print("Testing get_and_plot_waveform on channel 1...")
        print("-" * 60)
        
        try:
            time_array, voltage_array = scope.get_and_plot_waveform(
                channel=1,
                show_plot=True,
                save_path=None  # Set to a path like "test_waveform.png" to save
            )
            
            print("\n" + "=" * 60)
            print("Test Results:")
            print("=" * 60)
            print(f"Number of points: {len(voltage_array)}")
            print(f"Time range: {time_array[0]:.6f} s to {time_array[-1]:.6f} s")
            print(f"Time span: {(time_array[-1] - time_array[0])*1000:.3f} ms")
            print(f"Voltage range: {voltage_array.min():.6f} V to {voltage_array.max():.6f} V")
            print(f"Voltage peak-to-peak: {voltage_array.max() - voltage_array.min():.6f} V")
            print(f"Voltage mean: {voltage_array.mean():.6f} V")
            print(f"Voltage std dev: {voltage_array.std():.6f} V")
            print("=" * 60)
            print("\nTest completed successfully!")
            print("Plot should be displayed (non-blocking).")
            print("You can close the plot window or continue using the scope.")
            
        except Exception as e:
            print(f"\nError during waveform acquisition: {e}")
            print(f"Error type: {type(e).__name__}")
            import traceback
            traceback.print_exc()
        
        # Keep connection open for a moment to allow plot to display
        print("\nKeeping connection open for 5 seconds...")
        time.sleep(5)
        
        # Close connection
        print("Closing connection...")
        scope.close()
        print("Done!")
        
    except Exception as e:
        print(f"\nError connecting to scope: {e}")
        print(f"Error type: {type(e).__name__}")
        print("\nTroubleshooting tips:")
        print("1. Check that the scope is powered on and connected")
        print("2. Verify the VISA resource string is correct")
        print("3. Ensure pyvisa-py is installed: pip install pyvisa-py")
        print("4. Check network settings if using TCP/IP connection")
        import traceback
        traceback.print_exc()
        sys.exit(1)
