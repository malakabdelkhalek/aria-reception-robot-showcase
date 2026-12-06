"""ARIA Group Voice — Whisper primary, Google fallback, adaptive noise"""
import asyncio, os, tempfile, time, threading, io, wave, re
import numpy as np

try:
    import edge_tts
    EDGE_AVAILABLE = True
except: EDGE_AVAILABLE = False

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except: GTTS_AVAILABLE = False

try:
    import pygame
    pygame.init()
    pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
    PYGAME_AVAILABLE = True
except: PYGAME_AVAILABLE = False

try:
    import sounddevice as sd
    SD_AVAILABLE = True
except: SD_AVAILABLE = False

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except: SR_AVAILABLE = False

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except: GROQ_AVAILABLE = False

try:
    import noisereduce as nr
    NR_AVAILABLE = True
except: NR_AVAILABLE = False

VOICE = 'en-US-GuyNeural'
SAMPLE_RATE = 16000
SILENCE_LIMIT = 1.5
MIN_SPEECH = 0.4
CHUNK_DUR = 0.5

ABBREV_MAP = {
    'TEK-UP':'Tek Up','ARIA':'Aria','STT':'S.T.T.','TTS':'T.T.S.',
    'AI':'A.I.','ROS2':'Ross 2','API':'A.P.I.','GPU':'G.P.U.',
    'CPU':'C.P.U.','CUDA':'Cuda','NLP':'N.L.P.',
}

def clean_for_speech(text):
    if not text: return ""
    text = re.sub(r'\*+','',text)
    text = re.sub(r'#+\s','',text)
    text = re.sub(r'`[^`]*`','',text)
    text = re.sub(r'```[\s\S]*?```','',text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)',r'\1',text)
    text = re.sub(r'[-bullet]\s','',text)
    text = re.sub(r'\n+','. ',text)
    text = re.sub(r'\s+',' ',text)
    return text.strip()

def normalize_abbrevs(text):
    for a,s in ABBREV_MAP.items():
        text = re.sub(r'\b'+re.escape(a)+r'\b',s,text)
    return text

def truncate_for_speech(text, max_sentences=2):
    sentences = [s.strip() for s in re.split(r'[.!?]+',text) if s.strip()]
    if len(sentences) <= max_sentences: return text
    return '. '.join(sentences[:max_sentences]) + '.'

def prepare_for_speech(text):
    text = clean_for_speech(text)
    text = normalize_abbrevs(text)
    text = truncate_for_speech(text, 2)
    return text

def check_internet():
    import urllib.request
    try:
        urllib.request.urlopen('http://google.com', timeout=2)
        return True
    except: return False

def _load_groq_key():
    key = os.environ.get('GROQ_API_KEY','')
    if key: return key
    for path in [
        os.path.join(os.path.dirname(__file__),'config','groq_key.txt'),
        os.path.expanduser('~/Downloads/group_interaction/config/groq_key.txt'),
        os.path.expanduser('~/reception_robot_project/config/groq_key.txt'),
    ]:
        if os.path.exists(path):
            return open(path).read().strip()
    return ''


class GroupVoice:
    def __init__(self):
        self._lock = threading.Lock()
        self.recognizer = sr.Recognizer() if SR_AVAILABLE else None
        self.is_speaking = False
        self.silence_thresh = 0.012
        self._groq_key = _load_groq_key()
        self._groq_client = Groq(api_key=self._groq_key) if GROQ_AVAILABLE and self._groq_key else None
        print(f"[VOICE] edge-tts:{EDGE_AVAILABLE} | pygame:{PYGAME_AVAILABLE} | "
              f"sounddevice:{SD_AVAILABLE} | "
              f"Whisper:{GROQ_AVAILABLE and bool(self._groq_key)} | "
              f"noisereduce:{NR_AVAILABLE}")
        self.calibrate()

    def calibrate(self):
        if not SD_AVAILABLE: return
        try:
            print("[VOICE] Calibrating ambient noise...")
            chunks = []
            with sd.InputStream(samplerate=SAMPLE_RATE,channels=1,dtype='float32') as stream:
                for _ in range(20):
                    chunk,_ = stream.read(int(SAMPLE_RATE*0.05))
                    chunks.append(float(np.abs(chunk).mean()))
            ambient = float(np.mean(chunks))
            self.silence_thresh = max(ambient*2.5, 0.008)
            print(f"[VOICE] Adaptive threshold: {self.silence_thresh:.4f} (ambient:{ambient:.4f})")
        except Exception as e:
            print(f"[VOICE] Calibration failed: {e}")

    def speak(self, text, block=True):
        if not text: return
        text = prepare_for_speech(text)
        if not text: return
        print(f"[VOICE] Speaking: {text[:70]}...")
        self.is_speaking = True
        if block:
            self._speak_sync(text); self.is_speaking = False
        else:
            threading.Thread(target=self._speak_then_clear,args=(text,),daemon=True).start()

    def _speak_then_clear(self,text):
        self._speak_sync(text); self.is_speaking = False

    def _speak_sync(self,text):
        with self._lock:
            if self._speak_edge(text): return
            if self._speak_gtts(text): return
            os.system(f'espeak "{text}" 2>/dev/null')

    def _speak_edge(self,text):
        if not EDGE_AVAILABLE or not PYGAME_AVAILABLE: return False
        tmp = None
        try:
            tmp = tempfile.NamedTemporaryFile(suffix='.mp3',delete=False); tmp.close()
            async def _gen():
                await edge_tts.Communicate(text=text,voice=VOICE).save(tmp.name)
            asyncio.run(_gen())
            pygame.mixer.music.load(tmp.name); pygame.mixer.music.play()
            while pygame.mixer.music.get_busy(): time.sleep(0.05)
            return True
        except Exception as e:
            print(f"[VOICE] edge-tts error: {e}"); return False
        finally:
            try:
                if tmp: os.unlink(tmp.name)
            except: pass

    def _speak_gtts(self,text):
        if not GTTS_AVAILABLE or not PYGAME_AVAILABLE: return False
        tmp = None
        try:
            tmp = tempfile.NamedTemporaryFile(suffix='.mp3',delete=False); tmp.close()
            gTTS(text=text,lang='en').save(tmp.name)
            pygame.mixer.music.load(tmp.name); pygame.mixer.music.play()
            while pygame.mixer.music.get_busy(): time.sleep(0.05)
            return True
        except Exception as e:
            print(f"[VOICE] gTTS error: {e}"); return False
        finally:
            try:
                if tmp: os.unlink(tmp.name)
            except: pass

    def _record_phrase(self,timeout=8.0):
        chunk_size = int(SAMPLE_RATE*CHUNK_DUR)
        audio_chunks=[]; silent_time=0.0; speech_time=0.0
        started=False; wait_time=0.0
        try:
            with sd.InputStream(samplerate=SAMPLE_RATE,channels=1,dtype='float32') as stream:
                while True:
                    chunk,_ = stream.read(chunk_size)
                    amp = float(np.abs(chunk).mean())
                    if amp > self.silence_thresh:
                        if not started:
                            started=True; wait_time=0.0
                            print("[VOICE] Speech detected...")
                        audio_chunks.append(chunk.copy())
                        speech_time+=CHUNK_DUR; silent_time=0.0
                    else:
                        if started:
                            audio_chunks.append(chunk.copy())
                            silent_time+=CHUNK_DUR
                            if silent_time>=SILENCE_LIMIT: break
                        else:
                            wait_time+=CHUNK_DUR
                            if wait_time>=timeout:
                                print("[VOICE] Timeout"); return None
            if speech_time<MIN_SPEECH: return None
            audio = np.concatenate(audio_chunks,axis=0)
            if NR_AVAILABLE:
                try: audio=nr.reduce_noise(y=audio.flatten(),sr=SAMPLE_RATE,stationary=True).reshape(-1,1)
                except: pass
            return audio
        except Exception as e:
            print(f"[VOICE] Record error: {e}"); return None

    def _to_wav(self,audio_np):
        audio_int16=(audio_np.flatten()*32767).astype(np.int16)
        buf=io.BytesIO()
        with wave.open(buf,'wb') as wf:
            wf.setnchannels(1); wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE); wf.writeframes(audio_int16.tobytes())
        buf.seek(0); return buf.read()

    def _recognize_whisper(self,audio_np):
        if not self._groq_client: return None
        tmp = None
        try:
            wav=self._to_wav(audio_np)
            tmp=tempfile.NamedTemporaryFile(suffix='.wav',delete=False)
            tmp.write(wav); tmp.close()
            with open(tmp.name,'rb') as f:
                result=self._groq_client.audio.transcriptions.create(
                    file=('audio.wav',f,'audio/wav'),
                    model='whisper-large-v3',
                    language='en',
                    response_format='text'
                )
            text=result.strip() if isinstance(result,str) else result.text.strip()
            print(f"[VOICE] Whisper: '{text}'")
            return text if text else None
        except Exception as e:
            print(f"[VOICE] Whisper error: {e}"); return None
        finally:
            try:
                if tmp: os.unlink(tmp.name)
            except: pass

    def _recognize_google(self,audio_np):
        if not SR_AVAILABLE or not self.recognizer: return None
        try:
            wav=self._to_wav(audio_np)
            data=sr.AudioData(wav,SAMPLE_RATE,2)
            text=self.recognizer.recognize_google(data,language='en-US')
            print(f"[VOICE] Google STT: '{text}'")
            return text.strip()
        except sr.UnknownValueError:
            print("[VOICE] Google STT: could not understand"); return None
        except Exception as e:
            print(f"[VOICE] Google error: {e}"); return None

    def listen(self,timeout=8.0):
        if not SD_AVAILABLE: return None
        print("[VOICE] Listening...")
        audio=self._record_phrase(timeout=timeout)
        if audio is None: return None
        if not check_internet():
            print("[VOICE] No internet"); return "__offline__"
        text=self._recognize_whisper(audio)
        if not text:
            print("[VOICE] Whisper failed — trying Google...")
            text=self._recognize_google(audio)
        return text

    def extract_name(self,text):
        if not text: return None
        if self._groq_client:
            try:
                r=self._groq_client.chat.completions.create(
                    model='llama-3.3-70b-versatile',
                    messages=[{'role':'user','content':
                        f'Extract only the person\'s name from this text.\n'
                        f'Return ONLY the name, no punctuation.\n'
                        f'If no name return: UNKNOWN\n\nText: "{text}"\nName:'}],
                    max_tokens=15,temperature=0.1)
                name=r.choices[0].message.content.strip().strip('.,!?')
                if name and name.upper()!='UNKNOWN' and len(name)>1:
                    print(f"[VOICE] AI extracted: '{name}'")
                    return name.capitalize()
            except Exception as e:
                print(f"[VOICE] Name AI error: {e}")
        return self._extract_pattern(text)

    def _extract_pattern(self,text):
        text=text.strip(); lower=text.lower()
        for p in ["my name is ","i am ","i'm ","call me ","it's ","just call me "]:
            if p in lower:
                idx=lower.index(p)+len(p)
                name=text[idx:].split()[0].strip('.,!?')
                if name and len(name)>1: return name.capitalize()
        words=text.split()
        if len(words)<=2: return ' '.join(w.capitalize() for w in words if len(w)>1)
        for w in words:
            c=w.strip('.,!?')
            if c and c[0].isupper() and len(c)>1: return c
        return text.split()[0].capitalize() if text else None
