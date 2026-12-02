# Riset e-SAKIP Kementerian UMKM

Catatan hasil riset kotak-hitam aplikasi e-SAKIP (`https://esakip.umkm.go.id/v2/`)
sebagai dasar toolkit `kumkm_esakip`.

## Ringkasan

e-SAKIP adalah aplikasi PHP server-rendered dengan tema SB Admin 2. Tidak memakai
SPA, tidak ada CSRF token pada form yang diuji. Logika bisnis halaman Rencana Aksi
(`/v2/ev`) berada di satu blok `<script>` inline per halaman dan berbicara ke
beberapa endpoint `POST` yang mengembalikan JSON.

## Stack frontend (hasil forensik `data/dom_4142.html`)

| Komponen | Versi |
|---|---|
| SB Admin 2 | 4.1.3 |
| Bootstrap | 4 |
| jQuery | 3.6.0 |
| DataTables | bundled |
| AOS | 2.3.1 |
| Chart.js | bundled |
| FontAwesome | 6.1.1 |
| bootstrap-icons | 1.5.0 |
| Font | Cairo (Google Fonts) |

Tema menambahkan `mine.css` dengan utilitas warna Notion (`.text-notion-*`,
`.bg-notion-*`). `sb-admin-2.min.js` hanya mengurus toggle sidebar.

## Autentikasi

- `POST /v2/auth/login`, form-urlencoded: `userid`, `pass`, `loginsubmit=Login`.
- Sukses membalas `303 See Other` menuju dashboard; cookie sesi (PHPSESSID) wajib
  disimpan dan dikirim ulang. Login gagal mengembalikan halaman login dengan pesan
  `Incorrect User or Password!!`.
- Tidak ada token CSRF yang ditemukan.

## Halaman & endpoint Rencana Aksi (`/v2/ev`)

Tabel Rencana Aksi **hanya** dirender server lewat `POST /v2/ev` dengan body
`tahun=2026&evsatker=<id>`. `GET /v2/ev` mengembalikan kerangka kosong.

| Endpoint | Method | Body | Fungsi |
|---|---|---|---|
| `/v2/ev` | POST | `tahun`, `evsatker` | render tabel |
| `/v2/ev/getCapaianProg` | POST | `programid`, `bulanid` | state capaian satu program/bulan (JSON list) |
| `/v2/ev/saveCapaian` | POST | lihat bawah | simpan capaian |
| `/v2/ev/editPart` | POST | `t`, `f`, `val`, `i` | inline edit sel (sasaran/ikin/program) |
| `/v2/ev/saveSasaran` | POST | `satkerid`, `tahun`, `sasaran`, `urut` | tambah sasaran |
| `/v2/ev/saveIndikator` | POST | `satkerid`, `sasId`, `indikator`, `urut` | tambah indikator |
| `/v2/ev/saveProgram` | POST | `satkerid`, `indId`, `sasId`, `program`, `target`, `satuan`, `pagu`, `urut` | tambah program |
| `/v2/ev/delldata/` | GET | `id`, `dt` (`sasaran\|ikin\|program\|capaian`), `year`, `sid` | hapus data |

`POST /v2/ev` dan endpoint tulis memerlukan header `User-Agent`; tanpa UA Cloudflare
membalas `403`.

### Kontrak `saveCapaian`

Form-urlencoded:

| Field | Keterangan |
|---|---|
| `programid` | id program (progid) |
| `bulanid` | 1..12 |
| `maintarget` | target tahunan (`epTarget`) |
| `satkerid` | id satker |
| `target` | target bulanan |
| `capaian` | capaian output |
| `persentase` | `capaian / epTarget * 100` (persen, bukan rasio) |
| `pelaksanaan` | status pelaksanaan 0..100 |
| `realisasi` | realisasi anggaran (rupiah) |
| `ket` | keterangan (wajib) |
| `kendala` | kendala (wajib, UI minta ≥20 karakter) |

Respons sukses `{"state":1,"message":"OK"}`; gagal `{"state":0,"message":...}`.

### Sel tabel (id)

Setiap program punya sel ber-id `<prefix><progid><bulan>`: `tg` (target), `cp`
(capaian), `ps` (persen), `lk` (pelaksanaan %), `rea` (realisasi), `kt` (ket),
`kdl` (kendala), `feed` (feedback). Angka dirender dengan `Intl.NumberFormat`
(desimal titik, ribuan koma), mis. `1,086,604,979`.

## Catatan konversi & jebakan

- Emoji (kode titik > U+2100) berubah menjadi `?` di server — dibersihkan sebelum kirim.
- Target tabel = target bulanan; `maintarget` = target tahunan. Keduanya harus
  dikirim konsisten dengan pola `getCapaianProg` atau verifikasi akan gagal.
- Kolom persen Excel ke-rasio (DM/K) seringkali rasio capaian/target bulanan; nilai
  yang dikirim ke `persentase` dihitung ulang dari `capaian / epTarget * 100`.
- `bulanid` untuk bulan Oktober = 10.

## Peta satker

| Satker | Unit |
|---|---|
| 4142 | Sekretariat Deputi |
| 4143 | Asdep 1.1 Legalitas & Pelindungan |
| 4144 | Asdep 1.2 Pengembangan Kapasitas |
| 4145 | Asdep 1.3 Pembiayaan |
| 4146 | Asdep 1.4 Pemasaran & Digitalisasi |
| 4147 | Asdep 1.5 Kemitraan & Rantai Pasok |
| 41 | Deputi (agregat) |

Peta progid lengkap ada di `kumkm_esakip.mapping.PROGRAMS`.
