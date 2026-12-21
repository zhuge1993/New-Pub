"""Recognize the repository's fixture in the installed Windows runtime."""
import asyncio
import sys
import wave
import sounddevice  # import PortAudio; no device access in CI
from freefall.audio.local_speech import LocalTranscription, runtime_available

if not runtime_available():
    raise SystemExit("MSI did not bundle the offline engine")
def refuse_network(event, _args):
    if event in {"socket.getaddrinfo", "socket.connect", "socket.sendto"}:
        raise RuntimeError("local speech attempted network access")
# Windows' asyncio first creates an internal loopback wakeup socket.
# Initialize that runtime before rejecting all network in model inference.
with asyncio.Runner() as runner:
    runner.get_loop()
    sys.addaudithook(refuse_network)
    with wave.open(sys.argv[1], "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise SystemExit("expected mono 16-bit PCM fixture")
        text = runner.run(LocalTranscription("whisper:small").transcribe(wav.readframes(wav.getnframes()), wav.getframerate()))
if "stop" not in text.casefold():
    raise SystemExit(f"Expected 'stop' from installed inference; got {text!r}")
print("FREEFALL_INSTALLED_LOCAL_STT_OK")
