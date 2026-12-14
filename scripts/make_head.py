#!/usr/bin/env python3
"""Build a 4 MB super head with the new metadata in all three slots.

Usage:  make_head.py super_head.bin super_meta_new.bin super_head_new.bin

The geometry (bytes 0..12288) stays byte-identical; the metadata slots at
12288, 77824 and 143360 are replaced by the padded new blob. Write the result with
`spd_dump ... w super super_head_new.bin` - only the first 4 MB of super change.
"""
import struct, sys

SLOT0, MAXSZ = 12288, 65536
SLOTS = 3


def main():
    if len(sys.argv) < 4:
        print(__doc__); return 2
    head = bytearray(open(sys.argv[1], "rb").read(4194304))
    blob = open(sys.argv[2], "rb").read()
    if len(blob) > MAXSZ:
        print("ERROR: metadata blob larger than 65536"); return 1
    pad = blob + b"\x00" * (MAXSZ - len(blob))
    for i in range(SLOTS):
        off = SLOT0 + i * MAXSZ
        head[off:off + MAXSZ] = pad
    open(sys.argv[3], "wb").write(head)
    print("wrote %s (%d bytes), slots at %s" %
          (sys.argv[3], len(head), ", ".join(str(SLOT0 + i * MAXSZ) for i in range(SLOTS))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
