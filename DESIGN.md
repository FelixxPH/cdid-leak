.# Design System: Lixlabs — High-Performance Enterprise Edge Architecture

> **Single Source of Truth** untuk arsitektur visual, UI/UX, design tokens, komponen frontend, tata nama class, motion physics, security hardening, SEO/AEO, standar API, dan integritas data pada platform **Lixlabs** (Public Storefront Gateway, Modern React/Vite Storefront, License Key Engine, Shard Database Observability, Roblox OAuth Security, dan Admin Control Center).
>
> *Arsitektur Desain:* **Enterprise Edge Console & High-Density Cockpit Infrastructure** yang dikalibrasi dengan seluruh direktif skills ekosistem:
> - **Taste & Visual Standards:** `stitch-design-taste`, `gpt-taste`, `design-taste-frontend`, `high-end-visual-design`, `minimalist-ui`, `redesign-existing-projects`, `anti-ui-slop`.
> - **Data Purity & Integrity:** `clean-code`, `best-practices`, `business-logic-vulnerabilities`.
> - **Web Quality, Security & Standards:** `best-practices`, `security-best-practices`, `web-design-guidelines`.
> - **SEO, AEO & Structured Data:** `seo`, `seo-aeo-best-practices`, `seo-audit`.
> - **API Contracts & Telemetry:** `api-design`.
> - **Brand Identity System:** `brandkit`.

---

## 0. Design Read & Core Taste Dials

```
Reading this as: Industrial Matte + Cobalt Blue platform for Roblox gamers and license managers,
with open-canvas spacing, minimal containers, crisp hairline dividers, and a single Cobalt Blue accent.
Dial: ENERGY 2 / RHYTHM 2 / MOTION 1.
```

### The Three Dials Configuration:
* **`ENERGY: 2` (Balanced)** — Tenang, berkarakter, tanpa warna neon berlebih, tanpa aura glowing, dan tanpa gradien generik AI.
* **`RHYTHM: 2` (Consistent with breaks)** — Struktur modul teratur dan menyebar luas berorientasi kebutuhan konten nyata.
* **`MOTION: 1` (Calm & functional)** — Hover state responsif dan transisi halus tanpa animasi mengambang atau efek parallax berlebihan.

### Official Store Slogan & Brand Mandate (PERMANENT & IMMUTABLE):
* **Official Brand Slogan:** `"Private Server for Less."`
* **Hero Display H1:** Display headline utama pada storefront hero (`.flx-hero-title`, `data-translate="hero-title"`) WAJIB selalu menggunakan slogan resmi `"Private Server for Less."`.
* **The Slogan Preservation Rule:** Dilarang keras mengganti, memparafrase, atau menerjemahkan slogan resmi `"Private Server for Less."` menjadi kalimat/frasa lain di seluruh template HTML, file JavaScript translasi, maupun stylesheet. Slogan ini adalah identitas merek permanen Lixlabs.

### Brand Logo & Wordmark Mandate:
* **Gunakan Wordmark Resmi:** Setiap kali menampilkan logo beserta nama **LixLabs**, WAJIB gunakan aset wordmark resmi melalui `<BrandLogo variant="wordmark" />` (`/images/logo-text.png` untuk latar gelap, `/images/logo-text-light.svg` untuk latar terang).
* **Dilarang Lockup Manual:** Jangan menggabungkan ikon `<BrandLogo />` dengan teks HTML manual `<span>LixLabs</span>` di sebelahnya. Gunakan `variant="mark"` hanya untuk konteks ikon tunggal tanpa teks (seperti collapsed icon rail atau favicon).
* **Latar Gelap Permanen:** Pada kanvas yang selalu gelap (seperti layar maintenance atau hero gelap), gunakan `<BrandLogo variant="wordmark" surface="dark" />` agar wordmark selalu tampil dengan kontras tinggi terlepas dari tema Light/Dark pengguna.

---

## 1. Visual Theme & Atmosphere

Lixlabs memadukan **Industrial Titanium Precision** dengan **Haptic Hardware-Grade Finish**:

* **Atmosphere:** Gunmetal gelap matte (`#0D0E10` / `#141619` / `#1C1F24`) untuk dark mode dan Brushed Aluminum terang (`#F3F4F6` / `#E9ECEF` / `#FFFFFF`) untuk light mode. Bebas pantulan glow, tenang, berwibawa, dan tanpa gradien biru-ke-ungu atau aura neon khas template AI.
* **Spatial Rhythm (Open-Canvas First):** Macro-spacing lega (`32px` hingga `56px` antar seksi) dengan kontainer lebar dan menyebar (`max-w-[1440px]` pada storefront publik, `w-full` pada panel kerja). Konten diletakkan langsung di atas `--color-canvas` dengan pemisah whitespace dan garis hairline `1px` (`border-border-subtle`).
* **Container Restraint:** Wrapper kotak (`bg-surface border border-border-subtle rounded-[4px]`) hanya digunakan jika benar-benar diperlukan (input/kontrol form, dialog/drawer, blok kode/kunci yang dapat disalin, dan pesan alert). Jangan membungkus daftar teks, ulasan, atau kartu katalog dalam kotak berlapis.

---

## 2. Color Palette & Calibrated Design Tokens

Sistem warna menggunakan palet **Pure Neutral Canvas + Brand Logo Cobalt Blue** yang diselaraskan langsung dengan warna resmi logo LixLabs (`public/images/logo.svg`, `fill="#2D7BEF"`). Seluruh aksen interaktif, focus ring, status aktif, dan identitas brand merujuk pada `#2D7BEF` beserta turunan aksesibelnya (`#2169D9` untuk tombol primer & light mode agar memenuhi kontras WCAG AA >= 4.5:1).

```
 ┌─────────────────────────────────────────────────────────────────────────────────────────┐
 │                               COLOR PALETTE MATRIX                                      │
 │                                                                                         │
 │  [ Canvas Dark ]       [ Card Surface ]       [ Elevated Hover ]     [ Border Subtle ]  │
 │     #0B0B0C               #141416                #1E1E22                #2E2E33         │
 │                                                                                         │
 │  [ Brand Logo Blue ]   [ Brand CTA Blue ]     [ Emerald Active ]     [ Crimson Alert ]  │
 │     #2D7BEF               #2169D9                #22C55E                #EF4444         │
 │  (Logo / Focus / Link) (Primary Fill / Light) (Status Online)        (Revoked / Block)  │
 └─────────────────────────────────────────────────────────────────────────────────────────┘
```

 ### 2.1. Base & Surfaces
* **Canvas Background (`--color-canvas`):** `#0D0E10` (Dark) / `#F3F4F6` (Light) — Latar belakang global utama, matte dan netral.
* **Header & Surface (`--color-surface`):** `#141619` (Dark) / `#E9ECEF` (Light) — Navigasi, panel modal/drawer, dan band pemisah opsional.
* **Elevated / Hover State (`--color-surface-raised`):** `#1C1F24` (Dark) / `#FFFFFF` (Light) — State hover baris, button secondary, dan overlay.
* **Input Surface:** `#0D0E10` / `#F3F4F6` — Bidang form dan kontrol input.

### 2.2. Borders & Bezel Highlights
* **Subtle Structural Border (`--color-border-subtle`):** `#2A2E35` (Dark) / `#C9CFD6` (Light) — Garis pembatas hairline 1px antar-seksi dan kolom.
* **Control Border / Focus (`--color-border-control`):** `#4E5663` (Dark) / `#6B7280` (Light) — Outline kontrol interaktif.
* **Accent Focus Ring (`--color-accent`):** `0 0 0 2px #5C9DFF` (Dark) / `#1B5EC4` (Light) — Ring fokus keyboard accessibility.

### 2.3. Accents & Interactive Roles (Brand Logo Aligned)
* **Brand Logo Blue (`--color-accent` Dark):** `#5C9DFF` — Turunan kontras tinggi dari warna resmi logo LixLabs (`public/images/logo.svg`, `#2D7BEF`). Digunakan untuk focus ring, active nav indicator, dan link aksen pada canvas gelap.
* **Brand CTA / Light Mode Accent (`--color-accent` Light / Primary CTA Fill):** `#2169D9` (tombol primer) dan `#1B5EC4` (link/aksen mode terang agar memenuhi kontras WCAG AA >= 4.5:1).
* **Brand Soft Background (`--color-accent-subtle`):** `rgba(45, 123, 239, 0.14)` (Dark) / `rgba(33, 105, 217, 0.12)` (Light) — Selection highlight dan subtle active tint.

### 2.4. Semantic Status Colors (WCAG AA Compliant)
* **Success / Active (`--flx-status-success`):** `#10B981` (Teks) | `rgba(16, 185, 129, 0.12)` (Badge BG) — Shard DB WAL Connected, Key Valid, OAuth Active.
* **Warning / Nearing Expiry (`--flx-status-warning`):** `#F59E0B` (Teks) | `rgba(245, 158, 11, 0.12)` (Badge BG) — Rate limit threshold > 80%, unredeemed key aging.
* **Danger / Revoked (`--flx-status-danger`):** `#EF4444` (Teks) | `rgba(239, 68, 68, 0.12)` (Badge BG) — Key Expired/Revoked, Max Device Exceeded (3/3), DB Error.
* **Muted / Archived (`--flx-status-muted`):** `#94A3B8` (Teks) | `rgba(148, 163, 184, 0.12)` (Badge BG) — Inactive routes, disabled features.

### 2.5. Typography Colors
* **Text Primary (`--flx-text-primary` / `text-text-primary`):** `#F8FAFC` / `#FFFFFF` (100% Kontras, rasio > 17:1 terhadap `#0F1115`).
* **Text Secondary (`--flx-text-secondary` / `text-text-secondary`):** `#94A3B8` (Slate-400, rasio > 6.2:1 terhadap `#0F1115`).
* **Text Muted (`--flx-text-muted` / `text-text-muted`):** `#8B95A5` (rasio > 4.6:1 terhadap surface).

---

## 3. Typographic Architecture

| Peran | Font Stack | Ukuran & Weight | Aturan Khusus |
| :--- | :--- | :--- | :--- |
| **Display / H1** | Geist | Bold 700–800 | Maksimal 2–3 baris di desktop. |
| **Section Header / H2-H3** | Geist | 1.125–1.375rem, 600–700 | Judul modul dan tabel. |
| **Body & UI Labels** | Geist | 0.8125–0.875rem, 500 | Tombol, deskripsi, label, dan isi tabel. Panjang teks maksimal 65ch. |
| **Kode, ID, dan angka** | Geist | 0.75–0.875rem, 400–600 | Gunakan font proporsional yang sama untuk kunci lisensi, Place ID, hash, dan waktu. |

### Typography Hard Rules:
1. **No Mixed-Family Emphasis:** Dilarang mencampur font serif ke dalam teks sans-serif hanya demi hiasan. Gunakan italic atau bold dari font yang sama.
2. **Descender Clearance:** Saat menggunakan italic pada display type dengan huruf berekor (`y`, `g`, `j`, `p`, `q`), gunakan `line-height >= 1.15` dan reserve padding bawah (`pb-1`) agar ekor huruf tidak terpotong.
3. **Tabular Numerics:** Seluruh data angka real-time wajib menyertakan `font-variant-numeric: tabular-nums` atau class `tabular-nums`.

---

## 4. SUPER KETAT: Strict Dynamic-Only Data Protocol & Front-End Purity

Bagian ini adalah standar kepatuhan **MUTLAK (ZERO TOLERANCE)** untuk seluruh tampilan antarmuka Lixlabs. Antarmuka Lixlabs adalah konsol enterprise nyata, bukan mockup promosi fiktif. Seluruh data yang tampak di layar pengguna WAJIB bersumber dari data operasional riil backend atau API resmi Roblox.

### 4.1. The 7 Iron Rules of Dynamic Data Purity

#### 1. Haram Lokasi Server Fiktif (No Fake Server Location / Region)
* **Kenyataan Sistem:** Lixlabs menyewakan private server resmi Roblox yang terhubung langsung melalui Roblox VIP Link dan OAuth Whitelist API. Seluruh server berjalan langsung pada infrastruktur cloud Roblox. Platform Lixlabs **TIDAK** menjalankan VPS game hosting pihak ketiga yang terdistribusi manual.
* **Larangan Tegas:** Dilarang keras menampilkan label lokasi fisik server fiktif seperti `"Singapura (Low Latency)"`, `"Jakarta Server"`, `"Tokyo Cluster"`, atau data latency regional palsu. Informasi semacam ini adalah halusinasi AI yang menyesatkan pengguna.

#### 2. Haram Metrik Pemain Palsu & Fallback Halusinasi (Zero Synthetic Fallbacks)
* **Larangan Tegas:** Dilarang keras menambahkan angka fallback buatan pada metrik jumlah pemain (contoh dosa kode: `game.active_players || 350000`).
* **Aturan Tampil:** Data jumlah pemain (`active_players`) HANYA boleh ditampilkan jika nilainya berupa angka valid dan lebih besar dari 0 yang dikirim langsung dari sinkronisasi berkala API Roblox Universe. Jika data pemain bernilai `0`, `null`, atau `undefined`, baris tersebut **WAJIB DISEMBUNYIKAN SECARA BERSIH** tanpa placeholder angka palsu.

#### 3. Haram Fitur Badges Kosong / Static Marketing Fluff
* **Larangan Tegas:** Dilarang menyematkan kartu atau badge fitur statis yang tidak memiliki representasi data boolean di database (seperti `"Bebas Griefing"`, `"Grinding Aman"`, `"Akses Party Sahabat"`).
* **Aturan Tampil:** Fitur yang ditampilkan pada card metadata wajib bersumber dari kolom schema database nyata:
  - `Place ID` menggunakan Geist dan dapat disalin.
  - `Universe ID`: ID semesta game jika tersedia.
  - `Stok Lisensi`: Dihitung dinamis dari total kunci aktif yang belum expired/redeemed (`keys_count`).
  - `Slot Server VIP`: Dihitung dinamis dari slot server aktif (`servers_count`).
  - `Harga`: Bersumber dari kolom harga paket (`price`).
  - `Whitelist API`: Status kesiapan otomatisasi endpoint whitelist 24 jam.

#### 4. Haram Dummy Bullet Points & Fake Marketing Tags pada Paket Durasi
* **Larangan Tegas:** Dilarang menambahkan bullet points statis berulang pada kartu paket durasi (seperti `"Whitelist 50 pemain"` atau `"Online bebas restart liar"`).
* **Larangan Tag Subjektif:** Dilarang menempelkan badge marketing subjektif palsu (seperti tag `"Populer"`, `"Pilihan Favorit"`, `"Lebih Hemat"`, `"Akses Permanen"`) pada card durasi sewa kecuali jika didukung metrik analitik objektif real-time.
* **Standar Tampilan Paket:** Sajikan durasi sewa secara tipografis bersih, profesional, dan presisi: `3 Hari`, `7 Hari`, `30 Hari`, `90 Hari`, `180 Hari`, `360 Hari`, `Lifetime`.

#### 5. Haram Meminjam Ulasan Lintas Game (Zero Cross-Game Review Borrowing)
* **Larangan Tegas:** Dilarang keras meminjam ulasan dari game lain ketika suatu game belum memiliki ulasan (contoh dosa kode: `matched.length > 0 ? matched : list.slice(0, 4)`).
* **Aturan Integritas Ulasan:**
  - Ulasan yang ditampilkan pada halaman game WAJIB 100% cocok dengan nama game yang bersangkutan (`game_name`).
  - Jika game belum memiliki ulasan riil dari pembeli terverifikasi, sistem WAJIB menampilkan **Empty State** jujur: `"Belum ada ulasan untuk game ini. Jadilah yang pertama memberikan ulasan setelah aktivasi lisensi."`

#### 6. Haram Angka Rating Rata-Rata Palsu (Zero Fake Rating Fallback)
* **Larangan Tegas:** Dilarang keras menggunakan fallback angka rating buatan (seperti `?? 4.9` atau `|| 5.0`).
* **Perhitungan Dinamis:** Nilai rating rata-rata (`average_rating`) dan total ulasan (`total_reviews`) wajib dihitung murni secara matematis dari array ulasan terverifikasi atau field `stats` agregat riil database:
  $$\text{average\_rating} = \frac{\sum \text{rating}_i}{N}$$
  Jika $N = 0$, jangan tampilkan angka "4.9/5.0", melainkan tampilkan status tanpa ulasan atau 0 ulasan terverifikasi.

#### 7. Front-End Purity: 100% Dynamic Data Flow Contract
* Di seluruh komponen React (`web/src`), tidak boleh ada data katalog game, daftar private server, kunci lisensi, atau metrik sistem yang di-hardcode ke dalam JSX sebagai data tiruan.
* Seluruh data operasional wajib mengalir melalui TanStack React Query hooks (`useGamesQuery`, `useRatingsQuery`, `useGlobalStatsQuery`, `usePromosQuery`, `useUserLicensesQuery`) yang terhubung langsung ke REST API backend.

---

## 5. Anti-AI-Slop: Strict Badge, Tag & Capsule Governance Protocol

Komponen badge (`.flx-badge`), tag (`.flx-tag`), dan capsule pill (`border-radius: 9999px`) adalah area yang paling rentan dirusak oleh pola generik AI (*AI slop*). AI model cenderung membungkus setiap teks, angka, atau kategori ke dalam kapsul bulat berwarna kusam dan menaburkannya secara sembarangan di sudut antarmuka. 

Aturan di bawah ini bersifat **MUTLAK (HARD RULES)** untuk mengeliminasi 8 dosa besar UI slop:

### The 8 Banned AI Capsule & Badge Sins:

1. **Dosa 1: The Echo / Redundant Badge (Badge Duplikasi Data / Echo Pill)**
   * **Kasus Slop:** Di sebuah kartu metrik bertuliskan overline `TARGET TANGGAL BALIK MODAL (BEP)` dan judul besar `16 September 2026`, AI meletakkan badge di pojok kanan kartu yang bertuliskan `Target: 16 September 2026`. Teks dan tanggal yang sama persis diulang dua kali dalam jarak 20 piksel!
   * **Aturan Tegas:**
     * **Dilarang Keras** membuat badge yang mengulang nilai, tanggal, atau judul yang sudah tersaji sebagai teks/angka utama kartu.
     * Badge HANYA boleh dipasang jika menyajikan **status kondisi operasional yang ortogonal/berbeda** (misal: `Tercapai`, `Defisit`, `Dalam Progres`, `Mendekati Impas`).
     * Jika tidak ada status operasional yang berbeda, **KARTU TIDAK MEMERLUKAN BADGE SAMA SEKALI**. Jangan memaksakan badge kosong faedah di pojok kartu.

2. **Dosa 2: The Tautological / Obvious Context Tag (Tag Konteks Induk yang Mubazir)**
   * **Kasus Slop:** Di halaman atau section yang sudah berjudul `"Katalog Private Server"`, AI menempelkan badge capsule `Private Server` pada setiap kartu game.
   * **Aturan Tegas:**
     * **Dilarang Keras** menyematkan tag yang hanya mengulang konteks induk atau nama halaman yang sudah jelas diketahui pengguna.
     * Karena pengguna sudah berada di katalog Private Server, memberi label `Private Server` pada 20+ game berturut-turut adalah sampah visual (*visual noise*) yang menghabiskan bandwidth mata.
     * Tampilkan metadata pembeda seperti Place ID atau jumlah lisensi aktif. Jika tidak ada atribut pembeda, cukup tampilkan nama item tanpa tag.

3. **Dosa 3: The Fake Status Dot on Static Labels (Dot Status Palsu pada Konteks Statis)**
   * **Kasus Slop:** AI menambahkan lingkaran status bulat (`●`) pada teks deskripsi statis, seperti `● Periode Berjalan`, `● Kategori Populer`, atau `● Mode Standar`.
   * **Aturan Tegas:**
     * Status dot (`.flx-badge-dot` / `.flx-dot-pulse`) **HANYA DIIZINKAN** untuk telemetri atau konektivitas sistem nyata yang memiliki status boolean dinamis (Online/Offline, WebSocket Terhubung/Terputus, WAL Syncing, Background Task Running).
     * **Haram Hukumnya** memasang dot status pada rentang waktu statis, label kategori, status filter, atau teks dekoratif.

4. **Dosa 4: The Stray Header Pill Counter (Pill Counter Liar Mengambang di Header)**
   * **Kasus Slop:** Menaruh badge capsule terisolasi seperti `13+ Game Populer Siap Main` mengambang secara canggung di sebelah search bar atau pojok kanan header section.
   * **Aturan Tegas:**
     * Jumlah item atau ringkasan katalog **bukanlah sebuah status badge**. Jangan dibungkus dalam capsule rounded-full mengambang.
     * Tampilkan jumlah item di subjudul atau di samping judul, misalnya `Daftar Game (13)`.

5. **Dosa 5: The Muddy Brownish-Orange Capsule Soup (Palet Kusam Cokelat Oranye Monoton)**
   * **Kasus Slop:** Seluruh badge, counter, tag, dan card indicator menggunakan formula yang sama: latar belakang cokelat gelap kusam `rgba(243, 128, 32, 0.12)`, garis border tipis kecokelatan `rgba(243, 128, 32, 0.22)`, dan teks oranye. Tampilan antarmuka menjadi kotor, berlumpur (*muddy*), dan kehilangan kontras hierarki.
   * **Aturan Tegas:**
     * Seluruh tindakan primer menggunakan aksen **Warm Amber (`#F59E0B`)**, status aktif menggunakan **Emerald Precision (`#10B981`)**, link rute menggunakan **Electric Sky (`#38BDF8`)**, dan elemen sekunder menggunakan permukaan netral gelap.
     * Tag metadata dan penanda sekunder **WAJIB** menggunakan latar belakang permukaan netral gelap (`#12161F` / `--flx-bg-elevated`), border halus netral (`rgba(255, 255, 255, 0.08)`), dan teks Zinc netral (`#94A3B8` / `#CBD5E1`).
     * Status semantik WAJIB menggunakan warna spesifik yang bermakna: Hijau Emerald (`#10B981`) untuk kondisi sehat/sukses, Kuning Amber (`#F59E0B`) untuk peringatan/mendekati limit, Merah Crimson (`#EF4444`) untuk bahaya/revoked/defisit. Jangan meratakan semuanya menjadi oranye kecokelatan.

6. **Dosa 6: Parenthetical AI Jargon Headings (Embel-embel AI Sok Pintar dalam Kurung)**
   * **Kasus Slop:** Judul section diberi embel-embel teknologi atau jargon dalam kurung seperti `Proyeksi & Forecasting (Smart Estimation)`, `Analisis Omzet (AI Engine Driven)`, `Monitoring (Realtime Smart Detection)`.
   * **Aturan Tegas:**
     * Dilarang menggunakan embel-embel klise AI di dalam kurung pada judul modul.
     * Gunakan terminologi industri yang lugas, percaya diri, dan profesional: `Proyeksi & Estimasi BEP`, `Analisis Laju Penjualan (Pacing)`, atau `Simulasi Break-Even Point`.

7. **Dosa 7: Data Statis & Metrik Halusinasi (Fake Telemetry & Mock Fallbacks)**
   * **Kasus Slop:** Menampilkan server region palsu (`Singapura Low Latency`), jumlah pemain fallback buatan (`350.000 pemain`), review pinjaman dari game lain, atau rating default `4.9`.
   * **Aturan Tegas:**
     * Seluruh data wajib 100% dinamis dari API backend atau API Roblox. Jika data tidak tersedia, sembunyikan baris tersebut secara bersih atau tampilkan empty state transparan.

8. **Dosa 8: The Redundant Hero / Status Eyebrow Pill & Pulsing Dot (`● STATUS AKTIF` di atas H1)**
   * **Kasus Slop:** Menaruh badge kotak/kapsul berhuruf kapital dengan dot berkedip (`animate-pulse`) seperti `● MAINTENANCE AKTIF`, `● SYSTEM ONLINE`, atau `● LIVE NOW` tepat di atas judul `<h1>` yang sudah menjelaskan status halaman tersebut.
   * **Aturan Tegas:**
     * **Dilarang Keras** memasang eyebrow pill status redundan di atas `<h1>` pada halaman landing, maintenance, error, maupun header modul admin.
     * **Dilarang Keras** menggunakan `animate-pulse` pada dot status atau badge (patuhi dial `MOTION: 1` — tenang dan fungsional).
     * Biarkan logo brand, tipografi Geist `<h1>` yang tegas, dan baris data operasional berpemisah garis hairline `1px` menyampaikan status secara langsung tanpa dekorasi kapsul.

---

## 6. App Shell & Layout Hierarchy

Struktur tata letak mengadopsi arsitektur **Enterprise Console**:

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ [Logo] Lixlabs  |  [Shard: Production Shard]             [Search ⌘K]  [100% Operational] │
├────────────────────────┬───────────────────────────────────────────────────────────────────────┤
│ [SIDEBAR (260px)]      │ [BREADCRUMB] Compute & Shards > asm-felixxx-worker                    │
│                        ├───────────────────────────────────────────────────────────────────────┤
│ • Overview             │ [SUB-NAV] [Overview] [Metrics] [Shards] [Keys] [Observability] [Setup]│
│ • Shards & DB (WAL)    ├───────────────────────────────────────────────────────────────────────┤
│ • License Keys         │ [HIGH-DENSITY METRICS] (Requests | CPU Time | WAL Latency | Errors)   │
│ • Roblox OAuth Guard   │ ───────────────────────────────────────────────────────────────────── │
│ • Token Rate Limiter   │ [SYSTEM TOPOLOGY GRAPH VISUALIZER]                                    │
│ • Observability Logs   │ (Roblox OAuth -> Felixxx Engine -> Shard 0..3 DB -> Discord Webhooks) │
│ • Game Catalog         │ ───────────────────────────────────────────────────────────────────── │
│ • Automated Backups    │ [REAL-TIME OBSERVABILITY EVENT STREAM TABLE]                          │
│                        │ [2026-08-15 15:10:02 GMT+7] [LOG] Key FLX-829A Validated (1.2ms)      │
└────────────────────────┴───────────────────────────────────────────────────────────────────────┘
```

### 6.1. Global App Header (`.flx-header`, Cloudflare Header Anatomy)
* Tinggi fixed `52px` - `56px`, sticky di bagian atas, backdrop blur `16px`, background `#0B0D11` / `rgba(11, 13, 17, 0.9)`.
* **Left:** Brand Logo + User Account Selector Dropdown (`felixhalimpratama@... ⌄`).
* **Middle:** Subtle contextual breadcrumb atau flexible whitespace.
* **Right:** Action items terstandarisasi:
  - `✦ Ask AI` pill button (micro-interactive sparkling gradient).
  - `🛟 Support` link button (`#CBD5E1` dengan hover highlight).
  - Language selector (`ID` / `EN`).
  - Circular profile avatar dengan border subtle.

### 6.2. Multi-Section Collapsible Sidebar & Stable Icon-Rail Protocol (`.flx-sidebar`)
* **State Default (Expanded):** Lebar `240px` – `260px` di desktop, background pitch-black `#0B0D11`, border kanan `1px solid #1E2638`.
* **State Collapsed (User-Friendly Stable Icon Rail):**
  - Lebar terkunci presisi di `56px` (tidak boleh bergeser atau melar).
  - **The Strict Anti-Jumping Iron Rule:** Dilarang keras menerapkan auto-expansion lebar ke 240px hanya karena pointer mouse melewati sidebar (`:hover`). Auto-expansion paksa menyebabkan layout jumping, menutupi konten utama, dan membuat klik icon menjadi sulit.
  - **Floating Hover Tooltips (`data-tooltip`):** Saat sidebar berada dalam mode collapsed, hovering pada setiap icon navigasi memunculkan floating tooltip pill di sisi kanan icon (`left: calc(100% + 8px)`), background `#141414`, border `1px solid rgba(255,255,255,0.12)`, box-shadow `0 8px 24px rgba(0,0,0,0.6)`, teks putih tajam, dan arrow pointer kecil.
  - **Collapse/Expand Toggle Control:** Tombol toggle khusus di bagian bawah sidebar (dan header) menampilkan icon dock modern `◨` (`.flx-toggle-sidebar-icon`) dengan tooltip `"Collapse sidebar (Ctrl + \)"` / `"Expand sidebar (Ctrl + \)"` dan dukungan keyboard shortcut `Ctrl + \`.

### 6.3. Full-Page Layout Mandate, Open-Canvas & Minimal-Wrapper Standard
- **Universal Full-Page Layout (Zero Box-in-a-Void):** Seluruh halaman tanpa terkecuali **DILARANG KERAS** dirender sebagai kartu sempit atau kotak mengambang di tengah layar kosong. Setiap halaman wajib membentang penuh dengan lebar kontainer lega (**`max-w-[1440px]`** dengan padding `px-5 sm:px-8 lg:px-12` untuk halaman publik; **`w-full`** untuk panel kerja workspace).
- **Open-Canvas & Spread-Out Composition (ZERO Unnecessary Containers):**
  - Seluruh konten utama (daftar katalog game, ulasan pelanggan, promo, langkah aktivasi, spesifikasi tautan, klausul legal, dan rute cepat error) **WAJIB duduk langsung di atas `--color-canvas`** tanpa dibungkus kotak `bg-surface border rounded-*`.
  - Gunakan **whitespace**, **grid yang menyebar** (3-4 kolom pada desktop lebar), dan **garis hairline `1px` (`border-t`, `border-b`, `divide-y`, `divide-x` dengan `border-border-subtle`)** untuk memisahkan seksi dan item.
  - **Kapan Container/Box BOLEH Dipakai (Daftar Ketat):**
    1. Kontrol interaktif (input form, select, tombol, segmented selector).
    2. Overlay mengambang (dialog/modal, drawer, popover menu).
    3. Blok kode/kunci yang dapat disalin (kode promo, license key, Place ID).
    4. Pesan status penting (error alert, peringatan keamanan, status terverifikasi).
- **Minimal DOM Wrapper & Zero Nested Cards:** Dilarang menumpuk `<div>` berlapis-lapis atau membuat kartu di dalam kartu. Struktur DOM harus sedatar dan seringkas mungkin.

---

## 7. Component Arsenal (Flat Industrial & Container-Minimalist)

### 7.1. Open Grid Cells & Hairline Dividers (Pengganti Card Boxes)
Untuk katalog game, ulasan pembeli, daftar promo, dan langkah panduan:
* **Tanpa Outer Box:** Item tidak dibungkus `border rounded-* bg-surface`.
* **Hairline Separation:** Gunakan `border-b border-border-subtle`, `divide-y`, atau `md:divide-x` untuk membagi ruang secara tegas dan bersih.
* **Subtle Interactive Cue:** Saat hover pada item yang dapat diklik, gunakan perubahan permukaan netral `hover:bg-surface/60` atau penguatan teks/border keseluruhan yang halus (tanpa shadow, glow, maupun stroke/garis aksen di satu sisi seperti `border-l-*`).

### 7.2. High-Density Metric KPI Tiles (`.flx-metric-tile`)
* Grid layout 2 s/d 4 kolom.
* Header metrik memuat label dan delta badge persentase (`↑ 451.00%` hijau / `↓ 0.02ms` biru).
* Gunakan Geist dengan angka tabular untuk metrik yang berubah secara langsung.
* Mini SVG sparkline graph embedded di sisi kanan bawah tile.

### 7.3. Button-in-Button Trailing Icon Architecture (`.flx-btn`)
* **Struktur:** Tombol primer pill/rounded memiliki nested icon circle di sebelah kanan teks untuk menciptakan ketegangan kinetik visual:

```html
<button class="flx-btn flx-btn-primary group">
    <span>Generate License Key</span>
    <span class="flx-btn-icon-wrapper">
        <svg class="flx-btn-icon" viewBox="0 0 16 16"><!-- SVG Arrow / Plus --></svg>
    </span>
</button>
```
* **Zero-Wrap CTA Rule:** Label tombol primer MAKSIMAL 3 kata (ideal 1–2 kata) dan **HARAM** wrap ke 2 baris pada desktop.
* **Hover Physics:** Saat hover, seluruh tombol `scale-[1.0]`, sementara icon circle di dalam tombol bergeser diagonal (`translate-x-1 -translate-y-0.5`). Pada active/click: `-translate-y-0.5` (tactile push).

### 7.4. Strict Iconography Architecture & Zero-Emoji Protocol (`.flx-icon` / Lucide)
* **Zero-Emoji Protocol (HARAM EMOJI):** Dilarang keras menggunakan emoji Unicode mentah (seperti 🚀, 🔥, ⚡, 💎, 👑, 🛡️, 📁, ⚙️, 🔑, 🔍, 🟢, ❌, dll.) di seluruh bagian antarmuka website—baik pada tombol, judul section/heading, breadcrumb, sidebar navigation, kartu fitur, status badges, tabel, modal dialog, hingga pesan notifikasi.
* **Standar SVG Iconography (Lucide / Vektor Semantik):**
  * Seluruh icon wajib menggunakan icon vektor SVG monokrom inline yang terstandarisasi.
  * Stroke & geometry terstandarisasi: `stroke="currentColor"`, `fill="none"`, `stroke-width="1.75"` (atau `stroke-width="2"` pada ukuran kecil), `stroke-linecap="round"`, `stroke-linejoin="round"`, `viewBox="0 0 24 24"`.
  * Otomatis mewarisi warna teks konteksnya (`currentColor`) atau dikontrol via modifier aksen (`.flx-icon--accent`).
  * Standar Skala Ukuran:
    - `.flx-icon--sm` : `16px × 16px` (di dalam tombol, badge, input prefix)
    - `.flx-icon--md` : `20px × 20px` (di sidebar nav item, sub-nav tabs, table action buttons)
    - `.flx-icon--lg` : `24px × 24px` (di card header, modal header, top banner)
    - `.flx-icon--xl` : `32px × 32px` (hero features, empty state illustrations)
  * Aksesibilitas (a11y): Gunakan `aria-hidden="true"` untuk icon dekoratif yang berdampingan dengan label teks. Gunakan `aria-label="..."` atau `title="..."` pada tombol yang hanya menampilkan icon (*icon-only button*).

---

## 8. Gapless Bento Grid Mathematics

Untuk modul etalase game dan fitur analytics, grid **HARAM** memiliki cell kosong (*dead void*):

* **Aturan Grid:** Wajib menggunakan `grid-auto-flow: dense`.
* **Kombinasi Span:**
  - Layout 3 item: `col-span-8` (Hero Tile) + `col-span-4` (Stacked 2 item).
  - Layout 5 item: Baris 1 (`col-span-7` + `col-span-5`), Baris 2 (`col-span-4` + `col-span-4` + `col-span-4`).
* **Visual Variation:** Setiap Bento Grid wajib memadukan minimal 2 tipe visual berbeda (grafik data, preview game, atau status node) agar tidak menjadi sekumpulan kartu polos yang monoton.

---

## 9. Web Security, Hardening & Quality Standards (`best-practices` & `security`)

Sesuai standar arsitektur repo dan audit Lighthouse/OWASP:

1. **100% Externalized Style & Asset Optimization:**
   - **Zero Inline CSS:** Dilarang menggunakan tag `<style>` inline pada file HTML.
   - **Zero Inline `style="..."` Attributes:** Seluruh tata letak dan visual diatur murni via class Tailwind terstruktur atau selector CSS eksternal.
   - **Vanilla & React First, Minimal Overhead:** Eliminasi reflow/repaint berlebih, dan hindari library UI eksternal yang memperlambat rendering page.
2. **Accessibility & WCAG AA Compliance:**
   - Minimal memenuhi standar WCAG AA di seluruh tampilan antarmuka.
   - Terapkan `alt` text deskriptif pada seluruh elemen gambar dan grafik SVG.
   - Wajib menyertakan `aria-label` pada elemen interaktif (terutama icon-only button).
   - Pastikan keyboard navigation (`Tab`, `Shift+Tab`, `Enter`, `Escape`) berfungsi penuh pada modal, dropdown, dan slide-over sheet.
   - Kontras warna teks memenuhi rasio minimal 4.5:1 terhadap background.
3. **Security Headers Mandatory:**
   - `X-Frame-Options: DENY` (anti-clickjacking).
   - `X-Content-Type-Options: nosniff` (anti-MIME sniffing).
   - `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` (HSTS enforcement).
   - `Referrer-Policy: strict-origin-when-cross-origin`.
   - `Permissions-Policy: geolocation=(), camera=(), microphone=()`.
4. **DOM-XSS Prevention & Input Sanitization:**
   - Seluruh injection dinamis ke DOM menggunakan `element.textContent = data;` atau templating React yang aman (bukan raw `innerHTML` / `dangerouslySetInnerHTML` tanpa sanitasi ketat).
5. **Passive Event Listeners:**
   - Seluruh touch/scroll handler wajib menyertakan opsi `{ passive: true }` untuk mencegah frame blocking.
6. **Secure Session Cookies:**
   - Atribut wajib: `Secure; HttpOnly; SameSite=Strict; Path=/`.

---

## 10. SEO, AEO & Structured Data Standards (`seo` & `seo-aeo-best-practices`)

Semua halaman publik (`templates/index.html`, React storefront routed views) wajib mematuhi standar SEO teknis dan optimasi mesin penjawab AI (AEO):

1. **Semantic Document Hierarchy:**
   * Tepat satu tag `<h1>` per halaman.
   * Urutan heading terstruktur: `<h1>` ➔ `<h2>` ➔ `<h3>` tanpa skipping tingkat.
   * Struktur semantik wajib: `<header>`, `<nav>`, `<main>`, `<section>`, `<aside>`, `<footer>`.
2. **JSON-LD Structured Data Schema:**
   * `Product` & `AggregateOffer` (Paket Lisensi Private Server Roblox, rentang harga, rating agregat).
   * `WebSite` & `Organization` (Nama brand, URL kanonikal, logo resmi).
   * `WebApplication` (Kategori aplikasi bisnis, requirements JavaScript/HTML5).
3. **Open Graph & Twitter Cards:**
   * Tag kanonikal `rel="canonical"` presisi.
   * Open Graph lengkap (`og:title`, `og:description`, `og:image`, `og:url`, `og:type="website"`).
   * Twitter Card `summary_large_image`.
4. **Core Web Vitals & Image Optimization:**
   * **Format WebP Otomatis & Dynamic Resizing:** Seluruh gambar statis (logo, banner, avatar) disajikan otomatis dalam format `image/webp` dengan dukungan query parameter dimensi (`?w=...&h=...&q=...&fit=...&max_kb=...`) via pipeline `app/routers/static_assets.py`.
   * **Zero Cumulative Layout Shift (CLS):** Gambar wajib menyertakan atribut `width`, `height`, `loading="lazy"`, dan `alt` deskriptif, serta aspek rasio container eksplisit (`aspect-ratio` atau `object-fit: cover`).

---

## 11. API Contracts & Telemetry Design (`api-design`)

Semua endpoint internal dan admin (`app/routers/user.py`, `app/routers/admin.py`) mengikuti konvensi REST API standar:

1. **URL Resource Naming:**
   * Nouns, plural, kebab-case (misal: `/api/admin/keys/generate`, `/api/admin/games/save`, `/api/admin/stats`).
2. **Standard HTTP Status Code Semantics:**
   * `200 OK`: Request sukses dengan data.
   * `201 Created`: Pembuatan key / resource baru berhasil.
   * `400 Bad Request`: Validasi input gagal / format malformed.
   * `401 Unauthorized`: Token session admin / user tidak valid atau expired.
   * `403 Forbidden`: Akses ditolak (bukan admin / role tidak sesuai).
   * `429 Too Many Requests`: Limit token bucket terlampaui.
3. **Standard Response Envelopes:**
   * Sukses: `{"success": true, "data": { ... }}`
   * Gagal: `{"success": false, "message": "Penjelasan error yang informatif"}`

---

## 12. Motion Physics & Performance Guardrails

* **Spring Physics Default:** Transisi menggunakan kurva spring `cubic-bezier(0.16, 1, 0.3, 1)` dengan durasi:
  - Hover / Focus: `150ms`
  - Tab Switch / Active indicator: `200ms`
  - Side-sheet Slide / Modal Fade: `280ms`
* **GPU-Safe Animations:** Hanya menganimasikan `transform` dan `opacity`. Dilarang menganimasikan `top`, `left`, `width`, `height`, atau `margin`.
* **Backdrop-Blur Discipline:** Filter `backdrop-blur` hanya boleh diterapkan pada elemen sticky/fixed (header, modal overlay, floating drawer). Dilarang memasang blur filter pada elemen scrolling dinamis untuk menjaga 60 FPS pada perangkat mobile.
* **Reduced Motion Support:** Seluruh animasi dinonaktifkan jika pengguna mengaktifkan `prefers-reduced-motion: reduce`.

---

## 13. Explicit Anti-Patterns Checklist (Banned AI Clichés)

Hal-hal berikut **DILARANG KERAS** dalam seluruh kode antarmuka Lixlabs:

* ❌ **Banned Single-Side Accent Border Strokes (Left-Border Slop):** Dilarang keras menambahkan garis/stroke aksen tebal atau berwarna hanya di satu sisi elemen—khususnya di sisi kiri (`border-l-2`, `border-l-4`, `hover:border-l-accent`, `inset` left stripe, atau pseudo-element bar vertikal)—pada kartu, item daftar, baris navigasi, atau efek hover/active. Untuk feedback interaktif yang bersih, gunakan pergeseran latar permukaan netral (`hover:bg-surface/60`), perubahan kontras teks yang halus, atau pergeseran ikon/panah minimal.
* ❌ **Banned Fake Server Locations & Clusters:** Dilarang keras menampilkan info lokasi server palsu seperti "Singapura (Low Latency)", "Jakarta Server", "Tokyo Cluster", dsb.
* ❌ **Banned Synthetic Fallback Metrics:** Dilarang menggunakan fallback metrik palsu seperti `game.active_players || 350000` atau `average_rating || 4.9`.
* ❌ **Banned Static Feature Fluff Badges:** Dilarang membuat badge fitur fiktif seperti "Bebas Griefing", "Grinding Aman", "Akses Party Sahabat", "Whitelist 50 pemain", "Online bebas restart liar".
* ❌ **Banned Fake Marketing Tags on Packages:** Dilarang memberi label subjektif kosong seperti "Populer", "Pilihan Favorit", "Lebih Hemat" pada pilihan paket sewa.
* ❌ **Banned Cross-Game Review Borrowing:** Dilarang menampilkan ulasan game lain pada halaman game yang belum memiliki ulasan.
* ❌ **Banned Unicode Emojis in UI (Zero-Emoji Policy):** Dilarang keras menggunakan emoji Unicode (🚀, 🔥, ⚡, 💎, 👑, 🛡️, 📁, ⚙️, 🔑, 🔍, 🟢, ❌) pada elemen UI. Seluruh icon wajib menggunakan vektor SVG terstandarisasi.
* ❌ **Banned Echo / Redundant Badges:** Dilarang membuat badge yang mengulang nilai, tanggal, atau teks yang sudah tersaji sebagai headline/judul utama.
* ❌ **Banned Tautological Context Tags:** Dilarang memberi tag konteks induk yang mubazir (misal memberi tag `Private Server` pada setiap kartu game di dalam katalog private server).
* ❌ **Banned Fake Status Dots on Static Labels:** Dilarang memasang status dot (`●`) pada label deskriptif statis atau rentang waktu.
* ❌ **Banned Stray Header Pill Counters:** Dilarang meletakkan pill capsule mengambang di header section (`13+ Game Siap Main`). Sajikan secara tipografis editorial.
* ❌ **Banned AI Purple / Magenta Glow:** Dilarang menggunakan gradient/glow ungu `#8B5CF6` atau neon pink. Gunakan palet resmi Titanium & Warm Slate dengan aksen Warm Amber (`#F59E0B`).
* ❌ **Banned Low-Contrast Muddy Orange Soup:** Dilarang meratakan seluruh elemen menjadi oranye kusam `rgba(243, 128, 32, 0.12)`.
* ❌ **Banned Parenthetical AI Jargon Headings:** Dilarang menambahkan embel-embel klise AI dalam kurung pada judul modul (seperti `(Smart Estimation)`, `(AI Driven)`).
* ❌ **Banned Div-Based Fake Screenshots:** Dilarang menggambar mockup antarmuka palsu dengan div kotak-kotak kosong.
* ❌ **Banned AI Copywriting Slop:** Dilarang menulis kalimat marketing hampa (*"Unleash next-gen ultimate power"*). Gunakan terminology teknis lugas (*"Automated Roblox OAuth Whitelist"*, *"SQLite Sharded Concurrency"*).
* ❌ **Banned Generic AI Comments in Code:** Hapus seluruh komentar repetitif/generik buatan AI. Kode harus bersih dan mengekspresikan maksudnya sendiri melalui semantik.

---

*File `DESIGN.md` ini berlaku sebagai standar arsitektur visual dan integritas data resmi tingkat tertinggi untuk seluruh implementasi frontend Lixlabs.*
