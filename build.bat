@echo off
REM ==========================================
REM Face Lock - Windows Build Script
REM ==========================================
REM
REM Bu script:
REM  1. Eski build klasorlerini temizler
REM  2. PyInstaller ile .exe paketi olusturur
REM  3. WiX ile MSI installer olusturur
REM ==========================================

setlocal

REM WiX yollarini bul
set "WIX_BIN=C:\Program Files (x86)\WiX Toolset v3.14\bin"
if not exist "%WIX_BIN%\candle.exe" (
    set "WIX_BIN=C:\Program Files (x86)\WiX Toolset v3.11\bin"
)

echo.
echo [1/4] Eski build dosyalari temizleniyor...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "*.wixobj" del /q *.wixobj
if exist "*.wixpdb" del /q *.wixpdb
if exist "FaceLock.msi" del /q FaceLock.msi
if exist "app_files.wxs" del /q app_files.wxs

echo.
echo [2/4] PyInstaller ile .exe paketi olusturuluyor...
pyinstaller face_lock.spec --clean --noconfirm
if errorlevel 1 (
    echo HATA: PyInstaller build basarisiz!
    exit /b 1
)

echo.
echo [3/4] Dosya listesi olusturuluyor (heat.exe)...
"%WIX_BIN%\heat.exe" dir "dist\FaceLock" -cg AppFiles -gg -scom -sreg -sfrag -srd -dr INSTALLFOLDER -out app_files.wxs
if errorlevel 1 (
    echo HATA: heat.exe basarisiz!
    exit /b 1
)

echo.
echo [4/4] MSI olusturuluyor (WiX)...
"%WIX_BIN%\candle.exe" -arch x64 -dSourceDir="dist\FaceLock" installer.wxs app_files.wxs
if errorlevel 1 (
    echo HATA: candle.exe basarisiz!
    exit /b 1
)

"%WIX_BIN%\light.exe" -ext WixUIExtension -cultures:en-us -b "dist\FaceLock" installer.wixobj app_files.wixobj -out FaceLock.msi
if errorlevel 1 (
    echo HATA: light.exe basarisiz!
    exit /b 1
)

echo.
echo ==========================================
echo BUILD TAMAMLANDI!
echo ==========================================
echo   Standalone: dist\FaceLock\FaceLock.exe
echo   Installer:  FaceLock.msi
echo ==========================================

endlocal
