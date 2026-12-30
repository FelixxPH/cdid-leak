# CDID Leak & Freecam Studio

Platform katalog **Car Driving Indonesia (CDID)** di [cdid-leak.pages.dev](https://cdid-leak.pages.dev) yang dilengkapi **CDID Freecam Studio v2.0.0** — kontroler kamera sinematik berbasis browser HP (tanpa install APK) dengan aplikasi desktop PC Windows profesional, installer custom UI, dan auto-update otomatis.

## Batasan Keamanan & Legalitas

CDID Freecam Studio bekerja **100% di layer eksternal sistem operasi**:
- **Tidak** memodifikasi, decompile, patch, inject, hooking, atau membaca memori Roblox maupun klien pihak ketiga.
- Kontrol kamera memakai Win32 `SendInput` standar dengan isolasi fokus window Roblox (`RobloxPlayerBeta.exe` / `RobloxStudioBeta.exe` / `Windows10Universal.exe`).
- Preview kamera menggunakan Win32 GDI `BitBlt`.
- Jika koneksi terputus atau timeout lebih dari 1 detik, seluruh tombol otomatis dilepas (*all keys up*).

## Fitur Utama (v2.0.0)

- **Web Controller di HP (Tanpa Install):** Android & iOS cukup membuka URL IP LAN atau memindai QR Code dari aplikasi PC.
- **HTTPS/WSS Lokal (`:5443`) + HTTP/WS (`:5007`):** Sertifikat ECDSA P-256 self-signed dibuat otomatis agar sensor gyroscope mobile browser berjalan di `https://<IP-PC>:5443`. Tersedia pula fallback sentuh (*touch drag*) bila gyroscope tidak diizinkan.
- **Viewfinder Kamera Asli:** Preview Roblox live (~18 FPS), pilihan aspect ratio (`16:9`, `9:16`, `4:3`, `1:1`, `21:9`), grid *rule of thirds*, zoom (`0.5x`, `1x`, `2x`, `3x`, & pinch-to-zoom), mode `FOTO` (PNG ter-crop) & `VIDEO` (Game Bar `Win+Alt+R`), serta galeri + tombol **Simpan ke HP**.
- **Kalibrasi Pitch ±90°:** Auto-sweep naik/turun ke batas 90° diikuti kalibrasi rentang 2 langkah yang tersimpan di `localStorage`.
- **Advanced PC Studio UI:** Dua kolom (`DESIGN.md` Industrial Matte + Cobalt Blue) dengan QR Code bawaan, tombol Salin URL & Salin IP, telemetri live, indikator tombol aktif (`W/A/S/D/Q/E/Z/C`), kontrol cepat (`Start Cine`, `Reset Cine`, `Kalibrasi 90°`, `Lepas Tombol`, `Folder Foto`), slider sensitivitas gyro, dan log aktivitas.
- **Custom UI Installer & Uninstaller:** Satu file `cdid-freecam-setup.exe` dengan UI dark matte, pilihan shortcut Desktop/Start Menu, konfigurasi Firewall LAN otomatis, serta pendaftaran ke Windows Installed Apps (`HKCU\...\Uninstall`).
- **Auto-Update Tiap Jalan:** Setiap kali aplikasi PC dibuka, sistem memeriksa `/downloads/release.json`, mengunduh pembaruan dengan verifikasi **SHA-256**, dan menjalankan updater `--update` secara otomatis.

## Cara Pakai Cepat

1. Unduh **`cdid-freecam-setup.exe`** dari halaman `/freecam`.
2. Jalankan installer, klik **Install Sekarang**, dan izinkan prompt Firewall Windows jika muncul.
3. Buka **CDID Freecam Studio** di PC, lalu pastikan PC dan HP berada di **Wi-Fi yang sama**.
4. Di HP, **scan QR Code** atau salin/buka alamat **`https://<IP-PC>:5443`** di Chrome (Android) atau Safari (iOS).
   - *Catatan sertifikat lokal:* Saat pertama kali membuka HTTPS lokal, browser akan menampilkan peringatan sertifikat self-signed. Pilih **Lanjutan / Advanced → Lanjutkan ke alamat** agar sensor gyroscope aktif.
5. Pastikan mode freecam/cinematic di CDID sedang **MATI**, lalu tekan **Start Cine** di HP.

## Mapping Kontrol

| Aksi | Input HP | Input PC (Win32) |
| :--- | :--- | :--- |
| Gerak horizontal | Joystick virtual | `W`, `A`, `S`, `D` |
| Naik / Turun | Tombol `E` / `Q` | `E` / `Q` |
| Arah kamera | Gyroscope HP / geser layar | Gerak mouse relatif + tahan RMB |
| Zoom lensa | `0.5x` / `1x` / `2x` / `3x` / pinch | Scroll mouse wheel |
| Start Cine | Tombol **Start Cine** | `Shift + L` (sekali) |
| Reset Cine | Tombol **Reset** | `Shift + L` (2x) |
| Stop Cine | Tombol **Stop** | Lepas semua tombol + `Shift + L` |
| Kalibrasi 90° | Tombol **Kalibrasi** | Sapu pitch atas/bawah/tengah |
| Foto | Shutter (mode `FOTO`) | Capture GDI `BitBlt` PNG |
| Video | Shutter (mode `VIDEO`) | `Win + Alt + R` (Xbox Game Bar) |

## Struktur Proyek

```text
apps/pc-receiver/
├── main.py                      # Entrypoint PC Studio & Installer
├── cdid_freecam_pc.spec         # Spec PyInstaller (bundling web_ui & assets)
├── build_exe.ps1                # Build & sign cdid-freecam-setup.exe
├── version_info.txt             # Metadata versi & publisher LixLabs
├── web_ui/                      # Frontend controller berbasis browser HP
│   ├── index.html
│   ├── style.css
│   └── app.js
├── freecam_receiver/
│   ├── app.py                   # Studio GUI 2-kolom & routing mode CLI
│   ├── installer_ui.py          # Custom UI installer & uninstaller
│   ├── updater.py               # Cek release.json + verifikasi SHA-256
│   ├── web_server.py            # HTTP/HTTPS + RFC 6455 WebSocket server
│   ├── tls_cert.py              # Generator sertifikat ECDSA P-256 LAN
│   ├── qrcode_mini.py           # Encoder QR Code pure Python
│   ├── controller.py            # State controller, isolasi fokus, & watchdog
│   ├── media_hub.py             # Penyimpanan & preview frame Roblox
│   ├── permissions.py           # Helper aturan Windows Firewall (UDP 5005/5006, TCP 5007/5443)
│   ├── server.py                # Server UDP discovery/control (opsional/legacy)
│   ├── bt_server.py             # Server Bluetooth RFCOMM (opsional)
│   ├── win32_input.py           # Driver ctypes SendInput 64-bit safe
│   └── window_focus.py          # Deteksi & fokus window Roblox
└── tests/test_receiver.py       # Unit test lengkap
src/pages/FreecamPage.tsx        # Halaman download /freecam di cdid-leak
scripts/build-freecam.mjs        # Script build PC installer + stage release.json
scripts/deploy.mjs               # Pipeline build, deploy Cloudflare Pages, & git push
```

## Development, Testing & Deploy

```powershell
# Menjalankan unit test PC receiver
python -m unittest discover -s apps/pc-receiver/tests -v

# Menjalankan Studio langsung dari source tanpa install
python apps/pc-receiver/main.py --run-portable

# Build installer PC (.exe) + update downloads/release.json
npm run build:freecam

# Full deploy (build Freecam + data + Vite + Cloudflare Pages + git push)
npm run deploy
```

### Flag CLI Installer & Aplikasi

- `--install`: paksa jalankan UI installer.
- `--update`: mode auto-update (langsung pasang & jalankan ulang aplikasi).
- `--silent`: install tanpa UI (untuk otomasi/pengujian).
- `--wait-pid <pid>`: tunggu proses lama berhenti sebelum mengganti file exe.
- `--uninstall`: hapus aplikasi, shortcut, dan entri registry `HKCU`.
- `--run-portable`: jalankan langsung tanpa membuka installer.
- `--headless`: jalankan server tanpa jendela desktop.

## Troubleshooting

- **HP tidak bisa membuka URL:** Pastikan PC dan HP di satu jaringan Wi-Fi (bukan Guest Wi-Fi / AP Isolation), dan klik tombol **Izinkan** pada baris **Firewall LAN** di PC Studio.
- **Gyroscope tidak merespons di HP:** Gunakan alamat **`https://<IP-PC>:5443`**, bukan `http://...:5007`, karena browser mobile mewajibkan Secure Context untuk sensor gerak.
- **Preview hitam:** Pastikan jendela Roblox tidak di-minimize dan gunakan mode *Windowed* atau *Borderless Windowed*.
- **Windows SmartScreen:** Binary ditandatangani dengan sertifikat lokal `CN=LixLabs, O=LixLabs, C=ID`. Untuk menghilangkan peringatan *Unknown Publisher* di komputer baru diperlukan sertifikat Code Signing CA berbayar.
