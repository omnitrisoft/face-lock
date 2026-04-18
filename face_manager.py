import os
import pickle
import cv2
import face_recognition
import numpy as np

from config import FACES_DIR

OWNER_FILE = os.path.join(FACES_DIR, "owner.pkl")


class FaceManager:
    def __init__(self, tolerance=0.45, detection_model="hog"):
        self.tolerance = tolerance
        self.detection_model = detection_model  # "hog" veya "cnn"
        self.owner_encodings = []
        # Profil yuz detektoru (HOG profili iyi algilamaz, Haar cascade fallback)
        self.profile_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_profileface.xml"
        )
        self._load_owner()

    def detect_profile_face(self, frame):
        """HOG profil yuzleri kaciridigi icin Haar cascade ile sag/sol profil arar."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # Sag profile bak
        right_faces = self.profile_cascade.detectMultiScale(gray, 1.2, 4, minSize=(60, 60))
        if len(right_faces) > 0:
            return True
        # Sol profile bak (ters cevrilmis gray uzerinde)
        flipped = cv2.flip(gray, 1)
        left_faces = self.profile_cascade.detectMultiScale(flipped, 1.2, 4, minSize=(60, 60))
        return len(left_faces) > 0

    def _load_owner(self):
        if os.path.exists(OWNER_FILE):
            try:
                with open(OWNER_FILE, "rb") as f:
                    self.owner_encodings = pickle.load(f)
            except (pickle.UnpicklingError, IOError, EOFError):
                self.owner_encodings = []

    def is_enrolled(self):
        return len(self.owner_encodings) > 0

    def enroll(self, camera_index=0):
        """
        Kullanicinin yuzunu farkli acilardan kaydeder.
        Asamalar: on, sag profil, sol profil, hafif yukari, hafif asagi
        """
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            return False, "Kamera acilamadi!"

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        # Her asamada 6 ornek → toplam 30 ornek
        stages = [
            ("ON: Direkt kameraya bakin", 6),
            ("SAG PROFIL: Basinizi SAGA cevirin", 6),
            ("SOL PROFIL: Basinizi SOLA cevirin", 6),
            ("YARIM SAG: Hafifce saga donun", 6),
            ("YARIM SOL: Hafifce sola donun", 6),
        ]

        encodings = []
        frame_count = 0

        for stage_text, stage_samples in stages:
            stage_captured = 0
            # Her asama basinda hazirlik sayaci (3 saniye)
            prep_frames = 60
            while prep_frames > 0:
                ret, frame = cap.read()
                if not ret:
                    continue
                prep_frames -= 1
                display = frame.copy()
                cv2.putText(
                    display,
                    stage_text,
                    (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2,
                )
                cv2.putText(
                    display,
                    f"Hazirlaniyor... {prep_frames // 20 + 1}",
                    (10, 75),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )
                cv2.imshow("Yuz Kayit", display)
                if cv2.waitKey(30) & 0xFF == ord("q"):
                    cap.release()
                    cv2.destroyAllWindows()
                    return False, "Kullanici tarafindan iptal edildi"

            # Asamanin orneklerini topla
            while stage_captured < stage_samples:
                ret, frame = cap.read()
                if not ret:
                    continue

                frame_count += 1
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_frame)

                display = frame.copy()
                if len(face_locations) == 1 and frame_count % 4 == 0:
                    encoding = face_recognition.face_encodings(rgb_frame, face_locations)[0]
                    encodings.append(encoding)
                    stage_captured += 1
                    top, right, bottom, left = face_locations[0]
                    cv2.rectangle(display, (left, top), (right, bottom), (0, 255, 0), 3)
                elif len(face_locations) == 1:
                    top, right, bottom, left = face_locations[0]
                    cv2.rectangle(display, (left, top), (right, bottom), (255, 255, 0), 2)
                elif len(face_locations) == 0:
                    cv2.putText(
                        display,
                        "Yuz bulunamadi",
                        (10, 460),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 0, 255),
                        2,
                    )

                cv2.putText(
                    display,
                    stage_text,
                    (10, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 255),
                    2,
                )
                cv2.putText(
                    display,
                    f"Ornek: {stage_captured}/{stage_samples}  Toplam: {len(encodings)}",
                    (10, 75),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )
                cv2.imshow("Yuz Kayit", display)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    cap.release()
                    cv2.destroyAllWindows()
                    return False, "Kullanici tarafindan iptal edildi"

        cap.release()
        cv2.destroyAllWindows()

        if len(encodings) < 10:
            return False, f"Yeterli yuz yakalanamadi ({len(encodings)})"

        os.makedirs(FACES_DIR, exist_ok=True)
        self.owner_encodings = encodings
        with open(OWNER_FILE, "wb") as f:
            pickle.dump(encodings, f)

        return True, f"{len(encodings)} yuz ornegi kaydedildi (cok aci)!"

    def recognize(self, frame):
        """
        Frame'deki yuzleri analiz eder.
        Donduruyor: ("owner", frame) | ("unknown", face_image) | ("no_face", None)
        """
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

        # CNN modeli profil yuzlerde daha iyi ama yavas
        face_locations = face_recognition.face_locations(rgb_small, model=self.detection_model)
        if not face_locations:
            return "no_face", None

        face_encodings = face_recognition.face_encodings(rgb_small, face_locations)

        for encoding, location in zip(face_encodings, face_locations):
            distances = face_recognition.face_distance(self.owner_encodings, encoding)
            best_match = np.min(distances)

            if best_match <= self.tolerance:
                return "owner", None

        # Yabanci yuz bulundu - crop'la
        top, right, bottom, left = face_locations[0]
        # Koordinatlari orijinal boyuta geri cevir
        top *= 2
        right *= 2
        bottom *= 2
        left *= 2
        # Biraz margin ekle
        h, w = frame.shape[:2]
        margin = 30
        top = max(0, top - margin)
        left = max(0, left - margin)
        bottom = min(h, bottom + margin)
        right = min(w, right + margin)
        face_image = frame[top:bottom, left:right]

        return "unknown", face_image
