# Face Lock

Yuz tanima ile bilgisayarinizi otomatik kilitleyen ve acan Windows uygulamasi.

## Ozellikler

- **Otomatik kilitleme**: Kameradan yuzunuz gorulmezse ekrani kilitler
- **Otomatik acma**: Yuzunuzu taniyinca kilidi kaldirir
- **Intruder algilama**: Yabanci yuz algilayinca Telegram'dan bildirim gonderir
- **Multi-monitor destek**: Tum ekranlari kapsayan kilit ekrani
- **Hibrit guvenlik**: Kilit ekrani bypass edilirse Windows kilidi devreye girer
- **Acil durum unlock**: Telegram'dan `/unlock` komutu ile uzaktan acma
- **Profil yuz destegi**: Yandan bakarken bile calismaya devam eder
- **System tray**: Arka planda calisir, tray ikonu ile kontrol

## Kurulum

### Gereksinimler
- Windows 10/11
- Python 3.10+
- Webcam

### Bagimliliklar

```bash
pip install -r requirements.txt
```

**Not**: `dlib` kurulumu icin Visual Studio Build Tools + CMake gerekebilir.

## GPU Destegi (Opsiyonel)

Varsayilan olarak CPU uzerinde HOG modeli ile calisir (hizli ve etkili). NVIDIA GPU'nuz varsa CNN modeli ile daha iyi profil tanima icin:

1. [CUDA Toolkit 12.x](https://developer.nvidia.com/cuda-downloads) kurun
2. [cuDNN](https://developer.nvidia.com/cudnn) kurun
3. dlib'i CUDA ile yeniden derleyin:
   ```bash
   pip uninstall dlib -y
   pip install dlib --no-cache-dir
   ```
4. `settings.json`'da `"detection_model": "cnn"` yapin

Uygulama otomatik olarak GPU'yu algilar ve kullanir (`detection_model: "auto"` varsayilan).

## Kullanim

```bash
python main.py
```

Ilk calistirmada yuz kayit sihirbazi acilir. 5 farkli acidan yuzunuzu kaydedin:
1. On (direkt kameraya bakin)
2. Sag profil
3. Sol profil
4. Yarim sag
5. Yarim sol

Sonrasinda uygulama system tray'de calismaya baslar.

## Telegram Entegrasyonu

1. Tray ikonuna sag tik → "Telegram Ayarla"
2. [@BotFather](https://t.me/botfather)'dan yeni bot olusturup token alin
3. [@userinfobot](https://t.me/userinfobot)'dan chat ID'nizi ogrenin
4. Dialog'a yapistirip "Kaydet ve Test Et" butonuna basin

### Telegram Komutlari
- `/unlock` - Kilidi uzaktan ac
- `/status` - Su anki durumu ogren
- `/start` - Yardim menusu

## Konfigurasyon

`settings.json` dosyasindan veya kodu editleyerek:

```json
{
  "lock_timeout": 3,              
  "check_interval": 1.0,          
  "face_tolerance": 0.55,         
  "detection_model": "auto",      
  "trust_window": 8,              
  "use_profile_cascade": true,    
  "lock_on_no_face": true,        
  "lock_on_unknown_face": true    
}
```

| Ayar | Aciklama |
|------|----------|
| `lock_timeout` | Yuz gorulmezse kac sn sonra kilitlensin |
| `check_interval` | Kamerayi kac saniyede bir kontrol etsin |
| `face_tolerance` | Yuz eslestirme hassasiyeti (0.4 = siki, 0.6 = gevsek) |
| `detection_model` | `auto` / `hog` / `cnn` |
| `trust_window` | Owner goruldukten sonra kac sn profil/unknown tolere et |

## Mimari

```
face-lock/
├── main.py              # Giris noktasi, system tray
├── face_manager.py      # Yuz kayit ve tanima motoru
├── camera_monitor.py    # Kamera izleme dongusu
├── lock_screen.py       # Ozel kilit ekrani + Windows Lock fallback
├── telegram_notifier.py # Telegram bildirimi + uzaktan komutlar
├── config.py            # Konfigurasyon yonetimi
├── faces/               # Kayitli yuz verileri
└── logs/                # Intruder screenshot'lari
```

## Lisans

MIT
