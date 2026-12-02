"""Parser DOM /v2/ev untuk ekstraksi sel tabel Rencana Aksi.

Halaman dirender server (POST /v2/ev). Tabel punya satu blok per program, setiap
sel ber-id `<prefix><progid><bulan>`:

    tg<progid><bulan>    target bulan (anchor modal edit capaian)
    cp<progid><bulan>    capaian output
    ps<progid><bulan>    persentase (%)
    lk<progid><bulan>    status pelaksanaan (%)
    rea<progid><bulan>   realisasi anggaran
    kt<progid><bulan>    keterangan
    kdl<progid><bulan>   kendala
    feed<progid><bulan>  feedback

`bulan` = 1..12 tanpa padding (bulan 10 → "...10").
"""

from __future__ import annotations

import re
from typing import Optional

CELL_PREFIXES = ("tg", "cp", "ps", "lk", "rea", "kt", "kdl", "feed")
_EDIT_RE = re.compile(r'data-progid="(\d+)"[^>]*data-bulanid="(\d+)"')
_BULAN_RE = re.compile(r'data-progid="(\d+)"(?:[^>]*)')


def parse_progids(html: str) -> list[int]:
    """Daftar progid unik (urut kemunculan) dari anchor editCapaian."""
    seen: list[int] = []
    for m in _EDIT_RE.finditer(html):
        pid = int(m.group(1))
        if pid not in seen:
            seen.append(pid)
    return seen


def parse_satker_id(html: str) -> Optional[str]:
    m = re.search(r"data-satkerid=\"(\d+)\"", html)
    return m.group(1) if m else None


def _clean(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw).replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", text).strip()


def parse_cells(html: str, progid: int, bulanid: int) -> dict[str, str]:
    """Ekstrak sel (<prefix><progid><bulanid>) untuk satu program/bulan."""
    out: dict[str, str] = {}
    for prefix in CELL_PREFIXES:
        target = f"{prefix}{progid}{bulanid}"
        m = re.search(rf'<td[^>]*id="{target}"[^>]*>(.*?)</td>', html, re.S)
        if m:
            out[prefix] = _clean(m.group(1))
    return out


def has_month(html: str, progid: int, bulanid: int) -> bool:
    return f'id="cp{progid}{bulanid}"' in html


def to_number(text: Optional[str]) -> Optional[float]:
    """Parse angka sel /v2/ev.

    Sel dirender dengan Intl.NumberFormat default (locale en): pemisah ribuan
    koma, desimal titik — mis. '1,086,604,979' atau '97.45'. Toleran juga
    terhadap '85%' dan format titik-ribuan '1.290,50'.
    """
    if text is None:
        return None
    t = text.strip().replace("%", "").replace("\xa0", "").strip()
    if not t or t in {"-", "–"}:
        return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", "").replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None
