import time
import threading
import ctypes
from ctypes import Structure, c_uint, sizeof, byref
import cv2
import os
from datetime import datetime

from face_manager import FaceManager
from config import get_config, resolve_detection_model, LOGS_DIR


class LASTINPUTINFO(Structure):
    _fields_ = [("cbSize", c_uint), ("dwTime", c_uint)]


def get_idle_seconds():
    """Klavye/mouse bosta olma suresini dondurur (saniye)."""
    lii = LASTINPUTINFO()
    lii.cbSize = sizeof(LASTINPUTINFO)
    ctypes.windll.user32.GetLastInputInfo(byref(lii))
    millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
    return millis / 1000.0


class CameraMonitor:
    """
    Kamerayi arka planda izler ve yuz tanima sonuclarina gore callback'leri cagirir.

    Durumlar:
        PRESENT  - Kullanici burada
        AWAY     - Kullanici gorulmuyor, timer calisiyor
        LOCKED   - Kilit ekrani aktif
    """

    STATE_PRESENT = "PRESENT"
    STATE_AWAY = "AWAY"
    STATE_LOCKED = "LOCKED"

    def __init__(self):
        self.config = get_config()
        model = resolve_detection_model(self.config.get("detection_model", "auto"))
        print(f"[FaceLock] Yuz algilama modeli: {model}")
        self.face_manager = FaceManager(
            tolerance=self.config["face_tolerance"],
            detection_model=model,
        )
        self.state = self.STATE_PRESENT
        self.running = False
        self.thread = None
        self.last_owner_seen = time.time()
        self.cap = None

        # Callback fonksiyonlari (main.py tarafindan atanir)
        self.on_lock = None           # Kilit ekranini ac
        self.on_unlock = None         # Kilit ekranini kapat
        self.on_intruder = None       # Yabanci yuz algilandi (image_path)

        # Ardisik tespit sayaclari (yanlis pozitifleri azaltmak icin)
        self._unknown_count = 0
        self._unknown_threshold = 3   # Kac ardisik unknown sonra intruder say
        self._last_intruder_alert = 0  # Telegram spam'i engellemek icin

    def start(self):
        if self.running:
            return
        if not self.face_manager.is_enrolled():
            return
        self.running = True
        self.state = self.STATE_PRESENT
        self.last_owner_seen = time.time()
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        self._release_camera()

    def _get_camera(self):
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.config["camera_index"], cv2.CAP_DSHOW)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        return self.cap

    def _release_camera(self):
        if self.cap and self.cap.isOpened():
            self.cap.release()
            self.cap = None

    def _save_intruder_photo(self, face_image):
        os.makedirs(LOGS_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = os.path.join(LOGS_DIR, f"intruder_{timestamp}.jpg")
        cv2.imwrite(path, face_image)
        return path

    def _monitor_loop(self):
        while self.running:
            try:
                cap = self._get_camera()
                if not cap.isOpened():
                    time.sleep(2)
                    self._release_camera()
                    continue

                ret, frame = cap.read()
                if not ret:
                    time.sleep(1)
                    self._release_camera()
                    continue

                result, face_image = self.face_manager.recognize(frame)

                # Trust window icindeyken profil yuzunu de dikkate al
                trust_window = self.config.get("trust_window", 8)
                in_trust = (time.time() - self.last_owner_seen) < trust_window

                if result == "no_face" and in_trust and self.config.get("use_profile_cascade", True):
                    # HOG yuz bulamadi ama trust window icinde Haar profile bak
                    if self.face_manager.detect_profile_face(frame):
                        result = "owner_profile"  # Profil goruldu, owner kabul et

                if result == "owner" or result == "owner_profile":
                    self._handle_owner_detected()
                elif result == "unknown":
                    # Trust window icindeyse unknown'i profil gorme varsay
                    if in_trust:
                        self._handle_owner_detected()
                    else:
                        self._handle_unknown_face(face_image)
                elif result == "no_face":
                    self._handle_no_face()

            except Exception:
                time.sleep(2)

            time.sleep(self.config["check_interval"])

    def _handle_owner_detected(self):
        self.last_owner_seen = time.time()
        self._unknown_count = 0  # Unknown sayacini sifirla

        if self.state == self.STATE_LOCKED:
            self.state = self.STATE_PRESENT
            if self.on_unlock:
                self.on_unlock()
        elif self.state == self.STATE_AWAY:
            self.state = self.STATE_PRESENT

    def _handle_unknown_face(self, face_image):
        """
        Yabanci yuz tespit edildi. Ama bu gecici bir profil goruntusu olabilir!
        Ardisik threshold kadar gorursen intruder kabul et.
        """
        self._unknown_count += 1

        # Henuz threshold'a ulasmadiysa, sadece bekle (presence timer'i sifirlama)
        # Yuz gorunuyor ama taninmiyor → belki kullanici profil modunda
        if self._unknown_count < self._unknown_threshold:
            # Yuz var (belki profil), kilitleme. Ama last_owner_seen'i de sifirlama.
            return

        # Threshold asildi → gercek intruder
        # Telegram spam'i engelle (5 saniyede bir)
        now = time.time()
        if now - self._last_intruder_alert > 5:
            self._last_intruder_alert = now

            photo_path = None
            if self.config.get("save_intruder_photos", True) and face_image is not None:
                photo_path = self._save_intruder_photo(face_image)

            if self.on_intruder:
                self.on_intruder(photo_path)

        # Eger zaten kilitli degilse, kilitle
        if self.state != self.STATE_LOCKED and self.config.get("lock_on_unknown_face", True):
            self.state = self.STATE_LOCKED
            if self.on_lock:
                self.on_lock()

    def _handle_no_face(self):
        # Yuz yok → unknown sayacini sifirla
        self._unknown_count = 0
        if self.state == self.STATE_PRESENT:
            elapsed = time.time() - self.last_owner_seen
            if elapsed >= self.config["lock_timeout"]:
                if self.config.get("lock_on_no_face", True):
                    self.state = self.STATE_LOCKED
                    if self.on_lock:
                        self.on_lock()
                else:
                    self.state = self.STATE_AWAY
        elif self.state == self.STATE_AWAY:
            elapsed = time.time() - self.last_owner_seen
            if elapsed >= self.config["lock_timeout"] and self.config.get("lock_on_no_face", True):
                self.state = self.STATE_LOCKED
                if self.on_lock:
                    self.on_lock()
