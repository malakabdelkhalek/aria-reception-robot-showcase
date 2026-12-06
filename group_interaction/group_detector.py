"""
Group Detector
Handles face detection, recognition, and emotion per face
"""

import cv2
import numpy as np
import os
import pickle
import time

try:
    import face_recognition
    FR_AVAILABLE = True
except ImportError:
    FR_AVAILABLE = False
    print("[DETECTOR] pip install face-recognition")

try:
    from fer import FER
    FER_AVAILABLE = True
except ImportError:
    FER_AVAILABLE = False
    print("[DETECTOR] pip install fer  (emotion detection optional)")

VISITORS_DB = os.path.join(os.path.dirname(__file__), 'data', 'visitors.pkl')
THRESHOLD   = 0.50   # face match threshold (lower = stricter)
PROCESS_EVERY = 3    # process every Nth frame for speed


class GroupDetector:
    def __init__(self):
        self.known_encodings = []
        self.known_names     = []
        self.emotion_detector = FER(mtcnn=False) if FER_AVAILABLE else None
        self.frame_count     = 0
        self._last_faces     = []   # cache last detection result
        self._load_database()
        print(f"[DETECTOR] Loaded {len(self.known_names)} known visitors")
        print(f"[DETECTOR] Emotion detection: {FER_AVAILABLE}")

    # ── Database ───────────────────────────────────────────────────────

    def _load_database(self):
        if os.path.exists(VISITORS_DB):
            try:
                with open(VISITORS_DB, 'rb') as f:
                    data = pickle.load(f)
                self.known_encodings = data.get('encodings', [])
                self.known_names     = data.get('names', [])
            except Exception as e:
                print(f"[DETECTOR] DB load error: {e}")

    def save_visitor(self, name: str, encoding):
        self.known_names.append(name)
        self.known_encodings.append(encoding)
        os.makedirs(os.path.dirname(VISITORS_DB), exist_ok=True)
        with open(VISITORS_DB, 'wb') as f:
            pickle.dump({'encodings': self.known_encodings, 'names': self.known_names}, f)
        print(f"[DETECTOR] Saved new visitor: {name}")

    # ── Detection ──────────────────────────────────────────────────────

    def detect(self, frame) -> list:
        """
        Process a frame and return list of face dicts.
        Runs full detection every PROCESS_EVERY frames, returns cached otherwise.
        """
        self.frame_count += 1
        if self.frame_count % PROCESS_EVERY != 0:
            return self._last_faces

        if not FR_AVAILABLE or frame is None:
            return []

        # Resize for speed
        small  = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb    = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

        # Detect face locations
        locations = face_recognition.face_locations(rgb, model='hog')
        if not locations:
            self._last_faces = []
            return []

        # Get encodings
        encodings = face_recognition.face_encodings(rgb, locations)

        faces = []
        for i, (loc, enc) in enumerate(zip(locations, encodings)):
            # Scale location back to full size
            top, right, bottom, left = [v * 2 for v in loc]

            # Match against database
            name, known, confidence = self._match(enc)

            # Detect emotion for this face
            emotion = self._detect_emotion(frame, top, right, bottom, left)

            faces.append({
                'id':         i,
                'encoding':   enc,
                'name':       name,
                'known':      known,
                'confidence': confidence,
                'emotion':    emotion,
                'location':   (top, right, bottom, left),
                'speaking':   False,
                'introduced': False,
            })

        # Sort left to right by face position
        faces.sort(key=lambda f: f['location'][3])  # sort by left coordinate

        self._last_faces = faces
        return faces

    def _match(self, encoding) -> tuple:
        """Match encoding against database. Returns (name, known, confidence)."""
        if not self.known_encodings:
            return "Unknown", False, 0.0

        distances = face_recognition.face_distance(self.known_encodings, encoding)
        best_idx  = int(np.argmin(distances))
        best_dist = float(distances[best_idx])

        if best_dist < THRESHOLD:
            return self.known_names[best_idx], True, round(1 - best_dist, 2)
        return "Unknown", False, 0.0

    def _detect_emotion(self, frame, top, right, bottom, left) -> str:
        """Detect emotion from face region."""
        if not self.emotion_detector:
            return ""
        try:
            face_img = frame[max(0,top):bottom, max(0,left):right]
            if face_img.size == 0:
                return ""
            result = self.emotion_detector.detect_emotions(face_img)
            if result:
                emotions = result[0]['emotions']
                return max(emotions, key=emotions.get).capitalize()
        except Exception:
            pass
        return ""

    # ── Position helper ────────────────────────────────────────────────

    def get_position_label(self, face_idx: int, total: int) -> str:
        """Return natural position label: 'on the left', 'in the middle', etc."""
        if total == 1:
            return "in front of me"
        if total == 2:
            return "on the left" if face_idx == 0 else "on the right"
        if total == 3:
            labels = ["on the left", "in the middle", "on the right"]
            return labels[min(face_idx, 2)]
        # 4+
        section = face_idx / (total - 1)
        if section < 0.25:   return "on the far left"
        if section < 0.5:    return "to the left"
        if section < 0.75:   return "to the right"
        return "on the far right"
