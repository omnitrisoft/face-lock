import sys
import os
import threading

# Proje dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw
import pystray

from config import get_config, save_config, CONFIG_FILE, resolve_detection_model
from face_manager import FaceManager
from camera_monitor import CameraMonitor
from lock_screen import LockScreen
from telegram_notifier import TelegramNotifier


class FaceLockApp:
    def __init__(self):
        self.config = get_config()
        self.monitor = CameraMonitor()
        self.lock_screen = LockScreen()
        self.telegram = TelegramNotifier()
        self.tray_icon = None
        self.monitoring = False

        # Callback'leri bagla
        self.monitor.on_lock = self._on_lock
        self.monitor.on_unlock = self._on_unlock
        self.monitor.on_intruder = self._on_intruder

    def _create_icon_image(self, color="green"):
        """System tray icin basit bir ikon olusturur."""
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        colors = {
            "green": "#4CAF50",   # Aktif
            "red": "#F44336",     # Kilitli
            "gray": "#9E9E9E",    # Pasif
            "orange": "#FF9800",  # Uyari
        }
        c = colors.get(color, colors["gray"])

        # Yuvarlak ikon
        draw.ellipse([4, 4, size - 4, size - 4], fill=c)
        # Goz simgesi
        draw.ellipse([18, 22, 46, 42], fill="white")
        draw.ellipse([26, 26, 38, 38], fill="black")

        return img

    def _on_lock(self):
        """Kilit ekranini ac."""
        self.lock_screen.lock()
        self._update_tray_icon("red")

    def _on_unlock(self):
        """Kilit ekranini kapat."""
        self.lock_screen.unlock()
        self._update_tray_icon("green")
        # Monitor durumunu da PRESENT'a al (Telegram'dan gelen unlock icin)
        if self.monitor.state == self.monitor.STATE_LOCKED:
            self.monitor.state = self.monitor.STATE_PRESENT
            import time as _t
            self.monitor.last_owner_seen = _t.time()

    def _get_status(self):
        """Telegram /status komutu icin durum bilgisi."""
        if not self.monitoring:
            return "Izleme kapali"
        state_map = {
            self.monitor.STATE_PRESENT: "Kullanici burada ✅",
            self.monitor.STATE_AWAY: "Kullanici yok, timer calisiyor ⏳",
            self.monitor.STATE_LOCKED: "Ekran kilitli 🔒",
        }
        return state_map.get(self.monitor.state, "Bilinmiyor")

    def _on_intruder(self, photo_path):
        """Yabanci yuz algilandi."""
        self._update_tray_icon("orange")
        self.telegram.send_intruder_alert(photo_path)
        # Kisa sure sonra ikonu geri al
        threading.Timer(3.0, lambda: self._update_tray_icon(
            "red" if self.lock_screen.is_locked else "green"
        )).start()

    def _update_tray_icon(self, color):
        if self.tray_icon:
            try:
                self.tray_icon.icon = self._create_icon_image(color)
            except Exception:
                pass

    def _start_monitoring(self, icon=None, item=None):
        if self.monitoring:
            return
        if not self.monitor.face_manager.is_enrolled():
            self._enroll_face()
            if not self.monitor.face_manager.is_enrolled():
                return
        self.monitoring = True
        self.monitor.start()
        self._update_tray_icon("green")

    def _stop_monitoring(self, icon=None, item=None):
        if not self.monitoring:
            return
        self.monitoring = False
        self.monitor.stop()
        if self.lock_screen.is_locked:
            self.lock_screen.unlock()
        self._update_tray_icon("gray")

    def _enroll_face(self, icon=None, item=None):
        """Yuz kayit islemini baslat."""
        was_monitoring = self.monitoring
        if was_monitoring:
            self._stop_monitoring()

        # Enrollment icin hizli HOG modeli yeterli (kullanici direkt kameraya bakiyor)
        face_manager = FaceManager(
            tolerance=self.config["face_tolerance"],
            detection_model="hog",
        )
        success, message = face_manager.enroll(camera_index=self.config["camera_index"])
        print(f"Enrollment: {message}")

        if success:
            # Monitor icin uygun modelli face_manager kullan (auto = GPU varsa cnn)
            model = resolve_detection_model(self.config.get("detection_model", "auto"))
            self.monitor.face_manager = FaceManager(
                tolerance=self.config["face_tolerance"],
                detection_model=model,
            )

        if was_monitoring and success:
            self._start_monitoring()

    def _setup_telegram(self, icon=None, item=None):
        """Telegram ayarlarini GUI dialog ile al."""
        # Ayri thread'de tkinter dialog acilir
        threading.Thread(target=self._show_telegram_dialog, daemon=True).start()

    def _show_telegram_dialog(self):
        import tkinter as tk
        from tkinter import messagebox

        dialog = tk.Tk()
        dialog.title("Telegram Ayarlari - Face Lock")
        dialog.geometry("450x320")
        dialog.configure(bg="#2b2b2b")
        dialog.attributes("-topmost", True)

        label_style = {"bg": "#2b2b2b", "fg": "white", "font": ("Segoe UI", 10)}
        entry_style = {"font": ("Segoe UI", 10), "width": 50}

        tk.Label(dialog, text="Telegram Bot Token:", **label_style).pack(pady=(20, 5), anchor="w", padx=20)
        token_entry = tk.Entry(dialog, **entry_style)
        token_entry.pack(padx=20, fill="x")
        token_entry.insert(0, self.config.get("telegram_bot_token", ""))

        tk.Label(dialog, text="Chat ID:", **label_style).pack(pady=(15, 5), anchor="w", padx=20)
        chat_entry = tk.Entry(dialog, **entry_style)
        chat_entry.pack(padx=20, fill="x")
        chat_entry.insert(0, self.config.get("telegram_chat_id", ""))

        info = tk.Label(
            dialog,
            text="Bot Token: @BotFather'dan al\nChat ID: @userinfobot'a mesaj at",
            bg="#2b2b2b",
            fg="#888888",
            font=("Segoe UI", 9),
            justify="left",
        )
        info.pack(pady=(15, 5), anchor="w", padx=20)

        status_label = tk.Label(dialog, text="", bg="#2b2b2b", fg="yellow", font=("Segoe UI", 9))
        status_label.pack(pady=5)

        def save_and_test():
            token = token_entry.get().strip()
            chat_id = chat_entry.get().strip()
            if not token or not chat_id:
                status_label.config(text="⚠ Token ve Chat ID bos olamaz!", fg="red")
                return

            self.config["telegram_bot_token"] = token
            self.config["telegram_chat_id"] = chat_id
            self.config["telegram_enabled"] = True
            save_config(self.config)

            status_label.config(text="⏳ Test mesaji gonderiliyor...", fg="yellow")
            dialog.update()

            # Eski polling'i durdur
            self.telegram.stop_polling()
            self.telegram = TelegramNotifier()
            success, msg = self.telegram.send_test_message()

            if success:
                status_label.config(text=f"✓ {msg}", fg="#4CAF50")
                self.telegram.start_polling(
                    on_unlock=self._on_unlock,
                    on_status=self._get_status,
                )
                dialog.after(1500, dialog.destroy)
            else:
                status_label.config(text=f"✗ {msg}", fg="red")

        btn_frame = tk.Frame(dialog, bg="#2b2b2b")
        btn_frame.pack(pady=10)

        tk.Button(
            btn_frame,
            text="Kaydet ve Test Et",
            command=save_and_test,
            bg="#4CAF50",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=15,
            pady=5,
            border=0,
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame,
            text="Iptal",
            command=dialog.destroy,
            bg="#555555",
            fg="white",
            font=("Segoe UI", 10),
            padx=15,
            pady=5,
            border=0,
        ).pack(side="left", padx=5)

        dialog.mainloop()

    def _quit(self, icon=None, item=None):
        self._stop_monitoring()
        if self.tray_icon:
            self.tray_icon.stop()

    def _is_monitoring(self, item):
        return self.monitoring

    def run(self):
        """Uygulamayi baslat."""
        print("Face Lock baslatiliyor...")

        # Ilk calistirma kontrolu
        if not self.monitor.face_manager.is_enrolled():
            print("Ilk calistirma - yuz kaydi gerekli!")
            self._enroll_face()
            if not self.monitor.face_manager.is_enrolled():
                print("Yuz kaydi basarisiz. Lütfen tekrar deneyin.")
                return

        menu = pystray.Menu(
            pystray.MenuItem(
                "Izlemeyi Baslat",
                self._start_monitoring,
                visible=lambda item: not self.monitoring,
            ),
            pystray.MenuItem(
                "Izlemeyi Durdur",
                self._stop_monitoring,
                visible=lambda item: self.monitoring,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Yuz Kaydet", self._enroll_face),
            pystray.MenuItem("Telegram Ayarla", self._setup_telegram),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Cikis", self._quit),
        )

        self.tray_icon = pystray.Icon(
            "FaceLock",
            self._create_icon_image("gray"),
            "Face Lock",
            menu,
        )

        # Telegram polling'i baslat (eger yapilandirildiysa)
        if self.telegram.is_configured():
            self.telegram.start_polling(
                on_unlock=self._on_unlock,
                on_status=self._get_status,
            )

        # Otomatik basla
        threading.Timer(1.0, self._start_monitoring).start()

        print("System tray'de calisiyor. Sag tikla ile menu acabilirsin.")
        self.tray_icon.run()


if __name__ == "__main__":
    app = FaceLockApp()
    app.run()
