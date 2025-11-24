import sounddevice as sd
import numpy as np
import whisper

model = whisper.load_model("large")  # "tiny" for faster, "large" for best accuracy

def record_audio(seconds=5):
    print("🎤 Speak now...")
    audio = sd.rec(int(seconds * 16000), samplerate=16000, channels=1, dtype='float32')
    sd.wait()
    return np.squeeze(audio)

audio = record_audio()
whisper.save_audio("temp.wav", audio, 16000)

result = model.transcribe("temp.wav")
print("You said:", result["text"])
