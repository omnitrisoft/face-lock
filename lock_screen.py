import ctypes
import threading
import tkinter as tk
import keyboard
import time


def windows_lock():
    """Windows'un gercek kilit ekranini aktive eder."""
    ctypes.windll.user32.LockWorkStation()


class LockScreen:
    """
    Hibrit kilit ekrani:
    - Katman 1: Fullscreen overlay (yuz tanima ile acilir)
    - Katman 2: Overlay bypass edilirse Windows Lock devreye girer
    """

    def __init__(self):
        self.root = None
        self.is_locked = False
        self.authorized_unlock = False  # Yuz tanima ile mi acildi?
        self._lock_thread = None
        self._watchdog_thread = None
        self._hotkeys_blocked = False

    def lock(self):
        """Kilit ekranini goster."""
        if self.is_locked:
            return
        self.is_locked = True
        self.authorized_unlock = False
        self._lock_thread = threading.Thread(target=self._show_lock_screen, daemon=True)
        self._lock_thread.start()
        self._block_hotkeys()

    def unlock(self):
        """Yuz tanima basarili - kilit ekranini kapat."""
        if not self.is_locked:
            return
        self.authorized_unlock = True
        self.is_locked = False
        self._unblock_hotkeys()
        # Pencere kapatmayi mainloop'un polling'i halleder (thread-safe)

    def _destroy_window(self):
        if self.root:
            try:
                self.root.destroy()
            except Exception:
                pass
            self.root = None

    def _get_virtual_screen(self):
        """Tum monitorleri kapsayan sanal ekran boyutunu dondurur."""
        user32 = ctypes.windll.user32
        # SM_XVIRTUALSCREEN=76, SM_YVIRTUALSCREEN=77
        # SM_CXVIRTUALSCREEN=78, SM_CYVIRTUALSCREEN=79
        x = user32.GetSystemMetrics(76)  # Sol kenar (negatif olabilir)
        y = user32.GetSystemMetrics(77)  # Ust kenar
        w = user32.GetSystemMetrics(78)  # Toplam genislik
        h = user32.GetSystemMetrics(79)  # Toplam yukseklik
        return x, y, w, h

    def _show_lock_screen(self):
        self.root = tk.Tk()
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)
        self.root.configure(bg="black")

        # Tum monitorleri kapla (multi-monitor destek)
        vx, vy, vw, vh = self._get_virtual_screen()
        self.root.geometry(f"{vw}x{vh}+{vx}+{vy}")

        # Kilit ikonu ve mesaj
        frame = tk.Frame(self.root, bg="black")
        frame.place(relx=0.5, rely=0.5, anchor="center")

        lock_icon = tk.Label(
            frame,
            text="\U0001F512",  # Kilit emoji
            font=("Segoe UI Emoji", 72),
            bg="black",
            fg="white",
        )
        lock_icon.pack(pady=(0, 20))

        title = tk.Label(
            frame,
            text="Bilgisayar Kilitli",
            font=("Segoe UI", 28, "bold"),
            bg="black",
            fg="white",
        )
        title.pack(pady=(0, 10))

        subtitle = tk.Label(
            frame,
            text="Yuz tanima ile acilacak...",
            font=("Segoe UI", 14),
            bg="black",
            fg="#888888",
        )
        subtitle.pack(pady=(0, 30))

        status = tk.Label(
            frame,
            text="Kamera aktif - Yuzunuzu gosterin",
            font=("Segoe UI", 11),
            bg="black",
            fg="#555555",
        )
        status.pack()

        # Pencere kapatma denemelerini engelle
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_attempt)

        # Focus'u zorla al
        self.root.focus_force()
        self.root.grab_set()

        # Polling: unlock istendi mi diye surekli kontrol et (thread-safe)
        def _poll_unlock():
            if self.authorized_unlock or not self.is_locked:
                try:
                    self.root.grab_release()
                    self.root.destroy()
                except Exception:
                    pass
                return
            self.root.after(200, _poll_unlock)

        self.root.after(200, _poll_unlock)

        # Watchdog baslat - overlay'in hayatta olup olmadigini kontrol eder
        self._watchdog_thread = threading.Thread(target=self._watchdog, daemon=True)
        self._watchdog_thread.start()

        self.root.mainloop()
        self.root = None

        # Mainloop bittiyse ve authorized_unlock degilse → Windows Lock
        if not self.authorized_unlock and self.is_locked:
            self.is_locked = False
            self._unblock_hotkeys()
            windows_lock()

    def _watchdog(self):
        """
        Overlay'in hayatta olup olmadigini kontrol eder.
        Eger overlay yuz tanima OLMADAN kapanirsa, Windows Lock devreye girer.
        """
        while self.is_locked:
            time.sleep(1)
            if not self.is_locked:
                break
            # Root penceresi oldu mu kontrol et
            try:
                if self.root is None or not self.root.winfo_exists():
                    if not self.authorized_unlock:
                        self.is_locked = False
                        self._unblock_hotkeys()
                        windows_lock()
                    break
            except Exception:
                if not self.authorized_unlock:
                    self.is_locked = False
                    self._unblock_hotkeys()
                    windows_lock()
                break

    def _on_close_attempt(self):
        """Pencere kapatma denemesini engelle."""
        pass  # Hicbir sey yapma

    def _block_hotkeys(self):
        """Alt+Tab, Win tusu gibi kisayollari engelle."""
        if self._hotkeys_blocked:
            return
        try:
            keyboard.block_key("left windows")
            keyboard.block_key("right windows")
            keyboard.block_key("alt")
            keyboard.block_key("tab")
            self._hotkeys_blocked = True
        except Exception:
            pass

    def _unblock_hotkeys(self):
        """Engellenen kisayollari geri ac."""
        if not self._hotkeys_blocked:
            return
        try:
            keyboard.unblock_key("left windows")
            keyboard.unblock_key("right windows")
            keyboard.unblock_key("alt")
            keyboard.unblock_key("tab")
            self._hotkeys_blocked = True
        except Exception:
            pass
        self._hotkeys_blocked = False
