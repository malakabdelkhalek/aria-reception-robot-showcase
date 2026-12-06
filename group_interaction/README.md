# ARIA — Group Interaction Module

Standalone mini-project that detects a group, greets known visitors,
and introduces itself to unknown ones one by one.

## Run
```bash
python3 group_main.py
```

## Controls
| Key | Action |
|-----|--------|
| Q | Quit |
| R | Reset session |
| F | Toggle FPS |
| S | Screenshot |

## STT/TTS Stack
| Component | Tool |
|-----------|------|
| Primary STT | Groq Whisper large-v3 |
| Fallback STT | Google Speech Recognition |
| TTS | Microsoft Edge TTS (GuyNeural) |
| Name extraction | Groq llama-3.3-70b |
| Noise reduction | noisereduce library |

## Install
```bash
pip install face-recognition opencv-python edge-tts sounddevice \
            SpeechRecognition pygame fer numpy groq noisereduce
```

## Files
| File | Role |
|------|------|
| group_main.py | Entry point, state machine orchestrator |
| group_detector.py | Face detection + recognition + emotion |
| group_display.py | Pygame display with colored boxes |
| group_voice.py | STT + TTS + name extraction |
| group_state.py | State machine (SCANNING→GREETING→INTRODUCING→LISTENING→DONE) |
