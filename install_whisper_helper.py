#!/usr/bin/env python
"""
Helper script to install and verify openai-whisper, sounddevice, and numpy
"""
import subprocess
import sys
import os

def run_command(cmd, description):
    """Run a command and return success status"""
    print(f"\n{description}...")
    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"✓ {description} - Success")
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ {description} - Failed")
        if e.stdout:
            print("STDOUT:", e.stdout)
        if e.stderr:
            print("STDERR:", e.stderr)
        return False

def check_ffmpeg():
    """Check if FFmpeg is installed"""
    print("\nChecking FFmpeg installation...")
    try:
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            print(f"✓ FFmpeg found: {version_line}")
            return True
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.CalledProcessError):
        pass
    
    print("✗ FFmpeg not found")
    print("\nFFmpeg is required for OpenAI Whisper.")
    print("Install it using one of these methods:")
    print("  1. winget install ffmpeg")
    print("  2. choco install ffmpeg")
    print("  3. Download from https://ffmpeg.org/download.html and add to PATH")
    return False

def verify_installation():
    """Verify that all packages are installed correctly"""
    print("\n" + "="*60)
    print("Verifying installation...")
    print("="*60)
    
    packages = {
        "numpy": "import numpy; print(f'NumPy: {numpy.__version__}')",
        "sounddevice": "import sounddevice as sd; print(f'Sounddevice: {sd.__version__}')",
        "whisper": "import whisper; print(f'Whisper: {whisper.__version__}')"
    }
    
    all_ok = True
    for package, test_code in packages.items():
        try:
            result = subprocess.run(
                [sys.executable, "-c", test_code],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                print(f"✓ {package}: {result.stdout.strip()}")
            else:
                print(f"✗ {package}: Import failed")
                if result.stderr:
                    print(f"  Error: {result.stderr.strip()}")
                all_ok = False
        except Exception as e:
            print(f"✗ {package}: {str(e)}")
            all_ok = False
    
    return all_ok

def main():
    print("="*60)
    print("OpenAI Whisper, sounddevice, and numpy Installation Helper")
    print("="*60)
    
    # Check FFmpeg
    ffmpeg_ok = check_ffmpeg()
    if not ffmpeg_ok:
        response = input("\nContinue without FFmpeg? (y/n): ").strip().lower()
        if response != 'y':
            print("Installation cancelled.")
            return
    
    # Upgrade pip first
    print("\n" + "="*60)
    print("Step 1: Upgrading pip...")
    print("="*60)
    run_command(f"{sys.executable} -m pip install --upgrade pip", "Upgrading pip")
    
    # Install packages in order
    print("\n" + "="*60)
    print("Step 2: Installing packages...")
    print("="*60)
    
    packages = [
        ("numpy>=1.20.0", "NumPy"),
        ("sounddevice>=0.4.0", "Sounddevice"),
        ("openai-whisper>=20231117", "OpenAI Whisper")
    ]
    
    all_installed = True
    for package, name in packages:
        if not run_command(f"{sys.executable} -m pip install {package}", f"Installing {name}"):
            all_installed = False
            print(f"\nFailed to install {name}")
            print("You may need to:")
            print("  1. Check your internet connection")
            print("  2. Install Microsoft C++ Build Tools (for compilation)")
            print("  3. Use a different Python version (3.11 or 3.12 recommended)")
            response = input(f"\nContinue with remaining packages? (y/n): ").strip().lower()
            if response != 'y':
                break
    
    # Verify installation
    if all_installed:
        verify_ok = verify_installation()
        if verify_ok:
            print("\n" + "="*60)
            print("✓ All packages installed and verified successfully!")
            print("="*60)
        else:
            print("\n" + "="*60)
            print("⚠ Installation completed but verification failed")
            print("Some packages may not work correctly")
            print("="*60)
    else:
        print("\n" + "="*60)
        print("⚠ Installation incomplete")
        print("Some packages failed to install")
        print("="*60)
        print("\nFor detailed troubleshooting, see INSTALL_WHISPER.md")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInstallation cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        sys.exit(1)

