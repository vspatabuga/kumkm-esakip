"""Model data e-SAKIP."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


@dataclass(frozen=True)
class Satker:
    id: str
    name: str
    short: str


@dataclass(frozen=True)
class Program:
    progid: int
    name: str
    ep_target: float
    satuan: str
    satker_id: str


@dataclass
class Capaian:
    """Satu baris capaian bulanan untuk sebuah program.

    `persentase` = capaian / epTarget * 100 (bukan rasio).
    `pelaksanaan` = 0..100 (persen).
    """

    programid: int
    bulanid: int
    satkerid: str
    maintarget: float
    target: float
    capaian: float
    persentase: float
    pelaksanaan: float
    realisasi: float
    ket: str
    kendala: str
    ecid: Optional[int] = None
    feedback: str = ""

    @property
    def bulan_name(self) -> str:
        return BULAN[self.bulanid - 1]

    def to_form(self) -> dict[str, str]:
        """Body form-urlencoded untuk POST /v2/ev/saveCapaian."""
        return {
            "programid": str(self.programid),
            "bulanid": str(self.bulanid),
            "maintarget": _num(self.maintarget),
            "satkerid": str(self.satkerid),
            "target": _num(self.target),
            "capaian": _num(self.capaian),
            "persentase": _num(self.persentase),
            "pelaksanaan": _num(self.pelaksanaan),
            "realisasi": _num(self.realisasi),
            "ket": self.ket,
            "kendala": self.kendala,
        }

    def as_dict(self) -> dict:
        return asdict(self)


def _num(v: float) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)
