"""Peta satker dan program e-SAKIP, hasil riset Oktober 2026.

Sumber: forensik data/dom_<satker>.html + docs/PLAN.md di repo esakip-october.
"""

from __future__ import annotations

from .models import Program, Satker

BASE_URL = "https://esakip.umkm.go.id/v2"

SATKERS: dict[str, Satker] = {
    "4142": Satker("4142", "Sekretariat Deputi Bidang Usaha Mikro", "Sesdep"),
    "4143": Satker("4143", "Asdep Legalitas dan Pelindungan", "Asdep 1.1"),
    "4144": Satker("4144", "Asdep Pengembangan Kapasitas", "Asdep 1.2"),
    "4145": Satker("4145", "Asdep Pembiayaan", "Asdep 1.3"),
    "4146": Satker("4146", "Asdep Pemasaran dan Digitalisasi", "Asdep 1.4"),
    "4147": Satker("4147", "Asdep Kemitraan dan Rantai Pasok", "Asdep 1.5"),
    "41": Satker("41", "Deputi Bidang Usaha Mikro (agregat)", "Deputi"),
}


def _p(progid, name, ep_target, satuan, satker_id) -> Program:
    return Program(progid, name, ep_target, satuan, satker_id)


PROGRAMS: dict[int, Program] = {
    # 4142 Sesdep (2503 duplikat 2325 — sengaja tidak dipetakan)
    2324: _p(2324, "Layanan Dukungan Manajemen Internal", 3, "Layanan", "4142"),
    2325: _p(2325, "Layanan Manajemen Kinerja Internal", 4, "Dokumen", "4142"),
    2328: _p(2328, "Koordinasi Pelaksanaan Kegiatan Program", 1, "Kegiatan", "4142"),
    2329: _p(2329, "Layanan Sarana dan Prasarana Internal", 1, "Layanan", "4142"),
    # 4143 Asdep 1.1
    2330: _p(2330, "Layanan Bantuan dan Pendampingan Hukum bagi Usaha Mikro", 1548, "orang", "4143"),
    2331: _p(2331, "Fasilitasi Penerbitan NIB bagi Usaha Mikro", 10316, "UMKM", "4143"),
    2332: _p(2332, "Fasilitasi Standarisasi dan Sertifikasi Produk", 20161, "Produk", "4143"),
    # 4144 Asdep 1.2
    2333: _p(2333, "Fasilitas Peningkatan Kapasitas Pengusaha Afirmatif", 2000, "UMKM", "4144"),
    2334: _p(2334, "Fasilitas Pengembangan Kapasitas Sektor Prioritas", 6000, "UMKM", "4144"),
    2335: _p(2335, "Fasilitas bagi UMKM Mendukung Makan Bergizi Gratis", 8193, "UMKM", "4144"),
    2336: _p(2336, "Fasilitas Pengembangan Kapasitas Berbasis Kompetensi", 668, "UMKM", "4144"),
    # 4145 Asdep 1.3
    2337: _p(2337, "Pendampingan & Peningkatan Pembiayaan Akses KUR", 10000, "UMKM", "4145"),
    2340: _p(2340, "Pendampingan & Penguatan Permodalan Non-KUR", 3000, "UMKM", "4145"),
    2341: _p(2341, "Koordinasi Pembiayaan Subsidi Bunga/Marjin KUR", 1, "Laporan", "4145"),
    # 4146 Asdep 1.4
    2344: _p(2344, "Fasilitasi Perluasan Akses Pasar/Promosi", 3500, "Usaha Mikro", "4146"),
    2345: _p(2345, "Pendampingan Akses pada Infrastruktur Publik", 600, "Usaha Mikro", "4146"),
    # 4147 Asdep 1.5
    2342: _p(2342, "Peningkatan Kemitraan dan Rantai Pasok", 410, "UMKM", "4147"),
    2343: _p(2343, "Fasilitasi dan Pembinaan melalui PLUT-UMKM", 1940, "UMKM", "4147"),
    # 41 Deputi (agregat)
    2306: _p(2306, "Fasilitasi Legalitas dan Pelindungan Usaha Mikro", 11864, "UMi", "41"),
    2307: _p(2307, "Fasilitasi Legalitas (produk) / Standarisasi", 20161, "Produk", "41"),
    2308: _p(2308, "Pengembangan Kapasitas Usaha Mikro", 16861, "UMi", "41"),
    2309: _p(2309, "Pembiayaan Usaha Mikro", 13000, "UMi", "41"),
    2310: _p(2310, "Perluasan Pemasaran dan Digitalisasi Usaha Mikro", 4100, "UMi", "41"),
    2311: _p(2311, "Penguatan Kemitraan dan Rantai Pasok", 2350, "UMi", "41"),
}


def programs_for(satker_id: str) -> list[Program]:
    return [p for p in PROGRAMS.values() if p.satker_id == satker_id]
