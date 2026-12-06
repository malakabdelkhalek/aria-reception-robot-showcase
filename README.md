ARIA — Assistance Robot Intelligence Artificielle

MINI PROJECT — TEK-UP University, Tunisia
Created by Malak Abdelkhalek | Supervisor: Mr. Yosri Jerbi | Professor: Mr. Mouhamed Amine Mansouri
Academic Year: 2025–2026


What is ARIA?
ARIA is a multilingual AI-powered reception robot that runs on a laptop or desktop. It greets visitors by name, reads their emotions from the camera, listens to speech in four languages, and responds conversationally using a natural-sounding male voice. Everything runs locally except the AI brain (Groq API, free tier).

Features

Face recognition — identifies returning visitors and tracks visit count
Emotion detection — reads facial expressions via camera (FER + TensorFlow)
Multilingual voice input — listens in English, French, Arabic, and German; auto-detects the language spoken
Multilingual AI responses — always replies in the same language the visitor used (powered by Groq + llama-3.3-70b-versatile)
Natural male voice — uses Microsoft Edge TTS (en-US-GuyNeural for English, with matching voices per language)
Animated GUI — shows a robot face with expressions, a chat log of both sides of the conversation, and a real-time clock
Visitor database — SQLite database stores names, visit history, and face encodings


How It Works
All functionality is split into independent nodes that run as threads and communicate through Python queues.
NodeResponsibilitymain.pyBoots all nodes, wires queues, runs GUI on main threadgui_node.pyAnimated robot face, chat interface, voice input displaystate_manager_node.pyCoordinates all nodes, manages robot state (IDLE / GREETING / THINKING)ai_agent_node.pyDetects language, calls Groq API, delivers responsevoice_node.pyAlways-listening mic via sounddevice; speech-to-text via Google; adapts language per conversationsound_node.pyEdge TTS with Guy Neural voice; auto-selects voice per languageface_recognition_node.pyCaptures frames, matches faces, triggers greetingemotion_detection_node.pyReads emotion from face, updates GUI and statesensor_node.pyCamera capture and frame distributiondatabase.pySQLite persistence for visitor recordswake_word_node.pyOptional wake-word detection (disabled by default)logger_node.pyLogs events to logs/robot.log

Requirements

Python 3.8+
Webcam
Microphone
Internet connection (for Groq API and Edge TTS)
Free Groq API key from console.groq.com


Installation
bashgit clone https://github.com/malakabdelkhalek/aria-reception-robot.git
cd aria-reception-robot

# Create and activate virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install groq langdetect edge-tts sounddevice opencv-python \
            face-recognition fer tensorflow SpeechRecognition \
            Pillow pygame scipy

Note: face-recognition requires cmake and dlib. On Ubuntu:
sudo apt-get install cmake build-essential libboost-all-dev


Configuration
Add your Groq API key:
bashmkdir -p config
echo "gsk_your_key_here" > config/groq_key.txt
Or set it as an environment variable:
bashexport GROQ_API_KEY=gsk_your_key_here

Running ARIA
bashpython3 main.py 2>/dev/null
The 2>/dev/null suppresses TensorFlow startup warnings. To see all logs:
bashpython3 main.py

Usage
Just speak to ARIA — it detects your language automatically and responds in kind.
You sayARIA responds in"Hello, I have a meeting"English"Bonjour, j'ai un rendez-vous"French"مرحبا، لدي اجتماع"Arabic"Hallo, ich habe einen Termin"German
You can also type messages directly in the chat input. Both typed and spoken messages appear in the chat log on screen.

Project Structure
reception_robot_project/
├── main.py                    ← entry point
├── config/
│   └── groq_key.txt           ← your Groq API key (gitignored)
├── nodes/
│   ├── ai_agent_node.py       ← Groq AI (llama-3.3-70b-versatile)
│   ├── gui_node.py            ← animated face + chat UI
│   ├── state_manager_node.py  ← robot state coordinator
│   ├── face_recognition_node.py
│   ├── emotion_detection_node.py
│   ├── voice_node.py          ← sounddevice mic + Google STT
│   ├── sound_node.py          ← Edge TTS (Guy Neural)
│   ├── sensor_node.py         ← camera feed
│   ├── wake_word_node.py
│   ├── logger_node.py
│   └── database.py
├── data/                      ← visitor database (gitignored)
├── logs/                      ← runtime logs (gitignored)
├── sounds/
├── tests/
└── utils/

AI Configuration
SettingValueProviderGroq (free tier)Modelllama-3.3-70b-versatileMax tokens250Conversation memoryLast 8 turnsLanguage detectionlangdetect library + keyword fallback

Voice Configuration
LanguageTTS VoiceSTT CodeEnglishen-US-GuyNeuralen-USFrenchfr-FR-HenriNeuralfr-FRArabicar-SA-HamedNeuralar-SAGermande-DE-ConradNeuralde-DE
The voice node automatically switches STT language after the AI detects a language change, so your next spoken words are recognized in the correct language.

Troubleshooting
Segfault on startup
Fixed by moving tkinter animation threads (_blink_loop, _float_loop) out of __init__ into run(). If it reappears, make sure gui_node.run() is called from the main thread.
Microphone not working
ARIA uses sounddevice (not pyaudio) to avoid a known portaudio crash on this hardware. If the mic still fails:
bashpython3 -c "import sounddevice as sd; print(sd.query_devices())"
Check that device index 13 (default) is listed.
Groq API errors

Verify your key is in config/groq_key.txt with no extra spaces
Check rate limits at console.groq.com

Edge TTS not working
Requires internet. Falls back to gTTS automatically if edge-tts fails.
Greeting spoken in wrong language
Face recognition greetings always pass lang='en' explicitly. If you still hear the wrong accent, check face_recognition_node._speak() — it should pass lang='en' in the queue dict.
"Visit number X" spoken in German
Fixed by explicitly passing lang='en' from face_recognition_node instead of relying on auto-detection of short English strings (which langdetect sometimes misclassifies).

Known Limitations

Google Speech Recognition requires internet; works best in a quiet environment
langdetect can misclassify very short phrases (1–2 words) — speak at least a short sentence for best results
Free Groq tier has rate limits; responses may slow under heavy use
Camera not detected on some systems (handled gracefully — ARIA runs without face recognition if no webcam)


License
MIT License

