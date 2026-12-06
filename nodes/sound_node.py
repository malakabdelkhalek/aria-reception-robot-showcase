"""
Sound Node — Human-sounding TTS using Microsoft Edge TTS
Energetic & friendly voice, supports EN / FR / AR / DE
Primary: edge-tts (GuyNeural) → Fallback: gTTS → espeak
"""

import threading
import queue
import time
import os
import tempfile
import asyncio

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False
    print("[SOUND_NODE] Run: pip install pygame")

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False
    print("[SOUND_NODE] Run: pip install edge-tts")

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False


# ---------------------------------------------------------------------------
# Voice maps
# ---------------------------------------------------------------------------
EDGE_VOICE_MAP = {
    'en': 'en-US-GuyNeural',
    'fr': 'fr-FR-HenriNeural',
    'ar': 'ar-SA-HamedNeural',
    'de': 'de-DE-ConradNeural',
}

GTTS_LANG_MAP = {
    'en': 'en', 'fr': 'fr', 'ar': 'ar', 'de': 'de',
    'es': 'es', 'it': 'it', 'pt': 'pt',
}

try:
    from langdetect import detect as _detect
    def detect_language(text):
        try:
            return _detect(text)
        except Exception:
            return 'en'
except ImportError:
    def detect_language(text):
        t = text.lower()
        if any(w in t for w in ['bonjour','merci','comment','vous','je','est','une','les','votre']):
            return 'fr'
        if any(w in t for w in ['hallo','danke','guten','bitte','ich','sie','und','ist']):
            return 'de'
        if any(c in text for c in 'ابتثجحخدذرزسشصضطظعغفقكلمنهوي'):
            return 'ar'
        return 'en'


class SoundNode:
    def __init__(self, emotion_queue):
        self.sound_emotion_queue = emotion_queue
        self.running             = True
        self._tts_lock           = threading.Lock()
        self._current_lang       = 'en'

        if PYGAME_AVAILABLE:
            try:
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
                print("[SOUND_NODE] pygame mixer initialized")
            except Exception as e:
                print(f"[SOUND_NODE] pygame mixer error: {e}")

        print(f"[SOUND_NODE] Initialized — edge-tts: {EDGE_TTS_AVAILABLE} | "
              f"primary voice: {EDGE_VOICE_MAP['en']}")

    def set_language(self, lang_code):
        self._current_lang = lang_code if lang_code in EDGE_VOICE_MAP else 'en'
        print(f"[SOUND_NODE] Language → {self._current_lang} "
              f"({EDGE_VOICE_MAP[self._current_lang]})")

    # ── Edge TTS ───────────────────────────────────────────────────────

    def _speak_edge(self, text: str, lang: str) -> bool:
        if not EDGE_TTS_AVAILABLE or not PYGAME_AVAILABLE:
            return False
        tmp_path = None
        try:
            voice    = EDGE_VOICE_MAP.get(lang, EDGE_VOICE_MAP['en'])
            tmp      = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
            tmp_path = tmp.name
            tmp.close()

            async def _gen():
                await edge_tts.Communicate(text=text, voice=voice).save(tmp_path)

            asyncio.run(_gen())

            pygame.mixer.music.load(tmp_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)

            print(f"[SOUND_NODE] ✅ edge-tts [{lang}/{voice}] {text[:60]}")
            return True

        except Exception as e:
            print(f"[SOUND_NODE] edge-tts error: {e}")
            return False
        finally:
            try:
                if tmp_path:
                    os.unlink(tmp_path)
            except Exception:
                pass

    # ── gTTS fallback ──────────────────────────────────────────────────

    def _speak_gtts(self, text: str, lang: str) -> bool:
        if not GTTS_AVAILABLE or not PYGAME_AVAILABLE:
            return False
        tmp_path = None
        try:
            gtts_lang = GTTS_LANG_MAP.get(lang, 'en')
            tmp       = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False)
            tmp_path  = tmp.name
            tmp.close()

            gTTS(text=text, lang=gtts_lang, slow=False).save(tmp_path)
            pygame.mixer.music.load(tmp_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)

            print(f"[SOUND_NODE] ✅ gTTS [{lang}] {text[:60]}")
            return True

        except Exception as e:
            print(f"[SOUND_NODE] gTTS error: {e}")
            return False
        finally:
            try:
                if tmp_path:
                    os.unlink(tmp_path)
            except Exception:
                pass

    # ── Main speak method ──────────────────────────────────────────────

    def speak(self, text, lang=None):
        if not text:
            return

        if lang is None:
            detected = detect_language(text)
            lang = detected if detected in EDGE_VOICE_MAP else self._current_lang

        def _run():
            with self._tts_lock:
                if self._speak_edge(text, lang):
                    return
                print("[SOUND_NODE] edge-tts failed, trying gTTS...")
                if self._speak_gtts(text, lang):
                    return
                print("[SOUND_NODE] gTTS failed, using espeak...")
                os.system(f'espeak "{text}" 2>/dev/null &')

        threading.Thread(target=_run, daemon=True).start()

    # ── Beep ───────────────────────────────────────────────────────────

    def play_beep(self, frequency=440, duration=0.1):
        if not PYGAME_AVAILABLE or not NUMPY_AVAILABLE:
            return
        try:
            sr     = 22050
            frames = int(duration * sr)
            t      = np.linspace(0, duration, frames)
            arr    = np.sin(2 * 3.14159 * frequency * t) * 0.3
            arr   *= np.linspace(1, 0, frames)
            sound  = np.array(arr * 32767, dtype=np.int16)
            sound  = np.repeat(sound.reshape(frames, 1), 2, axis=1)
            pygame.sndarray.make_sound(sound).play()
        except Exception:
            pass

    # ── Emotion queue processor ────────────────────────────────────────

    def process_emotions(self):
        while self.running:
            try:
                if not self.sound_emotion_queue.empty():
                    data = self.sound_emotion_queue.get_nowait()

                    if isinstance(data, dict):
                        t = data.get('type', '')
                        if t == 'SPEAK':
                            self.speak(data.get('text', ''), lang=data.get('lang'))
                        elif t == 'SET_LANGUAGE':
                            self.set_language(data.get('lang', 'en'))
                        elif t == 'BEEP':
                            self.play_beep(data.get('freq', 440), data.get('duration', 0.1))
                    else:
                        emotion = data
                        if emotion == 'HAPPY':
                            self.play_beep(523, 0.1); time.sleep(0.05); self.play_beep(659, 0.1)
                        elif emotion == 'SAD':
                            self.play_beep(392, 0.2)
                        elif emotion == 'SURPRISED':
                            self.play_beep(880, 0.05)
                        else:
                            self.play_beep(440, 0.1)

                time.sleep(0.05)
            except queue.Empty:
                pass
            except Exception as e:
                print(f"[SOUND_NODE] Error: {e}")

    def run(self):
        print(f"[SOUND_NODE] Running — {EDGE_VOICE_MAP['en']} voice active")
        self.process_emotions()

    def shutdown(self):
        self.running = False
        print("[SOUND_NODE] Stopped")
