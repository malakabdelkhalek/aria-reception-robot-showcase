"""
Group State Machine
Manages the flow of group interaction
"""

from enum import Enum
import time


class State(Enum):
    IDLE        = "IDLE"
    SCANNING    = "SCANNING"
    GREETING    = "GREETING"
    INTRODUCING = "INTRODUCING"
    LISTENING   = "LISTENING"
    STORING     = "STORING"
    DONE        = "DONE"


class GroupState:
    def __init__(self):
        self.state          = State.IDLE
        self.faces          = []        # list of dicts: {id, encoding, name, known, emotion, location, speaking}
        self.unknown_queue  = []        # indices of unknown faces to introduce
        self.current_target = None      # index of face currently being addressed
        self.known_names    = []        # names of already-known visitors
        self.new_names      = []        # names learned this session
        self.state_time     = time.time()
        self.message        = ""        # current message being displayed

    def set_state(self, new_state: State):
        print(f"[STATE] {self.state.value} → {new_state.value}")
        self.state      = new_state
        self.state_time = time.time()

    def time_in_state(self) -> float:
        return time.time() - self.state_time

    def update_faces(self, detected_faces: list):
        """Update face list from detector. detected_faces = list of dicts."""
        self.faces = detected_faces
        self.known_names  = [f['name'] for f in self.faces if f['known']]
        self.unknown_queue = [i for i, f in enumerate(self.faces) if not f['known']]

    def next_unknown(self) -> int | None:
        """Return index of next unknown face to introduce, or None if done."""
        remaining = [i for i, f in enumerate(self.faces) if not f['known'] and not f.get('introduced')]
        return remaining[0] if remaining else None

    def mark_introduced(self, face_idx: int, name: str):
        """Mark a face as introduced with a name."""
        if 0 <= face_idx < len(self.faces):
            self.faces[face_idx]['known']      = True
            self.faces[face_idx]['name']       = name
            self.faces[face_idx]['introduced'] = True
            self.new_names.append(name)

    def set_speaking(self, face_idx: int | None):
        """Mark which face is currently speaking."""
        for i, f in enumerate(self.faces):
            f['speaking'] = (i == face_idx)

    def all_introduced(self) -> bool:
        return all(f['known'] for f in self.faces)

    def face_count(self) -> int:
        return len(self.faces)

    def known_count(self) -> int:
        return sum(1 for f in self.faces if f['known'])

    def unknown_count(self) -> int:
        return sum(1 for f in self.faces if not f['known'])
