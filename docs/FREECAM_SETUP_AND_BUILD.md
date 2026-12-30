# CDID Freecam Controller

Kontrol kamera freecam Roblox / CDID memakai gerak penuh HP Android (yaw, pitch, dan roll) di mode **Portrait** maupun **Landscape**, ditambah satu joystick `W/A/S/D` lewat Wi-Fi lokal. Seluruh sistem bekerja di layer OS eksternal (UDP + Win32 `SendInput` / `BitBlt`) tanpa memodifikasi Roblox.

## Fitur Kamera
- Motion penuh HP 4 arah rotasi (`ROTATION_0/90/180/270`): yaw/pitch (`TYPE_GYROSCOPE`) dan roll/Dutch angle (`TYPE_GAME_ROTATION_VECTOR` dengan auto-reset `R` saat datar).
- Joystick `W/A/S/D` mengikuti arah hadap kamera.
- Zoom lensa (`0.5x`, `1x`, `2x`, `3x`) + pinch-to-zoom dua jari (`MOUSEEVENTF_WHEEL`).
- Rasio bingkai kamera: `16:9`, `9:16`, `4:3`, `1:1`, `21:9` + toggle `Grid`.
- Mode `FOTO`: shutter + flash -> tangkap window Roblox ter-crop PNG ke `%USERPROFILE%\Pictures\CDID Freecam\`, lalu dikirim otomatis ke Galeri HP (`Pictures/CDID Freecam`) via LAN port `5007`.
- Mode `VIDEO`: shutter merah + timer `REC 00:00` -> rekam layar via Windows Game Bar (`Win + Alt + R`), lalu file `.mp4` terbaru otomatis dikirim ke Galeri HP (`Movies/CDID Freecam`).
- Preview langsung di HP dari thumbnail galeri di layar kamera.

## Izin Otomatis & Identitas Publisher
- **PC (`cdid-freecam-pc.exe`)**: otomatis meminta UAC Windows Firewall Private (UDP `5005,5006` + TCP `5007`). Dibangun tanpa UPX dengan metadata PE (`CompanyName: LixLabs`), manifest `asInvoker` + PerMonitorV2 DPI, ikon LixLabs, dan ditandatangani sertifikat Authenticode SHA-256 lokal (`CN=LixLabs, O=LixLabs, C=ID`).
  - Catatan: sertifikat self-signed menampilkan detail publisher dan mengurangi false positive heuristik, sedangkan menghilangkan peringatan SmartScreen "Unknown Publisher" di PC lain memerlukan sertifikat code-signing dari CA berbayar.
- **Android (`cdid-freecam-android.apk`)**: otomatis meminta `NEARBY_WIFI_DEVICES` di Android 13+, menyimpan media via scoped `MediaStore`, dan ditandatangani APK Signature Scheme v2 & v3 (`CN=LixLabs, OU=CDID Freecam, O=LixLabs, L=Jakarta, C=ID`).

## Build & Auto-Deploy
- Build PC `.exe` + Android `.apk` sekaligus: `npm run build:freecam`
- Build semua (PC + Android + web): `npm run build:all`
- Deploy penuh: `npm run deploy`
