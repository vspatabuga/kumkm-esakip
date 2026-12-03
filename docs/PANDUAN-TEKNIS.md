# Panduan Teknis e-SAKIP

Dokumen ini menjelaskan cara kerja aplikasi e-SAKIP Kementerian UMKM dari sisi teknis:
arsitektur, autentikasi, peran, alur kerja laporan bulanan, skema data, dan kontrak API.
Ditujukan bagi developer yang akan memelihara atau mengembangkan aplikasi.

> **Peringatan versi.** Panduan ini disusun dari dua sumber:
>
> 1. **Source code** `esakip` (CodeIgniter 3.1.11) — versi **lebih tua**, berjalan di
>    `http://esakip.test/`, **tanpa** prefix `/v2`.
> 2. **Observasi DOM** situs live `https://esakip.umkm.go.id/v2` (tabel, form, endpoint AJAX).
>
> Struktur data dan model bisnis sebagian besar sama, tetapi ada perbedaan kontrak
> (prefix URL, nama kolom JSON, cara render tabel). Setiap bagian yang menyangkut
> perbedaan ditandai **⚠️ periksa `/v2`**. Lihat juga
> [DIAGRAMS.md](DIAGRAMS.md) untuk diagram alur yang menyertai dokumen ini.

## Daftar Isi

1. [Ringkasan Teknologi](#1-ringkasan-teknologi)
2. [Struktur Direktori](#2-struktur-direktori)
3. [Autentikasi & Sesi](#3-autentikasi--sesi)
4. [Otorisasi & Peran](#4-otorisasi--peran)
5. [Model Data](#5-model-data)
6. [Alur Kerja Laporan Bulanan](#6-alur-kerja-laporan-bulanan)
7. [Rencana Aksi (Ev)](#7-rencana-aksi-ev)
8. [Import Excel PK](#8-import-excel-pk)
9. [Logika Agregasi](#9-logika-agregasi)
10. [Periode & Jendela Input](#10-periode--jendela-input)
11. [Kontrak API: source lama vs /v2](#11-kontrak-api-source-lama-vs-v2)
12. [Panduan Pengembangan Aman](#12-panduan-pengembangan-aman)

---

## 1. Ringkasan Teknologi

| Lapisan | Teknologi |
| --- | --- |
| Framework | CodeIgniter 3.1.11 (PHP), pola controller + model + library |
| Database | MySQL/MariaDB (driver `mysqli`) |
| Frontend | SB Admin 2 (Bootstrap 4), jQuery 3.6, DataTables, Chart.js, FontAwesome |
| Autentikasi | Session CI + password `md5()` (tanpa salt) |
| Otorisasi | Kolom `userGroup` + tabel `authassignment` (Yii-style), RBAC **nonaktif** di source |
| Routing | Pola default `/controller/method`; tidak ada route khusus |

Tidak ada REST API resmi. Interaksi data memakai form POST biasa dan endpoint AJAX
(`$.post`) yang mengembalikan JSON.

## 2. Struktur Direktori

```
application/
├── config/            konfigurasi (base_url, database, routes, autoload)
├── controllers/       Auth, Home, Ev, Pk, Iku, Sakip, Agenda, Adm, Users, ...
├── models/            Auth_model, Ev_model, Pk_model, ...
├── libraries/         Myinit (auth/RBAC), PkHelper (agregasi), Template, Excel, Pdf
├── migrations/        001_add_agenda .. 013_add_log_lapbul (skema lengkap)
├── views/             ev/, pk/, per modul; template SB Admin 2
├── tes.json           contoh data sasaran -> indikator -> kegiatan (satkerId 27)
└── format_mapping.xlsx template import (data peserta, bukan PK)
```

Controller terbesar: `Pk.php` (1609 baris, inti laporan bulanan), `Agenda.php` (1369),
`Ev.php` (868), `Adm.php` (727).

## 3. Autentikasi & Sesi

Controller: `controllers/Auth.php`, model: `models/Auth_model.php`.

1. Form login `POST /auth/login` mengirim field `userid`, `pass`, `loginsubmit`.
2. Query validasi:

   ```sql
   SELECT id, username, superuser, surename, ownerId, userGroup
   FROM users
   WHERE username = ? AND password = ? AND status = 1 AND del = 0
   ```

   `password` di-hash dengan **`md5($pass)` tanpa salt** (`Auth_model.php:22`).
3. Jika cocok, session diisi: `userid, username, surename, superuser, oid (ownerId),
   userGroup, signed, satker_status`.
4. Status satker dicek lewat `ownerId`. Bila `satker.status = 'inactive'`, login ditolak.
5. Setiap controller mewarisi `Myinit`. Bila `signed` kosong, `harus_login()` redirect ke
   `auth/login?src=...`.

**Logout**: `sess_destroy()` lalu kembali ke `auth/login`.

**Implikasi keamanan.** `md5` tanpa salt lemah (rentan rainbow table). Bila membangun ulang
atau menambah endpoint, gunakan `password_hash()`/`password_verify()` dan jangan
menyalin pola lama. ⚠️ Periksa apakah `/v2` live sudah memakai hashing modern (error string
login berbeda: source `Incorrect username or password.`, live `Incorrect User or Password!!`).

## 4. Otorisasi & Peran

Peran disimpan di kolom `users.userGroup` dan tabel `authassignment`. Nilai peran:

| Peran (`userGroup`) | Fungsi |
| --- | --- |
| `admin_unit` | Input laporan bulanan untuk unitnya |
| `admin_sesdep` | Setujui/kembalikan laporan unit (level SESDEP) |
| `administrator` | Setujui/kembalikan laporan level akhir (admin) |
| `superuser` | Akses penuh, melewati `check_access` |
| `inspektorat` | Pengawasan |
| `pan_rb` | Tim Pan RB |

`libraries/Myinit.php` mendefinisikan konstanta `USERID, USERNAME, SURENAME, SUPERUSER,
OID, GROUPS, SIGNED, SATKER_STATUS`, serta `LIST_ESELON_1`/`LIST_ESELON_2`.

`check_access()`: jika `SUPERUSER == 1` langsung lolos; selain itu memanggil `get_access()`.

> ⚠️ **RBAC tidak efektif di source.** `get_access()` diawali `return true;`, sehingga
> query `authassignment`/`authitemchild` di bawahnya menjadi *dead code*. Semua user yang
> sudah login praktis punya akses penuh. Jangan mereplikasi cela ini saat mengembangkan;
> bila perlu kontrol akses nyata, tulis ulang `get_access()`.

## 5. Model Data

Skema lengkap terbentuk dari 13 migrasi (`application/migrations/`), bukan dari dump
produksi. Tabel utama:

- **users** — akun, `password` md5, `ownerId` (= SatkerID), `userGroup`, `superuser`, `status`, `del`.
- **satker** — `SatkerID`, `satker` (nama), `Eselon` (11–14 = Eselon 1; 21–24 = Eselon 2),
  `parent` (0 = root), `status` (`active`/`passive`/`inactive`), `referensi_satker_id`.
- **sasaran / indikator / sasaran_indikator** — hierarki rencana aksi. `sasaran_indikator`
  menyimpan `pk_program_kode`, `pagu`, dan target bulanan `targetB01..targetB12`.
- **pk_program** — `kode`, `status`, `no_revisi`, `periodeId`, `bulan`, `pagu`, `level`.
- **lapbul** — laporan bulanan (lihat di bawah).
- **log_lapbul** — jejak audit setiap aksi.
- **lapbul_eviden** — lampiran bukti.
- **agenda / peserta_agenda** — agenda & peserta penerima.
- **sk_periode** — periode anggaran (memiliki kolom `tahun`).

### 5.1 Tabel `lapbul`

Kolom inti (migrasi `003_add_lapbul.php`):

| Kolom | Tipe | Keterangan |
| --- | --- | --- |
| `pk_program_kode` | varchar | kode program (dot-separated) |
| `satkerId` | int | unit pemilik |
| `bulan` | int | 1–12 |
| `periodeId` | int | periode |
| `realisasi_kin_volume` | bigint | volume kinerja |
| `realisasi_kin_persen` | float | volume/target×100 |
| `realisasi_angg_jumlah` | bigint | realisasi anggaran |
| `realisasi_angg_persen` | float | jumlah/pagu×100 |
| `realisasi_status_pelaksanaan` | float | 0–100 |
| `kendala`, `tindak_lanjut`, `keterangan` | mediumtext | narasi |
| `provinsi`, `city` | mediumtext (JSON) | lokasi (disimpan `json_encode`) |
| `entry_by_adm_unit`, `entry_by_adm_unit_at` | — | pencatat awal |
| `is_acc_by_sesdep`, `acc_by_sesdep`, `feedback_sesdep` | bool/varchar/text | approval SESDEP |
| `is_acc_by_admin`, `acc_by_admin`, `feedback_admin` | bool/varchar/text | approval admin |
| `return_to_unit`, `return_to_sesdep` | bool | flag pengembalian |
| `inputed_by_sesdep` | bool | diinput langsung SESDEP (auto-approve) |

### 5.2 Tabel `log_lapbul`

`action` = ENUM(`create`, `update`, `acc_by_sesdep`, `acc_by_admin`, `return`);
`changes` = JSON; `performed_by`, `role`, `remarks`, `performed_at`.

Relasi lengkap ada pada diagram ERD di [DIAGRAMS.md §12](DIAGRAMS.md#12-erd-entity-relationship).

## 6. Alur Kerja Laporan Bulanan

Inti ada di `Pk::storeLapbul()` (`controllers/Pk.php:100`). Alur:

1. **Unit** (`admin_unit`) mengisi form `lapbul` lalu submit.
2. `storeLapbul` menormalkan input dan menghitung persentase (lihat §9).
3. Data di-*upsert* berdasarkan kunci `(pk_program_kode, bulan, periodeId, satkerId)`.
4. Setiap aksi dicatat lewat `PkHelper::createLogLapbul()`.
5. **SESDEP** (`admin_sesdep`) menyetujui atau mengembalikan (`is_acc_by_sesdep`,
   `feedback_sesdep`).
6. **Administrator** menyetujui, atau mengembalikan ke unit/SESDEP (`is_acc_by_admin`,
   `return_to_unit`, `return_to_sesdep`).

Form `storeLapbul` mengirim field: `satker_id, lapbul_satkter_id, bulan, periode_id,
pk_program_kode, pagu, target, realisasi_kin_volume, realisasi_angg_jumlah,
realisasi_status_pelaksanaan, kendala, tindak_lanjut, keterangan, feedback_sesdep,
is_acc_by_sesdep, feedback_admin, is_acc_by_admin, return_to_unit, return_to_sesdep,
provinsi, city`.

State approval divisualisasikan pada [DIAGRAMS.md §5](DIAGRAMS.md#5-state-machine-approval),
urutan pemrosesan pada [§6](DIAGRAMS.md#6-sequence-storelapbul).

## 7. Rencana Aksi (Ev)

Controller `Ev.php` mengelola sasaran, indikator, dan kegiatan pendukung:

| Method | Fungsi |
| --- | --- |
| `index` | Halaman rencana aksi (cek jendela input) |
| `storeSasaran` / `updateSasaran` | tambah/ubah sasaran |
| `storeIndikators` / `updateIndikators` | tambah/ubah indikator |
| `storeKegiatans` | tambah kegiatan dari JSON `kegiatanData` |
| `saveTargetKegiatan` | set target bulanan (kolom `targetB{bulan}`) |
| `deleteSasaran/Indikator/Kegiatan` | hapus |
| `exportToExcel` | ekspor |

Respons JSON source memakai `{status, message}` — **bukan** `{state}` seperti di `/v2`.

## 8. Import Excel PK

`Pk::importPk()` membaca sheet mulai baris 2:

| Kolom | Isi |
| --- | --- |
| A | kode (baris `UK-xxxxx` menandai perubahan kode satker, prefix `UK-` dibuang) |
| B | nama sasaran |
| C | nama indikator |
| D | target |
| E | satuan |

Kode dipetakan ke satker lewat `satker.referensi_satker_id`; dua karakter awal `SatkerID`
harus sama dengan satker di form. Program disimpan ke `pk_program` (upsert) lalu target
bulanan di-`bulkInsertForAllMonths`.

## 9. Logika Agregasi

Dua tempat:

**a. Perhitungan saat simpan** (`Pk::storeLapbul`):

```php
$realisasi_kin_persen  = ($vol && $target) ? ($vol / (int)$target * 100) : 0;
$realisasi_angg_persen = ($jumlah && $pagu) ? ($jumlah / (float)$pagu * 100) : 0;
$realisasi_status_pelaksanaan = (float) str_replace(',', '.', $input);
```

**b. Roll-up hierarki** (`PkHelper::lapbulCalculations`): kode program berformat
`dot` 4 level (`AAAA.BBB.CCC.DDD`). Data level-4 diakumulasi ke seluruh parent
(`array_slice(0, i)`): jumlah pagu, volume, anggaran, dan **rata-rata** status pelaksanaan.
Jika status parent `0`, cabang ditandai `inactive` dan pagu dinolkan.

Visualisasi: [DIAGRAMS.md §11](DIAGRAMS.md#11-logika-agregasi-kode-program).

## 10. Periode & Jendela Input

Periode aktif disimpan di session (`periode`, `periodetahun`); `Home::changePeriode()`
memperbaruinya.

**Jendela input** (Ev/Pk/Iku identik): input dibuka sampai **tanggal 4 bulan berikutnya**
dari bulan yang dilaporkan.

```php
$batas = date('Y-m-d', strtotime($tahun.'-'.$start_bulan.'-01 +1 month'));
$batas = date('Y-m-04', strtotime($batas));
$allowed = (date('Y-m-d') <= $batas);
```

Lihat [DIAGRAMS.md §8](DIAGRAMS.md#8-jendela-input-deadline-tanggal-4).

## 11. Kontrak API: source lama vs /v2

| Aspek | Source lama (dianalisis) | Live `/v2` (terobservasi) |
| --- | --- | --- |
| Prefix URL | `/` (mis. `/ev`) | `/v2/` (mis. `/v2/ev`) |
| Render tabel | server-side | hanya via `POST /v2/ev` (`tahun`, `evsatker`) |
| Respons simpan capaian | `{status, message}` | `{state, message}` |
| Tabel capaian | `ev_program`, `ev_capaian` | dirender dari `data-progid`/`data-bulanid` |
| Login gagal | `Incorrect username or password.` | `Incorrect User or Password!!` |
| Endpoint AJAX | form POST per aksi | `saveCapaian`, `saveSasaran`, `saveIndikator`, `saveProgram`, `editPart`, `getCapaianProg`, `delldata` |

**Sel tabel `/v2`** memakai id berpola `<prefix><progid><bulan>` dengan prefix
`cp` (capaian), `ps` (persentase), `lk` (pelaksanaan), `rea` (realisasi), `kt` (keterangan),
`kdl` (kendala). Format angka ala `Intl.NumberFormat('en')` (ribuan koma, desimal titik).

> ⚠️ Selalu verifikasi kontrak terhadap `/v2` live sebelum merilis perubahan. Toolkit Python
> di `src/kumkm_esakip/` sudah memetakan sebagian besar perbedaan ini.

## 12. Panduan Pengembangan Aman

- **Jangan uji tulis di produksi.** Gunakan akun test + periode uji, atau staging.
- **Basis data pengembangan cukup sintetis.** Jalankan 13 migrasi lalu seed satker/program
  palsu. Tidak perlu salinan DB produksi; bila butuh data riil untuk validasi agregasi,
  ambil subset **anonim read-only tanpa tabel `users`**.
- **Perbaiki, jangan mewarisi cela.** `md5` tanpa salt dan `get_access()` yang
  `return true` sebaiknya diperbaiki saat menulis ulang.
- **Verifikasi ke `/v2`.** Banyak label di panduan ini berasal dari source lama; uji tiap
  perubahan terhadap situs live.
- **Sanitasi teks.** Karakter di atas `U+2100` (emoji) rusak menjadi `?` saat disimpan;
  bersihkan input. Kendala minimal 20 karakter (aturan validasi di klien `/v2`).
