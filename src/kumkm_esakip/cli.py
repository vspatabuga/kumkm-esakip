"""CLI kumkm-esakip.

Subperintah:
    login        uji login, simpan cookie
    dump         render /v2/ev satker, simpan HTML, tampilkan ringkasan sel
    get          tampilkan state capaian satu program/bulan
    apply        tulis payload dari file JSON (default dry-run)
    verify       bandingkan payload dengan state server
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Iterable

from .client import EsakipClient, EsakipError
from .dom import parse_cells, parse_progids, to_number
from .mapping import PROGRAMS, SATKERS
from .models import Capaian
from .validate import validate

DEFAULT_COOKIE = "/tmp/opencode/esakip_cookies.txt"


def _client(args) -> EsakipClient:
    return EsakipClient(cookie_path=args.cookie)


def _load_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict) and "payloads" in data:
        data = data["payloads"]
    if not isinstance(data, list):
        raise SystemExit("file payload harus list JSON")
    return data


def _row_to_capaian(row: dict) -> Capaian:
    progid = int(row["programid"])
    prog = PROGRAMS.get(progid)
    if prog is None:
        raise SystemExit(f"programid {progid} tidak dikenal")
    return Capaian(
        programid=progid,
        bulanid=int(row.get("bulanid", 10)),
        satkerid=str(row.get("satkerid", prog.satker_id)),
        maintarget=float(row.get("maintarget", prog.ep_target)),
        target=float(row["target"]),
        capaian=float(row["capaian"]),
        persentase=float(row.get("persentase", 0)),
        pelaksanaan=float(row["pelaksanaan"]),
        realisasi=float(row["realisasi"]),
        ket=row["ket"],
        kendala=row["kendala"],
    )


# -- subcommands ----------------------------------------------------------
def cmd_login(args) -> int:
    cli = _client(args)
    user = os.environ.get("ESAKIP_USER")
    pwd = os.environ.get("ESAKIP_PASS")
    if not user or not pwd:
        print("set ESAKIP_USER dan ESAKIP_PASS di environment", file=sys.stderr)
        return 2
    try:
        cli.login(user, pwd)
    except EsakipError as e:
        print(f"LOGIN GAGAL: {e}", file=sys.stderr)
        return 1
    print("LOGIN OK")
    return 0


def cmd_dump(args) -> int:
    cli = _client(args)
    html = cli.render_ev(args.satker, args.tahun)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    progids = parse_progids(html)
    print(f"satker {args.satker}: {len(html)} byte, progid {progids}")
    for pid in progids:
        cells = parse_cells(html, pid, args.bulan)
        if cells:
            print(f"  {pid}: " + " ".join(f"{k}={v}" for k, v in cells.items() if k in ("cp", "ps", "lk", "rea")))
    return 0


def cmd_get(args) -> int:
    cli = _client(args)
    state = cli.get_capaian_prog(args.programid, args.bulan)
    if state is None:
        print(f"program {args.programid} bulan {args.bulan}: KOSONG")
        return 0
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 0


def cmd_apply(args) -> int:
    rows = _load_rows(args.file)
    cli = _client(args)
    results = []
    for row in rows:
        cap = _row_to_capaian(row)
        if args.only and cap.programid not in args.only:
            continue
        problems = validate(cap)
        if problems:
            print(f"[SKIP] {cap.programid}: {problems}", file=sys.stderr)
            results.append({"programid": cap.programid, "ok": False, "problems": problems})
            if not args.keep_going:
                break
            continue
        if args.dry_run:
            print(f"[DRY] {cap.programid} target={cap.target} capaian={cap.capaian} "
                  f"pers={cap.persentase} lk={cap.pelaksanaan} rea={cap.realisasi}")
            results.append({"programid": cap.programid, "ok": True, "dry_run": True})
            continue
        try:
            resp = cli.save_capaian(cap.to_form())
        except EsakipError as e:
            print(f"[FAIL] {cap.programid}: {e}", file=sys.stderr)
            results.append({"programid": cap.programid, "ok": False, "error": str(e)})
            if not args.keep_going:
                break
            continue
        print(f"[OK]   {cap.programid}: {resp.get('message')}")
        results.append({"programid": cap.programid, "ok": True, "response": resp})
        if args.sleep:
            import time
            time.sleep(args.sleep)
    if args.log:
        with open(args.log, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=2)
    return 0 if all(r["ok"] for r in results) else 1


def cmd_verify(args) -> int:
    rows = _load_rows(args.file)
    cli = _client(args)
    failures = 0
    for row in rows:
        cap = _row_to_capaian(row)
        if args.only and cap.programid not in args.only:
            continue
        state = cli.get_capaian_prog(cap.programid, cap.bulanid)
        if state is None:
            print(f"[FAIL] {cap.programid}: state kosong")
            failures += 1
            continue
        checks: list[tuple[str, bool]] = [
            ("target", _close(state.get("ecTarget"), cap.target)),
            ("capaian", _close(state.get("ecCapaian"), cap.capaian)),
            ("persentase", _close(state.get("persentase"), cap.persentase, 0.05)),
            ("pelaksanaan", _close(state.get("pelaksanaan"), cap.pelaksanaan)),
            ("realisasi", _close(state.get("realisasi"), cap.realisasi)),
        ]
        bad = [name for name, ok in checks if not ok]
        if bad:
            print(f"[FAIL] {cap.programid}: beda pada {bad}")
            failures += 1
        else:
            print(f"[PASS] {cap.programid}")
    print(f"\n{'PASS' if failures == 0 else 'FAIL'} — {failures} baris gagal")
    return 0 if failures == 0 else 1


def _close(actual, expected, tol: float = 0.001) -> bool:
    try:
        return abs(float(actual) - float(expected)) <= tol
    except (TypeError, ValueError):
        return False


# -- parser ---------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kumkm-esakip", description="Toolkit e-SAKIP KUMKM")
    p.add_argument("--cookie", default=DEFAULT_COOKIE, help="path cookie jar")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("login", help="uji login (env ESAKIP_USER/ESAKIP_PASS)")
    sp.set_defaults(func=cmd_login)

    sp = sub.add_parser("dump", help="render /v2/ev dan ringkas sel")
    sp.add_argument("satker", choices=sorted(SATKERS))
    sp.add_argument("--tahun", type=int, default=2026)
    sp.add_argument("--bulan", type=int, default=10)
    sp.add_argument("--out")
    sp.set_defaults(func=cmd_dump)

    sp = sub.add_parser("get", help="state capaian satu program/bulan")
    sp.add_argument("programid", type=int)
    sp.add_argument("--bulan", type=int, default=10)
    sp.set_defaults(func=cmd_get)

    sp = sub.add_parser("apply", help="tulis payload (default dry-run)")
    sp.add_argument("file")
    sp.add_argument("--execute", dest="dry_run", action="store_false", default=True)
    sp.add_argument("--only", type=int, nargs="*", help="batasi ke progid tertentu")
    sp.add_argument("--keep-going", action="store_true")
    sp.add_argument("--sleep", type=float, default=0.6)
    sp.add_argument("--log")
    sp.set_defaults(func=cmd_apply)

    sp = sub.add_parser("verify", help="bandingkan payload dengan state server")
    sp.add_argument("file")
    sp.add_argument("--only", type=int, nargs="*")
    sp.set_defaults(func=cmd_verify)

    return p


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
