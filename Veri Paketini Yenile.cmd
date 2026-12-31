@echo off
setlocal
cd /d "%~dp0"
echo Veriler hazirlaniyor. Model egitimi yapilmaz.
python src\veri_hazirla.py
if errorlevel 1 goto failed
python src\veri_hazirlama_kontrol.py
if errorlevel 1 goto failed
python src\ek_kaynak_paketle.py --zip
if errorlevel 1 goto failed
echo.
echo Hazir paket: data\hazir\olivecast_hazir.sqlite
echo Kontrol raporu: docs\raporlar\Veri Hazirlama Kontrolu.md
echo Ham veriler ve indirme islemleri korunur.
pause
exit /b 0
:failed
echo.
echo Hazirlama tamamlanamadi. Yukaridaki hata kaydini kontrol edin.
pause
exit /b 1
