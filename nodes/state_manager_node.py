"""
State Manager — Full priority system with name detection
"""

import queue
import time
import re

class StateManagerNode:
    def __init__(self, state_queue, emotion_queue, command_queue, sound_emotion_queue=None):
        self.state_queue = state_queue
        self.emotion_queue = emotion_queue
        self.command_queue = command_queue
        self.sound_emotion_queue = sound_emotion_queue
        self.current_state = 'IDLE'
        self.running = False

        self.face_recognition_node = None
        self.ai_agent_node = None
        self.gui_node = None
        self.emotion_detection_node = None
        self.voice_node = None

        self.in_conversation = False
        self.last_user_interaction = 0
        self.conversation_timeout = 45

        # Name detection patterns
        self.name_patterns = [
            r'my name is (\w+)',
            r'i am (\w+)',
            r'call me (\w+)',
            r'name\'s (\w+)',
            r'(\w+) is my name',
        ]

        self.state_emotions = {
            'IDLE': 'NEUTRAL',
            'GREETING': 'HAPPY',
            'LISTENING': 'ATTENTIVE',
            'THINKING': 'CONFUSED',
            'HELPING': 'EXCITED',
            'FAREWELL': 'HAPPY',
            'ERROR': 'SAD',
            'BUSY': 'TIRED',
            'SURPRISED': 'SURPRISED',
            'ANGRY': 'ANGRY',
        }

        print("[STATE_MANAGER] Initialized")

    def change_state(self, new_state):
        if new_state not in self.state_emotions:
            return
        self.current_state = new_state
        emotion = self.state_emotions[new_state]
        try: self.state_queue.put_nowait(new_state)
        except queue.Full: pass
        try: self.emotion_queue.put_nowait(emotion)
        except queue.Full: pass
        print(f"[STATE_MANAGER] → {new_state} ({emotion})")

    def _mark_conversation_active(self):
        self.in_conversation = True
        self.last_user_interaction = time.time()
        if self.emotion_detection_node:
            self.emotion_detection_node.set_conversation_active(True)

    def _check_conversation_timeout(self):
        if self.in_conversation:
            if time.time() - self.last_user_interaction > self.conversation_timeout:
                self.in_conversation = False
                if self.emotion_detection_node:
                    self.emotion_detection_node.set_conversation_active(False)
                print("[STATE_MANAGER] Conversation timed out")

    def _extract_name(self, text):
        """Extract name from text using patterns"""
        text_lower = text.lower()
        for pattern in self.name_patterns:
            match = re.search(pattern, text_lower)
            if match:
                name = match.group(1).capitalize()
                print(f"[STATE_MANAGER] Detected name: {name}")
                return name
        return None

    def _handle_name_set(self, name):
        """Handle setting a visitor name"""
        self._mark_conversation_active()
        self.change_state('GREETING')

        if self.face_recognition_node:
            try:
                self.face_recognition_node.set_visitor_name(name)
            except Exception as e:
                print(f"[STATE_MANAGER] set_name error: {e}")

        if self.ai_agent_node:
            self.ai_agent_node.set_context(name=name)

        if self.gui_node:
            self.gui_node.update_visitor_info(name=name)

        # ALWAYS use AI for greeting if available
        if self.ai_agent_node and self.ai_agent_node.enabled:
            self.ai_agent_node.ask(
                f"The visitor just told me their name is {name}. "
                f"Greet them warmly by name in one sentence."
            )
        else:
            msg = f"Nice to meet you, {name}!"
            if self.sound_emotion_queue:
                self.sound_emotion_queue.put({'type': 'SPEAK', 'text': msg})
            if self.gui_node:
                self.gui_node.add_chat_message('ROBOT', msg)

    def process_commands(self):
        while self.running:
            try:
                self._check_conversation_timeout()

                if not self.command_queue.empty():
                    cmd = self.command_queue.get_nowait()
                    cmd_type = cmd.get('type', '')

                    if cmd_type == 'CHANGE_STATE':
                        self.change_state(cmd.get('state', 'IDLE'))

                    elif cmd_type == 'WAKE_WORD_DETECTED':
                        print("[STATE_MANAGER] Wake word!")
                        self.change_state('LISTENING')
                        if self.voice_node:
                            self.voice_node.activate_wake_word()

                    elif cmd_type == 'SET_NAME':
                        name = cmd.get('name', '').strip()
                        if name:
                            self._handle_name_set(name)

                    elif cmd_type == 'USER_MESSAGE':
                        text = cmd.get('text', '').strip()
                        if not text:
                            continue

                        voice_lang = cmd.get('lang')  # passed by voice_node

                        # CHECK FOR NAME PATTERNS FIRST
                        detected_name = self._extract_name(text)
                        if detected_name:
                            self._handle_name_set(detected_name)
                            continue

                        self._mark_conversation_active()
                        self.change_state('THINKING')

                        if self.ai_agent_node and self.ai_agent_node.enabled:
                            self.ai_agent_node.ask(text, voice_lang=voice_lang)
                        else:
                            fallback = self._fallback(text)
                            if self.sound_emotion_queue:
                                self.sound_emotion_queue.put({'type': 'SPEAK', 'text': fallback})
                            if self.gui_node:
                                self.gui_node.add_chat_message('ROBOT', fallback)
                            self.change_state('GREETING')

                    elif cmd_type == 'VISITOR_ARRIVED':
                        if self.emotion_detection_node:
                            self.emotion_detection_node.notify_visitor_arrived()

                    elif cmd_type == 'VISITOR_LEFT':
                        self.in_conversation = False
                        if self.emotion_detection_node:
                            self.emotion_detection_node.notify_visitor_left()
                            self.emotion_detection_node.set_conversation_active(False)

                    elif cmd_type == 'SHUTDOWN':
                        self.running = False

            except queue.Empty:
                pass
            except Exception as e:
                print(f"[STATE_MANAGER] Error: {e}")

            time.sleep(0.05)

    def _fallback(self, text):
        t = text.lower()
        if any(w in t for w in ['hello', 'hi', 'hey']):
            return "Hello! Welcome. How may I assist you?"
        if any(w in t for w in ['help', 'assist']):
            return "I am here to help. What do you need?"
        if any(w in t for w in ['bye', 'goodbye']):
            return "Goodbye! Have a great day."
        if any(w in t for w in ['thank']):
            return "You are very welcome!"
        if any(w in t for w in ['where', 'direction', 'room', 'floor']):
            return "Please speak to the front desk for directions."
        return "How may I assist you?"

    def run(self):
        self.running = True
        print("[STATE_MANAGER] Running...")
        self.process_commands()

    def shutdown(self):
        self.running = False
        print("[STATE_MANAGER] Stopped")
