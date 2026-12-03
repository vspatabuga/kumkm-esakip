# Diagram Arsitektur & Alur e-SAKIP

Dokumen ini memvisualisasikan cara kerja e-SAKIP berdasarkan analisis source code
(CodeIgniter 3.1.11, versi pre-`/v2`) dan observasi DOM situs live `/v2`.

Diagram memakai **Mermaid** sehingga tampil langsung saat dibuka di GitHub.

> Catatan versi: source yang dianalisis lebih tua dari situs live. Prefix `/v2`
> dan beberapa nama endpoint/JSON (`state` vs `status`) berbeda. Label `*` menandai
> bagian yang **wajib diverifikasi ulang terhadap `/v2` live**.

## Daftar Isi

1. [Arsitektur Sistem](#1-arsitektur-sistem)
2. [Flowchart Autentikasi & Otorisasi](#2-flowchart-autentikasi--otorisasi)
3. [Peta Navigasi & Modul](#3-peta-navigasi--modul)
4. [Workflow Laporan Bulanan (Lapbul)](#4-workflow-laporan-bulanan-lapbul)
5. [State Machine Approval](#5-state-machine-approval)
6. [Sequence: storeLapbul](#6-sequence-storelapbul)
7. [Sequence: Login](#7-sequence-login)
8. [Jendela Input (Deadline Tanggal 4)](#8-jendela-input-deadline-tanggal-4)
9. [Alur Rencana Aksi (Ev / Sasaran-Program)](#9-alur-rencana-aksi-ev--sasaran-program)
10. [Import Excel PK](#10-import-excel-pk)
11. [Logika Agregasi Kode Program](#11-logika-agregasi-kode-program)
12. [ERD (Entity Relationship)](#12-erd-entity-relationship)
13. [Hirarki Satker](#13-hirarki-satker)
14. [Kontrak API: source lama vs /v2 live](#14-kontrak-api-source-lama-vs-v2-live)

---

## 1. Arsitektur Sistem

![Diagram 01-arsitektur, render SVG](diagrams/01-arsitektur.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TB
    subgraph Client["Browser"]
        UI["SB Admin 2 UI<br/>Bootstrap 4 + jQuery + DataTables"]
    end

    subgraph App["e-SAKIP (CodeIgniter 3.1.11)"]
        direction TB
        Router["Router /v2/*"]
        subgraph Middleware["Lapisan Awal"]
            Myinit["Myinit library<br/>check_access / harus_login"]
            AuthC["Auth controller"]
        end
        subgraph Controllers["Controllers"]
            Home["Home"]
            Ev["Ev (Rencana Aksi)"]
            Pk["Pk (Lapbul + Master PK)"]
            Iku["Iku"]
            Sakip["Sakip"]
            Agenda["Agenda"]
            Adm["Adm / Users / Profile"]
        end
        subgraph Libraries["Libraries"]
            PkHelper["PkHelper<br/>agregasi + log"]
            Template["Template (view loader)"]
            Excel["Excel / PHPExcel"]
            Pdf["Pdfgenerator / dompdf"]
        end
        subgraph Models["Models"]
            Glomod["Glomod"]
            EvModel["ev_model"]
            AuthModel["Auth_model"]
            UsersModel["Users_model"]
        end
    end

    subgraph DB["MySQL"]
        Tables[("users, satker, sk_periode<br/>sasaran, indikator, sasaran_indikator<br/>pk_program, lapbul, lapbul_eviden<br/>log_lapbul, agenda, taging")]
    end

    UI -->|HTTP| Router --> Myinit --> AuthC
    Myinit --> Controllers
    Controllers --> Libraries
    Controllers --> Models
    Libraries --> Models
    Models --> Tables
    Template -->|theme_path| UI
```

</details>

---

## 2. Flowchart Autentikasi & Otorisasi

![Diagram 02-auth, render SVG](diagrams/02-auth.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    Start([Request ke controller terproteksi]) --> Signed{session 'signed' ada?}
    Signed -- Tidak --> RedirectLogin["redirect auth/login?src=..."]
    RedirectLogin --> LoginPage["Form login<br/>userid / pass / loginsubmit"]
    LoginPage --> PostLogin["POST /auth/login"]
    PostLogin --> Hash["password = md5(pass)"]
    Hash --> Query["SELECT ... FROM users<br/>WHERE username=? AND password=?<br/>AND status=1 AND del=0"]
    Query --> Found{Row ditemukan?}
    Found -- Tidak --> Fail["alert-danger<br/>'Incorrect username or password.'"]
    Fail --> LoginPage
    Found -- Ya --> SatkerCek{"satker active?<br/>(ownerId)"}
    SatkerCek -- 'inactive' --> Reject["Login ditolak"]
    SatkerCek -- active --> Session["Set session:<br/>userid, username, surename,<br/>superuser, oid, userGroup,<br/>signed, satker_status"]
    Session --> Home["redirect home"]
    Home --> Signed

    Signed -- Ya --> CheckAccess["Myinit::check_access"]
    CheckAccess --> SU{SUPERUSER == 1?}
    SU -- Ya --> Allow(["Akses lolos"])
    SU -- Tidak --> GetAccess["get_access()"]
    GetAccess --> Note["CATATAN SOURCE:<br/>baris 'return true;' di awal get_access()<br/>=> RBAC EFEKTIF NONAKTIF"]
    Note --> Allow
    Note -.->|perbaikan| RBAC["Query authassignment / authitemchild<br/>(Yii-style RBAC) - dead code"]
```

</details>

Warna pembeda peran (session `userGroup`):

![Diagram 03-roles, render SVG](diagrams/03-roles.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart LR
    roles["userGroup"] --> r1["superuser<br/>(bypass semua)"]
    roles --> r2["administrator<br/>(approve level admin)"]
    roles --> r3["admin_sesdep<br/>(approve level sesdep)"]
    roles --> r4["admin_unit<br/>(input lapbul unit)"]
    roles --> r5["inspektorat"]
    roles --> r6["pan_rb"]
```

</details>

---

## 3. Peta Navigasi & Modul

![Diagram 04-navigasi, render SVG](diagrams/04-navigasi.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart LR
    Login["/auth/login"] --> Home["/home<br/>dashboard"]

    Home --> Pemantauan
    Home --> PK
    Home --> Program["/pk/program<br/>Program"]
    Home --> Indikator["Indikator"]
    Home --> Profil["Profile"]
    Home --> Settings["Settings"]
    Home --> DokSAKIP["Dokumen SAKIP"]
    Home --> Deputi["Deputi Bidang Usaha"]

    subgraph Pemantauan["Pemantauan"]
        Ev["/ev<br/>Rencana Aksi<br/>(sasaran, program,<br/>capaian per bulan)"]
        Iku["/iku<br/>Indikator Kinerja Utama<br/>capaianB01..12"]
    end

    subgraph PK["Perjanjian Kinerja"]
        MasterPK["/pk<br/>Master PK<br/>(import Excel)"]
        MasterRAB["/pk master_rab<br/>Master RAB"]
        Lapbul["/pk lapbul<br/>Laporan Bulanan<br/>(input + approval)"]
        ExportPK["exportRab / exportLapbul"]
    end

    subgraph DokSAKIP["Dokumen SAKIP (/sakip)"]
        Koleksi["koleksi: iku, lain,<br/>laporan-kinerja, manual,<br/>pk, encana-aksi, renja, renstra"]
        Upload["uploadSakip (filepond)"]
        Collect["collect / accept"]
    end

    Home --> AgendaM["/agenda<br/>kegiatan + peserta + eviden"]
    Home --> AdmM["/adm /users /profile<br/>(admin)"]
```

</details>

---

## 4. Workflow Laporan Bulanan (Lapbul)

Inti proses bisnis versi baru: **input unit -> approval SESDEP -> approval Admin**.

![Diagram 05-workflow-lapbul, render SVG](diagrams/05-workflow-lapbul.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    A([admin_unit buka /pk lapbul]) --> B{Satker & periode & bulan dipilih?}
    B -- Belum --> B1["Pilih satker, periode, bulan"]
    B1 --> B
    B -- Ya --> C{Jendela input masih buka?<br/>current_date <= tgl 4 bulan berikutnya}
    C -- Tidak --> C1["allowed_to_input = false<br/>(tombol input disabled)"]
    C -- Ya --> D["Tampilkan pk_program per kode<br/>+ lapbul existing"]

    D --> E["admin_unit isi form:<br/>realisasi_kin_volume,<br/>realisasi_angg_jumlah,<br/>status_pelaksanaan,<br/>kendala, tindak_lanjut,<br/>keterangan, provinsi, city"]
    E --> F["POST /pk/storeLapbul"]
    F --> G["Upsert lapbul by<br/>(pk_program_kode, bulan, periodeId, satkerId)"]
    G --> H["createLogLapbul(action=create/update)"]
    H --> I{role == admin_sesdep?}

    I -- "admin_sesdep, is_acc_by_sesdep=1" --> J["Approve SESDEP<br/>createLogLapbul(acc_by_sesdep, 'Menyetujui')"]
    I -- "admin_sesdep, is_acc_by_sesdep=0" --> K["Reject SESDEP<br/>createLogLapbul(acc_by_sesdep, 'Menolak')"]
    I -- "administrator / superuser, is_acc_by_admin=1" --> L["Approve Admin<br/>return_to_unit=null, return_to_sesdep=null"]
    I -- "administrator, return_to_unit=1" --> M["Return ke UNIT<br/>createLogLapbul(return)"]
    I -- "administrator, return_to_sesdep=1" --> N["Return ke SESDEP<br/>createLogLapbul(return)"]

    J --> EndStep([Selesai / lanjut admin])
    K --> EndStep
    L --> Done([ACC final])
    M --> EndStep
    N --> EndStep
```

</details>

---

## 5. State Machine Approval

Status per baris `lapbul` dikodekan lewat flag boolean, bukan kolom status tunggal.

![Diagram 06-state-approval, render SVG](diagrams/06-state-approval.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
stateDiagram-v2
    [*] --> Draft: admin_unit input (create/update)
    Draft --> Draft: admin_unit update

    Draft --> MenungguSESDEP: submit unit
    MenungguSESDEP --> DisetujuiSESDEP: SESDEP is_acc_by_sesdep=1
    MenungguSESDEP --> DitolakSESDEP: SESDEP is_acc_by_sesdep=0 (feedback_sesdep)

    DisetujuiSESDEP --> MenungguAdmin: is_acc_by_admin null
    MenungguAdmin --> DisetujuiAdmin: Admin is_acc_by_admin=1
    MenungguAdmin --> KembaliKeUnit: Admin return_to_unit=1
    MenungguAdmin --> KembaliKeSesdep: Admin return_to_sesdep=1

    DitolakSESDEP --> Draft: unit revisi
    KembaliKeUnit --> Draft: unit revisi
    KembaliKeSesdep --> DisetujuiSESDEP: SESDEP review ulang

    DisetujuiAdmin --> [*]
```

</details>

Flag yang mengatur transisi (dari skema `lapbul`):

| Flag | Arti |
|------|------|
| `is_acc_by_sesdep` | SESDEP setuju (1) / tolak (0) |
| `is_acc_by_admin` | Admin setuju (1) |
| `return_to_unit` | Admin kembalikan ke unit |
| `return_to_sesdep` | Admin kembalikan ke sesdep |
| `inputed_by_sesdep` | Auto-approve bila parent satker == 417 atau GROUPS admin_sesdep |
| `feedback_sesdep` / `feedback_admin` | Catatan penolakan/approval |

---

## 6. Sequence: storeLapbul

![Diagram 07-sequence-storeLapbul, render SVG](diagrams/07-sequence-storeLapbul.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor U as admin_unit / sesdep / admin
    participant C as Pk controller
    participant H as PkHelper
    participant DB as MySQL

    U->>C: POST /pk/storeLapbul
    Note over U,C: satker_id, lapbul_satkter_id, bulan,<br/>periode_id, pk_program_kode, pagu, target,<br/>realisasi_kin_volume, realisasi_angg_jumlah,<br/>realisasi_status_pelaksanaan, kendala,<br/>tindak_lanjut, keterangan, feedback_*,<br/>is_acc_*, return_to_*, provinsi, city

    C->>C: normalize angka, strip koma, koma jadi titik utk status
    C->>C: hitung persen kin = vol/target x 100 dan anggaran = jumlah/pagu x 100

    C->>DB: get_where lapbul (kode,bulan,periodeId,satkerId)
    DB-->>C: lapbulExists | null

    C->>C: susun dataToSave (isi field acc bila role terkait)
    alt GROUPS == admin_sesdep
        C->>H: createLogLapbul(action=acc/update)
    else GROUPS == administrator/superuser
        C->>H: createLogLapbul(action=return/acc)
    end

    alt lapbulExists
        C->>DB: UPDATE lapbul
        C->>DB: UPDATE pk_program (status, no_revisi)
    else belum ada
        C->>DB: INSERT lapbul
    end

    H->>DB: INSERT log_lapbul
    C-->>U: JSON status true (source lama) atau state 1 (/v2 live)
```

</details>

---

## 7. Sequence: Login

![Diagram 08-sequence-login, render SVG](diagrams/08-sequence-login.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant A as Auth controller
    participant M as Auth_model
    participant DB as MySQL

    U->>B: isi userid + password
    B->>A: POST /auth/login (userid, pass, loginsubmit)
    A->>M: validate(userid, pass)
    M->>M: password = md5(pass)
    M->>DB: SELECT id,username,superuser,surename,<br/>ownerId,userGroup FROM users<br/>WHERE username=? AND password=?<br/>AND status=1 AND del=0
    DB-->>M: row | null
    alt row ada
        M->>DB: cek satker (ownerId) status
        alt satker active
            M-->>A: user data
            A->>A: set session (signed, oid, userGroup, ...)
            A-->>B: 303 redirect /home/dashboard
            B-->>U: Dashboard
        else satker inactive
            A-->>B: alert-danger login
        end
    else tidak ada
        A-->>B: alert-danger 'Incorrect ...'
    end
```

</details>

---

## 8. Jendela Input (Deadline Tanggal 4)

Aturan `allowed_to_input` di `Ev`, `Pk`, `Iku`:

![Diagram 09-jendela-input, render SVG](diagrams/09-jendela-input.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    S([Ada start_bulan + tahun?]) -- Tidak --> No["allowed_to_input = false"]
    S -- Ya --> Calc["base = tahun-start_bulan-01"]
    Calc --> Plus["base + 1 month"]
    Plus --> Day4["setDate(Y, m, 4)<br/>= tanggal 4 bulan berikutnya"]
    Day4 --> Cmp{"current_date <= tanggal 4?"}
    Cmp -- Ya --> Yes["allowed_to_input = true"]
    Cmp -- Tidak --> No
```

</details>

Contoh: input periode **Oktober** boleh sampai **4 November**. Setelah itu sel input
dikunci (tombol/sel disabled).

---

## 9. Alur Rencana Aksi (Ev / Sasaran-Program)

Menambah/mengubah struktur sasaran -> indikator -> kegiatan pendukung.

![Diagram 10-alur-ev, render SVG](diagrams/10-alur-ev.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    Start([Buka /ev]) --> Sel["Pilih satker, periode, start/end bulan"]
    Sel --> Load["Query sasaran (satkerId LIKE, periodeId)<br/>+ sasaran_indikator + lapbul"]
    Load --> Render["Render tabel:<br/>Sasaran / Indikator / Target per bulan<br/>/ Rekap / Lapbul"]

    Render --> Action{Pilih aksi}
    Action -- "Tambah Sasaran" --> SS["POST /ev/storeSasaran<br/>sasaran, urut, satkerid, tahun"]
    Action -- "Edit Sasaran" --> US["POST /ev/updateSasaran"]
    Action -- "Hapus Sasaran" --> DS["deleteSasaran"]

    Action -- "Tambah Indikator" --> SI["POST /ev/storeIndikators<br/>sasId, indikator, urut"]
    Action -- "Edit Indikator" --> UI["POST /ev/updateIndikators"]
    Action -- "Hapus Indikator" --> DI["deleteIndikator"]

    Action -- "Tambah Kegiatan Pendukung" --> SK["POST /ev/storeKegiatans<br/>kegiatanData JSON:<br/>[{kode,target,satuan,pagu,program}]"]
    Action -- "Set Target Bulanan" --> ST["POST /ev/saveTargetKegiatan<br/>update targetB01..12 (strip titik)"]
    Action -- "Hapus Kegiatan" --> DK["deleteKegiatan"]

    SS --> Log(["Tulis ke DB + redirect /v2/ev#..."])
    US --> Log
    DS --> Log
    SI --> Log
    UI --> Log
    DI --> Log
    SK --> Log
    ST --> Log
    DK --> Log
```

</details>

Growth: `sasaran_indikator` menyimpan `targetB01..targetB12` (masing-masing per bulan),
`pagu`, `program`, `satuan`, dan `pk_program_kode` (dot-4-level).

---

## 10. Import Excel PK

![Diagram 11-import-excel-pk, render SVG](diagrams/11-import-excel-pk.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    A([Admin buka Master PK]) --> B["Klik Import Excel -> pilih file"]
    B --> C["POST /pk/importPk (multipart)"]
    C --> D["Baca sheet mulai row 2"]
    D --> E{"Kolom A diawali 'UK-'?"}
    E -- Ya --> F["Ganti kode satker unit<br/>(strip prefix UK-)"]
    E -- Tidak --> G["Lanjut row"]
    F --> G
    G --> H["Map kode -> satker via<br/>satker.referensi_satker_id"]
    H --> I{"Prefix 2 char SatkerID<br/>sama dengan satker form?"}
    I -- Tidak --> X["Tolak / error"]
    I -- Ya --> J["Upsert pk_program<br/>(kode,status,no_revisi,<br/>periodeId,bulan,pagu,level)"]
    J --> K["bulkInsertForAllMonths<br/>(targetB per bulan)"]
    K --> L([Selesai + log])
```

</details>

Format sheet: `A=kode`, `B=nama_sasaran`, `C=nama_indikator`, `D=target`, `E=satuan`.
Template tersedia via `/pk/downloadImportTemplatePk`.

---

## 11. Logika Agregasi Kode Program

Kode program berformat **dot 4-level** (`PPPP.BBB.NNN.MMM`). Agregasi menghitung
total ke level parent dan menonaktifkan cabang bila parent `status=0`.

![Diagram 12-agregasi-kode, render SVG](diagrams/12-agregasi-kode.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    A([lapbulCalculations grouped]) --> B["Loop tiap program group"]
    B --> C["Bangun statusMap: kode -> status"]
    C --> D["Loop tiap item pk_program"]
    D --> E["kodeParts = explode('.', kode)<br/>level = count(parts)"]
    E --> F{"Ada parent kode<br/>status == 0?<br/>(atau kode itu sendiri)"}
    F -- Ya --> G["isInactive -> pagu = 0<br/>(tetap dihitung struktur)"]
    F -- Tidak --> H["pagu tetap"]
    G --> I{"level == 4?"}
    H --> I
    I -- Ya --> J["Akumulasi volume/anggaran/status<br/>+ rekap kumulatif"]
    J --> K["Propagasi ke semua parent kode<br/>(array_slice 0..i)"]
    I -- Tidak --> K
    K --> L["Hitung rata-rata status:<br/>sum(status)/count"]
    L --> M([Result: per kode pagu, rekap, avg status])
```

</details>

Kolom hasil agregasi: total pagu, realisasi volume/anggaran (bulanan), rekap kumulatif,
dan **average status pelaksanaan**.

---

## 12. ERD (Entity Relationship)

![Diagram 13-erd, render SVG](diagrams/13-erd.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
erDiagram
    USERS {
        int id PK
        string username
        string password "md5"
        string surename
        string email
        int superuser
        int status
        string userGroup
        string ownerId FK
        int del
    }
    SATKER {
        string SatkerID PK
        string satker
        string Eselon
        string parent
        string status
        string referensi_satker_id
    }
    SK_PERIODE {
        int id PK
        int tahun
    }
    SASARAN {
        int id PK
        int periodeId FK
        string satkerId FK
        text sasaran
        string entry_by
    }
    INDIKATOR {
        int id PK
        int sasaran_id FK
        text indikator
        string target
        string satuan
    }
    SASARAN_INDIKATOR {
        int id PK
        int indikator_id FK
        string pk_program_kode
        string target
        string satuan
        bigint pagu
        string program
        string targetB01
        string targetB12
    }
    PK_PROGRAM {
        int id PK
        string kode
        int status
        int no_revisi
        int periodeId FK
        int bulan
        bigint pagu
        int level
    }
    LAPBUL {
        int id PK
        string pk_program_kode FK
        string satkerId FK
        int bulan
        int periodeId FK
        bigint realisasi_kin_volume
        float realisasi_kin_persen
        bigint realisasi_angg_jumlah
        float realisasi_angg_persen
        float realisasi_status_pelaksanaan
        text kendala
        text tindak_lanjut
        text keterangan
        bool is_acc_by_sesdep
        bool is_acc_by_admin
        bool return_to_unit
        bool return_to_sesdep
    }
    LOG_LAPBUL {
        int id PK
        int lapbul_id FK
        string action
        json changes
        string performed_by
        string role
        datetime performed_at
    }
    LAPBUL_EVIDEN {
        int id PK
        int lapbul_id FK
        string satkerId
        string file
    }
    AGENDA {
        int id PK
        string nama
        datetime waktu
    }
    PESERTA_AGENDA {
        int id PK
        int agenda_id FK
        string nama
    }

    USERS }o--|| SATKER : "ownerId"
    SATKER ||--o{ SATKER : "parent (tree)"
    SK_PERIODE ||--o{ SASARAN : "periodeId"
    SK_PERIODE ||--o{ PK_PROGRAM : "periodeId"
    SASARAN ||--o{ INDIKATOR : "sasaran_id"
    INDIKATOR ||--o{ SASARAN_INDIKATOR : "indikator_id"
    SASARAN_INDIKATOR }o--|| PK_PROGRAM : "pk_program_kode"
    PK_PROGRAM ||--o{ LAPBUL : "pk_program_kode"
    SATKER ||--o{ LAPBUL : "satkerId"
    LAPBUL ||--o{ LOG_LAPBUL : "lapbul_id"
    LAPBUL ||--o{ LAPBUL_EVIDEN : "lapbul_id"
    AGENDA ||--o{ PESERTA_AGENDA : "agenda_id"
```

</details>

> Skema dari 13 migrasi: `001_add_agenda` .. `013_add_log_lapbul`. Tabel lama dari
> live (`ev_sasaran`, `ev_program`, `ev_capaian`) tidak termasuk karena beda periode
> arsitektur; lihat [§14](#14-kontrak-api-source-lama-vs-v2-live).

---

## 13. Hirarki Satker

`satker.parent` membentuk tree. Root `parent=0`. Satker list di Home difilter
`left(satkerid,2)>20 OR in('15','16')`, `left(eselon,1)<3`, `length(satkerid)<5`.

![Diagram 14-satker-tree, render SVG](diagrams/14-satker-tree.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart TD
    Root["Kementerian UMKM<br/>(parent=0)"]
    Root --> E1a["Eselon 1 (11)"]
    Root --> E1b["Eselon 1 (12)"]
    Root --> E1c["Eselon 1 (13)"]
    Root --> E1d["Eselon 1 (14)"]
    E1a --> E2a["Eselon 2 (21)"]
    E1a --> E2b["Eselon 2 (22)"]
    E1b --> E2c["Eselon 2 (23)"]
    E1c --> E2d["Eselon 2 (24)"]
    E2a --> Unit["Unit kerja<br/>(4 digit satkerId)"]
    E2c --> Sekdep["Sekretariat Deputi<br/>(parent=417 untuk auto-approve)"]

    classDef lvl1 fill:#dbeafe,stroke:#1e40af;
    classDef lvl2 fill:#e0f2fe,stroke:#0369a1;
    class Root,E1a,E1b,E1c,E1d lvl1;
    class E2a,E2b,E2c,E2d lvl2;
```

</details>

> Mapping satker live (`4142`..`4147`, `41`) sudah dipetakan di
> `src/kumkm_esakip/mapping.py`.

---

## 14. Kontrak API: source lama vs /v2 live

Bagian yang **wajib diverifikasi ulang** terhadap `https://esakip.umkm.go.id/v2`.

![Diagram 15-kontrak-version, render SVG](diagrams/15-kontrak-version.svg)

<details><summary>Sumber Mermaid (klik untuk lihat/ubah)</summary>

```mermaid
flowchart LR
    subgraph Old["Source lama (base http://esakip.test)"]
        o1["/auth/login"]
        o2["/ev, /ev/storeSasaran, ..."]
        o3["/pk, /pk/storeLapbul, /pk/importPk"]
        o4["JSON {status:true/false,message}"]
        o5["password md5, tanpa prefix /v2"]
    end
    subgraph Live["Live /v2"]
        l1["/v2/auth/login<br/>(error 'Incorrect User or Password!!')"]
        l2["/v2/ev, POST /v2/ev body tahun&evsatker"]
        l3["/v2/ev/saveCapaian, getCapaianProg,<br/>editPart, saveSasaran/Indikator/Program"]
        l4["JSON {state:1,message} (saveCapaian)"]
        l5["tabel ev_sasaran/ev_program/ev_capaian"]
    end
    Old -.->|rewrite + prefix /v2| Live
```

</details>

Perbedaan kunci yang sudah diamati:

| Aspek | Source lama | /v2 live |
|-------|-------------|----------|
| Prefix URL | tanpa `/v2` | `/v2/...` |
| JSON save | `{status: bool, message}` | `{state: 1, message}` (saveCapaian) |
| Tabel capaian | `sasaran/indikator/sasaran_indikator` | `ev_sasaran/ev_program/ev_capaian` |
| Render tabel | server-side PHP | POST `/v2/ev` body `tahun&evsatker` |
| Login error | `Incorrect username or password.` | `Incorrect User or Password!!` |
| Endpoint inline edit | - | `editPart {t,f,val,i}` |

Pelajaran: **jangan port asumsi source lama ke live tanpa uji**. Gunakan toolkit
Python di repo (`kumkm_esakip`) yang sudah menargetkan kontrak `/v2` live dan parser
DOM-nya.

---

## Cara render ulang / ekspor

Diagram Mermaid tampil otomatis di GitHub. Untuk ekspor PNG/SVG (mis. untuk panduan PDF):

```bash
# opsi 1: mermaid-cli (butuh Node + Chromium)
npx -p @mermaid-js/mermaid-cli mmdc -i docs/DIAGRAMS.md -o docs/diagrams.pdf

# opsi 2: VS Code -> Markdown Preview Mermaid Support -> Export
```

</details>

Panduan teknis naratif tersedia di [PANDUAN-TEKNIS.md](./PANDUAN-TEKNIS.md).
