# Face Lock - Build Rehberi

Windows MSI installer paketi olusturma adimlari.

## Gereksinimler

- **Python 3.10+** (Python 3.13 onerilen)
- **PyInstaller**: `pip install pyinstaller`
- **WiX Toolset v3.14** (MSI icin): https://github.com/wixtoolset/wix3/releases
  - `wix314.exe` indirip kurun (~30 MB)
  - .NET Framework 3.5 gerekebilir (Windows 10/11'de cogunlukla var)

## Hizli Build

```bash
build.bat
```

Bu script:
1. Eski build klasorlerini temizler
2. PyInstaller ile `dist\FaceLock\FaceLock.exe` olusturur
3. WiX ile `FaceLock.msi` installer olusturur

## Manuel Build Adimlari

### 1. Bagimliliklari kur
```bash
pip install -r requirements.txt
pip install pyinstaller
```

### 2. PyInstaller ile .exe paketle
```bash
pyinstaller face_lock.spec --clean --noconfirm
```

Cikti: `dist\FaceLock\` icinde calisan uygulama. Direkt `FaceLock.exe` ile calistirilabilir.

### 3. Inno Setup ile installer olustur
1. [Inno Setup](https://jrsoftware.org/isdl.php) indirin ve kurun
2. Inno Setup Compiler'i acin
3. `installer.iss` dosyasini acin
4. F9 veya Build > Compile'a basin

Cikti: `installer_output\FaceLock-Setup.exe`

## Test

```bash
dist\FaceLock\FaceLock.exe
```

## Dagitim

GitHub release olarak:
- `FaceLock-Setup.exe` - Ana installer (kullanicilar icin)
- Source code zip - Gelistiriciler icin

## Notlar

- **Anti-virus uyarilari**: PyInstaller ile paketlenen .exe dosyalarini bazi AV'ler false positive olarak isaretleyebilir. Bu durumda kod imzalama sertifikasi alinabilir.
- **Dosya boyutu**: ~200-300 MB (dlib + face_recognition modelleri buyuk)
- **Python 3.13** `pkg_resources` uyarisi verebilir, normal. Ileride pin'lenmis bir bagimlilik ile cozulur.
