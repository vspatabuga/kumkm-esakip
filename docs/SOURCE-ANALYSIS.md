# Analisis Source Code e-SAKIP

Analisis terhadap paket source code PHP e-SAKIP yang diperoleh dari arsip
`https://cloud.kangbacot.my.id/s/Wztic9t3b2BMD4q` (file `esakip-001.zip`, 5.8 GB).

## Ringkasan penting

Paket ini **CodeIgniter 3.1.11** dan **lebih tua** daripada situs live. Bukti:

- `application/config/config.php` → `$config['base_url'] = 'http://esakip.test/';`
  (komentar lama menyebut `https://esakip.kemenkopukm.go.id`).
- Tidak ada prefix `/v2` sama sekali di seluruh source.
- Pesan gagal login di source: `Incorrect username or password.`
  Sedangkan situs live: `Incorrect User or Password!!`.

Artinya source ini adalah basis **pra-`/v2`**, bukan build yang sedang deploy.
Meski begitu, struktur data dan alur bisnis (md5, `ev_program`/`ev_capaian`,
role & approval) masih menjadi rujukan kuat untuk memahami sistem live.

Arsip juga memuat sub-aplikasi `simoeku/` (CI terpisah, hanya `Welcome.php`) dan
folder `db/` yang berisi **hanya SQL wilayah** (provinces/cities/districts/villages).
Tidak ada dump data satker/program/user produksi di dalam paket.

## Autentikasi

`application/controllers/Auth.php`, `application/models/Auth_model.php`.

- Login: `POST /auth/login` field `userid`, `pass`, `loginsubmit`.
- Query:

  ```sql
  SELECT id, username, superuser, surename, ownerId, userGroup
  FROM users
  WHERE username = ? AND password = ? AND status = 1 AND del = 0
  ```

- Password disimpan sebagai **md5 tanpa salt** (`md5($pass)`).
- Sukses → set session `userid, username, surename, superuser, oid (ownerId),
  userGroup, signed, satker_status`. `ownerId` = `SatkerID`; bila status satker
  `inactive` login ditolak.
- Tidak ada self-registration. Akun dibuat admin (`Users` controller):
  username `alpha_dash` max 50 unik, password min 6 max 32 (di-md5), email unik,
  `ownerId` dari post `ownerid`, `userGroup` dari post `groups`,
  `superuser=1` bila groups `superuser`.

### Role (userGroup)

`pan_rb`, `inspektorat`, `admin_unit`, `admin_sesdep`, `administrator`,
`superuser`. Selain kolom `userGroup`, `Users_model.setUserRole` juga menulis
tabel Yii-style `authassignment(userid, itemname)`.

## RBAC

`application/libraries/Myinit.php`.

- Konstanta: `USERID, USERNAME, SURENAME, SUPERUSER, OID, GROUPS, SIGNED,
  SATKER_STATUS`; `LIST_ESELON_1=['11','12','13','14']`,
  `LIST_ESELON_2=['21','22','23','24']`; `MY_ESELON` dari `satker.Eselon`.
- `check_access()`: bila `SUPERUSER == 1` lolos. Selain itu memanggil
  `get_access()` yang **diawali baris `return true;`** sehingga query
  `authassignment`/`authitemchild` menjadi dead code. **RBAC efektif nonaktif**
  pada source ini.
- `harus_login()` redirect ke `auth/login` bila `signed` kosong.

## Skema data

### Tabel lama (dipakai situs live /v2)

`ev_sasaran`, `ev_program`, `ev_capaian`. `Ev_model.getCapaianProg` join
`ev_program ep LEFT JOIN ev_capaian ec ON ep.id = ec.programid AND ec.bulanid`.

Kolom hasil: `ec.id`, `ec.program`, `ep.target AS epTarget`, `ep.satuan AS epSatuan`,
`ec.target AS ecTarget`, `ec.capaian`, `ec.persentase`, `ec.ket`, `ec.pelaksanaan`,
`ec.realisasi`, `ec.kendala`, `ec.feedback`, `ecid = ec.id`. Ada view `ev_all`.

### Tabel rewrite (versi source ini)

- `sasaran(id, periodeId, satkerId, sasaran, entry_by, entry_at, update_by, update_at)`
- `indikator(id, sasaran_id, indikator, target, satuan, ...)`
- `sasaran_indikator(id, indikator_id, pk_program_kode, target, satuan, pagu,
  program, created_at, updated_at, targetB01..targetB12)`
- `pk_program(id, kode, status, no_revisi, periodeId, bulan, pagu, level)`
- `lapbul`, `lapbul_eviden`, `log_lapbul`, `agenda`, `peserta_agenda`, `taging`,
  `provinsi`, `kota`, `kecamatan`, `desa`

### `lapbul` (migration 003)

`id, pk_program_kode, satkerId, bulan, periodeId, realisasi_kin_volume BIGINT,
realisasi_kin_persen FLOAT, realisasi_angg_jumlah BIGINT, realisasi_angg_persen
FLOAT, realisasi_status_pelaksanaan FLOAT, kendala MEDIUMTEXT, tindak_lanjut
MEDIUMTEXT, keterangan MEDIUMTEXT, provinsi MEDIUMTEXT(json), city MEDIUMTEXT(json),
entry_by_adm_unit, entry_by_adm_unit_at, last_updated_by, last_updated_at,
is_acc_by_sesdep BOOL, acc_by_sesdep, feedback_sesdep, acc_by_sesdep_at,
updated_acc_by_sesdep_at, is_acc_by_admin BOOL, acc_by_admin, feedback_admin,
acc_by_admin_at, updated_acc_by_admin_at, return_to_unit BOOL, return_to_sesdep
BOOL, inputed_by_sesdep BOOL`.

### `log_lapbul` (migration 013)

`id, lapbul_id, action ENUM("create","update","acc_by_sesdep","acc_by_admin",
"return"), changes JSON, performed_by VARCHAR(255), role VARCHAR(100), remarks
TEXT, performed_at DATETIME, created_at DATETIME`.

### `users`

`id, username, password (md5), surename, email, createtime, lastvisit, superuser,
status, userGroup, ownerId, del, create_by, evaluator`. Join
`satker ON ownerid = satkerid`.

### `satker`

`SatkerID, satker (nama), Eselon` (11–14 Eselon 1, 21–24 Eselon 2), `parent`
(tree; 0 = root), `status` (`active`/`passive`/`inactive`), `referensi_satker_id`
(kode ref dari Excel).

## Alur bisnis / workflow (Pk controller)

Rantai approval:

```
admin_unit (input laporan bulanan)
   → admin_sesdep (approve / return)
      → administrator (approve / return)
```

Auto-approve bila `parent_satker == 417` atau `GROUPS == admin_sesdep`
(`inputed_by_sesdep`).

`storeLapbul` field POST: `satker_id, lapbul_satkter_id, bulan, periode_id,
pk_program_kode, pagu, target, realisasi_kin_volume` (strip koma),
`realisasi_angg_jumlah` (strip koma), `realisasi_status_pelaksanaan`
(koma → titik, float), `kendala, tindak_lanjut, keterangan, feedback_sesdep,
is_acc_by_sesdep, feedback_admin, is_acc_by_admin, return_to_unit,
return_to_sesdep, provinsi(json), city(json)`. Upsert by
`(pk_program_kode, bulan, periodeId, satkerId)`. Setiap aksi menulis
`log_lapbul`. Approve/return mengubah `is_acc_*`, `feedback_*`, `return_to_*`.

- Batas input: `Ev::index` mengizinkan input bila `current_date <=` tanggal 4
  bulan berikutnya dari `(tahun, start_bulan)`. Deadline input **tanggal 4 bulan
  berikutnya**.
- Periode disimpan di session (`periode`/`periodetahun`); `Home::changePeriode`
  POST `periode`.

## Endpoint / metode (tanpa prefix /v2)

- **Ev**: `index, storeSasaran, updateSasaran, storeIndikators,
  saveTargetKegiatan` (update `targetB{bulan}`, strip titik), `updateIndikators,
  storeKegiatans` (insert `sasaran_indikator` dari JSON `kegiatanData`
  `[{kode,target,satuan,pagu,program}]`), `deleteSasaran, deleteIndikator,
  deleteKegiatan, exportToExcel, build_hierarchy`. Respons JSON memakai
  `{status:true/false, message}` (**bukan** `{state}` seperti di live /v2).
- **Pk**: `lapbul, storeLapbul, master_pk, master_rab, changeStatus, importProgram,
  exportRab, exportLapbul, importPk, downloadImportTemplateRab,
  downloadImportTemplatePk, uploadEviden, downloadEviden, updateKodeProgram`.
- **PkHelper** (libraries): `createLogLapbul, lapbulCalculations(grouped)`
  (agregasi kode dot 4-level: pagu, rekap volume/anggaran, rata-rata status;
  inactive bila parent `status = 0`), `pkCalculations, build_hierarchy,
  handleSekretariatKhusus, handleEselon1, validateSatkerId, sendJsonResponse,
  handleExistingData, bulkInsertForAllMonths, getMaxNoRevisi`.
- **Home**: `index, browse, dasarhukum, dashboard, dokList, changePeriode,
  getAgenda`.
- Lain: `Agenda` (1369 baris), `Adm` (727), `Iku`, `Pk`, `Sakip`, `Taging`,
  `Users`, `Profile`, `Referensi`, `MasterWilayah`, `Migrate`.

Ukuran: total PHP controller+model+libraries **77.455 baris**. Controller
terbesar: `Pk` 1609, `Agenda` 1369, `Ev` 868, `Adm` 727.

## Import Excel PK (`importPk`)

Sheet mulai baris 2: kolom A `kode` (baris `UK-xxxxx` menandai perubahan kode
satker unit, prefix `UK-` di-strip), B `nama_sasaran`, C `nama_indikator`,
D `target`, E `satuan`. Mapping kode → satker via `satker.referensi_satker_id`.
Dua karakter awal `SatkerID` harus sama dengan satker pada form.

## Contoh data (`application/tes.json`)

JSON contoh sasaran → indikator → kegiatan_pendukung (`sasaran_indikator`) untuk
"Deputi Bidang Usaha Mikro", `satkerId = 27`, `periodeId = 14`. Contoh kode nyata
`2738.BBA.001.052` (program "Koordinasi dan Monitoring layanan bantuan hukum dan
konsultasi usaha pelaku UMKM", pagu 506.450.000, `targetB01..12` null, `status 1`,
`no_revisi 1`). `format_mapping.xlsx` = template "DATA PESERTA PENERIMA"
(agenda), bukan import PK.

## Kredensial

`application/config/database.php` berisi kredensial dev lokal pengembang
(`127.0.0.1`, user `alvin`), **bukan** produksi. Tidak berguna untuk situs live.

## Dampak terhadap toolkit

- Kontrak live (`POST /v2/ev`, `saveCapaian`, sel `cp…/ps…/lk…/rea…`) tetap
  acuan utama dan sudah diimplementasi di `kumkm_esakip`.
- Source ini mengonfirmasi bahwa di balik layar ada rantai approval dan audit
  (`log_lapbul`) yang **belum** diekspos toolkit. Versi `/v2` kemungkinan
  menambahkan kolom realisasi kinerja volume/persen serta status pelaksanaan
  (lihat `lapbul`).
- Perbedaan format respons live (`{state}`) vs source (`{status}`) menandakan
  `/v2` adalah rewrite; jangan menyamakan kontrak keduanya.
