"""
Voice Node — Always listening, no wake word needed
Uses sounddevice instead of pyaudio (stable on Linux)
Automatically shows heard text in GUI chat
"""

import threading
import time
import queue
import numpy as np
import io
import wave

try:
    import sounddevice as sd
    SD_AVAILABLE = True
except ImportError:
    SD_AVAILABLE = False
    print("[VOICE_NODE] Run: pip install sounddevice")

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False
    print("[VOICE_NODE] Run: pip install SpeechRecognition")


class VoiceNode:
    def __init__(self, command_queue, face_recognition_node=None, wake_word_mode=False):
        self.command_queue         = command_queue
        self.face_recognition_node = face_recognition_node
        self.running               = False
        self.gui_node              = None

        self.enabled    = SD_AVAILABLE and SR_AVAILABLE
        self.recognizer = sr.Recognizer() if SR_AVAILABLE else None

        # Recording settings
        self.sample_rate    = 16000
        self.channels       = 1
        self.chunk_duration = 0.5   # seconds per chunk
        self.silence_thresh = 0.012 # amplitude below = silence
        self.silence_limit  = 1.5   # seconds of silence to stop recording
        self.min_speech     = 0.4   # minimum speech seconds needed

        self.last_spoken = 0
        self.cooldown    = 1.5

        print(f"[VOICE_NODE] Initialized — always listening | enabled: {self.enabled}")

    # ── Audio recording ────────────────────────────────────────────────

    def _record_phrase(self):
        """Record until silence detected. Returns numpy array or None."""
        chunk_size   = int(self.sample_rate * self.chunk_duration)
        audio_chunks = []
        silent_time  = 0.0
        speech_time  = 0.0
        started      = False
        wait_time    = 0.0

        try:
            with sd.InputStream(samplerate=self.sample_rate,
                                channels=self.channels,
                                dtype='float32') as stream:
                while self.running:
                    chunk, _ = stream.read(chunk_size)
                    amplitude = float(np.abs(chunk).mean())

                    if amplitude > self.silence_thresh:
                        if not started:
                            started   = True
                            wait_time = 0.0
                            print("[VOICE_NODE] 🗣 Speech detected...")
                        audio_chunks.append(chunk.copy())
                        speech_time += self.chunk_duration
                        silent_time  = 0.0
                    else:
                        if started:
                            audio_chunks.append(chunk.copy())
                            silent_time += self.chunk_duration
                            if silent_time >= self.silence_limit:
                                break
                        else:
                            wait_time += self.chunk_duration
                            if wait_time > 8.0:
                                return None  # nothing heard for 8s

            if speech_time < self.min_speech:
                return None  # too short, probably noise

            return np.concatenate(audio_chunks, axis=0)

        except Exception as e:
            print(f"[VOICE_NODE] Record error: {e}")
            return None

    def _to_wav(self, audio_np):
        """Convert float32 numpy audio to WAV bytes."""
        audio_int16 = (audio_np * 32767).astype(np.int16)
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio_int16.tobytes())
        buf.seek(0)
        return buf.read()

    def _recognize(self, audio_np):
        """Transcribe audio — tries all 4 languages."""
        try:
            wav   = self._to_wav(audio_np)
            audio = sr.AudioData(wav, self.sample_rate, 2)
            # Google picks best language from the list automatically
            text  = self.recognizer.recognize_google(
                audio,
                language='en-US,fr-FR,ar-SA,de-DE'
            )
            return text.strip()
        except sr.UnknownValueError:
            return None
        except sr.RequestError as e:
            print(f"[VOICE_NODE] STT API error: {e}")
            return None
        except Exception as e:
            print(f"[VOICE_NODE] Recognize error: {e}")
            return None

    # ── Process recognized text ────────────────────────────────────────

    def _process(self, text):
        if not text:
            return

        now = time.time()
        if now - self.last_spoken < self.cooldown:
            return
        self.last_spoken = now

        # Ignore pure wake word phrases
        if text.lower().strip() in ('hey aria', 'aria', 'hey', 'area'):
            return

        print(f"[VOICE_NODE] ✅ Heard: '{text}'")

        # Show in GUI chat as USER message (both sides visible)
        if self.gui_node:
            self.gui_node.add_chat_message('USER', text)

        # Send to state manager → AI
        self.command_queue.put({'type': 'USER_MESSAGE', 'text': text})

    # ── Main loop ──────────────────────────────────────────────────────

    def _loop(self):
        errors = 0
        while self.running:
            try:
                audio = self._record_phrase()
                if audio is not None:
                    text = self._recognize(audio)
                    if text:
                        errors = 0
                        self._process(text)
                else:
                    time.sleep(0.05)

            except Exception as e:
                errors += 1
                print(f"[VOICE_NODE] Loop error #{errors}: {e}")
                if errors > 5:
                    print("[VOICE_NODE] Too many errors, pausing 10s...")
                    time.sleep(10)
                    errors = 0
                else:
                    time.sleep(1)

    def run(self):
        self.running = True
        print("[VOICE_NODE] Starting...")

        if not self.enabled:
            missing = []
            if not SD_AVAILABLE: missing.append("sounddevice")
            if not SR_AVAILABLE: missing.append("SpeechRecognition")
            print(f"[VOICE_NODE] Disabled — run: pip install {' '.join(missing)}")
            while self.running:
                time.sleep(1)
            return

        if self.gui_node and hasattr(self.gui_node, 'set_voice_active'):
            self.gui_node.set_voice_active(True)

        print("[VOICE_NODE] 🎤 Always listening — speak in any language!")
        self._loop()

    # Compat stubs
    def activate_wake_word(self): pass
    def is_active(self): return self.running

    def shutdown(self):
        self.running = False
        if self.gui_node and hasattr(self.gui_node, 'set_voice_active'):
            self.gui_node.set_voice_active(False)
        print("[VOICE_NODE] Stopped")
