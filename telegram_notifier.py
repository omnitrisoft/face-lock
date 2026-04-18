import requests
import threading
import time
from datetime import datetime
from config import get_config


class TelegramNotifier:
    def __init__(self):
        self.config = get_config()
        self._polling = False
        self._poll_thread = None
        self._last_update_id = 0

    def _get_api_url(self, method):
        token = self.config.get("telegram_bot_token", "")
        return f"https://api.telegram.org/bot{token}/{method}"

    def is_configured(self):
        return bool(
            self.config.get("telegram_enabled")
            and self.config.get("telegram_bot_token")
            and self.config.get("telegram_chat_id")
        )

    def send_intruder_alert(self, photo_path=None):
        """Yabanci yuz algilandi bildirimi gonder. Arka planda calisir."""
        if not self.is_configured():
            return
        thread = threading.Thread(
            target=self._send_alert, args=(photo_path,), daemon=True
        )
        thread.start()

    def _send_alert(self, photo_path):
        chat_id = self.config["telegram_chat_id"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        message = f"⚠️ UYARI: Tanimsiz kisi algilandi!\n📅 {now}"

        try:
            if photo_path:
                with open(photo_path, "rb") as photo:
                    requests.post(
                        self._get_api_url("sendPhoto"),
                        data={"chat_id": chat_id, "caption": message},
                        files={"photo": photo},
                        timeout=15,
                    )
            else:
                requests.post(
                    self._get_api_url("sendMessage"),
                    data={"chat_id": chat_id, "text": message},
                    timeout=15,
                )
        except Exception:
            pass

    def send_test_message(self):
        """Telegram baglantisini test eder."""
        if not self.is_configured():
            return False, "Telegram ayarlari eksik!"
        try:
            resp = requests.post(
                self._get_api_url("sendMessage"),
                data={
                    "chat_id": self.config["telegram_chat_id"],
                    "text": "✅ Face Lock - Telegram baglantisi basarili!\n\nAcil durum komutlari:\n/unlock - Kilidi ac\n/status - Durum bilgisi",
                },
                timeout=10,
            )
            if resp.status_code == 200:
                return True, "Mesaj gonderildi!"
            return False, f"Hata: {resp.status_code}"
        except Exception as e:
            return False, f"Baglanti hatasi: {e}"

    def start_polling(self, on_unlock=None, on_status=None):
        """Telegram'dan gelen komutlari dinler (arka plan thread'i)."""
        if self._polling or not self.is_configured():
            return
        self._polling = True
        self._poll_thread = threading.Thread(
            target=self._poll_loop, args=(on_unlock, on_status), daemon=True
        )
        self._poll_thread.start()

    def stop_polling(self):
        self._polling = False

    def _send_reply(self, text):
        try:
            requests.post(
                self._get_api_url("sendMessage"),
                data={"chat_id": self.config["telegram_chat_id"], "text": text},
                timeout=10,
            )
        except Exception:
            pass

    def _poll_loop(self, on_unlock, on_status):
        """Uzun polling ile Telegram mesajlarini dinler."""
        authorized_chat_id = str(self.config.get("telegram_chat_id", ""))

        while self._polling:
            try:
                resp = requests.get(
                    self._get_api_url("getUpdates"),
                    params={
                        "offset": self._last_update_id + 1,
                        "timeout": 25,
                    },
                    timeout=30,
                )
                data = resp.json()
                if not data.get("ok"):
                    time.sleep(5)
                    continue

                for update in data.get("result", []):
                    self._last_update_id = update["update_id"]
                    msg = update.get("message") or update.get("channel_post") or {}
                    chat_id = str(msg.get("chat", {}).get("id", ""))
                    text = (msg.get("text") or "").strip().lower()

                    # Sadece yetkili chat_id'den gelen komutlari isle
                    if chat_id != authorized_chat_id:
                        continue

                    if text == "/unlock":
                        if on_unlock:
                            on_unlock()
                        self._send_reply("🔓 Kilit acildi!")
                    elif text == "/status":
                        if on_status:
                            status = on_status()
                            self._send_reply(f"📊 Durum: {status}")
                    elif text == "/start":
                        self._send_reply(
                            "👋 Face Lock aktif!\n\n"
                            "Komutlar:\n"
                            "/unlock - Kilidi ac\n"
                            "/status - Durum bilgisi"
                        )

            except Exception:
                time.sleep(5)
