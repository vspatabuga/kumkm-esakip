"""Bangun payload Capaian dari baris data + program mapping."""

from __future__ import annotations

from typing import Optional

from .mapping import PROGRAMS
from .models import Capaian
from .validate import clean_text, compute_persentase


def build_capaian(
    programid: int,
    bulanid: int,
    *,
    target: float,
    capaian: float,
    pelaksanaan: float,
    realisasi: float,
    ket: str,
    kendala: str,
    ep_target: Optional[float] = None,
    persentase: Optional[float] = None,
) -> Capaian:
    """Susun Capaian. `maintarget` = epTarget program (default dari PROGRAMS).

    Bila `persentase` tidak diberikan, dihitung capaian/epTarget*100.
    """
    prog = PROGRAMS.get(programid)
    if prog is None:
        raise KeyError(f"programid {programid} tidak dikenal (lihat mapping.PROGRAMS)")
    ep = float(ep_target if ep_target is not None else prog.ep_target)
    pers = compute_persentase(capaian, ep) if persentase is None else float(persentase)
    return Capaian(
        programid=programid,
        bulanid=bulanid,
        satkerid=prog.satker_id,
        maintarget=ep,
        target=float(target),
        capaian=float(capaian),
        persentase=pers,
        pelaksanaan=float(pelaksanaan),
        realisasi=float(realisasi),
        ket=clean_text(ket),
        kendala=clean_text(kendala),
    )
