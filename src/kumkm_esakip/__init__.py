"""kumkm-esakip — toolkit riset dan otomasi e-SAKIP Kementerian UMKM.

Modul:
    client    — HTTP client (login, render ev, get/save capaian, editPart)
    models    — dataclass Capaian, Satker, Program
    mapping   — peta satker/progid hasil riset
    dom       — parser HTML /v2/ev (ekstraksi sel capaian)
    validate  — validasi payload (emoji, kendala, persentase)
    payload   — bangun payload dari baris data
"""

__version__ = "0.1.0"

from .client import EsakipClient, EsakipError, LoginError
from .models import Capaian, Program, Satker
from .mapping import SATKERS, PROGRAMS

__all__ = [
    "EsakipClient",
    "EsakipError",
    "LoginError",
    "Capaian",
    "Program",
    "Satker",
    "SATKERS",
    "PROGRAMS",
    "__version__",
]
