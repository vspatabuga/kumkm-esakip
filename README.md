# kumkm-esakip

Toolkit riset dan otomasi untuk e-SAKIP Kementerian UMKM
(`https://esakip.umkm.go.id/v2/`).

Repo ini berisi hasil forensik antarmuka e-SAKIP serta pustaka Python untuk
membaca dan menulis capaian Rencana Aksi secara programatik.

## Status

- Riset: endpoint, kontrak form, dan struktur DOM terdokumentasi di
  [`docs/RESEARCH.md`](docs/RESEARCH.md).
- Pustaka & CLI: membaca tabel (`dump`), membaca state (`get`), menulis payload
  (`apply`, default dry-run), dan verifikasi (`verify`). Uji offline lulus.
- Operasi baca/tulis live membutuhkan akun e-SAKIP valid (`ESAKIP_USER` /
  `ESAKIP_PASS`). Struktur riset tetap bisa dipakai tanpa akun.

## Dokumentasi

- [`docs/PANDUAN-TEKNIS.md`](docs/PANDUAN-TEKNIS.md) — panduan teknis lengkap:
  arsitektur, autentikasi, peran, alur kerja laporan bulanan, skema data, kontrak API.
- [`docs/DIAGRAMS.md`](docs/DIAGRAMS.md) — 15 diagram alur (Mermaid + SVG): arsitektur,
  auth, workflow lapbul, state approval, sequence, ERD, agregasi, hirarki satker.
  Gambar SVG ter-render ada di [`docs/diagrams/`](docs/diagrams/).
- [`docs/SOURCE-ANALYSIS.md`](docs/SOURCE-ANALYSIS.md) — analisis paket source PHP lama.
- [`docs/RESEARCH.md`](docs/RESEARCH.md) — kontrak DOM & endpoint `/v2` live.

## Instal

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Penggunaan CLI

```bash
export ESAKIP_USER='...' ESAKIP_PASS='...'
export PYTHONPATH=src

# uji login (menyimpan cookie jar di /tmp/opencode/esakip_cookies.txt)
python -m kumkm_esakip.cli login

# render tabel satker 4142 bulan Oktober dan ringkas sel
python -m kumkm_esakip.cli dump 4142 --bulan 10

# state satu program
python -m kumkm_esakip.cli get 2324

# tulis payload dari file JSON (dry-run dulu, lalu --execute)
python -m kumkm_esakip.cli apply data/reference/payloads_units.json
python -m kumkm_esakip.cli apply data/reference/payloads_units.json --execute --keep-going --log apply_log.json

# verifikasi
python -m kumkm_esakip.cli verify data/reference/payloads_units.json
```

## Penggunaan sebagai pustaka

```python
from kumkm_esakip import EsakipClient
from kumkm_esakip.payload import build_capaian
from kumkm_esakip.validate import validate

cli = EsakipClient(cookie_path="/tmp/opencode/esakip_cookies.txt")
cli.login("USER", "PASS")

cap = build_capaian(
    2330, 10,
    target=1200, capaian=1555, pelaksanaan=100,
    realisasi=665_989_423,
    ket="...", kendala="...",
)
assert validate(cap) == []
cli.save_capaian(cap.to_form())
```

## Struktur

```
src/kumkm_esakip/
  client.py     HTTP client (login, render ev, get/save capaian, editPart)
  models.py     Satker, Program, Capaian, BULAN
  mapping.py    peta satker & progid hasil riset
  dom.py        parser HTML /v2/ev (sel capaian)
  validate.py   validasi payload (emoji, kendala, persentase)
  payload.py    builder Capaian dari baris data
  cli.py        antarmuka baris perintah
tests/          uji offline (parser, mapping, validasi)
data/reference/ snapshot payload Oktober 2026 (unit & Deputi)
docs/RESEARCH.md
```

## Batasan

- Tidak memakai Playwright; semua lewat HTTP form/AJAX.
- Jangan simpan kredensial di repo. Gunakan environment variable.
- Emoji (kode titik > U+2100) tidak selamat dan otomatis dibersihkan.

## Analisis source code

Lihat `docs/SOURCE-ANALYSIS.md` untuk analisis paket source PHP e-SAKIP (CodeIgniter 3, pra-/v2).
