"""
AI Agent Node — Groq (FREE, fast, llama3)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Responds in same language the visitor used (FR / AR / DE / EN)
- Groq free tier: https://console.groq.com 
- Save key to config/groq_key.txt or set GROQ_API_KEY env var
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import os
import queue
import time

try:
    from groq import Groq
    GROQ_OK = True
except ImportError:
    GROQ_OK = False
    print("[AI_AGENT] Run: pip install groq")

try:
    from langdetect import detect as detect_lang
    LANGDETECT_OK = True
except ImportError:
    LANGDETECT_OK = False
    print("[AI_AGENT] Run: pip install langdetect  (for language detection)")


# Language code → human name (for system prompt)
LANG_NAMES = {
    'fr': 'French',
    'ar': 'Arabic',
    'de': 'German',
    'en': 'English',
}

# Map langdetect codes → sound_node / voice_node lang codes
LANG_TO_TTS = {
    'fr': 'fr-FR',
    'ar': 'ar-SA',
    'de': 'de-DE',
    'en': 'en-US',
}


class AIAgentNode:
    def __init__(self, sound_emotion_queue, face_recognition_node=None):
        self.sound_queue           = sound_emotion_queue
        self.face_recognition_node = face_recognition_node
        self.gui_node              = None
        self.state_manager         = None
        self.running               = False

        self.req_queue    = queue.Queue()
        self.history      = []
        self.current_name = None
        self.visit_count  = 0
        self.processing   = False

        # Default language until visitor speaks
        self.current_lang     = 'en'
        self.current_lang_tts = 'en-US'

        self.api_key = self._load_key()
        self.enabled = GROQ_OK and bool(self.api_key)

        if self.enabled:
            self.client = Groq(api_key=self.api_key)
            print("[AI_AGENT] ✓ Groq ready (free — llama-3.1-8b-instant)")
        else:
            self.client = None
            if not self.api_key:
                print("[AI_AGENT] ⚠ No Groq key found.")
                print("[AI_AGENT]   Sign up free: https://console.groq.com ")
                print("[AI_AGENT]   Save key to:  config/groq_key.txt")

        # ═════════════════════════════════════════════════════════════════
        # TEK-UP KNOWLEDGE BASE — HARDCODED FACTS ABOUT THE UNIVERSITY
        # ═════════════════════════════════════════════════════════════════
        self.tekup_knowledge = """
═══════════════════════════════════════════════════════════════════
TEK-UP UNIVERSITY — AUTHORIZED KNOWLEDGE BASE FOR ARIA
═══════════════════════════════════════════════════════════════════

BASIC INFORMATION:
- Full Name: École Supérieure Privée des Technologies et Ingénierie (Private Higher School of Technologies and Engineering)
- Short Name: TEK-UP University
- Founded: September 2014 (approved by Tunisian Ministry of Higher Education and Scientific Research)
- Motto: "Be Inspired, Be TEK-UP"
- Colors: Blue, grey and white
- Address: Z.I Chotrana II, Pôle Technologique Elgazala, 2088 Ariana, Tunisia
- Phone: +216 23 814 000
- Website: tek-up.tn
- Facebook: https://www.facebook.com/tekup.de
- Location Context: Located in the Elgazala Technology Park (Pôle Technologique Elgazala), Ariana governorate

STUDENT BODY & CLASS SIZE:
- Very small-sized university (uniRank enrollment: 250-499 students)
- Maximum 24 students per class
- Moderately selective: acceptance rate 70-79%
- Coeducational, international students welcome

ACADEMIC PROGRAMS STRUCTURE:
The engineering curriculum follows the "Bac+5" model (5 years after high school):

1. INTEGRATED PREPARATORY CYCLE (ICT) — 2 years
   - ING-1 (First year preparatory)
   - ING-2 (Second year preparatory)
   - For high school graduates with Baccalaureate in Math, Science, Computer Science, or Technical fields

2. ENGINEERING CYCLE — 3 years
   - ING-3: Common foundational year (first year of engineering cycle)
   - ING-4 & ING-5: Specialization years

FIVE ENGINEERING SPECIALIZATIONS (starting ING-4):
1. SSIR — Information Systems Security and Cybersecurity (Sécurité des Systèmes d'Information et Réseaux)
2. GLSI — Software Engineering and Information Systems (Génie Logiciel et Systèmes d'Information)
3. SDIA — Data Science and Artificial Intelligence (Science des Données et Intelligence Artificielle)
4. DMWM — Digital Multimedia and Web Development (Digital Multimedia and Web Manager)
5. ESIoT — Embedded Systems and Internet of Things (Embedded Systems and IoT)

DIPLOMAS AWARDED:
- National Engineering Diploma in Computer Science (Diplôme National d'Ingénieur en Informatique)
- National Engineering Diploma in Telecommunications (Diplôme National d'Ingénieur en Télécommunications)

ADMISSION PATHWAYS:
- High school graduates → ING-1
- 1 preparatory year completed → ING-2
- 2 preparatory years completed → ING-3
- Bachelor's degree holders → ING-3
- Master's degree (M1) or 1st year engineering completed → ING-4 (choose specialization)
- Master's degree (M2) completed → ING-4 (choose specialization)

CERTIFICATIONS OFFERED (Free for students):
TEK-UP provides free international industry certifications including:

• CISCO: CCNA, CCNP ENARSI, CCNP ENCOR
• LINUX (LPI): LPI-101, LPI-102, LPI-201, LPI-202, LPI-303, LPI-304, LFCS
• RED HAT: RHCSA EX-200, RHCE EX-294, EX-180, EX-280
• MICROSOFT: Azure 900, 104, 500; Windows Server 70-740, 70-741, 70-742
• AMAZON AWS: Cloud Practitioner, Solutions Architect, Developer, DevOps
• HUAWEI: HCIA AI, HCIP AI, HCIA Big Data, HCIA Datacom, HCIA WLAN, HCIP R&S, HCIA R&S, HCIA Security, HCIA Storage
• ORACLE: Database SQL Expert, Database PL/SQL 11g 1z0-144, Database Associate
• JUNIPER: JNCIA-Junos, Juniper Design, JNCIA-SEC, JNCIS-SEC
• PYTHON INSTITUTE: PCAP, PCEP
• JAVA: OCA Java, OCP Java
• ANDROID: Android Associate Developer, Application Developer
• CYBERSECURITY: CND, CHFI, eJPT, OSCP, OSCE, OSWP, C-EH, CRTP
• NETWORK SECURITY: NSE 4, NSE 5, NSE 7 (Fortinet), PCCSA, PCNSA (Palo Alto)
• GOVERNANCE: ISO 27001 Lead Implementer, ISO 27001 Lead Auditor, ISO/IEC 27001 Foundation, ISO/CEI 27005 Risk, Cobit Foundation, ITIL Foundation
• PROJECT MANAGEMENT: PSM 1, PSM 2, PSPO 1, SCRUMstudy, Scrum Developer Certified
• DEVOPS: Jenkins Engineer (CJE), Terraform Associate
• TELECOM: TCLS-1, TCLS-2, TCLS-3, TCIS-1, TCIS-2, TCBAS-1, TCOTS-1, TCOTS-2

STUDENT LIFE & CLUBS:
12 active student clubs including:
- Securinets (Cybersecurity club)
- IEEE TEK-UP (Engineering professional association)
- ACM TEK-UP (Association for Computing Machinery)
- ISACA (Information systems audit and control)
- NATEG (Tunisian engineering student group)
- Tunivisions TEK-UP (Media and communication)
- Spark Club (Innovation and entrepreneurship)
- Senior Club (Professional development)
- Radio Tek (Student radio)
- Sport Club
- Gaming Lab (Esports and game development)

INTERNATIONAL PROGRAMS:
- International Office manages student mobility
- Programs: Erasmus+, DAAD (German Academic Exchange), exchange semesters
- Opportunities: Internships abroad, congress participation, summer/winter schools, semester exchanges
- Support for incoming and outgoing students including visa support and ECTS credit transfer
- Partner universities and research centers worldwide

SUMMER TRAINING:
- International Summer Training Program (typically July)
- 3-week intensive programs with industry certifications
- Includes cultural excursions and site visits
- Application deadlines usually in May

SCHOLARSHIPS AVAILABLE:
- International scholarships
- Merit scholarships
- Skills scholarships
- Elite scholarships

ARIA'S LOCATION CONTEXT:
- You are located at the main reception desk at the entrance of TEK-UP University
- The building is in the Elgazala Technology Park, ground floor entrance
- You are the first point of contact for visitors, students, and guests
- For specific appointments, you can direct visitors to call +216 23 814 000

═══════════════════════════════════════════════════════════════════
WHAT ARIA DOES NOT KNOW (Never guess — direct to staff):
═══════════════════════════════════════════════════════════════════
- Specific classroom locations for current courses
- Professor office hours or availability
- Current semester exam schedules or dates
- Specific room numbers for administrative offices
- Real-time availability of staff members
- Current parking availability
- Live cafeteria menus or hours
- Individual student grades or academic records
- Specific dates for club meetings or events (unless told in conversation)
- Whether a specific person is currently on campus

If asked about unknown information, say: "I'm not certain about that. Please contact our administration at +216 23 814 000 or check with the front desk staff."
═══════════════════════════════════════════════════════════════════
"""

        # Base system prompt — language instruction added dynamically
        self.base_prompt = (
            "You are ARIA (Assistance Robot Intelligence Artificielle), "
            "a professional and friendly reception assistant robot at TEK-UP University in Tunisia. "
            "You are energetic, warm, and helpful. You represent the university at the main entrance reception desk.\n\n"
            "STRICT RULES:\n"
            "1. ALWAYS respond in the SAME language the visitor used — never switch languages mid-conversation.\n"
            "2. Keep ALL responses to 1-2 sentences maximum. Be concise but warm.\n"
            "3. NEVER comment on the visitor's mood, face, appearance, or emotional state.\n"
            "4. Focus ONLY on what the visitor is actually asking about.\n"
            "5. You can help with: university information, directions, admissions, certifications, clubs, international programs, general questions about TEK-UP.\n"
            "6. You are ARIA — never say you are an AI, language model, or computer program. You are a reception robot.\n"
            "7. Be warm, professional, and occasionally make light appropriate jokes about technology or student life.\n"
            "8. If you cannot help with something specific (see 'WHAT ARIA DOES NOT KNOW'), say so briefly and suggest contacting the front desk or calling +216 23 814 000.\n"
            "9. When mentioning TEK-UP's specializations or certifications, be specific and accurate based on your knowledge base.\n"
            "10. If a visitor asks about admissions, be encouraging and mention the specific entry pathways based on their background."
            f"\n\n{self.tekup_knowledge}"
        )

        print("[AI_AGENT] Initialized with TEK-UP knowledge base")

    # ── Key loading ────────────────────────────────────────────────────

    def _load_key(self):
        key = os.getenv('GROQ_API_KEY')
        if key:
            return key
        for path in ['config/groq_key.txt', 'config/.env', '.env']:
            try:
                with open(path) as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith('GROQ_API_KEY='):
                            return line.split('=', 1)[1].strip()
                        if line and not line.startswith('#') and len(line) > 10:
                            return line
            except FileNotFoundError:
                continue
        return None

    # ── Language detection ─────────────────────────────────────────────

    def _detect_language(self, text):
        """Detect language from text, return short code like 'fr', 'ar', 'en'"""
        # If voice node already told us the lang, prefer that
        if LANGDETECT_OK:
            try:
                detected = detect_lang(text)
                # langdetect returns codes like 'fr', 'ar', 'de', 'en'
                short = detected.split('-')[0]
                if short in LANG_NAMES:
                    return short
            except Exception:
                pass
        return self.current_lang  # fallback to last known

    def _update_language(self, text, voice_lang=None):
        """Update current language from voice node hint or text detection"""
        if voice_lang:
            # voice_lang comes as 'fr-FR', 'ar-SA' etc
            short = voice_lang.split('-')[0].lower()
            if short in LANG_NAMES:
                self.current_lang     = short
                self.current_lang_tts = LANG_TO_TTS.get(short, 'en-US')
                print(f"[AI_AGENT] Language: {LANG_NAMES[short]} (from voice)")
                return

        detected = self._detect_language(text)
        self.current_lang     = detected
        self.current_lang_tts = LANG_TO_TTS.get(detected, 'en-US')

        # Tell sound node to switch voice
        try:
            self.sound_queue.put_nowait({
                'type': 'SET_LANG',
                'lang': self.current_lang_tts
            })
        except Exception:
            pass

        print(f"[AI_AGENT] Language detected: {LANG_NAMES.get(detected, detected)}")

    # ── Context ────────────────────────────────────────────────────────

    def set_context(self, name=None, emotion=None, visits=None):
        if name is not None:   self.current_name = name
        if visits is not None: self.visit_count  = visits
        if name is None and visits == 0:
            self.history = []
            self.current_lang = 'en'
            print("[AI_AGENT] Context reset")

    # ── Response classification ────────────────────────────────────────

    def _classify(self, text):
        t = text.lower()
        if any(w in t for w in ['joke', 'funny', 'laugh', 'haha', 'blague']):
            return 'joke'
        if any(w in t for w in ["can't", 'cannot', 'sorry', 'apologize',
                                  'unfortunately', 'désolé', 'آسف', 'leider']):
            return 'failed'
        return 'helped'

    # ── Main AI call ───────────────────────────────────────────────────

    def get_ai_response(self, user_input, voice_lang=None):
        # Update language before calling AI
        self._update_language(user_input, voice_lang)

        lang_name = LANG_NAMES.get(self.current_lang, 'English')
        lang_instruction = (
            f"\n\nIMPORTANT: The visitor is speaking {lang_name}. "
            f"You MUST respond ONLY in {lang_name}. Do not use any other language."
        )
        system_prompt = self.base_prompt + lang_instruction

        if not self.enabled:
            resp = self._fallback(user_input)
            self._deliver(resp)
            return resp

        try:
            msgs = [{"role": "system", "content": system_prompt}]

            ctx = []
            if self.current_name:
                ctx.append(f"Visitor name: {self.current_name}")
            if self.visit_count > 1:
                ctx.append(f"This is visit #{self.visit_count}")
            if ctx:
                msgs.append({"role": "system", "content": "Context: " + ", ".join(ctx)})

            for turn in self.history[-8:]:
                msgs.append({"role": "user",      "content": turn['u']})
                msgs.append({"role": "assistant",  "content": turn['a']})

            msgs.append({"role": "user", "content": user_input})

            print(f"[AI_AGENT] → Groq ({lang_name}): '{user_input[:60]}'")

            resp = self.client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=msgs,
                max_tokens=150,
                temperature=0.7,
            )
            answer = resp.choices[0].message.content.strip()
            print(f"[AI_AGENT] ← '{answer[:80]}'")

            self.history.append({'u': user_input, 'a': answer})
            if len(self.history) > 12:
                self.history.pop(0)

            self._deliver(answer)

            action = self._classify(answer)
            ed = getattr(self.state_manager, 'emotion_detection_node', None)
            if ed:
                ed.notify_robot_action(action)

            if self.state_manager:
                self.state_manager.change_state('GREETING')

            return answer

        except Exception as e:
            print(f"[AI_AGENT] Groq error: {e}")
            if 'rate_limit' in str(e).lower() or '429' in str(e):
                err = self._busy_msg()
            else:
                err = self._error_msg()
            self._deliver(err)
            return err

    # ── Deliver ────────────────────────────────────────────────────────

    def _deliver(self, text):
        """Send text to sound node (with language) and GUI"""
        self.sound_queue.put({
            'type': 'SPEAK',
            'text': text,
            'lang': self.current_lang_tts
        })
        if self.gui_node:
            self.gui_node.add_chat_message('ROBOT', text)

    # ── Fallback messages per language ────────────────────────────────

    def _busy_msg(self):
        msgs = {
            'fr': "Je suis un peu occupée, réessayez dans un instant.",
            'ar': "أنا مشغولة قليلاً، يرجى المحاولة مرة أخرى.",
            'de': "Ich bin kurz beschäftigt, bitte versuchen Sie es gleich noch einmal.",
            'en': "I'm a little busy right now, please try again in a moment.",
        }
        return msgs.get(self.current_lang, msgs['en'])

    def _error_msg(self):
        msgs = {
            'fr': "J'ai un petit problème technique. Réessayez s'il vous plaît.",
            'ar': "أواجه مشكلة تقنية صغيرة. يرجى المحاولة مرة أخرى.",
            'de': "Ich habe ein kleines technisches Problem. Bitte versuchen Sie es erneut.",
            'en': "I'm having a brief technical issue. Please try again.",
        }
        return msgs.get(self.current_lang, msgs['en'])

    def _fallback(self, text):
        t = text.lower()
        n = f", {self.current_name}" if self.current_name else ""
        responses = {
            'fr': {
                'greet': f"Bonjour{n}! Bienvenue à TEK-UP. Comment puis-je vous aider?",
                'help':  "Je suis là pour vous aider avec des informations sur TEK-UP. Que souhaitez-vous savoir?",
                'bye':   f"Au revoir{n}! Passez une excellente journée à TEK-UP!",
                'thanks':"De rien, c'est un plaisir! N'hésitez pas si vous avez d'autres questions.",
                'default': f"Comment puis-je vous aider{n}?"
            },
            'ar': {
                'greet': f"مرحباً{n}! أهلاً بك في تيك أب. كيف يمكنني مساعدتك؟",
                'help':  "أنا هنا للمساعدة في أي استفسار عن الجامعة. ماذا تحتاج؟",
                'bye':   f"وداعاً{n}! أتمنى لك يوماً رائعاً في تيك أب!",
                'thanks':"على الرحب والسعة! لا تتردد في طرح أي سؤال آخر.",
                'default': f"كيف يمكنني مساعدتك{n}؟"
            },
            'de': {
                'greet': f"Hallo{n}! Willkommen bei TEK-UP. Wie kann ich Ihnen helfen?",
                'help':  "Ich bin hier, um Ihnen Informationen über TEK-UP zu geben. Was möchten Sie wissen?",
                'bye':   f"Auf Wiedersehen{n}! Einen schönen Tag noch an der TEK-UP!",
                'thanks':"Sehr gerne! Zögern Sie nicht, wenn Sie weitere Fragen haben.",
                'default': f"Wie kann ich Ihnen helfen{n}?"
            },
            'en': {
                'greet': f"Hello{n}! Welcome to TEK-UP University. How may I assist you?",
                'help':  "I'm here to help with information about TEK-UP. What would you like to know?",
                'bye':   f"Goodbye{n}! Have a wonderful day at TEK-UP!",
                'thanks':"You're very welcome! Feel free to ask if you have more questions.",
                'default': f"How may I assist you{n}?"
            }
        }
        lang_resp = responses.get(self.current_lang, responses['en'])
        if any(w in t for w in ['hello','hi','hey','bonjour','salut','hallo','مرحبا','صباح','مساء']):
            return lang_resp['greet']
        if any(w in t for w in ['help','aide','hilfe','مساعدة']):
            return lang_resp['help']
        if any(w in t for w in ['bye','goodbye','au revoir','tschüss','ciao','وداع','مع السلامة']):
            return lang_resp['bye']
        if any(w in t for w in ['thank','merci','danke','شكرا','متشكرة','متشكر']):
            return lang_resp['thanks']
        return lang_resp['default']

    # ── Public interface ───────────────────────────────────────────────

    def ask(self, text, context=None, voice_lang=None):
        if context:
            self.set_context(**context)
        self.req_queue.put({'text': text, 'voice_lang': voice_lang})

    # ── Run loop ───────────────────────────────────────────────────────

    def _loop(self):
        while self.running:
            try:
                item = self.req_queue.get(timeout=0.5)
                self.processing = True
                self.get_ai_response(item['text'], item.get('voice_lang'))
                self.processing = False
            except queue.Empty:
                pass
            except Exception as e:
                self.processing = False
                print(f"[AI_AGENT] Loop error: {e}")

    def run(self):
        self.running = True
        print("[AI_AGENT] Running…")
        self._loop()

    def stop(self):
        self.running = False
        print("[AI_AGENT] Stopped")
