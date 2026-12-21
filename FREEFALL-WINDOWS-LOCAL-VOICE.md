# Freefall Windows local speech preview

The preview carries upstream's ONNX Runtime and uses multilingual Whisper Small.
Run `freefall-speech-setup.cmd` from the installation folder to fetch the verified
model once (about 250 MB), then close any existing Freefall brain and use
`freefall-local-voice.cmd`. No cloud API key or local speech server is required for
transcription. Normal launch is unchanged. The microphone needs ordinary
permissions. The separate voice launcher is a microphone dry run: it plans but cannot click or type. It uses the planner you configured. The upstream
ONNX conversion is not redistributed in the MSI. Package is an unsigned preview.
