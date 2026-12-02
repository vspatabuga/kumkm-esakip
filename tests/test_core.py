"""Uji parser DOM, mapping, validasi, dan perhitungan payload (offline)."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from kumkm_esakip import dom, mapping  # noqa: E402
from kumkm_esakip.models import Capaian  # noqa: E402
from kumkm_esakip.payload import build_capaian  # noqa: E402
from kumkm_esakip.validate import compute_persentase, validate  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(REPO, "data", "reference")

SAMPLE_HTML = """
<a id="editCapaian" data-progid="2324" data-satkerid="4142" data-bulanid="1">0</a>
<td id="tg23241">0</td>
<td id="cp23241"><div>0</div></td>
<td id="ps23241">0%</td>
<td id="lk23241">85%</td>
<td id="rea23241">1,086,604,979</td>
<td id="kt23241">masih dalam tahap perencanaan</td>
<td id="kdl23241">pergeseran jadwal kegiatan</td>
<td id="feed23241"></td>
"""


def test_parse_progids_and_satker():
    assert dom.parse_progids(SAMPLE_HTML) == [2324]
    assert dom.parse_satker_id(SAMPLE_HTML) == "4142"


def test_parse_cells():
    cells = dom.parse_cells(SAMPLE_HTML, 2324, 1)
    assert cells["cp"] == "0"
    assert cells["lk"] == "85%"
    assert cells["rea"] == "1,086,604,979"
    assert "perencanaan" in cells["kt"]


def test_has_month():
    assert dom.has_month(SAMPLE_HTML, 2324, 1)
    assert not dom.has_month(SAMPLE_HTML, 2324, 10)


def test_to_number_formats():
    assert dom.to_number("1,086,604,979") == 1086604979.0
    assert dom.to_number("85%") == 85.0
    assert dom.to_number("97.45") == 97.45
    assert dom.to_number("1.290,50") == 1290.5
    assert dom.to_number("1,290.50") == 1290.5
    assert dom.to_number("0,00") == 0.0
    assert dom.to_number("-") is None
    assert dom.to_number("") is None


def test_mapping_consistency():
    assert len(mapping.PROGRAMS) == 24
    assert mapping.PROGRAMS[2324].satker_id == "4142"
    assert mapping.PROGRAMS[2306].satker_id == "41"
    assert len(mapping.programs_for("4142")) == 4
    assert len(mapping.programs_for("41")) == 6
    assert 2503 not in mapping.PROGRAMS
    total = sum(len(mapping.programs_for(s)) for s in mapping.SATKERS)
    assert total == 24


def test_compute_persentase():
    assert compute_persentase(11562, 11864) == 97.45
    assert compute_persentase(10, 0) == 0.0


def test_build_capaian_recomputes_persentase():
    c = build_capaian(2306, 10, target=10700, capaian=11562, pelaksanaan=90,
                      realisasi=1292185548, ket="test", kendala="a"*25)
    assert c.persentase == 97.45
    assert c.maintarget == 11864
    assert c.satkerid == "41"


def test_validate_ok():
    c = build_capaian(2324, 10, target=1, capaian=1, pelaksanaan=85,
                      realisasi=1000, ket="ok", kendala="kendala panjang minimal dua puluh")
    assert validate(c) == []


def test_validate_rejects_emoji_and_short_kendala():
    c = Capaian(programid=2324, bulanid=10, satkerid="4142", maintarget=3,
                target=1, capaian=1, persentase=33.3, pelaksanaan=85,
                realisasi=1000, ket="ok \U0001F600", kendala="pendek")
    problems = validate(c)
    assert any("tidak selamat" in p for p in problems)
    assert any("kendala <" in p for p in problems)


def test_reference_payloads_valid():
    path = os.path.join(REF, "payloads_units.json")
    if not os.path.exists(path):
        pytest.skip("reference payloads tidak ada")
    rows = json.load(open(path, encoding="utf-8"))
    assert len(rows) == 18
    for r in rows:
        c = build_capaian(r["programid"], r["bulanid"], target=r["target"],
                          capaian=r["capaian"], pelaksanaan=r["pelaksanaan"],
                          realisasi=r["realisasi"], ket=r["ket"], kendala=r["kendala"])
        assert validate(c) == [], (r["programid"], validate(c))
