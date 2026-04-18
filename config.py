import json
import os
import sys

# Kullanici verileri icin dogru klasoru belirle:
# - PyInstaller ile paketlendiginde: %APPDATA%\FaceLock (yazma yetkisi var)
# - Gelistirme modunda: proje klasoru
def _get_user_data_dir():
    if getattr(sys, "frozen", False):
        # Paketlenmis exe - APPDATA kullan
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(appdata, "FaceLock")
    # Dev mode - proje klasoru
    return os.path.dirname(os.path.abspath(__file__))


USER_DATA_DIR = _get_user_data_dir()
os.makedirs(USER_DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(USER_DATA_DIR, "settings.json")
FACES_DIR = os.path.join(USER_DATA_DIR, "faces")
LOGS_DIR = os.path.join(USER_DATA_DIR, "logs")
os.makedirs(FACES_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

DEFAULTS = {
    "lock_timeout": 3,             # Kullanici gorulmezse kac saniye sonra kilitlensin
    "check_interval": 1.0,         # Kamerayi kac saniyede bir kontrol etsin
    "face_tolerance": 0.55,        # Yuz eslestirme hassasiyeti (dusuk = daha siki)
    "telegram_bot_token": "",      # Telegram bot token
    "telegram_chat_id": "",        # Telegram chat ID
    "camera_index": 0,             # Kamera indeksi (0 = varsayilan)
    "lock_on_no_face": True,       # Yuz gorulmezse kilitle
    "lock_on_unknown_face": True,  # Yabanci yuz gorulurse kilitle
    "telegram_enabled": False,     # Telegram bildirimi aktif mi
    "save_intruder_photos": True,  # Yabanci yuz fotografi kaydet
    "detection_model": "auto",     # "auto" (GPU varsa cnn, yoksa hog), "hog", "cnn"
    "trust_window": 8,             # Sahip gorulduktn sonra kac saniye guven suresi (profil icin)
    "use_profile_cascade": True,   # Profil yuz tespiti icin Haar cascade kullan
}


def resolve_detection_model(preference):
    """
    detection_model secimine gore gercek modeli dondurur.
    "auto" = GPU varsa cnn, yoksa hog.
    """
    if preference == "hog":
        return "hog"
    if preference == "cnn":
        return "cnn"
    # auto: GPU kontrolu
    try:
        import dlib
        if dlib.DLIB_USE_CUDA and dlib.cuda.get_num_devices() > 0:
            return "cnn"
    except Exception:
        pass
    return "hog"


def load_config():
    config = DEFAULTS.copy()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            config.update(saved)
        except (json.JSONDecodeError, IOError):
            pass
    return config


def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def get_config():
    return load_config()
