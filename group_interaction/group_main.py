"""
ARIA Group Interaction Module
Detects a group, greets known visitors, introduces itself to unknown ones one by one.

Run: python3 group_main.py
Controls:
  Q — quit
  S — manually save current highlighted face
  R — reset session
"""

import cv2
import time
import sys
import os

from group_state    import GroupState, State
from group_detector import GroupDetector
from group_display  import GroupDisplay
from group_voice    import GroupVoice

# ── Camera setup ──────────────────────────────────────────────────────
def open_camera():
    """Open the USB camera."""
    cap = cv2.VideoCapture(0)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        print("[MAIN] USB camera opened")
        return cap

    print("[MAIN] ❌ No camera found")
    return None


# ── Script helpers ────────────────────────────────────────────────────

def build_greeting(state: GroupState, detector) -> str:
    """Build the opening group greeting message."""
    n       = state.face_count()
    known   = state.known_count()
    unknown = state.unknown_count()
    names   = state.known_names

    if n == 0:
        return ""

    if n == 1:
        if known:
            return f"Welcome back {names[0]}! Great to see you."
        return "Hello! Welcome — I don't think we've met. I'd love to know your name."

    # Group
    if known == 0:
        if n == 2:
            return "Hello both of you! I don't think we've met. I'd love to get to know you — let's go one by one."
        return f"Hello everyone! I see {n} of you. I don't think we've met. Let's get acquainted one by one!"

    if unknown == 0:
        name_list = ', '.join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
        return f"Welcome back {name_list}! Great to see you all."

    # Mix of known and unknown
    name_list = ', '.join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
    if unknown == 1:
        return f"Hello everyone! I already know {name_list}. I'd like to meet the one I haven't met yet!"
    return f"Hello everyone! I already know {name_list}. I'd like to meet the rest of you — let's go one by one!"


def build_introduction_prompt(face_idx: int, total: int, detector) -> str:
    """Build the prompt for a specific unknown person."""
    position = detector.get_position_label(face_idx, total)
    if total == 1:
        return "What's your name? You can just say it!"
    return f"The person {position} — please step forward and tell me your name!"


def build_confirmation(name: str, is_new: bool) -> str:
    if is_new:
        phrases = [
            f"Nice to meet you, {name}! I'll remember you from now on.",
            f"Great to meet you {name}! Welcome.",
            f"{name} — wonderful! I won't forget you.",
        ]
        import random
        return random.choice(phrases)
    return f"Welcome back, {name}!"


def build_finale(state: GroupState) -> str:
    all_names = state.known_names + state.new_names
    if not all_names:
        return "Great to meet everyone! Welcome."
    if len(all_names) == 1:
        return f"Great! Welcome, {all_names[0]}. How can I help you today?"
    name_list = ', '.join(all_names[:-1]) + f" and {all_names[-1]}"
    return f"Wonderful! Now I know everyone — welcome {name_list}! How can I help you all today?"


# ── Main loop ─────────────────────────────────────────────────────────

def main():
    print("=" * 50)
    print("  ARIA — Group Interaction Module")
    print("  Press Q to quit, R to reset")
    print("=" * 50)

    cap      = open_camera()
    detector = GroupDetector()
    display  = GroupDisplay()
    voice    = GroupVoice()
    state    = GroupState()

    if cap is None:
        print("Cannot start without camera.")
        sys.exit(1)

    state.set_state(State.SCANNING)
    display.show(None)

    # Timing
    SCAN_STABLE_TIME  = 2.0   # seconds faces must be stable before greeting
    INTRO_DELAY       = 0.8   # pause before calling next person
    last_face_count   = 0
    stable_since      = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.05)
            continue

        # Detect faces every frame (internal throttle in detector)
        faces = detector.detect(frame)

        # ── State machine ──────────────────────────────────────────

        if state.state == State.IDLE:
            state.set_state(State.SCANNING)

        elif state.state == State.SCANNING:
            n = len(faces)
            if n != last_face_count:
                last_face_count = n
                stable_since    = time.time()

            msg = "Scanning for visitors..." if n == 0 else f"Detected {n} {'person' if n==1 else 'people'} — hold still..."
            frame = display.render(frame, faces, msg)

            # Start greeting once faces are stable
            if n > 0 and (time.time() - stable_since) >= SCAN_STABLE_TIME:
                state.update_faces(faces)
                state.set_state(State.GREETING)

        elif state.state == State.GREETING:
            greeting = build_greeting(state, detector)
            state.message = greeting
            frame = display.render(frame, faces, greeting)
            voice.speak(greeting)

            if state.unknown_count() == 0:
                state.set_state(State.DONE)
            else:
                state.current_target = state.next_unknown()
                state.set_state(State.INTRODUCING)
                time.sleep(INTRO_DELAY)

        elif state.state == State.INTRODUCING:
            target = state.current_target
            if target is None:
                state.set_state(State.DONE)
                continue

            display.set_addressed(faces, target)
            prompt = build_introduction_prompt(target, len(faces), detector)
            frame  = display.render(frame, faces, prompt, "Say your name when you're ready")
            voice.speak(prompt)
            state.set_state(State.LISTENING)

        elif state.state == State.LISTENING:
            target = state.current_target
            display.set_addressed(faces, target)
            frame  = display.render(frame, faces, "Listening...", "Go ahead — say your name!")

            # Show frame while listening
            display.show(frame)
            key = display.key(1)
            if key == 'q':
                break

            # Listen for name
            heard = voice.listen(timeout=8.0)

            if heard:
                name = voice.extract_name(heard)
                if name:
                    # Save face
                    if target < len(faces):
                        enc = faces[target]['encoding']
                        detector.save_visitor(name, enc)
                        state.mark_introduced(target, name)

                    confirm = build_confirmation(name, True)
                    display.set_addressed(faces, None)
                    frame = display.render(frame, faces, confirm)
                    display.show(frame)
                    voice.speak(confirm)

                    # Next unknown
                    nxt = state.next_unknown()
                    if nxt is not None:
                        state.current_target = nxt
                        state.set_state(State.INTRODUCING)
                        time.sleep(INTRO_DELAY)
                    else:
                        state.set_state(State.DONE)
                else:
                    voice.speak("Sorry, I didn't catch that. Could you try again?")
                    # Stay in LISTENING
            else:
                voice.speak("I didn't hear anything. Let's try the next person.")
                nxt = state.next_unknown()
                if nxt is not None:
                    state.current_target = nxt
                    state.set_state(State.INTRODUCING)
                else:
                    state.set_state(State.DONE)

        elif state.state == State.DONE:
            finale = build_finale(state)
            frame  = display.render(frame, faces, finale, "Session complete — press R to restart")
            display.show(frame)
            voice.speak(finale)

            # Wait for R or Q
            while True:
                ret2, frame2 = cap.read()
                if ret2:
                    faces2 = detector.detect(frame2)
                    frame2 = display.render(frame2, faces2, "Session complete", "Press R to restart | Q to quit")
                    display.show(frame2)
                key = display.key(30)
                if key == 'q':
                    cap.release()
                    display.destroy()
                    return
                if key == 'r':
                    state  = GroupState()
                    state.set_state(State.SCANNING)
                    last_face_count = 0
                    stable_since    = time.time()
                    break

        # Show and handle keys
        if state.state not in (State.LISTENING, State.DONE):
            display.show(frame)

        key = display.key(1)
        if key == 'q':
            break
        if key == 'r':
            state = GroupState()
            state.set_state(State.SCANNING)
            last_face_count = 0
            stable_since    = time.time()
            voice.speak("Resetting session.")

    cap.release()
    display.destroy()
    print("[MAIN] Stopped.")


if __name__ == '__main__':
    main()
