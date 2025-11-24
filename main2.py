# main2.py
"""
Wrapper for main.py that uses Gemini LLM to break down complex measurement requests
into step-by-step commands, allowing user review and confirmation before execution.
"""

import os
import json
import re
from scope_driver import InfiniiVisionScope
from ai_mcp import AIScopeMCP
from llm_backend import llm_chat
import matplotlib.pyplot as plt
import atexit

# Try to import voice input (same as main.py)
get_voice_input = None
voice_input_method = None
use_continuous_mode = True

try:
    from voice_input_vosk import get_voice_input, get_voice_input_continuous, ContinuousVoskListener as ContinuousVoiceListener
    voice_input_method = "Vosk (fast, real-time, continuous listening)"
    print("Note: Using Vosk for voice input (fast, real-time transcription)")
except ImportError as e:
    try:
        from voice_input_whisper_vad import get_voice_input, get_voice_input_continuous, ContinuousVoiceListener
        voice_input_method = "Whisper VAD (continuous listening, large model)"
        print("Note: Using OpenAI Whisper with VAD for continuous voice input")
    except ImportError:
        try:
            from voice_input_whisper import get_voice_input
            voice_input_method = "Whisper (large model, fixed duration)"
            use_continuous_mode = False
            print("Note: Using OpenAI Whisper for voice input")
        except ImportError:
            get_voice_input = None
            use_continuous_mode = False


def cleanup():
    """Cleanup function to close all plots when program exits"""
    plt.close('all')


def break_down_request(user_request: str) -> list:
    """
    Use Gemini LLM to break down a complex measurement request into steps.
    
    Args:
        user_request: The user's complex measurement request
        
    Returns:
        List of step dictionaries, each containing:
        - step_number: int
        - description: str
        - command: str (the actual command to execute)
        - explanation: str (why this step is needed)
    """
    system_prompt = """You are an expert oscilloscope measurement assistant. Your task is to break down complex measurement requests into a series of step-by-step commands.

Given a user's measurement request, analyze it and create a list of sequential steps. Each step should:
1. Be a single, executable command
2. Be clear and specific
3. Build upon previous steps
4. Use natural language commands that can be executed by the oscilloscope MCP

Available command categories (use natural language):
- Waveform generation: "set wavegen to sin wave at 1MHz", "turn on wavegen", "turn off wavegen"
- Channel control: "turn on channel 2", "get and plot waveform from channel 1"
- FFT: "configure fft on channel 1", "plot fft spectrum", "find peaks in fft"
- Trigger: "set trigger to edge on channel 1", "set trigger level to 1.5V"
- Measurements: "measure frequency on channel 1", "measure vpp on channel 2"
- Cursors: "set cursor on channel 1", "move cursor left", "find peaks"
- Timebase: "zoom out", "zoom in", "move trace left", "move trace right"
- Math functions: "configure math add channel 1 and channel 2", "plot math function"
- Scope control: "autoscale", "run", "stop", "single trigger"

Return your response as a JSON array of step objects. Each step should have:
- step_number: integer (starting from 1)
- description: string (human-readable description)
- command: string (the actual natural language command text that can be executed)
- explanation: string (brief explanation of why this step is needed)

Example format:
[
  {
    "step_number": 1,
    "description": "Turn on waveform generator",
    "command": "set wavegen to sin wave and turn on",
    "explanation": "Enable the waveform generator output with a sine wave"
  },
  {
    "step_number": 2,
    "description": "Set waveform generator to 1MHz",
    "command": "set wavegen to sin wave at 1MHz",
    "explanation": "Configure the generator to produce a 1MHz sine wave"
  },
  {
    "step_number": 3,
    "description": "Configure FFT on channel 1",
    "command": "configure fft on channel 1",
    "explanation": "Set up FFT analysis on the input channel"
  },
  {
    "step_number": 4,
    "description": "Plot FFT spectrum",
    "command": "plot fft spectrum from channel 1",
    "explanation": "Display the frequency spectrum of the signal"
  }
]

IMPORTANT: Return ONLY valid JSON, no markdown code blocks, no additional text."""

    user_prompt = f"""Break down the following measurement request into step-by-step commands:

"{user_request}"

Return a JSON array of steps. Each step should be executable and build upon the previous ones. Use natural language commands that the oscilloscope can understand."""

    try:
        # llm_chat takes a single prompt string (system + user combined)
        full_prompt = system_prompt + "\n\nUser: " + user_prompt + "\nJSON:"
        response = llm_chat(full_prompt)
        
        # Clean up response (remove markdown code blocks if present)
        response_text = response.strip()
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        elif response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        # Parse JSON
        try:
            steps = json.loads(response_text)
            if not isinstance(steps, list):
                raise ValueError("Response is not a list")
            
            # Validate and normalize steps
            normalized_steps = []
            for i, step in enumerate(steps, 1):
                if isinstance(step, dict):
                    normalized_step = {
                        "step_number": step.get("step_number", i),
                        "description": step.get("description", f"Step {i}"),
                        "command": step.get("command", ""),
                        "explanation": step.get("explanation", "")
                    }
                    normalized_steps.append(normalized_step)
                else:
                    # If step is a string, try to parse it
                    normalized_steps.append({
                        "step_number": i,
                        "description": str(step),
                        "command": str(step),
                        "explanation": ""
                    })
            
            return normalized_steps
            
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON response: {e}")
            print(f"Response was: {response_text[:200]}...")
            # Try to extract JSON from the response
            json_match = re.search(r'\[.*\]', re.DOTALL)
            if json_match:
                try:
                    steps = json.loads(json_match.group(0))
                    return steps
                except:
                    pass
            raise ValueError(f"Could not parse LLM response as JSON: {e}")
            
    except Exception as e:
        print(f"Error breaking down request: {e}")
        import traceback
        traceback.print_exc()
        return []


def display_steps(steps: list):
    """Display the list of steps in a formatted way"""
    print("\n" + "=" * 70)
    print("MEASUREMENT PLAN")
    print("=" * 70)
    for step in steps:
        print(f"\nStep {step['step_number']}: {step['description']}")
        print(f"  Command: {step['command']}")
        if step.get('explanation'):
            print(f"  Why: {step['explanation']}")
    print("\n" + "=" * 70)


def execute_step(step: dict, mcp: AIScopeMCP) -> dict:
    """
    Execute a single step using the MCP handler.
    
    Args:
        step: Step dictionary with 'command' field
        mcp: AIScopeMCP instance
        
    Returns:
        Dictionary with execution results
    """
    command = step.get('command', '')
    if not command:
        return {
            "success": False,
            "error": "No command specified",
            "result": None
        }
    
    try:
        print(f"\n[Executing] {step.get('description', command)}...")
        mcp_result = mcp.handle(command)
        
        return {
            "success": True,
            "action": mcp_result.action,
            "params": mcp_result.params,
            "result": mcp_result.result,
            "raw_json": mcp_result.raw_json
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "result": None
        }


def main():
    """Main function for step-by-step measurement execution"""
    # Register cleanup function
    atexit.register(cleanup)
    
    # Initialize scope and MCP
    scope = InfiniiVisionScope("TCPIP0::141.121.238.165::inst0::INSTR")
    mcp = AIScopeMCP(scope, llm_chat)
    
    print("=" * 70)
    print("STEP-BY-STEP MEASUREMENT ASSISTANT")
    print("=" * 70)
    print("This program uses AI to break down complex measurement requests")
    print("into executable steps, allowing you to review and confirm each step.")
    print()
    print("Input modes:")
    print("  - Type your measurement request (e.g., 'show me a spectrum of a sinwave to 1MHz')")
    if get_voice_input is not None:
        print(f"  - Type 'voice' or 'v' for voice input (using {voice_input_method})")
    print("  - Type 'quit' or 'exit' to exit")
    print()
    
    while True:
        # Get user input
        user_input = input("\nYour request: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() in {"quit", "exit"}:
            break
        
        if user_input.lower() in {"voice", "v"}:
            if get_voice_input is None:
                print("Voice input not available.")
                continue
            print("Recording voice input...")
            try:
                user_input = get_voice_input(duration=5.0)
                print(f"You said: {user_input}")
            except Exception as e:
                print(f"Voice input error: {e}")
                continue
        
        # Break down the request into steps
        print(f"\nAnalyzing request: '{user_input}'...")
        print("Breaking down into steps using AI...")
        
        steps = break_down_request(user_input)
        
        if not steps:
            print("Failed to break down the request. Please try again.")
            continue
        
        # Display the plan
        display_steps(steps)
        
        # Ask user if they want to proceed
        print("\nOptions:")
        print("  - Type 'yes' or 'y' to execute all steps automatically")
        print("  - Type 'step' or 's' to execute step-by-step with confirmation")
        print("  - Type 'edit' or 'e' to modify the plan")
        print("  - Type 'cancel' or 'c' to cancel")
        
        choice = input("\nYour choice: ").strip().lower()
        
        if choice in {"cancel", "c"}:
            print("Cancelled.")
            continue
        
        if choice in {"edit", "e"}:
            # Allow user to edit steps
            print("\nEditing mode - you can modify step commands:")
            for step in steps:
                print(f"\nStep {step['step_number']}: {step['description']}")
                new_command = input(f"  Command (current: '{step['command']}'): ").strip()
                if new_command:
                    step['command'] = new_command
            display_steps(steps)
            choice = input("\nExecute now? (yes/step/cancel): ").strip().lower()
        
        if choice in {"yes", "y"}:
            # Execute all steps automatically
            print("\nExecuting all steps automatically...\n")
            for step in steps:
                result = execute_step(step, mcp)
                if result["success"]:
                    print(f"✓ Step {step['step_number']} completed")
                    print(f"  Action: {result.get('action', 'N/A')}")
                    if result.get('result'):
                        print(f"  Result: {result['result']}")
                else:
                    print(f"✗ Step {step['step_number']} failed: {result.get('error', 'Unknown error')}")
                    # Ask if user wants to continue
                    continue_choice = input("Continue with remaining steps? (yes/no): ").strip().lower()
                    if continue_choice not in {"yes", "y"}:
                        break
                print()  # Blank line between steps
        
        elif choice in {"step", "s"}:
            # Execute step-by-step with confirmation
            print("\nExecuting step-by-step with confirmation...\n")
            for step in steps:
                print(f"\n{'='*70}")
                print(f"Step {step['step_number']} of {len(steps)}")
                print(f"{'='*70}")
                print(f"Description: {step['description']}")
                print(f"Command: {step['command']}")
                if step.get('explanation'):
                    print(f"Explanation: {step['explanation']}")
                print()
                
                # Ask for confirmation
                confirm = input("Execute this step? (yes/no/skip/quit): ").strip().lower()
                
                if confirm in {"quit", "q"}:
                    print("Cancelled by user.")
                    break
                elif confirm in {"skip", "s"}:
                    print("Skipping this step.")
                    continue
                elif confirm in {"yes", "y"}:
                    result = execute_step(step, mcp)
                    if result["success"]:
                        print(f"✓ Step {step['step_number']} completed successfully")
                        print(f"  Action: {result.get('action', 'N/A')}")
                        if result.get('result'):
                            print(f"  Result: {result['result']}")
                    else:
                        print(f"✗ Step {step['step_number']} failed: {result.get('error', 'Unknown error')}")
                        # Ask if user wants to continue
                        continue_choice = input("\nContinue with remaining steps? (yes/no): ").strip().lower()
                        if continue_choice not in {"yes", "y"}:
                            break
                else:
                    print("Skipping this step.")
                    continue
                
                # Pause to allow scope to respond
                input("\nPress Enter to continue to next step...")
        
        else:
            print("Invalid choice. Cancelled.")
    
    scope.close()
    print("\nGoodbye!")


if __name__ == "__main__":
    main()

