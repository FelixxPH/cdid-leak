# CDID Freecam Controller

Kontrol kamera freecam Roblox / CDID memakai gerak penuh HP Android (yaw, pitch, dan roll) ditambah satu joystick `W/A/S/D` lewat Wi-Fi lokal. Seluruh sistem bekerja di layer OS eksternal (UDP + Win32 `SendInput` / `BitBlt`) tanpa memodifikasi Roblox.

## Fitur Kamera
- Motion penuh HP: yaw/pitch (`TYPE_GYROSCOPE`) dan roll/Dutch angle (`TYPE_GAME_ROTATION_VECTOR` dengan auto-reset `R` saat datar).
- Joystick `W/A/S/D` mengikuti arah hadap kamera.
- Zoom lensa (`0.5x`, `1x`, `2x`, `3x`) + pinch-to-zoom dua jari (`MOUSEEVENTF_WHEEL`).
- Rasio bingkai kamera: `16:9`, `9:16`, `4:3`, `1:1`, `21:9` + toggle `Grid`.
- Mode `FOTO`: shutter + flash -> tangkap window Roblox ter-crop PNG ke `%USERPROFILE%\Pictures\CDID Freecam\`.
- Mode `VIDEO`: shutter merah + timer `REC 00:00` -> rekam layar via Windows Game Bar (`Win + Alt + R`).
- Bar atas minimal: `Reset` (recenter + zoom `1x`), `P` (`Shift + P`), dan `IP` (fallback AP Isolation).

## Izin Otomatis
- **PC (`cdid-freecam-pc.exe`)**: otomatis meminta UAC Windows Firewall Private UDP `5005,5006`. Flag opsional: `--install`, `--skip-firewall`.
- **Android (`cdid-freecam-android.apk`)**: otomatis meminta `NEARBY_WIFI_DEVICES` di Android 13+ dan memakai `MulticastLock`.

## Build & Auto-Deploy
- Build PC `.exe` + Android `.apk` sekaligus: `npm run build:freecam`
- Build semua (PC + Android + web): `npm run build:all`
- Deploy penuh (auto-build PC `.exe` + Android `.apk` + data + Vite + Cloudflare Pages): `npm run deploy`
- Jika file melebihi batas 25 MiB Cloudflare Pages, unggah ke R2 atau GitHub Releases lalu jalankan `node scripts/stage-freecam-downloads.mjs --pc-url "https://..." --android-url "https://..."`.
