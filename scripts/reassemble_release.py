#!/usr/bin/env python3
"""Reassemble the release download of super_new23g.img and verify it.

Usage: reassemble_release.py [DIR]      (default: current directory)

Expects: super_new23g.img.part0/.part1/.part2  (the GitHub release assets)
Writes:  super_new23g.img  (5,872,025,600 bytes) and verifies sha256.
"""
import hashlib
import os
import sys

PARTS = ["super_new23g.img.part0", "super_new23g.img.part1", "super_new23g.img.part2"]
SIZE = 5872025600
SHA256 = "5432e0c527b051d1a3750881a753461e17a37e1b5161a7efe22a5021d61bc35f"


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else "."
    out = os.path.join(d, "super_new23g.img")
    h = hashlib.sha256()
    n = 0
    with open(out, "wb") as o:
        for p in PARTS:
            pp = os.path.join(d, p)
            if not os.path.exists(pp):
                raise SystemExit("missing: " + pp)
            with open(pp, "rb") as f:
                while True:
                    b = f.read(8 << 20)
                    if not b:
                        break
                    o.write(b)
                    h.update(b)
                    n += len(b)
            print("  +", p, os.path.getsize(pp))
    print("size  :", n, "(expected %d) %s" % (SIZE, "OK" if n == SIZE else "MISMATCH"))
    print("sha256:", h.hexdigest())
    print("expected:", SHA256)
    ok = (n == SIZE and h.hexdigest() == SHA256)
    print("RESULT:", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
