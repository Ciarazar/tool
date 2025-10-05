#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
payload_wrapper.py (no 'python -m'; uses console script)
- --list payload.bin
- -o OUT [-p name1,name2] payload.bin
Order:
  1) payload-dumper-go (fast, best)
  2) console script 'payload-dumper' (venv Scripts/PATH)
  3) For --list only: parse manifest via payload_dumper.update_metadata_pb2
Exit: 0 ok, 1 tool error, 2 bad args/file, 3 missing python deps (list fallback)
"""
import argparse, os, sys, shutil, subprocess, struct, importlib

def _safe_stdio():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
_safe_stdio()

def _find_in_dirs(names, dirs):
    for d in dirs:
        if not d: 
            continue
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return p
    return None

def _which(names, extra_dirs=None):
    extra_dirs = extra_dirs or []
    # 1) extra dirs (payload folder, app folder, tools, venv Scripts)
    hit = _find_in_dirs(names, extra_dirs)
    if hit:
        return hit
    # 2) venv Scripts / sys.prefix
    scripts = [os.path.join(sys.prefix, "Scripts"), os.path.join(sys.exec_prefix, "Scripts")]
    hit = _find_in_dirs(names, scripts)
    if hit:
        return hit
    # 3) PATH
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None

def _call(cmd, cwd=None):
    print("$ " + " ".join(f'"{c}"' if " " in str(c) else str(c) for c in (cmd if isinstance(cmd, (list,tuple)) else [cmd])))
    return subprocess.call(cmd, cwd=cwd)

def _list_with_go(go, payload):
    for arg in (["-l"], ["--list"]):
        try:
            out = subprocess.check_output([go] + arg + [payload], encoding="utf-8", errors="ignore")
            print(out.strip()); return 0
        except Exception:
            continue
    return 1

def _list_with_py(payload):
    # Only for LIST: import update_metadata_pb2 and parse manifest
    try:
        importlib.import_module("google.protobuf")
        um = importlib.import_module("payload_dumper.update_metadata_pb2")
        from google.protobuf.message import DecodeError  # type: ignore
    except Exception:
        print("[!] Missing python modules for list: payload-dumper, protobuf (and brotli).")
        print("    pip install --upgrade payload-dumper brotli protobuf")
        return 3
    with open(payload, "rb") as f:
        if f.read(4) != b"CrAU":
            print("[!] Not a valid payload.bin (missing magic CrAU)."); return 2
        try:
            _ver = struct.unpack(">Q", f.read(8))[0]
            manifest_len = struct.unpack(">Q", f.read(8))[0]
            _sig = struct.unpack(">I", f.read(4))[0]
        except struct.error:
            print("[!] Invalid payload header."); return 2
        blob = f.read(manifest_len)
    m = um.DeltaArchiveManifest()
    try:
        m.ParseFromString(blob)
    except DecodeError:
        print("[!] Could not parse manifest protobuf."); return 2
    for part in m.partitions:
        name = getattr(part, "partition_name", "")
        size = getattr(getattr(part, "new_partition_info", None), "size", 0)
        print(f"{name}\t{size}")
    return 0

def _extract_with_go(go, outdir, payload, parts):
    cmd = [go, "-o", outdir, payload]
    if parts: cmd = [go, "-o", outdir, "-p", parts, payload]
    return 0 if _call(cmd) == 0 else 1

def _extract_with_console(script, outdir, payload, parts):
    # Try common CLIs:
    #   payload-dumper --out OUT [--partitions name1,name2] payload.bin
    #   payload-dumper -o OUT [-p name1,name2] payload.bin
    tries = []
    if parts:
        tries += [
            [script, "--out", outdir, "--partitions", parts, payload],
            [script, "-o", outdir, "-p", parts, payload],
            [script, "-o", outdir, "--partitions", parts, payload],
            [script, "--out", outdir, "-p", parts, payload],
        ]
    else:
        tries += [
            [script, "--out", outdir, payload],
            [script, "-o", outdir, payload],
            # Some versions dump to CWD; as last resort run in outdir
        ]
    for cmd in tries:
        rc = _call(cmd)
        if rc == 0:
            return 0
    # last resort: run without out flag but with cwd=outdir
    rc = _call([script, payload], cwd=outdir)
    return 0 if rc == 0 else 1

def main():
    ap = argparse.ArgumentParser(description="payload.bin wrapper (console script strategy)")
    ap.add_argument("--list", action="store_true", help="List partitions")
    ap.add_argument("-o", "--out", dest="out", help="Output folder")
    ap.add_argument("-p", "--parts", dest="parts", help="Comma-separated partitions")
    ap.add_argument("payload", help="Path to payload.bin")
    a = ap.parse_args()

    payload = os.path.abspath(a.payload)
    if not os.path.exists(payload):
        print("[!] payload.bin not found:", payload); return 2

    pdir = os.path.dirname(payload)
    app_dir = os.path.dirname(os.path.abspath(__file__))
    extra = [pdir, app_dir, os.path.join(app_dir, "tools")]

    go = _which(["payload-dumper-go.exe", "payload-dumper-go"], extra_dirs=extra)
    cons = _which(
    ["payload-dumper.exe","payload-dumper","payload_dumper.exe","payload_dumper"],
    extra_dirs=extra)

    if a.list:
        if go:
            rc = _list_with_go(go, payload)
            if rc == 0: return 0
        # console script hiếm khi có --list; dùng parser python
        return _list_with_py(payload)

    outdir = a.out
    if not outdir:
        print("[!] Missing '-o OUT_DIR' for extraction."); return 2
    os.makedirs(outdir, exist_ok=True)

    parts = a.parts

    if go:
        return _extract_with_go(go, outdir, payload, parts)
    if cons:
        return _extract_with_console(cons, outdir, payload, parts)

    print("[!] No payload-dumper-go or console script 'payload-dumper' found.")
    print("    Install one of these:")
    print("    - payload-dumper-go (recommended)")
    print("    - pip install payload-dumper  (will add 'payload-dumper' to Scripts)")
    return 1

if __name__ == "__main__":
    sys.exit(main())
