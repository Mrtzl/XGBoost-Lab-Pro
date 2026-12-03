#!/usr/bin/env python3
"""Inspect an APK for Python distribution metadata and license files.

Usage:
    python scripts/audit_apk_licenses.py path/to/app-release.apk

This is an inventory helper, not a legal compliance certification.
"""
from __future__ import annotations
import hashlib
import re
import sys
import zipfile
from pathlib import PurePosixPath

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    apk = sys.argv[1]
    try:
        archive = zipfile.ZipFile(apk)
    except (OSError, zipfile.BadZipFile) as exc:
        print(f"Cannot open APK: {exc}", file=sys.stderr)
        return 2

    names = archive.namelist()
    print(f"APK: {apk}")
    print(f"SHA-256: {sha256(open(apk, 'rb').read())}")
    print("\n== Python distributions ==")
    dist_infos = sorted({str(PurePosixPath(n).parent) for n in names
                         if ".dist-info/METADATA" in n})
    if not dist_infos:
        print("No .dist-info/METADATA entries found. Chaquopy may have packaged metadata differently.")
    for info in dist_infos:
        meta_name = info + "/METADATA"
        try:
            raw = archive.read(meta_name).decode("utf-8", "replace")
        except KeyError:
            continue
        pkg = re.search(r"(?m)^Name:\s*(.+)$", raw)
        ver = re.search(r"(?m)^Version:\s*(.+)$", raw)
        lic = re.search(r"(?m)^License-Expression:\s*(.+)$", raw) or re.search(r"(?m)^License:\s*(.+)$", raw)
        files = [n for n in names if n.startswith(info + "/") and
                 ("/licenses/" in n.lower() or PurePosixPath(n).name.lower().startswith(("license", "licence", "copying", "notice")))]
        print(f"- {pkg.group(1) if pkg else PurePosixPath(info).name} "
              f"{ver.group(1) if ver else '(version missing)'} | "
              f"{lic.group(1) if lic else '(license metadata missing)'}")
        if files:
            for name in files:
                print(f"    {name} [{len(archive.read(name))} bytes]")
        else:
            print("    WARNING: no obvious license file found in this dist-info directory")

    print("\n== Native libraries ==")
    native = [n for n in names if n.endswith(".so")]
    if not native:
        print("No .so files found.")
    for name in native:
        data = archive.read(name)
        print(f"- {name} | {len(data)} bytes | SHA-256 {sha256(data)}")
    print("\n== License and notice files ==")
    legal = [n for n in names if re.search(r"(^|/)(LICENSE|LICENCE|NOTICE|COPYING)([^/]*)?$", n, re.I)
             or "/licenses/" in n.lower()]
    for name in sorted(legal):
        print(f"- {name}")
    print("\nReview every package/native component above against THIRD_PARTY_NOTICES.md.")
    print("If metadata or license files are absent, inspect the exact wheel/runtime artifact and add the missing notices.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
