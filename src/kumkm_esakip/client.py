"""HTTP client e-SAKIP.

Meniru perilaku form / AJAX di halaman /v2/ev. Server tidak memakai CSRF token;
autentikasi cukup cookie sesi hasil POST /v2/auth/login.
"""

from __future__ import annotations

import json
from http.cookiejar import MozillaCookieJar
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from .mapping import BASE_URL

USER_AGENT = "kumkm-esakip/0.1 (+https://github.com/vspatabuga/kumkm-esakip)"


class EsakipError(Exception):
    """Kesalahan umum e-SAKIP (HTTP, parse, respons state:0)."""


class LoginError(EsakipError):
    """Login ditolak (Incorrect User or Password)."""


class EsakipClient:
    """Klien HTTP dengan cookie jar persisten.

    Args:
        cookie_path: lokasi cookie jar. Muat bila ada, simpan tiap request.
    """

    def __init__(self, cookie_path: Optional[str] = None, base_url: str = BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.cookie_path = cookie_path
        self.jar = MozillaCookieJar(cookie_path) if cookie_path else None
        if cookie_path:
            try:
                self.jar.load(ignore_discard=True, ignore_expires=True)
            except (FileNotFoundError, OSError):
                pass
        handlers = [HTTPCookieProcessor(self.jar)] if self.jar else []
        self.opener = build_opener(*handlers)
        self.opener.addheaders = [
            ("User-Agent", USER_AGENT),
            ("Accept", "text/html,application/json,*/*"),
        ]
        self._logged_in = False

    # -- low level -------------------------------------------------------
    def _save(self) -> None:
        if self.jar:
            self.jar.save(ignore_discard=True, ignore_expires=True)

    def _request(self, method: str, path: str, data: Optional[dict] = None,
                 json_body: bool = False) -> tuple[int, str]:
        url = path if path.startswith("http") else f"{self.base_url}/{path.lstrip('/')}"
        body: Optional[bytes] = None
        headers: dict[str, str] = {}
        if data is not None:
            if json_body:
                body = json.dumps(data).encode()
                headers["Content-Type"] = "application/json"
                headers["X-Requested-With"] = "XMLHttpRequest"
            else:
                body = urlencode(data).encode()
                headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = Request(url, data=body, headers=headers,
                      method=method.upper())
        try:
            with self.opener.open(req) as resp:
                text = resp.read().decode("utf-8", "replace")
                self._save()
                return resp.status, text
        except HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            self._save()
            raise EsakipError(f"HTTP {e.code} on {method} {url}: {text[:300]}") from e
        except URLError as e:
            raise EsakipError(f"network error on {method} {url}: {e}") from e

    def _post_json(self, path: str, data: dict) -> Any:
        _, text = self._request("POST", path, data)
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise EsakipError(f"non-JSON response from {path}: {text[:300]}") from e

    # -- auth ------------------------------------------------------------
    def login(self, userid: str, password: str) -> None:
        """Login sebagaimana form /v2/auth/login (userid/pass/loginsubmit)."""
        _, text = self._request(
            "POST", "/auth/login",
            {"userid": userid, "pass": password, "loginsubmit": "Login"},
        )
        if "Incorrect User or Password" in text or 'name="fLogin"' in text:
            raise LoginError("kredensial ditolak: Incorrect User or Password")
        if "Dashboard" not in text and "logout" not in text.lower():
            raise LoginError("login ambigu: halaman hasil tidak menampilkan Dashboard/logout")
        self._logged_in = True

    @property
    def logged_in(self) -> bool:
        return self._logged_in

    def logout(self) -> None:
        try:
            self._request("GET", "/auth/logout")
        finally:
            self._logged_in = False

    # -- read ------------------------------------------------------------
    def render_ev(self, satkerid: str, tahun: int = 2026) -> str:
        """POST /v2/ev — satu-satunya cara tabel Rencana Aksi dirender server."""
        _, text = self._request("POST", "/ev", {"tahun": str(tahun), "evsatker": str(satkerid)})
        if len(text) < 5000:
            raise EsakipError(f"render /ev terlalu pendek ({len(text)} byte) untuk satker {satkerid}")
        return text

    def get_capaian_prog(self, programid: int, bulanid: int) -> Optional[dict]:
        """POST /v2/ev/getCapaianProg — state capaian satu program/bulan."""
        try:
            data = self._post_json("/ev/getCapaianProg",
                                   {"programid": str(programid), "bulanid": str(bulanid)})
        except EsakipError:
            raise
        if not isinstance(data, list):
            raise EsakipError(f"getCapaianProg bukan list: {data!r}")
        return data[0] if data else None

    # -- write -----------------------------------------------------------
    def save_capaian(self, form: dict[str, str]) -> dict:
        """POST /v2/ev/saveCapaian. Kembalikan respons JSON {state,message,data}."""
        resp = self._post_json("/ev/saveCapaian", form)
        if not isinstance(resp, dict):
            raise EsakipError(f"saveCapaian bukan objek: {resp!r}")
        if resp.get("state") != 1:
            raise EsakipError(f"saveCapaian ditolak: {resp}")
        return resp

    def edit_part(self, t: str, f: str, val: str, i: str | int) -> dict:
        """POST /v2/ev/editPart — inline edit sel (dataType json)."""
        resp = self._post_json("/ev/editPart", {"t": t, "f": f, "val": val, "i": str(i)})
        if not isinstance(resp, dict):
            raise EsakipError(f"editPart bukan objek: {resp!r}")
        if resp.get("state") != 1:
            raise EsakipError(f"editPart ditolak: {resp}")
        return resp

    def save_sasaran(self, satkerid: str, tahun: int, sasaran: str, urut: int = 1000) -> dict:
        resp = self._post_json("/ev/saveSasaran", {
            "satkerid": str(satkerid), "tahun": str(tahun),
            "sasaran": sasaran, "urut": str(urut)})
        if resp.get("state") != 1:
            raise EsakipError(f"saveSasaran ditolak: {resp}")
        return resp

    def save_indikator(self, satkerid: str, sas_id: str, indikator: str,
                       urut: int = 1000) -> dict:
        resp = self._post_json("/ev/saveIndikator", {
            "satkerid": str(satkerid), "sasId": sat_id,
            "indikator": indikator, "urut": str(urut)})
        if resp.get("state") != 1:
            raise EsakipError(f"saveIndikator ditolak: {resp}")
        return resp

    def save_program(self, satkerid: str, ind_id: str, sas_id: str, program: str,
                     target: float, satuan: str, pagu: float, urut: int = 1000) -> dict:
        resp = self._post_json("/ev/saveProgram", {
            "satkerid": str(satkerid), "indId": ind_id, "sasId": sas_id,
            "program": program, "target": str(target), "satuan": satuan,
            "pagu": str(pagu), "urut": str(urut)})
        if resp.get("state") != 1:
            raise EsakipError(f"saveProgram ditolak: {resp}")
        return resp
