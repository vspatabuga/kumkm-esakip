"""Validasi payload capaian sebelum dikirim.

Aturan hasil riset forensik:
- karakter emoji (kode titik > U+2100) berubah menjadi '?' di server → tolak.
- `kendala` minimal 20 karakter (persyaratan UI).
- `pelaksanaan` dan `persentase` berupa persen 0..100 (bukan rasio).
"""

from __future__ import annotations

import re
import unicodedata

from .models import Capaian

MIN_KENDALA = 20
EMOJI_THRESHOLD = 0x2100


class ValidationError(ValueError):
    pass


def find_unsafe_chars(text: str) -> list[str]:
    """Kembalikan karakter dengan kode titik > U+2100 (emoji/simbol yang tidak selamat)."""
    return [ch for ch in text if ord(ch) > EMOJI_THRESHOLD]


def clean_text(text: str) -> str:
    """Buang karakter tidak selamat dan normalisasi spasi berlebih."""
    text = "".join(ch for ch in (text or "") if ord(ch) <= EMOJI_THRESHOLD)
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def validate(c: Capaian, strict_emoji: bool = True) -> list[str]:
    """Validasi satu Capaian. Kembalikan daftar masalah (kosong = valid)."""
    problems: list[str] = []
    if c.bulanid < 1 or c.bulanid > 12:
        problems.append(f"bulanid di luar 1..12: {c.bulanid}")
    if not (0 <= c.pelaksanaan <= 100):
        problems.append(f"pelaksanaan di luar 0..100: {c.pelaksanaan}")
    if len(clean_text(c.kendala)) < MIN_KENDALA:
        problems.append(f"kendala < {MIN_KENDALA} karakter: {c.kendala!r}")
    if not clean_text(c.ket):
        problems.append("ket wajib diisi")
    if c.target < 0 or c.capaian < 0:
        problems.append("target/capaian negatif")
    if strict_emoji:
        for field_name in ("ket", "kendala"):
            bad = find_unsafe_chars(getattr(c, field_name))
            if bad:
                codes = ", ".join(f"U+{ord(ch):04X}" for ch in bad)
                problems.append(f"{field_name} mengandung karakter tidak selamat: {codes}")
    return problems


def compute_persentase(capaian: float, ep_target: float) -> float:
    """persentase = capaian / epTarget * 100 (dibulatkan 2 desimal)."""
    if ep_target == 0:
        return 0.0
    return round(capaian / ep_target * 100, 2)
