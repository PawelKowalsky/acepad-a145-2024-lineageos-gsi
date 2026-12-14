#!/usr/bin/env python3
"""Sanity checks for super_new.img before flashing.

Usage:  verify_super.py super_new.img [expected_slot0_md5]
"""
import sys, os, struct, hashlib

TOTAL = 5872025600
SYS_OFF = 1048576
REST_OFF = 3008364544


def main():
    fn = sys.argv[1] if len(sys.argv) > 1 else "super_new.img"
    ok = True
    size = os.path.getsize(fn)
    print("size:", size, "OK" if size == TOTAL else "MISMATCH (expected %d)" % TOTAL)
    ok &= size == TOTAL
    f = open(fn, "rb")
    def rd(off, n):
        f.seek(off); return f.read(n)
    d = rd(4096, 16)
    print("geometry:", d.hex(), "OK" if d[:4] == bytes.fromhex("67446c61") else "BAD")
    ok &= d[:4] == bytes.fromhex("67446c61")
    slot0 = rd(12288, 65536)
    print("slot0 md5:", hashlib.md5(slot0).hexdigest())
    if len(sys.argv) > 2:
        match = hashlib.md5(slot0).hexdigest() == sys.argv[2]
        print("match expected:", match); ok &= match
    d = rd(SYS_OFF + 1024, 2048)
    magic = struct.unpack_from("<H", d, 1080 - 1024)[0]
    print("system ext4 magic @+1080:", hex(magic), "OK" if magic == 0xef53 else "(not ext4)")
    d2 = rd(REST_OFF, 16)
    print("extent1 start:", d2[:16].hex())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
