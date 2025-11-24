## KeysightScope – Working Principles

This repository turns a Keysight InfiniiVision oscilloscope into an AI-assisted measurement console. Natural-language (text or voice) commands are translated into SCPI instructions, executed through a robust driver, and plotted without blocking the REPL. A planner wrapper can even break complex requests into human-confirmable steps.

---

### 1. Architecture Overview

| Layer | File(s) | Role |
| --- | --- | --- |
| Instrument Driver | `scope_driver.py` | Creates the VISA session (pyvisa-py backend) and wraps virtually every SCPI command: channel control, measurements, autoscale, waveform acquisition/plotting, FFT/maths, cursors, trigger management (including `:TER?`, `*STB?`, `:ACQuire:COMPlete?`), waveform generator, I/O info, etc. |
| Meta Command Parser (MCP) | `ai_mcp.py` | Defines the JSON schema for LLM actions, engineers the prompt, strips markdown fences, validates outputs, and dispatches to the driver. |
| LLM Backend | `llm_backend.py` | Talks to Google Gemini (`gemini-2.5-flash`) using `GEMINI_API_KEY`, enforcing JSON-only replies. |
| User Interfaces | `main.py`, `main2.py` | `main.py`: interactive REPL + background voice input + automatic trigger-status reporting after single shots. `main2.py`: wrapper that asks Gemini to decompose a high-level goal into step-by-step commands that users review, edit, and execute sequentially. |
| Voice Input Stack | `voice_input_vosk.py`, `voice_input_whisper_vad.py`, `voice_input_whisper.py`, `voice_input_sounddevice.py`, `voice_input.py` | Provides multiple STT backends (Vosk offline real-time, Whisper + VAD continuous, Whisper fixed recordings, Google Speech fallbacks). `main.py` selects the best backend automatically and keeps transcription threads non-blocking. |
| Support Docs & Scripts | `scpi_commands.txt`, `INSTALL_VOSK.md`, `INSTALL_WEBRTCVAD.md`, `VOICE_INPUT_SETUP.md`, `RUN_SCRIPTS_README.md`, `run_main.*`, `change_python_version.*`, `HiPass_Filter_Verification.ipynb`, etc. | SCPI reference extracted from Keysight doc 9018‑07747, environment instructions, launch helpers, verification notebook, and voice model downloads. |

---

### 2. Execution Flow (main.py)

1. **Initialization**
   - Instantiate `InfiniiVisionScope` (default TCPIP resource) and register `atexit` to close matplotlib figures.
   - Build `AIScopeMCP(scope, llm_chat)` so every natural-language request routes through the driver.
   - Detect available voice backend (Vosk → Whisper VAD → Whisper → Google Speech) and configure continuous vs. fixed-duration capture.

2. **Interaction Loop**
   - Text mode: user types commands directly.
   - Voice mode: `VoiceInputThread` listens in the background and pushes `(status, text)` tuples into a queue. The REPL keeps running so users can still type while speech is processed.

3. **LLM + Dispatch**
   - MCP sends the cleaned user request plus schema instructions to Gemini.
   - The JSON response is parsed, validated, and mapped to a `scope_driver` method (e.g., `measure.frequency`, `fft.get_and_plot`, `cursor.set_source`, `trigger.set_level`, `waveform.get_and_plot_waveform`, etc.).
   - Results are printed; plots use `plt.show(block=False)` / `plt.pause(0.1)` so windows stay responsive.

4. **Trigger Monitoring**
   - After `single` acquisitions, `main.py` calls `scope.is_triggered()` (which executes `:TER?`, `*STB?`, fallback to `:ACQuire:COMPlete?`) and optionally `wait_for_trigger()` to report whether the capture completed or timed out.

5. **Cleanup**
   - On exit, voice listeners stop, plots close, and the VISA session terminates cleanly.

---

### 3. Planner Workflow (main2.py)

1. User describes a goal (“show me a spectrum of a 1 MHz sine wave”).
2. Gemini returns an ordered list of actionable steps (enable wavegen, set waveform, configure FFT, plot spectrum, etc.).
3. `main2.py` displays each step, allows edits, and asks for confirmation before executing—giving the user a pause so the scope can respond.
4. Approved steps are passed into the same MCP pipeline used by `main.py`.

---

### 4. Voice Input Principles

1. **Capture Backends**
   - `voice_input_vosk.py`: preferred low-latency offline ASR (`vosk-model-small-en-us-0.15` by default).
   - `voice_input_whisper_vad.py`: Whisper model with `webrtcvad` on 30 ms frames for continuous listening.
   - `voice_input_whisper.py`: fixed-duration Whisper recordings when VAD is unavailable.
   - `voice_input_sounddevice.py` / `voice_input.py`: Google Speech via `sounddevice`/`PyAudio`.

2. **Threading Model**
   - `VoiceInputThread` pushes transcription results/errors into queues while the main loop polls them each iteration.
   - Users can stop listeners (“text” command) or run them indefinitely without blocking the CLI.

3. **Installation Guides**
   - `INSTALL_VOSK.md`, `INSTALL_WEBRTCVAD.md`, and `VOICE_INPUT_SETUP.md` provide OS-specific steps to install dependencies and download models.

---

### 5. Plotting & Measurement Handling

- `scope_driver.py` fetches waveform/FFT data via binary transfers, reads the SCPI preamble, and applies the correct scaling (BYTE vs. WORD, MSB vs. LSB) before plotting.
- Non-blocking matplotlib calls keep plots visible while new commands execute.
- Helper APIs cover autoscale, run/stop/single, zoom, cursor source selection, FFT axis management, waveform generator control, math operations, and I/O introspection.

---

### 6. Extending Functionality

1. **Add New Capabilities**
   - Implement the SCPI logic in `InfiniiVisionScope` (or sub-APIs like MeasurementAPI, FFTAPI, TriggerAPI, MathAPI, CursorAPI, etc.).
   - Register the action in `ai_mcp.py` (schema entry, prompt example, dispatch handler).
   - Optionally update `main2.py`’s planner instructions if the action should appear in multi-step plans.

2. **Customize LLM Behaviour**
   - Modify `llm_backend.py` to switch models or adjust prompts.
   - Tighten validation or add guardrails in `ai_mcp.py`.

3. **Automation & Docs**
   - Use `run_main.bat` / `run_main.ps1` to start `main.py` with environment activation.
   - `HiPass_Filter_Verification.ipynb` demonstrates a repeatable measurement report driven by the scope APIs.

---

### 7. Quick Start

```
conda activate SCOPE
pip install -r requirements.txt
set GEMINI_API_KEY=your_key
python main.py            # interactive REPL with optional voice input
# or
python main2.py           # planner with step-by-step execution
```

Sample natural-language commands:

- “autoscale channel 1”
- “measure vrms on channel 2”
- “turn on wavegen with 1 MHz sine, 1 Vpp”
- “plot FFT of channel 1 from 0 to 5 MHz”
- “set cursor source to FFT and link both cursors”

The MCP and driver translate each request into the correct SCPI sequence, keeping the oscilloscope synchronized with user intent while plots and voice input remain responsive.

